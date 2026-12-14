"""Smart EV Charging Decision Engine — FastAPI backend with P2P Host Charging."""
import asyncio
import base64
import csv
import logging
import math
import os
import random
import re
import secrets
import time
import uuid
from collections import Counter, defaultdict
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Dict, List, Literal, Optional
from urllib.parse import quote
from zoneinfo import ZoneInfo

import httpx
from dotenv import load_dotenv
from fastapi import APIRouter, Depends, FastAPI, File, Header, HTTPException, Request, Response, UploadFile
from fastapi.responses import JSONResponse, RedirectResponse
from groq import AsyncGroq
from pydantic import BaseModel, Field, field_validator
from starlette.middleware.cors import CORSMiddleware

from admin import admin_router
from auth import USER_COOKIE_NAME, auth_router, get_current_user
from billing import (
    activate_session_from_booking,
    build_live_session_payload,
    get_wallet_summary,
    process_session_tick,
    settle_session,
    start_session_from_host,
    tick_all_active_sessions,
    topup_wallet,
    utc_now,
)
from db import (
    DEFAULT_APP_SETTINGS,
    generate_token,
    get_app_settings,
    get_conn,
    init_db,
    require_host_approval_enabled,
)
from metering import resolve_meter_mode
from profile import privacy_router, profile_router
from security import (
    MAX_PHOTO_UPLOAD_BYTES,
    SlidingRateLimiter,
    check_cookie_csrf,
    get_client_ip,
    is_production_env,
    mask_phone,
    sanitize_text,
    should_expose_api_docs,
    validate_and_strip_image,
    verify_turnstile_token,
)

ROOT_DIR = Path(__file__).parent
load_dotenv(ROOT_DIR / ".env")

GROQ_API_KEY = os.environ.get("GROQ_API_KEY", "")
GROQ_MODEL = os.environ.get("GROQ_MODEL", "llama-3.3-70b-versatile")
GOOGLE_MAPS_API_KEY = os.environ.get("GOOGLE_MAPS_API_KEY", "").strip()
IST = ZoneInfo("Asia/Kolkata")
REQUEST_EXPIRY_SECONDS = 120
ACTIVE_BOOKING_STATUSES = ("CONFIRMED", "PENDING", "ACCEPTED", "CHARGING")
SEED_PUBLIC_IDS = {f"ST-{i:03d}" for i in range(1, 17)}
DEMO_HOST_IDS = {"HST-001", "HST-002", "HST-003", "HST-004", "HST-005", "HST-DEMO-RESCUE"}
_EXT_STATION_CACHE: Dict[tuple, tuple[float, List[dict]]] = {}
_EXT_CACHE_TTL_SEC = 180.0
_EXT_STATION_REGISTRY: Dict[str, dict] = {}
_GEOCODE_CACHE: Dict[str, tuple[float, List[dict]]] = {}

host_register_rate_limiter = SlidingRateLimiter(max_attempts=6, window_sec=300, lockout_sec=300)
host_login_rate_limiter = SlidingRateLimiter(max_attempts=10, window_sec=60, lockout_sec=120)
booking_rate_limiter = SlidingRateLimiter(max_attempts=20, window_sec=60, lockout_sec=120)
feedback_rate_limiter = SlidingRateLimiter(max_attempts=15, window_sec=60, lockout_sec=120)
explain_rate_limiter = SlidingRateLimiter(max_attempts=25, window_sec=60, lockout_sec=60)
upload_rate_limiter = SlidingRateLimiter(max_attempts=12, window_sec=300, lockout_sec=300)
wallet_rate_limiter = SlidingRateLimiter(max_attempts=30, window_sec=60, lockout_sec=60)
activate_rate_limiter = SlidingRateLimiter(max_attempts=20, window_sec=60, lockout_sec=120)
live_rate_limiter = SlidingRateLimiter(max_attempts=120, window_sec=60, lockout_sec=30)
_BILLING_BG_TASK: Optional[asyncio.Task] = None

logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(name)s - %(levelname)s - %(message)s")
logger = logging.getLogger("ev-backend")

_docs_enabled = should_expose_api_docs()
app = FastAPI(
    title="Smart EV Charging Decision Engine",
    docs_url="/docs" if _docs_enabled else None,
    redoc_url="/redoc" if _docs_enabled else None,
    openapi_url="/openapi.json" if _docs_enabled else None,
)
api_router = APIRouter(prefix="/api")


@app.exception_handler(Exception)
async def _unhandled_exception_handler(_request: Request, exc: Exception):
    logger.exception("Unhandled server exception: %s", type(exc).__name__)
    return JSONResponse(
        status_code=500,
        content={"detail": "An internal server error occurred. Please try again later."},
    )

CITY_CENTER = {"lat": 12.9716, "lng": 77.5946}
STATION_IMAGES = [
    "https://images.pexels.com/photos/31960307/pexels-photo-31960307.jpeg?auto=compress&cs=tinysrgb&dpr=2&h=650&w=940",
    "https://images.pexels.com/photos/29163104/pexels-photo-29163104.jpeg?auto=compress&cs=tinysrgb&dpr=2&h=650&w=940",
    "https://images.unsplash.com/photo-1671785253964-bdb43087ed99?crop=entropy&cs=srgb&fm=jpg&ixid=M3w4NTYxODh8MHwxfHNlYXJjaHwzfHxFViUyMGNoYXJnaW5nJTIwc3RhdGlvbnxlbnwwfHx8fDE3NzY4NDM5MzR8MA&ixlib=rb-4.1.0&q=85",
]
STATION_NAMES = [
    "Volt Haven Whitefield", "Green Spark Koramangala", "EcoCharge Indiranagar",
    "BoltHub HSR Layout", "PowerGrid MG Road", "CurrentWave Jayanagar",
    "Photon Plug Hebbal", "Amp Station BTM", "ElectriCity JP Nagar",
    "IonSpot Yelahanka", "Voltflow Marathahalli", "ChargeWorks Electronic City",
    "KiloWatt Basavanagudi", "EcoPlug Rajajinagar", "SparkPoint Malleshwaram",
    "GreenGrid Bellandur",
]

UPI_RE = re.compile(r"^[a-zA-Z0-9._-]{2,256}@[a-zA-Z0-9]{2,64}$")
TIME_RE = re.compile(r"^([01]\d|2[0-3]):([0-5]\d)$")


def _seed_stations() -> List[dict]:
    rng = random.Random(42)
    stations = []
    for i, name in enumerate(STATION_NAMES):
        dlat = rng.uniform(-0.14, 0.14)
        dlng = rng.uniform(-0.14, 0.14)
        total_slots = rng.choice([4, 6, 8, 10, 12])
        available = rng.randint(0, total_slots)
        fast = rng.randint(0, min(total_slots, 6))
        rate = rng.choice([22, 30, 45, 50, 60, 75, 100, 150])
        pricing = rng.choice(["peak", "off-peak"])
        price_per_kwh = round(rng.uniform(10, 28), 2)
        stations.append({
            "station_id": f"ST-{i+1:03d}",
            "name": name,
            "lat": round(CITY_CENTER["lat"] + dlat, 6),
            "lng": round(CITY_CENTER["lng"] + dlng, 6),
            "total_slots": total_slots,
            "available_slots": available,
            "fast_charger_count": fast,
            "charging_rate": float(rate),
            "charger_kw": float(rate),
            "connector_type": "CCS2" if rate >= 45 else "Type2",
            "pricing": pricing,
            "price_per_kwh": price_per_kwh,
            "rating": round(rng.uniform(3.6, 4.9), 1),
            "rating_count": rng.randint(12, 85),
            "image": STATION_IMAGES[i % len(STATION_IMAGES)],
            "photo_url": STATION_IMAGES[i % len(STATION_IMAGES)],
            "address": f"{rng.choice(['MG', 'Outer', 'Ring', 'Hosur', '100 Ft'])} Road, Bangalore",
            "station_type": "public",
            "host_category": None,
            "host_name": None,
            "host_phone": None,
            "open_from": "00:00",
            "open_to": "23:59",
            "host_status": "available",
            "verified": True,
        })
    return stations


STATIONS: List[dict] = _seed_stations()


async def _billing_background_loop():
    """Periodic live-billing tick runner; lazy catch-up fills any server-restart gaps."""
    while True:
        sleep_sec = 10
        try:
            with get_conn() as conn:
                settings = get_app_settings(conn)
                sleep_sec = max(2, int(settings.get("billing_tick_seconds", 10)))
                tick_all_active_sessions(conn, now=utc_now())
        except asyncio.CancelledError:
            raise
        except Exception as exc:
            logger.warning("Billing loop warning: %s", type(exc).__name__)
        await asyncio.sleep(sleep_sec)


@app.on_event("startup")
async def _on_startup():
    global _BILLING_BG_TASK
    init_db(seed_demos=True)
    if not os.environ.get("PYTEST_CURRENT_TEST") and (_BILLING_BG_TASK is None or _BILLING_BG_TASK.done()):
        _BILLING_BG_TASK = asyncio.create_task(_billing_background_loop())


@app.on_event("shutdown")
async def _on_shutdown():
    global _BILLING_BG_TASK
    if _BILLING_BG_TASK and not _BILLING_BG_TASK.done():
        _BILLING_BG_TASK.cancel()
        try:
            await _BILLING_BG_TASK
        except asyncio.CancelledError:
            pass
        _BILLING_BG_TASK = None


# Ensure DB exists even when imported in tests without ASGI lifespan
init_db(seed_demos=True)


# ---------------------------------------------------------------------------
# Pydantic Schemas
# ---------------------------------------------------------------------------

class UserInput(BaseModel):
    battery_level: float = Field(..., ge=0, le=100)
    required_charge: float = Field(..., ge=1, le=100)
    user_lat: float = Field(CITY_CENTER["lat"], ge=-90, le=90)
    user_lng: float = Field(CITY_CENTER["lng"], ge=-180, le=180)
    vehicle_range_km: float = Field(400.0, gt=0)
    vehicle_connector_type: Optional[str] = Field(None, max_length=40)
    include_host: bool = True
    arrival_time: Optional[str] = None
    departure_time: Optional[str] = None


class StationOut(BaseModel):
    station_id: str
    name: str
    lat: float
    lng: float
    total_slots: int
    available_slots: int
    fast_charger_count: int
    charging_rate: float
    charger_kw: float
    connector_type: str
    compatible: bool = True
    pricing: str
    price_per_kwh: float
    estimated_cost: float = 0.0
    rating: float
    rating_count: int = 0
    image: str
    photo_url: Optional[str] = None
    address: str
    station_type: Literal["public", "host"] = "public"
    host_category: Optional[Literal["home", "shop", "restaurant", "dhaba"]] = None
    host_name: Optional[str] = None
    host_phone: Optional[str] = None
    open_from: str = "00:00"
    open_to: str = "23:59"
    is_open_now: bool = True
    host_status: str = "available"
    verified: bool = True
    is_slow_charger: bool = False
    last_resort_rescue: bool = False
    emergency_note: Optional[str] = None
    reason_tags: List[str] = Field(default_factory=list)
    source: str = "voltroute"
    can_book: bool = True
    distance_km: float
    travel_time_min: float
    wait_time_min: float
    charging_time_min: float
    reachable: bool
    score: float = 0.0


class RecommendResponse(BaseModel):
    best: Optional[StationOut]
    ranked: List[StationOut]
    emergency_mode: bool
    remaining_range_km: float


class HostRegisterRequest(BaseModel):
    name: str = Field(..., min_length=2, max_length=120)
    host_name: str = Field(..., min_length=2, max_length=80)
    host_phone: str = Field(..., min_length=8, max_length=20)
    host_category: Literal["home", "shop", "restaurant", "dhaba"]
    host_upi_id: str = Field(..., min_length=5, max_length=100)
    lat: float = Field(..., ge=-90, le=90)
    lng: float = Field(..., ge=-180, le=180)
    address: str = Field(..., min_length=3, max_length=200)
    charger_kw: float = Field(..., ge=1.0, le=60.0)
    connector_type: Literal["Type2", "CCS2", "Bharat AC-001", "15A socket"]
    price_per_kwh: float = Field(18.0, ge=1.0, le=100.0)
    open_from: str = "07:00"
    open_to: str = "22:00"
    photo_url: Optional[str] = Field(default=None, max_length=3000)
    safety_earthing: bool = False
    safety_evse: bool = False
    safety_mcb: bool = False
    terms_accepted: bool = False
    location_consent: Optional[bool] = None
    phone_consent: Optional[bool] = None
    cf_turnstile_response: Optional[str] = Field(default=None, max_length=2048)

    @field_validator("name", "host_name", "address")
    @classmethod
    def sanitize_host_strings(cls, v: str) -> str:
        return sanitize_text(v, max_len=200) or ""

    @field_validator("photo_url")
    @classmethod
    def validate_photo_url(cls, v: Optional[str]) -> Optional[str]:
        if v is None or not v.strip():
            return None
        val = v.strip()
        if val.startswith("/api/media/host-photos/") or val.startswith("https://"):
            return val
        raise ValueError("Host photo must be uploaded via /api/host/upload-photo or use an https:// URL")

    @field_validator("host_upi_id")
    @classmethod
    def validate_upi(cls, v: str) -> str:
        val = v.strip()
        if not UPI_RE.match(val):
            raise ValueError("Invalid UPI ID format (expected e.g. name@bank)")
        return val

    @field_validator("host_phone")
    @classmethod
    def validate_phone(cls, v: str) -> str:
        digits = re.sub(r"\D", "", v)
        if len(digits) < 10 or len(digits) > 15:
            raise ValueError("Phone number must contain 10 to 15 digits")
        return sanitize_text(v, max_len=20) or ""

    @field_validator("open_from", "open_to")
    @classmethod
    def validate_hhmm(cls, v: str) -> str:
        val = v.strip()
        if not TIME_RE.match(val):
            raise ValueError("Time must be in HH:MM 24-hour format")
        return val


