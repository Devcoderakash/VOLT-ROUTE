"""Pytest suite for VoltRoute Admin Panel security, moderation, settings, audit log, and exports."""
import sys
from datetime import datetime, timedelta
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

import admin as admin_mod  # noqa: E402
import db  # noqa: E402
import server  # noqa: E402


TEST_ADMIN_EMAIL = "ops-root@voltroute.test"
TEST_ADMIN_PASS = "Test#VoltRoute2026!"


@pytest.fixture()
def admin_client(tmp_path, monkeypatch):
    test_db = tmp_path / "test_admin.db"
    monkeypatch.setenv("VOLTROUTE_DB_PATH", str(test_db))
    monkeypatch.setenv("ADMIN_EMAIL", TEST_ADMIN_EMAIL)
    monkeypatch.setenv("ADMIN_PASSWORD", TEST_ADMIN_PASS)
    monkeypatch.setenv("ADMIN_JWT_SECRET", "test-jwt-secret-key-at-least-32-chars")
    monkeypatch.setenv("REQUIRE_HOST_APPROVAL", "true")
    monkeypatch.setenv("DEMO_SEED", "true")
    monkeypatch.setattr(server, "GROQ_API_KEY", "")

    admin_mod.login_rate_limiter._attempts.clear()
    admin_mod.login_rate_limiter._locked_until.clear()
    db.init_db(seed_demos=True)

    with TestClient(server.app) as c:
        yield c


def _login(client: TestClient, email: str = TEST_ADMIN_EMAIL, password: str = TEST_ADMIN_PASS):
    return client.post("/api/admin/login", json={"email": email, "password": password})


def test_admin_login_wrong_password_and_rate_limit(admin_client):
    # Wrong password returns 401
    for _ in range(5):
        bad = _login(admin_client, TEST_ADMIN_EMAIL, "wrong-password-123")
        assert bad.status_code == 401

    # 6th attempt from same IP is rate-limited / locked -> 429
    blocked = _login(admin_client, TEST_ADMIN_EMAIL, TEST_ADMIN_PASS)
    assert blocked.status_code == 429

    # Clearing limiter allows valid login with JWT & super_admin role
    admin_mod.login_rate_limiter._attempts.clear()
    admin_mod.login_rate_limiter._locked_until.clear()
    ok = _login(admin_client)
    assert ok.status_code == 200
    data = ok.json()
    assert data["token_type"] == "bearer"
    assert data["admin"]["role"] == "super_admin"
    assert data["admin"]["email"] == TEST_ADMIN_EMAIL
    assert "access_token" in data


def test_all_admin_endpoints_reject_unauthenticated_and_moderator_restricted(admin_client):
    protected = [
        ("GET", "/api/admin/me"),
        ("GET", "/api/admin/stats"),
        ("GET", "/api/admin/analytics"),
        ("GET", "/api/admin/map-stations"),
        ("GET", "/api/admin/hosts"),
        ("GET", "/api/admin/hosts/HST-001"),
        ("POST", "/api/admin/hosts/HST-001/verify"),
        ("POST", "/api/admin/hosts/HST-001/reject"),
        ("POST", "/api/admin/hosts/HST-001/suspend"),
        ("POST", "/api/admin/hosts/HST-001/unsuspend"),
        ("PATCH", "/api/admin/hosts/HST-001"),
        ("GET", "/api/admin/stations"),
        ("POST", "/api/admin/stations"),
        ("PATCH", "/api/admin/stations/ST-001"),
        ("DELETE", "/api/admin/stations/ST-001"),
        ("GET", "/api/admin/bookings"),
        ("GET", "/api/admin/sessions"),
        ("POST", "/api/admin/bookings/nonexistent/force-cancel"),
        ("POST", "/api/admin/sessions/nonexistent/force-complete"),
        ("GET", "/api/admin/ratings"),
        ("GET", "/api/admin/reports"),
        ("POST", "/api/admin/reports/nonexistent/action"),
        ("GET", "/api/admin/users"),
        ("GET", "/api/admin/settings"),
        ("PATCH", "/api/admin/settings"),
        ("GET", "/api/admin/audit-logs"),
        ("GET", "/api/admin/admins"),
        ("POST", "/api/admin/admins"),
        ("DELETE", "/api/admin/admins/ADM-FAKE"),
        ("GET", "/api/admin/export/bookings.csv"),
        ("GET", "/api/admin/export/sessions.csv"),
        ("GET", "/api/admin/export/hosts.csv"),
    ]
    for method, url in protected:
        resp = admin_client.request(method, url)
        assert resp.status_code in (401, 403), f"Expected 401/403 for {method} {url}, got {resp.status_code}"

    # Create a moderator via super_admin and check moderator cannot access super_admin-only routes
    root_tok = _login(admin_client).json()["access_token"]
    mod_res = admin_client.post(
        "/api/admin/admins",
        json={
            "email": "mod@voltroute.test",
            "name": "Moderator One",
            "password": "ModPassword#2026!",
            "role": "moderator",
        },
        headers={"Authorization": f"Bearer {root_tok}"},
    )
    assert mod_res.status_code == 200
    mod_tok = _login(admin_client, "mod@voltroute.test", "ModPassword#2026!").json()["access_token"]
    mod_headers = {"Authorization": f"Bearer {mod_tok}"}

    assert admin_client.get("/api/admin/stats", headers=mod_headers).status_code == 200
    assert admin_client.get("/api/admin/settings", headers=mod_headers).status_code == 403
    assert admin_client.patch("/api/admin/settings", json={"platform_fee_percent": 7}, headers=mod_headers).status_code == 403
    assert admin_client.delete("/api/admin/stations/ST-001", headers=mod_headers).status_code == 403
    assert admin_client.get("/api/admin/admins", headers=mod_headers).status_code == 403


