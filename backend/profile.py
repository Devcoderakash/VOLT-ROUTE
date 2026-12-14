"""User Profile, Vehicles, Earnings, Stats, Host Links, and Account Deletion API."""
import json
import os
import re
import uuid
from datetime import datetime, timezone
from typing import Any, Literal, Optional

from fastapi import APIRouter, Depends, Header, HTTPException, Request, Response
from pydantic import BaseModel, Field, field_validator

from auth import USER_COOKIE_NAME, _cookie_policy, _extract_user_jwt, _user_jwt_secret, JWT_ALGORITHM, get_current_user, serialize_user
from db import (
    DEFAULT_NOTIFICATION_PREFS,
    claim_legacy_records_for_verified_phone,
    get_app_settings,
    get_conn,
)
from security import (
    ALLOWED_CONSENT_PURPOSES,
    CONSENT_VERSION,
    SlidingRateLimiter,
    get_client_ip,
    mask_upi,
    record_user_consent_rows,
    sanitize_text,
    verify_turnstile_token,
)

profile_router = APIRouter(prefix="/api/profile", tags=["profile"])
privacy_router = APIRouter(prefix="/api/privacy", tags=["privacy"])

grievance_rate_limiter = SlidingRateLimiter(max_attempts=5, window_sec=300, lockout_sec=300)


class ProfilePatchRequest(BaseModel):
    name: Optional[str] = Field(None, min_length=2, max_length=100)
    phone: Optional[str] = Field(None, max_length=20)
    language: Optional[Literal["en", "hi", "kn", "ta", "te"]] = None
    notification_prefs: Optional[dict[str, bool]] = None

    @field_validator("name")
    @classmethod
    def clean_name(cls, v: Optional[str]) -> Optional[str]:
        return sanitize_text(v, max_len=100)

    @field_validator("phone")
    @classmethod
    def validate_opt_phone(cls, v: Optional[str]) -> Optional[str]:
        if v is None or v.strip() == "":
            return None if v is None else ""
        digits = re.sub(r"\D", "", v)
        if len(digits) < 10 or len(digits) > 15:
            raise ValueError("Phone number must contain 10 to 15 digits")
        return sanitize_text(v, max_len=20)


class VehicleCreateRequest(BaseModel):
    model: str = Field(..., min_length=2, max_length=100)
    range_km: float = Field(..., ge=20, le=1200)
    battery_kwh: float = Field(..., ge=1, le=250)
    connector_type: Literal["CCS2", "Type2", "Bharat AC-001", "15A socket", "CHAdeMO"] = "CCS2"
    plate_number: Optional[str] = Field(None, max_length=20)
    max_charge_kw: Optional[float] = Field(None, ge=0.5, le=350.0)
    is_default: bool = False

    @field_validator("model")
    @classmethod
    def clean_model(cls, v: str) -> str:
        return sanitize_text(v, max_len=100) or ""

    @field_validator("plate_number")
    @classmethod
    def clean_plate(cls, v: Optional[str]) -> Optional[str]:
        return sanitize_text(v, max_len=20)


class VehiclePatchRequest(BaseModel):
    model: Optional[str] = Field(None, min_length=2, max_length=100)
    range_km: Optional[float] = Field(None, ge=20, le=1200)
    battery_kwh: Optional[float] = Field(None, ge=1, le=250)
    connector_type: Optional[Literal["CCS2", "Type2", "Bharat AC-001", "15A socket", "CHAdeMO"]] = None
    plate_number: Optional[str] = Field(None, max_length=20)
    max_charge_kw: Optional[float] = Field(None, ge=0.5, le=350.0)
    is_default: Optional[bool] = None

    @field_validator("model")
    @classmethod
    def clean_model(cls, v: Optional[str]) -> Optional[str]:
        return sanitize_text(v, max_len=100)

    @field_validator("plate_number")
    @classmethod
    def clean_plate(cls, v: Optional[str]) -> Optional[str]:
        return sanitize_text(v, max_len=20)


class ConsentUpdateRequest(BaseModel):
    purpose: Literal["account_auth", "location_charging", "phone_booking_host", "essential_cookies"]
    granted: bool
    version: str = Field(default=CONSENT_VERSION, max_length=32)


