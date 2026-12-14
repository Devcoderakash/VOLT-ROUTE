"""Comprehensive tests for Metering Interface, Wallet Holds, Atomic Ticks, Auto-Stop & Settlement."""
import json
import sys
import threading
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

import auth as auth_mod  # noqa: E402
import billing  # noqa: E402
import db  # noqa: E402
import server  # noqa: E402
from metering import OcppMeterProvider, SimulatedMeterProvider  # noqa: E402


class FakeClock:
    def __init__(self, start: datetime):
        self.now = start

    def advance(self, seconds: float) -> datetime:
        self.now = self.now + timedelta(seconds=seconds)
        return self.now

    def __call__(self) -> datetime:
        return self.now


@pytest.fixture()
def bill_client(tmp_path, monkeypatch):
    test_db = tmp_path / "voltroute_billing.db"
    monkeypatch.setenv("VOLTROUTE_DB_PATH", str(test_db))
    monkeypatch.setenv("ADMIN_EMAIL", "bill-admin@voltroute.test")
    monkeypatch.setenv("ADMIN_PASSWORD", "StrongBillAdm#2026")
    monkeypatch.setenv("JWT_SECRET", "test-jwt-secret-for-pytest-only-aaaaaaaaaa")
    monkeypatch.setenv("ADMIN_JWT_SECRET", "test-admin-secret-for-pytest-only-aaaaaaaa")
    monkeypatch.setenv("GOOGLE_CLIENT_ID_WEB", "bill-web-client.apps.googleusercontent.com")
    monkeypatch.setenv("TURNSTILE_SECRET_KEY", "")
    monkeypatch.setenv("METER_MODE", "simulated")
    for limiter in (
        server.wallet_rate_limiter,
        server.activate_rate_limiter,
        server.live_rate_limiter,
        server.booking_rate_limiter,
        auth_mod.email_auth_rate_limiter,
        auth_mod.google_auth_rate_limiter,
    ):
        limiter._attempts.clear()
        limiter._locked_until.clear()
    db.init_db(seed_demos=True)
    with TestClient(server.app) as c:
        yield c


def _make_user(client: TestClient, name: str, email: str, topup_paise: int = 0) -> tuple[dict, dict]:
    res = client.post(
        "/api/auth/register",
        json={
            "name": name,
            "email": email,
            "password": "DriverPass#2026",
            "age_confirmed_18_plus": True,
            "consent_accepted": True,
        },
    ).json()
    hdr = {"Authorization": f"Bearer {res['access_token']}"}
    if topup_paise > 0:
        r = client.post("/api/wallet/topup", json={"amount_paise": topup_paise}, headers=hdr)
        assert r.status_code == 200, r.text
    return res["user"], hdr


def _register_verified_host(
    client: TestClient,
    host_hdr: dict,
    *,
    name: str = "Fast Volt Host",
    charger_kw: float = 22.0,
    price: float = 20.0,
) -> str:
    now_ist = datetime.now(server.IST)
    reg = client.post(
        "/api/host/register",
        headers=host_hdr,
        json={
            "name": name,
            "host_name": "Host Owner",
            "host_phone": "9800011223",
            "host_category": "shop",
            "host_upi_id": "hostshop@okaxis",
            "lat": 12.9716,
            "lng": 77.5946,
            "address": "MG Road, Bengaluru",
            "charger_kw": charger_kw,
            "connector_type": "CCS2",
            "price_per_kwh": price,
            "open_from": (now_ist - timedelta(hours=1)).strftime("%H:%M"),
            "open_to": (now_ist + timedelta(hours=3)).strftime("%H:%M"),
            "safety_earthing": True,
            "safety_evse": True,
            "safety_mcb": True,
            "terms_accepted": True,
        },
    )
    assert reg.status_code == 200, reg.text
    sid = reg.json()["station_id"]
    adm_tok = client.post(
        "/api/admin/login", json={"email": "bill-admin@voltroute.test", "password": "StrongBillAdm#2026"}
    ).json()["access_token"]
    assert client.post(f"/api/admin/hosts/{sid}/verify", headers={"Authorization": f"Bearer {adm_tok}"}).status_code == 200
    return sid