def _login_user(client: TestClient, monkeypatch, sub="adm-test-sub", email="user@voltroute.test", name="Demo User"):
    monkeypatch.setenv("GOOGLE_CLIENT_ID_WEB", "test-web-client-id.apps.googleusercontent.com")
    monkeypatch.setattr(
        "auth.google_id_token.verify_oauth2_token",
        lambda _tok, _req: {
            "sub": sub,
            "email": email,
            "email_verified": True,
            "name": name,
            "aud": "test-web-client-id.apps.googleusercontent.com",
            "iss": "accounts.google.com",
        },
    )
    r = client.post("/api/auth/google", json={"id_token": f"mock-google-token-{sub}-padding"})
    assert r.status_code == 200
    return {"Authorization": f"Bearer {r.json()['access_token']}"}, r.json()["user"]


def test_host_verify_reject_suspend_lifecycle_and_recommend_visibility(admin_client, monkeypatch):
    tok = _login(admin_client).json()["access_token"]
    headers = {"Authorization": f"Bearer {tok}"}
    user_headers, _ = _login_user(admin_client, monkeypatch, sub="sub-adm-host", email="h@voltroute.test")

    now_ist = datetime.now(server.IST)
    open_from = (now_ist - timedelta(hours=1)).strftime("%H:%M")
    open_to = (now_ist + timedelta(hours=2)).strftime("%H:%M")

    # 1. Register host in remote area (so if visible & open, it appears as top/rescue or in /api/stations)
    reg = admin_client.post(
        "/api/host/register",
        headers=user_headers,
        json={
            "name": "Mysuru Road Fast Dhaba",
            "host_name": "Kiran Patel",
            "host_phone": "9812345678",
            "host_category": "dhaba",
            "host_upi_id": "kiran.dhaba@okaxis",
            "lat": 12.6800,
            "lng": 77.2800,
            "address": "Ramanagara NH275",
            "charger_kw": 22.0,
            "connector_type": "Type2",
            "price_per_kwh": 16.0,
            "open_from": open_from,
            "open_to": open_to,
            "safety_earthing": True,
            "safety_evse": True,
            "safety_mcb": True,
            "terms_accepted": True,
        },
    )
    assert reg.status_code == 200
    sid = reg.json()["station_id"]
    assert reg.json()["verification_status"] == "pending"

    # Under REQUIRE_HOST_APPROVAL=true, pending host is NOT returned by /api/stations or /api/recommend
    rec_pending = admin_client.post(
        "/api/recommend",
        json={"battery_level": 12, "required_charge": 20, "user_lat": 12.681, "user_lng": 77.281, "vehicle_range_km": 100},
    ).json()
    assert sid not in {s["station_id"] for s in rec_pending["ranked"]}

    # Verify in admin pending queue
    pending_list = admin_client.get("/api/admin/hosts?status=pending", headers=headers).json()
    assert sid in {h["station_id"] for h in pending_list["items"]}

    # 2. Verify host -> appears in /api/recommend and becomes top reachable station
    ver = admin_client.post(f"/api/admin/hosts/{sid}/verify", headers=headers)
    assert ver.status_code == 200
    assert ver.json()["host"]["verified"] is True

    rec_verified = admin_client.post(
        "/api/recommend",
        json={"battery_level": 12, "required_charge": 20, "user_lat": 12.681, "user_lng": 77.281, "vehicle_range_km": 100},
    ).json()
    assert rec_verified["best"]["station_id"] == sid

    # 3. Suspend host -> immediately disappears from /api/recommend and /api/stations
    susp = admin_client.post(f"/api/admin/hosts/{sid}/suspend", json={"reason": "Safety audit"}, headers=headers)
    assert susp.status_code == 200
    assert susp.json()["host"]["verification_status"] == "suspended"

    rec_suspended = admin_client.post(
        "/api/recommend",
        json={"battery_level": 12, "required_charge": 20, "user_lat": 12.681, "user_lng": 77.281, "vehicle_range_km": 100},
    ).json()
    assert sid not in {s["station_id"] for s in rec_suspended["ranked"]}

    # 4. Reject flow on another host checks rejection reason & audit logs
    rej = admin_client.post(f"/api/admin/hosts/{sid}/reject", json={"reason": "Missing MCB photo"}, headers=headers)
    assert rej.status_code == 200
    assert rej.json()["host"]["verification_status"] == "rejected"

    logs = admin_client.get("/api/admin/audit-logs", headers=headers).json()
    actions = [l["action"] for l in logs["items"]]
    assert "verify_host" in actions
    assert "suspend_host" in actions
    assert "reject_host" in actions


