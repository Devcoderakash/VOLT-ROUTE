"""Secure Admin API router, JWT auth, IP rate-limiting, audit logging, and analytics."""
import csv
import io
import logging
import math
import os
import secrets
import uuid
from datetime import datetime, timedelta, timezone
from typing import Any, Literal, Optional

import jwt
from fastapi import APIRouter, Depends, Header, HTTPException, Query, Request
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field, field_validator

from db import (
    bootstrap_initial_admin,
    get_app_settings,
    get_conn,
    hash_password,
    record_audit_log,
    update_app_settings,
    verify_password,
)
from security import (
    SlidingRateLimiter,
    get_client_ip,
    is_production_env,
    sanitize_text,
    verify_turnstile_token,
)

logger = logging.getLogger("voltroute.admin")
admin_router = APIRouter(prefix="/api/admin", tags=["admin"])

JWT_ALGORITHM = "HS256"
JWT_EXPIRY_HOURS = 8
_EPHEMERAL_JWT_SECRET = secrets.token_hex(32)
_WARNED_ADMIN_SECRET = False


def _jwt_secret() -> str:
    global _WARNED_ADMIN_SECRET
    env_secret = os.environ.get("ADMIN_JWT_SECRET", "").strip()
    if env_secret:
        return env_secret
    if is_production_env() and not _WARNED_ADMIN_SECRET:
        _WARNED_ADMIN_SECRET = True
        logger.warning("ADMIN_JWT_SECRET is unset in production; using ephemeral process secret.")
    return _EPHEMERAL_JWT_SECRET


LoginRateLimiter = SlidingRateLimiter
login_rate_limiter = SlidingRateLimiter(max_attempts=5, window_sec=60, lockout_sec=120)
_client_ip = get_client_ip


def _create_admin_token(admin_row: dict) -> tuple[str, str]:
    now = datetime.now(timezone.utc)
    exp = now + timedelta(hours=JWT_EXPIRY_HOURS)
    payload = {
        "sub": admin_row["admin_id"],
        "email": admin_row["email"],
        "name": admin_row["name"],
        "role": admin_row["role"],
        "scope": "admin",
        "iat": int(now.timestamp()),
        "exp": int(exp.timestamp()),
    }
    token = jwt.encode(payload, _jwt_secret(), algorithm=JWT_ALGORITHM)
    return token, exp.isoformat()


def _check_admin_ip_allowlist(request: Request) -> None:
    raw = os.environ.get("ADMIN_ALLOWED_IPS", "").strip()
    if not raw:
        return
    allowed = {ip.strip() for ip in raw.split(",") if ip.strip()}
    client_ip = get_client_ip(request)
    if allowed and client_ip not in allowed:
        raise HTTPException(status_code=403, detail="Admin access is restricted to approved IP addresses.")


def require_admin(request: Request, authorization: Optional[str] = Header(default=None)) -> dict:
    _check_admin_ip_allowlist(request)
    if not authorization or not authorization.lower().startswith("bearer "):
        raise HTTPException(status_code=401, detail="Admin authentication required")
    token = authorization[7:].strip()
    if not token:
        raise HTTPException(status_code=401, detail="Admin authentication required")
    try:
        payload = jwt.decode(token, _jwt_secret(), algorithms=[JWT_ALGORITHM])
    except jwt.ExpiredSignatureError:
        raise HTTPException(status_code=401, detail="Admin session expired. Please sign in again.")
    except jwt.InvalidTokenError:
        raise HTTPException(status_code=401, detail="Invalid admin token")

    if payload.get("scope") != "admin" or payload.get("role") not in ("super_admin", "moderator"):
        raise HTTPException(status_code=403, detail="Insufficient admin privileges")

    with get_conn() as conn:
        row = conn.execute(
            "SELECT admin_id, email, name, role, created_at FROM admins WHERE admin_id = ?",
            (payload.get("sub"),),
        ).fetchone()
    if not row:
        raise HTTPException(status_code=401, detail="Admin account no longer exists")
    return dict(row)


def require_super_admin(admin: dict = Depends(require_admin)) -> dict:
    if admin.get("role") != "super_admin":
        raise HTTPException(status_code=403, detail="Super Admin role required for this action")
    return admin


# ---------------------------------------------------------------------------
# Request Schemas
# ---------------------------------------------------------------------------

class AdminLoginRequest(BaseModel):
    email: str = Field(..., min_length=3, max_length=150)
    password: str = Field(..., min_length=1, max_length=200)
    cf_turnstile_response: Optional[str] = Field(default=None, max_length=2048)


class ReasonBody(BaseModel):
    reason: Optional[str] = Field(None, max_length=400)

    @field_validator("reason")
    @classmethod
    def clean_reason(cls, v: Optional[str]) -> Optional[str]:
        return sanitize_text(v, max_len=400)


class RejectHostBody(BaseModel):
    reason: str = Field(..., min_length=3, max_length=400)

    @field_validator("reason")
    @classmethod
    def clean_reason(cls, v: str) -> str:
        return sanitize_text(v, max_len=400) or ""


class RequestInfoBody(BaseModel):
    note: str = Field(..., min_length=3, max_length=400)

    @field_validator("note")
    @classmethod
    def clean_note(cls, v: str) -> str:
        return sanitize_text(v, max_len=400) or ""


class AdminHostPatch(BaseModel):
    price_per_kwh: Optional[float] = Field(None, ge=1.0, le=100.0)
    price_cap: Optional[float] = Field(None, ge=1.0, le=200.0)
    charger_kw: Optional[float] = Field(None, ge=1.0, le=150.0)
    max_kw: Optional[float] = Field(None, ge=1.0, le=150.0)
    host_status: Optional[Literal["available", "busy", "paused"]] = None
    flagged: Optional[bool] = None
    flag_reason: Optional[str] = Field(None, max_length=300)


class PublicStationCreate(BaseModel):
    name: str = Field(..., min_length=2, max_length=120)
    lat: float = Field(..., ge=-90, le=90)
    lng: float = Field(..., ge=-180, le=180)
    address: str = Field(..., min_length=3, max_length=200)
    charger_kw: float = Field(..., ge=1.0, le=350.0)
    price_per_kwh: float = Field(..., ge=1.0, le=100.0)
    total_slots: int = Field(..., ge=1, le=50)
    available_slots: Optional[int] = Field(None, ge=0, le=50)
    fast_charger_count: Optional[int] = Field(None, ge=0, le=50)
    connector_type: str = Field("CCS2", min_length=2, max_length=40)
    pricing: Literal["peak", "off-peak"] = "off-peak"
    status: Literal["active", "inactive", "maintenance"] = "active"
    open_from: str = "00:00"
    open_to: str = "23:59"
    image: Optional[str] = None


class PublicStationPatch(BaseModel):
    name: Optional[str] = Field(None, min_length=2, max_length=120)
    lat: Optional[float] = Field(None, ge=-90, le=90)
    lng: Optional[float] = Field(None, ge=-180, le=180)
    address: Optional[str] = Field(None, min_length=3, max_length=200)
    charger_kw: Optional[float] = Field(None, ge=1.0, le=350.0)
    price_per_kwh: Optional[float] = Field(None, ge=1.0, le=100.0)
    total_slots: Optional[int] = Field(None, ge=1, le=50)
    available_slots: Optional[int] = Field(None, ge=0, le=50)
    fast_charger_count: Optional[int] = Field(None, ge=0, le=50)
    connector_type: Optional[str] = Field(None, min_length=2, max_length=40)
    pricing: Optional[Literal["peak", "off-peak"]] = None
    status: Optional[Literal["active", "inactive", "maintenance"]] = None


class ForceCompleteBody(BaseModel):
    kwh_delivered: float = Field(..., gt=0, le=200)


class ReportActionBody(BaseModel):
    action: Literal["dismiss", "warn", "suspend", "delete_comment"]
    note: Optional[str] = Field(None, max_length=400)
    rating_id: Optional[str] = None


class ScoreWeightsPatch(BaseModel):
    distance: Optional[float] = Field(None, ge=0.0, le=10.0)
    time: Optional[float] = Field(None, ge=0.0, le=10.0)
    wait: Optional[float] = Field(None, ge=0.0, le=10.0)
    cost: Optional[float] = Field(None, ge=0.0, le=10.0)
    trust: Optional[float] = Field(None, ge=0.0, le=10.0)


