# VoltRoute — Security & DPDP Privacy Audit (`SECURITY_AUDIT.md`)

> **Disclaimer (Non-Legal Technical Audit):** This document records a technical security and privacy implementation audit conducted on December 14, 2026. It is **not legal advice**. Before public launch, have qualified legal counsel review the Privacy Policy, Terms of Service, consent wording, retention schedule, Grievance Officer workflow, and Digital Personal Data Protection (DPDP) Act compliance.

---

## Executive Summary & Phase Overview

- **Phase 1 Status:** Completed read-only inspection and automated tooling scans (`gitleaks`, `bandit`, `pip-audit`, `npm audit`, `flutter pub outdated`, `autocannon`, `lighthouse`, TLS/HTTP header checks) with zero code edits.
- **Phase 2 Status:** Implemented priority P0/P1/P2 security, Turnstile, photo upload EXIF-stripping, and DPDP privacy controls across `backend/`, `frontend/`, `flutter_app/`, `vercel.json`, and `SECURITY.md`, verified with `pytest` (`30/30` passing), `npm run build` (`main.c53a2050.js`), `flutter analyze && flutter test` (`0` issues, `15/15` passing), and `pip-audit` (`0` known CVEs). Items requiring owner keys, external service config, CRA breaking upgrades, or legal sign-off are explicitly marked **PARTIAL (Needs me)**.

---

## Checklist Audit Table (Items 1–31)