def test_force_cancel_releases_slot_and_walk_in_tracking(admin_client, monkeypatch):
    tok = _login(admin_client).json()["access_token"]
    headers = {"Authorization": f"Bearer {tok}"}
    d1_headers, d1_user = _login_user(admin_client, monkeypatch, sub="sub-adm-d1", email="d1@voltroute.test", name="WalkIn Driver")
    d2_headers, _ = _login_user(admin_client, monkeypatch, sub="sub-adm-d2", email="d2@voltroute.test", name="Second Driver")

    # Book HST-002 (1 slot, verified demo)
    b1 = admin_client.post(
        "/api/book-slot",
        headers=d1_headers,
        json={
            "station_id": "HST-002",
            "name": "WalkIn Driver",
            "phone": "9000012345",
            "expected_arrival": "18:00",
            "required_charge": 15,
            "battery_level": 35,
            "booking_type": "walk_in",
        },
    )
    assert b1.status_code == 200
    bid1 = b1.json()["booking_id"]

    # Second overlapping booking fails with 409
    b2 = admin_client.post(
        "/api/book-slot",
        headers=d2_headers,
        json={
            "station_id": "HST-002",
            "name": "Second Driver",
            "phone": "9000054321",
            "expected_arrival": "18:05",
            "required_charge": 15,
            "battery_level": 40,
        },
    )
    assert b2.status_code == 409

    # Walk-in filter returns booking in /api/admin/bookings
    walkins = admin_client.get("/api/admin/bookings?booking_type=walk_in", headers=headers).json()
    assert bid1 in {x["booking_id"] for x in walkins["items"]}

    # Admin force-cancel releases slot
    fc = admin_client.post(
        f"/api/admin/bookings/{bid1}/force-cancel",
        json={"reason": "Driver no-show"},
        headers=headers,
    )
    assert fc.status_code == 200
    assert fc.json()["status"] == "CANCELLED"

    # Now second booking succeeds!
    b3 = admin_client.post(
        "/api/book-slot",
        headers=d2_headers,
        json={
            "station_id": "HST-002",
            "name": "Second Driver",
            "phone": "9000054321",
            "expected_arrival": "18:05",
            "required_charge": 15,
            "battery_level": 40,
        },
    )
    assert b3.status_code == 200

    # Block user -> driver cannot create new bookings
    blk = admin_client.post(
        f"/api/admin/users/{d1_user['id']}/block",
        json={"reason": "Abuse"},
        headers=headers,
    )
    assert blk.status_code == 200
    blocked_book = admin_client.post(
        "/api/book-slot",
        json={
            "station_id": "ST-001",
            "name": "WalkIn Driver",
            "phone": "9000012345",
            "expected_arrival": "20:00",
            "required_charge": 10,
            "battery_level": 50,
        },
        headers=d1_headers,
    )
    assert blocked_book.status_code == 403


