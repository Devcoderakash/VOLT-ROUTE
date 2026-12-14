"""Persistence layer (Supabase Postgres when DATABASE_URL is configured, SQLite fallback), migrations, settings, and demo seeding."""
import atexit
import json
import os
import random
import re
import sqlite3
import threading
import uuid
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Optional

import bcrypt

try:
    import psycopg
    from psycopg_pool import ConnectionPool
except ImportError:  # pragma: no cover
    psycopg = None
    ConnectionPool = None

DEFAULT_DB_PATH = Path(__file__).parent / "voltroute.db"
SUPABASE_SCHEMA_PATH = Path(__file__).parent / "supabase_schema.sql"
_PG_POOLS: dict[str, Any] = {}
_PG_POOL_LOCK = threading.Lock()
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

DEFAULT_NOTIFICATION_PREFS: dict[str, bool] = {
    "booking_updates": True,
    "rescue_alerts": True,
    "promos": False,
}

DEFAULT_APP_SETTINGS: dict[str, Any] = {
    "platform_fee_percent": 5.0,
    "max_home_kw": 3.3,
    "request_expiry_minutes": 2.0,
    "emergency_battery_threshold": 15.0,
    "meter_mode": os.environ.get("METER_MODE", "simulated").strip().lower() or "simulated",
    "billing_tick_seconds": 10,
    "min_start_balance_paise": 2000,
    "preauth_hold_paise": 20000,
    "low_balance_warning_minutes": 3.0,
    "show_platform_fee_to_driver": False,
    "score_weights": {
        "distance": 1.5,
        "time": 0.4,
        "wait": 0.8,
        "cost": 0.45,
        "trust": 1.0,
    },
}


def build_seed_public_stations() -> list[dict]:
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
            "address": f"{rng.choice(['MG', 'Outer', 'Ring', 'Hosur', '100 Ft'])} Road, Bangalore",
            "status": "active",
            "open_from": "00:00",
            "open_to": "23:59",
        })
    return stations


DEMO_HOST_STATIONS = [
    {
        "station_id": "HST-001",
        "name": "Chai & Charge Corner (Tea Stall)",
        "host_category": "shop",
        "host_name": "Ramesh Gowda",
        "host_phone": "9845011223",
        "host_upi_id": "ramesh.chai@okaxis",
        "lat": 12.9682,
        "lng": 77.6025,
        "address": "Church Street Cross, Bengaluru",
        "price_per_kwh": 14.0,
        "open_from": "06:00",
        "open_to": "22:30",
        "host_status": "available",
        "charger_kw": 3.3,
        "connector_type": "15A socket",
        "verified": 1,
        "verification_status": "verified",
        "rating": 4.6,
        "rating_count": 18,
        "photo_url": "https://images.pexels.com/photos/31960307/pexels-photo-31960307.jpeg?auto=compress&cs=tinysrgb&dpr=2&h=650&w=940",
        "safety_earthing": 1,
        "safety_evse": 1,
        "safety_mcb": 1,
        "terms_accepted": 1,
        "host_token": "demo-host-token-001",
    },
    {
        "station_id": "HST-002",
        "name": "Indiranagar Home EV Point",
        "host_category": "home",
        "host_name": "Ananya Rao",
        "host_phone": "9900122334",
        "host_upi_id": "ananya.ev@okicici",
        "lat": 12.9784,
        "lng": 77.6408,
        "address": "12th Main, Indiranagar, Bengaluru",
        "price_per_kwh": 16.0,
        "open_from": "00:00",
        "open_to": "23:59",
        "host_status": "available",
        "charger_kw": 7.4,
        "connector_type": "Type2",
        "verified": 1,
        "verification_status": "verified",
        "rating": 4.8,
        "rating_count": 24,
        "photo_url": "https://images.pexels.com/photos/29163104/pexels-photo-29163104.jpeg?auto=compress&cs=tinysrgb&dpr=2&h=650&w=940",
        "safety_earthing": 1,
        "safety_evse": 1,
        "safety_mcb": 1,
        "terms_accepted": 1,
        "host_token": "demo-host-token-002",
    },
    {
        "station_id": "HST-003",
        "name": "Masala & Volts Bistro",
        "host_category": "restaurant",
        "host_name": "Vikram Shetty",
        "host_phone": "9740033445",
        "host_upi_id": "masalavolts@ybl",
        "lat": 12.9345,
        "lng": 77.6265,
        "address": "80 Feet Road, Koramangala, Bengaluru",
        "price_per_kwh": 20.0,
        "open_from": "08:00",
        "open_to": "23:30",
        "host_status": "available",
        "charger_kw": 22.0,
        "connector_type": "Type2",
        "verified": 1,
        "verification_status": "verified",
        "rating": 4.7,
        "rating_count": 31,
        "photo_url": "https://images.unsplash.com/photo-1671785253964-bdb43087ed99?auto=format&fit=crop&w=800&q=80",
        "safety_earthing": 1,
        "safety_evse": 1,
        "safety_mcb": 1,
        "terms_accepted": 1,
        "host_token": "demo-host-token-003",
    },
    {
        "station_id": "HST-004",
        "name": "NH44 Highway Dhaba Plug",
        "host_category": "dhaba",
        "host_name": "Harpreet Singh",
        "host_phone": "9880044556",
        "host_upi_id": "nh44dhaba@okhdfcbank",
        "lat": 13.0621,
        "lng": 77.5951,
        "address": "Bellary Road NH44, Yelahanka, Bengaluru",
        "price_per_kwh": 22.0,
        "open_from": "00:00",
        "open_to": "23:59",
        "host_status": "available",
        "charger_kw": 30.0,
        "connector_type": "CCS2",
        "verified": 0,
        "verification_status": "pending",
        "rating": 4.2,
        "rating_count": 9,
        "photo_url": "https://images.pexels.com/photos/31960307/pexels-photo-31960307.jpeg?auto=compress&cs=tinysrgb&dpr=2&h=650&w=940",
        "safety_earthing": 1,
        "safety_evse": 1,
        "safety_mcb": 1,
        "terms_accepted": 1,
        "host_token": "demo-host-token-004",
    },
    {
        "station_id": "HST-005",
        "name": "Electronic City Night Garage",
        "host_category": "home",
        "host_name": "Karthik Nair",
        "host_phone": "9611155667",
        "host_upi_id": "karthik.ev@paytm",
        "lat": 12.8498,
        "lng": 77.6584,
        "address": "Phase 1 Main Road, Electronic City, Bengaluru",
        "price_per_kwh": 12.0,
        "open_from": "21:00",
        "open_to": "06:00",
        "host_status": "available",
        "charger_kw": 3.3,
        "connector_type": "Bharat AC-001",
        "verified": 1,
        "verification_status": "verified",
        "rating": 4.4,
        "rating_count": 7,
        "photo_url": "https://images.pexels.com/photos/29163104/pexels-photo-29163104.jpeg?auto=compress&cs=tinysrgb&dpr=2&h=650&w=940",
        "safety_earthing": 1,
        "safety_evse": 1,
        "safety_mcb": 1,
        "terms_accepted": 1,
        "host_token": "demo-host-token-005",
    },
    {
        "station_id": "HST-DEMO-RESCUE",
        "name": "Highway Chai Point (Tea Stall)",
        "host_category": "shop",
        "host_name": "Suresh Reddy",
        "host_phone": "9876501234",
        "host_upi_id": "sureshchai@okaxis",
        "lat": 13.7200,
        "lng": 77.5900,
        "address": "NH44 Service Road, Chikkaballapur, Karnataka",
        "price_per_kwh": 15.0,
        "open_from": "00:00",
        "open_to": "23:59",
        "host_status": "available",
        "charger_kw": 3.3,
        "connector_type": "15A socket",
        "verified": 1,
        "verification_status": "verified",
        "rating": 4.5,
        "rating_count": 12,
        "photo_url": "https://images.pexels.com/photos/31960307/pexels-photo-31960307.jpeg?auto=compress&cs=tinysrgb&dpr=2&h=650&w=940",
        "safety_earthing": 1,
        "safety_evse": 1,
        "safety_mcb": 1,
        "terms_accepted": 1,
        "host_token": "demo-host-token-rescue",
    },
]