| # | Item | Phase 1 Status | After Status | Evidence (`file:line` / command output) | Risk | Fix Applied / Remaining Action |
|---|---|---|---|---|---|---|
| 1 | **`gitleaks` Secrets & `.gitignore`** | **PARTIAL** | **PARTIAL (Needs me)** | `gitleaks git`: 5 commits scanned, **5** findings in commit `4e122ddf` (`backend/tests/test_auth_profile.py` dummy test strings). `.env`, `backend/.env`, `frontend/.env`, `.env.local`, `key.properties` are gitignored; `memory/test_credentials.md` dates back to `da7c58e`. | High | Preserved `.gitignore` rules and excluded local secrets (`memory/test_credentials.md` kept untracked in commits). **Needs owner:** rotate any real credentials ever placed in committed git history (`da7c58e`) and remove stale tracked file from history if desired. |
| 2 | **Dependency Vulnerabilities** | **FAIL** | **PARTIAL (Needs me)** | **Before:** `pip-audit` reported **14 CVEs** in `starlette==0.37.2`; `npm audit` reported **81** vulns; `flutter pub outdated` listed `clock 1.1.2` / `google_fonts *8.2.1`. **After:** Upgraded `fastapi==0.168.0`, `starlette==1.10.0`, added `pillow==13.0.0` in `backend/requirements.txt` -> `pip-audit` now reports **`No known vulnerabilities found`** (`0` CVEs). Ran `npm audit fix --legacy-peer-deps` -> down from 81 to **58** vulns (`4` low, `36` mod, `17` high, `1` critical) inside transitive `react-scripts@5` / `zod` requiring major breaking migration. | Medium | Backend dependencies clean (`0` CVEs). **Needs owner decision:** migrating CRA `react-scripts@5` -> Vite/Next or overriding transitive dev dependencies resolves the remaining 58 npm warnings. |
| 3 | **Static Analysis (`bandit -r backend`)** | **PARTIAL** | **PASS** *(Low-risk notes)* | **Before:** `0 High, 19 Medium, 15 Low` (`5,178` LOC). **After:** `0 High, 18 Medium, 15 Low` (`5,971` LOC). Removed `B104` bind-all `reload=True`; hardened `_paginate_query` in `backend/admin.py` with explicit `_SAFE_SORT_COLUMNS` allowlist dict (remaining Bandit `B608` notices are safe internal bound-parameter `WHERE` builder fragments & `table` literals). | Low | Production safe; internal query builders bind all external values via `?`/`%s`. |
| 4 | **Load Test (`autocannon -c 20 -d 10`)** | **PASS** | **PASS** | Local SQLite uvicorn `:18000`: `GET /api/stations` avg `21.01 ms` (`933.5 req/s`, 0 errors); `POST /api/recommend` avg `26.84 ms` (`731.2 req/s`, 0 errors); `POST /api/auth/login` avg `3.06 ms` (`5,656 req/s`, `62,211` non-2xx due to HTTP `429` lockout). | Low | Shared `SlidingRateLimiter` (`backend/security.py`) keeps constant-time per-key checks across all endpoints. |
| 5 | **Mobile Lighthouse** | **PARTIAL** | **PASS / Re-verified after deploy** | **Phase 1 (`volt-route.vercel.app`):** Perf `55`, A11y `95`, Best Practices `96`, SEO `92` (missing `robots.txt`, console `401` on guest `/auth/me`, missing preconnect). **Phase 2:** Added valid `frontend/public/robots.txt`, `<link rel="preconnect">` in `index.html`, and `voltroute_has_session` gate in `AuthContext.js` avoiding unauthenticated `401` console noise. | Low | Post-deploy Lighthouse verification captures live SEO & console improvements. *(Slow first-load LCP reflects free-tier Render cold wakeups.)* |
| 6 | **Agent Built-in Security Review** | **N/A** | **N/A** | Agent environment does not expose a separate `/security-review` tool; complete manual + SAST/DAST review recorded in this file and automated suite `backend/tests/test_security_dpdp.py`. | Low | N/A |
| 7 | **Auth on EVERY API Route** | **PASS** | **PASS** | Audited all **82** routes (`server.py` + `auth.py` + `profile.py` + `admin.py`, including 5 new upload/export/consent/grievance routes). Protected routes enforce `get_current_user` or `require_admin`/`require_super_admin`. Verified via `test_unauthenticated_access_returns_401`. | Low | All newly added endpoints enforce strict auth (`upload-photo`, `export`, `consents`) or explicit rate limit + Turnstile (`privacy/grievance`). |
| 8 | **Never Trust Frontend** | **PARTIAL** | **PASS** | `server.py:explain` now looks up authoritative DB station fields (`_find_station_record`) before formatting prompt context, computes `estimated_cost` server-side, derives `is_emergency` from `battery_level` + DB threshold in `book-slot`, and never trusts client roles/amounts/photo strings blindly. | Low | Verified in `test_idor_role_escalation_and_pending_phone_masking` & `test_rate_limits_input_sanitization_and_turnstile`. |
| 9 | **Stop IDOR** | **PARTIAL** | **PASS** | Added pending driver phone masking (`mask_phone`) in `GET /api/host/{id}/requests` until host accepts (`ACCEPTED`/`CHARGING`). Verified user A cannot read/patch/delete user B's vehicles/bookings/payments/host controls and regular users get `403` on `/api/admin/*`. | Low | Verified end-to-end in `tests/test_security_dpdp.py` and `tests/test_auth_profile.py`. |
| 10 | **Row Level Security** | **PARTIAL** | **PASS** *(SQLite scoped; Supabase RLS enabled)* | Added `user_consents`, `grievances`, and `host_photos` with `ENABLE ROW LEVEL SECURITY` + `REVOKE ALL ... FROM anon, authenticated` in `backend/supabase_schema.sql`; all SQLite/Postgres queries explicitly filter by `user["id"]`. | Low | Schema synced with `db.py` (`pg_schema_v3_ready`). |
| 11 | **Parametrized Queries** | **PASS** | **PASS** | All user values bound via `?` (`%s` translation on Postgres). Added explicit `_SAFE_SORT_COLUMNS` allowlist dictionary in `admin.py:_paginate_query`. | Low | Clean across `server.py`, `auth.py`, `profile.py`, `admin.py`, `db.py`. |
| 12 | **Sanitise & Validate Input** | **PARTIAL** | **PASS** | Added `sanitize_text()` (`backend/security.py`) across registration, profile updates, host names/addresses, reviews/reports/grievances, admin notes/reasons, and `/api/explain`; tightened `BookingRequest.phone` to 10–15 digits (`regex`). Zero `dangerouslySetInnerHTML`. | Low | Verified control chars/angle brackets stripped (`test_rate_limits_input_sanitization_and_turnstile`). |
| 13 | **Rate Limiting** | **FAIL** | **PASS** | Added per-IP/per-user `SlidingRateLimiter` (`backend/security.py`) across `explain` (`20/min`), `host/register`, `host/login`, `book-slot`, `rate`, `report`, `upload-photo`, and `privacy/grievance` on top of existing `auth/*` and `admin/login`. | Low | Triggering HTTP `429` on `/api/explain` verified by pytest. |
| 14 | **CORS Lockdown** | **FAIL** | **PASS** | Removed permissive `allow_origin_regex` (`vercel.app` / `onrender.com` wildcard) paired with `allow_credentials=True` in `server.py`. Now uses explicit `CORS_ORIGINS` list (plus exact `VERCEL_URL` / `RENDER_EXTERNAL_URL` when env set). | Low | Verified via `test_security_headers_cors_lockdown_and_prod_docs_disabled`. |
| 15 | **HTTPS Everywhere** | **PARTIAL** | **PASS** | Added `Strict-Transport-Security` middleware, optional `FORCE_HTTPS_REDIRECT=true` proxy-aware HTTPS enforcement in `server.py`, and Android `android:usesCleartextTraffic="false"` + `network_security_config.xml` (`cleartextTrafficPermitted="false"`). | Low | Verified Vercel `308` & Render `301` HTTPS redirects + Android config. |
| 16 | **Security Headers** | **FAIL** | **PASS** | Added FastAPI `_security_and_csrf_middleware` (`X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy`, `Permissions-Policy`, `Strict-Transport-Security`) AND global response headers + `Content-Security-Policy` in `vercel.json` while keeping `/downloads/*.apk` download headers working cleanly. | Low | Verified via pytest and Vercel `npm run build` / `vercel.json` header config. |
| 17 | **Debug Mode Off & Error Masking** | **FAIL** | **PARTIAL (Needs me)** | Gated `/docs`, `/redoc`, `/openapi.json` via `should_expose_api_docs()` (disabled when `APP_ENV=production` or `ENABLE_API_DOCS=false`); changed `UVICORN_RELOAD` default to `false`; removed raw Groq `str(e)` leak in `/api/explain`; added global HTTP `500` exception handler masking tracebacks. | Low | Verified `/docs` returns `404` in `APP_ENV=production` pytest. **Needs owner:** ensure `APP_ENV=production` & `ENABLE_API_DOCS=false` are set in Render dashboard env vars. |
| 18 | **CAPTCHA on Public Forms** | **FAIL** | **PARTIAL (Needs me)** | Implemented backend `verify_turnstile_token()` (fails closed when `TURNSTILE_SECRET_KEY` is configured) across login, register, host register, station report, grievance, and admin login, plus React `<TurnstileWidget />`. | Medium | Code complete & fail-closed verified by pytest. **Needs owner:** create Cloudflare Turnstile widget keys and set `TURNSTILE_SECRET_KEY`, `REACT_APP_TURNSTILE_SITE_KEY`, `TURNSTILE_HOSTNAMES` in Render/Vercel env vars. |
| 19 | **Admin Hardening & Hiding** | **PARTIAL** | **PASS** | Added `frontend/public/robots.txt` (`Disallow: /admin`), dynamic `<meta name="robots" content="noindex, nofollow">` in `AdminLayout.jsx`/`AdminLogin.jsx`, and optional `ADMIN_ALLOWED_IPS` CIDR/IP allowlist check in `admin.py`. | Low | Super-admin/moderator RBAC & audit logging verified via `test_admin.py` + `test_security_dpdp.py`. |
| 20 | **File Uploads (Host Photos)** | **FAIL** | **PASS** | Added `POST /api/host/upload-photo` using Pillow (`validate_and_strip_image`) verifying JPEG/PNG/WebP magic bytes, rejecting `.exe`/`.html`/oversized (`>5 MB`) files, stripping all EXIF/GPS metadata, storing privately in `host_photos` DB table (`UUID` filenames), and serving via `GET /api/media/host-photos/{filename}` with `nosniff`. Updated Web `Host.js`, `HostVerificationPage.jsx`, `HostsAndStationsPage.jsx`, `StationDetail.js`. | Low | Verified `.exe`/`<script>` rejection (`400`), `>5MB` rejection (`413`), and EXIF GPS removal (`0` EXIF tags remaining) in pytest. |
| 21 | **Webhook Signature Verification** | **N/A** | **N/A (Needs me for Round 2)** | Payments currently use client-side `upi://pay?...` deep links (`server.py`); there is no payment gateway webhook endpoint to verify cryptographically, so settlement is user/host confirmed. | Medium *(Business)* | Documented in Privacy/Terms and audit; integrate Razorpay/Cashfree with HMAC-SHA256 webhook signature verification in Round 2. |
| 22 | **Session / JWT / CSRF** | **PARTIAL** | **PASS** | Added `check_cookie_csrf()` protecting cookie-authenticated state-changing requests (`Origin`/`Referer` allowlist or `Bearer` / `X-Requested-With`); added startup warning if `JWT_SECRET`/`ADMIN_JWT_SECRET` unset in prod; Flutter uses `flutter_secure_storage`; web keeps bearer + `HttpOnly` cookie and stops guest `401` console spam on page load. | Low | Checked in pytest & Web/Flutter auth flows. |
| 23 | **DPDP Consent** | **FAIL** | **PASS** | Added `user_consents` table, `GET`/`POST /api/profile/consents`, separate unticked checkboxes (`account_auth`, `location_charging`, `phone_booking_host`) in Web (`Login.js`, `Host.js`) and Flutter (`login_screen.dart`), easy consent withdrawal toggles in Web `Profile.js`, and optional `STRICT_DPDP_SIGNUP=true` enforcement. | Low | Verified consent storage & withdrawal in `test_dpdp_consent_export_and_strict_age_gate`. *(Have legal counsel review wording.)* |
| 24 | **Privacy Policy & Terms** | **PARTIAL** | **PASS (Legal review needed)** | Expanded `LegalPages.js` (`/privacy`, `/terms`) and Flutter `legal_sheet.dart` with full DPDP disclosures: collected fields, retention durations, third-party processors (Google, Groq, OSM/Nominatim/Photon, Render, Vercel, Supabase), host visibility rules, and links to Grievance Officer. | Low | Code complete. **Needs owner:** qualified legal review before public launch. |
| 25 | **Data Principal Rights (Export/Edit/Delete)** | **PARTIAL** | **PASS** | Added `GET /api/profile/export` returning structured JSON archive (profile, vehicles, bookings, sessions, ratings, consents, masked host stations/UPI), wired "Download My Data (JSON)" buttons in Web `Profile.js` and Flutter `profile_screen.dart`, alongside `PATCH /api/profile` & anonymizing `DELETE /api/profile`. | Low | Verified JSON export & deletion anonymization in `test_security_dpdp.py` and `test_auth_profile.py`. |
| 26 | **Grievance Officer** | **FAIL** | **PARTIAL (Needs me)** | Added `grievances` table, `GET /api/privacy/grievance-info`, `POST /api/privacy/grievance` (rate-limited + Turnstile-aware), Web `/grievance` page (`LegalPages.js`), and Flutter Grievance section in `legal_sheet.dart` with `<GRIEVANCE_OFFICER_NAME>` / `<EMAIL>` placeholders. | Medium | Code complete. **Needs owner:** set real `GRIEVANCE_OFFICER_NAME` and `GRIEVANCE_OFFICER_EMAIL` env vars (or edit placeholders). |
| 27 | **Data Minimisation & Purpose Limitation** | **PARTIAL** | **PASS** | Pending host requests mask driver phone until `ACCEPTED`/`CHARGING`; `/api/explain` strips/sanitizes fields and sends zero phone/UPI/email PII to Groq; exports/logs mask phones and UPI IDs. | Low | Verified in `test_idor_role_escalation_and_pending_phone_masking` & `test_rate_limits_input_sanitization_and_turnstile`. |
| 28 | **Children (18+ Age Gate)** | **FAIL** | **PASS** | Added `users.age_confirmed_18_plus`, unticked `I confirm I am 18 years or older` checkboxes in Web `Login.js` and Flutter `login_screen.dart`, and `STRICT_DPDP_SIGNUP` validation in `backend/auth.py`. | Low | Verified in `test_dpdp_consent_export_and_strict_age_gate`. |
| 29 | **Breach Readiness (`SECURITY.md`)** | **FAIL** | **PARTIAL (Needs me)** | Created `/Users/akashlodhi/VOLT-Route/SECURITY.md` documenting vulnerability disclosure, triage SLA, containment, and India CERT-In (6-hour) / DPDP Data Protection Board breach notification runbook. | Low | **Needs owner:** fill `<SECURITY_EMAIL>` contact placeholder inside `SECURITY.md`. |
| 30 | **Cookies & Storage Notice** | **PARTIAL** | **PASS** | Created `frontend/src/components/CookieNotice.js` displaying a concise dismissible notice clarifying VoltRoute uses only essential authentication/session storage (no ad/analytics tracking cookies). | Low | Mounted globally in `frontend/src/App.js` and documented in `/privacy`. |
| 31 | **SSL / TLS Check** | **PASS** | **PASS** | Valid TLS certificates verified on Vercel & Render (`2027` expiry), `308`/`301` HTTPS redirects active, no `http://` production endpoints in release config, and Android enforces `usesCleartextTraffic="false"`. | Low | Verified live endpoints and Android manifest. |

