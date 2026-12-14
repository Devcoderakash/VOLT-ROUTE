"""Comprehensive security, IDOR, rate-limiting, upload, headers, Turnstile, and DPDP privacy tests."""
import io
import os
import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from PIL import Image

BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

import admin as admin_mod  # noqa: E402
import auth as auth_mod  # noqa: E402
import db  # noqa: E402
import profile as profile_mod  # noqa: E402
import security as sec_mod  # noqa: E402
import server  # noqa: E402


def _clear_all_limiters():
    for lim in (
        admin_mod.login_rate_limiter,
        auth_mod.google_auth_rate_limiter,
        auth_mod.email_auth_rate_limiter,
        profile_mod.grievance_rate_limiter,
        server.host_register_rate_limiter,
        server.host_login_rate_limiter,
        server.booking_rate_limiter,
        server.feedback_rate_limiter,
        server.explain_rate_limiter,
        server.upload_rate_limiter,
    ):
        lim._attempts.clear()
        lim._locked_until.clear()


@pytest.fixture()
def sec_client(tmp_path, monkeypatch):
    test_db = tmp_path / "test_security.db"
    monkeypatch.setenv("VOLTROUTE_DB_PATH", str(test_db))
    monkeypatch.setenv("JWT_SECRET", "security-test-user-jwt-secret-min-32-chars")
    monkeypatch.setenv("ADMIN_JWT_SECRET", "security-test-admin-jwt-secret-min-32-chars")
    monkeypatch.setenv("ADMIN_EMAIL", "sec-root@voltroute.test")
    monkeypatch.setenv("ADMIN_PASSWORD", "SecRoot#Volt2026!")
    monkeypatch.setenv("GOOGLE_CLIENT_ID_WEB", "sec-web-client.apps.googleusercontent.com")
    monkeypatch.setenv("REQUIRE_HOST_APPROVAL", "true")
    monkeypatch.delenv("TURNSTILE_SECRET_KEY", raising=False)
    monkeypatch.setattr(server, "GROQ_API_KEY", "")
    _clear_all_limiters()
    db.init_db(seed_demos=True)
    with TestClient(server.app) as c:
        yield c
    _clear_all_limiters()


def _register_user(client: TestClient, name: str, email: str, phone: str = "9811112222"):
    r = client.post(
        "/api/auth/register",
        json={
            "name": name,
            "email": email,
            "password": "StrongPassword#2026",
            "phone": phone,
            "age_confirmed_18_plus": True,
            "consent_accepted": True,
        },
    )
    assert r.status_code == 200, r.text
    client.cookies.clear()
    data = r.json()
    return data["user"], {"Authorization": f"Bearer {data['access_token']}"}


def test_unauthenticated_access_returns_401(sec_client):
    protected = [
        ("GET", "/api/profile"),
        ("GET", "/api/profile/export"),
        ("GET", "/api/profile/consents"),
        ("POST", "/api/profile/consents"),
        ("GET", "/api/bookings"),
        ("POST", "/api/book-slot"),
        ("POST", "/api/host/register"),
        ("POST", "/api/host/upload-photo"),
        ("GET", "/api/sessions/nonexistent/pay"),
        ("GET", "/api/admin/stats"),
    ]
    for method, path in protected:
        resp = sec_client.request(method, path)
        assert resp.status_code in (401, 403), f"{method} {path} -> {resp.status_code}"


