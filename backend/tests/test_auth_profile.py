"""Pytest suite for Google Sign-In auth, Profile/Vehicles/Earnings API, ownership checks, deletion & admin isolation."""
import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

import auth as auth_mod  # noqa: E402
import db  # noqa: E402
import server  # noqa: E402

WEB_AUD = "test-web-client.apps.googleusercontent.com"
ANDROID_AUD = "test-android-client.apps.googleusercontent.com"


@pytest.fixture()
def auth_client(tmp_path, monkeypatch):
    test_db = tmp_path / "test_auth.db"
    monkeypatch.setenv("VOLTROUTE_DB_PATH", str(test_db))
    monkeypatch.setenv("GOOGLE_CLIENT_ID_WEB", WEB_AUD)
    monkeypatch.setenv("GOOGLE_CLIENT_ID_ANDROID", ANDROID_AUD)
    monkeypatch.setenv("JWT_SECRET", "unit-test-user-jwt-secret-32-chars-min")
    monkeypatch.setenv("JWT_EXPIRE_HOURS", "24")
    monkeypatch.setenv("ADMIN_EMAIL", "root-admin@voltroute.test")
    monkeypatch.setenv("ADMIN_PASSWORD", "StrongRootPass#2026!")
    monkeypatch.setenv("ADMIN_JWT_SECRET", "unit-test-admin-jwt-secret-32-chars")
    monkeypatch.setenv("REQUIRE_HOST_APPROVAL", "true")
    monkeypatch.setattr(server, "GROQ_API_KEY", "")

    auth_mod.google_auth_rate_limiter._attempts.clear()
    auth_mod.google_auth_rate_limiter._locked_until.clear()
    db.init_db(seed_demos=True)

    with TestClient(server.app) as c:
        yield c


def _mock_google_verify(monkeypatch, payload=None, raises=None):
    def _fake(_tok, _req):
        if raises is not None:
            raise raises
        return payload

    monkeypatch.setattr("auth.google_id_token.verify_oauth2_token", _fake)


def test_google_token_validation_cases(auth_client, monkeypatch):
    # 1. Invalid / expired token (ValueError from google-auth)
    _mock_google_verify(monkeypatch, raises=ValueError("Token expired"))
    r_bad = auth_client.post("/api/auth/google", json={"id_token": "expired-token-12345678901234567890"})
    assert r_bad.status_code == 401

    # 2. Wrong audience
    _mock_google_verify(
        monkeypatch,
        payload={
            "sub": "g-sub-1",
            "email": "user@gmail.com",
            "email_verified": True,
            "name": "Alice",
            "aud": "evil-other-client.apps.googleusercontent.com",
            "iss": "https://accounts.google.com",
        },
    )
    r_aud = auth_client.post("/api/auth/google", json={"id_token": "wrong-aud-token-123456789012345"})
    assert r_aud.status_code == 401
    assert "audience" in r_aud.json()["detail"].lower()

    # 3. Unverified email rejected
    _mock_google_verify(
        monkeypatch,
        payload={
            "sub": "g-sub-1",
            "email": "user@gmail.com",
            "email_verified": False,
            "name": "Alice",
            "aud": WEB_AUD,
            "iss": "accounts.google.com",
        },
    )
    r_unv = auth_client.post("/api/auth/google", json={"id_token": "unverified-email-1234567890123"})
    assert r_unv.status_code == 401
    assert "verified" in r_unv.json()["detail"].lower()

    # 4. Wrong issuer rejected
    _mock_google_verify(
        monkeypatch,
        payload={
            "sub": "g-sub-1",
            "email": "user@gmail.com",
            "email_verified": True,
            "name": "Alice",
            "aud": WEB_AUD,
            "iss": "evil.example.com",
        },
    )
    r_iss = auth_client.post("/api/auth/google", json={"id_token": "bad-issuer-token-123456789012"})
    assert r_iss.status_code == 401

    # 5. Valid Android client ID succeeds & sets httpOnly cookie + returns JWT
    _mock_google_verify(
        monkeypatch,
        payload={
            "sub": "g-sub-alice",
            "email": "alice@gmail.com",
            "email_verified": True,
            "name": "Alice EV",
            "picture": "https://lh3.googleusercontent.com/alice.jpg",
            "aud": ANDROID_AUD,
            "iss": "https://accounts.google.com",
        },
    )
    r_ok = auth_client.post("/api/auth/google", json={"id_token": "valid-android-token-12345678901"})
    assert r_ok.status_code == 200
    body = r_ok.json()
    assert body["user"]["email"] == "alice@gmail.com"
    assert body["user"]["jwt_role"] == "user"
    assert "voltroute_user_session" in r_ok.cookies

    # /api/auth/me works with Bearer token
    me = auth_client.get("/api/auth/me", headers={"Authorization": f"Bearer {body['access_token']}"})
    assert me.status_code == 200
    assert me.json()["id"] == body["user"]["id"]