# Pan-India MVP Focus Cities: Bhopal, Indore, Mumbai, Hyderabad, Pune, Chennai, Delhi NCR
# (Bengaluru is covered by ST-001..ST-016 and HST-001..HST-DEMO-RESCUE above)
def _hrow(sid, name, cat, hname, phone, upi, lat, lng, addr, price, kw, conn, rating, rcnt, img_idx=0, op_from="06:00", op_to="23:30"):
    return {
        "station_id": sid,
        "name": name,
        "host_category": cat,
        "host_name": hname,
        "host_phone": phone,
        "host_upi_id": upi,
        "lat": lat,
        "lng": lng,
        "address": addr,
        "price_per_kwh": price,
        "open_from": op_from,
        "open_to": op_to,
        "host_status": "available",
        "charger_kw": kw,
        "connector_type": conn,
        "verified": 1,
        "verification_status": "verified",
        "rating": rating,
        "rating_count": rcnt,
        "photo_url": STATION_IMAGES[img_idx % len(STATION_IMAGES)],
        "safety_earthing": 1,
        "safety_evse": 1,
        "safety_mcb": 1,
        "terms_accepted": 1,
        "host_token": f"mvp-token-{sid.lower()}",
    }


def _prow(sid, name, lat, lng, slots, avail, fast, kw, conn, price, rating, rcnt, addr, img_idx=0):
    return {
        "station_id": sid,
        "name": name,
        "lat": lat,
        "lng": lng,
        "total_slots": slots,
        "available_slots": avail,
        "fast_charger_count": fast,
        "charging_rate": float(kw),
        "charger_kw": float(kw),
        "connector_type": conn,
        "pricing": "off-peak" if price <= 18.0 else "peak",
        "price_per_kwh": price,
        "rating": rating,
        "rating_count": rcnt,
        "image": STATION_IMAGES[img_idx % len(STATION_IMAGES)],
        "address": addr,
        "status": "active",
        "open_from": "00:00",
        "open_to": "23:59",
    }


INDIA_MVP_PUBLIC_STATIONS: list[dict] = [
    # Bhopal
    _prow("MVP-PUB-BPL-01", "MP Nagar Zone 1 Fast Hub", 23.2332, 77.4343, 8, 5, 4, 60.0, "CCS2", 18.0, 4.7, 46, "MP Nagar Zone 1, Bhopal, Madhya Pradesh", 0),
    _prow("MVP-PUB-BPL-02", "DB City Arera ChargePoint", 23.2329, 77.4304, 6, 4, 3, 50.0, "CCS2", 19.5, 4.6, 38, "Hoshangabad Rd, Arera Colony, Bhopal", 1),
    _prow("MVP-PUB-BPL-03", "Kolar Road EV SuperGrid", 23.1858, 77.4167, 6, 3, 2, 30.0, "CCS2", 16.5, 4.4, 24, "Kolar Rd, Chunabhatti, Bhopal", 2),
    _prow("MVP-PUB-BPL-04", "BHEL Piplani Square AC/DC", 23.2528, 77.4792, 4, 3, 1, 22.0, "Type2", 15.0, 4.3, 19, "Piplani Square, BHEL, Bhopal", 0),
    # Indore
    _prow("MVP-PUB-IDR-01", "Vijay Nagar C21 Fast Hub", 22.7441, 75.8935, 10, 6, 5, 60.0, "CCS2", 18.0, 4.8, 62, "AB Road, Vijay Nagar, Indore, Madhya Pradesh", 1),
    _prow("MVP-PUB-IDR-02", "Palasia MG Road EV Plaza", 22.7244, 75.8839, 8, 4, 3, 50.0, "CCS2", 19.0, 4.6, 41, "New Palasia, MG Road, Indore", 2),
    _prow("MVP-PUB-IDR-03", "Bhawarkuan DC Expressway", 22.6926, 75.8676, 6, 5, 2, 30.0, "CCS2", 16.0, 4.5, 29, "AB Road, Bhawarkuan, Indore", 0),
    _prow("MVP-PUB-IDR-04", "Rau Bypass EV Fleet Yard", 22.6410, 75.8165, 8, 6, 4, 75.0, "CCS2", 17.5, 4.7, 34, "AB Road Bypass, Rau, Indore", 1),
    # Mumbai
    _prow("MVP-PUB-BOM-01", "BKC Maker Maxity EV Hub", 19.0596, 72.8656, 12, 7, 6, 120.0, "CCS2", 22.0, 4.8, 94, "Bandra Kurla Complex, Mumbai, Maharashtra", 0),
    _prow("MVP-PUB-BOM-02", "Powai Hiranandani Fast DC", 19.1197, 72.9051, 8, 5, 4, 60.0, "CCS2", 20.0, 4.7, 58, "Central Ave, Hiranandani Gardens, Powai, Mumbai", 1),
    _prow("MVP-PUB-BOM-03", "Lower Parel Phoenix EV Grid", 18.9949, 72.8258, 10, 4, 4, 50.0, "CCS2", 21.0, 4.6, 73, "Senapati Bapat Marg, Lower Parel, Mumbai", 2),
    _prow("MVP-PUB-BOM-04", "Bandra West Hill Rd Charger", 19.0544, 72.8322, 6, 3, 2, 30.0, "Type2", 18.5, 4.5, 45, "Hill Road, Bandra West, Mumbai", 0),
    # Hyderabad
    _prow("MVP-PUB-HYD-01", "Hitech City Mindspace EV Hub", 17.4435, 78.3772, 10, 6, 5, 100.0, "CCS2", 18.0, 4.8, 82, "Mindspace Madhapur, Hitech City, Hyderabad", 1),
    _prow("MVP-PUB-HYD-02", "Gachibowli ORR Supercharger", 17.4241, 78.3489, 8, 5, 4, 60.0, "CCS2", 17.5, 4.7, 54, "Financial District, Gachibowli, Hyderabad", 2),
    _prow("MVP-PUB-HYD-03", "Banjara Hills Rd 12 Charge", 17.4156, 78.4347, 6, 4, 2, 50.0, "CCS2", 19.5, 4.6, 37, "Road No. 12, Banjara Hills, Hyderabad", 0),
    _prow("MVP-PUB-HYD-04", "Jubilee Hills Checkpost DC", 17.4289, 78.4121, 6, 3, 2, 30.0, "CCS2", 18.5, 4.5, 31, "Jubilee Hills Checkpost, Hyderabad", 1),
    # Pune
    _prow("MVP-PUB-PNQ-01", "Hinjewadi Phase 1 EV Park", 18.5913, 73.7389, 10, 7, 5, 60.0, "CCS2", 17.0, 4.7, 64, "Rajiv Gandhi Infotech Park, Hinjewadi, Pune", 2),
    _prow("MVP-PUB-PNQ-02", "Koregaon Park Lane 7 Fast EV", 18.5362, 73.8940, 6, 3, 2, 50.0, "CCS2", 19.0, 4.6, 48, "Lane 7, Koregaon Park, Pune", 0),
    _prow("MVP-PUB-PNQ-03", "Viman Nagar Phoenix DC Grid", 18.5623, 73.9168, 8, 5, 4, 60.0, "CCS2", 18.5, 4.7, 52, "Nagar Road, Viman Nagar, Pune", 1),
    _prow("MVP-PUB-PNQ-04", "Kothrud Karve Rd Hub", 18.5074, 73.8077, 6, 4, 2, 30.0, "Type2", 16.0, 4.4, 27, "Karve Road, Kothrud, Pune", 2),
    # Chennai
    _prow("MVP-PUB-MAA-01", "OMR Tidel Park Superhub", 12.9896, 80.2485, 10, 6, 5, 100.0, "CCS2", 18.0, 4.8, 76, "Rajiv Gandhi Salai OMR, Taramani, Chennai", 0),
    _prow("MVP-PUB-MAA-02", "T. Nagar Usman Rd Fast Charge", 13.0418, 80.2341, 6, 3, 2, 50.0, "CCS2", 19.0, 4.5, 44, "Usman Road, T. Nagar, Chennai", 1),
    _prow("MVP-PUB-MAA-03", "Anna Nagar Tower EV Plaza", 13.0850, 80.2101, 8, 5, 3, 60.0, "CCS2", 17.5, 4.7, 51, "2nd Avenue, Anna Nagar, Chennai", 2),
    _prow("MVP-PUB-MAA-04", "Guindy Estate Industrial DC", 13.0067, 80.2206, 6, 4, 2, 30.0, "CCS2", 16.5, 4.4, 29, "SIDCO Industrial Estate, Guindy, Chennai", 0),
    # Delhi NCR
    _prow("MVP-PUB-DEL-01", "Connaught Place Inner DC", 28.6315, 77.2167, 10, 5, 4, 60.0, "CCS2", 19.0, 4.7, 88, "Inner Circle, Connaught Place, New Delhi", 1),
    _prow("MVP-PUB-DEL-02", "DLF CyberHub Fast EV Grid", 28.4950, 77.0895, 12, 7, 6, 120.0, "CCS2", 21.0, 4.8, 92, "DLF Cyber City, Gurugram, NCR", 2),
    _prow("MVP-PUB-DEL-03", "Noida Sec 18 GIP EV Plaza", 28.5672, 77.3210, 8, 5, 3, 50.0, "CCS2", 18.0, 4.6, 53, "Sector 18, Noida, Uttar Pradesh", 0),
]