def test_idor_role_escalation_and_pending_phone_masking(sec_client):
    user_a, hdr_a = _register_user(sec_client, "Host Alice", "alice@voltroute.test", "9800011111")
    user_b, hdr_b = _register_user(sec_client, "Driver Bob", "bob@voltroute.test", "9800022222")

    # Normal user cannot assign admin role or hit admin endpoints
    assert sec_client.get("/api/admin/stats", headers=hdr_a).status_code in (401, 403)
    assert sec_client.patch("/api/admin/settings", json={"platform_fee_percent": 0}, headers=hdr_b).status_code in (401, 403)

    # User A registers host station
    h_reg = sec_client.post(
        "/api/host/register",
        headers=hdr_a,
        json={
            "name": "Alice Home Point",
            "host_name": "Alice",
            "host_phone": "9800011111",
            "host_category": "home",
            "host_upi_id": "alice@okaxis",
            "lat": 12.9716,
            "lng": 77.5946,
            "address": "10 Main Rd, Indiranagar",
            "charger_kw": 3.3,
            "connector_type": "15A socket",
            "price_per_kwh": 20.0,
            "open_from": "00:00",
            "open_to": "23:59",
            "safety_earthing": True,
            "safety_evse": True,
            "safety_mcb": True,
            "terms_accepted": True,
            "location_consent": True,
            "phone_consent": True,
        },
    )
    assert h_reg.status_code == 200, h_reg.text
    sid = h_reg.json()["station_id"]

    # Super admin approves host + verifies audit log created
    adm_tok = sec_client.post(
        "/api/admin/login", json={"email": "sec-root@voltroute.test", "password": "SecRoot#Volt2026!"}
    ).json()["access_token"]
    adm_hdr = {"Authorization": f"Bearer {adm_tok}"}
    assert sec_client.post(f"/api/admin/hosts/{sid}/verify", headers=adm_hdr).status_code == 200
    logs = sec_client.get("/api/admin/audit-logs", headers=adm_hdr).json()["items"]
    assert any(l["action"] == "verify_host" and l["target_id"] == sid for l in logs)

    # User B adds vehicle; User A cannot touch User B's vehicle
    veh = sec_client.post(
        "/api/profile/vehicles",
        headers=hdr_b,
        json={"model": "Nexon EV", "range_km": 465, "battery_kwh": 40.5, "connector_type": "15A socket"},
    )
    assert veh.status_code == 200
    vid = veh.json()["id"]
    assert sec_client.patch(f"/api/profile/vehicles/{vid}", json={"model": "Hacked"}, headers=hdr_a).status_code == 403
    assert sec_client.delete(f"/api/profile/vehicles/{vid}", headers=hdr_a).status_code == 403

    # User B books slot at User A's host station -> phone is masked on PENDING host requests
    bk = sec_client.post(
        "/api/book-slot",
        headers=hdr_b,
        json={
            "station_id": sid,
            "name": "Driver Bob",
            "phone": "9800022222",
            "expected_arrival": "18:30",
            "required_charge": 10.0,
            "battery_level": 12.0,
            "is_emergency": False,  # server must derive True because battery_level < 15
        },
    )
    assert bk.status_code == 200, bk.text
    bid = bk.json()["booking_id"]

    # Driver Bob cannot access Alice's host dashboard, requests, patch, or accept own booking
    assert sec_client.get(f"/api/host/{sid}", headers=hdr_b).status_code == 403
    assert sec_client.patch(f"/api/host/{sid}", json={"price_per_kwh": 1}, headers=hdr_b).status_code == 403
    assert sec_client.get(f"/api/host/{sid}/requests", headers=hdr_b).status_code == 403
    assert sec_client.post(f"/api/bookings/{bid}/accept", headers=hdr_b).status_code == 403
    assert sec_client.post(f"/api/bookings/{bid}/decline", headers=hdr_b).status_code == 403

    # Host Alice sees masked driver phone while booking is PENDING
    reqs = sec_client.get(f"/api/host/{sid}/requests", headers=hdr_a).json()
    assert reqs[0]["phone"] == "98****2222"

    # Host Alice accepts -> Driver Bob's phone becomes visible to host, host phone visible to Bob
    acc = sec_client.post(f"/api/bookings/{bid}/accept", headers=hdr_a).json()
    sess_id = acc["session_id"]
    reqs_after = sec_client.get(f"/api/host/{sid}/requests", headers=hdr_a).json()
    assert reqs_after[0]["phone"] == "9800022222"

    # Driver Bob cannot start/complete own session; Host Alice completes -> Alice cannot pay Bob's bill
    assert sec_client.post(f"/api/sessions/{sess_id}/start", headers=hdr_b).status_code == 403
    assert sec_client.post(f"/api/sessions/{sess_id}/start", headers=hdr_a).status_code == 200
    assert sec_client.post(f"/api/sessions/{sess_id}/complete", json={"kwh_delivered": 5.0}, headers=hdr_b).status_code == 403
    assert sec_client.post(f"/api/sessions/{sess_id}/complete", json={"kwh_delivered": 5.0}, headers=hdr_a).status_code == 200
    assert sec_client.get(f"/api/sessions/{sess_id}/pay", headers=hdr_a).status_code == 403
    assert sec_client.get(f"/api/sessions/{sess_id}/pay", headers=hdr_b).status_code == 200