class SettingsPatch(BaseModel):
    platform_fee_percent: Optional[float] = Field(None, ge=0.0, le=30.0)
    max_home_kw: Optional[float] = Field(None, ge=1.0, le=22.0)
    request_expiry_minutes: Optional[float] = Field(None, ge=0.5, le=60.0)
    emergency_battery_threshold: Optional[float] = Field(None, ge=5.0, le=40.0)
    meter_mode: Optional[Literal["simulated", "manual", "ocpp"]] = None
    billing_tick_seconds: Optional[int] = Field(None, ge=2, le=120)
    min_start_balance_paise: Optional[int] = Field(None, ge=100, le=100000)
    preauth_hold_paise: Optional[int] = Field(None, ge=500, le=500000)
    low_balance_warning_minutes: Optional[float] = Field(None, ge=0.5, le=30.0)
    show_platform_fee_to_driver: Optional[bool] = None
    score_weights: Optional[ScoreWeightsPatch] = None


class WalletAdjustBody(BaseModel):
    delta_paise: int = Field(..., ge=-2000000, le=2000000)
    reason: str = Field(..., min_length=3, max_length=300)

    @field_validator("reason")
    @classmethod
    def clean_adjust_reason(cls, v: str) -> str:
        return sanitize_text(v, max_len=300) or "Manual admin adjustment"


class CreateAdminBody(BaseModel):
    email: str = Field(..., min_length=4, max_length=150)
    name: str = Field(..., min_length=2, max_length=80)
    password: str = Field(..., min_length=8, max_length=200)
    role: Literal["super_admin", "moderator"] = "moderator"


_SAFE_SORT_COLUMNS = {
    c: c
    for c in (
        "created_at",
        "rating",
        "price_per_kwh",
        "charger_kw",
        "name",
        "station_id",
        "total_slots",
        "b.created_at",
        "b.start_time",
        "b.status",
        "b.station_name",
        "s.created_at",
        "s.amount",
        "s.kwh_delivered",
        "s.status",
        "r.rating",
        "r.created_at",
        "rp.created_at",
        "rp.status",
        "u.created_at",
        "u.name",
        "COALESCE(u.last_login, u.last_seen_at, u.created_at)",
    )
}


def _paginate_query(
    conn,
    base_sql: str,
    count_sql: str,
    params: list[Any],
    sort_col: str,
    sort_dir: str,
    page: int,
    page_size: int,
) -> dict[str, Any]:
    total = int(conn.execute(count_sql, params).fetchone()[0])
    offset = (page - 1) * page_size
    safe_col = _SAFE_SORT_COLUMNS.get(sort_col, "created_at")
    direction = "ASC" if sort_dir.lower() == "asc" else "DESC"
    rows = conn.execute(
        f"{base_sql} ORDER BY {safe_col} {direction} LIMIT ? OFFSET ?",
        [*params, page_size, offset],
    ).fetchall()
    return {
        "items": [dict(r) for r in rows],
        "total": total,
        "page": page,
        "page_size": page_size,
        "total_pages": max(1, math.ceil(total / page_size)),
    }


def _safe_host_dict(row: Any, include_sensitive: bool = False) -> dict:
    d = dict(row)
    d.pop("host_token", None)
    d["verified"] = bool(d.get("verified"))
    d["flagged"] = bool(d.get("flagged"))
    d["safety_earthing"] = bool(d.get("safety_earthing"))
    d["safety_evse"] = bool(d.get("safety_evse"))
    d["safety_mcb"] = bool(d.get("safety_mcb"))
    d["terms_accepted"] = bool(d.get("terms_accepted"))
    if not include_sensitive:
        phone = d.get("host_phone") or ""
        digits = "".join(ch for ch in phone if ch.isdigit())
        d["host_phone_masked"] = f"{digits[:2]}****{digits[-4:]}" if len(digits) >= 6 else "****"
    return d


# ---------------------------------------------------------------------------
# Auth
# ---------------------------------------------------------------------------

@admin_router.post("/login")
def admin_login(req: AdminLoginRequest, request: Request):
    ip = get_client_ip(request)
    login_rate_limiter.check_allowed(ip)
    verify_turnstile_token(req.cf_turnstile_response, ip, expected_action="admin_login")

    email = req.email.strip().lower()
    with get_conn() as conn:
        bootstrap_initial_admin(conn)
        row = conn.execute("SELECT * FROM admins WHERE email = ?", (email,)).fetchone()

    if not row or not verify_password(req.password, row["password_hash"]):
        login_rate_limiter.record_failure(ip)
        raise HTTPException(status_code=401, detail="Invalid email or password")

    login_rate_limiter.clear(ip)
    admin_dict = {
        "admin_id": row["admin_id"],
        "email": row["email"],
        "name": row["name"],
        "role": row["role"],
    }
    token, exp_iso = _create_admin_token(admin_dict)
    return {
        "access_token": token,
        "token_type": "bearer",
        "expires_at": exp_iso,
        "expires_in_seconds": JWT_EXPIRY_HOURS * 3600,
        "admin": admin_dict,
    }


@admin_router.get("/me")
def admin_me(admin: dict = Depends(require_admin)):
    return admin


# ---------------------------------------------------------------------------
# Dashboard Stats & Analytics
# ---------------------------------------------------------------------------