INDIA_MVP_HOST_STATIONS: list[dict] = [
    # Bhopal Mobile-Stations
    _hrow("MVP-HST-BPL-01", "Sharma Chai & Charge MP Nagar", "shop", "Rajesh Sharma", "9826011101", "sharmachai@okaxis", 23.2314, 77.4352, "Zone 2 MP Nagar, Bhopal", 14.0, 3.3, "15A socket", 4.7, 22, 0, "00:00", "23:59"),
    _hrow("MVP-HST-BPL-02", "Lakeview Shamla Home EV", "home", "Meera Saxena", "9826011102", "meera.ev@okicici", 23.2412, 77.3923, "Shamla Hills Link Rd, Bhopal", 16.0, 7.4, "Type2", 4.8, 17, 1, "00:00", "23:59"),
    _hrow("MVP-HST-BPL-03", "Raisen Road Tadka Dhaba Plug", "dhaba", "Manoj Tiwari", "9826011103", "tadhaba@ybl", 23.2681, 77.4981, "NH46 Raisen Rd, Bhopal", 20.0, 22.0, "CCS2", 4.6, 15, 2, "00:00", "23:59"),
    # Indore Mobile-Stations
    _hrow("MVP-HST-IDR-01", "Sarafa Poha & Plug Shop", "shop", "Pankaj Joshi", "9826122201", "sarafapoha@okaxis", 22.7177, 75.8548, "Near Rajwada Chowk, Indore", 14.0, 3.3, "15A socket", 4.8, 28, 0, "00:00", "23:59"),
    _hrow("MVP-HST-IDR-02", "Saket Nagar Villa EV Point", "home", "Neha Patidar", "9826122202", "nehapatidar@okhdfcbank", 22.7289, 75.8965, "Saket Nagar Main, Indore", 16.0, 7.4, "Type2", 4.7, 21, 1, "00:00", "23:59"),
    _hrow("MVP-HST-IDR-03", "Malwa Spice Highway Dhaba", "dhaba", "Kuldeep Singh", "9826122203", "malwadhaba@ybl", 22.7652, 75.9120, "AB Road Dewas Naka, Indore", 21.0, 22.0, "CCS2", 4.6, 19, 2, "00:00", "23:59"),
    # Mumbai Mobile-Stations
    _hrow("MVP-HST-BOM-01", "Andheri West Garage Type2", "home", "Rohan Kulkarni", "9820033301", "rohankev@okicici", 19.1364, 72.8296, "Lokhandwala Back Rd, Andheri West, Mumbai", 18.0, 7.4, "Type2", 4.8, 34, 1, "00:00", "23:59"),
    _hrow("MVP-HST-BOM-02", "Marine Lines Irani Cafe Plug", "restaurant", "Farhan Irani", "9820033302", "iranicafe@okaxis", 18.9438, 72.8235, "Marine Lines East, Mumbai", 21.0, 11.0, "Type2", 4.7, 29, 2, "00:00", "23:59"),
    _hrow("MVP-HST-BOM-03", "Sion Highway Corner Store", "shop", "Dinesh Sawant", "9820033303", "sionstore@ybl", 19.0434, 72.8632, "Sion Circle Service Lane, Mumbai", 15.0, 3.3, "15A socket", 4.5, 16, 0, "00:00", "23:59"),
    # Hyderabad Mobile-Stations
    _hrow("MVP-HST-HYD-01", "Madhapur Irani Chai & Plug", "shop", "Imran Ali", "9849044401", "imranchai@okaxis", 17.4483, 78.3915, "Ayyappa Society Rd, Madhapur, Hyderabad", 14.5, 3.3, "15A socket", 4.7, 26, 0, "00:00", "23:59"),
    _hrow("MVP-HST-HYD-02", "Kondapur Residency Home EV", "home", "Srinivas Rao", "9849044402", "srinivasev@okicici", 17.4622, 78.3568, "Botanical Garden Rd, Kondapur, Hyderabad", 16.5, 7.4, "Type2", 4.8, 24, 1, "00:00", "23:59"),
    _hrow("MVP-HST-HYD-03", "ORR Shamshabad Spice Dhaba", "dhaba", "Venkat Reddy", "9849044403", "orrdhaba@ybl", 17.2512, 78.3991, "Outer Ring Rd Exit 14, Shamshabad, Hyderabad", 22.0, 22.0, "CCS2", 4.6, 18, 2, "00:00", "23:59"),
    # Pune Mobile-Stations
    _hrow("MVP-HST-PNQ-01", "Baner Bungalow EV Point", "home", "Aditi Deshmukh", "9822055501", "aditiev@okicici", 18.5590, 73.7868, "High Street Lane, Baner, Pune", 16.0, 7.4, "Type2", 4.9, 31, 1, "00:00", "23:59"),
    _hrow("MVP-HST-PNQ-02", "FC Road Coffee & Charge", "restaurant", "Sagar Joshi", "9822055502", "fcroadev@okaxis", 18.5229, 73.8416, "Fergusson College Rd, Shivajinagar, Pune", 19.0, 22.0, "Type2", 4.7, 27, 2, "00:00", "23:59"),
    _hrow("MVP-HST-PNQ-03", "Dehu Expressway Highway Dhaba", "dhaba", "Amol Patil", "9822055503", "dehudhaba@ybl", 18.6725, 73.7320, "Mumbai-Pune Expy Entry, Dehu, Pune", 20.0, 22.0, "CCS2", 4.6, 20, 0, "00:00", "23:59"),
    # Chennai Mobile-Stations
    _hrow("MVP-HST-MAA-01", "Adyar Banyan Home Plug", "home", "Karthik Subramanian", "9840066601", "karthikev@okicici", 13.0012, 80.2565, "Gandhi Nagar 2nd Main, Adyar, Chennai", 16.0, 7.4, "Type2", 4.8, 25, 1, "00:00", "23:59"),
    _hrow("MVP-HST-MAA-02", "Mylapore Kaapi & Charge Corner", "shop", "Sundar Rajan", "9840066602", "kaapicharge@okaxis", 13.0339, 80.2682, "Kutchery Road, Mylapore, Chennai", 14.0, 3.3, "15A socket", 4.7, 23, 0, "00:00", "23:59"),
    _hrow("MVP-HST-MAA-03", "ECR Highway Tiffin EV Stop", "restaurant", "Lakshmi Narayanan", "9840066603", "ecrtiffin@ybl", 12.9125, 80.2489, "East Coast Rd, Sholinganallur, Chennai", 19.5, 22.0, "CCS2", 4.6, 17, 2, "00:00", "23:59"),
    # Delhi NCR Mobile-Stations
    _hrow("MVP-HST-DEL-01", "Hauz Khas Enclave Home Plug", "home", "Arjun Malhotra", "9810077701", "arjunev@okicici", 28.5494, 77.2001, "Hauz Khas Enclave, New Delhi", 17.0, 7.4, "Type2", 4.8, 30, 1, "00:00", "23:59"),
    _hrow("MVP-HST-DEL-02", "GT Karnal Highway Dhaba Plug", "dhaba", "Gurpreet Gill", "9810077702", "gtkdhabapower@ybl", 28.7654, 77.1456, "NH44 Alipur Bypass, New Delhi", 20.0, 22.0, "CCS2", 4.6, 19, 2, "00:00", "23:59"),
]


def get_db_path() -> Path:
    if os.environ.get("VOLTROUTE_DB_PATH"):
        return Path(os.environ["VOLTROUTE_DB_PATH"])
    if os.environ.get("VERCEL"):
        return Path("/tmp/voltroute.db")
    return DEFAULT_DB_PATH


def require_host_approval_enabled() -> bool:
    return os.environ.get("REQUIRE_HOST_APPROVAL", "true").strip().lower() != "false"


def normalize_phone_digits(phone: Optional[str]) -> str:
    if not phone:
        return ""
    digits = re.sub(r"\D", "", phone)
    return digits[-10:] if len(digits) > 10 else digits