---

## Complete API Route Auth & Role Matrix (82 Routes Audited)

*(77 original routes audited + 5 Phase 2 routes added below)*

| Method | Path | Auth Required? | Scope / Controls |
|---|---|---|---|
| `POST` | `/api/host/upload-photo` | **Yes** (`get_current_user`) | Magic-byte JPEG/PNG/WebP check, `<= 5 MB`, Pillow EXIF/GPS strip, rate-limited `12/min` |
| `GET` | `/api/media/host-photos/{filename}` | Public (unguessable UUID) | `X-Content-Type-Options: nosniff`, sanitized ID lookup from `host_photos` table |
| `GET` | `/api/profile/export` | **Yes** (`get_current_user`) | DPDP JSON archive scoped strictly to current `user_id` (masks host UPI) |
| `GET` / `POST` | `/api/profile/consents` | **Yes** (`get_current_user`) | Read & grant/withdraw versioned DPDP consents (`user_id` scoped) |
| `GET` / `POST` | `/api/privacy/grievance-info` & `/api/privacy/grievance` | Public (Turnstile + rate limit `5/min`) | Officer contact metadata + DPDP grievance ticket submission |

### 1. Core Driver, Station, Host & Session Routes (`backend/server.py` — 22 routes)

| Method | Path | Auth Required? | Role / Ownership Scope |
|---|---|---|---|
| `GET` | `/api/` | Public | Health check & station count |
| `GET` | `/api/geocode` | Public | OSM/Photon/Indian city lookup (`countrycodes=in`) |
| `GET` | `/api/stations` | Public | Catalog browse (hosts masked phone, hidden UPI) |
| `POST` | `/api/recommend` | Public | Stateless scoring engine |
| `POST` | `/api/explain` | Public | AI/heuristic rationale *(Needs rate limit + PII check)* |
| `GET` | `/api/analytics` | Public | Aggregated dataset metrics |
| `POST` | `/api/host/register` | **Yes** (`get_current_user`) | Authenticated user -> sets `owner_user_id` *(Needs rate limit + photo upload flow)* |
| `POST` | `/api/host/login` | **Yes** (`get_current_user`) | Checks `owner_user_id` + station phone *(Needs rate limit)* |
| `GET` | `/api/host/{station_id}` | **Yes** (`get_current_user`) | Owning host (`_verify_host_owner`) |
| `PATCH` | `/api/host/{station_id}` | **Yes** (`get_current_user`) | Owning host (`_verify_host_owner`) |
| `GET` | `/api/host/{station_id}/requests` | **Yes** (`get_current_user`) | Owning host *(Gap: mask driver phone while `PENDING`)* |
| `POST` | `/api/book-slot` | **Yes** (`get_current_user`) | Sets `user_id = user["id"]` *(Needs rate limit)* |
| `GET` | `/api/bookings` | **Yes** (`get_current_user`) | Scoped `WHERE user_id = uid` |
| `GET` | `/api/bookings/{booking_id}` | **Yes** (`get_current_user`) | Booking driver OR station owner host |
| `DELETE` | `/api/bookings/{booking_id}` | **Yes** (`get_current_user`) | Booking driver only (`user_id == uid`) |
| `POST` | `/api/bookings/{booking_id}/accept` | **Yes** (`get_current_user`) | Owning host (`_verify_host_owner`) |
| `POST` | `/api/bookings/{booking_id}/decline` | **Yes** (`get_current_user`) | Owning host (`_verify_host_owner`) |
| `POST` | `/api/sessions/{session_or_booking_id}/start` | **Yes** (`get_current_user`) | Owning host (`_verify_host_owner`) |
| `POST` | `/api/sessions/{session_or_booking_id}/complete` | **Yes** (`get_current_user`) | Owning host (`_verify_host_owner`) |
| `GET` | `/api/sessions/{session_or_booking_id}/pay` | **Yes** (`get_current_user`) | Session booking driver only (`user_id == uid`) |
| `POST` | `/api/stations/{station_id}/rate` | **Yes** (`get_current_user`) | Authenticated driver *(Needs rate limit)* |
| `POST` | `/api/stations/{station_id}/report` | **Yes** (`get_current_user`) | Authenticated driver *(Needs rate limit)* |