@admin_router.get("/stats")
def admin_stats(_admin: dict = Depends(require_admin)):
    now_utc = datetime.now(timezone.utc)
    today_prefix = now_utc.date().isoformat()
    week_cutoff = (now_utc - timedelta(days=7)).isoformat()

    with get_conn() as conn:
        settings = get_app_settings(conn)
        fee_pct = float(settings["platform_fee_percent"])

        users_total = conn.execute("SELECT COUNT(*) FROM users WHERE is_deleted = 0").fetchone()[0]
        users_blocked = conn.execute(
            "SELECT COUNT(*) FROM users WHERE (is_blocked = 1 OR blocked = 1) AND is_deleted = 0"
        ).fetchone()[0]

        host_rows = conn.execute(
            "SELECT verification_status, COUNT(*) AS cnt FROM hosts_stations GROUP BY verification_status"
        ).fetchall()
        host_counts = {r["verification_status"]: int(r["cnt"]) for r in host_rows}
        hosts_total = sum(host_counts.values())
        hosts_flagged = conn.execute("SELECT COUNT(*) FROM hosts_stations WHERE flagged = 1").fetchone()[0]

        pub_rows = conn.execute("SELECT status, COUNT(*) AS cnt FROM public_stations GROUP BY status").fetchall()
        pub_counts = {r["status"]: int(r["cnt"]) for r in pub_rows}
        pub_total = sum(pub_counts.values())

        bookings_total = conn.execute("SELECT COUNT(*) FROM bookings").fetchone()[0]
        bookings_today = conn.execute(
            "SELECT COUNT(*) FROM bookings WHERE substr(created_at, 1, 10) = ?", (today_prefix,)
        ).fetchone()[0]
        bookings_week = conn.execute(
            "SELECT COUNT(*) FROM bookings WHERE created_at >= ?", (week_cutoff,)
        ).fetchone()[0]
        bookings_active = conn.execute(
            "SELECT COUNT(*) FROM bookings WHERE status IN ('CONFIRMED', 'PENDING', 'ACCEPTED', 'CHARGING')"
        ).fetchone()[0]
        bookings_walkin = conn.execute(
            "SELECT COUNT(*) FROM bookings WHERE booking_type = 'walk_in'"
        ).fetchone()[0]
        rescue_bookings = conn.execute(
            "SELECT COUNT(*) FROM bookings WHERE is_rescue = 1"
        ).fetchone()[0]
        emergency_bookings = conn.execute(
            "SELECT COUNT(*) FROM bookings WHERE is_emergency = 1"
        ).fetchone()[0]
        emergency_requests = conn.execute(
            "SELECT COUNT(*) FROM recommendation_events WHERE emergency_mode = 1"
        ).fetchone()[0]

        sess_rows = conn.execute("SELECT status, COUNT(*) AS cnt FROM sessions GROUP BY status").fetchall()
        sess_counts = {r["status"]: int(r["cnt"]) for r in sess_rows}
        sess_agg = conn.execute(
            """
            SELECT
                COALESCE(SUM(CASE WHEN status = 'COMPLETED' THEN kwh_delivered ELSE 0 END), 0.0) AS kwh,
                COALESCE(SUM(CASE WHEN status = 'COMPLETED' THEN amount ELSE 0 END), 0.0) AS gmv,
                COALESCE(SUM(CASE WHEN status = 'COMPLETED' THEN
                    CASE WHEN platform_fee > 0 THEN platform_fee ELSE amount * ? / 100.0 END
                ELSE 0 END), 0.0) AS fee
            FROM sessions
            """,
            (fee_pct,),
        ).fetchone()

        r_agg = conn.execute("SELECT AVG(rating) AS avg_r, COUNT(*) AS cnt FROM ratings").fetchone()
        if r_agg["cnt"] > 0 and r_agg["avg_r"] is not None:
            avg_rating = round(float(r_agg["avg_r"]), 2)
        else:
            h_avg = conn.execute("SELECT AVG(rating) AS avg_r FROM hosts_stations").fetchone()["avg_r"]
            avg_rating = round(float(h_avg or 4.5), 2)

        stuck_cutoff = (now_utc - timedelta(hours=2)).isoformat()
        stuck_sessions = conn.execute(
            "SELECT COUNT(*) FROM sessions WHERE status = 'CHARGING' AND COALESCE(started_at, created_at) <= ?",
            (stuck_cutoff,),
        ).fetchone()[0]
        open_reports = conn.execute("SELECT COUNT(*) FROM reports WHERE status = 'open'").fetchone()[0]

        feed_rows = conn.execute(
            """
            SELECT b.booking_id, b.station_id, b.station_name, b.station_type, b.name AS driver_name,
                   b.status, b.booking_type, b.is_rescue, b.is_emergency, b.created_at,
                   s.session_id, s.status AS session_status, s.kwh_delivered, s.amount, s.payment_status
            FROM bookings b
            LEFT JOIN sessions s ON s.booking_id = b.booking_id
            ORDER BY b.created_at DESC
            LIMIT 12
            """
        ).fetchall()

    return {
        "users": {"total": users_total, "blocked": users_blocked},
        "hosts": {
            "total": hosts_total,
            "pending": host_counts.get("pending", 0),
            "verified": host_counts.get("verified", 0),
            "rejected": host_counts.get("rejected", 0),
            "suspended": host_counts.get("suspended", 0),
            "flagged": hosts_flagged,
        },
        "public_stations": {
            "total": pub_total,
            "active": pub_counts.get("active", 0),
            "inactive": pub_total - pub_counts.get("active", 0),
        },
        "bookings": {
            "total": bookings_total,
            "today": bookings_today,
            "week": bookings_week,
            "active": bookings_active,
            "walk_in": bookings_walkin,
            "emergency": emergency_bookings,
            "rescue": rescue_bookings,
        },
        "sessions": {
            "total": sum(sess_counts.values()),
            "ready": sess_counts.get("READY", 0),
            "charging": sess_counts.get("CHARGING", 0),
            "completed": sess_counts.get("COMPLETED", 0),
        },
        "total_kwh_delivered": round(float(sess_agg["kwh"]), 2),
        "total_revenue_gmv": round(float(sess_agg["gmv"]), 2),
        "platform_fee_earned": round(float(sess_agg["fee"]), 2),
        "average_rating": avg_rating,
        "emergency_mode_requests": max(emergency_requests, emergency_bookings),
        "rescue_bookings": rescue_bookings,
        "alerts": {
            "pending_hosts": host_counts.get("pending", 0),
            "flagged_low_rated_hosts": hosts_flagged,
            "stuck_sessions": stuck_sessions,
            "open_reports": open_reports,
        },
        "live_feed": [dict(r) for r in feed_rows],
    }


@admin_router.get("/analytics")
def admin_analytics(_admin: dict = Depends(require_admin)):
    with get_conn() as conn:
        settings = get_app_settings(conn)
        fee_pct = float(settings["platform_fee_percent"])

        b_rows = conn.execute(
            """
            SELECT b.created_at, b.station_id, b.station_name, b.station_type,
                   s.status AS sess_status, s.kwh_delivered, s.amount, s.platform_fee
            FROM bookings b
            LEFT JOIN sessions s ON s.booking_id = b.booking_id
            ORDER BY b.created_at ASC
            """
        ).fetchall()

        hourly = {f"{h:02d}": 0 for h in range(24)}
        daily: dict[str, dict[str, Any]] = {}
        station_agg: dict[str, dict[str, Any]] = {}

        for r in b_rows:
            ts = r["created_at"]
            try:
                dt = datetime.fromisoformat(ts)
                hr = f"{dt.hour:02d}"
                hourly[hr] = hourly.get(hr, 0) + 1
                day = dt.date().isoformat()
            except Exception:
                day = ts[:10]

            d_entry = daily.setdefault(day, {"date": day, "bookings": 0, "gmv": 0.0, "platform_fee": 0.0, "kwh": 0.0})
            d_entry["bookings"] += 1

            s_entry = station_agg.setdefault(
                r["station_id"],
                {
                    "station_id": r["station_id"],
                    "name": r["station_name"],
                    "station_type": r["station_type"],
                    "bookings": 0,
                    "kwh": 0.0,
                    "revenue": 0.0,
                },
            )
            s_entry["bookings"] += 1

            if r["sess_status"] == "COMPLETED":
                amt = float(r["amount"] or 0.0)
                kwh = float(r["kwh_delivered"] or 0.0)
                fee = float(r["platform_fee"] or 0.0) or round(amt * fee_pct / 100.0, 2)
                d_entry["gmv"] = round(d_entry["gmv"] + amt, 2)
                d_entry["platform_fee"] = round(d_entry["platform_fee"] + fee, 2)
                d_entry["kwh"] = round(d_entry["kwh"] + kwh, 2)
                s_entry["kwh"] = round(s_entry["kwh"] + kwh, 2)
                s_entry["revenue"] = round(s_entry["revenue"] + amt, 2)

        cat_rows = conn.execute(
            "SELECT host_category AS category, COUNT(*) AS count FROM hosts_stations GROUP BY host_category"
        ).fetchall()

        heat_rows = conn.execute(
            """
            SELECT p.station_id, p.name, p.lat, p.lng, 'public' AS station_type,
                   COUNT(b.booking_id) AS bookings_cnt
            FROM public_stations p
            LEFT JOIN bookings b ON b.station_id = p.station_id
            GROUP BY p.station_id
            UNION ALL
            SELECT h.station_id, h.name, h.lat, h.lng, 'host' AS station_type,
                   COUNT(b.booking_id) AS bookings_cnt
            FROM hosts_stations h
            LEFT JOIN bookings b ON b.station_id = h.station_id
            GROUP BY h.station_id
            """
        ).fetchall()

    daily_list = sorted(daily.values(), key=lambda x: x["date"])[-14:]
    top_stations = sorted(station_agg.values(), key=lambda x: (-x["bookings"], -x["revenue"]))[:8]

    return {
        "bookings_per_hour": [{"hour": f"{h}:00", "count": hourly[h]} for h in sorted(hourly)],
        "bookings_per_day": [{"date": d["date"], "count": d["bookings"], "revenue": d["gmv"]} for d in daily_list],
        "revenue_over_time": daily_list,
        "top_stations": top_stations,
        "host_category_share": [dict(r) for r in cat_rows],
        "demand_heat_points": [
            {**dict(r), "intensity": max(1, int(r["bookings_cnt"]) + 1)} for r in heat_rows
        ],
    }


# ---------------------------------------------------------------------------
# Hosts & Stations Map / Moderation / CRUD
# ---------------------------------------------------------------------------