def get_postgres_dsn() -> Optional[str]:
    """Return Supabase/Postgres DSN when enabled and not overridden by VOLTROUTE_DB_PATH test isolation."""
    if os.environ.get("VOLTROUTE_DB_PATH") and os.environ.get("VOLTROUTE_USE_POSTGRES", "").strip().lower() != "true":
        return None
    dsn = (os.environ.get("DATABASE_URL") or os.environ.get("SUPABASE_DB_URL") or "").strip()
    if not dsn or not dsn.lower().startswith(("postgres://", "postgresql://")):
        return None
    if "supabase." in dsn.lower() and "sslmode=" not in dsn.lower():
        sep = "&" if "?" in dsn else "?"
        dsn = f"{dsn}{sep}sslmode=require"
    return dsn


def is_postgres_active() -> bool:
    return get_postgres_dsn() is not None


class HybridRow(dict):
    """Dict-like row also supporting integer column index lookup (row[0]) like sqlite3.Row."""

    def __init__(self, columns: list[str], values: tuple[Any, ...] | list[Any]):
        super().__init__(zip(columns, values))
        self._values = tuple(values)

    def __getitem__(self, key: Any) -> Any:
        if isinstance(key, int):
            return self._values[key]
        return super().__getitem__(key)


def _hybrid_row_factory(cursor: Any):
    if cursor.description is None:
        return lambda values: values
    cols = [col.name for col in cursor.description]
    return lambda values: HybridRow(cols, values)


def translate_sql_for_postgres(sql: str) -> str:
    """Translate SQLite-style `?` placeholders and `LIKE` to Postgres `%s` and case-insensitive `ILIKE` safely."""
    out: list[str] = []
    i = 0
    n = len(sql)
    in_single = False
    while i < n:
        ch = sql[i]
        if ch == "'":
            out.append(ch)
            if in_single and i + 1 < n and sql[i + 1] == "'":
                out.append("'")
                i += 2
                continue
            in_single = not in_single
            i += 1
            continue
        if in_single:
            out.append(ch)
            i += 1
            continue
        if ch == "?":
            out.append("%s")
            i += 1
            continue
        if (ch == "L" or ch == "l") and sql[i : i + 4].lower() == "like":
            prev_ok = i == 0 or not (sql[i - 1].isalnum() or sql[i - 1] == "_")
            next_ok = i + 4 >= n or not (sql[i + 4].isalnum() or sql[i + 4] == "_")
            if prev_ok and next_ok:
                out.append("ILIKE")
                i += 4
                continue
        out.append(ch)
        i += 1

    translated = "".join(out)
    if re.search(r"\bINSERT\s+OR\s+IGNORE\s+INTO\b", translated, flags=re.IGNORECASE):
        translated = re.sub(r"\bINSERT\s+OR\s+IGNORE\s+INTO\b", "INSERT INTO", translated, flags=re.IGNORECASE)
        if "ON CONFLICT" not in translated.upper():
            translated = translated.rstrip().rstrip(";") + " ON CONFLICT DO NOTHING"
    return translated


class _PgConnProxy:
    """Wraps a psycopg connection so existing sqlite3 `.execute(...)` queries work transparently."""

    def __init__(self, conn: Any):
        self._conn = conn
        self.is_postgres = True

    def execute(self, sql: str, params: Any = None):
        pg_sql = translate_sql_for_postgres(sql)
        if params is None:
            return self._conn.execute(pg_sql)
        return self._conn.execute(pg_sql, tuple(params))

    def executescript(self, sql: str) -> None:
        self._conn.execute(sql)

    def commit(self) -> None:
        self._conn.commit()

    def rollback(self) -> None:
        self._conn.rollback()


def close_pg_pools() -> None:
    with _PG_POOL_LOCK:
        for pool in list(_PG_POOLS.values()):
            try:
                pool.close(timeout=2.0)
            except Exception:
                pass
        _PG_POOLS.clear()


atexit.register(close_pg_pools)


def _get_pg_pool(dsn: str) -> Any:
    if ConnectionPool is None:
        raise RuntimeError("psycopg and psycopg-pool must be installed when DATABASE_URL is configured.")
    with _PG_POOL_LOCK:
        pool = _PG_POOLS.get(dsn)
        if pool is None:
            # prepare_threshold=None avoids prepared statement issues with Supabase PgBouncer Transaction Mode
            pool = ConnectionPool(
                conninfo=dsn,
                min_size=1,
                max_size=5,
                open=True,
                kwargs={
                    "row_factory": _hybrid_row_factory,
                    "prepare_threshold": None,
                    "connect_timeout": 6,
                },
            )
            _PG_POOLS[dsn] = pool
        return pool


@contextmanager
def get_conn():
    pg_dsn = get_postgres_dsn()
    if pg_dsn:
        pool = _get_pg_pool(pg_dsn)
        with pool.connection() as pg_conn:
            proxy = _PgConnProxy(pg_conn)
            try:
                yield proxy
                pg_conn.commit()
            except Exception:
                pg_conn.rollback()
                raise
        return

    db_path = get_db_path()
    db_path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(db_path), timeout=15.0, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    conn.execute("PRAGMA busy_timeout = 15000")
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def acquire_user_write_lock(conn: Any, user_id: str) -> None:
    """Serialize concurrent balance/tick mutations per user on SQLite (BEGIN IMMEDIATE) or Postgres (FOR UPDATE)."""
    if getattr(conn, "is_postgres", False):
        conn.execute("SELECT id FROM users WHERE id = ? FOR UPDATE", (user_id,))
        return
    if not getattr(conn, "in_transaction", False):
        conn.execute("BEGIN IMMEDIATE")


def _existing_columns(conn: Any, table: str) -> set[str]:
    if getattr(conn, "is_postgres", False):
        rows = conn.execute(
            "SELECT column_name AS name FROM information_schema.columns WHERE table_schema = 'public' AND table_name = ?",
            (table,),
        ).fetchall()
        return {r["name"] for r in rows}
    return {r["name"] for r in conn.execute(f"PRAGMA table_info({table})").fetchall()}


def _add_missing_columns(conn: Any, table: str, specs: list[tuple[str, str]]) -> set[str]:
    existing = _existing_columns(conn, table)
    is_pg = getattr(conn, "is_postgres", False)
    added = set()
    for col, ddl in specs:
        if col not in existing:
            col_ddl = re.sub(r"\bREAL\b", "DOUBLE PRECISION", ddl) if is_pg else ddl
            conn.execute(f"ALTER TABLE {table} ADD COLUMN {col} {col_ddl}")
            added.add(col)
    return added


def _migrate_legacy_users_table(conn: sqlite3.Connection) -> None:
    """Safely upgrade legacy users table (PK=driver_token) to unified users schema (PK=id)."""
    cols = _existing_columns(conn, "users")
    if "id" in cols:
        _add_missing_columns(
            conn,
            "users",
            [
                ("driver_token", "TEXT"),
                ("google_sub", "TEXT"),
                ("email", "TEXT"),
                ("picture_url", "TEXT"),
                ("phone_verified", "INTEGER NOT NULL DEFAULT 0"),
                ("role", "TEXT NOT NULL DEFAULT 'driver'"),
                ("last_login", "TEXT"),
                ("last_seen_at", "TEXT"),
                ("is_blocked", "INTEGER NOT NULL DEFAULT 0"),
                ("blocked", "INTEGER NOT NULL DEFAULT 0"),
                ("blocked_reason", "TEXT"),
                ("language", "TEXT NOT NULL DEFAULT 'en'"),
                ("notification_prefs", f"TEXT NOT NULL DEFAULT '{json.dumps(DEFAULT_NOTIFICATION_PREFS)}'"),
                ("is_deleted", "INTEGER NOT NULL DEFAULT 0"),
                ("deleted_at", "TEXT"),
                ("password_hash", "TEXT"),
                ("age_confirmed_18_plus", "INTEGER NOT NULL DEFAULT 0"),
                ("wallet_balance_paise", "INTEGER NOT NULL DEFAULT 0"),
                ("session_due_paise", "INTEGER NOT NULL DEFAULT 0"),
                ("green_credits", "INTEGER NOT NULL DEFAULT 0"),
            ],
        )
        conn.execute("CREATE UNIQUE INDEX IF NOT EXISTS idx_users_google_sub ON users(google_sub)")
        conn.execute("CREATE UNIQUE INDEX IF NOT EXISTS idx_users_driver_token ON users(driver_token)")
        return

    # Legacy table uses driver_token as PRIMARY KEY and lacks id -> preserve all rows cleanly
    conn.execute("PRAGMA foreign_keys = OFF")
    conn.executescript(
        f"""
        CREATE TABLE users_new (
            id TEXT PRIMARY KEY,
            driver_token TEXT UNIQUE,
            google_sub TEXT UNIQUE,
            email TEXT,
            name TEXT NOT NULL,
            picture_url TEXT,
            phone TEXT,
            phone_verified INTEGER NOT NULL DEFAULT 0,
            role TEXT NOT NULL DEFAULT 'driver',
            created_at TEXT NOT NULL,
            last_login TEXT,
            last_seen_at TEXT,
            is_blocked INTEGER NOT NULL DEFAULT 0,
            blocked INTEGER NOT NULL DEFAULT 0,
            blocked_reason TEXT,
            language TEXT NOT NULL DEFAULT 'en',
            notification_prefs TEXT NOT NULL DEFAULT '{json.dumps(DEFAULT_NOTIFICATION_PREFS)}',
            is_deleted INTEGER NOT NULL DEFAULT 0,
            deleted_at TEXT
        );

        INSERT INTO users_new (
            id, driver_token, name, phone, blocked, is_blocked, blocked_reason,
            created_at, last_seen_at, last_login, role
        )
        SELECT
            driver_token, driver_token, name, phone, blocked, blocked, blocked_reason,
            created_at, last_seen_at, last_seen_at, 'driver'
        FROM users;

        DROP TABLE users;
        ALTER TABLE users_new RENAME TO users;
        """
    )
    conn.execute("PRAGMA foreign_keys = ON")