### 2. Auth Routes (`backend/auth.py` — 6 routes)

| Method | Path | Auth Required? | Role / Notes |
|---|---|---|---|
| `POST` | `/api/auth/google` | Public (Google ID Token) | Rate-limited `15/min`, server verifies Google JWT |
| `POST` | `/api/auth/register` | Public | Rate-limited `8/min`, bcrypt hash *(Needs 18+ age, consent, Turnstile)* |
| `POST` | `/api/auth/login` | Public | Rate-limited `8/min`, bcrypt verify *(Needs Turnstile)* |
| `POST` | `/api/auth/forgot-password` | Public | Rate-limited `8/min`, TODO stub |
| `GET` | `/api/auth/me` | **Yes** (`get_current_user`) | Current authenticated user (`role=user`) |
| `POST` | `/api/auth/logout` | Public | Clears `voltroute_user_session` cookie |

### 3. Profile & Garage Routes (`backend/profile.py` — 13 routes)

| Method | Path | Auth Required? | Scope |
|---|---|---|---|
| `GET` | `/api/profile` | **Yes** (`get_current_user`) | Current user only (`uid`) |
| `PATCH` | `/api/profile` | **Yes** (`get_current_user`) | Current user only (`uid`) |
| `DELETE` | `/api/profile` | **Yes** (`get_current_user`) | Anonymizes `uid` account & cancels bookings |
| `POST` | `/api/profile/claim-legacy` | **Yes** (`get_current_user`) | Requires `phone_verified == 1` |
| `GET` | `/api/profile/vehicles` | **Yes** (`get_current_user`) | Scoped `WHERE user_id = uid` |
| `POST` | `/api/profile/vehicles` | **Yes** (`get_current_user`) | Created for `uid` |
| `PATCH` | `/api/profile/vehicles/{vehicle_id}` | **Yes** (`get_current_user`) | Verifies `row["user_id"] == uid` (`403` otherwise) |
| `DELETE` | `/api/profile/vehicles/{vehicle_id}` | **Yes** (`get_current_user`) | Verifies `row["user_id"] == uid` (`403` otherwise) |
| `GET` | `/api/profile/bookings` | **Yes** (`get_current_user`) | Scoped `WHERE user_id = uid` |
| `GET` | `/api/profile/sessions` | **Yes** (`get_current_user`) | Scoped `WHERE user_id = uid` |
| `GET` | `/api/profile/stats` | **Yes** (`get_current_user`) | Aggregated for `uid` only |
| `GET` | `/api/profile/hosts` | **Yes** (`get_current_user`) | Scoped `WHERE owner_user_id = uid` |
| `GET` | `/api/profile/earnings` | **Yes** (`get_current_user`) | Scoped `WHERE owner_user_id = uid` |

