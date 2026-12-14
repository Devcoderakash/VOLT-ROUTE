# Architecture & Decision Engine Specification — VoltRoute

This document details the architectural layout, data flow, scoring mechanics, peer-to-peer host charging ("Be a Mobile-Station"), and persistence model of the **VoltRoute** Smart EV Charging Decision Engine.

## 1. System Architecture Overview

```
+------------------------------------------------------------------------+
|                          Client (Browser)                              |
|   React 19 SPA · OpenStreetMap + Leaflet · Tailwind CSS · Recharts       |
|   Routes: / (Home) · /dashboard (Driver Engine) · /bookings · /host    |
+-----------------------------------+------------------------------------+
                                    |
                                    | REST / JSON (X-Driver-Token / X-Host-Token)
                                    v
+-----------------------------------+------------------------------------+
|                         FastAPI Backend                                |
|   Python 3.14 · Uvicorn · Pydantic v2 · Supabase Postgres / SQLite       |
+------------------+-------------------------------+---------------------+
                   |                               |
                   v                               v
    +--------------+-------------+   +-------------+---------------+
    |   Decision Engine & Score  |   |    Groq LLM Service         |
    |   Public + Open Host Merge |   |    llama-3.3-70b-versatile  |
    |   Rescue & Emergency Mode  |   |    Heuristic Fallback Ready |
    +----------------------------+   +-----------------------------+
```

## 2. Decision Engine Workflow

1. **Telemetry Input**:
   - The driver selects or enters: Current SoC (0-100%), required charge (kWh), user GPS coordinates $(lat, lng)$, vehicle model (rated range $R_{km}$), and whether to include peer-to-peer host stations (`include_host`).
2. **Pan-India Station Merge, Live POIs & Availability Filtering**:
   - Merges Supabase Postgres / SQLite `public_stations` (16 Bengaluru hubs + 27 Pan-India MVP stations across Bhopal, Mumbai, Indore, Hyderabad, Pune, Chennai, and Delhi NCR) and open P2P `hosts_stations` (24 demo/community Mobile-Stations) scoped to 120 km with live external EV chargers queried from **OpenStreetMap Nominatim** (`osm_live`, default without API key) or **Google Places API (New)** (`google_places`, optional when `GOOGLE_MAPS_API_KEY` is configured).
   - `GET /api/geocode` provides Indian city/place autocomplete/geocoding via OSM Nominatim (`countrycodes=in`). External `EXT-*` chargers carry `can_book=false` and route directly to navigation; DB public and host stations remain bookable.
   - Host stations that are paused, busy, or outside their `open_from`–`open_to` (`Asia/Kolkata`) hours are hidden from recommendations.
3. **Dynamic Range Filtering & Last-Resort Rescue**:
   - Calculate current reachable range:
     $$Range_{remaining} = \left(\frac{SoC}{100}\right) \times R_{km}$$
   - Any station where $Distance_{km} > Range_{remaining}$ receives a +500 penalty and is tagged unreachable.
   - **Last-Resort Rescue**: If NO public station is reachable within $Range_{remaining}$ but at least one host station is reachable, the best reachable host is ranked first and tagged `"last_resort_rescue": true` (`Rescue option`).
4. **Emergency State Detection (`SoC < 15%`)**:
   - Emergency Mode is triggered; urgency multiplier increases by $1.5\times$.
   - Reachable DC fast chargers are prioritized first; if none are reachable, the nearest reachable host station is recommended with an `emergency_note` (e.g., `"Slow charge: ~82 min for +30 km"`).
5. **Multi-Factor Scoring**:
   - Evaluates distance, travel time, queue wait time, real charging duration, estimated cost (`price_per_kwh * required_charge`), trust signals (verified badge + rating), and slow-charger penalty (`< 11 kW`) in normal mode.
6. **AI Justification**:
   - Passes top station context (including cost, host/verified status, open hours, and rescue context) to Groq's Llama 3.3 model, or falls back to a rich heuristic explanation when `GROQ_API_KEY` is unset.

## 3. Peer-to-Peer "Be a Mobile-Station" Flow

1. **Registration (`/host` -> `POST /api/host/register`)**:
   - Home owners, shops, restaurants, and highway dhabas pin their location, specify charger output (1–60 kW), connector (`15A socket`, `Type2`, `Bharat AC-001`, `CCS2`), tariff (₹1–100/kWh), IST open hours, UPI ID, optional photo, and confirm the electrical safety checklist.
   - Backend issues a `host_token` and masks phone numbers and hides `host_upi_id` in all public responses.