class HostUpdateRequest(BaseModel):
    price_per_kwh: Optional[float] = Field(None, ge=1.0, le=100.0)
    open_from: Optional[str] = None
    open_to: Optional[str] = None
    host_status: Optional[Literal["available", "busy", "paused"]] = None

    @field_validator("open_from", "open_to")
    @classmethod
    def validate_opt_hhmm(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return None
        val = v.strip()
        if not TIME_RE.match(val):
            raise ValueError("Time must be in HH:MM 24-hour format")
        return val


class HostLoginRequest(BaseModel):
    station_id: str
    host_phone: str


class BookingRequest(BaseModel):
    station_id: str = Field(..., min_length=2, max_length=80)
    name: Optional[str] = Field(None, max_length=100)
    phone: Optional[str] = Field(None, max_length=25)
    expected_arrival: str = Field(..., min_length=4, max_length=20)
    required_charge: float = Field(40.0, ge=1, le=100)
    battery_level: float = Field(50.0, ge=0, le=100)
    booking_type: Literal["booked", "walk_in"] = "booked"
    is_rescue: Optional[bool] = None
    is_emergency: Optional[bool] = None
    location_consent: Optional[bool] = None

    @field_validator("name")
    @classmethod
    def clean_b_name(cls, v: Optional[str]) -> Optional[str]:
        return sanitize_text(v, max_len=100)

    @field_validator("phone")
    @classmethod
    def clean_b_phone(cls, v: Optional[str]) -> Optional[str]:
        if v is None or not v.strip():
            return None
        digits = re.sub(r"\D", "", v)
        if len(digits) < 10 or len(digits) > 15:
            raise ValueError("Phone number must contain 10 to 15 digits")
        return sanitize_text(v, max_len=25)


class BookingOut(BaseModel):
    booking_id: str
    station_id: str
    station_name: str
    station_type: str = "public"
    booking_type: str = "booked"
    user_id: Optional[str] = None
    name: str
    phone: str
    slot_number: int
    start_time: str
    end_time: str
    status: str
    created_at: str
    expected_arrival: str
    driver_token: Optional[str] = None
    host_phone: Optional[str] = None
    session_id: Optional[str] = None
    session_status: Optional[str] = None
    kwh_delivered: Optional[float] = None
    amount: Optional[float] = None
    price_per_kwh: Optional[float] = None
    seconds_remaining: Optional[int] = None
    activation_code: Optional[str] = None
    payment_status: Optional[str] = None
    stop_reason: Optional[str] = None


class StationReportRequest(BaseModel):
    reason: str = Field(..., min_length=3, max_length=120)
    details: Optional[str] = Field(None, max_length=500)
    booking_id: Optional[str] = Field(None, max_length=80)
    reporter_name: Optional[str] = Field(None, max_length=80)
    cf_turnstile_response: Optional[str] = Field(default=None, max_length=2048)

    @field_validator("reason", "details", "reporter_name")
    @classmethod
    def sanitize_report_text(cls, v: Optional[str]) -> Optional[str]:
        return sanitize_text(v, max_len=500)


class SessionCompleteRequest(BaseModel):
    kwh_delivered: Optional[float] = Field(default=None, gt=0, le=200)


class WalletTopupRequest(BaseModel):
    amount_paise: int = Field(..., ge=100, le=2_000_000)
    note: Optional[str] = Field(default=None, max_length=160)

    @field_validator("note")
    @classmethod
    def clean_note(cls, v: Optional[str]) -> Optional[str]:
        return sanitize_text(v, max_len=160)


class ActivateSessionRequest(BaseModel):
    booking_id: str = Field(..., min_length=2, max_length=80)
    activation_code: str = Field(..., min_length=6, max_length=6)

    @field_validator("activation_code")
    @classmethod
    def validate_6digit_code(cls, v: str) -> str:
        val = str(v or "").strip()
        if not re.fullmatch(r"\d{6}", val):
            raise ValueError("Activation code must be a 6-digit number")
        return val


class RatingRequest(BaseModel):
    rating: int = Field(..., ge=1, le=5)
    comment: Optional[str] = Field(None, max_length=500)
    booking_id: Optional[str] = Field(None, max_length=80)

    @field_validator("comment")
    @classmethod
    def sanitize_rating_comment(cls, v: Optional[str]) -> Optional[str]:
        return sanitize_text(v, max_len=500)


class ExplainRequest(BaseModel):
    station: StationOut
    battery_level: float
    required_charge: float
    emergency_mode: bool


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _mask_phone(phone: Optional[str]) -> Optional[str]:
    if not phone:
        return None
    digits = re.sub(r"\D", "", phone)
    if len(digits) < 6:
        return "****"
    return f"{digits[:2]}****{digits[-4:]}"


def _extract_token(x_token: Optional[str], authorization: Optional[str]) -> Optional[str]:
    if x_token and x_token.strip():
        return x_token.strip()
    if authorization and authorization.lower().startswith("bearer "):
        tok = authorization[7:].strip()
        if tok:
            return tok
    return None


def _parse_hhmm_minutes(hhmm: str) -> int:
    hh, mm = hhmm.split(":")
    return int(hh) * 60 + int(mm)


def is_station_open_now(open_from: str, open_to: str, now_ist: Optional[datetime] = None) -> bool:
    if not open_from or not open_to:
        return True
    now = now_ist or datetime.now(IST)
    cur_m = now.hour * 60 + now.minute
    try:
        start_m = _parse_hhmm_minutes(open_from)
        end_m = _parse_hhmm_minutes(open_to)
    except Exception:
        return True
    if start_m == end_m:
        return True
    if start_m < end_m:
        return start_m <= cur_m <= end_m
    return cur_m >= start_m or cur_m <= end_m


def _haversine(lat1: float, lng1: float, lat2: float, lng2: float) -> float:
    r = 6371.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = math.radians(lat2 - lat1)
    dl = math.radians(lng2 - lng1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.asin(math.sqrt(a))


def _request_expiry_seconds(conn) -> int:
    settings = get_app_settings(conn)
    return max(30, int(round(float(settings.get("request_expiry_minutes", 2.0)) * 60)))


def _expire_stale_requests(conn) -> None:
    expiry_sec = _request_expiry_seconds(conn)
    cutoff = (datetime.now(timezone.utc) - timedelta(seconds=expiry_sec)).isoformat()
    conn.execute(
        """
        UPDATE bookings
        SET status = 'EXPIRED', responded_at = ?
        WHERE status = 'PENDING' AND created_at <= ?
        """,
        (datetime.now(timezone.utc).isoformat(), cutoff),
    )


def _get_public_rating_overrides(conn) -> dict:
    rows = conn.execute(
        "SELECT station_id, AVG(rating) AS avg_r, COUNT(*) AS cnt FROM ratings GROUP BY station_id"
    ).fetchall()
    return {r["station_id"]: (round(float(r["avg_r"]), 1), int(r["cnt"])) for r in rows}


def _load_public_stations_raw(conn) -> List[dict]:
    rows = conn.execute("SELECT * FROM public_stations WHERE status = 'active'").fetchall()
    out = []
    for p in rows:
        out.append({
            "station_id": p["station_id"],
            "name": p["name"],
            "lat": float(p["lat"]),
            "lng": float(p["lng"]),
            "total_slots": int(p["total_slots"]),
            "available_slots": int(p["available_slots"]),
            "fast_charger_count": int(p["fast_charger_count"]),
            "charging_rate": float(p["charging_rate"]),
            "charger_kw": float(p["charger_kw"]),
            "connector_type": p["connector_type"],
            "pricing": p["pricing"],
            "price_per_kwh": float(p["price_per_kwh"]),
            "rating": float(p["rating"]),
            "rating_count": int(p["rating_count"]),
            "image": p["image"] or STATION_IMAGES[0],
            "photo_url": p["image"] or STATION_IMAGES[0],
            "address": p["address"],
            "station_type": "public",
            "host_category": None,
            "host_name": None,
            "host_phone": None,
            "open_from": p["open_from"],
            "open_to": p["open_to"],
            "host_status": "available",
            "verified": True,
            "status": p["status"],
            "source": "voltroute",
            "can_book": True,
        })
    return out


_OSM_HEADERS = {
    "User-Agent": "VoltRoute/1.0 (https://volt-route.vercel.app; ev-charging-engine)",
    "Accept": "application/json",
}


def _infer_kw_and_connector(tags: dict, label: str = "") -> tuple[float, str]:
    blob = f"{label} {' '.join(f'{k}={v}' for k, v in tags.items())}".lower()
    connector = "Type2"
    if "ccs" in blob:
        connector = "CCS2"
    elif "chademo" in blob:
        connector = "CHAdeMO"
    elif "type2" in blob or "mennekes" in blob:
        connector = "Type2"
    elif any(tok in blob for tok in ("dc", "fast", "supercharger", "hypercharger")):
        connector = "CCS2"

    best_kw = 0.0
    for k, v in tags.items():
        lk = str(k).lower()
        if any(hint in lk for hint in ("output", "power", "watt", "kw")):
            for num_str in re.findall(r"(\d+(?:\.\d+)?)\s*(?:kw)?", str(v).lower()):
                try:
                    val = float(num_str)
                    if 1.0 <= val <= 350.0 and val > best_kw:
                        best_kw = val
                except ValueError:
                    pass
    if best_kw <= 0.0:
        best_kw = 50.0 if connector == "CCS2" else 22.0
    return best_kw, connector


def _parse_google_place_station(place: dict, idx: int = 0) -> Optional[dict]:
    loc = place.get("location") or {}
    lat = loc.get("latitude")
    lng = loc.get("longitude")
    if lat is None or lng is None:
        return None
    raw_id = str(place.get("id") or f"{lat}_{lng}_{idx}").strip()
    safe_id = re.sub(r"[^A-Za-z0-9_-]", "", raw_id)[:24] or uuid.uuid4().hex[:8]
    station_id = f"EXT-GP-{safe_id}"

    disp = place.get("displayName") or {}
    name = (disp.get("text") if isinstance(disp, dict) else str(disp or "")).strip() or "EV Charging Station"
    address = (place.get("shortFormattedAddress") or place.get("formattedAddress") or "Verified Public Charger").strip()

    ev_opts = place.get("evChargeOptions") or {}
    aggs = ev_opts.get("connectorAggregation") or []
    best_kw = 0.0
    connector = "CCS2" if aggs else "Type2"
    total_slots = 0
    avail_slots = 0
    fast_count = 0
    for agg in aggs:
        kw = float(agg.get("maxChargeRateKw") or 0.0)
        cnt = int(agg.get("count") or 1)
        avail = agg.get("availableCount")
        total_slots += max(1, cnt)
        if avail is not None:
            avail_slots += max(0, int(avail))
        else:
            avail_slots += max(1, cnt)
        if kw >= 22.0:
            fast_count += max(1, cnt)
        if kw > best_kw:
            best_kw = kw
            ctype = str(agg.get("type") or "").upper()
            if "CCS" in ctype or "TESLA" in ctype:
                connector = "CCS2"
            elif "CHA_DE_MO" in ctype or "CHADEMO" in ctype:
                connector = "CHAdeMO"
            elif "TYPE_2" in ctype:
                connector = "Type2"
    if total_slots == 0:
        total_slots = max(2, int(ev_opts.get("connectorCount") or 2))
        avail_slots = total_slots
    if best_kw <= 0.0:
        best_kw = 30.0
        fast_count = max(fast_count, 1)

    open_hours = place.get("currentOpeningHours") or {}
    is_open = bool(open_hours.get("openNow", True))

    return {
        "station_id": station_id,
        "name": name,
        "lat": float(lat),
        "lng": float(lng),
        "total_slots": total_slots,
        "available_slots": avail_slots,
        "fast_charger_count": fast_count,
        "charging_rate": round(best_kw, 1),
        "charger_kw": round(best_kw, 1),
        "connector_type": connector,
        "pricing": "google_live",
        "price_per_kwh": 18.0,
        "rating": round(float(place.get("rating") or 4.3), 1),
        "rating_count": int(place.get("userRatingCount") or 5),
        "image": STATION_IMAGES[idx % len(STATION_IMAGES)],
        "photo_url": STATION_IMAGES[idx % len(STATION_IMAGES)],
        "address": address,
        "station_type": "public",
        "host_category": None,
        "host_name": None,
        "host_phone": None,
        "open_from": "00:00",
        "open_to": "23:59",
        "is_open_now": is_open,
        "host_status": "available",
        "verified": True,
        "status": "active",
        "source": "google_places",
        "can_book": False,
    }


def _fetch_google_places_stations(lat: float, lng: float, radius_km: float = 25.0) -> List[dict]:
    api_key = os.environ.get("GOOGLE_MAPS_API_KEY", GOOGLE_MAPS_API_KEY).strip()
    if not api_key:
        return []
    payload = {
        "includedTypes": ["electric_vehicle_charging_station"],
        "maxResultCount": 20,
        "rankPreference": "DISTANCE",
        "locationRestriction": {
            "circle": {
                "center": {"latitude": lat, "longitude": lng},
                "radius": min(max(radius_km * 1000.0, 5000.0), 50000.0),
            }
        },
    }
    headers = {
        "Content-Type": "application/json",
        "X-Goog-Api-Key": api_key,
        "X-Goog-FieldMask": (
            "places.id,places.displayName,places.formattedAddress,places.shortFormattedAddress,"
            "places.location,places.rating,places.userRatingCount,places.evChargeOptions,"
            "places.currentOpeningHours,places.businessStatus"
        ),
    }
    try:
        resp = httpx.post("https://places.googleapis.com/v1/places:searchNearby", json=payload, headers=headers, timeout=6.0)
        if resp.status_code != 200:
            logger.warning(f"Google Places searchNearby status={resp.status_code}")
            return []
        places = resp.json().get("places") or []
        out = []
        for idx, p in enumerate(places):
            if p.get("businessStatus") == "CLOSED_PERMANENTLY":
                continue
            parsed = _parse_google_place_station(p, idx=idx)
            if parsed:
                out.append(parsed)
        return out
    except Exception as exc:
        logger.warning(f"Google Places fetch error: {exc}")
        return []


def _parse_osm_nominatim_station(item: dict, idx: int = 0) -> Optional[dict]:
    try:
        lat = float(item["lat"])
        lng = float(item["lon"])
    except (KeyError, TypeError, ValueError):
        return None
    osm_type = str(item.get("osm_type") or "n")[:1]
    osm_id = str(item.get("osm_id") or item.get("place_id") or idx)
    station_id = f"EXT-OSM-{osm_type}{osm_id}"
    extratags = item.get("extratags") or {}
    addr_obj = item.get("address") or {}

    raw_name = (item.get("name") or "").strip()
    operator = (extratags.get("operator") or extratags.get("brand") or "").strip()
    if not raw_name:
        if operator:
            raw_name = f"{operator} EV Charging"
        else:
            raw_name = str(item.get("display_name") or "EV Charging Station").split(",")[0].strip()

    addr_parts = [
        addr_obj.get("road"),
        addr_obj.get("suburb") or addr_obj.get("neighbourhood"),
        addr_obj.get("city") or addr_obj.get("town") or addr_obj.get("state_district"),
        addr_obj.get("state"),
    ]
    clean_addr = ", ".join(p.strip() for p in addr_parts if isinstance(p, str) and p.strip())
    if not clean_addr:
        clean_addr = str(item.get("display_name") or "Public Charging Station")

    kw, connector = _infer_kw_and_connector(extratags, raw_name)
    try:
        cap = int(re.sub(r"\D", "", str(extratags.get("capacity") or "")) or "2")
    except ValueError:
        cap = 2
    total_slots = max(1, min(20, cap))
    fast_cnt = total_slots if kw >= 22.0 else 0

    return {
        "station_id": station_id,
        "name": raw_name,
        "lat": round(lat, 6),
        "lng": round(lng, 6),
        "total_slots": total_slots,
        "available_slots": total_slots,
        "fast_charger_count": fast_cnt,
        "charging_rate": round(kw, 1),
        "charger_kw": round(kw, 1),
        "connector_type": connector,
        "pricing": "osm_live",
        "price_per_kwh": 18.0,
        "rating": 4.2,
        "rating_count": 0,
        "image": STATION_IMAGES[idx % len(STATION_IMAGES)],
        "photo_url": STATION_IMAGES[idx % len(STATION_IMAGES)],
        "address": clean_addr,
        "station_type": "public",
        "host_category": None,
        "host_name": None,
        "host_phone": None,
        "open_from": "00:00",
        "open_to": "23:59",
        "is_open_now": True,
        "host_status": "available",
        "verified": True,
        "status": "active",
        "source": "osm_live",
        "can_book": False,
    }


def _fetch_overpass_stations(lat: float, lng: float) -> List[dict]:
    query = f'[out:json][timeout:5];node["amenity"="charging_station"](around:25000,{lat},{lng});out body 20;'
    try:
        resp = httpx.post(
            "https://overpass-api.de/api/interpreter",
            data={"data": query},
            headers=_OSM_HEADERS,
            timeout=6.0,
        )
        if resp.status_code != 200:
            return []
        elements = resp.json().get("elements") or []
        found: List[dict] = []
        for idx, el in enumerate(elements):
            tags = el.get("tags") or {}
            el_lat, el_lng = el.get("lat"), el.get("lon")
            if el_lat is None or el_lng is None:
                continue
            item = {
                "osm_type": el.get("type", "node"),
                "osm_id": el.get("id", idx),
                "lat": el_lat,
                "lon": el_lng,
                "name": tags.get("name") or tags.get("operator") or tags.get("brand"),
                "display_name": tags.get("addr:full") or tags.get("addr:street") or tags.get("addr:city"),
                "extratags": tags,
                "address": {
                    "road": tags.get("addr:street"),
                    "suburb": tags.get("addr:suburb"),
                    "city": tags.get("addr:city"),
                    "state": tags.get("addr:state"),
                },
            }
            parsed = _parse_osm_nominatim_station(item, idx=idx)
            if parsed:
                found.append(parsed)
        return found
    except Exception as exc:
        logger.warning(f"Overpass station fetch error: {exc}")
        return []


def _fetch_osm_nominatim_stations(lat: float, lng: float) -> List[dict]:
    found: List[dict] = []
    seen_ids: set[str] = set()
    for delta in (0.22, 0.50):
        viewbox = f"{lng - delta},{lat + delta},{lng + delta},{lat - delta}"
        try:
            resp = httpx.get(
                "https://nominatim.openstreetmap.org/search",
                params={
                    "format": "jsonv2",
                    "amenity": "charging_station",
                    "bounded": "1",
                    "limit": "20",
                    "extratags": "1",
                    "addressdetails": "1",
                    "viewbox": viewbox,
                },
                headers=_OSM_HEADERS,
                timeout=6.0,
            )
            if resp.status_code != 200:
                break
            rows = resp.json()
            if not isinstance(rows, list):
                continue
            for idx, item in enumerate(rows):
                parsed = _parse_osm_nominatim_station(item, idx=idx)
                if parsed and parsed["station_id"] not in seen_ids:
                    seen_ids.add(parsed["station_id"])
                    found.append(parsed)
            if len(found) >= 5:
                break
        except Exception as exc:
            logger.warning(f"OSM Nominatim station fetch error: {exc}")
            break
    if not found:
        return _fetch_overpass_stations(lat, lng)
    return found


def _fetch_live_external_stations(lat: float, lng: float) -> List[dict]:
    if os.environ.get("PYTEST_CURRENT_TEST") and os.environ.get("VOLTROUTE_LIVE_EXTERNAL_IN_TESTS", "") != "1":
        return []
    key = (round(lat, 2), round(lng, 2))
    now_ts = time.time()
    cached = _EXT_STATION_CACHE.get(key)
    if cached and (now_ts - cached[0]) < _EXT_CACHE_TTL_SEC:
        return [dict(s) for s in cached[1]]

    stations = _fetch_google_places_stations(lat, lng)
    if not stations:
        stations = _fetch_osm_nominatim_stations(lat, lng)

    _EXT_STATION_CACHE[key] = (now_ts, stations)
    for st in stations:
        _EXT_STATION_REGISTRY[st["station_id"]] = st
    return [dict(s) for s in stations]


_INDIA_CITY_GEOCODE_FALLBACKS = [
    {"name": "Bengaluru", "display_name": "Bengaluru, Karnataka, India", "lat": 12.9716, "lng": 77.5946},
    {"name": "Bhopal", "display_name": "Bhopal, Madhya Pradesh, India", "lat": 23.2599, "lng": 77.4126},
    {"name": "Indore", "display_name": "Indore, Madhya Pradesh, India", "lat": 22.7196, "lng": 75.8577},
    {"name": "Mumbai", "display_name": "Mumbai, Maharashtra, India", "lat": 19.0760, "lng": 72.8777},
    {"name": "Hyderabad", "display_name": "Hyderabad, Telangana, India", "lat": 17.3850, "lng": 78.4867},
    {"name": "Pune", "display_name": "Pune, Maharashtra, India", "lat": 18.5204, "lng": 73.8567},
    {"name": "Chennai", "display_name": "Chennai, Tamil Nadu, India", "lat": 13.0827, "lng": 80.2707},
    {"name": "Delhi", "display_name": "New Delhi, Delhi, India", "lat": 28.6139, "lng": 77.2090},
    {"name": "Ahmedabad", "display_name": "Ahmedabad, Gujarat, India", "lat": 23.0225, "lng": 72.5714},
    {"name": "Jaipur", "display_name": "Jaipur, Rajasthan, India", "lat": 26.9124, "lng": 75.7873},
    {"name": "Surat", "display_name": "Surat, Gujarat, India", "lat": 21.1702, "lng": 72.8311},
    {"name": "Lucknow", "display_name": "Lucknow, Uttar Pradesh, India", "lat": 26.8467, "lng": 80.9462},
    {"name": "Nagpur", "display_name": "Nagpur, Maharashtra, India", "lat": 21.1458, "lng": 79.0882},
    {"name": "Kochi", "display_name": "Kochi, Kerala, India", "lat": 9.9312, "lng": 76.2673},
    {"name": "Chandigarh", "display_name": "Chandigarh, India", "lat": 30.7333, "lng": 76.7794},
    {"name": "Noida", "display_name": "Noida, Uttar Pradesh, India", "lat": 28.5355, "lng": 77.3910},
    {"name": "Gurugram", "display_name": "Gurugram, Haryana, India", "lat": 28.4595, "lng": 77.0266},
]


def _geocode_nominatim(query: str, limit: int = 5) -> List[dict]:
    cleaned = query.strip()
    cache_key = f"{cleaned.lower()}:{limit}"
    now_ts = time.time()
    cached = _GEOCODE_CACHE.get(cache_key)
    if cached and (now_ts - cached[0]) < 600.0:
        return [dict(r) for r in cached[1]]

    results: List[dict] = []
    try:
        resp = httpx.get(
            "https://nominatim.openstreetmap.org/search",
            params={"q": cleaned, "format": "jsonv2", "limit": str(limit), "addressdetails": "1"},
            headers=_OSM_HEADERS,
            timeout=5.0,
        )
        if resp.status_code == 200:
            rows = resp.json()
            if isinstance(rows, list):
                for r in rows:
                    try:
                        lat = float(r["lat"])
                        lng = float(r["lon"])
                    except (KeyError, TypeError, ValueError):
                        continue
                    disp = str(r.get("display_name") or cleaned)
                    short = (r.get("name") or disp.split(",")[0]).strip()
                    results.append({"name": short, "display_name": disp, "lat": round(lat, 6), "lng": round(lng, 6)})
    except Exception as exc:
        logger.warning(f"Nominatim geocode error for {cleaned!r}: {exc}")

    # Secondary OSM-backed geocoder (Photon) when Nominatim rate-limits cloud IPs (e.g. Render/CF)
    if not results:
        try:
            ph = httpx.get(
                "https://photon.komoot.io/api/",
                params={"q": cleaned, "limit": str(limit), "lat": "22.5", "lon": "78.9"},
                headers=_OSM_HEADERS,
                timeout=5.0,
            )
            if ph.status_code == 200:
                for feat in (ph.json().get("features") or [])[:limit]:
                    coords = (feat.get("geometry") or {}).get("coordinates") or []
                    props = feat.get("properties") or {}
                    if len(coords) < 2:
                        continue
                    short = (props.get("name") or props.get("city") or cleaned).strip()
                    parts = [props.get("name"), props.get("city"), props.get("state"), props.get("country")]
                    disp = ", ".join(str(p).strip() for p in parts if p)
                    results.append({
                        "name": short,
                        "display_name": disp or short,
                        "lat": round(float(coords[1]), 6),
                        "lng": round(float(coords[0]), 6),
                    })
        except Exception as exc:
            logger.warning(f"Photon geocode error for {cleaned!r}: {exc}")

    if not results:
        q_low = cleaned.lower()
        results = [
            dict(c) for c in _INDIA_CITY_GEOCODE_FALLBACKS
            if q_low in c["name"].lower() or q_low in c["display_name"].lower()
        ][:limit]

    if results:
        _GEOCODE_CACHE[cache_key] = (now_ts, results)
    return results


def _load_host_stations_raw(conn) -> List[dict]:
    approval_required = require_host_approval_enabled()
    rows = conn.execute("SELECT * FROM hosts_stations").fetchall()
    hosts = []
    for r in rows:
        v_status = r["verification_status"] or ("verified" if r["verified"] else "pending")
        if v_status in ("rejected", "suspended"):
            continue
        if approval_required and v_status != "verified":
            continue

        kw = float(r["charger_kw"])
        photo = r["photo_url"] or STATION_IMAGES[0]
        hosts.append({
            "station_id": r["station_id"],
            "name": r["name"],
            "lat": float(r["lat"]),
            "lng": float(r["lng"]),
            "total_slots": 1,
            "available_slots": 1 if r["host_status"] == "available" else 0,
            "fast_charger_count": 1 if kw >= 22 else 0,
            "charging_rate": kw,
            "charger_kw": kw,
            "connector_type": r["connector_type"],
            "pricing": "host",
            "price_per_kwh": float(r["price_per_kwh"]),
            "rating": float(r["rating"]),
            "rating_count": int(r["rating_count"]),
            "image": photo,
            "photo_url": r["photo_url"],
            "address": r["address"],
            "station_type": "host",
            "host_category": r["host_category"],
            "host_name": r["host_name"],
            "host_phone": _mask_phone(r["host_phone"]),
            "open_from": r["open_from"],
            "open_to": r["open_to"],
            "host_status": r["host_status"],
            "verified": bool(r["verified"]) and v_status == "verified",
            "verification_status": v_status,
            "source": "host",
            "can_book": True,
        })
    return hosts


def _get_all_stations(
    include_host: bool = True,
    now_ist: Optional[datetime] = None,
    user_lat: Optional[float] = None,
    user_lng: Optional[float] = None,
) -> List[dict]:
    with get_conn() as conn:
        _expire_stale_requests(conn)
        active_rows = conn.execute(
            """
            SELECT station_id, COUNT(*) AS cnt
            FROM bookings
            WHERE status IN ('CONFIRMED', 'PENDING', 'ACCEPTED', 'CHARGING')
            GROUP BY station_id
            """
        ).fetchall()
        active_counts = {r["station_id"]: int(r["cnt"]) for r in active_rows}
        rating_overrides = _get_public_rating_overrides(conn)
        public_list = _load_public_stations_raw(conn)
        hosts = _load_host_stations_raw(conn) if include_host else []

    in_test_mode = bool(os.environ.get("PYTEST_CURRENT_TEST"))
    enable_mvp_in_tests = os.environ.get("VOLTROUTE_ENABLE_INDIA_MVP", "").strip() == "1"

    external_live: List[dict] = []
    hide_seeded_dummy = os.environ.get("VOLTROUTE_HIDE_SEEDED_DUMMY", "").strip() == "1"
    hide_demo_hosts = False
    if user_lat is not None and user_lng is not None:
        external_live = _fetch_live_external_stations(user_lat, user_lng)
        dist_to_blr = _haversine(user_lat, user_lng, CITY_CENTER["lat"], CITY_CENTER["lng"])
        if dist_to_blr > 50.0 or (in_test_mode and len(external_live) > 0):
            hide_seeded_dummy = True
        if dist_to_blr > 50.0:
            hide_demo_hosts = True

    merged: List[dict] = []
    seen_coords: set[tuple[float, float]] = set()
    for s in public_list:
        sid = s["station_id"]
        if in_test_mode and not enable_mvp_in_tests and sid.startswith("MVP-"):
            continue
        if hide_seeded_dummy and sid in SEED_PUBLIC_IDS:
            continue
        if (
            user_lat is not None
            and user_lng is not None
            and sid.startswith("MVP-PUB-")
            and _haversine(user_lat, user_lng, s["lat"], s["lng"]) > 120.0
        ):
            continue
        copy = {**s}
        copy["available_slots"] = max(0, s["available_slots"] - active_counts.get(sid, 0))
        copy["is_open_now"] = True
        if sid in rating_overrides:
            avg_r, cnt = rating_overrides[sid]
            total_cnt = s["rating_count"] + cnt
            copy["rating"] = round((s["rating"] * s["rating_count"] + avg_r * cnt) / total_cnt, 1)
            copy["rating_count"] = total_cnt
        seen_coords.add((round(copy["lat"], 4), round(copy["lng"], 4)))
        merged.append(copy)

    for ext in external_live:
        coord = (round(ext["lat"], 4), round(ext["lng"], 4))
        if coord in seen_coords:
            continue
        seen_coords.add(coord)
        merged.append({**ext})

    for h in hosts:
        hsid = h["station_id"]
        if in_test_mode and not enable_mvp_in_tests and hsid.startswith("MVP-"):
            continue
        if hide_demo_hosts and hsid in DEMO_HOST_IDS:
            continue
        if (
            user_lat is not None
            and user_lng is not None
            and hsid.startswith("MVP-HST-")
            and _haversine(user_lat, user_lng, h["lat"], h["lng"]) > 120.0
        ):
            continue
        open_now = is_station_open_now(h["open_from"], h["open_to"], now_ist=now_ist)
        h["is_open_now"] = open_now
        if h["host_status"] != "available" or not open_now:
            continue
        h["available_slots"] = max(0, 1 - active_counts.get(hsid, 0))
        merged.append(h)

    return merged


def _enrich_station(station: dict, user_lat: float, user_lng: float, required_charge: float) -> dict:
    dist = _haversine(user_lat, user_lng, station["lat"], station["lng"])
    travel_time = (dist / 35.0) * 60.0
    if station["available_slots"] > 0:
        wait_time = 0.0
    else:
        wait_time = random.Random(hash(station["station_id"]) & 0xFFFFFFFF).uniform(8, 25)
    kw = max(float(station.get("charger_kw", station["charging_rate"])), 0.5)
    charging_time = (required_charge / kw) * 60.0
    est_cost = round(float(station["price_per_kwh"]) * required_charge, 2)
    out = {**station}
    out["charger_kw"] = kw
    out["is_slow_charger"] = kw < 11.0
    out["estimated_cost"] = est_cost
    out["source"] = station.get("source") or ("host" if station.get("station_type") == "host" else "voltroute")
    out["can_book"] = bool(station.get("can_book", True))
    out["distance_km"] = round(dist, 2)
    out["travel_time_min"] = round(travel_time, 1)
    out["wait_time_min"] = round(wait_time, 1)
    out["charging_time_min"] = round(charging_time, 1)
    out["last_resort_rescue"] = False
    out["emergency_note"] = None
    out["reason_tags"] = []
    return out


def _score_station(
    s: dict,
    battery_level: float,
    remaining_range: float,
    emergency: bool,
    weights: Optional[dict] = None,
) -> float:
    w = weights or DEFAULT_APP_SETTINGS["score_weights"]
    w_dist = float(w.get("distance", 1.5))
    w_time = float(w.get("time", 0.4))
    w_wait = float(w.get("wait", 0.8))
    w_cost = float(w.get("cost", 0.45))
    w_trust = float(w.get("trust", 1.0))

    dist = s["distance_km"]
    wait = s["wait_time_min"]
    travel = s["travel_time_min"]
    charge_t = s["charging_time_min"]
    rate = s["charger_kw"]

    fast_bonus = -10.0 if (s["fast_charger_count"] > 0 or rate >= 22.0) else 0.0
    avail_penalty = 0.0 if s["available_slots"] > 0 else 15.0
    urgency = max(0.0, (20.0 - battery_level)) * 1.2

    # Cost factor: cheaper price/kWh improves score
    cost_penalty = max(0.0, (float(s["price_per_kwh"]) - 12.0) * w_cost)

    # Trust factor: verified & well-rated boost, unverified / poorly rated penalized
    trust_base = -5.0 if s.get("verified") else 6.0
    if s["rating"] >= 4.3:
        trust_base -= 3.0
    elif s["rating"] < 3.5 and s.get("rating_count", 0) > 0:
        trust_base += 8.0
    trust_adj = trust_base * w_trust

    # Slow charger penalty in normal mode so slow hosts don't beat fast public chargers
    slow_penalty = 10.0 if (s.get("is_slow_charger") and not emergency) else 0.0

    if emergency:
        raw = (
            dist * (w_dist * 2.0)
            + travel * (w_time * 1.5)
            + fast_bonus
            - (rate * 0.12)
            + avail_penalty
            + urgency * 1.5
            + cost_penalty * 0.3
            + trust_adj * 0.5
        )
    else:
        raw = (
            dist * w_dist
            + travel * w_time
            + wait * w_wait
            + charge_t * (w_time * 0.45)
            + fast_bonus
            - (rate * 0.08)
            + avail_penalty
            + urgency
            + cost_penalty
            + trust_adj
            + slow_penalty
        )

    if dist > remaining_range:
        raw += 500.0
    return round(max(0.0, min(100.0, 100.0 - raw)), 1)


_CONNECTOR_COMPAT_MAP: Dict[str, set[str]] = {
    "ccs2": {"ccs2", "type2"},
    "type2": {"type2"},
    "bharat ac-001": {"bharat ac-001"},
    "15a socket": {"15a socket"},
}


def _is_connector_compatible(station_connector: str, vehicle_connector: Optional[str]) -> bool:
    if not vehicle_connector or not vehicle_connector.strip():
        return True
    vc = vehicle_connector.strip().lower()
    sc = (station_connector or "").strip().lower()
    if vc == sc:
        return True
    allowed = _CONNECTOR_COMPAT_MAP.get(vc)
    if allowed is not None:
        return sc in allowed
    return vc in sc or sc in vc


def _apply_ranking_and_tags(
    enriched: List[dict],
    battery_level: float,
    remaining_range: float,
    emergency: bool,
    weights: Optional[dict] = None,
    vehicle_connector_type: Optional[str] = None,
) -> List[dict]:
    for e in enriched:
        e["reachable"] = e["distance_km"] <= remaining_range
        e["compatible"] = _is_connector_compatible(e.get("connector_type", ""), vehicle_connector_type)
        e["score"] = _score_station(e, battery_level, remaining_range, emergency, weights=weights)

    any_public_reachable = any(e["station_type"] == "public" and e["reachable"] for e in enriched)
    reachable_hosts = [e for e in enriched if e["station_type"] == "host" and e["reachable"]]
    rescue_station_id = None

    if not any_public_reachable and reachable_hosts:
        if emergency:
            best_host = min(reachable_hosts, key=lambda x: (x["distance_km"], -x["score"]))
        else:
            best_host = max(reachable_hosts, key=lambda x: (x["score"], -x["distance_km"]))
        best_host["last_resort_rescue"] = True
        rescue_station_id = best_host["station_id"]

    if emergency:
        enriched.sort(
            key=lambda x: (
                x["station_id"] != rescue_station_id,
                not x["reachable"],
                not x["compatible"],
                not (x["fast_charger_count"] > 0 or x["charger_kw"] >= 22.0),
                x["distance_km"],
                -x["score"],
            )
        )
    else:
        enriched.sort(
            key=lambda x: (
                x["station_id"] != rescue_station_id,
                not x["reachable"],
                not x["compatible"],
                -x["score"],
            )
        )

    min_cost = min((e["estimated_cost"] for e in enriched), default=None)
    for idx, e in enumerate(enriched):
        tags: List[str] = []
        if e["last_resort_rescue"]:
            tags.append("Rescue option")
        if idx == 0 and e["reachable"]:
            tags.append("Top match")
        if e["station_type"] == "host" and e["verified"]:
            tags.append("Verified host")
        if e["is_open_now"]:
            tags.append("Open now")
        if min_cost is not None and e["estimated_cost"] == min_cost:
            tags.append("Cheapest")
        if e["is_slow_charger"]:
            tags.append("Slow charger")
        elif e["charger_kw"] >= 22.0:
            tags.append("Fast DC")
        e["reason_tags"] = tags

        if emergency and (e["is_slow_charger"] or (e["station_type"] == "host" and e["charger_kw"] < 22.0)):
            mins_30km = max(5, round((4.5 / max(e["charger_kw"], 1.0)) * 60.0))
            e["emergency_note"] = f"Slow charge: ~{mins_30km} min for +30 km"

    return enriched


def _find_station_record(station_id: str) -> Optional[dict]:
    if station_id in _EXT_STATION_REGISTRY:
        return dict(_EXT_STATION_REGISTRY[station_id])
    with get_conn() as conn:
        pub = conn.execute("SELECT * FROM public_stations WHERE station_id = ?", (station_id,)).fetchone()
        if pub:
            return {
                **dict(pub),
                "station_type": "public",
                "verification_status": "verified" if pub["status"] == "active" else pub["status"],
                "source": "voltroute",
                "can_book": True,
            }
        row = conn.execute("SELECT * FROM hosts_stations WHERE station_id = ?", (station_id,)).fetchone()
        if not row:
            return None
        kw = float(row["charger_kw"])
        return {
            "station_id": row["station_id"],
            "owner_user_id": row["owner_user_id"],
            "name": row["name"],
            "station_type": "host",
            "total_slots": 1,
            "charging_rate": kw,
            "charger_kw": kw,
            "price_per_kwh": float(row["price_per_kwh"]),
            "host_status": row["host_status"],
            "verification_status": row["verification_status"],
            "verified": bool(row["verified"]),
            "open_from": row["open_from"],
            "open_to": row["open_to"],
            "host_phone": row["host_phone"],
            "host_upi_id": row["host_upi_id"],
            "host_name": row["host_name"],
            "host_token": row["host_token"],
        }


def _parse_arrival_ist(expected_arrival: str) -> datetime:
    now_ist = datetime.now(IST)
    try:
        if "T" in expected_arrival:
            dt = datetime.fromisoformat(expected_arrival.replace("Z", "+00:00"))
            return dt.astimezone(IST) if dt.tzinfo else dt.replace(tzinfo=IST)
        hh, mm = expected_arrival.strip().split(":")[:2]
        return now_ist.replace(hour=int(hh), minute=int(mm), second=0, microsecond=0)
    except Exception:
        return now_ist + timedelta(minutes=15)


def _allocate_slot(conn, station_id: str, expected_arrival: str, charge_min: float, total_slots: int):
    _expire_stale_requests(conn)
    start_dt = _parse_arrival_ist(expected_arrival)
    end_dt = start_dt + timedelta(minutes=max(15, int(round(charge_min))))

    rows = conn.execute(
        """
        SELECT slot_number, start_time, end_time
        FROM bookings
        WHERE station_id = ? AND status IN ('CONFIRMED', 'PENDING', 'ACCEPTED', 'CHARGING')
        """,
        (station_id,),
    ).fetchall()

    used_slots = set()
    for r in rows:
        a_start = datetime.fromisoformat(r["start_time"])
        a_end = datetime.fromisoformat(r["end_time"])
        if not (end_dt <= a_start or start_dt >= a_end):
            used_slots.add(int(r["slot_number"]))

    free_slot = next((num for num in range(1, total_slots + 1) if num not in used_slots), None)
    if free_slot is None:
        raise HTTPException(
            status_code=409,
            detail="All charging bays at this station are busy for the selected time range.",
        )
    return free_slot, start_dt.isoformat(), end_dt.isoformat()


def _verify_host_owner(conn, station_id: str, user: dict, token: Optional[str] = None) -> dict:
    row = conn.execute("SELECT * FROM hosts_stations WHERE station_id = ?", (station_id,)).fetchone()
    if not row:
        raise HTTPException(status_code=404, detail="Host station not found")
    owner_uid = row["owner_user_id"]
    if owner_uid:
        if owner_uid != user["id"]:
            raise HTTPException(status_code=403, detail="Not authorized to manage this host station")
        return dict(row)
    # Legacy unclaimed host stations fall back to host_token only for authenticated users
    if token and row["host_token"] == token:
        return dict(row)
    raise HTTPException(status_code=403, detail="Not authorized to manage this host station")


# ---------------------------------------------------------------------------
# Public & Recommendation Endpoints
# ---------------------------------------------------------------------------

@api_router.get("/")
async def root():
    stations = _get_all_stations(include_host=True)
    return {"message": "Smart EV Charging Decision Engine", "stations": len(stations)}


@api_router.get("/geocode")
async def geocode_place(q: str, limit: int = 5):
    cleaned = q.strip()
    if len(cleaned) < 2:
        raise HTTPException(status_code=400, detail="Enter at least 2 characters to search a city or area.")
    safe_limit = max(1, min(10, limit))
    try:
        results = _geocode_nominatim(cleaned, limit=safe_limit)
        return {"query": cleaned, "results": results}
    except Exception as exc:
        logger.warning(f"Geocode lookup failed for {cleaned!r}: {exc}")
        raise HTTPException(status_code=503, detail="Location lookup service is temporarily unavailable.")


@api_router.get("/stations", response_model=List[StationOut])
async def list_stations(
    user_lat: float = CITY_CENTER["lat"],
    user_lng: float = CITY_CENTER["lng"],
    required_charge: float = 40.0,
    battery_level: float = 50.0,
    vehicle_range_km: float = 400.0,
    vehicle_connector_type: Optional[str] = None,
    include_host: bool = True,
    limit: int = 25,
):
    with get_conn() as conn:
        settings = get_app_settings(conn)
    remaining_range = (battery_level / 100.0) * vehicle_range_km
    emergency = battery_level < float(settings.get("emergency_battery_threshold", 15.0))
    candidates = _get_all_stations(
        include_host=include_host,
        user_lat=user_lat,
        user_lng=user_lng,
    )
    enriched = [_enrich_station(s, user_lat, user_lng, required_charge) for s in candidates]
    _apply_ranking_and_tags(
        enriched,
        battery_level,
        remaining_range,
        emergency,
        weights=settings.get("score_weights"),
        vehicle_connector_type=vehicle_connector_type,
    )
    enriched.sort(key=lambda x: x["distance_km"])
    return enriched[:limit]


@api_router.post("/recommend", response_model=RecommendResponse)
async def recommend(data: UserInput):
    with get_conn() as conn:
        settings = get_app_settings(conn)
    remaining_range = (data.battery_level / 100.0) * data.vehicle_range_km
    emergency = data.battery_level < float(settings.get("emergency_battery_threshold", 15.0))
    candidates = _get_all_stations(
        include_host=data.include_host,
        user_lat=data.user_lat,
        user_lng=data.user_lng,
    )
    enriched = [_enrich_station(s, data.user_lat, data.user_lng, data.required_charge) for s in candidates]
    _apply_ranking_and_tags(
        enriched,
        data.battery_level,
        remaining_range,
        emergency,
        weights=settings.get("score_weights"),
        vehicle_connector_type=data.vehicle_connector_type,
    )
    best = enriched[0] if enriched else None
    try:
        with get_conn() as conn:
            conn.execute(
                """
                INSERT INTO recommendation_events (
                    event_id, emergency_mode, remaining_range_km, best_station_id, is_rescue, created_at
                ) VALUES (?, ?, ?, ?, ?, ?)
                """,
                (
                    f"REC-{uuid.uuid4().hex[:8].upper()}",
                    1 if emergency else 0,
                    round(remaining_range, 1),
                    best["station_id"] if best else None,
                    1 if (best and best.get("last_resort_rescue")) else 0,
                    datetime.now(timezone.utc).isoformat(),
                ),
            )
    except Exception:
        pass
    return {
        "best": best,
        "ranked": enriched[:20],
        "emergency_mode": emergency,
        "remaining_range_km": round(remaining_range, 1),
    }


# ---------------------------------------------------------------------------
# Host ("Be a Mobile-Station") Endpoints
# ---------------------------------------------------------------------------

@api_router.post("/host/upload-photo")
async def upload_host_photo(
    request: Request,
    file: UploadFile = File(...),
    user: dict = Depends(get_current_user),
):
    ip = get_client_ip(request)
    upload_rate_limiter.consume(f"{ip}:{user['id']}", "Too many photo uploads. Please try again later.")

    raw = await file.read(MAX_PHOTO_UPLOAD_BYTES + 1)
    clean_bytes, mime_type, ext = validate_and_strip_image(raw, max_bytes=MAX_PHOTO_UPLOAD_BYTES)

    photo_id = f"PHO-{uuid.uuid4().hex[:10].upper()}"
    filename = f"PIC-{uuid.uuid4().hex[:16].upper()}.{ext}"
    b64_data = base64.b64encode(clean_bytes).decode("ascii")
    now_iso = datetime.now(timezone.utc).isoformat()

    with get_conn() as conn:
        conn.execute(
            """
            INSERT INTO host_photos (
                photo_id, filename, owner_user_id, station_id, mime_type, size_bytes, content_b64, created_at
            ) VALUES (?, ?, ?, NULL, ?, ?, ?, ?)
            """,
            (photo_id, filename, user["id"], mime_type, len(clean_bytes), b64_data, now_iso),
        )

    return {
        "photo_id": photo_id,
        "filename": filename,
        "mime_type": mime_type,
        "size_bytes": len(clean_bytes),
        "photo_url": f"/api/media/host-photos/{filename}",
    }


@api_router.get("/media/host-photos/{filename}")
async def serve_host_photo(filename: str):
    if not re.match(r"^PIC-[A-F0-9]{16}\.(jpg|png|webp)$", filename):
        raise HTTPException(status_code=400, detail="Invalid photo filename")
    with get_conn() as conn:
        row = conn.execute(
            """
            SELECT p.content_b64, p.mime_type, h.verification_status
            FROM host_photos p
            LEFT JOIN hosts_stations h ON h.station_id = p.station_id
            WHERE p.filename = ?
            """,
            (filename,),
        ).fetchone()
    if not row:
        raise HTTPException(status_code=404, detail="Photo not found")
    if row["verification_status"] in ("suspended", "rejected"):
        raise HTTPException(status_code=403, detail="Media unavailable")
    content = base64.b64decode(row["content_b64"])
    return Response(
        content=content,
        media_type=row["mime_type"],
        headers={
            "X-Content-Type-Options": "nosniff",
            "Content-Disposition": "inline",
            "Cache-Control": "public, max-age=86400",
        },
    )


@api_router.post("/host/register")
async def register_host(req: HostRegisterRequest, request: Request, user: dict = Depends(get_current_user)):
    ip = get_client_ip(request)
    host_register_rate_limiter.consume(f"{ip}:{user['id']}", "Too many host registration attempts.")
    verify_turnstile_token(req.cf_turnstile_response, ip, expected_action="host_register")

    if not (req.safety_earthing and req.safety_evse and req.safety_mcb and req.terms_accepted):
        raise HTTPException(
            status_code=400,
            detail="All safety checklist items and terms must be confirmed before registering.",
        )

    with get_conn() as conn:
        settings = get_app_settings(conn)
        max_home_kw = float(settings.get("max_home_kw", 3.3))
        if req.host_category == "home" and req.connector_type == "15A socket" and req.charger_kw > max_home_kw:
            raise HTTPException(
                status_code=400,
                detail=f"Normal 15A home sockets cannot exceed {max_home_kw} kW without a dedicated EVSE.",
            )

        station_id = f"HST-{uuid.uuid4().hex[:6].upper()}"
        host_token = generate_token()
        now_iso = datetime.now(timezone.utc).isoformat()

        conn.execute(
            """
            INSERT INTO hosts_stations (
                station_id, owner_user_id, name, host_category, host_name, host_phone, host_upi_id,
                lat, lng, address, price_per_kwh, open_from, open_to, host_status,
                charger_kw, connector_type, verified, verification_status,
                rating, rating_count, photo_url,
                safety_earthing, safety_evse, safety_mcb, terms_accepted, host_token, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'available', ?, ?, 0, 'pending', 4.5, 0, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                station_id, user["id"], req.name.strip(), req.host_category, req.host_name.strip(),
                req.host_phone, req.host_upi_id, req.lat, req.lng, req.address.strip(),
                req.price_per_kwh, req.open_from, req.open_to, req.charger_kw,
                req.connector_type, req.photo_url, int(req.safety_earthing),
                int(req.safety_evse), int(req.safety_mcb), int(req.terms_accepted),
                host_token, now_iso,
            ),
        )
        if req.photo_url and req.photo_url.startswith("/api/media/host-photos/"):
            fname = req.photo_url.rsplit("/", 1)[-1]
            conn.execute(
                "UPDATE host_photos SET station_id = ? WHERE filename = ? AND owner_user_id = ?",
                (station_id, fname, user["id"]),
            )
        cur_role = user.get("role") or "driver"
        if cur_role == "driver":
            conn.execute("UPDATE users SET role = 'both' WHERE id = ?", (user["id"],))

    return {
        "station_id": station_id,
        "owner_user_id": user["id"],
        "host_token": host_token,
        "name": req.name.strip(),
        "host_category": req.host_category,
        "host_phone": _mask_phone(req.host_phone),
        "price_per_kwh": req.price_per_kwh,
        "open_from": req.open_from,
        "open_to": req.open_to,
        "host_status": "available",
        "charger_kw": req.charger_kw,
        "connector_type": req.connector_type,
        "verified": False,
        "verification_status": "pending",
    }


@api_router.post("/host/login")
async def login_host(req: HostLoginRequest, request: Request, user: dict = Depends(get_current_user)):
    ip = get_client_ip(request)
    host_login_rate_limiter.check_allowed(f"{ip}:{user['id']}", "Too many host login attempts.")
    req_digits = re.sub(r"\D", "", req.host_phone)
    with get_conn() as conn:
        row = conn.execute(
            "SELECT * FROM hosts_stations WHERE station_id = ?", (req.station_id.strip(),)
        ).fetchone()
        if not row:
            host_login_rate_limiter.record_failure(f"{ip}:{user['id']}")
            raise HTTPException(status_code=404, detail="Host station not found")
        if row["owner_user_id"] and row["owner_user_id"] != user["id"]:
            host_login_rate_limiter.record_failure(f"{ip}:{user['id']}")
            raise HTTPException(status_code=403, detail="This station belongs to another VoltRoute account")
        stored_digits = re.sub(r"\D", "", row["host_phone"])
        if stored_digits != req_digits:
            host_login_rate_limiter.record_failure(f"{ip}:{user['id']}")
            raise HTTPException(status_code=403, detail="Phone number does not match this station")
        host_login_rate_limiter.clear(f"{ip}:{user['id']}")
        return {
            "station_id": row["station_id"],
            "host_token": row["host_token"],
            "name": row["name"],
            "host_status": row["host_status"],
        }


@api_router.get("/host/{station_id}")
async def get_host_dashboard(
    station_id: str,
    x_host_token: Optional[str] = Header(default=None),
    user: dict = Depends(get_current_user),
):
    with get_conn() as conn:
        host = _verify_host_owner(conn, station_id, user, x_host_token)
        _expire_stale_requests(conn)
        live_row = conn.execute(
            "SELECT session_id, billing_mode FROM sessions WHERE station_id = ? AND status = 'CHARGING' ORDER BY started_at DESC LIMIT 1",
            (station_id,),
        ).fetchone()
        live_session = None
        if live_row:
            if live_row["billing_mode"] == "wallet":
                live_payload = process_session_tick(conn, live_row["session_id"])
            else:
                live_payload = build_live_session_payload(conn, live_row["session_id"])
            if live_payload.get("status") == "CHARGING":
                drv = conn.execute(
                    "SELECT name FROM bookings WHERE booking_id = ?", (live_payload["booking_id"],)
                ).fetchone()
                first_name = (str(drv["name"] or "Driver").strip().split()[0]) if drv else "Driver"
                live_session = {
                    "session_id": live_payload["session_id"],
                    "booking_id": live_payload["booking_id"],
                    "driver_first_name": first_name,
                    "elapsed_seconds": live_payload["elapsed_seconds"],
                    "kwh_metered": live_payload["kwh_metered"],
                    "meter_label": live_payload["meter_label"],
                    "is_estimated": live_payload["is_estimated"],
                    "meter_mode": live_payload["meter_source"],
                    "billing_mode": live_payload["billing_mode"],
                    "price_per_kwh": live_payload["price_per_kwh"],
                    "cost_so_far_paise": live_payload["cost_so_far_paise"],
                    "warning": live_payload["warning"],
                    "auto_stop_pending": live_payload["auto_stop_pending"],
                    "started_at": live_payload["started_at"],
                }

        sessions = conn.execute(
            """
            SELECT s.*, b.name AS driver_name, b.expected_arrival, b.created_at AS booked_at
            FROM sessions s
            JOIN bookings b ON b.booking_id = s.booking_id
            WHERE s.station_id = ?
            ORDER BY s.created_at DESC
            """,
            (station_id,),
        ).fetchall()

        total_earnings = sum(float(s["amount"] or 0.0) for s in sessions if s["status"] == "COMPLETED")
        total_kwh = sum(float(s["kwh_delivered"] or 0.0) for s in sessions if s["status"] == "COMPLETED")
        completed_count = sum(1 for s in sessions if s["status"] == "COMPLETED")

        host_out = {k: v for k, v in host.items() if k != "host_token"}
        host_out["verified"] = bool(host_out["verified"])
        return {
            "station": host_out,
            "live_session": live_session,
            "earnings": {
                "total_amount": round(total_earnings, 2),
                "total_kwh": round(total_kwh, 2),
                "completed_sessions": completed_count,
            },
            "past_sessions": [dict(s) for s in sessions],
        }


@api_router.patch("/host/{station_id}")
async def update_host(
    station_id: str,
    req: HostUpdateRequest,
    x_host_token: Optional[str] = Header(default=None),
    user: dict = Depends(get_current_user),
):
    with get_conn() as conn:
        host = _verify_host_owner(conn, station_id, user, x_host_token)
        new_price = req.price_per_kwh if req.price_per_kwh is not None else host["price_per_kwh"]
        new_from = req.open_from if req.open_from is not None else host["open_from"]
        new_to = req.open_to if req.open_to is not None else host["open_to"]
        new_status = req.host_status if req.host_status is not None else host["host_status"]

        conn.execute(
            """
            UPDATE hosts_stations
            SET price_per_kwh = ?, open_from = ?, open_to = ?, host_status = ?
            WHERE station_id = ?
            """,
            (new_price, new_from, new_to, new_status, station_id),
        )
        return {
            "station_id": station_id,
            "price_per_kwh": new_price,
            "open_from": new_from,
            "open_to": new_to,
            "host_status": new_status,
        }


@api_router.get("/host/{station_id}/requests")
async def list_host_requests(
    station_id: str,
    x_host_token: Optional[str] = Header(default=None),
    user: dict = Depends(get_current_user),
):
    with get_conn() as conn:
        _verify_host_owner(conn, station_id, user, x_host_token)
        _expire_stale_requests(conn)
        rows = conn.execute(
            """
            SELECT b.*, s.session_id, s.status AS session_status, s.kwh_delivered, s.amount
            FROM bookings b
            LEFT JOIN sessions s ON s.booking_id = b.booking_id
            WHERE b.station_id = ?
            ORDER BY b.created_at DESC
            """,
            (station_id,),
        ).fetchall()

        now_utc = datetime.now(timezone.utc)
        expiry_sec = _request_expiry_seconds(conn)
        out = []
        for r in rows:
            item = dict(r)
            item.pop("activation_code", None)
            if item["status"] not in ("ACCEPTED", "CHARGING", "COMPLETED"):
                item["phone"] = mask_phone(item.get("phone"))
            if item["status"] == "PENDING":
                created_dt = datetime.fromisoformat(item["created_at"])
                elapsed = (now_utc - created_dt).total_seconds()
                item["seconds_remaining"] = max(0, int(expiry_sec - elapsed))
            else:
                item["seconds_remaining"] = 0
            out.append(item)
        return out


# ---------------------------------------------------------------------------
# Booking & Session Endpoints
# ---------------------------------------------------------------------------

def _booking_row_to_out(row: dict, reveal_host_phone: bool = False) -> dict:
    return {
        "booking_id": row["booking_id"],
        "station_id": row["station_id"],
        "station_name": row["station_name"],
        "station_type": row["station_type"],
        "booking_type": row.get("booking_type") or "booked",
        "user_id": row.get("user_id"),
        "name": row["name"],
        "phone": row["phone"],
        "slot_number": row["slot_number"],
        "start_time": row["start_time"],
        "end_time": row["end_time"],
        "status": row["status"],
        "created_at": row["created_at"],
        "expected_arrival": row["expected_arrival"],
        "driver_token": row.get("driver_token"),
        "host_phone": row.get("host_phone") if reveal_host_phone else None,
        "session_id": row.get("session_id"),
        "session_status": row.get("session_status"),
        "kwh_delivered": row.get("kwh_delivered"),
        "amount": row.get("amount"),
        "price_per_kwh": row.get("price_per_kwh"),
        "seconds_remaining": row.get("seconds_remaining"),
        "activation_code": row.get("activation_code"),
        "payment_status": row.get("payment_status"),
        "stop_reason": row.get("stop_reason"),
    }


@api_router.post("/book-slot", response_model=BookingOut)
async def book_slot(req: BookingRequest, request: Request, user: dict = Depends(get_current_user)):
    ip = get_client_ip(request)
    booking_rate_limiter.consume(f"{ip}:{user['id']}", "Too many booking requests. Please wait before trying again.")

    station = _find_station_record(req.station_id)
    if not station:
        raise HTTPException(status_code=404, detail="Station not found")
    if not station.get("can_book", True):
        raise HTTPException(
            status_code=400,
            detail="Online slot reservation is available for VoltRoute partner & host stations. Use Navigate to drive to this public station.",
        )

    if station["station_type"] == "public":
        if station.get("status", "active") != "active":
            raise HTTPException(status_code=409, detail="Station is currently inactive or under maintenance.")
    elif station["station_type"] == "host":
        v_status = station.get("verification_status") or ("verified" if station.get("verified") else "pending")
        if v_status in ("suspended", "rejected"):
            raise HTTPException(status_code=409, detail="Host station is currently suspended or unavailable.")
        if require_host_approval_enabled() and v_status != "verified":
            raise HTTPException(status_code=409, detail="Host station is pending admin verification.")
        if station["host_status"] != "available":
            raise HTTPException(status_code=409, detail="Host station is currently busy or paused.")
        if not is_station_open_now(station["open_from"], station["open_to"]):
            raise HTTPException(status_code=409, detail="Host station is currently closed.")

    driver_name = sanitize_text(req.name or user.get("name") or "", max_len=100) or ""
    driver_phone = sanitize_text(req.phone or user.get("phone") or "", max_len=25) or ""
    if not driver_name:
        raise HTTPException(status_code=400, detail="Driver name is required")
    phone_digits = re.sub(r"\D", "", driver_phone)
    if len(phone_digits) < 10 or len(phone_digits) > 15:
        raise HTTPException(status_code=400, detail="A valid 10–15 digit phone number is required to book a slot")

    user_id = user["id"]
    charge_min = (req.required_charge / max(station["charging_rate"], 1.0)) * 60.0
    booking_id = str(uuid.uuid4())
    now_iso = datetime.now(timezone.utc).isoformat()
    initial_status = "PENDING" if station["station_type"] == "host" else "CONFIRMED"
    activation_code = f"{secrets.randbelow(900000) + 100000:06d}" if initial_status == "CONFIRMED" else None

    with get_conn() as conn:
        settings = get_app_settings(conn)
        em_thresh = float(settings.get("emergency_battery_threshold", 15.0))
        expiry_sec = _request_expiry_seconds(conn)
        # Never trust frontend flags: derive emergency mode strictly from battery level vs threshold
        is_emergency = 1 if req.battery_level < em_thresh else 0
        is_rescue = 1 if (req.is_rescue and station["station_type"] == "host") else 0

        conn.execute(
            "UPDATE users SET last_seen_at = ? WHERE id = ?",
            (now_iso, user_id),
        )

        slot_number, start_iso, end_iso = _allocate_slot(
            conn, req.station_id, req.expected_arrival, charge_min, station["total_slots"]
        )
        conn.execute(
            """
            INSERT INTO bookings (
                booking_id, station_id, station_name, station_type, user_id, driver_token,
                name, phone, slot_number, start_time, end_time, status, booking_type,
                is_rescue, is_emergency, created_at,
                expected_arrival, required_charge, battery_level, activation_code
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                booking_id, station["station_id"], station["name"], station["station_type"],
                user_id, user_id, driver_name, driver_phone, slot_number,
                start_iso, end_iso, initial_status, req.booking_type,
                is_rescue, is_emergency, now_iso, req.expected_arrival,
                req.required_charge, req.battery_level, activation_code,
            ),
        )

    return {
        "booking_id": booking_id,
        "station_id": station["station_id"],
        "station_name": station["name"],
        "station_type": station["station_type"],
        "booking_type": req.booking_type,
        "user_id": user_id,
        "name": driver_name,
        "phone": driver_phone,
        "slot_number": slot_number,
        "start_time": start_iso,
        "end_time": end_iso,
        "status": initial_status,
        "created_at": now_iso,
        "expected_arrival": req.expected_arrival,
        "driver_token": user_id,
        "host_phone": None,
        "seconds_remaining": expiry_sec if initial_status == "PENDING" else None,
        "activation_code": activation_code,
    }


@api_router.get("/bookings", response_model=List[BookingOut])
async def list_bookings(user: dict = Depends(get_current_user)):
    uid = user["id"]
    with get_conn() as conn:
        _expire_stale_requests(conn)
        expiry_sec = _request_expiry_seconds(conn)
        rows = conn.execute(
            """
            SELECT b.*, h.host_phone AS raw_host_phone, h.price_per_kwh AS host_price,
                   s.session_id, s.status AS session_status, s.kwh_delivered, s.amount,
                   s.payment_status, s.stop_reason
            FROM bookings b
            LEFT JOIN hosts_stations h ON h.station_id = b.station_id
            LEFT JOIN sessions s ON s.booking_id = b.booking_id
            WHERE b.user_id = ? OR b.driver_token = ?
            ORDER BY b.created_at DESC
            """,
            (uid, uid),
        ).fetchall()

    now_utc = datetime.now(timezone.utc)
    result = []
    for r in rows:
        item = dict(r)
        reveal = item["station_type"] == "host" and item["status"] in ("ACCEPTED", "CHARGING", "COMPLETED")
        item["host_phone"] = item["raw_host_phone"] if reveal else None
        item["price_per_kwh"] = item["host_price"]
        if item["status"] == "PENDING":
            elapsed = (now_utc - datetime.fromisoformat(item["created_at"])).total_seconds()
            item["seconds_remaining"] = max(0, int(expiry_sec - elapsed))
        result.append(_booking_row_to_out(item, reveal_host_phone=reveal))
    return result


@api_router.get("/bookings/{booking_id}", response_model=BookingOut)
async def get_booking(
    booking_id: str,
    x_host_token: Optional[str] = Header(default=None),
    user: dict = Depends(get_current_user),
):
    uid = user["id"]
    with get_conn() as conn:
        _expire_stale_requests(conn)
        expiry_sec = _request_expiry_seconds(conn)
        row = conn.execute(
            """
            SELECT b.*, h.host_phone AS raw_host_phone, h.host_token AS raw_host_token,
                   h.owner_user_id AS host_owner_user_id, h.price_per_kwh AS host_price,
                   s.session_id, s.status AS session_status, s.kwh_delivered, s.amount,
                   s.payment_status, s.stop_reason
            FROM bookings b
            LEFT JOIN hosts_stations h ON h.station_id = b.station_id
            LEFT JOIN sessions s ON s.booking_id = b.booking_id
            WHERE b.booking_id = ?
            """,
            (booking_id,),
        ).fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="Booking not found")

        is_driver = row["user_id"] == uid or row["driver_token"] == uid
        is_host = (row["host_owner_user_id"] and row["host_owner_user_id"] == uid) or (
            row["host_owner_user_id"] is None and x_host_token and row["raw_host_token"] == x_host_token
        )
        if not (is_driver or is_host):
            raise HTTPException(status_code=403, detail="Not authorized to view this booking")

        item = dict(row)
        if not is_driver:
            item["activation_code"] = None
        reveal = item["station_type"] == "host" and item["status"] in ("ACCEPTED", "CHARGING", "COMPLETED")
        item["host_phone"] = item["raw_host_phone"] if reveal else None
        item["price_per_kwh"] = item["host_price"]
        if item["status"] == "PENDING":
            elapsed = (datetime.now(timezone.utc) - datetime.fromisoformat(item["created_at"])).total_seconds()
            item["seconds_remaining"] = max(0, int(expiry_sec - elapsed))
        return _booking_row_to_out(item, reveal_host_phone=reveal)


@api_router.delete("/bookings/{booking_id}")
async def cancel_booking(booking_id: str, user: dict = Depends(get_current_user)):
    uid = user["id"]
    with get_conn() as conn:
        row = conn.execute("SELECT * FROM bookings WHERE booking_id = ?", (booking_id,)).fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="Booking not found")
        if row["user_id"] != uid and row["driver_token"] != uid:
            raise HTTPException(status_code=403, detail="Not authorized to cancel this booking")
        if row["status"] in ("COMPLETED", "CANCELLED"):
            return {"ok": True, "status": row["status"]}

        conn.execute(
            "UPDATE bookings SET status = 'CANCELLED', responded_at = ?, cancelled_by = ? WHERE booking_id = ?",
            (datetime.now(timezone.utc).isoformat(), uid, booking_id),
        )
        conn.execute(
            "UPDATE sessions SET status = 'CANCELLED' WHERE booking_id = ? AND status = 'READY'",
            (booking_id,),
        )
    return {"ok": True}


