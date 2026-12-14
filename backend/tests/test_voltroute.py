"""Pytest suite for VoltRoute backend: scoring, rescue, open-hours, slots, P2P lifecycle."""
import os
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

import db  # noqa: E402
import server  # noqa: E402


def login_mock_google(client, monkeypatch, sub="sub-default", email="driver@voltroute.test", name="Test Driver"):
    monkeypatch.setenv("GOOGLE_CLIENT_ID_WEB", "test-web-client-id.apps.googleusercontent.com")
    monkeypatch.setattr(
        "auth.google_id_token.verify_oauth2_token",
        lambda _tok, _req: {
            "sub": sub,
            "email": email,
            "email_verified": True,
            "name": name,
            "picture": "https://example.com/avatar.png",
            "aud": "test-web-client-id.apps.googleusercontent.com",
            "iss": "accounts.google.com",
        },
    )
    resp = client.post("/api/auth/google", json={"id_token": f"mock-google-token-{sub}-padding"})
    assert resp.status_code == 200
    tok = resp.json()["access_token"]
    return {"Authorization": f"Bearer {tok}"}, resp.json()["user"]


@pytest.fixture()
def client(tmp_path, monkeypatch):
    test_db = tmp_path / "test_voltroute.db"
    monkeypatch.setenv("VOLTROUTE_DB_PATH", str(test_db))
    monkeypatch.setenv("REQUIRE_HOST_APPROVAL", "false")
    monkeypatch.setenv("JWT_SECRET", "test-user-jwt-secret-at-least-32-chars")
    monkeypatch.setattr(server, "GROQ_API_KEY", "")
    db.init_db(seed_demos=True)
    with TestClient(server.app) as c:
        yield c


def test_open_hours_ist_helper():
    # Daytime IST 14:30
    day = datetime(2026, 12, 14, 14, 30, tzinfo=server.IST)
    assert server.is_station_open_now("06:00", "22:30", now_ist=day) is True
    assert server.is_station_open_now("21:00", "06:00", now_ist=day) is False

    # Late night IST 23:15
    night = datetime(2026, 12, 14, 23, 15, tzinfo=server.IST)
    assert server.is_station_open_now("21:00", "06:00", now_ist=night) is True
    assert server.is_station_open_now("06:00", "22:30", now_ist=night) is False

    # 24h open
    assert server.is_station_open_now("00:00", "23:59", now_ist=night) is True


def test_open_hours_and_status_filter_in_recommend(client, monkeypatch):
    host_headers, _ = login_mock_google(client, monkeypatch, sub="sub-hours-host", email="hours@voltroute.test", name="Open Host")
    # Register a closed host (in IST relative to current time) and a paused host
    now_ist = datetime.now(server.IST)
    closed_from = (now_ist + timedelta(hours=2)).strftime("%H:%M")
    closed_to = (now_ist + timedelta(hours=3)).strftime("%H:%M")
    open_from = (now_ist - timedelta(hours=1)).strftime("%H:%M")
    open_to = (now_ist + timedelta(hours=2)).strftime("%H:%M")

    closed_res = client.post(
        "/api/host/register",
        headers=host_headers,
        json={
            "name": "Closed Tea Point",
            "host_name": "Closed Host",
            "host_phone": "9811122233",
            "host_category": "shop",
            "host_upi_id": "closed@okaxis",
            "lat": 12.9717,
            "lng": 77.5947,
            "address": "MG Road",
            "charger_kw": 7.4,
            "connector_type": "Type2",
            "price_per_kwh": 15.0,
            "open_from": closed_from,
            "open_to": closed_to,
            "safety_earthing": True,
            "safety_evse": True,
            "safety_mcb": True,
            "terms_accepted": True,
        },
    )
    assert closed_res.status_code == 200
    closed_id = closed_res.json()["station_id"]

    open_res = client.post(
        "/api/host/register",
        headers=host_headers,
        json={
            "name": "Open Neighbor Plug",
            "host_name": "Open Host",
            "host_phone": "9811122244",
            "host_category": "home",
            "host_upi_id": "open@okaxis",
            "lat": 12.9718,
            "lng": 77.5948,
            "address": "MG Road Cross",
            "charger_kw": 7.4,
            "connector_type": "Type2",
            "price_per_kwh": 15.0,
            "open_from": open_from,
            "open_to": open_to,
            "safety_earthing": True,
            "safety_evse": True,
            "safety_mcb": True,
            "terms_accepted": True,
        },
    )
    assert open_res.status_code == 200
    open_data = open_res.json()
    open_id = open_data["station_id"]

    stations = client.get("/api/stations?limit=50").json()
    ids = {s["station_id"] for s in stations}
    assert closed_id not in ids
    assert open_id in ids

    # Check masking & privacy: no host_upi_id and phone is masked
    open_station = next(s for s in stations if s["station_id"] == open_id)
    assert "host_upi_id" not in open_station
    assert open_station["host_phone"] == "98****2244"

    # Pause the open host -> should disappear from /api/stations
    patch_res = client.patch(
        f"/api/host/{open_id}",
        json={"host_status": "paused"},
        headers=host_headers,
    )
    assert patch_res.status_code == 200
    stations_after = client.get("/api/stations?limit=50").json()
    assert open_id not in {s["station_id"] for s in stations_after}

    # include_host=false hides all host stations
    pub_only = client.get("/api/stations?include_host=false&limit=50").json()
    assert all(s["station_type"] == "public" for s in pub_only)