def _run_migrations(conn: Any) -> None:
    if not getattr(conn, "is_postgres", False):
        _migrate_legacy_users_table(conn)
    else:
        _add_missing_columns(
            conn,
            "users",
            [
                ("password_hash", "TEXT"),
                ("blocked_reason", "TEXT"),
                ("is_deleted", "INTEGER NOT NULL DEFAULT 0"),
                ("deleted_at", "TEXT"),
                ("age_confirmed_18_plus", "INTEGER NOT NULL DEFAULT 0"),
                ("wallet_balance_paise", "INTEGER NOT NULL DEFAULT 0"),
                ("session_due_paise", "INTEGER NOT NULL DEFAULT 0"),
                ("green_credits", "INTEGER NOT NULL DEFAULT 0"),
            ],
        )

    _add_missing_columns(
        conn,
        "vehicles",
        [
            ("max_charge_kw", "REAL NOT NULL DEFAULT 0.0"),
        ],
    )

    host_added = _add_missing_columns(
        conn,
        "hosts_stations",
        [
            ("owner_user_id", "TEXT"),
            ("verification_status", "TEXT NOT NULL DEFAULT 'pending'"),
            ("rejection_reason", "TEXT"),
            ("verified_at", "TEXT"),
            ("verified_by", "TEXT"),
            ("info_request_note", "TEXT"),
            ("flagged", "INTEGER NOT NULL DEFAULT 0"),
            ("flag_reason", "TEXT"),
            ("warn_count", "INTEGER NOT NULL DEFAULT 0"),
            ("price_cap", "REAL"),
            ("max_kw", "REAL"),
        ],
    )
    if "verification_status" in host_added:
        conn.execute(
            "UPDATE hosts_stations SET verification_status = 'verified' WHERE verified = 1 AND verification_status = 'pending'"
        )

    _add_missing_columns(
        conn,
        "bookings",
        [
            ("user_id", "TEXT"),
            ("booking_type", "TEXT NOT NULL DEFAULT 'booked'"),
            ("is_rescue", "INTEGER NOT NULL DEFAULT 0"),
            ("is_emergency", "INTEGER NOT NULL DEFAULT 0"),
            ("cancelled_by", "TEXT"),
            ("activation_code", "TEXT"),
        ],
    )

    _add_missing_columns(
        conn,
        "sessions",
        [
            ("user_id", "TEXT"),
            ("platform_fee", "REAL DEFAULT 0.0"),
            ("net_host_amount", "REAL DEFAULT 0.0"),
            ("price_per_kwh_paise", "INTEGER NOT NULL DEFAULT 0"),
            ("charger_kw", "REAL NOT NULL DEFAULT 7.4"),
            ("vehicle_max_kw", "REAL NOT NULL DEFAULT 0.0"),
            ("meter_mode", "TEXT NOT NULL DEFAULT 'simulated'"),
            ("billing_mode", "TEXT NOT NULL DEFAULT 'wallet'"),
            ("kwh_metered", "REAL NOT NULL DEFAULT 0.0"),
            ("target_kwh", "REAL NOT NULL DEFAULT 0.0"),
            ("reserved_paise", "INTEGER NOT NULL DEFAULT 0"),
            ("billed_paise", "INTEGER NOT NULL DEFAULT 0"),
            ("stop_reason", "TEXT"),
            ("warning", "TEXT"),
            ("auto_stop_pending", "INTEGER NOT NULL DEFAULT 0"),
            ("green_credits_awarded", "INTEGER NOT NULL DEFAULT 0"),
            ("co2_saved_kg", "REAL NOT NULL DEFAULT 0.0"),
            ("last_tick_at", "TEXT"),
            ("last_tick_seq", "INTEGER NOT NULL DEFAULT 0"),
            ("last_tick_id", "TEXT"),
            ("window_end_at", "TEXT"),
            ("settled_at", "TEXT"),
        ],
    )

    _add_missing_columns(
        conn,
        "ratings",
        [
            ("user_id", "TEXT"),
        ],
    )


def hash_password(password: str) -> str:
    return bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")


def verify_password(password: str, password_hash: str) -> bool:
    try:
        return bcrypt.checkpw(password.encode("utf-8"), password_hash.encode("utf-8"))
    except Exception:
        return False


def bootstrap_initial_admin(conn: sqlite3.Connection) -> bool:
    """Create initial super_admin from ADMIN_EMAIL / ADMIN_PASSWORD only if admins table is empty."""
    count = conn.execute("SELECT COUNT(*) FROM admins").fetchone()[0]
    if count > 0:
        return False
    email = os.environ.get("ADMIN_EMAIL", "").strip().lower()
    password = os.environ.get("ADMIN_PASSWORD", "")
    if not email or not password:
        return False
    name = os.environ.get("ADMIN_NAME", "VoltRoute Admin").strip() or "VoltRoute Admin"
    now = datetime.now(timezone.utc).isoformat()
    conn.execute(
        """
        INSERT INTO admins (admin_id, email, name, password_hash, role, created_at)
        VALUES (?, ?, ?, ?, 'super_admin', ?)
        """,
        (f"ADM-{uuid.uuid4().hex[:8].upper()}", email, name, hash_password(password), now),
    )
    return True


def get_app_settings(conn: sqlite3.Connection) -> dict[str, Any]:
    rows = conn.execute("SELECT key, value_json FROM settings").fetchall()
    parsed = {}
    for r in rows:
        try:
            parsed[r["key"]] = json.loads(r["value_json"])
        except Exception:
            parsed[r["key"]] = r["value_json"]

    out = {
        "platform_fee_percent": float(parsed.get("platform_fee_percent", DEFAULT_APP_SETTINGS["platform_fee_percent"])),
        "max_home_kw": float(parsed.get("max_home_kw", DEFAULT_APP_SETTINGS["max_home_kw"])),
        "request_expiry_minutes": float(parsed.get("request_expiry_minutes", DEFAULT_APP_SETTINGS["request_expiry_minutes"])),
        "emergency_battery_threshold": float(
            parsed.get("emergency_battery_threshold", DEFAULT_APP_SETTINGS["emergency_battery_threshold"])
        ),
        "meter_mode": str(
            parsed.get("meter_mode")
            or os.environ.get("METER_MODE", "simulated").strip().lower()
            or "simulated"
        ),
        "billing_tick_seconds": int(parsed.get("billing_tick_seconds", DEFAULT_APP_SETTINGS["billing_tick_seconds"])),
        "min_start_balance_paise": int(
            parsed.get("min_start_balance_paise", DEFAULT_APP_SETTINGS["min_start_balance_paise"])
        ),
        "preauth_hold_paise": int(parsed.get("preauth_hold_paise", DEFAULT_APP_SETTINGS["preauth_hold_paise"])),
        "low_balance_warning_minutes": float(
            parsed.get("low_balance_warning_minutes", DEFAULT_APP_SETTINGS["low_balance_warning_minutes"])
        ),
        "show_platform_fee_to_driver": bool(
            parsed.get("show_platform_fee_to_driver", DEFAULT_APP_SETTINGS["show_platform_fee_to_driver"])
        ),
        "score_weights": {
            **DEFAULT_APP_SETTINGS["score_weights"],
            **(parsed.get("score_weights") if isinstance(parsed.get("score_weights"), dict) else {}),
        },
    }
    return out