def test_find_or_create_by_google_sub_not_email(auth_client, monkeypatch):
    # First login creates user by google_sub="sub-stable-1"
    _mock_google_verify(
        monkeypatch,
        payload={
            "sub": "sub-stable-1",
            "email": "old.mail@gmail.com",
            "email_verified": True,
            "name": "Ravi",
            "aud": WEB_AUD,
            "iss": "accounts.google.com",
        },
    )
    first = auth_client.post("/api/auth/google", json={"id_token": "tok-1-12345678901234567890"}).json()["user"]

    # Same google_sub with updated email matches SAME user ID
    _mock_google_verify(
        monkeypatch,
        payload={
            "sub": "sub-stable-1",
            "email": "new.mail@gmail.com",
            "email_verified": True,
            "name": "Ravi Updated",
            "aud": WEB_AUD,
            "iss": "accounts.google.com",
        },
    )
    second = auth_client.post("/api/auth/google", json={"id_token": "tok-2-12345678901234567890"}).json()["user"]
    assert second["id"] == first["id"]
    assert second["email"] == "new.mail@gmail.com"

    # Different google_sub even with same email creates a distinct user (identity keyed on sub!)
    _mock_google_verify(
        monkeypatch,
        payload={
            "sub": "sub-different-2",
            "email": "new.mail@gmail.com",
            "email_verified": True,
            "name": "Other Account",
            "aud": WEB_AUD,
            "iss": "accounts.google.com",
        },
    )
    third = auth_client.post("/api/auth/google", json={"id_token": "tok-3-12345678901234567890"}).json()["user"]
    assert third["id"] != first["id"]


def test_guest_mode_and_google_user_cannot_reach_admin(auth_client, monkeypatch):
    # Guest CAN browse stations & /recommend & /explain
    assert auth_client.get("/api/stations").status_code == 200
    rec = auth_client.post("/api/recommend", json={"battery_level": 40, "required_charge": 20})
    assert rec.status_code == 200

    # Guest CANNOT book, view bookings, register host, rate, or view profile
    assert auth_client.post("/api/book-slot", json={"station_id": "ST-001", "expected_arrival": "18:00"}).status_code == 401
    assert auth_client.get("/api/bookings").status_code == 401
    assert auth_client.get("/api/profile").status_code == 401
    assert auth_client.post("/api/stations/ST-001/rate", json={"rating": 5}).status_code == 401

    # Sign in as regular Google user -> still CANNOT access any /api/admin/* endpoint
    _mock_google_verify(
        monkeypatch,
        payload={
            "sub": "sub-google-user-99",
            "email": "root-admin@voltroute.test",  # even with same email as admin!
            "email_verified": True,
            "name": "Normal Google User",
            "aud": WEB_AUD,
            "iss": "accounts.google.com",
        },
    )
    login = auth_client.post("/api/auth/google", json={"id_token": "tok-admin-probe-1234567890123"}).json()
    u_headers = {"Authorization": f"Bearer {login['access_token']}"}
    assert login["user"]["jwt_role"] == "user"

    assert auth_client.get("/api/admin/stats", headers=u_headers).status_code in (401, 403)
    assert auth_client.get("/api/admin/users", headers=u_headers).status_code in (401, 403)
    assert auth_client.patch("/api/admin/settings", json={"platform_fee_percent": 1}, headers=u_headers).status_code in (401, 403)