def test_scoring_slow_host_vs_fast_public_and_trust_cost(client):
    # At MG Road with plenty of battery (70%, 400km range -> 280km) and 40 kWh required,
    # a 3.3 kW slow host right next to user must NOT outrank fast public stations.
    rec = client.post(
        "/api/recommend",
        json={
            "battery_level": 70,
            "required_charge": 40,
            "user_lat": 12.9682,
            "user_lng": 77.6025,
            "vehicle_range_km": 400,
            "include_host": True,
        },
    ).json()
    assert rec["best"]["station_type"] == "public"
    assert rec["best"]["is_slow_charger"] is False

    # Direct _score_station checks for cost and trust
    base = {
        "distance_km": 2.0,
        "travel_time_min": 3.4,
        "wait_time_min": 0.0,
        "charging_time_min": 30.0,
        "charger_kw": 22.0,
        "fast_charger_count": 1,
        "available_slots": 1,
        "price_per_kwh": 15.0,
        "verified": True,
        "rating": 4.6,
        "rating_count": 10,
        "is_slow_charger": False,
    }
    cheap_verified = server._score_station(base, 50, 200, False)
    expensive = server._score_station({**base, "price_per_kwh": 35.0}, 50, 200, False)
    unverified_low = server._score_station({**base, "verified": False, "rating": 2.8}, 50, 200, False)
    assert cheap_verified > expensive
    assert cheap_verified > unverified_low