@admin_router.get("/map-stations")
def admin_map_stations(_admin: dict = Depends(require_admin)):
    with get_conn() as conn:
        pubs = conn.execute("SELECT * FROM public_stations").fetchall()
        hosts = conn.execute("SELECT * FROM hosts_stations").fetchall()

    out = []
    for p in pubs:
        out.append({
            "station_id": p["station_id"],
            "name": p["name"],
            "lat": p["lat"],
            "lng": p["lng"],
            "station_type": "public",
            "status": p["status"],
            "charger_kw": p["charger_kw"],
            "price_per_kwh": p["price_per_kwh"],
            "address": p["address"],
            "verified": True,
        })
    for h in hosts:
        out.append({
            "station_id": h["station_id"],
            "name": h["name"],
            "lat": h["lat"],
            "lng": h["lng"],
            "station_type": "host",
            "host_category": h["host_category"],
            "status": h["verification_status"],
            "host_status": h["host_status"],
            "charger_kw": h["charger_kw"],
            "price_per_kwh": h["price_per_kwh"],
            "address": h["address"],
            "verified": bool(h["verified"]),
        })
    return out


@admin_router.get("/hosts")
def list_admin_hosts(
    status: Optional[str] = None,
    category: Optional[str] = None,
    verified: Optional[bool] = None,
    flagged: Optional[bool] = None,
    search: Optional[str] = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    sort_by: Literal["created_at", "rating", "price_per_kwh", "charger_kw", "name"] = "created_at",
    sort_dir: Literal["asc", "desc"] = "desc",
    _admin: dict = Depends(require_admin),
):
    where = ["1=1"]
    params: list[Any] = []
    if status and status != "all":
        where.append("verification_status = ?")
        params.append(status)
    if category and category != "all":
        where.append("host_category = ?")
        params.append(category)
    if verified is not None:
        where.append("verified = ?")
        params.append(1 if verified else 0)
    if flagged is not None:
        where.append("flagged = ?")
        params.append(1 if flagged else 0)
    if search and search.strip():
        q = f"%{search.strip()}%"
        where.append("(name LIKE ? OR host_name LIKE ? OR address LIKE ? OR station_id LIKE ?)")
        params.extend([q, q, q, q])

    where_sql = " AND ".join(where)
    with get_conn() as conn:
        res = _paginate_query(
            conn,
            f"SELECT * FROM hosts_stations WHERE {where_sql}",
            f"SELECT COUNT(*) FROM hosts_stations WHERE {where_sql}",
            params,
            sort_by,
            sort_dir,
            page,
            page_size,
        )
    res["items"] = [_safe_host_dict(r) for r in res["items"]]
    return res


@admin_router.get("/hosts/{station_id}")
def get_admin_host_detail(station_id: str, _admin: dict = Depends(require_admin)):
    with get_conn() as conn:
        row = conn.execute("SELECT * FROM hosts_stations WHERE station_id = ?", (station_id,)).fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="Host station not found")
        sessions = conn.execute(
            """
            SELECT s.*, b.name AS driver_name, b.booking_type, b.expected_arrival
            FROM sessions s
            LEFT JOIN bookings b ON b.booking_id = s.booking_id
            WHERE s.station_id = ?
            ORDER BY s.created_at DESC
            LIMIT 50
            """,
            (station_id,),
        ).fetchall()
        ratings = conn.execute(
            "SELECT * FROM ratings WHERE station_id = ? ORDER BY created_at DESC LIMIT 50",
            (station_id,),
        ).fetchall()
        reports = conn.execute(
            "SELECT * FROM reports WHERE station_id = ? ORDER BY created_at DESC LIMIT 50",
            (station_id,),
        ).fetchall()

    return {
        "host": _safe_host_dict(row, include_sensitive=True),
        "sessions": [dict(s) for s in sessions],
        "ratings": [dict(r) for r in ratings],
        "reports": [dict(r) for r in reports],
    }


def _transition_host_verification(
    station_id: str,
    admin: dict,
    action: str,
    verification_status: str,
    verified: int,
    reason: Optional[str] = None,
    info_note: Optional[str] = None,
) -> dict:
    now = datetime.now(timezone.utc).isoformat()
    with get_conn() as conn:
        row = conn.execute("SELECT * FROM hosts_stations WHERE station_id = ?", (station_id,)).fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="Host station not found")
        before = {"verification_status": row["verification_status"], "verified": bool(row["verified"]), "rejection_reason": row["rejection_reason"]}

        verified_at = now if verified == 1 else row["verified_at"]
        verified_by = admin["email"] if verified == 1 else row["verified_by"]

        conn.execute(
            """
            UPDATE hosts_stations
            SET verified = ?, verification_status = ?, rejection_reason = ?,
                verified_at = ?, verified_by = ?, info_request_note = ?
            WHERE station_id = ?
            """,
            (verified, verification_status, reason, verified_at, verified_by, info_note, station_id),
        )
        updated = conn.execute("SELECT * FROM hosts_stations WHERE station_id = ?", (station_id,)).fetchone()
        after = {"verification_status": updated["verification_status"], "verified": bool(updated["verified"]), "rejection_reason": updated["rejection_reason"], "info_request_note": updated["info_request_note"]}
        record_audit_log(conn, admin["admin_id"], admin["email"], action, "host", station_id, before, after)
    return {"ok": True, "host": _safe_host_dict(updated, include_sensitive=True)}


@admin_router.post("/hosts/{station_id}/verify")
def admin_verify_host(station_id: str, admin: dict = Depends(require_admin)):
    return _transition_host_verification(station_id, admin, "verify_host", "verified", 1, reason=None, info_note=None)


@admin_router.post("/hosts/{station_id}/reject")
def admin_reject_host(station_id: str, body: RejectHostBody, admin: dict = Depends(require_admin)):
    return _transition_host_verification(station_id, admin, "reject_host", "rejected", 0, reason=body.reason.strip())


@admin_router.post("/hosts/{station_id}/suspend")
def admin_suspend_host(station_id: str, body: Optional[ReasonBody] = None, admin: dict = Depends(require_admin)):
    reason = body.reason.strip() if body and body.reason else "Suspended by administrator"
    return _transition_host_verification(station_id, admin, "suspend_host", "suspended", 0, reason=reason)


@admin_router.post("/hosts/{station_id}/unsuspend")
def admin_unsuspend_host(station_id: str, admin: dict = Depends(require_admin)):
    with get_conn() as conn:
        row = conn.execute("SELECT verified_at FROM hosts_stations WHERE station_id = ?", (station_id,)).fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="Host station not found")
        was_verified = bool(row["verified_at"])
    target_status = "verified" if was_verified else "pending"
    return _transition_host_verification(station_id, admin, "unsuspend_host", target_status, 1 if was_verified else 0, reason=None)


@admin_router.post("/hosts/{station_id}/request-info")
def admin_request_host_info(station_id: str, body: RequestInfoBody, admin: dict = Depends(require_admin)):
    return _transition_host_verification(
        station_id, admin, "request_host_info", "pending", 0, reason=None, info_note=body.note.strip()
    )


@admin_router.patch("/hosts/{station_id}")
def admin_patch_host(station_id: str, body: AdminHostPatch, admin: dict = Depends(require_admin)):
    with get_conn() as conn:
        row = conn.execute("SELECT * FROM hosts_stations WHERE station_id = ?", (station_id,)).fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="Host station not found")
        before = {k: row[k] for k in ("price_per_kwh", "price_cap", "charger_kw", "max_kw", "host_status", "flagged", "flag_reason")}

        price_cap = body.price_cap if body.price_cap is not None else row["price_cap"]
        new_price = body.price_per_kwh if body.price_per_kwh is not None else float(row["price_per_kwh"])
        if price_cap is not None and new_price > float(price_cap):
            new_price = float(price_cap)

        max_kw = body.max_kw if body.max_kw is not None else row["max_kw"]
        new_kw = body.charger_kw if body.charger_kw is not None else float(row["charger_kw"])
        if max_kw is not None and new_kw > float(max_kw):
            new_kw = float(max_kw)

        new_status = body.host_status if body.host_status is not None else row["host_status"]
        new_flagged = int(body.flagged) if body.flagged is not None else row["flagged"]
        new_flag_reason = body.flag_reason if body.flag_reason is not None else (None if body.flagged is False else row["flag_reason"])

        conn.execute(
            """
            UPDATE hosts_stations
            SET price_per_kwh = ?, price_cap = ?, charger_kw = ?, max_kw = ?,
                host_status = ?, flagged = ?, flag_reason = ?
            WHERE station_id = ?
            """,
            (new_price, price_cap, new_kw, max_kw, new_status, new_flagged, new_flag_reason, station_id),
        )
        updated = conn.execute("SELECT * FROM hosts_stations WHERE station_id = ?", (station_id,)).fetchone()
        after = {k: updated[k] for k in ("price_per_kwh", "price_cap", "charger_kw", "max_kw", "host_status", "flagged", "flag_reason")}
        record_audit_log(conn, admin["admin_id"], admin["email"], "update_host", "host", station_id, before, after)
    return {"ok": True, "host": _safe_host_dict(updated, include_sensitive=True)}


