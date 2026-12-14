"""User Profile, Vehicles, Earnings, Stats, Host Links, and Account Deletion API."""
import json
import re
import uuid
from datetime import datetime, timezone
from typing import Any, Literal, Optional

from fastapi import APIRouter, Depends, HTTPException, Response
from pydantic import BaseModel, Field, field_validator

from auth import USER_COOKIE_NAME, get_current_user, serialize_user
from db import (
    DEFAULT_NOTIFICATION_PREFS,
    claim_legacy_records_for_verified_phone,
    get_app_settings,
    get_conn,
)

profile_router = APIRouter(prefix="/api/profile", tags=["profile"])


class ProfilePatchRequest(BaseModel):
    name: Optional[str] = Field(None, min_length=2, max_length=100)
    phone: Optional[str] = Field(None, max_length=20)
    language: Optional[Literal["en", "hi", "kn", "ta", "te"]] = None
    notification_prefs: Optional[dict[str, bool]] = None

    @field_validator("phone")
    @classmethod
    def validate_opt_phone(cls, v: Optional[str]) -> Optional[str]:
        if v is None or v.strip() == "":
            return None if v is None else ""
        digits = re.sub(r"\D", "", v)
        if len(digits) < 10 or len(digits) > 15:
            raise ValueError("Phone number must contain 10 to 15 digits")
        return v.strip()


class VehicleCreateRequest(BaseModel):
    model: str = Field(..., min_length=2, max_length=100)
    range_km: float = Field(..., ge=20, le=1200)
    battery_kwh: float = Field(..., ge=1, le=250)
    connector_type: Literal["CCS2", "Type2", "Bharat AC-001", "15A socket", "CHAdeMO"] = "CCS2"
    plate_number: Optional[str] = Field(None, max_length=20)
    is_default: bool = False


class VehiclePatchRequest(BaseModel):
    model: Optional[str] = Field(None, min_length=2, max_length=100)
    range_km: Optional[float] = Field(None, ge=20, le=1200)
    battery_kwh: Optional[float] = Field(None, ge=1, le=250)
    connector_type: Optional[Literal["CCS2", "Type2", "Bharat AC-001", "15A socket", "CHAdeMO"]] = None
    plate_number: Optional[str] = Field(None, max_length=20)
    is_default: Optional[bool] = None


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
    out = serialize_user(row)
    out["host_stations_count"] = int(hosts_cnt)
    out["vehicles_count"] = int(vehicles_cnt)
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
                id, user_id, model, range_km, battery_kwh, connector_type, plate_number, is_default, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                vid,
                uid,
                body.model.strip(),
                float(body.range_km),
                float(body.battery_kwh),
                body.connector_type,
                body.plate_number.strip().upper() if body.plate_number and body.plate_number.strip() else None,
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

        conn.execute(
            """
            UPDATE vehicles
            SET model = ?, range_km = ?, battery_kwh = ?, connector_type = ?, plate_number = ?, is_default = ?
            WHERE id = ?
            """,
            (new_model, new_range, new_kwh, new_conn, new_plate, new_default, vehicle_id),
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
    total_kwh = round(float(agg["total_kwh"] or 0.0), 2)
    return {
        "total_kwh_charged": total_kwh,
        "money_spent": round(float(agg["money_spent"] or 0.0), 2),
        "co2_saved_kg": round(total_kwh * 0.7, 2),
        "co2_estimate_label": "estimated",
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
def delete_my_account(response: Response, user: dict[str, Any] = Depends(get_current_user)):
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

        # 4. Delete saved vehicles
        conn.execute("DELETE FROM vehicles WHERE user_id = ?", (uid,))

        # 5. Anonymize user record itself
        conn.execute(
            """
            UPDATE users
            SET google_sub = NULL, driver_token = NULL, email = NULL, password_hash = NULL,
                name = 'Deleted User', picture_url = NULL, phone = NULL,
                phone_verified = 0, is_deleted = 1, deleted_at = ?
            WHERE id = ?
            """,
            (now, uid),
        )

    response.delete_cookie(key=USER_COOKIE_NAME, path="/")
    return {"ok": True, "deleted": True}