@api_router.post("/bookings/{booking_id}/accept")
async def accept_booking(
    booking_id: str,
    x_host_token: Optional[str] = Header(default=None),
    user: dict = Depends(get_current_user),
):
    with get_conn() as conn:
        _expire_stale_requests(conn)
        row = conn.execute("SELECT * FROM bookings WHERE booking_id = ?", (booking_id,)).fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="Booking not found")
        host = _verify_host_owner(conn, row["station_id"], user, x_host_token)

        if row["status"] == "EXPIRED":
            raise HTTPException(status_code=409, detail="Request expired after 2 minutes")
        if row["status"] != "PENDING":
            raise HTTPException(status_code=409, detail=f"Cannot accept booking in status {row['status']}")

        now_iso = datetime.now(timezone.utc).isoformat()
        session_id = f"SES-{uuid.uuid4().hex[:8].upper()}"
        activation_code = f"{secrets.randbelow(900000) + 100000:06d}"
        conn.execute(
            "UPDATE bookings SET status = 'ACCEPTED', responded_at = ?, activation_code = ? WHERE booking_id = ?",
            (now_iso, activation_code, booking_id),
        )
        conn.execute(
            """
            INSERT INTO sessions (
                session_id, booking_id, station_id, user_id, driver_token, price_per_kwh, status, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, 'READY', ?)
            """,
            (
                session_id,
                booking_id,
                row["station_id"],
                row["user_id"],
                row["driver_token"],
                float(host["price_per_kwh"]),
                now_iso,
            ),
        )
    return {
        "ok": True,
        "booking_id": booking_id,
        "status": "ACCEPTED",
        "session_id": session_id,
    }