def _book_public(client: TestClient, hdr: dict, station_id: str = "ST-001", req_kwh: float = 10.0) -> dict:
    arr = (datetime.now(server.IST) + timedelta(minutes=30)).strftime("%H:%M")
    res = client.post(
        "/api/book-slot",
        headers=hdr,
        json={
            "station_id": station_id,
            "name": "Test Driver",
            "phone": "9900011223",
            "expected_arrival": arr,
            "required_charge": req_kwh,
            "battery_level": 40,
        },
    )
    assert res.status_code == 200, res.text
    return res.json()


def test_meter_providers_and_ocpp_todo():
    sim = SimulatedMeterProvider()
    rd = sim.read_delta(charger_kw=50.0, vehicle_max_kw=22.0, elapsed_seconds=360, previously_metered_kwh=1.0)
    # Effective power clamped to vehicle 22 kW: 22 * 0.1h = 2.2 kWh
    assert rd.effective_kw == 22.0
    assert rd.kwh_delta == pytest.approx(2.2, rel=1e-5)
    assert rd.total_kwh == pytest.approx(3.2, rel=1e-5)
    assert rd.is_estimated is True
    assert "Estimated (demo metering)" in rd.label

    ocpp = OcppMeterProvider()
    with pytest.raises(NotImplementedError):
        ocpp.read_delta(charger_kw=22.0, vehicle_max_kw=22.0, elapsed_seconds=10, previously_metered_kwh=0.0)


def test_tick_math_idempotency_and_balance_never_negative(bill_client, monkeypatch):
    clk = FakeClock(datetime(2026, 12, 14, 12, 0, 0, tzinfo=timezone.utc))
    monkeypatch.setattr(billing, "utc_now", clk)

    _host, host_hdr = _make_user(bill_client, "Host A", "hosta@voltroute.test")
    _drv, drv_hdr = _make_user(bill_client, "Driver A", "drva@voltroute.test", topup_paise=10000)  # Rs 100
    # Register 36 kW charger @ Rs 10/kWh => 0.1 kWh per 10s = 100 paise per tick
    sid = _register_verified_host(bill_client, host_hdr, charger_kw=36.0, price=10.0)

    bk = bill_client.post(
        "/api/book-slot",
        headers=drv_hdr,
        json={"station_id": sid, "name": "Driver A", "phone": "9900011122", "expected_arrival": "18:00", "required_charge": 10},
    ).json()
    bill_client.post(f"/api/bookings/{bk['booking_id']}/accept", headers=host_hdr)
    driver_bk = bill_client.get(f"/api/bookings/{bk['booking_id']}", headers=drv_hdr).json()
    code = driver_bk["activation_code"]
    assert code and len(code) == 6

    act = bill_client.post(
        "/api/sessions/activate",
        headers=drv_hdr,
        json={"booking_id": bk["booking_id"], "activation_code": code},
    )
    assert act.status_code == 200, act.text
    sess_id = act.json()["session_id"]
    # Hold = min(balance=10000, cap=20000, est=10000) = 10000
    assert act.json()["reserved_paise"] == 10000

    # Advance 10s and trigger explicit tick twice with SAME tick_id -> charges ONCE
    clk.advance(10)
    with db.get_conn() as conn:
        t1 = billing.process_session_tick(conn, sess_id, now=clk(), tick_id="tick-001")
        t1_dup = billing.process_session_tick(conn, sess_id, now=clk(), tick_id="tick-001")

    assert t1["kwh_metered"] == pytest.approx(0.1, rel=1e-4)
    assert t1["cost_so_far_paise"] == 100
    assert t1["wallet_balance_paise"] == 9900
    assert t1_dup["cost_so_far_paise"] == 100
    assert t1_dup["wallet_balance_paise"] == 9900

    # Polling /live at same timestamp does not double-charge
    live = bill_client.get(f"/api/sessions/{sess_id}/live", headers=drv_hdr).json()
    assert live["cost_so_far_paise"] == 100
    assert live["wallet_balance_paise"] == 9900

    # Single aggregated charge row in wallet_transactions (not multiple rows)
    txs = bill_client.get("/api/wallet/transactions", headers=drv_hdr).json()["transactions"]
    charge_rows = [t for t in txs if t["tx_type"] == "charge"]
    assert len(charge_rows) == 1
    assert charge_rows[0]["in_progress"] is True