2. **Request & 2-Minute Accept/Decline**:
   - Driver submits a slot request (`POST /api/book-slot`, status `PENDING`).
   - Host has 2 minutes (`120s`) to `accept` or `decline` via `/host`; unaccepted requests auto-expire (`EXPIRED`), releasing the slot.
   - Accepting reveals the host's full phone number to the driver and initializes a charging `session`.
3. **Charging, UPI Settlement & Rating**:
   - Host starts (`POST /api/sessions/{id}/start`) and completes (`POST /api/sessions/{id}/complete`) the session with `kwh_delivered`, calculating `amount = kwh_delivered * price_per_kwh`.
   - Driver pays via the generated `upi://pay?pa=...&pn=...&am=...&tn=VoltRoute` deep link (`GET /api/sessions/{id}/pay`) and submits a 1–5 star rating (`POST /api/stations/{id}/rate`).

## 4. SQLite Persistence Schema (`backend/db.py`)

Tables are initialized cleanly at startup with safe, additive column migrations (`ALTER TABLE` only when columns are missing):

- `public_stations`: 16 seeded Bengaluru charging hubs (seeded once when empty and `DEMO_SEED=true`) + Admin-created public stations (`status`: `active` | `maintenance` | `inactive`).
- `hosts_stations`: Registered community/demo host stations, safety flags, IST open hours, UPI ID (private), `host_token`, `verified`, `verification_status` (`pending` | `verified` | `rejected` | `suspended`), `rejection_reason`, `verified_at`, `verified_by`, `info_request_note`, `flagged`, `warn_count`, `price_cap`, and `max_kw`.
- `users`: Unified user accounts keyed by `id` with unique `google_sub`, `email`, `name`, `picture_url`, `phone`, `phone_verified`, `role` (`driver` | `host` | `both`), `wallet_balance_paise`, `session_due_paise`, `green_credits`, `created_at`, `last_login`, `is_blocked`, `language`, `notification_prefs`, and soft-deletion flags (`is_deleted`, `deleted_at`) for GDPR/Play Store anonymization.
- `vehicles`: Saved EV profiles linked to `user_id` (`model`, `range_km`, `battery_kwh`, `connector_type`, `max_charge_kw`, `plate_number`, `is_default`).
- `hosts_stations`: Now linked via `owner_user_id` (alongside legacy `host_token` fallback for unclaimed legacy rows).
- `bookings`, `sessions`, `ratings`, `reports`: Linked to `user_id` with strict ownership checks across reads, cancellations, host management, payments, and ratings. `bookings` also stores driver-only 6-digit `activation_code` values; `sessions` stores snapshot rate (`price_per_kwh_paise`, `charger_kw`, `vehicle_max_kw`), `meter_mode`, `billing_mode`, `kwh_metered`, `reserved_paise`, `billed_paise`, `stop_reason`, `warning`, `auto_stop_pending`, `last_tick_at`, `last_tick_seq`, `last_tick_id`, `settled_at`, `green_credits_awarded`, and `co2_saved_kg`.
- `wallet_holds`, `wallet_transactions`, `session_ledger`: Integer-paise pre-auth holds (`ACTIVE`/`RELEASED`/`SETTLED`), aggregated per-session `charge` + `topup` + `hold_release` + `host_payout` + `admin_adjustment` records, and per-minute metering breakdown buckets.

## 5. Google Sign-In & Profile Architecture

- **Server-Side Token Verification (`backend/auth.py`)**: `POST /api/auth/google` verifies Google OpenID ID tokens via `google.oauth2.id_token.verify_oauth2_token` (signature, expiry, `accounts.google.com` issuer, audience matching `GOOGLE_CLIENT_ID_WEB` / `GOOGLE_CLIENT_ID_ANDROID`, `email_verified: true`). Accounts are matched/created strictly by `google_sub`.
- **JWT & Session Storage**: Issues short-lived HS256 JWTs (`role="user"`, `scope="user"`, `JWT_EXPIRE_HOURS` default 24). Stored as an `httpOnly` `SameSite=Lax` cookie (`voltroute_user_session`) plus in-memory Bearer header on Web, and in `flutter_secure_storage` on Flutter. Google users can never access `/api/admin/*`.
- **Guest Mode**: `GET /api/`, `GET /api/stations`, `POST /api/recommend`, `POST /api/explain`, and `GET /api/analytics` remain accessible without authentication. Booking, hosting, rating, reporting, and `/api/profile/*` require `get_current_user`.
- **Profile & Account Deletion (`backend/profile.py`)**: `GET/PATCH/DELETE /api/profile`, `GET/POST/PATCH/DELETE /api/profile/vehicles`, `GET /api/profile/{bookings|sessions|stats|hosts|earnings}` (CO₂ estimate = `kWh × 0.7 kg/kWh`, labeled `estimated`), and `DELETE /api/profile` (cancels active bookings and anonymizes personal info while preserving kWh/amount financial totals).
- **Legal Pages**: `/privacy` and `/terms` on Web and modal legal sheets on Flutter.