@api_router.post("/bookings/{booking_id}/decline")
async def decline_booking(
    booking_id: str,
    x_host_token: Optional[str] = Header(default=None),
    user: dict = Depends(get_current_user),
):
    with get_conn() as conn:
        _expire_stale_requests(conn)
        row = conn.execute("SELECT * FROM bookings WHERE booking_id = ?", (booking_id,)).fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="Booking not found")
        _verify_host_owner(conn, row["station_id"], user, x_host_token)

        if row["status"] == "EXPIRED":
            return {"ok": True, "booking_id": booking_id, "status": "EXPIRED"}
        if row["status"] != "PENDING":
            raise HTTPException(status_code=409, detail=f"Cannot decline booking in status {row['status']}")

        conn.execute(
            "UPDATE bookings SET status = 'DECLINED', responded_at = ? WHERE booking_id = ?",
            (datetime.now(timezone.utc).isoformat(), booking_id),
        )
    return {"ok": True, "booking_id": booking_id, "status": "DECLINED"}


@api_router.get("/wallet")
async def get_wallet(user: dict = Depends(get_current_user)):
    with get_conn() as conn:
        return get_wallet_summary(conn, user["id"])


@api_router.post("/wallet/topup")
async def wallet_topup(req: WalletTopupRequest, request: Request, user: dict = Depends(get_current_user)):
    ip = get_client_ip(request)
    wallet_rate_limiter.consume(f"topup:{ip}:{user['id']}", "Too many top-up requests. Please wait.")
    with get_conn() as conn:
        return topup_wallet(conn, user["id"], req.amount_paise, note=req.note)