def test_ownership_isolation_vehicles_stats_and_account_deletion(auth_client, monkeypatch):
    # Sign in User A
    _mock_google_verify(
        monkeypatch,
        payload={
            "sub": "sub-user-a",
            "email": "usera@gmail.com",
            "email_verified": True,
            "name": "User A",
            "aud": WEB_AUD,
            "iss": "accounts.google.com",
        },
    )
    res_a = auth_client.post("/api/auth/google", json={"id_token": "tok-a-12345678901234567890"}).json()
    hdr_a = {"Authorization": f"Bearer {res_a['access_token']}"}

    # Sign in User B (in separate client or using Bearer override; clear cookies cleanly)
    auth_client.cookies.clear()
    _mock_google_verify(
        monkeypatch,
        payload={
            "sub": "sub-user-b",
            "email": "userb@gmail.com",
            "email_verified": True,
            "name": "User B",
            "aud": WEB_AUD,
            "iss": "accounts.google.com",
        },
    )
    res_b = auth_client.post("/api/auth/google", json={"id_token": "tok-b-12345678901234567890"}).json()
    hdr_b = {"Authorization": f"Bearer {res_b['access_token']}"}
    auth_client.cookies.clear()

    # Profile & Vehicles for User A (phone_verified remains false since no OTP service exists)
    p_upd = auth_client.patch("/api/profile", json={"phone": "9845011111", "language": "hi"}, headers=hdr_a)
    assert p_upd.status_code == 200
    assert p_upd.json()["phone_verified"] is False
    assert p_upd.json()["language"] == "hi"

    v1 = auth_client.post(
        "/api/profile/vehicles",
        json={"model": "Tata Nexon EV Max", "range_km": 437, "battery_kwh": 40.5, "connector_type": "CCS2"},
        headers=hdr_a,
    )
    assert v1.status_code == 200
    assert v1.json()["is_default"] is True
    vid = v1.json()["id"]

    # User B cannot delete User A's vehicle
    assert auth_client.delete(f"/api/profile/vehicles/{vid}", headers=hdr_b).status_code == 403

    # User A registers a host station (owned by User A) & admin verifies it
    host_reg = auth_client.post(
        "/api/host/register",
        headers=hdr_a,
        json={
            "name": "User A Cafe Plug",
            "host_name": "User A",
            "host_phone": "9845011111",
            "host_category": "restaurant",
            "host_upi_id": "usera@okaxis",
            "lat": 12.9716,
            "lng": 77.5946,
            "address": "MG Road",
            "charger_kw": 22.0,
            "connector_type": "Type2",
            "price_per_kwh": 20.0,
            "open_from": "00:00",
            "open_to": "23:59",
            "safety_earthing": True,
            "safety_evse": True,
            "safety_mcb": True,
            "terms_accepted": True,
        },
    ).json()
    sid = host_reg["station_id"]

    # User B cannot manage User A's host station
    assert auth_client.patch(f"/api/host/{sid}", json={"host_status": "paused"}, headers=hdr_b).status_code == 403

    # Admin verifies User A's host station
    adm_tok = auth_client.post(
        "/api/admin/login", json={"email": "root-admin@voltroute.test", "password": "StrongRootPass#2026!"}
    ).json()["access_token"]
    assert auth_client.post(f"/api/admin/hosts/{sid}/verify", headers={"Authorization": f"Bearer {adm_tok}"}).status_code == 200

    # User B books at User A's station, User A accepts & completes 10 kWh
    book = auth_client.post(
        "/api/book-slot",
        headers=hdr_b,
        json={
            "station_id": sid,
            "name": "User B",
            "phone": "9900022222",
            "expected_arrival": "18:00",
            "required_charge": 15,
            "battery_level": 12,
            "is_rescue": True,
        },
    )
    assert book.status_code == 200
    bid = book.json()["booking_id"]

    # Ownership check: User C (or User A as driver? wait A is host on this station so test booking at ST-001!)
    book_pub = auth_client.post(
        "/api/book-slot",
        headers=hdr_b,
        json={"station_id": "ST-001", "name": "User B", "phone": "9900022222", "expected_arrival": "19:30", "required_charge": 20},
    ).json()
    pub_bid = book_pub["booking_id"]
    assert auth_client.get(f"/api/bookings/{pub_bid}", headers=hdr_a).status_code == 403
    assert auth_client.delete(f"/api/bookings/{pub_bid}", headers=hdr_a).status_code == 403

    acc = auth_client.post(f"/api/bookings/{bid}/accept", headers=hdr_a).json()
    sess_id = acc["session_id"]
    assert auth_client.post(f"/api/sessions/{sess_id}/start", headers=hdr_a).status_code == 200
    assert auth_client.post(f"/api/sessions/{sess_id}/complete", json={"kwh_delivered": 10.0}, headers=hdr_a).status_code == 200

    # Check User B profile stats (10 kWh * 0.7 = 7.0 kg estimated CO2) & User A host earnings
    stats_b = auth_client.get("/api/profile/stats", headers=hdr_b).json()
    assert stats_b["total_kwh_charged"] == 10.0
    assert stats_b["co2_saved_kg"] == 7.0
    assert stats_b["co2_estimate_label"] == "estimated"
    assert stats_b["rescue_bookings_used"] == 1

    earn_a = auth_client.get("/api/profile/earnings", headers=hdr_a).json()
    assert earn_a["total_earned"] == 200.0

    # Delete User B account -> cancels active pub_bid, anonymises PII, keeps completed session amount!
    del_b = auth_client.delete("/api/profile", headers=hdr_b)
    assert del_b.status_code == 200
    assert auth_client.get("/api/auth/me", headers=hdr_b).status_code == 401

    with db.get_conn() as conn:
        u_row = conn.execute("SELECT * FROM users WHERE id = ?", (res_b["user"]["id"],)).fetchone()
        assert u_row["is_deleted"] == 1
        assert u_row["email"] is None
        assert u_row["google_sub"] is None
        assert u_row["name"] == "Deleted User"

        pub_row = conn.execute("SELECT * FROM bookings WHERE booking_id = ?", (pub_bid,)).fetchone()
        assert pub_row["status"] == "CANCELLED"
        assert pub_row["name"] == "Deleted User"
        assert pub_row["phone"] == "REDACTED"

        sess_row = conn.execute("SELECT * FROM sessions WHERE session_id = ?", (sess_id,)).fetchone()
        assert float(sess_row["amount"]) == 200.0
        assert float(sess_row["kwh_delivered"]) == 10.0