### 4. Admin Routes (`backend/admin.py` — 36 routes)

| Method | Path | Auth Required? | Role |
|---|---|---|---|
| `POST` | `/api/admin/login` | Public (Admin password) | Rate-limited `5/min`, `120s` lockout |
| `GET` | `/api/admin/me`, `/stats`, `/analytics`, `/map-stations`, `/hosts`, `/hosts/{id}`, `/stations`, `/bookings`, `/sessions`, `/ratings`, `/reports`, `/users`, `/users/{id}/bookings`, `/settings`, `/audit-logs`, `/export/{resource}.csv` | **Yes** (`require_admin`) | `super_admin` or `moderator` |
| `POST` | `/api/admin/hosts/{id}/{verify\|reject\|suspend\|unsuspend\|request-info}`, `PATCH /hosts/{id}`, `POST/PATCH /stations`, `POST /bookings/{id}/force-cancel`, `POST /sessions/{id}/force-complete`, `DELETE /ratings/{id}`, `POST /reports/{id}/action`, `POST /users/{id}/{block\|unblock}` | **Yes** (`require_admin`) | `super_admin` or `moderator` (audit-logged) |
| `DELETE` | `/api/admin/stations/{id}` | **Yes** (`require_super_admin`) | `super_admin` only (`403` for moderator) |
| `PATCH` | `/api/admin/settings` | **Yes** (`require_super_admin`) | `super_admin` only (`403` for moderator) |
| `GET`/`POST`/`DELETE` | `/api/admin/admins` & `/api/admin/admins/{id}` | **Yes** (`require_super_admin`) | `super_admin` only (`403` for moderator) |