@api_router.get("/wallet/transactions")
async def list_wallet_transactions(limit: int = 50, user: dict = Depends(get_current_user)):
    safe_limit = max(1, min(int(limit), 100))
    with get_conn() as conn:
        summary = get_wallet_summary(conn, user["id"], tx_limit=safe_limit)
    return {"transactions": summary["transactions"], "wallet_mode": summary["wallet_mode"]}


@api_router.post("/sessions/activate")
async def activate_session(
    req: ActivateSessionRequest,
    request: Request,
    user: dict = Depends(get_current_user),
):
    ip = get_client_ip(request)
    activate_rate_limiter.consume(f"activate:{ip}:{user['id']}", "Too many activation attempts. Please wait.")
    with get_conn() as conn:
        payload = activate_session_from_booking(
            conn,
            uid=user["id"],
            booking_id=req.booking_id,
            activation_code=req.activation_code,
        )
    return {"ok": True, **payload}


@api_router.get("/sessions/active")
async def get_active_session(request: Request, user: dict = Depends(get_current_user)):
    ip = get_client_ip(request)
    live_rate_limiter.consume(f"active:{ip}:{user['id']}", "Too many active-session polls.")
    uid = user["id"]
    with get_conn() as conn:
        row = conn.execute(
            "SELECT session_id, billing_mode FROM sessions WHERE user_id = ? AND status = 'CHARGING' ORDER BY started_at DESC LIMIT 1",
            (uid,),
        ).fetchone()
        if not row:
            return {"active": False, "session": None}
        if row["billing_mode"] == "wallet":
            payload = process_session_tick(conn, row["session_id"])
        else:
            payload = build_live_session_payload(conn, row["session_id"])
        return {"active": payload["status"] == "CHARGING", "session": payload}