class GrievanceRequest(BaseModel):
    name: str = Field(..., min_length=2, max_length=100)
    email: str = Field(..., min_length=5, max_length=160)
    category: Literal["privacy", "data_correction", "consent_withdrawal", "safety", "billing", "other"] = "privacy"
    subject: str = Field(..., min_length=3, max_length=160)
    message: str = Field(..., min_length=10, max_length=2000)
    cf_turnstile_response: Optional[str] = Field(default=None, max_length=2048)

    @field_validator("name")
    @classmethod
    def clean_g_name(cls, v: str) -> str:
        return sanitize_text(v, max_len=100) or ""

    @field_validator("subject")
    @classmethod
    def clean_g_subject(cls, v: str) -> str:
        return sanitize_text(v, max_len=160) or ""

    @field_validator("message")
    @classmethod
    def clean_g_msg(cls, v: str) -> str:
        return sanitize_text(v, max_len=2000) or ""


@profile_router.get("")
def get_profile(user: dict[str, Any] = Depends(get_current_user)):
    uid = user["id"]
    with get_conn() as conn:
        row = conn.execute("SELECT * FROM users WHERE id = ?", (uid,)).fetchone()
        hosts_cnt = conn.execute(
            "SELECT COUNT(*) FROM hosts_stations WHERE owner_user_id = ?", (uid,)
        ).fetchone()[0]
        vehicles_cnt = conn.execute(
            "SELECT COUNT(*) FROM vehicles WHERE user_id = ?", (uid,)
        ).fetchone()[0]
        hold_total = conn.execute(
            "SELECT COALESCE(SUM(amount_paise), 0) FROM wallet_holds WHERE user_id = ? AND status = 'ACTIVE'",
            (uid,),
        ).fetchone()[0]
    out = serialize_user(row)
    out["host_stations_count"] = int(hosts_cnt)
    out["vehicles_count"] = int(vehicles_cnt)
    out["active_hold_paise"] = int(hold_total or 0)
    out["available_balance_paise"] = max(0, out["wallet_balance_paise"] - int(hold_total or 0))
    return out


@profile_router.patch("")
def update_profile(body: ProfilePatchRequest, user: dict[str, Any] = Depends(get_current_user)):
    uid = user["id"]
    with get_conn() as conn:
        row = conn.execute("SELECT * FROM users WHERE id = ?", (uid,)).fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="User not found")

        new_name = body.name.strip() if body.name is not None else row["name"]
        new_phone = row["phone"]
        new_phone_verified = int(row["phone_verified"] or 0)
        if body.phone is not None:
            cleaned = body.phone.strip() or None
            if cleaned != row["phone"]:
                new_phone = cleaned
                # No external OTP provider configured -> always mark false on phone changes
                new_phone_verified = 0

        new_lang = body.language if body.language is not None else (row["language"] or "en")

        prefs = DEFAULT_NOTIFICATION_PREFS.copy()
        try:
            existing_prefs = json.loads(row["notification_prefs"] or "{}")
            if isinstance(existing_prefs, dict):
                prefs.update({k: bool(v) for k, v in existing_prefs.items()})
        except Exception:
            pass
        if body.notification_prefs is not None:
            prefs.update({k: bool(v) for k, v in body.notification_prefs.items()})

        conn.execute(
            """
            UPDATE users
            SET name = ?, phone = ?, phone_verified = ?, language = ?, notification_prefs = ?
            WHERE id = ?
            """,
            (new_name, new_phone, new_phone_verified, new_lang, json.dumps(prefs), uid),
        )
        updated = conn.execute("SELECT * FROM users WHERE id = ?", (uid,)).fetchone()
    return serialize_user(updated)


@profile_router.post("/claim-legacy")
def claim_legacy_records(user: dict[str, Any] = Depends(get_current_user)):
    with get_conn() as conn:
        row = conn.execute("SELECT * FROM users WHERE id = ?", (user["id"],)).fetchone()
        if not row or not row["phone_verified"] or not row["phone"]:
            raise HTTPException(
                status_code=400,
                detail="Verified phone number required to claim legacy bookings or host stations.",
            )
        claimed = claim_legacy_records_for_verified_phone(conn, dict(row))
    return {"ok": True, **claimed}