def test_auto_stop_at_exhaustion_and_topup_cancels_auto_stop(bill_client, monkeypatch):
    clk = FakeClock(datetime(2026, 12, 14, 12, 0, 0, tzinfo=timezone.utc))
    monkeypatch.setattr(billing, "utc_now", clk)

    # Minimum start balance is Rs 20 (2000 paise). Charger 36 kW @ Rs 20/kWh -> 200 paise / 10s (1200 paise / min).
    _host, host_hdr = _make_user(bill_client, "Host Ex", "hostex@voltroute.test")
    _drv1, hdr1 = _make_user(bill_client, "Driver One", "drvex1@voltroute.test", topup_paise=2050)
    sid = _register_verified_host(bill_client, host_hdr, charger_kw=36.0, price=20.0)

    def _activate_for(hdr, arrival):
        bk = bill_client.post(
            "/api/book-slot",
            headers=hdr,
            json={"station_id": sid, "name": "D", "phone": "9900099001", "expected_arrival": arrival, "required_charge": 20},
        ).json()
        bill_client.post(f"/api/bookings/{bk['booking_id']}/accept", headers=host_hdr)
        code = bill_client.get(f"/api/bookings/{bk['booking_id']}", headers=hdr).json()["activation_code"]
        act = bill_client.post("/api/sessions/activate", headers=hdr, json={"booking_id": bk["booking_id"], "activation_code": code})
        assert act.status_code == 200, act.text
        return act.json()["session_id"]

    # Scenario A: Run ticks down to 50 paise (< next tick 200 -> auto_stop_pending=True), then top-up cancels auto-stop!
    s1 = _activate_for(hdr1, "16:00")
    clk.advance(100)  # 10 ticks * 200 = 2000 paise spent -> remaining 50 paise (< 200)
    live1 = bill_client.get(f"/api/sessions/{s1}/live", headers=hdr1).json()
    assert live1["status"] == "CHARGING"
    assert live1["wallet_balance_paise"] == 50
    assert live1["warning"] == "low_balance"
    assert live1["auto_stop_pending"] is True

    # Mid-session top-up cancels auto-stop & clears low-balance warning!
    top = bill_client.post("/api/wallet/topup", headers=hdr1, json={"amount_paise": 10000})
    assert top.status_code == 200
    live1_after = bill_client.get(f"/api/sessions/{s1}/live", headers=hdr1).json()
    assert live1_after["status"] == "CHARGING"
    assert live1_after["auto_stop_pending"] is False
    assert live1_after["warning"] is None
    assert live1_after["wallet_balance_paise"] == 10050

    # Stop s1 cleanly so host frees slot
    bill_client.post(f"/api/sessions/{s1}/stop", headers=hdr1)

    # Scenario B: Advance past exhaustion without topping up -> auto-stops cleanly with wallet >= 0!
    _drv2, hdr2 = _make_user(bill_client, "Driver Two", "drvex2@voltroute.test", topup_paise=2050)
    s2 = _activate_for(hdr2, "20:00")
    clk.advance(150)  # 15 ticks attempted, stops at exhaustion cleanly
    live2 = bill_client.get(f"/api/sessions/{s2}/live", headers=hdr2).json()
    assert live2["status"] == "COMPLETED"
    assert live2["stop_reason"] == "wallet_exhausted"
    assert live2["wallet_balance_paise"] >= 0