@api_router.get("/sessions/{session_or_booking_id}/live")
async def get_live_session(
    session_or_booking_id: str,
    request: Request,
    x_host_token: Optional[str] = Header(default=None),
    user: dict = Depends(get_current_user),
):
    ip = get_client_ip(request)
    live_rate_limiter.consume(f"live:{ip}:{user['id']}", "Too many live session status requests.")
    uid = user["id"]
    with get_conn() as conn:
        sess = conn.execute(
            """
            SELECT s.*, h.owner_user_id AS host_owner_user_id, h.host_token AS raw_host_token
            FROM sessions s
            LEFT JOIN hosts_stations h ON h.station_id = s.station_id
            WHERE s.session_id = ? OR s.booking_id = ?
            """,
            (session_or_booking_id, session_or_booking_id),
        ).fetchone()
        if not sess:
            raise HTTPException(status_code=404, detail="Session not found")
        is_driver = sess["user_id"] == uid or sess["driver_token"] == uid
        is_host = (sess["host_owner_user_id"] and sess["host_owner_user_id"] == uid) or (
            sess["host_owner_user_id"] is None and x_host_token and sess["raw_host_token"] == x_host_token
        )
        if not (is_driver or is_host):
            raise HTTPException(status_code=403, detail="Not authorized to view this session")
        if sess["status"] == "CHARGING" and sess["billing_mode"] == "wallet":
            return process_session_tick(conn, sess["session_id"])
        return build_live_session_payload(conn, sess["session_id"])