# ---------------------------------------------------------------------------
# Vehicles CRUD
# ---------------------------------------------------------------------------

def _serialize_vehicle(r: Any) -> dict[str, Any]:
    d = dict(r)
    d["is_default"] = bool(d["is_default"])
    return d


@profile_router.get("/vehicles")
def list_vehicles(user: dict[str, Any] = Depends(get_current_user)):
    with get_conn() as conn:
        rows = conn.execute(
            "SELECT * FROM vehicles WHERE user_id = ? ORDER BY is_default DESC, created_at ASC",
            (user["id"],),
        ).fetchall()
    return [_serialize_vehicle(r) for r in rows]


@profile_router.post("/vehicles")
def create_vehicle(body: VehicleCreateRequest, user: dict[str, Any] = Depends(get_current_user)):
    uid = user["id"]
    vid = f"VEH-{uuid.uuid4().hex[:8].upper()}"
    now = datetime.now(timezone.utc).isoformat()
    with get_conn() as conn:
        count = conn.execute("SELECT COUNT(*) FROM vehicles WHERE user_id = ?", (uid,)).fetchone()[0]
        make_default = 1 if (body.is_default or count == 0) else 0
        if make_default:
            conn.execute("UPDATE vehicles SET is_default = 0 WHERE user_id = ?", (uid,))
        conn.execute(
            """
            INSERT INTO vehicles (
                id, user_id, model, range_km, battery_kwh, connector_type, plate_number, max_charge_kw, is_default, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                vid,
                uid,
                body.model.strip(),
                float(body.range_km),
                float(body.battery_kwh),
                body.connector_type,
                body.plate_number.strip().upper() if body.plate_number and body.plate_number.strip() else None,
                float(body.max_charge_kw or 0.0),
                make_default,
                now,
            ),
        )
        created = conn.execute("SELECT * FROM vehicles WHERE id = ?", (vid,)).fetchone()
    return _serialize_vehicle(created)


@profile_router.patch("/vehicles/{vehicle_id}")
def update_vehicle(vehicle_id: str, body: VehiclePatchRequest, user: dict[str, Any] = Depends(get_current_user)):
    uid = user["id"]
    with get_conn() as conn:
        row = conn.execute("SELECT * FROM vehicles WHERE id = ?", (vehicle_id,)).fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="Vehicle not found")
        if row["user_id"] != uid:
            raise HTTPException(status_code=403, detail="Not authorized to modify this vehicle")

        if body.is_default is True:
            conn.execute("UPDATE vehicles SET is_default = 0 WHERE user_id = ?", (uid,))

        new_model = body.model.strip() if body.model is not None else row["model"]
        new_range = float(body.range_km) if body.range_km is not None else float(row["range_km"])
        new_kwh = float(body.battery_kwh) if body.battery_kwh is not None else float(row["battery_kwh"])
        new_conn = body.connector_type if body.connector_type is not None else row["connector_type"]
        new_plate = (
            (body.plate_number.strip().upper() or None)
            if body.plate_number is not None
            else row["plate_number"]
        )
        new_default = 1 if body.is_default else (0 if body.is_default is False else int(row["is_default"]))
        new_max_kw = float(body.max_charge_kw) if body.max_charge_kw is not None else float(row["max_charge_kw"] or 0.0)

        conn.execute(
            """
            UPDATE vehicles
            SET model = ?, range_km = ?, battery_kwh = ?, connector_type = ?, plate_number = ?, max_charge_kw = ?, is_default = ?
            WHERE id = ?
            """,
            (new_model, new_range, new_kwh, new_conn, new_plate, new_max_kw, new_default, vehicle_id),
        )
        updated = conn.execute("SELECT * FROM vehicles WHERE id = ?", (vehicle_id,)).fetchone()
    return _serialize_vehicle(updated)


@profile_router.delete("/vehicles/{vehicle_id}")
def delete_vehicle(vehicle_id: str, user: dict[str, Any] = Depends(get_current_user)):
    uid = user["id"]
    with get_conn() as conn:
        row = conn.execute("SELECT * FROM vehicles WHERE id = ?", (vehicle_id,)).fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="Vehicle not found")
        if row["user_id"] != uid:
            raise HTTPException(status_code=403, detail="Not authorized to delete this vehicle")

        was_default = bool(row["is_default"])
        conn.execute("DELETE FROM vehicles WHERE id = ?", (vehicle_id,))
        if was_default:
            nxt = conn.execute(
                "SELECT id FROM vehicles WHERE user_id = ? ORDER BY created_at ASC LIMIT 1", (uid,)
            ).fetchone()
            if nxt:
                conn.execute("UPDATE vehicles SET is_default = 1 WHERE id = ?", (nxt["id"],))
    return {"ok": True, "deleted": vehicle_id}


# ---------------------------------------------------------------------------
# History, Stats, Host Stations, Earnings & Account Deletion
# ---------------------------------------------------------------------------

@profile_router.get("/bookings")
def get_profile_bookings(user: dict[str, Any] = Depends(get_current_user)):
    uid = user["id"]
    with get_conn() as conn:
        rows = conn.execute(
            """
            SELECT b.*, h.host_phone AS raw_host_phone, h.price_per_kwh AS host_price,
                   s.session_id, s.status AS session_status, s.kwh_delivered, s.amount, s.payment_status
            FROM bookings b
            LEFT JOIN hosts_stations h ON h.station_id = b.station_id
            LEFT JOIN sessions s ON s.booking_id = b.booking_id
            WHERE b.user_id = ?
            ORDER BY b.created_at DESC
            """,
            (uid,),
        ).fetchall()
    out = []
    for r in rows:
        item = dict(r)
        reveal = item["station_type"] == "host" and item["status"] in ("ACCEPTED", "CHARGING", "COMPLETED")
        item["host_phone"] = item.pop("raw_host_phone", None) if reveal else None
        out.append(item)
    return out


@profile_router.get("/sessions")
def get_profile_sessions(user: dict[str, Any] = Depends(get_current_user)):
    uid = user["id"]
    with get_conn() as conn:
        rows = conn.execute(
            """
            SELECT s.*, b.station_name, b.station_type, b.expected_arrival
            FROM sessions s
            JOIN bookings b ON b.booking_id = s.booking_id
            WHERE s.user_id = ?
            ORDER BY s.created_at DESC
            """,
            (uid,),
        ).fetchall()
    return [dict(r) for r in rows]


@profile_router.get("/stats")
def get_profile_stats(user: dict[str, Any] = Depends(get_current_user)):
    uid = user["id"]
    with get_conn() as conn:
        agg = conn.execute(
            """
            SELECT
                COALESCE(SUM(CASE WHEN status = 'COMPLETED' THEN kwh_delivered ELSE 0 END), 0.0) AS total_kwh,
                COALESCE(SUM(CASE WHEN status = 'COMPLETED' THEN amount ELSE 0 END), 0.0) AS money_spent,
                COALESCE(SUM(CASE WHEN status = 'COMPLETED' THEN 1 ELSE 0 END), 0) AS completed_sessions
            FROM sessions
            WHERE user_id = ?
            """,
            (uid,),
        ).fetchone()
        b_agg = conn.execute(
            """
            SELECT COUNT(*) AS total_bookings,
                   COALESCE(SUM(CASE WHEN is_rescue = 1 THEN 1 ELSE 0 END), 0) AS rescue_count
            FROM bookings
            WHERE user_id = ?
            """,
            (uid,),
        ).fetchone()
        u_eco = conn.execute(
            "SELECT wallet_balance_paise, session_due_paise, green_credits FROM users WHERE id = ?",
            (uid,),
        ).fetchone()
        hold_total = conn.execute(
            "SELECT COALESCE(SUM(amount_paise), 0) FROM wallet_holds WHERE user_id = ? AND status = 'ACTIVE'",
            (uid,),
        ).fetchone()[0]
    total_kwh = round(float(agg["total_kwh"] or 0.0), 2)
    bal_paise = int(u_eco["wallet_balance_paise"] or 0) if u_eco else 0
    return {
        "total_kwh_charged": total_kwh,
        "money_spent": round(float(agg["money_spent"] or 0.0), 2),
        "co2_saved_kg": round(total_kwh * 0.7, 2),
        "co2_estimate_label": "estimated",
        "green_credits": int(u_eco["green_credits"] or 0) if u_eco else int(round(total_kwh * 10)),
        "wallet_balance_paise": bal_paise,
        "available_balance_paise": max(0, bal_paise - int(hold_total or 0)),
        "session_due_paise": int(u_eco["session_due_paise"] or 0) if u_eco else 0,
        "rescue_bookings_used": int(b_agg["rescue_count"] or 0),
        "completed_sessions": int(agg["completed_sessions"] or 0),
        "total_bookings": int(b_agg["total_bookings"] or 0),
    }


@profile_router.get("/hosts")
def get_my_host_stations(user: dict[str, Any] = Depends(get_current_user)):
    uid = user["id"]
    with get_conn() as conn:
        rows = conn.execute(
            """
            SELECT station_id, name, host_category, address, price_per_kwh, open_from, open_to,
                   host_status, charger_kw, connector_type, verified, verification_status,
                   rejection_reason, info_request_note, rating, rating_count, photo_url, created_at
            FROM hosts_stations
            WHERE owner_user_id = ?
            ORDER BY created_at DESC
            """,
            (uid,),
        ).fetchall()
    return [{**dict(r), "verified": bool(r["verified"])} for r in rows]


@profile_router.get("/earnings")
def get_host_earnings(user: dict[str, Any] = Depends(get_current_user)):
    uid = user["id"]
    with get_conn() as conn:
        hosts = conn.execute(
            "SELECT station_id, name, verification_status, host_status FROM hosts_stations WHERE owner_user_id = ?",
            (uid,),
        ).fetchall()
        if not hosts and user.get("role") not in ("host", "both"):
            raise HTTPException(
                status_code=403,
                detail="Register a Mobile-Station first to view host earnings.",
            )
        settings = get_app_settings(conn)
        fee_pct = float(settings.get("platform_fee_percent", 5.0))

        per_station = []
        total_earned = 0.0
        total_net = 0.0
        pending_payouts = 0.0

        for h in hosts:
            sess_rows = conn.execute(
                """
                SELECT s.session_id, s.amount, s.platform_fee, s.net_host_amount,
                       s.kwh_delivered, s.status, s.payment_status, s.completed_at, b.name AS driver_name
                FROM sessions s
                LEFT JOIN bookings b ON b.booking_id = s.booking_id
                WHERE s.station_id = ? AND s.status = 'COMPLETED'
                ORDER BY s.completed_at DESC
                """,
                (h["station_id"],),
            ).fetchall()
            st_gross = 0.0
            st_net = 0.0
            st_pending = 0.0
            st_kwh = 0.0
            for s in sess_rows:
                amt = float(s["amount"] or 0.0)
                fee = float(s["platform_fee"] or 0.0) or round(amt * fee_pct / 100.0, 2)
                net = float(s["net_host_amount"] or 0.0) or round(amt - fee, 2)
                st_gross += amt
                st_net += net
                st_kwh += float(s["kwh_delivered"] or 0.0)
                if s["payment_status"] != "PAID":
                    st_pending += amt

            total_earned += st_gross
            total_net += st_net
            pending_payouts += st_pending
            per_station.append({
                "station_id": h["station_id"],
                "name": h["name"],
                "verification_status": h["verification_status"],
                "host_status": h["host_status"],
                "completed_sessions": len(sess_rows),
                "total_kwh": round(st_kwh, 2),
                "gross_earned": round(st_gross, 2),
                "net_earned": round(st_net, 2),
                "pending_payouts": round(st_pending, 2),
            })

    return {
        "total_earned": round(total_earned, 2),
        "net_earned": round(total_net, 2),
        "pending_payouts": round(pending_payouts, 2),
        "per_station": per_station,
    }


@profile_router.delete("")
def delete_my_account(request: Request, response: Response, user: dict[str, Any] = Depends(get_current_user)):
    """Anonymize personal user data, cancel active bookings, preserve financial records, and log out."""
    uid = user["id"]
    now = datetime.now(timezone.utc).isoformat()
    with get_conn() as conn:
        row = conn.execute("SELECT * FROM users WHERE id = ? AND is_deleted = 0", (uid,)).fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="Account not found")

        # 1. Cancel active bookings & ready sessions
        conn.execute(
            """
            UPDATE bookings
            SET status = 'CANCELLED', responded_at = ?, cancelled_by = 'account_deleted'
            WHERE user_id = ? AND status IN ('CONFIRMED', 'PENDING', 'ACCEPTED', 'CHARGING')
            """,
            (now, uid),
        )
        conn.execute(
            """
            UPDATE sessions
            SET status = 'CANCELLED'
            WHERE user_id = ? AND status IN ('READY', 'CHARGING')
            """,
            (uid,),
        )

        # 2. Scrub PII on bookings & ratings while keeping financial metrics intact
        conn.execute(
            "UPDATE bookings SET name = 'Deleted User', phone = 'REDACTED' WHERE user_id = ?",
            (uid,),
        )
        conn.execute(
            "UPDATE reports SET reporter_name = 'Deleted User' WHERE user_id = ?",
            (uid,),
        )
        conn.execute(
            "UPDATE user_consents SET ip_address = NULL, granted = 0, withdrawn_at = COALESCE(withdrawn_at, ?) WHERE user_id = ?",
            (now, uid),
        )

        # 3. Suspend and scrub PII from user's owned host stations
        conn.execute(
            """
            UPDATE hosts_stations
            SET host_name = 'Deleted Host', host_phone = '0000000000', host_upi_id = 'deleted@upi',
                host_status = 'paused', verification_status = 'suspended', verified = 0
            WHERE owner_user_id = ?
            """,
            (uid,),
        )

        # 4. Delete saved vehicles, release active holds & delete uploaded private photos
        conn.execute("DELETE FROM vehicles WHERE user_id = ?", (uid,))
        conn.execute("DELETE FROM host_photos WHERE owner_user_id = ?", (uid,))
        conn.execute(
            "UPDATE wallet_holds SET amount_paise = 0, status = 'RELEASED', released_at = ?, updated_at = ? WHERE user_id = ? AND status = 'ACTIVE'",
            (now, now, uid),
        )

        # 5. Anonymize user record itself
        conn.execute(
            """
            UPDATE users
            SET google_sub = NULL, driver_token = NULL, email = NULL, password_hash = NULL,
                name = 'Deleted User', picture_url = NULL, phone = NULL,
                phone_verified = 0, age_confirmed_18_plus = 0, is_deleted = 1, deleted_at = ?
            WHERE id = ?
            """,
            (now, uid),
        )

    secure_flag, samesite_flag = _cookie_policy(request)
    response.delete_cookie(key=USER_COOKIE_NAME, path="/", secure=secure_flag, samesite=samesite_flag)
    return {"ok": True, "deleted": True}


@profile_router.get("/export")
def export_my_data(user: dict[str, Any] = Depends(get_current_user)):
    """DPDP Data Principal right to access/export personal & transaction data as portable JSON."""
    uid = user["id"]
    with get_conn() as conn:
        u_row = conn.execute("SELECT * FROM users WHERE id = ?", (uid,)).fetchone()
        vehicles = [dict(r) for r in conn.execute("SELECT * FROM vehicles WHERE user_id = ?", (uid,)).fetchall()]
        bookings = [dict(r) for r in conn.execute("SELECT * FROM bookings WHERE user_id = ? ORDER BY created_at DESC", (uid,)).fetchall()]
        sessions = [dict(r) for r in conn.execute("SELECT * FROM sessions WHERE user_id = ? ORDER BY created_at DESC", (uid,)).fetchall()]
        ratings = [dict(r) for r in conn.execute("SELECT * FROM ratings WHERE user_id = ? ORDER BY created_at DESC", (uid,)).fetchall()]
        consents = [dict(r) for r in conn.execute("SELECT * FROM user_consents WHERE user_id = ? ORDER BY created_at DESC", (uid,)).fetchall()]
        grievances = [dict(r) for r in conn.execute("SELECT * FROM grievances WHERE user_id = ? ORDER BY created_at DESC", (uid,)).fetchall()]
        wallet_txs = [dict(r) for r in conn.execute("SELECT * FROM wallet_transactions WHERE user_id = ? ORDER BY created_at DESC", (uid,)).fetchall()]
        hosts = []
        for h in conn.execute("SELECT * FROM hosts_stations WHERE owner_user_id = ?", (uid,)).fetchall():
            hd = dict(h)
            hd.pop("host_token", None)
            hd["host_upi_id_masked"] = mask_upi(hd.pop("host_upi_id", None))
            hosts.append(hd)

    return {
        "exported_at": datetime.now(timezone.utc).isoformat(),
        "schema_version": "dpdp-export-v1",
        "profile": serialize_user(u_row),
        "age_confirmed_18_plus": bool(u_row["age_confirmed_18_plus"]) if u_row else False,
        "consents": consents,
        "vehicles": vehicles,
        "bookings": bookings,
        "sessions": sessions,
        "wallet_transactions": wallet_txs,
        "ratings": ratings,
        "host_stations": hosts,
        "grievances": grievances,
    }


@profile_router.get("/consents")
def get_my_consents(user: dict[str, Any] = Depends(get_current_user)):
    uid = user["id"]
    with get_conn() as conn:
        rows = conn.execute(
            "SELECT * FROM user_consents WHERE user_id = ? ORDER BY created_at DESC",
            (uid,),
        ).fetchall()
    latest: dict[str, dict[str, Any]] = {}
    for r in rows:
        p = r["purpose"]
        if p not in latest:
            latest[p] = {**dict(r), "granted": bool(r["granted"])}
    return {
        "consent_version": CONSENT_VERSION,
        "purposes": ALLOWED_CONSENT_PURPOSES,
        "current": latest,
        "history": [{**dict(r), "granted": bool(r["granted"])} for r in rows[:30]],
    }


@profile_router.post("/consents")
def update_my_consent(body: ConsentUpdateRequest, request: Request, user: dict[str, Any] = Depends(get_current_user)):
    uid = user["id"]
    ip = get_client_ip(request)
    with get_conn() as conn:
        record_user_consent_rows(
            conn,
            uid,
            [body.purpose],
            granted=body.granted,
            consent_text=f"User {'granted' if body.granted else 'withdrew'} consent for {body.purpose}.",
            ip_address=ip,
            version=sanitize_text(body.version, max_len=32) or CONSENT_VERSION,
        )
    return {"ok": True, "purpose": body.purpose, "granted": body.granted, "version": CONSENT_VERSION}


@privacy_router.get("/grievance-info")
def grievance_info():
    return {
        "officer_name": os.environ.get("GRIEVANCE_OFFICER_NAME", "<GRIEVANCE_OFFICER_NAME>"),
        "officer_email": os.environ.get("GRIEVANCE_OFFICER_EMAIL", "<EMAIL>"),
        "acknowledgement_sla": "24 hours",
        "resolution_sla": "15 days (DPDP Act, 2023)",
    }


@privacy_router.post("/grievance")
def submit_grievance(
    body: GrievanceRequest,
    request: Request,
    authorization: Optional[str] = Header(default=None),
):
    ip = get_client_ip(request)
    grievance_rate_limiter.consume(ip, "Too many grievance submissions. Please wait before submitting again.")
    verify_turnstile_token(body.cf_turnstile_response, ip, expected_action="grievance")

    email = sanitize_text(body.email, max_len=160).lower()
    if not re.match(r"^[^@\s]+@[^@\s]+\.[^@\s]+$", email):
        raise HTTPException(status_code=422, detail="Enter a valid contact email address.")

    uid: Optional[str] = None
    tok = _extract_user_jwt(request, authorization)
    if tok:
        try:
            import jwt as pyjwt
            payload = pyjwt.decode(tok, _user_jwt_secret(), algorithms=[JWT_ALGORITHM])
            if payload.get("scope") == "user" and payload.get("role") == "user":
                uid = payload.get("sub")
        except Exception:
            uid = None

    gid = f"GRV-{uuid.uuid4().hex[:8].upper()}"
    now_iso = datetime.now(timezone.utc).isoformat()
    with get_conn() as conn:
        conn.execute(
            """
            INSERT INTO grievances (
                grievance_id, user_id, name, email, category, subject, message, status, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, 'open', ?)
            """,
            (gid, uid, body.name, email, body.category, body.subject, body.message, now_iso),
        )
    return {
        "ok": True,
        "grievance_id": gid,
        "status": "open",
        "message": "Your grievance has been logged with the VoltRoute Grievance Officer.",
    }