def test_rescue_logic_and_emergency_note(client, monkeypatch):
    host_headers, _ = login_mock_google(client, monkeypatch, sub="sub-rescue-host", email="rescue@voltroute.test")
    # Place a host station in remote Tumkur highway (far from all Bengaluru public stations)
    # where remaining_range_km is ~5 km (e.g. battery 5% of 100 km range -> 5 km)
    now_ist = datetime.now(server.IST)
    open_from = (now_ist - timedelta(hours=1)).strftime("%H:%M")
    open_to = (now_ist + timedelta(hours=1)).strftime("%H:%M")

    reg = client.post(
        "/api/host/register",
        headers=host_headers,
        json={
            "name": "Tumkur Highway Rescue Dhaba",
            "host_name": "Suresh",
            "host_phone": "9800099988",
            "host_category": "dhaba",
            "host_upi_id": "suresh.dhaba@ybl",
            "lat": 13.3400,
            "lng": 77.1000,
            "address": "NH48 Tumkur Road",
            "charger_kw": 3.3,
            "connector_type": "15A socket",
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
    rescue_id = reg.json()["station_id"]

    rec = client.post(
        "/api/recommend",
        json={
            "battery_level": 10,  # Emergency mode (<15%)
            "required_charge": 15,
            "user_lat": 13.3420,
            "user_lng": 77.1010,  # <1 km from rescue host, >40 km from Bengaluru public stations
            "vehicle_range_km": 100,  # remaining_range = 10 km
            "include_host": True,
        },
    ).json()

    assert rec["emergency_mode"] is True
    assert rec["best"]["station_id"] == rescue_id
    assert rec["best"]["last_resort_rescue"] is True
    assert "Rescue option" in rec["best"]["reason_tags"]
    assert rec["best"]["emergency_note"] is not None
    assert "Slow charge:" in rec["best"]["emergency_note"]
    assert "+30 km" in rec["best"]["emergency_note"]

    # Check AI explain heuristic fallback mentions host/rescue/cost
    exp = client.post(
        "/api/explain",
        json={
            "station": rec["best"],
            "battery_level": 10,
            "required_charge": 15,
            "emergency_mode": True,
        },
    ).json()
    assert exp["source"] == "fallback"
    assert exp["explanation"] != "AI disabled."
    assert "rescue" in exp["explanation"].lower()


def test_slot_allocation_no_double_booking_and_cancel_releases_slot(client, monkeypatch):
    d1_headers, _ = login_mock_google(client, monkeypatch, sub="sub-drv-1", email="d1@voltroute.test", name="Driver One")
    d2_headers, _ = login_mock_google(client, monkeypatch, sub="sub-drv-2", email="d2@voltroute.test", name="Driver Two")
    # HST-002 has total_slots = 1
    r1 = client.post(
        "/api/book-slot",
        headers=d1_headers,
        json={
            "station_id": "HST-002",
            "name": "Driver One",
            "phone": "9000011111",
            "expected_arrival": "18:00",
            "required_charge": 15,
            "battery_level": 40,
        },
    )
    assert r1.status_code == 200
    b1 = r1.json()
    assert b1["slot_number"] == 1
    assert b1["status"] == "PENDING"

    # Overlapping booking for same station & time must return 409 (no double-booking!)
    r2 = client.post(
        "/api/book-slot",
        headers=d2_headers,
        json={
            "station_id": "HST-002",
            "name": "Driver Two",
            "phone": "9000022222",
            "expected_arrival": "18:05",
            "required_charge": 15,
            "battery_level": 40,
        },
    )
    assert r2.status_code == 409

    # Driver 2 cannot cancel Driver 1's booking
    bad_cancel = client.delete(
        f"/api/bookings/{b1['booking_id']}",
        headers=d2_headers,
    )
    assert bad_cancel.status_code == 403

    # Driver 1 cancels -> slot is released -> Driver 2 can book now
    ok_cancel = client.delete(
        f"/api/bookings/{b1['booking_id']}",
        headers=d1_headers,
    )
    assert ok_cancel.status_code == 200

    r3 = client.post(
        "/api/book-slot",
        headers=d2_headers,
        json={
            "station_id": "HST-002",
            "name": "Driver Two",
            "phone": "9000022222",
            "expected_arrival": "18:05",
            "required_charge": 15,
            "battery_level": 40,
        },
    )
    assert r3.status_code == 200


def test_p2p_full_lifecycle_session_amount_upi_and_rating(client, monkeypatch):
    host_headers, _ = login_mock_google(client, monkeypatch, sub="sub-p2p-host", email="priya@voltroute.test", name="Priya Menon")
    other_headers, _ = login_mock_google(client, monkeypatch, sub="sub-other", email="other@voltroute.test", name="Other User")
    driver_headers, _ = login_mock_google(client, monkeypatch, sub="sub-p2p-driver", email="arjun@voltroute.test", name="Arjun")

    # Register fresh host
    now_ist = datetime.now(server.IST)
    reg = client.post(
        "/api/host/register",
        headers=host_headers,
        json={
            "name": "Koramangala Cafe Charger",
            "host_name": "Priya Menon",
            "host_phone": "9845098450",
            "host_category": "restaurant",
            "host_upi_id": "priya.cafe@okicici",
            "lat": 12.9352,
            "lng": 77.6245,
            "address": "Koramangala 4th Block",
            "charger_kw": 22.0,
            "connector_type": "Type2",
            "price_per_kwh": 20.0,
            "open_from": (now_ist - timedelta(hours=1)).strftime("%H:%M"),
            "open_to": (now_ist + timedelta(hours=2)).strftime("%H:%M"),
            "safety_earthing": True,
            "safety_evse": True,
            "safety_mcb": True,
            "terms_accepted": True,
        },
    ).json()
    sid = reg["station_id"]

    # Driver books slot
    book = client.post(
        "/api/book-slot",
        headers=driver_headers,
        json={
            "station_id": sid,
            "name": "Arjun",
            "phone": "9988776655",
            "expected_arrival": "17:00",
            "required_charge": 20,
            "battery_level": 35,
        },
    ).json()
    bid = book["booking_id"]
    assert book["host_phone"] is None

    # Wrong user cannot accept
    bad_accept = client.post(
        f"/api/bookings/{bid}/accept",
        headers=other_headers,
    )
    assert bad_accept.status_code == 403

    # Real owning host accepts
    acc = client.post(
        f"/api/bookings/{bid}/accept",
        headers=host_headers,
    )
    assert acc.status_code == 200
    sess_id = acc.json()["session_id"]

    # Driver now sees host_phone
    driver_list = client.get("/api/bookings", headers=driver_headers).json()
    assert len(driver_list) == 1
    assert driver_list[0]["status"] == "ACCEPTED"
    assert driver_list[0]["host_phone"] == "9845098450"

    # Start and complete charging with 12.5 kWh -> amount = 12.5 * 20.0 = 250.0
    assert client.post(f"/api/sessions/{sess_id}/start", headers=host_headers).status_code == 200
    comp = client.post(
        f"/api/sessions/{sess_id}/complete",
        json={"kwh_delivered": 12.5},
        headers=host_headers,
    )
    assert comp.status_code == 200
    assert comp.json()["amount"] == 250.0

    # Driver gets UPI deep link
    pay = client.get(f"/api/sessions/{sess_id}/pay", headers=driver_headers)
    assert pay.status_code == 200
    upi = pay.json()["upi_link"]
    assert upi.startswith("upi://pay?")
    assert "pa=priya.cafe%40okicici" in upi
    assert "am=250.00" in upi
    assert "tn=VoltRoute" in upi

    # Driver rates the station
    rate = client.post(
        f"/api/stations/{sid}/rate",
        json={"rating": 5, "comment": "Super helpful host!", "booking_id": bid},
        headers=driver_headers,
    )
    assert rate.status_code == 200
    assert rate.json()["rating"] == 5.0
    assert rate.json()["rating_count"] == 1


def test_request_auto_expires_after_2_minutes(client, monkeypatch):
    drv_headers, _ = login_mock_google(client, monkeypatch, sub="sub-late-drv", email="late@voltroute.test")
    book = client.post(
        "/api/book-slot",
        headers=drv_headers,
        json={
            "station_id": "HST-002",
            "name": "Late Driver",
            "phone": "9000099999",
            "expected_arrival": "19:00",
            "required_charge": 10,
            "battery_level": 50,
        },
    ).json()
    bid = book["booking_id"]

    # Backdate created_at by 3 minutes directly in SQLite
    old_ts = (datetime.now(timezone.utc) - timedelta(minutes=3)).isoformat()
    with db.get_conn() as conn:
        conn.execute("UPDATE bookings SET created_at = ? WHERE booking_id = ?", (old_ts, bid))

    # Attempting to accept legacy unclaimed HST-002 by host user + token should fail with 409 Expired
    acc = client.post(
        f"/api/bookings/{bid}/accept",
        headers={**drv_headers, "X-Host-Token": "demo-host-token-002"},
    )
    assert acc.status_code == 409
    assert "expired" in acc.json()["detail"].lower()


def test_google_places_and_osm_live_station_parsers_and_booking_guard(client, monkeypatch):
    # 1. Google Places parser
    gp = server._parse_google_place_station(
        {
            "id": "ChIJ1234567890",
            "displayName": {"text": "Tata Power EZ Charge - CP"},
            "shortFormattedAddress": "Connaught Place, New Delhi",
            "location": {"latitude": 28.6315, "longitude": 77.2167},
            "rating": 4.6,
            "userRatingCount": 42,
            "currentOpeningHours": {"openNow": True},
            "evChargeOptions": {
                "connectorAggregation": [
                    {
                        "type": "EV_CONNECTOR_TYPE_CCS_COMBO_2",
                        "maxChargeRateKw": 60.0,
                        "count": 4,
                        "availableCount": 2,
                    }
                ]
            },
        }
    )
    assert gp is not None
    assert gp["station_id"] == "EXT-GP-ChIJ1234567890"
    assert gp["source"] == "google_places"
    assert gp["can_book"] is False
    assert gp["connector_type"] == "CCS2"
    assert gp["charger_kw"] == 60.0
    assert gp["available_slots"] == 2

    # 2. OSM Nominatim parser
    osm = server._parse_osm_nominatim_station(
        {
            "osm_type": "node",
            "osm_id": 987654321,
            "lat": "22.7196",
            "lon": "75.8577",
            "name": "Ather Grid Vijay Nagar",
            "display_name": "Ather Grid Vijay Nagar, Vijay Nagar, Indore, Madhya Pradesh",
            "address": {"road": "AB Road", "suburb": "Vijay Nagar", "city": "Indore", "state": "Madhya Pradesh"},
            "extratags": {"capacity": "3", "socket:ccs2:output": "50 kW"},
        }
    )
    assert osm is not None
    assert osm["station_id"] == "EXT-OSM-n987654321"
    assert osm["source"] == "osm_live"
    assert osm["can_book"] is False
    assert osm["connector_type"] == "CCS2"
    assert osm["charger_kw"] == 50.0
    assert osm["total_slots"] == 3

    # 3. Geocode validation & response
    bad_geo = client.get("/api/geocode?q=a")
    assert bad_geo.status_code == 400

    server._GEOCODE_CACHE.clear()
    monkeypatch.setattr(
        server,
        "_geocode_nominatim",
        lambda q, limit=5: [{"name": "Indore", "display_name": "Indore, Madhya Pradesh, India", "lat": 22.7196, "lng": 75.8577}],
    )
    geo = client.get("/api/geocode?q=Indore")
    assert geo.status_code == 200
    assert geo.json()["results"][0]["name"] == "Indore"

    # 4. Suppress Bengaluru dummy seeds when live external stations exist & block EXT booking
    server._EXT_STATION_CACHE.clear()
    server._EXT_STATION_REGISTRY[osm["station_id"]] = osm
    monkeypatch.setattr(server, "_fetch_live_external_stations", lambda lat, lng: [osm])

    rec = client.post(
        "/api/recommend",
        json={
            "battery_level": 60,
            "required_charge": 25,
            "user_lat": 22.7196,
            "user_lng": 75.8577,
            "vehicle_range_km": 400,
            "include_host": True,
        },
    )
    assert rec.status_code == 200
    ranked_ids = [s["station_id"] for s in rec.json()["ranked"]]
    assert osm["station_id"] in ranked_ids
    assert not any(sid.startswith("ST-") for sid in ranked_ids)

    drv_headers, _ = login_mock_google(client, monkeypatch, sub="sub-ext-drv", email="ext@voltroute.test")
    ext_book = client.post(
        "/api/book-slot",
        headers=drv_headers,
        json={
            "station_id": osm["station_id"],
            "name": "Indore Driver",
            "phone": "9826012345",
            "expected_arrival": "18:30",
            "required_charge": 20,
            "battery_level": 60,
        },
    )
    assert ext_book.status_code == 400
    assert "navigate" in ext_book.json()["detail"].lower()


def test_pan_india_mvp_cities_and_radius_scoping(client, monkeypatch):
    monkeypatch.setenv("VOLTROUTE_ENABLE_INDIA_MVP", "1")
    monkeypatch.setattr(server, "_fetch_live_external_stations", lambda lat, lng: [])

    focus_cities = [
        ("Bhopal", 23.2599, 77.4126, "MVP-PUB-BPL-", "MVP-HST-BPL-"),
        ("Indore", 22.7196, 75.8577, "MVP-PUB-IDR-", "MVP-HST-IDR-"),
        ("Mumbai", 19.0760, 72.8777, "MVP-PUB-BOM-", "MVP-HST-BOM-"),
        ("Hyderabad", 17.3850, 78.4867, "MVP-PUB-HYD-", "MVP-HST-HYD-"),
        ("Pune", 18.5204, 73.8567, "MVP-PUB-PNQ-", "MVP-HST-PNQ-"),
        ("Chennai", 13.0827, 80.2707, "MVP-PUB-MAA-", "MVP-HST-MAA-"),
    ]
    for city, lat, lng, pub_prefix, host_prefix in focus_cities:
        res = client.post(
            "/api/recommend",
            json={
                "battery_level": 65,
                "required_charge": 25,
                "user_lat": lat,
                "user_lng": lng,
                "vehicle_range_km": 420,
                "include_host": True,
            },
        )
        assert res.status_code == 200, f"{city} failed"
        ranked = res.json()["ranked"]
        ids = [s["station_id"] for s in ranked]
        assert any(i.startswith(pub_prefix) for i in ids), f"{city} missing public MVP"
        assert any(i.startswith(host_prefix) for i in ids), f"{city} missing host MVP"
        # Should never include another distant city's Bengaluru dummy public seeds
        assert not any(i.startswith("ST-") for i in ids), f"{city} leaked Bengaluru ST-*"

    # Bengaluru retains local public + host stations
    blr = client.post(
        "/api/recommend",
        json={
            "battery_level": 65,
            "required_charge": 25,
            "user_lat": 12.9716,
            "user_lng": 77.5946,
            "vehicle_range_km": 420,
            "include_host": True,
        },
    ).json()
    blr_ids = [s["station_id"] for s in blr["ranked"]]
    assert any(i.startswith("ST-") for i in blr_ids)
    assert any(i.startswith("HST-") for i in blr_ids)