def test_settlement_refund_idempotent_shortfall_and_snapshot(bill_client, monkeypatch):
    clk = FakeClock(datetime(2026, 12, 14, 14, 0, 0, tzinfo=timezone.utc))
    monkeypatch.setattr(billing, "utc_now", clk)

    _host, host_hdr = _make_user(bill_client, "Host Snap", "hostsnap@voltroute.test")
    _drv, drv_hdr = _make_user(bill_client, "Driver Snap", "drvsnap@voltroute.test", topup_paise=15000)
    sid = _register_verified_host(bill_client, host_hdr, charger_kw=36.0, price=20.0)

    bk = bill_client.post(
        "/api/book-slot",
        headers=drv_hdr,
        json={"station_id": sid, "name": "Snap", "phone": "9900055566", "expected_arrival": "18:00", "required_charge": 5},
    ).json()
    bill_client.post(f"/api/bookings/{bk['booking_id']}/accept", headers=host_hdr)
    code = bill_client.get(f"/api/bookings/{bk['booking_id']}", headers=drv_hdr).json()["activation_code"]
    act = bill_client.post("/api/sessions/activate", headers=drv_hdr, json={"booking_id": bk["booking_id"], "activation_code": code}).json()
    sess_id = act["session_id"]
    # Hold = min(15000, 20000, 5*2000=10000) = 10000; available = 5000
    assert act["reserved_paise"] == 10000
    assert act["available_balance_paise"] == 5000

    # Host tries to double price mid-session -> active session MUST ignore later host price change!
    upd = bill_client.patch(f"/api/host/{sid}", headers=host_hdr, json={"price_per_kwh": 90.0})
    assert upd.status_code == 200

    clk.advance(10)  # 0.1 kWh at snapshotted Rs 20/kWh = 200 paise (NOT 900 paise!)
    live = bill_client.get(f"/api/sessions/{sess_id}/live", headers=drv_hdr).json()
    assert live["price_per_kwh"] == 20.0
    assert live["cost_so_far_paise"] == 200

    # Stop session -> unused hold released + eco rewards credited
    stop1 = bill_client.post(f"/api/sessions/{sess_id}/stop", headers=drv_hdr)
    assert stop1.status_code == 200
    s_data = stop1.json()
    assert s_data["status"] == "COMPLETED"
    assert s_data["unused_hold_released_paise"] == 9800
    assert s_data["available_balance_paise"] == 14800
    assert s_data["co2_saved_kg"] == pytest.approx(0.07, abs=0.01)
    assert s_data["green_credits_awarded"] == 1

    # Settlement is idempotent (calling stop or settle_session twice does not double-credit/charge)
    stop2 = bill_client.post(f"/api/sessions/{sess_id}/stop", headers=drv_hdr).json()
    assert stop2["available_balance_paise"] == 14800
    assert stop2["user_green_credits"] == 1

    # Verify Host payout was recorded on host wallet
    host_wallet = bill_client.get("/api/wallet", headers=host_hdr).json()
    assert any(tx["tx_type"] == "host_payout" for tx in host_wallet["transactions"])

    # Switch to MANUAL mode and verify shortfall blocks next session until cleared by top-up!
    adm_tok = bill_client.post(
        "/api/admin/login", json={"email": "bill-admin@voltroute.test", "password": "StrongBillAdm#2026"}
    ).json()["access_token"]
    bill_client.patch(
        "/api/admin/settings",
        json={"meter_mode": "manual"},
        headers={"Authorization": f"Bearer {adm_tok}"},
    )
    _drv_sf, hdr_sf = _make_user(bill_client, "Shortfall Driver", "sf@voltroute.test", topup_paise=3000)  # Rs 30
    bk2 = _book_public(bill_client, hdr_sf, station_id="ST-001", req_kwh=10.0)
    code2 = bk2["activation_code"]
    act2 = bill_client.post("/api/sessions/activate", headers=hdr_sf, json={"booking_id": bk2["booking_id"], "activation_code": code2}).json()
    s_sf = act2["session_id"]

    # Force shortfall via manual admin complete or host complete exceeding Rs 30 balance
    with db.get_conn() as conn:
        settled = billing.settle_session(conn, s_sf, stop_reason="host_complete", final_kwh=5.0, now=clk())
    assert settled["wallet_balance_paise"] == 0
    assert settled["session_due_paise"] > 0

    # Shortfall blocks starting a new session
    bk3 = _book_public(bill_client, hdr_sf, station_id="ST-002", req_kwh=5.0)
    blocked = bill_client.post(
        "/api/sessions/activate",
        headers=hdr_sf,
        json={"booking_id": bk3["booking_id"], "activation_code": bk3["activation_code"]},
    )
    assert blocked.status_code == 402

    # Topping up enough clears shortfall and unblocks
    due = settled["session_due_paise"]
    bill_client.post("/api/wallet/topup", headers=hdr_sf, json={"amount_paise": due + 3000})
    w_after = bill_client.get("/api/wallet", headers=hdr_sf).json()
    assert w_after["session_due_paise"] == 0
    assert w_after["balance_paise"] == 3000
    ok_after = bill_client.post(
        "/api/sessions/activate",
        headers=hdr_sf,
        json={"booking_id": bk3["booking_id"], "activation_code": bk3["activation_code"]},
    )
    assert ok_after.status_code == 200