def test_email_register_login_forgot_and_connector_match(auth_client):
    auth_mod.email_auth_rate_limiter._attempts.clear()
    auth_mod.email_auth_rate_limiter._locked_until.clear()

    # Invalid email / short password rejected
    bad_reg = auth_client.post(
        "/api/auth/register",
        json={"name": "Driver One", "email": "not-an-email", "password": "Password123"},
    )
    assert bad_reg.status_code == 422

    short_pw = auth_client.post(
        "/api/auth/register",
        json={"name": "Driver One", "email": "driver1@example.com", "password": "123"},
    )
    assert short_pw.status_code == 422

    # Valid registration -> returns driver JWT
    reg = auth_client.post(
        "/api/auth/register",
        json={
            "name": "Driver One",
            "email": "Driver1@Example.com",
            "password": "StrongDriver#2026",
            "phone": "9876543210",
        },
    )
    assert reg.status_code == 200
    reg_body = reg.json()
    assert reg_body["user"]["email"] == "driver1@example.com"
    assert reg_body["user"]["role"] == "driver"
    tok = reg_body["access_token"]

    # Cannot reach admin endpoint with driver token
    assert auth_client.get("/api/admin/stats", headers={"Authorization": f"Bearer {tok}"}).status_code in (401, 403)

    # Duplicate email fails with 409
    dup = auth_client.post(
        "/api/auth/register",
        json={"name": "Driver One", "email": "driver1@example.com", "password": "StrongDriver#2026"},
    )
    assert dup.status_code == 409

    # Wrong password -> 401
    bad_login = auth_client.post(
        "/api/auth/login",
        json={"email": "driver1@example.com", "password": "WrongPassword!"},
    )
    assert bad_login.status_code == 401

    # Correct login -> 200
    ok_login = auth_client.post(
        "/api/auth/login",
        json={"email": "driver1@example.com", "password": "StrongDriver#2026"},
    )
    assert ok_login.status_code == 200
    assert ok_login.json()["user"]["id"] == reg_body["user"]["id"]

    # Forgot password TODO endpoint returns clean message
    fp = auth_client.post("/api/auth/forgot-password", json={"email": "driver1@example.com"})
    assert fp.status_code == 200
    assert fp.json()["status"] == "todo"

    # Rate limit after repeated login failures
    for _ in range(8):
        auth_client.post("/api/auth/login", json={"email": "driver1@example.com", "password": "Wrong"})
    locked = auth_client.post("/api/auth/login", json={"email": "driver1@example.com", "password": "StrongDriver#2026"})
    assert locked.status_code == 429

    # Connector compatibility check in /api/recommend
    rec = auth_client.post(
        "/api/recommend",
        json={
            "battery_level": 60,
            "required_charge": 20,
            "user_lat": 12.9716,
            "user_lng": 77.5946,
            "vehicle_range_km": 150,
            "vehicle_connector_type": "15A socket",
            "include_host": True,
        },
    )
    assert rec.status_code == 200
    ranked = rec.json()["ranked"]
    assert len(ranked) > 0
    for st in ranked:
        if st["connector_type"] == "15A socket":
            assert st["compatible"] is True
        else:
            assert st["compatible"] is False
    # Best recommendation should prefer compatible when reachable compatible exists
    if any(st["reachable"] and st["compatible"] for st in ranked):
        assert rec.json()["best"]["compatible"] is True