def update_app_settings(conn: sqlite3.Connection, patch: dict[str, Any], updated_by: str) -> dict[str, Any]:
    now = datetime.now(timezone.utc).isoformat()
    current = get_app_settings(conn)
    for k in (
        "platform_fee_percent",
        "max_home_kw",
        "request_expiry_minutes",
        "emergency_battery_threshold",
        "low_balance_warning_minutes",
    ):
        if k in patch and patch[k] is not None:
            val = float(patch[k])
            conn.execute(
                """
                INSERT INTO settings (key, value_json, updated_at, updated_by)
                VALUES (?, ?, ?, ?)
                ON CONFLICT(key) DO UPDATE SET value_json = excluded.value_json, updated_at = excluded.updated_at, updated_by = excluded.updated_by
                """,
                (k, json.dumps(val), now, updated_by),
            )
    for k in ("billing_tick_seconds", "min_start_balance_paise", "preauth_hold_paise"):
        if k in patch and patch[k] is not None:
            val = int(patch[k])
            conn.execute(
                """
                INSERT INTO settings (key, value_json, updated_at, updated_by)
                VALUES (?, ?, ?, ?)
                ON CONFLICT(key) DO UPDATE SET value_json = excluded.value_json, updated_at = excluded.updated_at, updated_by = excluded.updated_by
                """,
                (k, json.dumps(val), now, updated_by),
            )
    if "meter_mode" in patch and patch["meter_mode"] in ("simulated", "manual", "ocpp"):
        conn.execute(
            """
            INSERT INTO settings (key, value_json, updated_at, updated_by)
            VALUES ('meter_mode', ?, ?, ?)
            ON CONFLICT(key) DO UPDATE SET value_json = excluded.value_json, updated_at = excluded.updated_at, updated_by = excluded.updated_by
            """,
            (json.dumps(patch["meter_mode"]), now, updated_by),
        )
    if "show_platform_fee_to_driver" in patch and patch["show_platform_fee_to_driver"] is not None:
        conn.execute(
            """
            INSERT INTO settings (key, value_json, updated_at, updated_by)
            VALUES ('show_platform_fee_to_driver', ?, ?, ?)
            ON CONFLICT(key) DO UPDATE SET value_json = excluded.value_json, updated_at = excluded.updated_at, updated_by = excluded.updated_by
            """,
            (json.dumps(bool(patch["show_platform_fee_to_driver"])), now, updated_by),
        )
    if "score_weights" in patch and isinstance(patch["score_weights"], dict):
        merged_weights = {**current["score_weights"], **{k: float(v) for k, v in patch["score_weights"].items() if v is not None}}
        conn.execute(
            """
            INSERT INTO settings (key, value_json, updated_at, updated_by)
            VALUES ('score_weights', ?, ?, ?)
            ON CONFLICT(key) DO UPDATE SET value_json = excluded.value_json, updated_at = excluded.updated_at, updated_by = excluded.updated_by
            """,
            (json.dumps(merged_weights), now, updated_by),
        )
    return get_app_settings(conn)