# ---------------------------------------------------------------------------
# Public Stations CRUD
# ---------------------------------------------------------------------------

@admin_router.get("/stations")
def list_admin_public_stations(
    status: Optional[str] = None,
    search: Optional[str] = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    sort_by: Literal["station_id", "name", "charger_kw", "price_per_kwh", "rating", "total_slots"] = "station_id",
    sort_dir: Literal["asc", "desc"] = "asc",
    _admin: dict = Depends(require_admin),
):
    where = ["1=1"]
    params: list[Any] = []
    if status and status != "all":
        where.append("status = ?")
        params.append(status)
    if search and search.strip():
        q = f"%{search.strip()}%"
        where.append("(name LIKE ? OR address LIKE ? OR station_id LIKE ?)")
        params.extend([q, q, q])
    where_sql = " AND ".join(where)
    with get_conn() as conn:
        return _paginate_query(
            conn,
            f"SELECT * FROM public_stations WHERE {where_sql}",
            f"SELECT COUNT(*) FROM public_stations WHERE {where_sql}",
            params,
            sort_by,
            sort_dir,
            page,
            page_size,
        )


@admin_router.post("/stations")
def create_admin_public_station(body: PublicStationCreate, admin: dict = Depends(require_admin)):
    station_id = f"ST-{uuid.uuid4().hex[:6].upper()}"
    avail = body.total_slots if body.available_slots is None else min(body.available_slots, body.total_slots)
    fast = (1 if body.charger_kw >= 22 else 0) if body.fast_charger_count is None else min(body.fast_charger_count, body.total_slots)
    image = body.image or "https://images.pexels.com/photos/31960307/pexels-photo-31960307.jpeg?auto=compress&cs=tinysrgb&dpr=2&h=650&w=940"
    now = datetime.now(timezone.utc).isoformat()

    with get_conn() as conn:
        conn.execute(
            """
            INSERT INTO public_stations (
                station_id, name, lat, lng, total_slots, available_slots, fast_charger_count,
                charging_rate, charger_kw, connector_type, pricing, price_per_kwh,
                rating, rating_count, image, address, status, open_from, open_to, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 4.5, 0, ?, ?, ?, ?, ?, ?)
            """,
            (
                station_id, body.name.strip(), body.lat, body.lng, body.total_slots, avail, fast,
                body.charger_kw, body.charger_kw, body.connector_type, body.pricing, body.price_per_kwh,
                image, body.address.strip(), body.status, body.open_from, body.open_to, now,
            ),
        )
        created = dict(conn.execute("SELECT * FROM public_stations WHERE station_id = ?", (station_id,)).fetchone())
        record_audit_log(conn, admin["admin_id"], admin["email"], "create_public_station", "public_station", station_id, None, created)
    return {"ok": True, "station": created}


@admin_router.patch("/stations/{station_id}")
def update_admin_public_station(station_id: str, body: PublicStationPatch, admin: dict = Depends(require_admin)):
    with get_conn() as conn:
        row = conn.execute("SELECT * FROM public_stations WHERE station_id = ?", (station_id,)).fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="Public station not found")
        before = dict(row)

        fields = body.model_dump(exclude_unset=True)
        if "charger_kw" in fields and fields["charger_kw"] is not None:
            fields["charging_rate"] = fields["charger_kw"]
        merged = {**before, **fields}
        if merged["available_slots"] > merged["total_slots"]:
            merged["available_slots"] = merged["total_slots"]

        conn.execute(
            """
            UPDATE public_stations
            SET name = ?, lat = ?, lng = ?, address = ?, total_slots = ?, available_slots = ?,
                fast_charger_count = ?, charging_rate = ?, charger_kw = ?, connector_type = ?,
                pricing = ?, price_per_kwh = ?, status = ?
            WHERE station_id = ?
            """,
            (
                merged["name"], merged["lat"], merged["lng"], merged["address"],
                merged["total_slots"], merged["available_slots"], merged["fast_charger_count"],
                merged["charging_rate"], merged["charger_kw"], merged["connector_type"],
                merged["pricing"], merged["price_per_kwh"], merged["status"], station_id,
            ),
        )
        updated = dict(conn.execute("SELECT * FROM public_stations WHERE station_id = ?", (station_id,)).fetchone())
        record_audit_log(conn, admin["admin_id"], admin["email"], "update_public_station", "public_station", station_id, before, updated)
    return {"ok": True, "station": updated}


@admin_router.delete("/stations/{station_id}")
def delete_admin_public_station(station_id: str, admin: dict = Depends(require_super_admin)):
    with get_conn() as conn:
        row = conn.execute("SELECT * FROM public_stations WHERE station_id = ?", (station_id,)).fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="Public station not found")
        before = dict(row)
        conn.execute("DELETE FROM public_stations WHERE station_id = ?", (station_id,))
        record_audit_log(conn, admin["admin_id"], admin["email"], "delete_public_station", "public_station", station_id, before, None)
    return {"ok": True, "deleted": station_id}


# ---------------------------------------------------------------------------
# Bookings & Sessions
# ---------------------------------------------------------------------------

@admin_router.get("/bookings")
def list_admin_bookings(
    status: Optional[str] = None,
    station_id: Optional[str] = None,
    booking_type: Optional[Literal["booked", "walk_in"]] = None,
    date_from: Optional[str] = None,
    date_to: Optional[str] = None,
    search: Optional[str] = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    sort_by: Literal["created_at", "start_time", "status", "station_name"] = "created_at",
    sort_dir: Literal["asc", "desc"] = "desc",
    _admin: dict = Depends(require_admin),
):
    where = ["1=1"]
    params: list[Any] = []
    if status and status != "all":
        where.append("b.status = ?")
        params.append(status)
    if station_id:
        where.append("b.station_id = ?")
        params.append(station_id)
    if booking_type:
        where.append("b.booking_type = ?")
        params.append(booking_type)
    if date_from:
        where.append("substr(b.created_at, 1, 10) >= ?")
        params.append(date_from)
    if date_to:
        where.append("substr(b.created_at, 1, 10) <= ?")
        params.append(date_to)
    if search and search.strip():
        q = f"%{search.strip()}%"
        where.append("(b.booking_id LIKE ? OR b.name LIKE ? OR b.station_name LIKE ? OR b.phone LIKE ?)")
        params.extend([q, q, q, q])

    where_sql = " AND ".join(where)
    sort_col = f"b.{sort_col_safe}" if (sort_col_safe := sort_by) else "b.created_at"
    with get_conn() as conn:
        return _paginate_query(
            conn,
            f"""
            SELECT b.*, s.session_id, s.status AS session_status, s.kwh_delivered,
                   s.amount, s.platform_fee, s.payment_status
            FROM bookings b
            LEFT JOIN sessions s ON s.booking_id = b.booking_id
            WHERE {where_sql}
            """,
            f"SELECT COUNT(*) FROM bookings b WHERE {where_sql}",
            params,
            sort_col,
            sort_dir,
            page,
            page_size,
        )