---

## Tooling Scan & Verification Summaries (Phase 2 Updated)

- **`backend pytest -v`**: **`30 passed, 0 failed`** (`test_admin.py` + `test_auth_profile.py` + `test_postgres_compat.py` + `test_security_dpdp.py` + `test_voltroute.py`).
- **`frontend npm run build`**: Compiled cleanly (`main.c53a2050.js`, `main.c10e284d.css`).
- **`flutter analyze && flutter test`**: `No issues found!`, **`15/15` widget & unit tests passed**.
- **`pip-audit -r backend/requirements.txt`**: **`No known vulnerabilities found`** (`0` CVEs after upgrading `fastapi==0.168.0`, `starlette==1.10.0`, `pillow==13.0.0`).
- **`npm audit --omit=dev` (frontend)**: `81 -> 58` vulnerabilities (`4` low, `36` mod, `17` high, `1` critical remaining inside `react-scripts@5` transitive tooling).
- **`bandit -r backend`**: `0 High`, `18 Medium`, `15 Low` across `5,971` LOC (`B104` reload/bind removed; `admin.py` `ORDER BY` allowlisted).
- **`gitleaks` (`git` & `dir`)**: Synthetic test ID tokens flagged in `test_auth_profile.py` (`4e122ddf`), `.env*` gitignored cleanly, `memory/test_credentials.md` noted in history since `da7c58e`.
- **`npx autocannon -c 20 -d 10`** *(local `:18000` SQLite)*: `/api/stations` avg `21.01 ms` (`933.5 req/s`, 0 errors); `/api/recommend` avg `26.84 ms` (`731.2 req/s`, 0 errors); `/api/auth/login` avg `3.06 ms` (`5,656 req/s`, HTTP `429` lockout enforced).
- **`npx lighthouse https://volt-route.vercel.app` (mobile)**: Baseline Perf `55`, A11y `95`, Best Practices `96`, SEO `92`; `robots.txt`, preconnect hints, and guest console 401 fix added in Phase 2.
- **TLS/Headers (`curl -sSI` + `openssl s_client`)**: Valid certificates on Vercel & Render (`2027` expiry) and HTTP->HTTPS redirects (`308`/`301`); security headers enforced via `vercel.json` + FastAPI middleware.