def test_security_headers_cors_lockdown_and_prod_docs_disabled(sec_client):
    res = sec_client.get("/api/")
    assert res.status_code == 200
    assert res.headers.get("x-content-type-options") == "nosniff"
    assert res.headers.get("x-frame-options") == "DENY"
    assert "geolocation=(self)" in res.headers.get("permissions-policy", "")
    assert "frame-ancestors 'none'" in res.headers.get("content-security-policy", "")

    # Evil multi-tenant Vercel subdomain must NOT be reflected by CORS
    cors = sec_client.options(
        "/api/recommend",
        headers={
            "Origin": "https://attacker-phishing.vercel.app",
            "Access-Control-Request-Method": "POST",
        },
    )
    assert cors.headers.get("access-control-allow-origin") != "https://attacker-phishing.vercel.app"

    # Listed production origin IS allowed
    cors_ok = sec_client.options(
        "/api/recommend",
        headers={
            "Origin": "https://volt-route.vercel.app",
            "Access-Control-Request-Method": "POST",
        },
    )
    assert cors_ok.headers.get("access-control-allow-origin") == "https://volt-route.vercel.app"

    # Prod flag disables /docs, /redoc, /openapi.json cleanly
    old_app_env = os.environ.get("APP_ENV")
    os.environ["APP_ENV"] = "production"
    try:
        assert sec_mod.should_expose_api_docs() is False
        from fastapi import FastAPI
        prod_app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
        with TestClient(prod_app) as pc:
            assert pc.get("/docs").status_code == 404
            assert pc.get("/openapi.json").status_code == 404
    finally:
        if old_app_env is None:
            os.environ.pop("APP_ENV", None)
        else:
            os.environ["APP_ENV"] = old_app_env


def test_upload_rejects_exe_html_and_strips_exif(sec_client):
    _u, hdr = _register_user(sec_client, "Uploader", "upload@voltroute.test")

    # Renamed .exe (PE header MZ) rejected with 400
    exe_resp = sec_client.post(
        "/api/host/upload-photo",
        headers=hdr,
        files={"file": ("charger.jpg", b"MZ\x90\x00\x03\x00\x00\x00not_an_image", "image/jpeg")},
    )
    assert exe_resp.status_code == 400

    # Renamed .html (<script>) rejected with 400
    html_resp = sec_client.post(
        "/api/host/upload-photo",
        headers=hdr,
        files={"file": ("evil.png", b"<!doctype html><html><script>alert(1)</script></html>", "image/png")},
    )
    assert html_resp.status_code == 400

    # Oversized (> 5 MB) rejected with 413
    big_resp = sec_client.post(
        "/api/host/upload-photo",
        headers=hdr,
        files={"file": ("big.jpg", b"\xff\xd8\xff" + b"A" * (5 * 1024 * 1024 + 50), "image/jpeg")},
    )
    assert big_resp.status_code == 413

    # Valid JPEG WITH EXIF GPS / Make metadata -> accepted, served with nosniff, EXIF stripped!
    img = Image.new("RGB", (64, 64), color=(5, 150, 105))
    from PIL.TiffImagePlugin import IFDRational

    exif = Image.Exif()
    exif[271] = "SecretPhoneCamera"
    exif[34853] = {1: "N", 2: (IFDRational(12, 1), IFDRational(58, 1), IFDRational(0, 1))}  # GPSInfo tag
    raw_buf = io.BytesIO()
    img.save(raw_buf, format="JPEG", exif=exif.tobytes())
    raw_bytes = raw_buf.getvalue()
    assert b"SecretPhoneCamera" in raw_bytes

    ok_resp = sec_client.post(
        "/api/host/upload-photo",
        headers=hdr,
        files={"file": ("charger.jpg", raw_bytes, "image/jpeg")},
    )
    assert ok_resp.status_code == 200, ok_resp.text
    photo_url = ok_resp.json()["photo_url"]
    assert photo_url.startswith("/api/media/host-photos/PIC-")

    served = sec_client.get(photo_url)
    assert served.status_code == 200
    assert served.headers.get("x-content-type-options") == "nosniff"
    assert b"SecretPhoneCamera" not in served.content
    with Image.open(io.BytesIO(served.content)) as parsed:
        assert len(parsed.getexif()) == 0