def record_audit_log(
    conn: sqlite3.Connection,
    admin_id: str,
    admin_email: str,
    action: str,
    target_type: str,
    target_id: str,
    before_obj: Optional[Any] = None,
    after_obj: Optional[Any] = None,
) -> str:
    log_id = f"AUD-{uuid.uuid4().hex[:10].upper()}"
    now = datetime.now(timezone.utc).isoformat()
    conn.execute(
        """
        INSERT INTO audit_logs (
            log_id, admin_id, admin_email, action, target_type, target_id, before_json, after_json, created_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            log_id,
            admin_id,
            admin_email,
            action,
            target_type,
            target_id,
            json.dumps(before_obj, default=str) if before_obj is not None else None,
            json.dumps(after_obj, default=str) if after_obj is not None else None,
            now,
        ),
    )
    return log_id


def claim_legacy_records_for_verified_phone(conn: sqlite3.Connection, user_row: dict) -> dict[str, int]:
    """Allow an authenticated user with a verified phone to claim unclaimed legacy hosts/bookings."""
    if not user_row.get("phone_verified") or not user_row.get("phone"):
        return {"hosts_claimed": 0, "bookings_claimed": 0}
    target_digits = normalize_phone_digits(user_row["phone"])
    if len(target_digits) < 10:
        return {"hosts_claimed": 0, "bookings_claimed": 0}

    uid = user_row["id"]
    hosts_claimed = 0
    for h in conn.execute("SELECT station_id, host_phone FROM hosts_stations WHERE owner_user_id IS NULL").fetchall():
        if normalize_phone_digits(h["host_phone"]) == target_digits:
            conn.execute("UPDATE hosts_stations SET owner_user_id = ? WHERE station_id = ?", (uid, h["station_id"]))
            hosts_claimed += 1

    bookings_claimed = 0
    for b in conn.execute("SELECT booking_id, phone FROM bookings WHERE user_id IS NULL").fetchall():
        if normalize_phone_digits(b["phone"]) == target_digits:
            conn.execute("UPDATE bookings SET user_id = ? WHERE booking_id = ?", (uid, b["booking_id"]))
            conn.execute("UPDATE sessions SET user_id = ? WHERE booking_id = ? AND user_id IS NULL", (uid, b["booking_id"]))
            bookings_claimed += 1

    if hosts_claimed > 0:
        cur_role = user_row.get("role") or "driver"
        if cur_role == "driver":
            conn.execute("UPDATE users SET role = 'both' WHERE id = ?", (uid,))

    return {"hosts_claimed": hosts_claimed, "bookings_claimed": bookings_claimed}


def init_db(seed_demos: bool = True) -> None:
    """Create tables (Supabase Postgres or SQLite), run additive migrations, bootstrap admin & settings, and optionally seed demo data."""
    should_seed = seed_demos and os.environ.get("DEMO_SEED", "true").strip().lower() == "true"

    with get_conn() as conn:
        if getattr(conn, "is_postgres", False):
            # Fast-path for serverless cold starts: verify schema, settings, admin, and MVP seed
            # in ONE SQL round-trip instead of re-running ~60 DDL/seed queries per cold lambda.
            _PG_SCHEMA_MARKER = "pg_schema_v4_ready"
            fast = None
            try:
                fast = conn._conn.execute(
                    """
                    SELECT
                      (SELECT COUNT(*) FROM public.settings WHERE key = %s) AS schema_ok,
                      (SELECT COUNT(*) FROM public.settings WHERE key = 'india_mvp_seeded_v1') AS mvp_ok,
                      (SELECT COUNT(*) FROM public.admins) AS admin_cnt,
                      (SELECT COUNT(*) FROM public.public_stations) AS pub_cnt
                    """,
                    (_PG_SCHEMA_MARKER,),
                ).fetchone()
            except Exception:
                fast = None
                conn._conn.rollback()

            if (
                fast is not None
                and fast["schema_ok"] == 1
                and fast["pub_cnt"] > 0
                and (not should_seed or fast["mvp_ok"] == 1)
            ):
                if fast["admin_cnt"] == 0:
                    bootstrap_initial_admin(conn)
                return

            # Serialize concurrent serverless/multi-worker schema init & seeding cleanly
            conn._conn.execute("SELECT pg_advisory_xact_lock(78246109)")
            raw_sql = SUPABASE_SCHEMA_PATH.read_text(encoding="utf-8")
            clean_lines = [ln for ln in raw_sql.splitlines() if not ln.lstrip().startswith("--")]
            schema_sql = "\n".join(clean_lines)
            for stmt in [s.strip() for s in schema_sql.split(";") if s.strip()]:
                if stmt.upper().startswith("REVOKE "):
                    conn.execute("SAVEPOINT sp_revoke")
                    try:
                        conn._conn.execute(stmt)
                        conn.execute("RELEASE SAVEPOINT sp_revoke")
                    except Exception:
                        conn.execute("ROLLBACK TO SAVEPOINT sp_revoke")
                else:
                    conn._conn.execute(stmt)
            _add_missing_columns(
                conn,
                "users",
                [
                    ("password_hash", "TEXT"),
                    ("blocked_reason", "TEXT"),
                    ("is_deleted", "INTEGER NOT NULL DEFAULT 0"),
                    ("deleted_at", "TEXT"),
                    ("age_confirmed_18_plus", "INTEGER NOT NULL DEFAULT 0"),
                    ("wallet_balance_paise", "INTEGER NOT NULL DEFAULT 0"),
                    ("session_due_paise", "INTEGER NOT NULL DEFAULT 0"),
                    ("green_credits", "INTEGER NOT NULL DEFAULT 0"),
                ],
            )
        else:
            conn.executescript(
                f"""
            CREATE TABLE IF NOT EXISTS public_stations (
                station_id TEXT PRIMARY KEY,
                name TEXT NOT NULL,
                lat REAL NOT NULL,
                lng REAL NOT NULL,
                total_slots INTEGER NOT NULL DEFAULT 4,
                available_slots INTEGER NOT NULL DEFAULT 2,
                fast_charger_count INTEGER NOT NULL DEFAULT 1,
                charging_rate REAL NOT NULL DEFAULT 50.0,
                charger_kw REAL NOT NULL DEFAULT 50.0,
                connector_type TEXT NOT NULL DEFAULT 'CCS2',
                pricing TEXT NOT NULL DEFAULT 'off-peak',
                price_per_kwh REAL NOT NULL DEFAULT 18.0,
                rating REAL NOT NULL DEFAULT 4.4,
                rating_count INTEGER NOT NULL DEFAULT 20,
                image TEXT,
                address TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'active',
                open_from TEXT NOT NULL DEFAULT '00:00',
                open_to TEXT NOT NULL DEFAULT '23:59',
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS hosts_stations (
                station_id TEXT PRIMARY KEY,
                owner_user_id TEXT,
                name TEXT NOT NULL,
                host_category TEXT NOT NULL,
                host_name TEXT NOT NULL,
                host_phone TEXT NOT NULL,
                host_upi_id TEXT NOT NULL,
                lat REAL NOT NULL,
                lng REAL NOT NULL,
                address TEXT NOT NULL,
                price_per_kwh REAL NOT NULL DEFAULT 18.0,
                open_from TEXT NOT NULL DEFAULT '07:00',
                open_to TEXT NOT NULL DEFAULT '22:00',
                host_status TEXT NOT NULL DEFAULT 'available',
                charger_kw REAL NOT NULL,
                connector_type TEXT NOT NULL,
                verified INTEGER NOT NULL DEFAULT 0,
                verification_status TEXT NOT NULL DEFAULT 'pending',
                rejection_reason TEXT,
                verified_at TEXT,
                verified_by TEXT,
                info_request_note TEXT,
                flagged INTEGER NOT NULL DEFAULT 0,
                flag_reason TEXT,
                warn_count INTEGER NOT NULL DEFAULT 0,
                price_cap REAL,
                max_kw REAL,
                rating REAL NOT NULL DEFAULT 4.5,
                rating_count INTEGER NOT NULL DEFAULT 0,
                photo_url TEXT,
                safety_earthing INTEGER NOT NULL DEFAULT 1,
                safety_evse INTEGER NOT NULL DEFAULT 1,
                safety_mcb INTEGER NOT NULL DEFAULT 1,
                terms_accepted INTEGER NOT NULL DEFAULT 1,
                host_token TEXT NOT NULL,
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS users (
                id TEXT PRIMARY KEY,
                driver_token TEXT UNIQUE,
                google_sub TEXT UNIQUE,
                email TEXT,
                password_hash TEXT,
                name TEXT NOT NULL,
                picture_url TEXT,
                phone TEXT,
                phone_verified INTEGER NOT NULL DEFAULT 0,
                role TEXT NOT NULL DEFAULT 'driver',
                created_at TEXT NOT NULL,
                last_login TEXT,
                last_seen_at TEXT,
                is_blocked INTEGER NOT NULL DEFAULT 0,
                blocked INTEGER NOT NULL DEFAULT 0,
                blocked_reason TEXT,
                language TEXT NOT NULL DEFAULT 'en',
                notification_prefs TEXT NOT NULL DEFAULT '{json.dumps(DEFAULT_NOTIFICATION_PREFS)}',
                is_deleted INTEGER NOT NULL DEFAULT 0,
                deleted_at TEXT,
                age_confirmed_18_plus INTEGER NOT NULL DEFAULT 0,
                wallet_balance_paise INTEGER NOT NULL DEFAULT 0,
                session_due_paise INTEGER NOT NULL DEFAULT 0,
                green_credits INTEGER NOT NULL DEFAULT 0
            );

            CREATE TABLE IF NOT EXISTS vehicles (
                id TEXT PRIMARY KEY,
                user_id TEXT NOT NULL,
                model TEXT NOT NULL,
                range_km REAL NOT NULL,
                battery_kwh REAL NOT NULL,
                connector_type TEXT NOT NULL DEFAULT 'CCS2',
                plate_number TEXT,
                max_charge_kw REAL NOT NULL DEFAULT 0.0,
                is_default INTEGER NOT NULL DEFAULT 0,
                created_at TEXT NOT NULL,
                FOREIGN KEY (user_id) REFERENCES users(id)
            );

            CREATE TABLE IF NOT EXISTS bookings (
                booking_id TEXT PRIMARY KEY,
                station_id TEXT NOT NULL,
                station_name TEXT NOT NULL,
                station_type TEXT NOT NULL DEFAULT 'public',
                user_id TEXT,
                driver_token TEXT NOT NULL,
                name TEXT NOT NULL,
                phone TEXT NOT NULL,
                slot_number INTEGER NOT NULL,
                start_time TEXT NOT NULL,
                end_time TEXT NOT NULL,
                status TEXT NOT NULL,
                booking_type TEXT NOT NULL DEFAULT 'booked',
                is_rescue INTEGER NOT NULL DEFAULT 0,
                is_emergency INTEGER NOT NULL DEFAULT 0,
                cancelled_by TEXT,
                created_at TEXT NOT NULL,
                expected_arrival TEXT NOT NULL,
                required_charge REAL NOT NULL DEFAULT 30.0,
                battery_level REAL NOT NULL DEFAULT 50.0,
                responded_at TEXT
            );

            CREATE TABLE IF NOT EXISTS sessions (
                session_id TEXT PRIMARY KEY,
                booking_id TEXT NOT NULL UNIQUE,
                station_id TEXT NOT NULL,
                user_id TEXT,
                driver_token TEXT NOT NULL,
                price_per_kwh REAL NOT NULL,
                status TEXT NOT NULL DEFAULT 'READY',
                kwh_delivered REAL DEFAULT 0.0,
                amount REAL DEFAULT 0.0,
                platform_fee REAL DEFAULT 0.0,
                net_host_amount REAL DEFAULT 0.0,
                payment_status TEXT NOT NULL DEFAULT 'UNPAID',
                started_at TEXT,
                completed_at TEXT,
                created_at TEXT NOT NULL,
                FOREIGN KEY (booking_id) REFERENCES bookings(booking_id)
            );

            CREATE TABLE IF NOT EXISTS ratings (
                rating_id TEXT PRIMARY KEY,
                station_id TEXT NOT NULL,
                booking_id TEXT,
                user_id TEXT,
                driver_token TEXT NOT NULL,
                rating INTEGER NOT NULL,
                comment TEXT,
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS reports (
                report_id TEXT PRIMARY KEY,
                station_id TEXT NOT NULL,
                booking_id TEXT,
                user_id TEXT,
                driver_token TEXT,
                reporter_name TEXT,
                reason TEXT NOT NULL,
                details TEXT,
                status TEXT NOT NULL DEFAULT 'open',
                admin_note TEXT,
                created_at TEXT NOT NULL,
                resolved_at TEXT,
                resolved_by TEXT
            );

            CREATE TABLE IF NOT EXISTS admins (
                admin_id TEXT PRIMARY KEY,
                email TEXT NOT NULL UNIQUE,
                name TEXT NOT NULL,
                password_hash TEXT NOT NULL,
                role TEXT NOT NULL,
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS audit_logs (
                log_id TEXT PRIMARY KEY,
                admin_id TEXT NOT NULL,
                admin_email TEXT NOT NULL,
                action TEXT NOT NULL,
                target_type TEXT NOT NULL,
                target_id TEXT NOT NULL,
                before_json TEXT,
                after_json TEXT,
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS settings (
                key TEXT PRIMARY KEY,
                value_json TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                updated_by TEXT
            );

            CREATE TABLE IF NOT EXISTS recommendation_events (
                event_id TEXT PRIMARY KEY,
                emergency_mode INTEGER NOT NULL DEFAULT 0,
                remaining_range_km REAL NOT NULL DEFAULT 0.0,
                best_station_id TEXT,
                is_rescue INTEGER NOT NULL DEFAULT 0,
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS user_consents (
                consent_id TEXT PRIMARY KEY,
                user_id TEXT NOT NULL,
                purpose TEXT NOT NULL,
                version TEXT NOT NULL,
                granted INTEGER NOT NULL DEFAULT 1,
                consent_text TEXT,
                ip_address TEXT,
                created_at TEXT NOT NULL,
                withdrawn_at TEXT
            );

            CREATE TABLE IF NOT EXISTS grievances (
                grievance_id TEXT PRIMARY KEY,
                user_id TEXT,
                name TEXT NOT NULL,
                email TEXT NOT NULL,
                category TEXT NOT NULL,
                subject TEXT NOT NULL,
                message TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'open',
                officer_note TEXT,
                created_at TEXT NOT NULL,
                resolved_at TEXT
            );

            CREATE TABLE IF NOT EXISTS host_photos (
                photo_id TEXT PRIMARY KEY,
                filename TEXT NOT NULL UNIQUE,
                owner_user_id TEXT NOT NULL,
                station_id TEXT,
                mime_type TEXT NOT NULL,
                size_bytes INTEGER NOT NULL,
                content_b64 TEXT NOT NULL,
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS wallet_holds (
                hold_id TEXT PRIMARY KEY,
                session_id TEXT NOT NULL UNIQUE,
                user_id TEXT NOT NULL,
                initial_paise INTEGER NOT NULL DEFAULT 0,
                amount_paise INTEGER NOT NULL DEFAULT 0,
                status TEXT NOT NULL DEFAULT 'ACTIVE',
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                released_at TEXT
            );

            CREATE TABLE IF NOT EXISTS wallet_transactions (
                tx_id TEXT PRIMARY KEY,
                user_id TEXT NOT NULL,
                tx_type TEXT NOT NULL,
                direction TEXT NOT NULL DEFAULT 'debit',
                amount_paise INTEGER NOT NULL DEFAULT 0,
                balance_after_paise INTEGER NOT NULL DEFAULT 0,
                session_id TEXT,
                station_id TEXT,
                station_name TEXT,
                description TEXT NOT NULL,
                metadata_json TEXT,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS session_ledger (
                ledger_id TEXT PRIMARY KEY,
                session_id TEXT NOT NULL,
                minute_bucket INTEGER NOT NULL,
                kwh_delta REAL NOT NULL DEFAULT 0.0,
                amount_paise INTEGER NOT NULL DEFAULT 0,
                tick_count INTEGER NOT NULL DEFAULT 1,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                UNIQUE (session_id, minute_bucket)
            );
            """
            )

        _run_migrations(conn)

        now = datetime.now(timezone.utc).isoformat()
        for k, v in DEFAULT_APP_SETTINGS.items():
            if k == "meter_mode":
                continue
            conn.execute(
                """
                INSERT INTO settings (key, value_json, updated_at, updated_by)
                VALUES (?, ?, ?, 'system')
                ON CONFLICT(key) DO NOTHING
                """,
                (k, json.dumps(v), now),
            )

        if should_seed:
            pub_count = conn.execute("SELECT COUNT(*) FROM public_stations").fetchone()[0]
            pub_seeded = conn.execute("SELECT 1 FROM settings WHERE key = 'public_seeded'").fetchone()
            if pub_count == 0 and pub_seeded is None:
                for p in build_seed_public_stations():
                    conn.execute(
                        """
                        INSERT INTO public_stations (
                            station_id, name, lat, lng, total_slots, available_slots,
                            fast_charger_count, charging_rate, charger_kw, connector_type,
                            pricing, price_per_kwh, rating, rating_count, image, address,
                            status, open_from, open_to, created_at
                        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                        """,
                        (
                            p["station_id"], p["name"], p["lat"], p["lng"], p["total_slots"],
                            p["available_slots"], p["fast_charger_count"], p["charging_rate"],
                            p["charger_kw"], p["connector_type"], p["pricing"], p["price_per_kwh"],
                            p["rating"], p["rating_count"], p["image"], p["address"],
                            p["status"], p["open_from"], p["open_to"], now,
                        ),
                    )
                conn.execute(
                    """
                    INSERT INTO settings (key, value_json, updated_at, updated_by)
                    VALUES ('public_seeded', '1', ?, 'system')
                    ON CONFLICT(key) DO NOTHING
                    """,
                    (now,),
                )

            host_count = conn.execute("SELECT COUNT(*) FROM hosts_stations").fetchone()[0]
            hosts_seeded = conn.execute("SELECT 1 FROM settings WHERE key = 'hosts_seeded'").fetchone()
            if host_count == 0 and hosts_seeded is None:
                for s in DEMO_HOST_STATIONS:
                    conn.execute(
                        """
                        INSERT INTO hosts_stations (
                            station_id, name, host_category, host_name, host_phone, host_upi_id,
                            lat, lng, address, price_per_kwh, open_from, open_to, host_status,
                            charger_kw, connector_type, verified, verification_status,
                            rating, rating_count, photo_url,
                            safety_earthing, safety_evse, safety_mcb, terms_accepted,
                            host_token, created_at
                        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                        """,
                        (
                            s["station_id"], s["name"], s["host_category"], s["host_name"],
                            s["host_phone"], s["host_upi_id"], s["lat"], s["lng"],
                            s["address"], s["price_per_kwh"], s["open_from"], s["open_to"],
                            s["host_status"], s["charger_kw"], s["connector_type"],
                            s["verified"], s["verification_status"],
                            s["rating"], s["rating_count"], s["photo_url"],
                            s["safety_earthing"], s["safety_evse"], s["safety_mcb"],
                            s["terms_accepted"], s["host_token"], now,
                        ),
                    )
                conn.execute(
                    """
                    INSERT INTO settings (key, value_json, updated_at, updated_by)
                    VALUES ('hosts_seeded', '1', ?, 'system')
                    ON CONFLICT(key) DO NOTHING
                    """,
                    (now,),
                )

            india_seeded = conn.execute("SELECT 1 FROM settings WHERE key = 'india_mvp_seeded_v1'").fetchone()
            if india_seeded is None:
                for p in INDIA_MVP_PUBLIC_STATIONS:
                    conn.execute(
                        """
                        INSERT INTO public_stations (
                            station_id, name, lat, lng, total_slots, available_slots,
                            fast_charger_count, charging_rate, charger_kw, connector_type,
                            pricing, price_per_kwh, rating, rating_count, image, address,
                            status, open_from, open_to, created_at
                        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                        ON CONFLICT(station_id) DO NOTHING
                        """,
                        (
                            p["station_id"], p["name"], p["lat"], p["lng"], p["total_slots"],
                            p["available_slots"], p["fast_charger_count"], p["charging_rate"],
                            p["charger_kw"], p["connector_type"], p["pricing"], p["price_per_kwh"],
                            p["rating"], p["rating_count"], p["image"], p["address"],
                            p["status"], p["open_from"], p["open_to"], now,
                        ),
                    )
                for s in INDIA_MVP_HOST_STATIONS:
                    conn.execute(
                        """
                        INSERT INTO hosts_stations (
                            station_id, name, host_category, host_name, host_phone, host_upi_id,
                            lat, lng, address, price_per_kwh, open_from, open_to, host_status,
                            charger_kw, connector_type, verified, verification_status,
                            rating, rating_count, photo_url,
                            safety_earthing, safety_evse, safety_mcb, terms_accepted,
                            host_token, created_at
                        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                        ON CONFLICT(station_id) DO NOTHING
                        """,
                        (
                            s["station_id"], s["name"], s["host_category"], s["host_name"],
                            s["host_phone"], s["host_upi_id"], s["lat"], s["lng"],
                            s["address"], s["price_per_kwh"], s["open_from"], s["open_to"],
                            s["host_status"], s["charger_kw"], s["connector_type"],
                            s["verified"], s["verification_status"],
                            s["rating"], s["rating_count"], s["photo_url"],
                            s["safety_earthing"], s["safety_evse"], s["safety_mcb"],
                            s["terms_accepted"], s["host_token"], now,
                        ),
                    )
                conn.execute(
                    """
                    INSERT INTO settings (key, value_json, updated_at, updated_by)
                    VALUES ('india_mvp_seeded_v1', '1', ?, 'system')
                    ON CONFLICT(key) DO NOTHING
                    """,
                    (now,),
                )

        if getattr(conn, "is_postgres", False):
            conn.execute(
                """
                INSERT INTO settings (key, value_json, updated_at, updated_by)
                VALUES ('pg_schema_v4_ready', '1', ?, 'system')
                ON CONFLICT(key) DO NOTHING
                """,
                (now,),
            )

        bootstrap_initial_admin(conn)


def generate_token() -> str:
    return uuid.uuid4().hex