@api_router.post("/sessions/{session_or_booking_id}/stop")
async def stop_session(
    session_or_booking_id: str,
    x_host_token: Optional[str] = Header(default=None),
    user: dict = Depends(get_current_user),
):
    uid = user["id"]
    with get_conn() as conn:
        sess = conn.execute(
            """
            SELECT s.*, h.owner_user_id AS host_owner_user_id, h.host_token AS raw_host_token
            FROM sessions s
            LEFT JOIN hosts_stations h ON h.station_id = s.station_id
            WHERE s.session_id = ? OR s.booking_id = ?
            """,
            (session_or_booking_id, session_or_booking_id),
        ).fetchone()
        if not sess:
            raise HTTPException(status_code=404, detail="Session not found")
        is_driver = sess["user_id"] == uid or sess["driver_token"] == uid
        is_host = (sess["host_owner_user_id"] and sess["host_owner_user_id"] == uid) or (
            sess["host_owner_user_id"] is None and x_host_token and sess["raw_host_token"] == x_host_token
        )
        if not (is_driver or is_host):
            raise HTTPException(status_code=403, detail="Not authorized to stop this session")
        if sess["status"] not in ("CHARGING", "READY", "COMPLETED"):
            raise HTTPException(status_code=409, detail=f"Session cannot stop from status {sess['status']}")
        if sess["status"] == "CHARGING" and sess["billing_mode"] == "wallet":
            process_session_tick(conn, sess["session_id"])
        reason = "driver_stop" if is_driver else "host_complete"
        settled = settle_session(conn, sess["session_id"], stop_reason=reason)
    return {"ok": True, **settled}


@api_router.post("/sessions/{session_or_booking_id}/start")
async def start_session(
    session_or_booking_id: str,
    x_host_token: Optional[str] = Header(default=None),
    user: dict = Depends(get_current_user),
):
    with get_conn() as conn:
        return start_session_from_host(
            conn,
            session_or_booking_id=session_or_booking_id,
            actor_user=user,
            x_host_token=x_host_token,
            verify_host_owner_fn=_verify_host_owner,
        )


@api_router.post("/sessions/{session_or_booking_id}/complete")
async def complete_session(
    session_or_booking_id: str,
    req: Optional[SessionCompleteRequest] = None,
    x_host_token: Optional[str] = Header(default=None),
    user: dict = Depends(get_current_user),
):
    with get_conn() as conn:
        sess = conn.execute(
            "SELECT * FROM sessions WHERE session_id = ? OR booking_id = ?",
            (session_or_booking_id, session_or_booking_id),
        ).fetchone()
        if not sess:
            raise HTTPException(status_code=404, detail="Session not found")
        _verify_host_owner(conn, sess["station_id"], user, x_host_token)

        if sess["status"] not in ("READY", "CHARGING"):
            raise HTTPException(status_code=409, detail=f"Session cannot complete from status {sess['status']}")

        settings = get_app_settings(conn)
        meter_mode = sess["meter_mode"] or resolve_meter_mode(settings)
        if sess["billing_mode"] == "wallet":
            if sess["status"] == "CHARGING":
                process_session_tick(conn, sess["session_id"])
            # Under simulated mode, server ignores client-sent kwh_delivered completely
            final_kwh = req.kwh_delivered if (req and meter_mode == "manual") else None
            if meter_mode == "manual" and final_kwh is None:
                raise HTTPException(status_code=422, detail="kwh_delivered is required in manual metering mode")
            settled = settle_session(conn, sess["session_id"], stop_reason="host_complete", final_kwh=final_kwh)
            return {
                "ok": True,
                "session_id": settled["session_id"],
                "status": "COMPLETED",
                "kwh_delivered": settled["kwh_delivered"],
                "price_per_kwh": settled["price_per_kwh"],
                "amount": round(settled["cost_so_far_paise"] / 100.0, 2),
                **settled,
            }

        if req is None or req.kwh_delivered is None:
            raise HTTPException(status_code=422, detail="kwh_delivered is required")
        settled = settle_session(
            conn,
            sess["session_id"],
            stop_reason="host_complete",
            final_kwh=float(req.kwh_delivered),
        )
    return {
        "ok": True,
        "session_id": settled["session_id"],
        "status": "COMPLETED",
        "kwh_delivered": settled["kwh_delivered"],
        "price_per_kwh": settled["price_per_kwh"],
        "amount": round(float(settled["kwh_delivered"]) * float(settled["price_per_kwh"]), 2),
    }


@api_router.get("/sessions/{session_or_booking_id}/pay")
async def get_session_upi_pay(
    session_or_booking_id: str,
    user: dict = Depends(get_current_user),
):
    uid = user["id"]
    with get_conn() as conn:
        sess = conn.execute(
            "SELECT * FROM sessions WHERE session_id = ? OR booking_id = ?",
            (session_or_booking_id, session_or_booking_id),
        ).fetchone()
        if not sess:
            raise HTTPException(status_code=404, detail="Session not found")
        if sess["user_id"] != uid and sess["driver_token"] != uid:
            raise HTTPException(status_code=403, detail="Not authorized to pay for this session")
        if sess["status"] != "COMPLETED":
            raise HTTPException(status_code=409, detail="Session must be completed before payment")

        host = conn.execute(
            "SELECT host_upi_id, host_name, name FROM hosts_stations WHERE station_id = ?",
            (sess["station_id"],),
        ).fetchone()
        if not host:
            raise HTTPException(status_code=404, detail="Host station not found")

        amount = float(sess["amount"] or 0.0)
        if sess["payment_status"] == "PAID_WALLET":
            return {
                "session_id": sess["session_id"],
                "already_paid": True,
                "payment_status": "PAID_WALLET",
                "amount": amount,
                "kwh_delivered": float(sess["kwh_delivered"] or 0.0),
                "host_name": host["host_name"],
                "station_name": host["name"],
                "upi_link": None,
            }

        pa = quote(host["host_upi_id"], safe="")
        pn = quote(host["host_name"], safe="")
        upi_link = f"upi://pay?pa={pa}&pn={pn}&am={amount:.2f}&tn=VoltRoute"
        conn.execute(
            "UPDATE sessions SET payment_status = 'INITIATED' WHERE session_id = ?",
            (sess["session_id"],),
        )
    return {
        "session_id": sess["session_id"],
        "already_paid": False,
        "payment_status": "INITIATED",
        "amount": amount,
        "kwh_delivered": float(sess["kwh_delivered"] or 0.0),
        "host_name": host["host_name"],
        "station_name": host["name"],
        "upi_link": upi_link,
    }


