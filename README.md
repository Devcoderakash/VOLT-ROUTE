# VoltRoute — Smart EV Charging Decision Engine ⚡

[![Live Web App](https://img.shields.io/badge/Vercel%20Live-volt--route.vercel.app-059669?style=for-the-badge&logo=vercel)](https://volt-route.vercel.app)
[![Backend API](https://img.shields.io/badge/Render%20API-volt--route.onrender.com-46E3B7?style=for-the-badge&logo=render)](https://volt-route.onrender.com/docs)
[![Android APK](https://img.shields.io/badge/Download%20APK-Android%20arm64%20%7C%20v7-1c1917?style=for-the-badge&logo=android)](https://volt-route.vercel.app/downloads/voltroute-app.apk)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue?style=for-the-badge)](LICENSE)

[![CI](https://img.shields.io/badge/CI-pytest%20%7C%20React%20Build%20%7C%20Flutter%20Test-059669?style=flat-square)](.github/workflows/ci.yml)
[![FastAPI](https://img.shields.io/badge/Backend-FastAPI%20%7C%20Python%203.14-009688?style=flat-square&logo=fastapi)](https://fastapi.tiangolo.com)
[![React 19](https://img.shields.io/badge/Frontend-React%2019%20%7C%20Tailwind%20CSS-38bdf8?style=flat-square&logo=react)](https://react.dev)
[![Flutter](https://img.shields.io/badge/Mobile-Flutter%20Material%203-02569B?style=flat-square&logo=flutter)](https://flutter.dev)
[![Supabase](https://img.shields.io/badge/Database-Supabase%20Postgres%20%2B%20SQLite-3ECF8E?style=flat-square&logo=supabase)](https://supabase.com)
[![OpenStreetMap](https://img.shields.io/badge/Maps-OpenStreetMap%20%2B%20Leaflet-7EBC6F?style=flat-square&logo=openstreetmap)](https://www.openstreetmap.org)

> **Live Web Application (Vercel):** [https://volt-route.vercel.app](https://volt-route.vercel.app)  
> **Live API & Interactive Docs (Render):** [https://volt-route.onrender.com/docs](https://volt-route.onrender.com/docs)  
> **Direct Android APK Downloads:** [ARM64 APK (`voltroute-app.apk`)](https://volt-route.vercel.app/downloads/voltroute-app.apk) · [ARMv7 APK (`voltroute-armv7.apk`)](https://volt-route.vercel.app/downloads/voltroute-armv7.apk)

VoltRoute is a full-stack EV charging navigation, slot allocation, and peer-to-peer Mobile-Station platform built for India. It combines real-world range calculation, live OpenStreetMap EV station discovery, Pan-India MVP public hubs, peer-to-peer home/shop/dhaba chargers with UPI settlement, AI-backed recommendation explanations (Groq / Llama 3.3), a dedicated Android driver app, and a role-based Admin Control Center.

---

## Table of Contents

1. [Core Capabilities](#1-core-capabilities)
2. [Architecture & Live Deployment](#2-architecture--live-deployment)
3. [Technology Stack](#3-technology-stack)
4. [Repository Structure](#4-repository-structure)
5. [Local Setup & Environment Variables](#5-local-setup--environment-variables)
6. [API Reference](#6-api-reference)
7. [Decision Engine & Scoring Formula](#7-decision-engine--scoring-formula)
8. [Flutter Android Driver App](#8-flutter-android-driver-app)
9. [Admin Panel & Moderation](#9-admin-panel--moderation)
10. [Security & DPDP Privacy](#10-security--dpdp-privacy)
11. [Testing & Verification](#11-testing--verification)
12. [Contributing & License](#12-contributing--license)

---

## 1. Core Capabilities

- **Pan-India Station Discovery + Real Live Chargers**:
  - Merges real-world EV charging stations queried live via **OpenStreetMap Nominatim + Overpass (`osm_live`)** — or **Google Places API (New)** (`google_places`) when `GOOGLE_MAPS_API_KEY` is configured — with Pan-India MVP public charging hubs (`public_stations`) and peer-to-peer Mobile-Stations (`hosts_stations`) across **Bengaluru, Bhopal, Indore, Mumbai, Hyderabad, Pune, Chennai, and Delhi NCR**.
  - Interactive **OpenStreetMap + Leaflet** maps on Web (`StationMap.js`) and `flutter_map` on Android (with OSM backup mirror fallback) requiring zero paid map tile keys.
  - City & area geocoding via `GET /api/geocode` (Nominatim + Komoot Photon + Indian city fallback).
- **Dynamic Range & Last-Resort Rescue Mode**:
  - Computes real remaining range `(SoC / 100) × rated_range_km` across Indian & global EV presets (Tata Nexon EV Max, Tiago EV, Mahindra XUV400, Hyundai Kona, MG ZS EV, Kia EV6, BYD Atto 3, Ather 450X, Ola S1 Pro, BMW i4, or custom specs).
  - **Last-Resort Rescue**: When zero public stations lie within remaining range, automatically promotes reachable P2P host chargers (`"last_resort_rescue": true`).
  - **Emergency Mode (`SoC < 15%`)**: Switches routing priority to the nearest reachable DC fast charger (or nearest rescue host with slow-charge time estimates).
- **Be a Mobile-Station (P2P Host Charging + UPI Pay)**:
  - Homeowners, shops, restaurants, and highway dhabas register chargers on `/host` with electrical safety checks (earthing, MCB, EVSE/15A limit notice), IST open hours (`Asia/Kolkata`), charger kW, connector type (`CCS2`, `Type2`, `Bharat AC-001`, `15A socket`), and private UPI ID.
  - Drivers request slots with a 2-minute host accept/decline countdown (with auto-expiry), see masked host phones until acceptance, charge, pay via `upi://pay` deep link, and leave 1–5 star ratings.
- **Google Sign-In, Email Auth & User Profile**:
  - Server-verified Google OAuth ID tokens (`google-auth`, matched strictly by `google_sub`), email/password registration & login (`bcrypt` + JWT), saved EV garage, personal booking/payment history, estimated CO₂ saved (`kWh × 0.7 kg/kWh`), and Play Store/GDPR-compliant account anonymization (`DELETE /api/profile`).
- **Live Wallet Billing & 6-Digit Activation Engine (Demo Mode)**:
  - Integer-paise wallet (`/wallet`) under `WALLET_MODE=simulated` (`Simulated Wallet Mode — demo funds`), pre-auth holds (`min(available, 20000)` paise), and 6-digit `activation_code` session start (`/session`).
  - Pluggable `MeterProvider` (`METER_MODE=simulated | manual | ocpp`, with `ocpp` returning `501` TODO until hardware telemetry is attached). Server computes `min(charger_kw, vehicle_max_kw) × elapsed_hours`, displays `"Estimated (demo metering)"`, runs idempotent background + lazy catch-up ticks (`billing_tick_seconds`), warns on low balance (`< 3 min`), allows mid-session top-ups, and auto-stops cleanly (`wallet_exhausted`) without negative balances.
  - Idempotent settlement releases unused holds, updates shortfall (`session_due_paise`) if final adjustments exceed balance, credits host simulated earnings (`host_payout`), and awards `10` green credits/kWh + estimated CO₂ (`kWh × 0.7 kg/kWh`).
- **AI Decision Rationale + Analytics**:
  - Uses Groq (`llama-3.3-70b-versatile`) with a clean heuristic fallback when `GROQ_API_KEY` is unset, plus fleet demand analytics parsed from `ev_charging_patterns.csv`.
- **Responsive Across Mobile, Tablet & Desktop + Direct APK Downloads**:
  - Mobile-first React layout with zero horizontal overflow (`360px`, `390px`, tablet, desktop) and direct `/downloads/voltroute-app.apk` buttons in the header bar.

---

## 2. Architecture & Live Deployment

```
┌─────────────────────────────────────────────────────────────────────────┐
│  Clients                                                                │
│  • Web SPA (Vercel): https://volt-route.vercel.app                      │
│  • Android App (Flutter APK): compiled with Render API & Web Client ID  │
└───────────────────────────────┬─────────────────────────────────────────┘
                                │ HTTPS + Bearer JWT / Cross-site Cookie
                                ▼
┌─────────────────────────────────────────────────────────────────────────┐
│  FastAPI Backend (Render): https://volt-route.onrender.com/api          │
│  • Auth (/api/auth/*) · Profile (/api/profile/*) · Admin (/api/admin/*) │
│  • Decision Engine · IST Scheduler · OSM / Google Places · Groq AI      │
└───────────────────────────────┬─────────────────────────────────────────┘
                                │ psycopg3 Pool (IPv4 Transaction Pooler)
                                ▼
┌─────────────────────────────────────────────────────────────────────────┐
│  Persistence Layer                                                      │
│  • Production: Supabase PostgreSQL (RLS enabled, SQLite fallback local) │
└─────────────────────────────────────────────────────────────────────────┘
```

For full schema definitions, booking concurrency rules, and admin moderation internals, see [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md).

---

## 3. Technology Stack

| Layer | Technologies |
|---|---|
| **Web Frontend** | React 19, React Router DOM v7, Tailwind CSS, Radix UI, Framer Motion, React-Leaflet, Recharts, `@react-oauth/google`, Axios, Sonner |
| **Android Mobile App** | Flutter (Material 3), Riverpod, `go_router`, `flutter_map` (OpenStreetMap), `fl_chart`, `google_sign_in`, `flutter_secure_storage`, `flutter_blue_plus` (OBD-II BLE), TCP Wi-Fi OBD-II, `geolocator`, `url_launcher`, `flutter_native_splash` |
| **Backend API** | FastAPI (Python 3.14), Uvicorn, Pydantic v2, PyJWT, bcrypt, `google-auth`, Groq SDK, `httpx`, `psycopg` + `psycopg-pool` |
| **Database** | Supabase PostgreSQL (production, IPv4 session/transaction pooler) & SQLite (local/CI tests) |
| **Hosting & Maps** | Vercel (`frontend`), Render (`backend`), Supabase (`db`), OpenStreetMap / Photon / Overpass |

---

## 4. Repository Structure

```
VOLT-ROUTE/
├── .github/workflows/ci.yml           # Automated pytest, React build & Flutter CI
├── backend/
│   ├── data/ev_charging_patterns.csv  # Historical charging dataset for analytics
│   ├── tests/                         # Pytest suite (core, auth/profile, admin, Postgres)
│   ├── .env.example                   # Backend & Supabase/OAuth/Admin env template
│   ├── admin.py                       # Role-based Admin Panel API & CSV export
│   ├── auth.py                        # Google OAuth verification, email auth & JWT cookies
│   ├── db.py                          # Postgres/SQLite pool, fast-path init, migrations & seeds
│   ├── metering.py                    # Pluggable MeterProvider (simulated | manual | ocpp TODO)
│   ├── billing.py                     # Wallet holds, live tick loop, auto-stop & settlement
│   ├── profile.py                     # Profile, saved EVs, earnings & account deletion
│   ├── requirements.txt               # Python dependencies
│   ├── server.py                      # FastAPI core engine, scoring, OSM/Places & booking API
│   └── supabase_schema.sql            # Supabase Postgres DDL, indexes & RLS hardening
├── docs/
│   └── ARCHITECTURE.md                # System specification & data model documentation
├── flutter_app/
│   ├── lib/
│   │   ├── core/                      # AppConfig, DioClient + JWT interceptor, local cache, theme
│   │   ├── features/
│   │   │   ├── splash/                # Animated route-pin splash + 6s startup timeout
│   │   │   ├── auth/                  # Onboarding, Google + Email login, AuthProvider
│   │   │   ├── vehicle/               # EV presets, manual & experimental BLE/Wi-Fi OBD-II
│   │   │   ├── stations/              # Home, OpenStreetMap MapScreen, station cards & detail
│   │   │   ├── booking/               # Request/instant booking sheet, UPI payment & ratings
│   │   │   └── profile/               # Garage manager, stats, legal sheets, host web link
│   │   └── shared/                    # Skeletons, empty/error widgets & shared buttons
│   ├── test/                          # Flutter splash & driver UI widget tests
│   └── pubspec.yaml
├── frontend/
│   ├── public/downloads/              # Direct APK downloads served on /downloads/*.apk
│   ├── src/
│   │   ├── admin/                     # Protected /admin/* console pages
│   │   ├── components/                # Navbar, InputPanel, StationMap, BookingDialog, UI kit
│   │   ├── context/                   # AuthContext & EVContext
│   │   ├── lib/api.js                 # Axios client configured for REACT_APP_BACKEND_URL
│   │   └── pages/                     # Home (Garage), Dashboard, BookingStatus, Host, Profile
│   ├── .env.example                   # Frontend env template pointing to Render backend
│   └── package.json
├── CONTRIBUTING.md
├── LICENSE                            # MIT License
├── README.md
└── vercel.json                        # Vercel Services & APK download MIME headers
```

---

## 5. Local Setup & Environment Variables

### Prerequisites
- **Python** `3.10+` (`3.14` tested)
- **Node.js** `18+` (`22+` / `26` tested) & `npm`
- **Flutter SDK** `3.x` (optional, for running or building the Android app)

### 1. Backend (`FastAPI`)

```bash
cd backend
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
# Edit backend/.env with your secrets (DATABASE_URL, JWT_SECRET, ADMIN_EMAIL, ADMIN_PASSWORD, etc.)
uvicorn server:app --host 127.0.0.1 --port 8000 --reload
```

Live locally at `http://127.0.0.1:8000/api/` (Swagger UI at `http://127.0.0.1:8000/docs`).

### 2. Frontend (`React 19`)

```bash
cd frontend
npm install --legacy-peer-deps
cp .env.example .env
# For local backend testing, set REACT_APP_BACKEND_URL=http://localhost:8000 in frontend/.env
# Production Vercel builds use REACT_APP_BACKEND_URL=https://volt-route.onrender.com
npm start
```

Opens at `http://localhost:3005`.

### 3. Production Connection (`Vercel Frontend ↔ Render Backend ↔ Supabase`)

| Service | Required Environment Variables |
|---|---|
| **Vercel (`frontend`)** | `REACT_APP_BACKEND_URL=https://volt-route.onrender.com`, `REACT_APP_GOOGLE_CLIENT_ID=<web-client-id>` |
| **Render (`backend`)** | Start command: `uvicorn server:app --host 0.0.0.0 --port $PORT`, Root Directory: `backend`, `DATABASE_URL=<supabase-pooler-uri>`, `CORS_ORIGINS=https://volt-route.vercel.app,https://volt-route.onrender.com`, `GOOGLE_CLIENT_ID_WEB`, `GOOGLE_CLIENT_ID_ANDROID`, `JWT_SECRET`, `ADMIN_EMAIL`, `ADMIN_PASSWORD`, `ADMIN_JWT_SECRET`, `METER_MODE=simulated`, `WALLET_MODE=simulated` |

---

## 6. API Reference

### Auth & User Profile (`/api/auth/*`, `/api/profile/*`)
- `POST /api/auth/google` — Verify Google ID token server-side and issue user JWT (`role="user"`).
- `POST /api/auth/register` / `POST /api/auth/login` / `POST /api/auth/forgot-password` — Email + password authentication (`bcrypt` + rate limiter).
- `GET /api/auth/me`, `POST /api/auth/logout` — Session inspection & logout.
- `GET` / `PATCH` / `DELETE /api/profile` — Profile management, notification/language preferences, and GDPR/Play Store account anonymization.
- `GET` / `POST` / `PATCH` / `DELETE /api/profile/vehicles` — Saved EV garage management.
- `GET /api/profile/{bookings|sessions|stats|hosts|earnings}` — Bookings, kWh/CO₂ stats, host stations & UPI earnings.

### Stations, Decision Engine & Host P2P (`/api/*`)

| Method | Endpoint | Description |
|---|---|---|
| `GET` | `/api/` | Health check & persisted catalog count |
| `GET` | `/api/geocode?q=...` | Indian city/area search (OSM Nominatim + Photon + fallback) |
| `GET` | `/api/stations` | Merged real live chargers + Pan-India public & open host stations |
| `POST` | `/api/recommend` | Ranked station list with cost, trust, rescue & emergency mode |
| `POST` | `/api/explain` | Natural-language rationale via Groq (`llama-3.3-70b-versatile`) or fallback |
| `POST` | `/api/book-slot` | Reserve public bay (`BOOKED`) or send 2-min request to host (`PENDING`) |
| `GET` / `DELETE` | `/api/bookings`, `/api/bookings/{id}` | Driver booking history, live status polling & slot-releasing cancel |
| `POST` | `/api/host/register`, `/api/host/login` | Mobile-Station host onboarding & token auth |
| `GET` / `PATCH` | `/api/host/{id}`, `/api/host/{id}/requests` | Host status (`available`/`busy`/`paused`), pricing, IST hours & live queue |
| `POST` | `/api/bookings/{id}/{accept\|decline}` | Host acceptance (reveals phone, starts session) or decline |
| `POST` | `/api/sessions/{id}/{start\|complete}` | Track energy delivered and compute `kwh × price_per_kwh` |
| `GET` / `POST` | `/api/wallet`, `/api/wallet/topup`, `/api/wallet/transactions` | Simulated integer-paise wallet balance, holds, top-up & ledger |
| `POST` / `GET` | `/api/sessions/activate`, `/api/sessions/active`, `/api/sessions/{id}/{live\|stop}` | 6-digit charger activation, live billing status & stop/settle |
| `GET` | `/api/sessions/{id}/pay` | Generate `upi://pay?pa=...&pn=...&am=...&tn=VoltRoute` link |
| `POST` | `/api/stations/{id}/{rate\|report}` | Submit 1–5 star ratings & safety/abuse reports |
| `GET` | `/api/analytics` | Aggregate fleet utilization & hourly charging stats |

---

## 7. Decision Engine & Scoring Formula

$$\text{Score} = \max\left(0, 100 - \text{Penalty}\right)$$

- **Normal Mode:** weights Haversine distance $d$, estimated travel time, bay queue wait time, charging time $T_{\text{charge}}$, estimated session cost, charger speed $R_{\text{kW}}$, verified trust bonus/penalty, and slow-charger adjustment.
- **Emergency Mode (`SoC < 15%`):** increases distance/urgency weights and prioritizes nearest reachable DC fast chargers (or nearest rescue host with slow-charge recovery estimate).
- Unreachable stations ($d > \text{remaining range}$) receive a `+500` penalty.

---

## 8. Flutter Android Driver App

Located in [flutter_app/](flutter_app/) (`com.voltroute.voltroute_app`), designed as a driver-first mobile app matching the VoltRoute theme:
- Native + animated splash screen (`flutter_native_splash` + route-pin `CustomPainter`).
- Google Sign-In (`google_sign_in`) + Email auth + Guest mode + `flutter_secure_storage` JWT interceptor.
- Vehicle connection setup: 10 EV presets, custom EV specs, plus experimental ELM327 Bluetooth LE (`flutter_blue_plus`) & Wi-Fi TCP OBD-II dongle support (with honest unsupported SoC handling — never faked).
- Live OpenStreetMap map (`flutter_map`) with orange Host pins, blue Public pins, emerald Best match, reachable range ring, and Pan-India city picker.

```bash
cd flutter_app
flutter pub get

# Run locally against production Render backend
flutter run --dart-define=GOOGLE_WEB_CLIENT_ID=YOUR_WEB_CLIENT_ID.apps.googleusercontent.com

# Build split & universal release APKs
flutter build apk --release --split-per-abi \
  --dart-define=API_BASE_URL=https://volt-route.onrender.com/api \
  --dart-define=GOOGLE_WEB_CLIENT_ID=YOUR_WEB_CLIENT_ID.apps.googleusercontent.com
```

> **Google Cloud Console Setup for Android OAuth:** Create an Android OAuth 2.0 Client ID with package name `com.voltroute.voltroute_app` and your debug/release keystore SHA-1 (`keytool -list -v -keystore ~/.android/debug.keystore`), and also pass your **Web Client ID** as `GOOGLE_WEB_CLIENT_ID` so `google_sign_in` mints verifiable ID tokens.

---

## 9. Admin Panel & Moderation

Protected `/admin` routes (hidden from public navigation) backed by `/api/admin/*` with `super_admin` and `moderator` RBAC, login rate limiting (5 attempts/min per IP), `audit_logs`, host verification queue, price/kW caps, configurable platform settings, reports moderation, user block/unblock, and CSV exports.

> Ensure strong `ADMIN_EMAIL`, `ADMIN_PASSWORD`, and `ADMIN_JWT_SECRET` values are set before starting in production.

---

## 10. Security & DPDP Privacy

VoltRoute ships hardened controls aligned with industry API security and India's Digital Personal Data Protection (DPDP) Act technical safeguards (technical audit only — legal review recommended before public launch):

- **Transport, CORS & Security Headers:** Production `CORS_ORIGINS` uses an explicit allowlist (no wildcard platform regex with credentials), FastAPI + [vercel.json](vercel.json) enforce `Strict-Transport-Security`, `Content-Security-Policy`, `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy`, and `Permissions-Policy`, and Flutter enforces `android:usesCleartextTraffic="false"` via `network_security_config.xml`.
- **Production Surface Lockdown:** Set `APP_ENV=production` and `ENABLE_API_DOCS=false` (with `UVICORN_RELOAD=false`) to disable `/docs`, `/redoc`, and `/openapi.json` in production, mask internal exceptions behind generic `500` responses, and restrict `/admin*` indexing (`robots.txt` + `noindex, nofollow` + optional `ADMIN_ALLOWED_IPS`).
- **Bot Protection & Rate Limiting:** Sliding-window rate limiters protect login, registration, Google auth, booking, `/api/explain` (Groq token budget), ratings, reports, grievances, and photo uploads; Cloudflare Turnstile (`TURNSTILE_SECRET_KEY`, `REACT_APP_TURNSTILE_SITE_KEY`) protects public auth, host registration, report, and grievance forms when configured.
- **Controlled EXIF-Stripped Host Photo Uploads:** `POST /api/host/upload-photo` verifies JPEG/PNG/WebP magic bytes, enforces a `<= 5 MB` limit, strips all EXIF/GPS metadata via Pillow, stores images outside static roots (`host_photos`), and serves them via `GET /api/media/host-photos/{filename}` with `nosniff`.
- **DPDP Act Controls:** Explicit unticked 18+ age gate, versioned `user_consents` with easy withdrawal (`GET`/`POST /api/profile/consents`), structured JSON data export (`GET /api/profile/export`), account anonymization (`DELETE /api/profile`), Grievance Redressal (`/grievance`, `POST /api/privacy/grievance`), [Privacy Policy](/privacy), and [Terms](/terms).

See [SECURITY.md](SECURITY.md) for vulnerability disclosure / CERT-In & DPB breach response, and [SECURITY_AUDIT.md](SECURITY_AUDIT.md) for the full 31-item audit report.

---

## 11. Testing & Verification

```bash
# Backend unit, integration & security/DPDP tests (isolated SQLite via tests/conftest.py)
cd backend && ./venv/bin/pytest -v

# Frontend production bundle
cd frontend && npm run build

# Flutter static analysis & widget tests
cd flutter_app && flutter analyze && flutter test
```

---

## 12. Contributing & License

Contributions are welcome — see [CONTRIBUTING.md](CONTRIBUTING.md) for guidelines and repository safety rules.  
Released under the [MIT License](LICENSE).