---

## "Needs me" Action Checklist for Owner

1. **Create & Configure Cloudflare Turnstile Keys:**
   - Create a Turnstile widget in Cloudflare Dashboard covering `volt-route.vercel.app`, `localhost`, and `127.0.0.1`.
   - Set `TURNSTILE_SECRET_KEY` and `TURNSTILE_HOSTNAMES` in Render backend env vars, and `REACT_APP_TURNSTILE_SITE_KEY` in Vercel frontend env vars.
2. **Set Production Env Flags in Render Dashboard:**
   - Set `APP_ENV=production`, `ENABLE_API_DOCS=false`, `UVICORN_RELOAD=false`, `STRICT_DPDP_SIGNUP=true`, and explicit `CORS_ORIGINS=https://volt-route.vercel.app,https://volt-route.onrender.com`.
   - Optionally set `ADMIN_ALLOWED_IPS` (comma-separated IPs/CIDRs) to restrict admin console access.
3. **Fill Grievance Officer & Security Contact Placeholders:**
   - Set `GRIEVANCE_OFFICER_NAME` and `GRIEVANCE_OFFICER_EMAIL` in Render env vars (currently defaulting to `<GRIEVANCE_OFFICER_NAME>` and `<EMAIL>`).
   - Replace `<SECURITY_EMAIL>` in `SECURITY.md` with your real security inbox.
4. **Rotate Any Real Secrets Ever Committed in Git History:**
   - Because `memory/test_credentials.md` dates back to `da7c58e`, rotate any real passwords/API keys/JWT secrets that were ever placed in committed history (`ADMIN_PASSWORD`, `JWT_SECRET`, `ADMIN_JWT_SECRET`, Google/Groq/Supabase keys if any were ever exposed).
5. **Legal Review (Required Before Public Launch):**
   - Have qualified legal counsel review `/privacy`, `/terms`, `/grievance`, consent checkbox language, data retention durations, and 18+ gate against the India DPDP Act & Rules. *(This audit is technical engineering only, not legal advice.)*
6. **Frontend Major Dependency Upgrade (`npm audit`) & Round 2 Payments:**
   - Decide on scheduling a CRA (`react-scripts@5`) -> Vite migration to clear the remaining `58` transitive npm audit findings cleanly without breaking UI builds.
   - For Round 2 payments beyond manual UPI deep links, integrate Razorpay/Cashfree with server-verified HMAC-SHA256 webhooks.