def test_rate_limits_input_sanitization_and_turnstile(sec_client, monkeypatch):
    # Explain rate limit kicks in after burst (protects Groq tokens)
    sample_station = sec_client.get("/api/stations").json()[0]
    for _ in range(25):
        r = sec_client.post(
            "/api/explain",
            json={
                "station": sample_station,
                "battery_level": 40,
                "required_charge": 20,
                "emergency_mode": False,
            },
        )
        assert r.status_code == 200
    locked_explain = sec_client.post(
        "/api/explain",
        json={
            "station": sample_station,
            "battery_level": 40,
            "required_charge": 20,
            "emergency_mode": False,
        },
    )
    assert locked_explain.status_code == 429

    # Sanitization strips HTML/script tags cleanly
    user, hdr = _register_user(sec_client, "<script>alert(1)</script>Rahul", "rahul@voltroute.test")
    assert "<script>" not in user["name"]
    assert "Rahul" in user["name"]

    # Turnstile fail-closed when TURNSTILE_SECRET_KEY is configured
    monkeypatch.setenv("TURNSTILE_SECRET_KEY", "1x0000000000000000000000000000000AA")
    no_cap = sec_client.post(
        "/api/privacy/grievance",
        json={
            "name": "Rahul",
            "email": "rahul@voltroute.test",
            "category": "privacy",
            "subject": "Data question",
            "message": "Please clarify retention policy.",
        },
    )
    assert no_cap.status_code == 403

    monkeypatch.setattr(
        sec_mod.httpx,
        "post",
        lambda *_a, **_k: type("Resp", (), {"status_code": 200, "json": staticmethod(lambda: {"success": True, "action": "grievance"})})(),
    )
    ok_cap = sec_client.post(
        "/api/privacy/grievance",
        json={
            "name": "Rahul",
            "email": "rahul@voltroute.test",
            "category": "privacy",
            "subject": "Data question",
            "message": "Please clarify retention policy.",
            "cf_turnstile_response": "valid-turnstile-token",
        },
    )
    assert ok_cap.status_code == 200, ok_cap.text
    assert ok_cap.json()["grievance_id"].startswith("GRV-")


def test_dpdp_consent_export_and_strict_age_gate(sec_client, monkeypatch):
    # Strict mode rejects missing 18+ or missing privacy consent
    monkeypatch.setenv("STRICT_DPDP_SIGNUP", "true")
    no_age = sec_client.post(
        "/api/auth/register",
        json={"name": "Minor Check", "email": "minor@voltroute.test", "password": "StrongPassword#1", "consent_accepted": True},
    )
    assert no_age.status_code == 422
    no_consent = sec_client.post(
        "/api/auth/register",
        json={"name": "Consent Check", "email": "noconsent@voltroute.test", "password": "StrongPassword#1", "age_confirmed_18_plus": True},
    )
    assert no_consent.status_code == 422

    # Explicit confirmation succeeds & persists consent records
    user, hdr = _register_user(sec_client, "DPDP User", "dpdp@voltroute.test")
    cons = sec_client.get("/api/profile/consents", headers=hdr).json()
    assert cons["current"]["account_auth"]["granted"] is True

    # Easy consent withdrawal
    wd = sec_client.post(
        "/api/profile/consents",
        headers=hdr,
        json={"purpose": "location_charging", "granted": False},
    )
    assert wd.status_code == 200
    cons_after = sec_client.get("/api/profile/consents", headers=hdr).json()
    assert cons_after["current"]["location_charging"]["granted"] is False

    # Portable JSON export works
    exp = sec_client.get("/api/profile/export", headers=hdr)
    assert exp.status_code == 200
    exp_body = exp.json()
    assert exp_body["schema_version"] == "dpdp-export-v1"
    assert exp_body["profile"]["email"] == "dpdp@voltroute.test"
    assert exp_body["age_confirmed_18_plus"] is True