def test_settings_change_affects_scoring_and_csv_export(admin_client):
    tok = _login(admin_client).json()["access_token"]
    headers = {"Authorization": f"Bearer {tok}"}

    sample = {
        "distance_km": 4.0,
        "travel_time_min": 6.8,
        "wait_time_min": 5.0,
        "charging_time_min": 30.0,
        "charger_kw": 22.0,
        "fast_charger_count": 1,
        "available_slots": 1,
        "price_per_kwh": 26.0,
        "verified": True,
        "rating": 4.5,
        "rating_count": 10,
        "is_slow_charger": False,
    }

    with db.get_conn() as conn:
        default_w = db.get_app_settings(conn)["score_weights"]
    score_before = server._score_station(sample, 60.0, 200.0, False, weights=default_w)

    # Heavily increase cost weight and distance weight via settings API
    upd = admin_client.patch(
        "/api/admin/settings",
        json={
            "platform_fee_percent": 8.0,
            "score_weights": {"distance": 3.5, "cost": 2.0},
        },
        headers=headers,
    )
    assert upd.status_code == 200
    assert upd.json()["settings"]["platform_fee_percent"] == 8.0

    with db.get_conn() as conn:
        new_w = db.get_app_settings(conn)["score_weights"]
    score_after = server._score_station(sample, 60.0, 200.0, False, weights=new_w)
    assert score_after < score_before

    # Verify audit log recorded update_settings
    logs = admin_client.get("/api/admin/audit-logs?action=update_settings", headers=headers).json()
    assert logs["total"] >= 1

    # Verify CSV exports
    for res_name in ("bookings", "sessions", "hosts"):
        csv_resp = admin_client.get(f"/api/admin/export/{res_name}.csv", headers=headers)
        assert csv_resp.status_code == 200
        assert "text/csv" in csv_resp.headers["content-type"]
        assert "host_token" not in csv_resp.text


def test_reports_ratings_autoflag_and_public_station_crud(admin_client, monkeypatch):
    tok = _login(admin_client).json()["access_token"]
    headers = {"Authorization": f"Bearer {tok}"}
    rep_headers, _ = _login_user(admin_client, monkeypatch, sub="sub-rep-drv", email="rep@voltroute.test")

    # Public station CRUD
    cr = admin_client.post(
        "/api/admin/stations",
        json={
            "name": "Admin Hub Hebbal",
            "lat": 13.035,
            "lng": 77.597,
            "address": "Hebbal Flyover, Bengaluru",
            "charger_kw": 60.0,
            "price_per_kwh": 17.5,
            "total_slots": 6,
            "connector_type": "CCS2",
        },
        headers=headers,
    )
    assert cr.status_code == 200
    pub_id = cr.json()["station"]["station_id"]

    # Appears in public list
    pub_list = admin_client.get("/api/stations?limit=50").json()
    assert pub_id in {s["station_id"] for s in pub_list}

    # Driver submits a report against HST-001
    rep = admin_client.post(
        "/api/stations/HST-001/report",
        json={"reason": "Damaged cable", "details": "Loose connector plug"},
        headers=rep_headers,
    )
    assert rep.status_code == 200
    rid = rep.json()["report_id"]

    # Admin warns host via report action
    act = admin_client.post(
        f"/api/admin/reports/{rid}/action",
        json={"action": "warn", "note": "Inspect plug immediately"},
        headers=headers,
    )
    assert act.status_code == 200
    assert act.json()["report"]["status"] == "warned"

    detail = admin_client.get("/api/admin/hosts/HST-001", headers=headers).json()
    assert detail["host"]["flagged"] is True
    assert detail["host"]["warn_count"] >= 1

    # Delete newly added public station as super_admin
    d = admin_client.delete(f"/api/admin/stations/{pub_id}", headers=headers)
    assert d.status_code == 200
