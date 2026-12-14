"""Live EV charging wallet, pre-auth hold, atomic billing tick, and settlement engine."""
from __future__ import annotations

import json
import math
import os
import secrets
import uuid
from datetime import datetime, timezone
from typing import Any, Callable, Optional

from fastapi import HTTPException

from db import acquire_user_write_lock, get_app_settings, record_audit_log
from metering import (
    SIMULATED_METER_LABEL,
    get_meter_provider,
    infer_vehicle_max_kw,
    resolve_meter_mode,
)

WALLET_MODE = os.environ.get("WALLET_MODE", "simulated").strip().lower() or "simulated"


def utc_now() -> datetime:
    """Central clock helper so tests can drive exact time without sleeping."""
    return datetime.now(timezone.utc)


def _parse_iso(value: Optional[str]) -> Optional[datetime]:
    if not value:
        return None
    try:
        dt = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
        return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)
    except Exception:
        return None


def _insert_wallet_tx(
    conn: Any,
    *,
    user_id: str,
    tx_type: str,
    direction: str,
    amount_paise: int,
    balance_after_paise: int,
    description: str,
    session_id: Optional[str] = None,
    station_id: Optional[str] = None,
    station_name: Optional[str] = None,
    metadata: Optional[dict[str, Any]] = None,
    now_iso: str,
) -> str:
    tx_id = f"TXN-{uuid.uuid4().hex[:10].upper()}"
    conn.execute(
        """
        INSERT INTO wallet_transactions (
            tx_id, user_id, tx_type, direction, amount_paise, balance_after_paise,
            session_id, station_id, station_name, description, metadata_json,
            created_at, updated_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            tx_id,
            user_id,
            tx_type,
            direction,
            int(amount_paise),
            int(balance_after_paise),
            session_id,
            station_id,
            station_name,
            description,
            json.dumps(metadata) if metadata is not None else None,
            now_iso,
            now_iso,
        ),
    )
    return tx_id


def _upsert_session_charge_tx(
    conn: Any,
    *,
    user_id: str,
    session_id: str,
    station_id: str,
    station_name: str,
    total_billed_paise: int,
    balance_after_paise: int,
    kwh_metered: float,
    status: str,
    now_iso: str,
    extra_meta: Optional[dict[str, Any]] = None,
) -> None:
    """Keep a single aggregated wallet_transactions row of type 'charge' per charging session."""
    existing = conn.execute(
        "SELECT tx_id, metadata_json FROM wallet_transactions WHERE session_id = ? AND tx_type = 'charge'",
        (session_id,),
    ).fetchone()
    desc = (
        f"Charging at {station_name} (In progress)"
        if status == "CHARGING"
        else f"Charging at {station_name}"
    )
    prev_meta = {}
    if existing and existing["metadata_json"]:
        try:
            prev_meta = json.loads(existing["metadata_json"])
        except Exception:
            prev_meta = {}
    meta = {
        **prev_meta,
        "session_status": status,
        "kwh": round(float(kwh_metered), 4),
        **(extra_meta or {}),
    }
    if existing:
        conn.execute(
            """
            UPDATE wallet_transactions
            SET amount_paise = ?, balance_after_paise = ?, description = ?,
                metadata_json = ?, updated_at = ?
            WHERE tx_id = ?
            """,
            (
                int(total_billed_paise),
                int(balance_after_paise),
                desc,
                json.dumps(meta),
                now_iso,
                existing["tx_id"],
            ),
        )
    else:
        _insert_wallet_tx(
            conn,
            user_id=user_id,
            tx_type="charge",
            direction="debit",
            amount_paise=int(total_billed_paise),
            balance_after_paise=int(balance_after_paise),
            description=desc,
            session_id=session_id,
            station_id=station_id,
            station_name=station_name,
            metadata=meta,
            now_iso=now_iso,
        )


def _record_minute_ledger(
    conn: Any,
    *,
    session_id: str,
    minute_bucket: int,
    kwh_delta: float,
    amount_paise: int,
    now_iso: str,
) -> None:
    ledger_id = f"LDG-{uuid.uuid4().hex[:10].upper()}"
    conn.execute(
        """
        INSERT INTO session_ledger (
            ledger_id, session_id, minute_bucket, kwh_delta, amount_paise, tick_count, created_at, updated_at
        ) VALUES (?, ?, ?, ?, ?, 1, ?, ?)
        ON CONFLICT(session_id, minute_bucket) DO UPDATE SET
            kwh_delta = session_ledger.kwh_delta + excluded.kwh_delta,
            amount_paise = session_ledger.amount_paise + excluded.amount_paise,
            tick_count = session_ledger.tick_count + 1,
            updated_at = excluded.updated_at
        """,
        (ledger_id, session_id, int(minute_bucket), round(float(kwh_delta), 6), int(amount_paise), now_iso, now_iso),
    )


def _get_station_snapshot(conn: Any, station_id: str) -> dict[str, Any]:
    pub = conn.execute("SELECT * FROM public_stations WHERE station_id = ?", (station_id,)).fetchone()
    if pub:
        kw = float(pub["charger_kw"] or pub["charging_rate"] or 50.0)
        return {
            "station_id": pub["station_id"],
            "name": pub["name"],
            "station_type": "public",
            "charger_kw": kw,
            "price_per_kwh": float(pub["price_per_kwh"] or 18.0),
            "owner_user_id": None,
        }
    host = conn.execute("SELECT * FROM hosts_stations WHERE station_id = ?", (station_id,)).fetchone()
    if host:
        return {
            "station_id": host["station_id"],
            "name": host["name"],
            "station_type": "host",
            "charger_kw": float(host["charger_kw"] or 7.4),
            "price_per_kwh": float(host["price_per_kwh"] or 18.0),
            "owner_user_id": host["owner_user_id"],
        }
    # External OSM/Google live station booked via fallback registry
    return {
        "station_id": station_id,
        "name": "VoltRoute Partner Charger",
        "station_type": "public",
        "charger_kw": 22.0,
        "price_per_kwh": 18.0,
        "owner_user_id": None,
    }


def _rate_metrics(
    *,
    charger_kw: float,
    vehicle_max_kw: float,
    price_per_kwh_paise: int,
    tick_seconds: int,
    wallet_balance_paise: int,
) -> tuple[float, float, int, float]:
    eff_kw = min(max(0.5, charger_kw), vehicle_max_kw) if vehicle_max_kw > 0 else max(0.5, charger_kw)
    paise_per_second = (eff_kw * float(price_per_kwh_paise)) / 3600.0
    next_tick_kwh = round(eff_kw * (max(1, tick_seconds) / 3600.0), 6)
    next_tick_cost_paise = max(1, int(round(next_tick_kwh * price_paise_safe(price_per_kwh_paise))))
    if paise_per_second <= 0:
        minutes_left = 999.0
    else:
        minutes_left = round((max(0, wallet_balance_paise) / paise_per_second) / 60.0, 2)
    return round(eff_kw, 2), round(paise_per_second, 4), next_tick_cost_paise, minutes_left


def price_paise_safe(price_per_kwh_paise: int) -> int:
    return max(1, int(price_per_kwh_paise or 100))


def _atomic_debit_wallet(conn: Any, user_id: str, amount_paise: int) -> int:
    """Deduct up to balance atomically (`WHERE wallet_balance_paise >= ?`). Raises 409 on race underflow."""
    amt = int(amount_paise)
    if amt <= 0:
        row = conn.execute("SELECT wallet_balance_paise FROM users WHERE id = ?", (user_id,)).fetchone()
        return int(row["wallet_balance_paise"] or 0) if row else 0
    cur = conn.execute(
        """
        UPDATE users
        SET wallet_balance_paise = wallet_balance_paise - ?
        WHERE id = ? AND wallet_balance_paise >= ?
        """,
        (amt, user_id, amt),
    )
    if cur.rowcount != 1:
        raise HTTPException(status_code=409, detail="Insufficient wallet balance during atomic deduction")
    row = conn.execute("SELECT wallet_balance_paise FROM users WHERE id = ?", (user_id,)).fetchone()
    return int(row["wallet_balance_paise"] or 0)


def _refresh_session_warning_after_topup(conn: Any, user_id: str, settings: dict[str, Any], now_iso: str) -> None:
    sess = conn.execute(
        "SELECT * FROM sessions WHERE user_id = ? AND status = 'CHARGING' AND billing_mode = 'wallet'",
        (user_id,),
    ).fetchone()
    if not sess:
        return
    u = conn.execute("SELECT wallet_balance_paise FROM users WHERE id = ?", (user_id,)).fetchone()
    bal = int(u["wallet_balance_paise"] or 0) if u else 0
    tick_sec = int(settings.get("billing_tick_seconds", 10))
    low_min = float(settings.get("low_balance_warning_minutes", 3.0))
    price_paise = int(sess["price_per_kwh_paise"] or round(float(sess["price_per_kwh"]) * 100))
    _, _, next_tick_cost, mins_left = _rate_metrics(
        charger_kw=float(sess["charger_kw"] or 7.4),
        vehicle_max_kw=float(sess["vehicle_max_kw"] or 0.0),
        price_per_kwh_paise=price_paise,
        tick_seconds=tick_sec,
        wallet_balance_paise=bal,
    )
    new_auto_pending = 0 if bal >= next_tick_cost else 1
    new_warning = "low_balance" if mins_left < low_min else None
    conn.execute(
        """
        UPDATE sessions
        SET auto_stop_pending = ?, warning = ?, last_tick_at = COALESCE(last_tick_at, ?)
        WHERE session_id = ?
        """,
        (new_auto_pending, new_warning, now_iso, sess["session_id"]),
    )


def get_wallet_summary(
    conn: Any,
    uid: str,
    settings: Optional[dict[str, Any]] = None,
    tx_limit: int = 50,
) -> dict[str, Any]:
    settings = settings or get_app_settings(conn)
    u = conn.execute(
        "SELECT wallet_balance_paise, session_due_paise, green_credits FROM users WHERE id = ?",
        (uid,),
    ).fetchone()
    if not u:
        raise HTTPException(status_code=404, detail="User not found")
    bal = int(u["wallet_balance_paise"] or 0)
    due = int(u["session_due_paise"] or 0)
    credits = int(u["green_credits"] or 0)

    hold_row = conn.execute(
        "SELECT COALESCE(SUM(amount_paise), 0) AS total_hold FROM wallet_holds WHERE user_id = ? AND status = 'ACTIVE'",
        (uid,),
    ).fetchone()
    active_hold = int(hold_row["total_hold"] or 0) if hold_row else 0
    available = max(0, bal - active_hold)

    tx_rows = conn.execute(
        """
        SELECT wt.*, s.status AS session_status, s.kwh_delivered, s.kwh_metered,
               s.price_per_kwh_paise, s.stop_reason, s.reserved_paise,
               s.co2_saved_kg, s.green_credits_awarded
        FROM wallet_transactions wt
        LEFT JOIN sessions s ON s.session_id = wt.session_id
        WHERE wt.user_id = ?
        ORDER BY wt.created_at DESC
        LIMIT ?
        """,
        (uid, tx_limit),
    ).fetchall()

    txs = []
    for r in tx_rows:
        item = dict(r)
        meta = None
        if item.get("metadata_json"):
            try:
                meta = json.loads(item["metadata_json"])
            except Exception:
                meta = None
        in_prog = item.get("tx_type") == "charge" and item.get("session_status") == "CHARGING"
        ledger = []
        if item.get("session_id") and item.get("tx_type") == "charge":
            ld_rows = conn.execute(
                "SELECT minute_bucket, kwh_delta, amount_paise, tick_count FROM session_ledger WHERE session_id = ? ORDER BY minute_bucket ASC",
                (item["session_id"],),
            ).fetchall()
            ledger = [dict(lr) for lr in ld_rows]
        item.pop("metadata_json", None)
        item["metadata"] = meta
        item["in_progress"] = in_prog
        item["display_status"] = "In progress" if in_prog else (item.get("session_status") or "SETTLED")
        item["ledger"] = ledger
        txs.append(item)

    return {
        "wallet_mode": WALLET_MODE,
        "simulated": WALLET_MODE == "simulated",
        "balance_paise": bal,
        "active_hold_paise": active_hold,
        "available_balance_paise": available,
        "session_due_paise": due,
        "green_credits": credits,
        "min_start_balance_paise": int(settings.get("min_start_balance_paise", 2000)),
        "preauth_hold_paise": int(settings.get("preauth_hold_paise", 20000)),
        "transactions": txs,
    }


def topup_wallet(
    conn: Any,
    uid: str,
    amount_paise: int,
    note: Optional[str] = None,
    now: Optional[datetime] = None,
) -> dict[str, Any]:
    if amount_paise < 100 or amount_paise > 2_000_000:
        raise HTTPException(status_code=422, detail="Top-up amount must be between ₹1 (100 paise) and ₹20,000.")

    now_dt = now or utc_now()
    now_iso = now_dt.isoformat()
    settings = get_app_settings(conn)

    # Catch up any active session up to `now` BEFORE adding new money so ticks prior to top-up settle honestly.
    active = conn.execute(
        "SELECT session_id FROM sessions WHERE user_id = ? AND status = 'CHARGING' AND billing_mode = 'wallet'",
        (uid,),
    ).fetchone()
    if active:
        process_session_tick(conn, active["session_id"], now=now_dt)

    acquire_user_write_lock(conn, uid)
    u = conn.execute(
        "SELECT wallet_balance_paise, session_due_paise, is_deleted FROM users WHERE id = ?",
        (uid,),
    ).fetchone()
    if not u or u["is_deleted"]:
        raise HTTPException(status_code=404, detail="User not found")

    cur_bal = int(u["wallet_balance_paise"] or 0)
    cur_due = int(u["session_due_paise"] or 0)
    after_topup = cur_bal + amount_paise
    cleared_due = min(cur_due, amount_paise)
    final_bal = after_topup - cleared_due
    new_due = cur_due - cleared_due

    conn.execute(
        "UPDATE users SET wallet_balance_paise = ?, session_due_paise = ? WHERE id = ?",
        (final_bal, new_due, uid),
    )

    desc = note or "Simulated wallet top-up (no real charge)"
    _insert_wallet_tx(
        conn,
        user_id=uid,
        tx_type="topup",
        direction="credit",
        amount_paise=amount_paise,
        balance_after_paise=after_topup,
        description=desc,
        metadata={"wallet_mode": WALLET_MODE, "simulated": WALLET_MODE == "simulated"},
        now_iso=now_iso,
    )
    if cleared_due > 0:
        _insert_wallet_tx(
            conn,
            user_id=uid,
            tx_type="due_settlement",
            direction="debit",
            amount_paise=cleared_due,
            balance_after_paise=final_bal,
            description=f"Cleared pending session shortfall (₹{cleared_due / 100:.2f})",
            now_iso=now_iso,
        )

    _refresh_session_warning_after_topup(conn, uid, settings, now_iso)
    summary = get_wallet_summary(conn, uid, settings=settings)
    summary["cleared_due_paise"] = cleared_due
    summary["topup_amount_paise"] = amount_paise
    return summary


def adjust_wallet_admin(
    conn: Any,
    uid: str,
    delta_paise: int,
    reason: str,
    admin: dict[str, Any],
) -> dict[str, Any]:
    if delta_paise == 0:
        raise HTTPException(status_code=422, detail="Adjustment delta_paise cannot be zero")
    now_iso = utc_now().isoformat()
    acquire_user_write_lock(conn, uid)
    u = conn.execute("SELECT id, wallet_balance_paise, session_due_paise FROM users WHERE id = ?", (uid,)).fetchone()
    if not u:
        raise HTTPException(status_code=404, detail="User not found")
    before_bal = int(u["wallet_balance_paise"] or 0)
    new_bal = max(0, before_bal + int(delta_paise))
    actual_delta = new_bal - before_bal
    conn.execute("UPDATE users SET wallet_balance_paise = ? WHERE id = ?", (new_bal, uid))
    _insert_wallet_tx(
        conn,
        user_id=uid,
        tx_type="admin_adjustment",
        direction="credit" if actual_delta >= 0 else "debit",
        amount_paise=abs(actual_delta),
        balance_after_paise=new_bal,
        description=f"Admin adjustment: {reason}",
        metadata={"admin_email": admin["email"], "requested_delta_paise": delta_paise},
        now_iso=now_iso,
    )
    record_audit_log(
        conn,
        admin["admin_id"],
        admin["email"],
        "wallet_adjust",
        "user",
        uid,
        {"wallet_balance_paise": before_bal},
        {"wallet_balance_paise": new_bal, "delta_paise": actual_delta, "reason": reason},
    )
    return get_wallet_summary(conn, uid)


def _start_wallet_session_internal(
    conn: Any,
    *,
    booking: dict[str, Any],
    user_id: str,
    settings: dict[str, Any],
    now: datetime,
) -> dict[str, Any]:
    meter_mode = resolve_meter_mode(settings)
    if meter_mode == "ocpp":
        raise HTTPException(
            status_code=501,
            detail="OCPP / smart meter telemetry is not connected yet. Set METER_MODE to simulated or manual.",
        )

    acquire_user_write_lock(conn, user_id)
    u = conn.execute(
        "SELECT id, wallet_balance_paise, session_due_paise, is_blocked, blocked, is_deleted FROM users WHERE id = ?",
        (user_id,),
    ).fetchone()
    if not u or u["is_deleted"]:
        raise HTTPException(status_code=404, detail="Driver account not found")
    if u["is_blocked"] or u["blocked"]:
        raise HTTPException(status_code=403, detail="Account is blocked from starting sessions")

    due = int(u["session_due_paise"] or 0)
    if due > 0:
        raise HTTPException(
            status_code=402,
            detail=f"You have an unpaid session shortfall of ₹{due / 100:.2f}. Top up your wallet to clear it first.",
        )

    existing_active = conn.execute(
        "SELECT session_id FROM sessions WHERE user_id = ? AND status = 'CHARGING'",
        (user_id,),
    ).fetchone()
    if existing_active:
        raise HTTPException(
            status_code=409,
            detail="You already have an active charging session running. Stop it before starting another.",
        )

    bal = int(u["wallet_balance_paise"] or 0)
    hold_row = conn.execute(
        "SELECT COALESCE(SUM(amount_paise), 0) AS h FROM wallet_holds WHERE user_id = ? AND status = 'ACTIVE'",
        (user_id,),
    ).fetchone()
    active_holds = int(hold_row["h"] or 0) if hold_row else 0
    available = max(0, bal - active_holds)
    min_start = int(settings.get("min_start_balance_paise", 2000))
    if available < min_start:
        raise HTTPException(
            status_code=402,
            detail=f"Minimum wallet balance of ₹{min_start / 100:.2f} required to start charging. Add money first.",
        )

    station = _get_station_snapshot(conn, booking["station_id"])
    price_paise = max(100, int(round(float(station["price_per_kwh"]) * 100)))
    charger_kw = max(0.5, float(station["charger_kw"] or 7.4))
    veh_row = conn.execute(
        "SELECT * FROM vehicles WHERE user_id = ? ORDER BY is_default DESC, created_at DESC LIMIT 1",
        (user_id,),
    ).fetchone()
    vehicle_max_kw = infer_vehicle_max_kw(dict(veh_row) if veh_row else None, charger_kw)
    target_kwh = max(1.0, float(booking.get("required_charge") or 20.0))

    preauth_cap = int(settings.get("preauth_hold_paise", 20000))
    est_target_paise = max(100, int(round(target_kwh * price_paise)))
    reserved_paise = min(available, preauth_cap, est_target_paise)

    now_iso = now.isoformat()
    end_dt = _parse_iso(booking.get("end_time"))
    window_end_iso = end_dt.isoformat() if (end_dt and end_dt > now) else None

    tick_sec = int(settings.get("billing_tick_seconds", 10))
    low_min = float(settings.get("low_balance_warning_minutes", 3.0))
    _, _, next_tick_cost, mins_left = _rate_metrics(
        charger_kw=charger_kw,
        vehicle_max_kw=vehicle_max_kw,
        price_per_kwh_paise=price_paise,
        tick_seconds=tick_sec,
        wallet_balance_paise=bal,
    )
    init_warning = "low_balance" if mins_left < low_min else None
    init_auto_pending = 1 if bal < next_tick_cost else 0

    existing_sess = conn.execute(
        "SELECT * FROM sessions WHERE booking_id = ?",
        (booking["booking_id"],),
    ).fetchone()
    if existing_sess:
        if existing_sess["status"] not in ("READY",):
            raise HTTPException(
                status_code=409,
                detail=f"Session cannot be activated from status {existing_sess['status']}",
            )
        session_id = existing_sess["session_id"]
        conn.execute(
            """
            UPDATE sessions
            SET status = 'CHARGING', price_per_kwh = ?, price_per_kwh_paise = ?,
                charger_kw = ?, vehicle_max_kw = ?, meter_mode = ?, billing_mode = 'wallet',
                reserved_paise = ?, billed_paise = 0, kwh_metered = 0.0, kwh_delivered = 0.0,
                amount = 0.0, target_kwh = ?, stop_reason = NULL, warning = ?,
                auto_stop_pending = ?, last_tick_at = ?, last_tick_seq = 0, last_tick_id = NULL,
                window_end_at = ?, settled_at = NULL, started_at = ?
            WHERE session_id = ?
            """,
            (
                round(price_paise / 100.0, 2),
                price_paise,
                charger_kw,
                vehicle_max_kw,
                meter_mode,
                reserved_paise,
                target_kwh,
                init_warning,
                init_auto_pending,
                now_iso,
                window_end_iso,
                now_iso,
                session_id,
            ),
        )
    else:
        session_id = f"SES-{uuid.uuid4().hex[:8].upper()}"
        conn.execute(
            """
            INSERT INTO sessions (
                session_id, booking_id, station_id, user_id, driver_token,
                price_per_kwh, price_per_kwh_paise, charger_kw, vehicle_max_kw,
                meter_mode, billing_mode, status, kwh_delivered, kwh_metered, target_kwh,
                amount, reserved_paise, billed_paise, platform_fee, net_host_amount,
                payment_status, warning, auto_stop_pending, last_tick_at, last_tick_seq,
                window_end_at, started_at, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'wallet', 'CHARGING', 0.0, 0.0, ?, 0.0, ?, 0, 0.0, 0.0, 'UNPAID', ?, ?, ?, 0, ?, ?, ?)
            """,
            (
                session_id,
                booking["booking_id"],
                booking["station_id"],
                user_id,
                booking.get("driver_token") or user_id,
                round(price_paise / 100.0, 2),
                price_paise,
                charger_kw,
                vehicle_max_kw,
                meter_mode,
                target_kwh,
                reserved_paise,
                init_warning,
                init_auto_pending,
                now_iso,
                window_end_iso,
                now_iso,
                now_iso,
            ),
        )

    conn.execute("UPDATE bookings SET status = 'CHARGING' WHERE booking_id = ?", (booking["booking_id"],))

    hold_id = f"HLD-{uuid.uuid4().hex[:10].upper()}"
    conn.execute(
        """
        INSERT INTO wallet_holds (
            hold_id, session_id, user_id, initial_paise, amount_paise, status, created_at, updated_at
        ) VALUES (?, ?, ?, ?, ?, 'ACTIVE', ?, ?)
        ON CONFLICT(session_id) DO UPDATE SET
            initial_paise = excluded.initial_paise,
            amount_paise = excluded.amount_paise,
            status = 'ACTIVE',
            updated_at = excluded.updated_at,
            released_at = NULL
        """,
        (hold_id, session_id, user_id, reserved_paise, reserved_paise, now_iso, now_iso),
    )

    if reserved_paise > 0:
        _insert_wallet_tx(
            conn,
            user_id=user_id,
            tx_type="hold",
            direction="hold",
            amount_paise=reserved_paise,
            balance_after_paise=bal,
            session_id=session_id,
            station_id=station["station_id"],
            station_name=station["name"],
            description=f"Pre-auth wallet hold for charging at {station['name']}",
            metadata={"reserved_paise": reserved_paise},
            now_iso=now_iso,
        )

    return build_live_session_payload(conn, session_id, now=now)


def activate_session_from_booking(
    conn: Any,
    *,
    uid: str,
    booking_id: str,
    activation_code: str,
    now: Optional[datetime] = None,
) -> dict[str, Any]:
    now_dt = now or utc_now()
    row = conn.execute("SELECT * FROM bookings WHERE booking_id = ?", (booking_id.strip(),)).fetchone()
    if not row:
        raise HTTPException(status_code=404, detail="Booking not found")
    booking = dict(row)
    if booking.get("user_id") != uid and booking.get("driver_token") != uid:
        raise HTTPException(status_code=403, detail="Not authorized to activate this booking")
    if booking["status"] not in ("CONFIRMED", "ACCEPTED"):
        raise HTTPException(
            status_code=409,
            detail=f"Booking cannot be activated in status {booking['status']}",
        )
    expected_code = str(booking.get("activation_code") or "").strip()
    supplied_code = str(activation_code or "").strip()
    if not expected_code or not secrets.compare_digest(expected_code, supplied_code):
        raise HTTPException(status_code=403, detail="Invalid 6-digit activation code")

    settings = get_app_settings(conn)
    return _start_wallet_session_internal(
        conn, booking=booking, user_id=uid, settings=settings, now=now_dt
    )


def start_session_from_host(
    conn: Any,
    *,
    session_or_booking_id: str,
    actor_user: dict[str, Any],
    x_host_token: Optional[str],
    verify_host_owner_fn: Callable[..., dict[str, Any]],
    now: Optional[datetime] = None,
) -> dict[str, Any]:
    """Start host session: uses wallet live billing if driver funded wallet, otherwise legacy direct-UPI."""
    now_dt = now or utc_now()
    sess = conn.execute(
        "SELECT * FROM sessions WHERE session_id = ? OR booking_id = ?",
        (session_or_booking_id, session_or_booking_id),
    ).fetchone()
    if not sess:
        raise HTTPException(status_code=404, detail="Session not found")
    verify_host_owner_fn(conn, sess["station_id"], actor_user, x_host_token)

    if sess["status"] != "READY":
        raise HTTPException(status_code=409, detail=f"Session cannot start from status {sess['status']}")

    booking_row = conn.execute("SELECT * FROM bookings WHERE booking_id = ?", (sess["booking_id"],)).fetchone()
    booking = dict(booking_row) if booking_row else None
    driver_uid = sess["user_id"] or (booking.get("user_id") if booking else None)
    settings = get_app_settings(conn)

    if driver_uid and booking:
        u = conn.execute(
            "SELECT wallet_balance_paise, session_due_paise FROM users WHERE id = ?",
            (driver_uid,),
        ).fetchone()
        if u and int(u["session_due_paise"] or 0) > 0:
            raise HTTPException(status_code=402, detail="Driver has an unpaid session shortfall.")
        hold_r = conn.execute(
            "SELECT COALESCE(SUM(amount_paise), 0) AS h FROM wallet_holds WHERE user_id = ? AND status = 'ACTIVE'",
            (driver_uid,),
        ).fetchone()
        avail = int(u["wallet_balance_paise"] or 0) - int(hold_r["h"] or 0 if hold_r else 0) if u else 0
        min_start = int(settings.get("min_start_balance_paise", 2000))
        if avail >= min_start:
            payload = _start_wallet_session_internal(
                conn, booking=booking, user_id=driver_uid, settings=settings, now=now_dt
            )
            return {"ok": True, **payload}

    # Legacy P2P direct-UPI path (for zero-balance direct-UPI host flow & backward-compatible P2P tests)
    now_iso = now_dt.isoformat()
    station = _get_station_snapshot(conn, sess["station_id"])
    price_paise = max(100, int(round(float(sess["price_per_kwh"]) * 100)))
    conn.execute(
        """
        UPDATE sessions
        SET status = 'CHARGING', billing_mode = 'upi_postpaid', meter_mode = 'manual',
            price_per_kwh_paise = ?, charger_kw = ?, started_at = ?, last_tick_at = ?
        WHERE session_id = ?
        """,
        (price_paise, float(station["charger_kw"]), now_iso, now_iso, sess["session_id"]),
    )
    conn.execute("UPDATE bookings SET status = 'CHARGING' WHERE booking_id = ?", (sess["booking_id"],))
    return {"ok": True, "session_id": sess["session_id"], "status": "CHARGING", "started_at": now_iso}


def process_session_tick(
    conn: Any,
    session_id: str,
    *,
    now: Optional[datetime] = None,
    tick_id: Optional[str] = None,
    step_seconds_override: Optional[float] = None,
) -> dict[str, Any]:
    """Advance wallet live billing atomically (tick-idempotent + catch-up safe across restarts)."""
    now_dt = now or utc_now()
    sess = conn.execute("SELECT * FROM sessions WHERE session_id = ?", (session_id,)).fetchone()
    if not sess:
        raise HTTPException(status_code=404, detail="Session not found")
    if sess["status"] != "CHARGING" or sess["billing_mode"] != "wallet":
        return build_live_session_payload(conn, session_id, now=now_dt)

    uid = sess["user_id"] or sess["driver_token"]
    acquire_user_write_lock(conn, uid)
    # Re-fetch inside lock so parallel ticks never act on stale state
    sess = conn.execute("SELECT * FROM sessions WHERE session_id = ?", (session_id,)).fetchone()
    if not sess or sess["status"] != "CHARGING" or sess["billing_mode"] != "wallet":
        return build_live_session_payload(conn, session_id, now=now_dt)

    if tick_id and sess["last_tick_id"] == tick_id:
        return build_live_session_payload(conn, session_id, now=now_dt)

    settings = get_app_settings(conn)
    tick_sec = max(1, int(settings.get("billing_tick_seconds", 10)))
    low_min = float(settings.get("low_balance_warning_minutes", 3.0))
    provider = get_meter_provider(sess["meter_mode"] or "simulated")

    booking = conn.execute("SELECT station_name, end_time FROM bookings WHERE booking_id = ?", (sess["booking_id"],)).fetchone()
    station_name = booking["station_name"] if booking else "VoltRoute Charger"

    last_dt = _parse_iso(sess["last_tick_at"] or sess["started_at"]) or now_dt
    started_dt = _parse_iso(sess["started_at"]) or last_dt
    window_end_dt = _parse_iso(sess["window_end_at"])

    if step_seconds_override is not None:
        elapsed = max(0.0, float(step_seconds_override))
        steps_dt = [elapsed] if elapsed > 0 else []
        advance_to_end = True
    else:
        elapsed = max(0.0, (now_dt - last_dt).total_seconds())
        num_steps = int(elapsed // tick_sec)
        steps_dt = [float(tick_sec)] * num_steps
        advance_to_end = False

    price_paise = price_paise_safe(sess["price_per_kwh_paise"] or int(round(float(sess["price_per_kwh"]) * 100)))
    charger_kw = float(sess["charger_kw"] or 7.4)
    vehicle_max_kw = float(sess["vehicle_max_kw"] or 0.0)
    target_kwh = float(sess["target_kwh"] or 0.0)

    u_row = conn.execute("SELECT wallet_balance_paise FROM users WHERE id = ?", (uid,)).fetchone()
    bal = int(u_row["wallet_balance_paise"] or 0) if u_row else 0
    hold_row = conn.execute("SELECT amount_paise FROM wallet_holds WHERE session_id = ? AND status = 'ACTIVE'", (session_id,)).fetchone()
    hold_rem = int(hold_row["amount_paise"] or 0) if hold_row else 0

    kwh_metered = float(sess["kwh_metered"] or 0.0)
    billed_paise = int(sess["billed_paise"] or 0)
    tick_seq = int(sess["last_tick_seq"] or 0)
    auto_pending = bool(sess["auto_stop_pending"])

    _, _, next_tick_cost, mins_left = _rate_metrics(
        charger_kw=charger_kw,
        vehicle_max_kw=vehicle_max_kw,
        price_per_kwh_paise=price_paise,
        tick_seconds=tick_sec,
        wallet_balance_paise=bal,
    )

    if window_end_dt and now_dt >= window_end_dt and not steps_dt:
        return settle_session(conn, session_id, stop_reason="booking_window_ended", now=window_end_dt)

    cur_cursor_dt = last_dt
    stop_reason_triggered: Optional[str] = None
    ledger_deltas: dict[int, list[float | int]] = {}

    for step_dt in steps_dt:
        step_target_dt = cur_cursor_dt + timedelta_seconds(step_dt)

        if window_end_dt and step_target_dt >= window_end_dt:
            # Bill exact fraction up to window end then settle
            rem_dt = max(0.0, (window_end_dt - cur_cursor_dt).total_seconds())
            if rem_dt > 0 and bal >= 1:
                try:
                    rd = provider.read_delta(
                        charger_kw=charger_kw,
                        vehicle_max_kw=vehicle_max_kw,
                        elapsed_seconds=rem_dt,
                        previously_metered_kwh=kwh_metered,
                    )
                except NotImplementedError:
                    rd = None
                if rd:
                    c_p = min(bal, int(round(rd.kwh_delta * price_paise)))
                    if c_p > 0:
                        bal = _atomic_debit_wallet(conn, uid, c_p)
                        hold_rem = max(0, hold_rem - c_p)
                        billed_paise += c_p
                        kwh_metered = rd.total_kwh
                        bkt = max(0, int((window_end_dt - started_dt).total_seconds() // 60))
                        entry = ledger_deltas.setdefault(bkt, [0.0, 0])
                        entry[0] += rd.kwh_delta
                        entry[1] += c_p
            cur_cursor_dt = window_end_dt
            stop_reason_triggered = "booking_window_ended"
            break

        if (auto_pending and bal < next_tick_cost) or bal <= 0:
            stop_reason_triggered = "wallet_exhausted"
            break

        if target_kwh > 0 and kwh_metered >= target_kwh:
            stop_reason_triggered = "target_kwh_reached"
            break

        reading = provider.read_delta(
            charger_kw=charger_kw,
            vehicle_max_kw=vehicle_max_kw,
            elapsed_seconds=step_dt,
            previously_metered_kwh=kwh_metered,
        )
        charge_paise = int(round(reading.kwh_delta * price_paise))

        if charge_paise > bal:
            # Cannot cover this tick -> settle exhausted without letting balance go below zero
            stop_reason_triggered = "wallet_exhausted"
            break

        if charge_paise > 0:
            bal = _atomic_debit_wallet(conn, uid, charge_paise)
            hold_rem = max(0, hold_rem - charge_paise)
            billed_paise += charge_paise
        kwh_metered = reading.total_kwh
        tick_seq += 1
        cur_cursor_dt = step_target_dt
        bkt = max(0, int((cur_cursor_dt - started_dt).total_seconds() // 60))
        entry = ledger_deltas.setdefault(bkt, [0.0, 0])
        entry[0] += reading.kwh_delta
        entry[1] += charge_paise

        if target_kwh > 0 and kwh_metered >= target_kwh:
            stop_reason_triggered = "target_kwh_reached"
            break

        if bal == 0:
            stop_reason_triggered = "wallet_exhausted"
            break

        if bal < next_tick_cost:
            auto_pending = True
        else:
            auto_pending = False

    if steps_dt and (cur_cursor_dt != last_dt or tick_id):
        tick_iso = (now_dt if advance_to_end else cur_cursor_dt).isoformat()
        _, _, _, mins_left = _rate_metrics(
            charger_kw=charger_kw,
            vehicle_max_kw=vehicle_max_kw,
            price_per_kwh_paise=price_paise,
            tick_seconds=tick_sec,
            wallet_balance_paise=bal,
        )
        warning = "low_balance" if mins_left < low_min else None

        conn.execute(
            """
            UPDATE sessions
            SET kwh_metered = ?, kwh_delivered = ?, billed_paise = ?, amount = ?,
                last_tick_at = ?, last_tick_seq = ?, last_tick_id = COALESCE(?, last_tick_id),
                warning = ?, auto_stop_pending = ?
            WHERE session_id = ?
            """,
            (
                round(kwh_metered, 6),
                round(kwh_metered, 4),
                int(billed_paise),
                round(billed_paise / 100.0, 2),
                tick_iso,
                tick_seq,
                tick_id,
                warning,
                1 if auto_pending else 0,
                session_id,
            ),
        )
        conn.execute(
            "UPDATE wallet_holds SET amount_paise = ?, updated_at = ? WHERE session_id = ? AND status = 'ACTIVE'",
            (hold_rem, tick_iso, session_id),
        )
        _upsert_session_charge_tx(
            conn,
            user_id=uid,
            session_id=session_id,
            station_id=sess["station_id"],
            station_name=station_name,
            total_billed_paise=billed_paise,
            balance_after_paise=bal,
            kwh_metered=kwh_metered,
            status="CHARGING",
            now_iso=tick_iso,
        )
        for bkt, (d_kwh, d_paise) in ledger_deltas.items():
            _record_minute_ledger(
                conn,
                session_id=session_id,
                minute_bucket=bkt,
                kwh_delta=float(d_kwh),
                amount_paise=int(d_paise),
                now_iso=tick_iso,
            )

    if not stop_reason_triggered and window_end_dt and now_dt >= window_end_dt:
        stop_reason_triggered = "booking_window_ended"

    if stop_reason_triggered:
        return settle_session(
            conn,
            session_id,
            stop_reason=stop_reason_triggered,
            now=cur_cursor_dt if cur_cursor_dt > last_dt else now_dt,
        )

    return build_live_session_payload(conn, session_id, now=now_dt)


def timedelta_seconds(sec: float):
    from datetime import timedelta

    return timedelta(seconds=float(sec))


def settle_session(
    conn: Any,
    session_id: str,
    *,
    stop_reason: str,
    final_kwh: Optional[float] = None,
    now: Optional[datetime] = None,
) -> dict[str, Any]:
    """Idempotent single settlement function shared by driver stop, host complete, auto-stop & admin force-stop."""
    now_dt = now or utc_now()
    now_iso = now_dt.isoformat()
    sess = conn.execute("SELECT * FROM sessions WHERE session_id = ?", (session_id,)).fetchone()
    if not sess:
        raise HTTPException(status_code=404, detail="Session not found")

    if sess["status"] == "COMPLETED" and sess["settled_at"] is not None:
        return build_live_session_payload(conn, session_id, now=now_dt)

    uid = sess["user_id"] or sess["driver_token"]
    if uid:
        acquire_user_write_lock(conn, uid)
    sess = conn.execute("SELECT * FROM sessions WHERE session_id = ?", (session_id,)).fetchone()
    if sess["status"] == "COMPLETED" and sess["settled_at"] is not None:
        return build_live_session_payload(conn, session_id, now=now_dt)

    settings = get_app_settings(conn)
    fee_pct = float(settings.get("platform_fee_percent", 5.0))
    station = _get_station_snapshot(conn, sess["station_id"])
    station_name = station["name"]
    price_paise = price_paise_safe(sess["price_per_kwh_paise"] or int(round(float(sess["price_per_kwh"]) * 100)))

    # Legacy postpaid P2P compatibility path
    if sess["billing_mode"] == "upi_postpaid":
        eff_kwh = round(float(final_kwh if final_kwh is not None else sess["kwh_metered"] or 0.0), 4)
        final_amount_paise = int(round(eff_kwh * price_paise))
        platform_fee_paise = int(round(final_amount_paise * fee_pct / 100.0))
        net_host_paise = final_amount_paise - platform_fee_paise
        co2_kg = round(eff_kwh * 0.7, 2)
        credits = max(0, int(round(eff_kwh * 10)))

        conn.execute(
            """
            UPDATE sessions
            SET status = 'COMPLETED', kwh_delivered = ?, kwh_metered = ?,
                amount = ?, platform_fee = ?, net_host_amount = ?,
                stop_reason = ?, green_credits_awarded = ?, co2_saved_kg = ?,
                completed_at = ?, settled_at = ?
            WHERE session_id = ?
            """,
            (
                eff_kwh,
                eff_kwh,
                round(final_amount_paise / 100.0, 2),
                round(platform_fee_paise / 100.0, 2),
                round(net_host_paise / 100.0, 2),
                stop_reason,
                credits,
                co2_kg,
                now_iso,
                now_iso,
                session_id,
            ),
        )
        conn.execute("UPDATE bookings SET status = 'COMPLETED' WHERE booking_id = ?", (sess["booking_id"],))
        if uid and credits > 0:
            conn.execute("UPDATE users SET green_credits = green_credits + ? WHERE id = ?", (credits, uid))
        return build_live_session_payload(conn, session_id, now=now_dt)

    # Wallet live billing settlement path
    kwh_metered = float(sess["kwh_metered"] or 0.0)
    billed_paise = int(sess["billed_paise"] or 0)
    charger_kw = float(sess["charger_kw"] or 7.4)
    vehicle_max_kw = float(sess["vehicle_max_kw"] or 0.0)

    u_row = conn.execute("SELECT wallet_balance_paise FROM users WHERE id = ?", (uid,)).fetchone()
    bal = int(u_row["wallet_balance_paise"] or 0) if u_row else 0

    # Settle trailing partial seconds on graceful stop (simulated only) before computing exact final kWh
    meter_mode = str(sess["meter_mode"] or "simulated")
    if (
        stop_reason in ("driver_stop", "host_complete", "admin_force_stop")
        and meter_mode != "manual"
        and final_kwh is None
        and sess["last_tick_at"]
    ):
        last_dt = _parse_iso(sess["last_tick_at"])
        rem_sec = max(0.0, (now_dt - last_dt).total_seconds()) if last_dt else 0.0
        if rem_sec > 0.01 and bal > 0:
            provider = get_meter_provider(meter_mode)
            try:
                rd = provider.read_delta(
                    charger_kw=charger_kw,
                    vehicle_max_kw=vehicle_max_kw,
                    elapsed_seconds=rem_sec,
                    previously_metered_kwh=kwh_metered,
                )
            except NotImplementedError:
                rd = None
            if rd and rd.kwh_delta > 0:
                kwh_metered = rd.total_kwh

    if final_kwh is not None and meter_mode == "manual":
        resolved_kwh = round(max(0.0, float(final_kwh)), 4)
    else:
        resolved_kwh = round(max(0.0, kwh_metered), 4)

    final_amount_paise = int(round(resolved_kwh * price_paise))
    diff_paise = final_amount_paise - billed_paise
    shortfall_paise = 0
    refund_paise = 0
    payment_status = "PAID_WALLET"
    final_warning = "shortfall" if False else None

    if diff_paise > 0:
        collect = min(bal, diff_paise)
        if collect > 0:
            bal = _atomic_debit_wallet(conn, uid, collect)
            billed_paise += collect
        shortfall_paise = diff_paise - collect
        if shortfall_paise > 0:
            conn.execute(
                "UPDATE users SET session_due_paise = session_due_paise + ? WHERE id = ?",
                (shortfall_paise, uid),
            )
            payment_status = "SHORTFALL_DUE"
            final_warning = "shortfall"
    elif diff_paise < 0:
        refund_paise = abs(diff_paise)
        conn.execute(
            "UPDATE users SET wallet_balance_paise = wallet_balance_paise + ? WHERE id = ?",
            (refund_paise, uid),
        )
        u_after = conn.execute("SELECT wallet_balance_paise FROM users WHERE id = ?", (uid,)).fetchone()
        bal = int(u_after["wallet_balance_paise"] or 0)
        billed_paise = final_amount_paise
        _insert_wallet_tx(
            conn,
            user_id=uid,
            tx_type="refund",
            direction="credit",
            amount_paise=refund_paise,
            balance_after_paise=bal,
            session_id=session_id,
            station_id=sess["station_id"],
            station_name=station_name,
            description=f"Meter adjustment refund for {station_name}",
            metadata={"billed_before": billed_paise + refund_paise, "final_paise": final_amount_paise},
            now_iso=now_iso,
        )

    # Release any unused pre-auth hold
    hold_row = conn.execute(
        "SELECT initial_paise, amount_paise, status FROM wallet_holds WHERE session_id = ?",
        (session_id,),
    ).fetchone()
    unused_hold_released_paise = int(hold_row["amount_paise"] or 0) if (hold_row and hold_row["status"] == "ACTIVE") else 0
    conn.execute(
        """
        UPDATE wallet_holds
        SET amount_paise = 0, status = 'SETTLED', updated_at = ?, released_at = ?
        WHERE session_id = ?
        """,
        (now_iso, now_iso, session_id),
    )
    if unused_hold_released_paise > 0:
        _insert_wallet_tx(
            conn,
            user_id=uid,
            tx_type="hold_release",
            direction="info",
            amount_paise=unused_hold_released_paise,
            balance_after_paise=bal,
            session_id=session_id,
            station_id=sess["station_id"],
            station_name=station_name,
            description=f"Released unused hold of ₹{unused_hold_released_paise / 100:.2f}",
            metadata={"unused_hold_released_paise": unused_hold_released_paise},
            now_iso=now_iso,
        )

    platform_fee_paise = int(round(final_amount_paise * fee_pct / 100.0))
    net_host_paise = max(0, final_amount_paise - platform_fee_paise)
    co2_kg = round(resolved_kwh * 0.7, 2)
    credits = max(0, int(round(resolved_kwh * 10)))

    conn.execute(
        """
        UPDATE sessions
        SET status = 'COMPLETED', kwh_delivered = ?, kwh_metered = ?,
            billed_paise = ?, amount = ?, platform_fee = ?, net_host_amount = ?,
            payment_status = ?, stop_reason = ?, warning = ?, auto_stop_pending = 0,
            green_credits_awarded = ?, co2_saved_kg = ?,
            completed_at = ?, settled_at = ?
        WHERE session_id = ?
        """,
        (
            resolved_kwh,
            resolved_kwh,
            int(final_amount_paise),
            round(final_amount_paise / 100.0, 2),
            round(platform_fee_paise / 100.0, 2),
            round(net_host_paise / 100.0, 2),
            payment_status,
            stop_reason,
            final_warning,
            credits,
            co2_kg,
            now_iso,
            now_iso,
            session_id,
        ),
    )
    conn.execute("UPDATE bookings SET status = 'COMPLETED' WHERE booking_id = ?", (sess["booking_id"],))

    _upsert_session_charge_tx(
        conn,
        user_id=uid,
        session_id=session_id,
        station_id=sess["station_id"],
        station_name=station_name,
        total_billed_paise=billed_paise,
        balance_after_paise=bal,
        kwh_metered=resolved_kwh,
        status="COMPLETED",
        now_iso=now_iso,
        extra_meta={
            "stop_reason": stop_reason,
            "final_amount_paise": final_amount_paise,
            "shortfall_paise": shortfall_paise,
            "unused_hold_released_paise": unused_hold_released_paise,
            "co2_saved_kg": co2_kg,
            "green_credits_awarded": credits,
        },
    )

    if uid and credits > 0:
        conn.execute("UPDATE users SET green_credits = green_credits + ? WHERE id = ?", (credits, uid))

    # Credit host owner earnings with simulated host_payout transaction at settlement only
    owner_uid = station.get("owner_user_id")
    if owner_uid and net_host_paise > 0:
        acquire_user_write_lock(conn, owner_uid)
        h_u = conn.execute("SELECT wallet_balance_paise FROM users WHERE id = ?", (owner_uid,)).fetchone()
        if h_u:
            host_new_bal = int(h_u["wallet_balance_paise"] or 0) + net_host_paise
            conn.execute("UPDATE users SET wallet_balance_paise = ? WHERE id = ?", (host_new_bal, owner_uid))
            _insert_wallet_tx(
                conn,
                user_id=owner_uid,
                tx_type="host_payout",
                direction="credit",
                amount_paise=net_host_paise,
                balance_after_paise=host_new_bal,
                session_id=session_id,
                station_id=sess["station_id"],
                station_name=station_name,
                description=f"Host payout (simulated) for {station_name} ({resolved_kwh} kWh)",
                metadata={
                    "gross_paise": final_amount_paise,
                    "platform_fee_paise": platform_fee_paise,
                    "simulated": True,
                },
                now_iso=now_iso,
            )

    payload = build_live_session_payload(conn, session_id, now=now_dt)
    payload["unused_hold_released_paise"] = unused_hold_released_paise
    payload["shortfall_paise"] = shortfall_paise
    payload["refund_paise"] = refund_paise
    return payload


def build_live_session_payload(conn: Any, session_id: str, *, now: Optional[datetime] = None) -> dict[str, Any]:
    now_dt = now or utc_now()
    sess = conn.execute("SELECT * FROM sessions WHERE session_id = ?", (session_id,)).fetchone()
    if not sess:
        raise HTTPException(status_code=404, detail="Session not found")

    settings = get_app_settings(conn)
    tick_sec = int(settings.get("billing_tick_seconds", 10))
    low_min = float(settings.get("low_balance_warning_minutes", 3.0))
    show_fee = bool(settings.get("show_platform_fee_to_driver", False))

    booking = conn.execute("SELECT * FROM bookings WHERE booking_id = ?", (sess["booking_id"],)).fetchone()
    station = _get_station_snapshot(conn, sess["station_id"])
    uid = sess["user_id"] or sess["driver_token"]
    u_row = conn.execute(
        "SELECT wallet_balance_paise, session_due_paise, green_credits FROM users WHERE id = ?",
        (uid,),
    ).fetchone()
    bal = int(u_row["wallet_balance_paise"] or 0) if u_row else 0
    due = int(u_row["session_due_paise"] or 0) if u_row else 0
    user_credits = int(u_row["green_credits"] or 0) if u_row else 0

    hold_row = conn.execute(
        "SELECT COALESCE(SUM(amount_paise), 0) AS active_h FROM wallet_holds WHERE user_id = ? AND status = 'ACTIVE'",
        (uid,),
    ).fetchone()
    active_holds = int(hold_row["active_h"] or 0) if hold_row else 0
    sess_hold_row = conn.execute(
        "SELECT amount_paise, status FROM wallet_holds WHERE session_id = ?",
        (session_id,),
    ).fetchone()
    hold_rem = int(sess_hold_row["amount_paise"] or 0) if (sess_hold_row and sess_hold_row["status"] == "ACTIVE") else 0

    started_dt = _parse_iso(sess["started_at"])
    completed_dt = _parse_iso(sess["completed_at"])
    ref_end = completed_dt if (sess["status"] == "COMPLETED" and completed_dt) else now_dt
    elapsed_seconds = max(0, int((ref_end - started_dt).total_seconds())) if started_dt else 0

    price_paise = price_paise_safe(sess["price_per_kwh_paise"] or int(round(float(sess["price_per_kwh"]) * 100)))
    charger_kw = float(sess["charger_kw"] or station["charger_kw"] or 7.4)
    vehicle_max_kw = float(sess["vehicle_max_kw"] or 0.0)
    eff_kw, paise_per_sec, next_tick_cost, mins_left = _rate_metrics(
        charger_kw=charger_kw,
        vehicle_max_kw=vehicle_max_kw,
        price_per_kwh_paise=price_paise,
        tick_seconds=tick_sec,
        wallet_balance_paise=bal,
    )

    kwh_metered = round(float(sess["kwh_metered"] if sess["status"] == "CHARGING" else (sess["kwh_delivered"] or sess["kwh_metered"] or 0.0)), 4)
    cost_so_far_paise = int(sess["billed_paise"] or round(float(sess["amount"] or 0.0) * 100))
    fee_paise = int(round(float(sess["platform_fee"] or 0.0) * 100))
    net_host_paise = int(round(float(sess["net_host_amount"] or 0.0) * 100))

    warning = sess["warning"]
    if sess["status"] == "CHARGING" and sess["billing_mode"] == "wallet":
        warning = "low_balance" if mins_left < low_min else None

    ledger_rows = conn.execute(
        "SELECT minute_bucket, kwh_delta, amount_paise, tick_count FROM session_ledger WHERE session_id = ? ORDER BY minute_bucket ASC",
        (session_id,),
    ).fetchall()

    can_continue = bool(
        sess["status"] == "CHARGING"
        and (sess["billing_mode"] != "wallet" or (bal >= next_tick_cost and due == 0))
    )

    return {
        "session_id": sess["session_id"],
        "booking_id": sess["booking_id"],
        "station_id": sess["station_id"],
        "station_name": booking["station_name"] if booking else station["name"],
        "station_type": booking["station_type"] if booking else station["station_type"],
        "status": sess["status"],
        "billing_mode": sess["billing_mode"] or "wallet",
        "elapsed_seconds": elapsed_seconds,
        "kwh_metered": kwh_metered,
        "kwh_delivered": round(float(sess["kwh_delivered"] or kwh_metered), 4),
        "target_kwh": float(sess["target_kwh"] or 0.0),
        "meter_source": sess["meter_mode"] or "simulated",
        "meter_label": SIMULATED_METER_LABEL if (sess["meter_mode"] or "simulated") != "ocpp" else "Live OCPP meter",
        "is_estimated": (sess["meter_mode"] or "simulated") != "ocpp",
        "charger_kw": charger_kw,
        "vehicle_max_kw": vehicle_max_kw,
        "effective_kw": eff_kw,
        "price_per_kwh": round(price_paise / 100.0, 2),
        "price_per_kwh_paise": price_paise,
        "cost_so_far_paise": cost_so_far_paise,
        "rate_paise_per_second": paise_per_sec,
        "next_tick_cost_paise": next_tick_cost,
        "billing_tick_seconds": tick_sec,
        "reserved_paise": int(sess["reserved_paise"] or 0),
        "hold_remaining_paise": hold_rem,
        "wallet_balance_paise": bal,
        "available_balance_paise": max(0, bal - active_holds),
        "session_due_paise": due,
        "minutes_of_balance_left": mins_left,
        "warning": warning,
        "auto_stop_pending": bool(sess["auto_stop_pending"]),
        "can_continue": can_continue,
        "stop_reason": sess["stop_reason"],
        "payment_status": sess["payment_status"],
        "show_platform_fee": show_fee,
        "platform_fee_paise": fee_paise if show_fee else None,
        "platform_fee_rupees": round(fee_paise / 100.0, 2) if show_fee else None,
        "net_host_paise": net_host_paise,
        "co2_saved_kg": round(float(sess["co2_saved_kg"] or (kwh_metered * 0.7)), 2),
        "green_credits_awarded": int(sess["green_credits_awarded"] or round(kwh_metered * 10)),
        "user_green_credits": user_credits,
        "balance_after_paise": bal,
        "started_at": sess["started_at"],
        "completed_at": sess["completed_at"],
        "last_tick_at": sess["last_tick_at"],
        "ledger": [dict(r) for r in ledger_rows],
    }


def tick_all_active_sessions(conn: Any, *, now: Optional[datetime] = None) -> int:
    """Called by background asyncio ticker to advance every CHARGING wallet session."""
    now_dt = now or utc_now()
    rows = conn.execute(
        "SELECT session_id FROM sessions WHERE status = 'CHARGING' AND billing_mode = 'wallet'"
    ).fetchall()
    processed = 0
    for r in rows:
        try:
            process_session_tick(conn, r["session_id"], now=now_dt)
            processed += 1
        except Exception:
            continue
    return processed