@admin_router.get("/sessions")
def list_admin_sessions(
    status: Optional[str] = None,
    station_id: Optional[str] = None,
    booking_type: Optional[Literal["booked", "walk_in"]] = None,
    payment_status: Optional[str] = None,
    date_from: Optional[str] = None,
    date_to: Optional[str] = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    sort_by: Literal["created_at", "amount", "kwh_delivered", "status"] = "created_at",
    sort_dir: Literal["asc", "desc"] = "desc",
    _admin: dict = Depends(require_admin),
):
    where = ["1=1"]
    params: list[Any] = []
    if status and status != "all":
        where.append("s.status = ?")
        params.append(status)
    if station_id:
        where.append("s.station_id = ?")
        params.append(station_id)
    if booking_type:
        where.append("b.booking_type = ?")
        params.append(booking_type)
    if payment_status and payment_status != "all":
        where.append("s.payment_status = ?")
        params.append(payment_status)
    if date_from:
        where.append("substr(s.created_at, 1, 10) >= ?")
        params.append(date_from)
    if date_to:
        where.append("substr(s.created_at, 1, 10) <= ?")
        params.append(date_to)

    where_sql = " AND ".join(where)
    with get_conn() as conn:
        return _paginate_query(
            conn,
            f"""
            SELECT s.*, b.station_name, b.station_type, b.name AS driver_name,
                   b.phone AS driver_phone, b.booking_type
            FROM sessions s
            JOIN bookings b ON b.booking_id = s.booking_id
            WHERE {where_sql}
            """,
            f"SELECT COUNT(*) FROM sessions s JOIN bookings b ON b.booking_id = s.booking_id WHERE {where_sql}",
            params,
            f"s.{sort_by}",
            sort_dir,
            page,
            page_size,
        )


@admin_router.post("/bookings/{booking_id}/force-cancel")
def admin_force_cancel_booking(booking_id: str, body: Optional[ReasonBody] = None, admin: dict = Depends(require_admin)):
    now = datetime.now(timezone.utc).isoformat()
    with get_conn() as conn:
        row = conn.execute("SELECT * FROM bookings WHERE booking_id = ?", (booking_id,)).fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="Booking not found")
        before = {"status": row["status"], "slot_number": row["slot_number"]}
        if row["status"] == "COMPLETED":
            raise HTTPException(status_code=409, detail="Cannot cancel a completed booking")

        conn.execute(
            "UPDATE bookings SET status = 'CANCELLED', responded_at = ?, cancelled_by = ? WHERE booking_id = ?",
            (now, f"admin:{admin['email']}", booking_id),
        )
        conn.execute(
            "UPDATE sessions SET status = 'CANCELLED' WHERE booking_id = ? AND status IN ('READY', 'CHARGING')",
            (booking_id,),
        )
        after = {"status": "CANCELLED", "reason": body.reason if body else "Force-cancelled by admin"}
        record_audit_log(conn, admin["admin_id"], admin["email"], "force_cancel_booking", "booking", booking_id, before, after)
    return {"ok": True, "booking_id": booking_id, "status": "CANCELLED"}


@admin_router.post("/sessions/{session_id}/force-complete")
def admin_force_complete_session(session_id: str, body: ForceCompleteBody, admin: dict = Depends(require_admin)):
    now = datetime.now(timezone.utc).isoformat()
    with get_conn() as conn:
        sess = conn.execute(
            "SELECT * FROM sessions WHERE session_id = ? OR booking_id = ?",
            (session_id, session_id),
        ).fetchone()
        if not sess:
            raise HTTPException(status_code=404, detail="Session not found")
        if sess["status"] == "CANCELLED":
            raise HTTPException(status_code=409, detail="Cannot complete a cancelled session")
        before = {"status": sess["status"], "kwh_delivered": sess["kwh_delivered"], "amount": sess["amount"]}

        settings = get_app_settings(conn)
        fee_pct = float(settings["platform_fee_percent"])
        amount = round(float(body.kwh_delivered) * float(sess["price_per_kwh"]), 2)
        fee = round(amount * fee_pct / 100.0, 2)
        net = round(amount - fee, 2)

        conn.execute(
            """
            UPDATE sessions
            SET status = 'COMPLETED', kwh_delivered = ?, amount = ?, platform_fee = ?, net_host_amount = ?, completed_at = ?
            WHERE session_id = ?
            """,
            (body.kwh_delivered, amount, fee, net, now, sess["session_id"]),
        )
        conn.execute("UPDATE bookings SET status = 'COMPLETED' WHERE booking_id = ?", (sess["booking_id"],))
        after = {"status": "COMPLETED", "kwh_delivered": body.kwh_delivered, "amount": amount, "platform_fee": fee}
        record_audit_log(conn, admin["admin_id"], admin["email"], "force_complete_session", "session", sess["session_id"], before, after)
    return {"ok": True, "session_id": sess["session_id"], "status": "COMPLETED", "amount": amount, "platform_fee": fee}


@admin_router.post("/sessions/{session_id}/force-stop")
def admin_force_stop_session(
    session_id: str,
    body: Optional[ReasonBody] = None,
    admin: dict = Depends(require_admin),
):
    from billing import process_session_tick, settle_session

    with get_conn() as conn:
        sess = conn.execute(
            "SELECT * FROM sessions WHERE session_id = ? OR booking_id = ?",
            (session_id, session_id),
        ).fetchone()
        if not sess:
            raise HTTPException(status_code=404, detail="Session not found")
        if sess["status"] in ("COMPLETED", "CANCELLED"):
            raise HTTPException(status_code=409, detail=f"Session already ended ({sess['status']})")
        before = {
            "status": sess["status"],
            "kwh_metered": sess["kwh_metered"],
            "billed_paise": sess["billed_paise"],
        }
        if sess["billing_mode"] == "wallet" and sess["status"] == "CHARGING":
            process_session_tick(conn, sess["session_id"])
        settled = settle_session(conn, sess["session_id"], stop_reason="admin_force_stop")
        after = {
            "status": settled["status"],
            "kwh_delivered": settled["kwh_delivered"],
            "cost_so_far_paise": settled["cost_so_far_paise"],
            "stop_reason": "admin_force_stop",
            "reason": body.reason if body and body.reason else "Force-stopped by administrator",
        }
        record_audit_log(
            conn,
            admin["admin_id"],
            admin["email"],
            "force_stop_session",
            "session",
            sess["session_id"],
            before,
            after,
        )
    return {"ok": True, **settled}


# ---------------------------------------------------------------------------
# Ratings & Reports Moderation
# ---------------------------------------------------------------------------

def _recompute_station_rating(conn, station_id: str) -> None:
    agg = conn.execute("SELECT AVG(rating) AS avg_r, COUNT(*) AS cnt FROM ratings WHERE station_id = ?", (station_id,)).fetchone()
    cnt = int(agg["cnt"] or 0)
    avg_r = round(float(agg["avg_r"]), 1) if cnt > 0 and agg["avg_r"] is not None else 4.5
    host = conn.execute("SELECT 1 FROM hosts_stations WHERE station_id = ?", (station_id,)).fetchone()
    if host:
        flagged = 1 if (cnt >= 3 and avg_r < 3.5) else 0
        flag_reason = f"Auto-flagged: low average rating ({avg_r}/5 across {cnt} ratings)" if flagged else None
        conn.execute(
            "UPDATE hosts_stations SET rating = ?, rating_count = ?, flagged = ?, flag_reason = COALESCE(?, flag_reason) WHERE station_id = ?",
            (avg_r, cnt, flagged, flag_reason, station_id),
        )
    else:
        conn.execute(
            "UPDATE public_stations SET rating = ?, rating_count = ? WHERE station_id = ?",
            (avg_r, cnt, station_id),
        )


@admin_router.get("/ratings")
def list_admin_ratings(
    station_id: Optional[str] = None,
    max_rating: Optional[int] = Query(None, ge=1, le=5),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    sort_by: Literal["rating", "created_at"] = "rating",
    sort_dir: Literal["asc", "desc"] = "asc",
    _admin: dict = Depends(require_admin),
):
    where = ["1=1"]
    params: list[Any] = []
    if station_id:
        where.append("r.station_id = ?")
        params.append(station_id)
    if max_rating is not None:
        where.append("r.rating <= ?")
        params.append(max_rating)
    where_sql = " AND ".join(where)
    with get_conn() as conn:
        return _paginate_query(
            conn,
            f"""
            SELECT r.*, COALESCE(h.name, p.name, r.station_id) AS station_name,
                   u.name AS driver_name
            FROM ratings r
            LEFT JOIN hosts_stations h ON h.station_id = r.station_id
            LEFT JOIN public_stations p ON p.station_id = r.station_id
            LEFT JOIN users u ON (u.id = r.user_id OR u.driver_token = r.driver_token)
            WHERE {where_sql}
            """,
            f"SELECT COUNT(*) FROM ratings r WHERE {where_sql}",
            params,
            f"r.{sort_by}",
            sort_dir,
            page,
            page_size,
        )