def test_idor_single_active_session_ignored_client_amounts_and_concurrency(bill_client, monkeypatch):
    clk = FakeClock(datetime(2026, 12, 14, 15, 0, 0, tzinfo=timezone.utc))
    monkeypatch.setattr(billing, "utc_now", clk)

    _u1, hdr_a = _make_user(bill_client, "Driver A", "conca@voltroute.test", topup_paise=50000)
    _u2, hdr_b = _make_user(bill_client, "Driver B", "concb@voltroute.test", topup_paise=50000)

    b1 = _book_public(bill_client, hdr_a, station_id="ST-001", req_kwh=10.0)
    b2 = _book_public(bill_client, hdr_a, station_id="ST-002", req_kwh=10.0)

    # Wrong 6-digit code fails
    assert bill_client.post(
        "/api/sessions/activate",
        headers=hdr_a,
        json={"booking_id": b1["booking_id"], "activation_code": "000000" if b1["activation_code"] != "000000" else "111111"},
    ).status_code == 403

    # Activate session 1 (ignores any extra client-supplied kwh/price/amount!)
    act1 = bill_client.post(
        "/api/sessions/activate",
        headers=hdr_a,
        json={"booking_id": b1["booking_id"], "activation_code": b1["activation_code"], "kwh_delivered": 999, "amount": 0},
    )
    assert act1.status_code == 200
    s1 = act1.json()["session_id"]

    # Second simultaneous active session for Driver A is rejected (409)
    act2 = bill_client.post(
        "/api/sessions/activate",
        headers=hdr_a,
        json={"booking_id": b2["booking_id"], "activation_code": b2["activation_code"]},
    )
    assert act2.status_code == 409

    # User B cannot read or stop User A's live session (IDOR -> 403)
    assert bill_client.get(f"/api/sessions/{s1}/live", headers=hdr_b).status_code == 403
    assert bill_client.post(f"/api/sessions/{s1}/stop", headers=hdr_b).status_code == 403

    # Restore via /api/sessions/active
    active_res = bill_client.get("/api/sessions/active", headers=hdr_a)
    assert active_res.status_code == 200
    assert active_res.json()["active"] is True
    assert active_res.json()["session"]["session_id"] == s1

    # Concurrent ticks + top-up race check (all complete without SQLite corruption or lost updates)
    clk.advance(20)
    errors = []

    def _run_tick(tid):
        try:
            with db.get_conn() as conn:
                billing.process_session_tick(conn, s1, now=clk(), tick_id=tid)
        except Exception as exc:
            errors.append(exc)

    def _run_topup():
        try:
            r = bill_client.post("/api/wallet/topup", headers=hdr_a, json={"amount_paise": 2500})
            assert r.status_code == 200
        except Exception as exc:
            errors.append(exc)

    threads = [
        threading.Thread(target=_run_tick, args=("conc-1",)),
        threading.Thread(target=_run_tick, args=("conc-1",)),
        threading.Thread(target=_run_topup),
    ]
    for t in threads:
        t.start()
    for t in threads:
        t.join()

    assert not errors
    live_end = bill_client.get(f"/api/sessions/{s1}/live", headers=hdr_a).json()
    w_end = bill_client.get("/api/wallet", headers=hdr_a).json()
    # Balance = initial 50000 + topup 2500 - live cost
    assert w_end["balance_paise"] == 50000 + 2500 - live_end["cost_so_far_paise"]
    assert w_end["balance_paise"] >= 0

    # Admin force-stop writes audit log and settles session cleanly
    adm_tok = bill_client.post(
        "/api/admin/login", json={"email": "bill-admin@voltroute.test", "password": "StrongBillAdm#2026"}
    ).json()["access_token"]
    adm_hdr = {"Authorization": f"Bearer {adm_tok}"}
    fstop = bill_client.post(f"/api/admin/sessions/{s1}/force-stop", json={"reason": "Safety test"}, headers=adm_hdr)
    assert fstop.status_code == 200
    assert fstop.json()["status"] == "COMPLETED"
    assert fstop.json()["stop_reason"] == "admin_force_stop"
    logs = bill_client.get("/api/admin/audit-logs", headers=adm_hdr).json()["items"]
    assert any(l["action"] == "force_stop_session" and l["target_id"] == s1 for l in logs)