@api_router.post("/stations/{station_id}/rate")
async def rate_station(
    station_id: str,
    req: RatingRequest,
    request: Request,
    user: dict = Depends(get_current_user),
):
    ip = get_client_ip(request)
    feedback_rate_limiter.consume(f"rate:{ip}:{user['id']}", "Too many rating submissions.")
    uid = user["id"]
    station = _find_station_record(station_id)
    if not station:
        raise HTTPException(status_code=404, detail="Station not found")

    with get_conn() as conn:
        if req.booking_id:
            b = conn.execute("SELECT * FROM bookings WHERE booking_id = ?", (req.booking_id,)).fetchone()
            if not b or (b["user_id"] != uid and b["driver_token"] != uid) or b["station_id"] != station_id:
                raise HTTPException(status_code=403, detail="Not authorized to rate this booking")

        rating_id = str(uuid.uuid4())
        now_iso = datetime.now(timezone.utc).isoformat()
        conn.execute(
            """
            INSERT INTO ratings (rating_id, station_id, booking_id, user_id, driver_token, rating, comment, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (rating_id, station_id, req.booking_id, uid, uid, req.rating, req.comment, now_iso),
        )

        agg = conn.execute(
            "SELECT AVG(rating) AS avg_r, COUNT(*) AS cnt FROM ratings WHERE station_id = ?",
            (station_id,),
        ).fetchone()
        new_avg = round(float(agg["avg_r"]), 1)
        new_cnt = int(agg["cnt"])

        if station["station_type"] == "host":
            flagged = 1 if (new_cnt >= 3 and new_avg < 3.5) else 0
            flag_reason = f"Auto-flagged: low average rating ({new_avg}/5 across {new_cnt} ratings)" if flagged else None
            conn.execute(
                """
                UPDATE hosts_stations
                SET rating = ?, rating_count = ?,
                    flagged = CASE WHEN ? = 1 THEN 1 ELSE flagged END,
                    flag_reason = COALESCE(?, flag_reason)
                WHERE station_id = ?
                """,
                (new_avg, new_cnt, flagged, flag_reason, station_id),
            )

    return {"ok": True, "station_id": station_id, "rating": new_avg, "rating_count": new_cnt}


@api_router.post("/stations/{station_id}/report")
async def report_station(
    station_id: str,
    req: StationReportRequest,
    request: Request,
    user: dict = Depends(get_current_user),
):
    ip = get_client_ip(request)
    feedback_rate_limiter.consume(f"report:{ip}:{user['id']}", "Too many report submissions.")
    verify_turnstile_token(req.cf_turnstile_response, ip, expected_action="report")

    station = _find_station_record(station_id)
    if not station:
        raise HTTPException(status_code=404, detail="Station not found")
    uid = user["id"]
    report_id = f"RPT-{uuid.uuid4().hex[:8].upper()}"
    now_iso = datetime.now(timezone.utc).isoformat()
    with get_conn() as conn:
        conn.execute(
            """
            INSERT INTO reports (
                report_id, station_id, booking_id, user_id, driver_token, reporter_name, reason, details, status, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'open', ?)
            """,
            (
                report_id,
                station_id,
                req.booking_id,
                uid,
                uid,
                (req.reporter_name or user.get("name") or "EV Driver").strip(),
                req.reason.strip(),
                req.details.strip() if req.details else None,
                now_iso,
            ),
        )
    return {"ok": True, "report_id": report_id, "status": "open"}


# ---------------------------------------------------------------------------
# AI Explanation & Historical Analytics
# ---------------------------------------------------------------------------

def _heuristic_explanation(req: ExplainRequest) -> str:
    s = req.station
    parts = []
    if s.last_resort_rescue:
        parts.append(
            f"{s.name} is your best last-resort rescue option {s.distance_km} km away since no public stations are within your current range."
        )
    else:
        parts.append(
            f"{s.name} is {s.distance_km} km away (~{s.travel_time_min:.0f} min drive) with an estimated cost of ₹{s.estimated_cost:.0f} at ₹{s.price_per_kwh}/kWh."
        )

    if s.station_type == "host":
        trust_str = "verified host" if s.verified else "community host"
        parts.append(
            f"This {trust_str} ({s.host_category or 'host'}, rated {s.rating}/5) is open {s.open_from}–{s.open_to} IST with a {s.charger_kw} kW {s.connector_type} charger."
        )
    else:
        parts.append(
            f"It has {s.available_slots}/{s.total_slots} open bays, {s.fast_charger_count} fast chargers at {s.charger_kw} kW, and {s.wait_time_min:.0f} min predicted wait."
        )

    if req.emergency_mode and s.emergency_note:
        parts.append(f"Because battery is critically low ({req.battery_level}%), note: {s.emergency_note}.")
    elif req.emergency_mode:
        parts.append(f"Prioritized for your critical {req.battery_level}% battery level to ensure a safe, quick replenishment.")

    return " ".join(parts)


@api_router.post("/explain")
async def explain(req: ExplainRequest, request: Request):
    ip = get_client_ip(request)
    explain_rate_limiter.consume(ip, "Too many explanation requests. Please wait.")

    s = req.station
    # Authoritative DB check: replace unverified client station metadata when known on server,
    # and never pass unescaped PII (phones/UPI IDs) to third-party LLM providers.
    auth_station = _find_station_record(s.station_id)
    safe_name = sanitize_text(auth_station.get("name", s.name) if auth_station else s.name, max_len=120) or "Charging Station"
    safe_type = auth_station.get("station_type", s.station_type) if auth_station else s.station_type
    safe_price = float(auth_station.get("price_per_kwh", s.price_per_kwh)) if auth_station else float(s.price_per_kwh)
    safe_kw = float(auth_station.get("charger_kw", auth_station.get("charging_rate", s.charger_kw))) if auth_station else float(s.charger_kw)
    safe_conn = auth_station.get("connector_type", s.connector_type) if auth_station else s.connector_type
    safe_verified = bool(
        auth_station.get("verified", safe_type == "public") if auth_station else s.verified
    )
    safe_cat = auth_station.get("host_category") if auth_station else s.host_category
    safe_open_from = auth_station.get("open_from", s.open_from) if auth_station else s.open_from
    safe_open_to = auth_station.get("open_to", s.open_to) if auth_station else s.open_to
    safe_cost = round(safe_price * float(req.required_charge), 2)

    s_sanitized = s.model_copy(
        update={
            "name": safe_name,
            "station_type": safe_type,
            "price_per_kwh": safe_price,
            "estimated_cost": safe_cost,
            "charger_kw": safe_kw,
            "connector_type": safe_conn,
            "verified": safe_verified,
            "host_category": safe_cat,
            "open_from": safe_open_from,
            "open_to": safe_open_to,
        }
    )
    heuristic = _heuristic_explanation(req.model_copy(update={"station": s_sanitized}))
    if not GROQ_API_KEY:
        return {"explanation": heuristic, "source": "fallback"}

    client = AsyncGroq(api_key=GROQ_API_KEY)
    emergency_ctx = "Battery is CRITICALLY LOW (emergency mode). " if req.emergency_mode else ""
    host_ctx = ""
    if safe_type == "host":
        host_ctx = (
            f"\n- Host Station Category: {safe_cat}, Verified: {safe_verified}, "
            f"Open hours (IST): {safe_open_from}-{safe_open_to}, Rescue option: {s.last_resort_rescue}"
        )
    if s.emergency_note:
        host_ctx += f"\n- Emergency note: {sanitize_text(s.emergency_note, max_len=140)}"

    prompt = f"""You are an EV charging assistant. In 2-3 warm, practical sentences, explain why the recommended station is the best choice. Mention estimated cost, and if it is a host station mention its host/verified status, open hours, and rescue reasoning if applicable. Avoid bullet points.

Driver context:
- Battery: {req.battery_level}% {emergency_ctx}
- Required: {req.required_charge} kWh

Station:
- {safe_name} ({safe_type}), {s.distance_km} km ({s.travel_time_min:.0f} min)
- Cost: ₹{safe_price}/kWh (est. ₹{safe_cost:.0f})
- Slots: {s.available_slots}/{s.total_slots}, charger: {safe_kw} kW {safe_conn} (~{s.charging_time_min:.0f} min)
- Wait: {s.wait_time_min:.0f} min, rating {s.rating}/5{host_ctx}
"""
    try:
        resp = await client.chat.completions.create(
            model=GROQ_MODEL,
            messages=[
                {"role": "system", "content": "You are a concise, friendly EV charging advisor."},
                {"role": "user", "content": prompt},
            ],
            temperature=0.5,
            max_tokens=220,
        )
        return {"explanation": resp.choices[0].message.content.strip(), "source": "groq", "model": GROQ_MODEL}
    except Exception as e:
        logger.error("Groq error (%s)", type(e).__name__)
        return {"explanation": heuristic, "source": "fallback"}


def _load_csv_stats():
    path = ROOT_DIR / "data" / "ev_charging_patterns.csv"
    stats = {
        "total_sessions": 0, "charger_type_distribution": {}, "avg_duration_hours": 0,
        "avg_energy_kwh": 0, "avg_cost_usd": 0, "sessions_by_time_of_day": {},
        "sessions_by_day_of_week": {}, "top_locations": {}, "avg_rate_by_charger": {},
    }
    if not path.exists():
        return stats
    try:
        rows = list(csv.DictReader(path.open()))
        stats["total_sessions"] = len(rows)
        cc, tc, dc, lc = Counter(), Counter(), Counter(), Counter()
        rbc = defaultdict(list)
        durations, energies, costs = [], [], []
        for r in rows:
            ch = r.get("Charger Type", "").strip()
            if ch:
                cc[ch] += 1
                try:
                    rbc[ch].append(float(r.get("Charging Rate (kW)", 0) or 0))
                except ValueError:
                    pass
            tod = r.get("Time of Day", "").strip()
            if tod:
                tc[tod] += 1
            dow = r.get("Day of Week", "").strip()
            if dow:
                dc[dow] += 1
            loc = r.get("Charging Station Location", "").strip()
            if loc:
                lc[loc] += 1
            for key, bucket in (
                ("Charging Duration (hours)", durations),
                ("Energy Consumed (kWh)", energies),
                ("Charging Cost (USD)", costs),
            ):
                try:
                    bucket.append(float(r.get(key, 0) or 0))
                except ValueError:
                    pass
        stats["charger_type_distribution"] = dict(cc)
        stats["sessions_by_time_of_day"] = dict(tc)
        stats["sessions_by_day_of_week"] = dict(dc)
        stats["top_locations"] = dict(lc.most_common(5))
        stats["avg_duration_hours"] = round(sum(durations) / len(durations), 2) if durations else 0
        stats["avg_energy_kwh"] = round(sum(energies) / len(energies), 2) if energies else 0
        stats["avg_cost_usd"] = round(sum(costs) / len(costs), 2) if costs else 0
        stats["avg_rate_by_charger"] = {k: round(sum(v) / len(v), 2) if v else 0 for k, v in rbc.items()}
    except Exception as e:
        logger.error(f"CSV error: {e}")
    return stats


_CACHED_STATS = None


@api_router.get("/analytics")
async def analytics():
    global _CACHED_STATS
    if _CACHED_STATS is None:
        _CACHED_STATS = _load_csv_stats()
    return _CACHED_STATS


app.include_router(api_router)
app.include_router(auth_router)
app.include_router(profile_router)
app.include_router(privacy_router)
app.include_router(admin_router)

_prod_default_origins = "https://volt-route.vercel.app,https://volt-route.onrender.com"
_dev_default_origins = "http://localhost:3000,http://localhost:3005,http://127.0.0.1:3000,http://127.0.0.1:3005"
_default_cors = _prod_default_origins if is_production_env() else f"{_prod_default_origins},{_dev_default_origins}"

_raw_origins = [o.strip().rstrip("/") for o in os.environ.get("CORS_ORIGINS", _default_cors).split(",") if o.strip()]
_cors_origins = [o for o in _raw_origins if o != "*"]
for _vercel_env in ("VERCEL_URL", "VERCEL_BRANCH_URL", "VERCEL_PROJECT_PRODUCTION_URL"):
    _host = os.environ.get(_vercel_env, "").strip()
    if _host:
        _origin = f"https://{_host}".rstrip("/")
        if _origin not in _cors_origins:
            _cors_origins.append(_origin)
_render_ext = os.environ.get("RENDER_EXTERNAL_URL", "").strip().rstrip("/")
if _render_ext and _render_ext not in _cors_origins:
    _cors_origins.append(_render_ext)
if not _cors_origins:
    _cors_origins = [o for o in _default_cors.split(",")]


@app.middleware("http")
async def _security_and_csrf_middleware(request: Request, call_next):
    force_https = os.environ.get("FORCE_HTTPS_REDIRECT", "false").strip().lower() == "true"
    if force_https:
        proto = (request.headers.get("x-forwarded-proto") or request.url.scheme or "").lower()
        host_hdr = (request.headers.get("host") or "").lower()
        if proto == "http" and not host_hdr.startswith("127.0.0.1") and not host_hdr.startswith("localhost") and host_hdr != "testserver":
            https_url = str(request.url.replace(scheme="https"))
            return RedirectResponse(url=https_url, status_code=307)

    try:
        check_cookie_csrf(request, USER_COOKIE_NAME, _cors_origins)
    except HTTPException as csrf_exc:
        return JSONResponse(status_code=csrf_exc.status_code, content={"detail": csrf_exc.detail})

    response = await call_next(request)
    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    response.headers.setdefault("X-Frame-Options", "DENY")
    response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
    response.headers.setdefault("Permissions-Policy", "geolocation=(self), camera=(), microphone=()")
    if not request.url.path.startswith(("/docs", "/redoc")):
        response.headers.setdefault("Content-Security-Policy", "default-src 'self'; frame-ancestors 'none'; object-src 'none'")
    is_https = bool(
        is_production_env()
        or request.url.scheme == "https"
        or request.headers.get("x-forwarded-proto", "").lower() == "https"
    )
    if is_https:
        response.headers.setdefault("Strict-Transport-Security", "max-age=63072000; includeSubDomains; preload")
    return response


app.add_middleware(
    CORSMiddleware,
    allow_credentials=True,
    allow_origins=_cors_origins,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type", "X-Driver-Token", "X-Host-Token"],
)

if __name__ == "__main__":
    import uvicorn
    port = int(os.environ.get("PORT", 8000))
    bind_host = os.environ.get("HOST", "127.0.0.1")
    uvicorn_reload = os.environ.get("UVICORN_RELOAD", "false").strip().lower() == "true"
    uvicorn.run("server:app", host=bind_host, port=port, reload=uvicorn_reload)