@admin_router.delete("/ratings/{rating_id}")
def delete_admin_rating(rating_id: str, admin: dict = Depends(require_admin)):
    with get_conn() as conn:
        row = conn.execute("SELECT * FROM ratings WHERE rating_id = ?", (rating_id,)).fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="Rating not found")
        before = dict(row)
        conn.execute("DELETE FROM ratings WHERE rating_id = ?", (rating_id,))
        _recompute_station_rating(conn, row["station_id"])
        record_audit_log(conn, admin["admin_id"], admin["email"], "delete_rating", "rating", rating_id, before, None)
    return {"ok": True, "deleted": rating_id}


@admin_router.get("/reports")
def list_admin_reports(
    status: Optional[str] = None,
    station_id: Optional[str] = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    sort_by: Literal["created_at", "status"] = "created_at",
    sort_dir: Literal["asc", "desc"] = "desc",
    _admin: dict = Depends(require_admin),
):
    where = ["1=1"]
    params: list[Any] = []
    if status and status != "all":
        where.append("rp.status = ?")
        params.append(status)
    if station_id:
        where.append("rp.station_id = ?")
        params.append(station_id)
    where_sql = " AND ".join(where)
    with get_conn() as conn:
        return _paginate_query(
            conn,
            f"""
            SELECT rp.*, COALESCE(h.name, p.name, rp.station_id) AS station_name,
                   h.verification_status AS host_verification_status
            FROM reports rp
            LEFT JOIN hosts_stations h ON h.station_id = rp.station_id
            LEFT JOIN public_stations p ON p.station_id = rp.station_id
            WHERE {where_sql}
            """,
            f"SELECT COUNT(*) FROM reports rp WHERE {where_sql}",
            params,
            f"rp.{sort_by}",
            sort_dir,
            page,
            page_size,
        )


@admin_router.post("/reports/{report_id}/action")
def act_on_report(report_id: str, body: ReportActionBody, admin: dict = Depends(require_admin)):
    now = datetime.now(timezone.utc).isoformat()
    with get_conn() as conn:
        rp = conn.execute("SELECT * FROM reports WHERE report_id = ?", (report_id,)).fetchone()
        if not rp:
            raise HTTPException(status_code=404, detail="Report not found")
        before = dict(rp)
        station_id = rp["station_id"]
        new_status = {"dismiss": "dismissed", "warn": "warned", "suspend": "suspended", "delete_comment": "dismissed"}[body.action]

        if body.action == "warn":
            conn.execute(
                "UPDATE hosts_stations SET warn_count = warn_count + 1, flagged = 1, flag_reason = ? WHERE station_id = ?",
                (body.note or f"Warned via report {report_id}: {rp['reason']}", station_id),
            )
        elif body.action == "suspend":
            conn.execute(
                "UPDATE hosts_stations SET verified = 0, verification_status = 'suspended', rejection_reason = ? WHERE station_id = ?",
                (body.note or f"Suspended from report {report_id}: {rp['reason']}", station_id),
            )
        elif body.action == "delete_comment":
            if body.rating_id:
                conn.execute("DELETE FROM ratings WHERE rating_id = ?", (body.rating_id,))
            elif rp["booking_id"]:
                conn.execute("DELETE FROM ratings WHERE booking_id = ?", (rp["booking_id"],))
            elif rp["driver_token"]:
                conn.execute("DELETE FROM ratings WHERE station_id = ? AND driver_token = ?", (station_id, rp["driver_token"]))
            _recompute_station_rating(conn, station_id)

        conn.execute(
            "UPDATE reports SET status = ?, admin_note = ?, resolved_at = ?, resolved_by = ? WHERE report_id = ?",
            (new_status, body.note, now, admin["email"], report_id),
        )
        updated = dict(conn.execute("SELECT * FROM reports WHERE report_id = ?", (report_id,)).fetchone())
        record_audit_log(conn, admin["admin_id"], admin["email"], f"report_{body.action}", "report", report_id, before, updated)
    return {"ok": True, "report": updated}


# ---------------------------------------------------------------------------
# Users (Drivers)
# ---------------------------------------------------------------------------

@admin_router.get("/users")
def list_admin_users(
    blocked: Optional[bool] = None,
    search: Optional[str] = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    sort_by: Literal["last_seen_at", "last_login", "created_at", "name"] = "created_at",
    sort_dir: Literal["asc", "desc"] = "desc",
    _admin: dict = Depends(require_admin),
):
    where = ["u.is_deleted = 0"]
    params: list[Any] = []
    if blocked is not None:
        where.append("(u.is_blocked = ? OR u.blocked = ?)")
        val = 1 if blocked else 0
        params.extend([val, val])
    if search and search.strip():
        q = f"%{search.strip()}%"
        where.append("(u.name LIKE ? OR u.email LIKE ? OR u.phone LIKE ? OR u.id LIKE ? OR u.driver_token LIKE ?)")
        params.extend([q, q, q, q, q])
    where_sql = " AND ".join(where)
    sort_col = "COALESCE(u.last_login, u.last_seen_at, u.created_at)" if sort_by in ("last_seen_at", "last_login") else f"u.{sort_by}"
    with get_conn() as conn:
        res = _paginate_query(
            conn,
            f"""
            SELECT u.*,
                   (SELECT COUNT(*) FROM bookings b WHERE b.user_id = u.id OR (u.driver_token IS NOT NULL AND b.driver_token = u.driver_token)) AS bookings_count,
                   (SELECT COALESCE(SUM(s.amount), 0) FROM sessions s WHERE (s.user_id = u.id OR (u.driver_token IS NOT NULL AND s.driver_token = u.driver_token)) AND s.status = 'COMPLETED') AS total_spent
            FROM users u
            WHERE {where_sql}
            """,
            f"SELECT COUNT(*) FROM users u WHERE {where_sql}",
            params,
            sort_col,
            sort_dir,
            page,
            page_size,
        )
    for item in res["items"]:
        item.pop("password_hash", None)
        is_blk = bool(item.get("is_blocked") or item.get("blocked"))
        item["blocked"] = is_blk
        item["is_blocked"] = is_blk
        item["phone_verified"] = bool(item.get("phone_verified"))
        if not item.get("driver_token"):
            item["driver_token"] = item["id"]
    return res


@admin_router.get("/users/{user_id}/bookings")
def get_admin_user_bookings(user_id: str, _admin: dict = Depends(require_admin)):
    with get_conn() as conn:
        user = conn.execute("SELECT * FROM users WHERE id = ? OR driver_token = ?", (user_id, user_id)).fetchone()
        if not user:
            raise HTTPException(status_code=404, detail="User not found")
        rows = conn.execute(
            """
            SELECT b.*, s.session_id, s.status AS session_status, s.kwh_delivered, s.amount, s.payment_status
            FROM bookings b
            LEFT JOIN sessions s ON s.booking_id = b.booking_id
            WHERE b.user_id = ? OR ( ? IS NOT NULL AND b.driver_token = ? )
            ORDER BY b.created_at DESC
            """,
            (user["id"], user["driver_token"], user["driver_token"]),
        ).fetchall()
    is_blk = bool(user["is_blocked"] or user["blocked"])
    return {"user": {**dict(user), "blocked": is_blk, "is_blocked": is_blk}, "bookings": [dict(r) for r in rows]}


@admin_router.post("/users/{user_id}/block")
def block_admin_user(user_id: str, body: Optional[ReasonBody] = None, admin: dict = Depends(require_admin)):
    with get_conn() as conn:
        row = conn.execute("SELECT * FROM users WHERE id = ? OR driver_token = ?", (user_id, user_id)).fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="User not found")
        reason = body.reason.strip() if body and body.reason else "Blocked by administrator"
        before = {"blocked": bool(row["is_blocked"] or row["blocked"]), "blocked_reason": row["blocked_reason"]}
        conn.execute(
            "UPDATE users SET blocked = 1, is_blocked = 1, blocked_reason = ? WHERE id = ?",
            (reason, row["id"]),
        )
        after = {"blocked": True, "blocked_reason": reason}
        record_audit_log(conn, admin["admin_id"], admin["email"], "block_user", "user", row["id"], before, after)
    return {"ok": True, "user_id": row["id"], "driver_token": row["driver_token"] or row["id"], "blocked": True}