## 6. Secure Admin Panel (`/admin`)

- **Authentication & Rate Limiting**: Protected `/admin/*` UI routes (unlinked from public `Navbar`) backed by `/api/admin/*` (`backend/admin.py`). `POST /api/admin/login` verifies `bcrypt` hashes, enforces per-IP rate limiting (5 attempts/min with 120s lockout), and issues 8-hour HS256 JWTs.
- **Role-Based Access Control**:
  - `super_admin`: Full operations, host verification & caps, public station CRUD/deletion, settings updates, admin team management (`GET`/`POST`/`DELETE /api/admin/admins`), audit logs, and CSV exports.
  - `moderator`: Host verification queue, suspend/warn actions, bookings/sessions intervention (`force-cancel`, `force-complete`), ratings/reports moderation, user block/unblock, audit logs, and CSV exports; receives `403` on settings changes, public station deletion, and admin management.
- **Approval Gate (`REQUIRE_HOST_APPROVAL`)**: Defaults to `true` so newly registered hosts start as `pending` and stay hidden from drivers until verified (or shown with unverified penalty if `false`); `suspended` and `rejected` hosts are always hidden from drivers.
- **Environment Variables (`backend/.env.example`, `frontend/.env.example`)**: `DATABASE_URL`, `GOOGLE_MAPS_API_KEY` (optional, defaults to live OSM Nominatim), `GOOGLE_CLIENT_ID_WEB`, `GOOGLE_CLIENT_ID_ANDROID`, `JWT_SECRET`, `JWT_EXPIRE_HOURS`, `REACT_APP_GOOGLE_CLIENT_ID`, `ADMIN_EMAIL`, `ADMIN_PASSWORD`, `ADMIN_JWT_SECRET`, `REQUIRE_HOST_APPROVAL`, `DEMO_SEED`, `METER_MODE` (`simulated` | `manual` | `ocpp`), `WALLET_MODE` (`simulated`), `CORS_ORIGINS`, `GROQ_API_KEY`.
- **Map Rendering**: Both Web (`frontend/src/components/StationMap.js`) and Android (`flutter_app/lib/features/stations/map_screen.dart`) use OpenStreetMap tiles (`tile.openstreetmap.org` with `tile.openstreetmap.de` backup mirror on Flutter) via Leaflet / `flutter_map`, requiring zero paid map API keys.

## 7. Live Metering & Wallet Billing Engine (`backend/metering.py`, `backend/billing.py`)

- **Metering Interface (`MeterProvider`)**: Configured via `METER_MODE` (`simulated` | `manual` | `ocpp`). Under `simulated` (demo mode), the server computes `min(charger_kw, vehicle_max_kw) × elapsed_hours` and tags every API/UI payload with `"Estimated (demo metering)"`. Under `manual`, host settlement reconciles the actual delivered `kwh_delivered` against live simulated pre-charges. `ocpp` exposes the provider interface and returns `501 Not Implemented` (`TODO` until live OCPP hardware or smart-meter webhooks are integrated).
- **Pre-Auth Holds, Atomic Ticks & Auto-Stop**: On `POST /api/sessions/activate` (verified against user ownership + 6-digit `activation_code`), an atomic `BEGIN IMMEDIATE` / row-locked transaction places a pre-auth hold (`min(available, preauth_hold_paise)`). Both the background ticker loop (`billing_tick_seconds`) and lazy poll catch-up (`GET /api/sessions/{id}/live`) charge integer paise idempotently (`tick_id` + `last_tick_at`), surface a `"low_balance"` warning when `< low_balance_warning_minutes` remain, allow mid-session top-ups, and auto-stop (`wallet_exhausted`) cleanly without ever letting wallet balances go negative.
- **Idempotent Settlement & Rewards**: `settle_session` releases unused holds (`hold_release`), credits host simulated payout (`host_payout`, net of platform fee %), records shortfall (`session_due_paise`) if manual settlement exceeds available balance, awards `green_credits` (`round(kwh × 10)`) and `co2_saved_kg` (`round(kwh × 0.7, 2)`), and updates a single aggregated `charge` transaction paired with per-minute `session_ledger` rows. Admin force-stop (`POST /api/admin/sessions/{id}/force-stop`) and wallet adjustments (`POST /api/admin/users/{id}/wallet-adjust`) are recorded in `audit_logs`.