@admin_router.post("/users/{user_id}/unblock")
def unblock_admin_user(user_id: str, admin: dict = Depends(require_admin)):
    with get_conn() as conn:
        row = conn.execute("SELECT * FROM users WHERE id = ? OR driver_token = ?", (user_id, user_id)).fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="User not found")
        before = {"blocked": bool(row["is_blocked"] or row["blocked"]), "blocked_reason": row["blocked_reason"]}
        conn.execute(
            "UPDATE users SET blocked = 0, is_blocked = 0, blocked_reason = NULL WHERE id = ?",
            (row["id"],),
        )
        record_audit_log(conn, admin["admin_id"], admin["email"], "unblock_user", "user", row["id"], before, {"blocked": False})
    return {"ok": True, "user_id": row["id"], "driver_token": row["driver_token"] or row["id"], "blocked": False}


@admin_router.post("/users/{user_id}/wallet-adjust")
def admin_wallet_adjust(
    user_id: str,
    body: WalletAdjustBody,
    admin: dict = Depends(require_super_admin),
):
    from billing import adjust_wallet_admin

    with get_conn() as conn:
        row = conn.execute("SELECT id FROM users WHERE id = ? OR driver_token = ?", (user_id, user_id)).fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="User not found")
        wallet = adjust_wallet_admin(conn, row["id"], body.delta_paise, body.reason, admin)
    return {"ok": True, "user_id": row["id"], "wallet": wallet}


# ---------------------------------------------------------------------------
# Settings, Audit Logs, Admin Management (super_admin) & CSV Export
# ---------------------------------------------------------------------------

@admin_router.get("/settings")
def get_admin_settings(_admin: dict = Depends(require_super_admin)):
    with get_conn() as conn:
        return get_app_settings(conn)


@admin_router.patch("/settings")
def patch_admin_settings(body: SettingsPatch, admin: dict = Depends(require_super_admin)):
    patch = body.model_dump(exclude_none=True)
    with get_conn() as conn:
        before = get_app_settings(conn)
        after = update_app_settings(conn, patch, admin["email"])
        record_audit_log(conn, admin["admin_id"], admin["email"], "update_settings", "settings", "platform", before, after)
    return {"ok": True, "settings": after}


@admin_router.get("/audit-logs")
def list_admin_audit_logs(
    action: Optional[str] = None,
    target_type: Optional[str] = None,
    search: Optional[str] = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(30, ge=1, le=100),
    _admin: dict = Depends(require_admin),
):
    where = ["1=1"]
    params: list[Any] = []
    if action and action != "all":
        where.append("action = ?")
        params.append(action)
    if target_type and target_type != "all":
        where.append("target_type = ?")
        params.append(target_type)
    if search and search.strip():
        q = f"%{search.strip()}%"
        where.append("(admin_email LIKE ? OR target_id LIKE ? OR action LIKE ?)")
        params.extend([q, q, q])
    where_sql = " AND ".join(where)
    with get_conn() as conn:
        return _paginate_query(
            conn,
            f"SELECT * FROM audit_logs WHERE {where_sql}",
            f"SELECT COUNT(*) FROM audit_logs WHERE {where_sql}",
            params,
            "created_at",
            "desc",
            page,
            page_size,
        )


@admin_router.get("/admins")
def list_admins(_admin: dict = Depends(require_super_admin)):
    with get_conn() as conn:
        rows = conn.execute(
            "SELECT admin_id, email, name, role, created_at FROM admins ORDER BY created_at ASC"
        ).fetchall()
    return [dict(r) for r in rows]


@admin_router.post("/admins")
def create_admin_account(body: CreateAdminBody, admin: dict = Depends(require_super_admin)):
    email = body.email.strip().lower()
    if "@" not in email:
        raise HTTPException(status_code=400, detail="Valid email address required")
    admin_id = f"ADM-{uuid.uuid4().hex[:8].upper()}"
    now = datetime.now(timezone.utc).isoformat()
    with get_conn() as conn:
        exists = conn.execute("SELECT 1 FROM admins WHERE email = ?", (email,)).fetchone()
        if exists:
            raise HTTPException(status_code=409, detail="An admin with this email already exists")
        conn.execute(
            "INSERT INTO admins (admin_id, email, name, password_hash, role, created_at) VALUES (?, ?, ?, ?, ?, ?)",
            (admin_id, email, body.name.strip(), hash_password(body.password), body.role, now),
        )
        created = {"admin_id": admin_id, "email": email, "name": body.name.strip(), "role": body.role, "created_at": now}
        record_audit_log(conn, admin["admin_id"], admin["email"], "create_admin", "admin", admin_id, None, created)
    return {"ok": True, "admin": created}


@admin_router.delete("/admins/{target_admin_id}")
def delete_admin_account(target_admin_id: str, admin: dict = Depends(require_super_admin)):
    if target_admin_id == admin["admin_id"]:
        raise HTTPException(status_code=400, detail="Cannot delete your own active admin account")
    with get_conn() as conn:
        row = conn.execute("SELECT admin_id, email, name, role FROM admins WHERE admin_id = ?", (target_admin_id,)).fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="Admin account not found")
        if row["role"] == "super_admin":
            super_cnt = conn.execute("SELECT COUNT(*) FROM admins WHERE role = 'super_admin'").fetchone()[0]
            if super_cnt <= 1:
                raise HTTPException(status_code=400, detail="Cannot remove the last super_admin")
        before = dict(row)
        conn.execute("DELETE FROM admins WHERE admin_id = ?", (target_admin_id,))
        record_audit_log(conn, admin["admin_id"], admin["email"], "delete_admin", "admin", target_admin_id, before, None)
    return {"ok": True, "deleted": target_admin_id}


@admin_router.get("/export/{resource}.csv")
def export_csv(resource: Literal["bookings", "sessions", "hosts"], _admin: dict = Depends(require_admin)):
    buf = io.StringIO()
    writer = csv.writer(buf)
    with get_conn() as conn:
        if resource == "bookings":
            rows = conn.execute(
                """
                SELECT booking_id, station_id, station_name, station_type, name, phone,
                       slot_number, status, booking_type, is_rescue, is_emergency,
                       expected_arrival, created_at
                FROM bookings ORDER BY created_at DESC
                """
            ).fetchall()
            headers = ["booking_id", "station_id", "station_name", "station_type", "driver_name", "phone", "slot_number", "status", "booking_type", "is_rescue", "is_emergency", "expected_arrival", "created_at"]
        elif resource == "sessions":
            rows = conn.execute(
                """
                SELECT session_id, booking_id, station_id, price_per_kwh, status,
                       kwh_delivered, amount, platform_fee, net_host_amount, payment_status,
                       started_at, completed_at, created_at
                FROM sessions ORDER BY created_at DESC
                """
            ).fetchall()
            headers = ["session_id", "booking_id", "station_id", "price_per_kwh", "status", "kwh_delivered", "amount", "platform_fee", "net_host_amount", "payment_status", "started_at", "completed_at", "created_at"]
        else:
            rows = conn.execute(
                """
                SELECT station_id, name, host_category, host_name, host_phone, host_upi_id,
                       address, charger_kw, connector_type, price_per_kwh, open_from, open_to,
                       host_status, verified, verification_status, rating, rating_count, flagged, created_at
                FROM hosts_stations ORDER BY created_at DESC
                """
            ).fetchall()
            headers = ["station_id", "name", "host_category", "host_name", "host_phone", "host_upi_id", "address", "charger_kw", "connector_type", "price_per_kwh", "open_from", "open_to", "host_status", "verified", "verification_status", "rating", "rating_count", "flagged", "created_at"]

    writer.writerow(headers)
    for r in rows:
        writer.writerow([r[k] for k in r.keys()])

    buf.seek(0)
    return StreamingResponse(
        iter([buf.getvalue()]),
        media_type="text/csv",
        headers={"Content-Disposition": f'attachment; filename="voltroute-{resource}.csv"'},
    )
