# Security Policy & Incident Response Plan — VoltRoute

## 1. Reporting a Vulnerability
If you discover a security vulnerability, privacy exposure, or safety issue in VoltRoute (web, API, admin panel, or Android app), please report it privately before disclosing publicly:

- **Security Contact:** `<SECURITY_EMAIL>` (or repository security advisory at `https://github.com/Devcoderakash/VOLT-ROUTE/security`)
- **Grievance Officer (DPDP Act, 2023):** `<GRIEVANCE_OFFICER_NAME>` — `<EMAIL>` (also accessible at `/grievance`)
- **Initial Acknowledgement SLA:** Within **24 hours**
- **Triage & Containment Target:** Within **48–72 hours** for Critical/High findings

Please include steps to reproduce, affected endpoint/screen, and impact without accessing or altering other users' data.

---

## 2. Breach Readiness & Incident Response Runbook

### Phase A — Detection & Containment (0–2 Hours)
1. **Verify scope:** Inspect Vercel/Render logs, Supabase database activity, and `/admin/audit` (`audit_logs`) for unauthorized access, brute-force attempts, or suspicious admin actions.
2. **Rotate secrets immediately:**
   - Rotate `JWT_SECRET`, `ADMIN_JWT_SECRET`, `DATABASE_URL` password, `GROQ_API_KEY`, `TURNSTILE_SECRET_KEY`, `ADMIN_PASSWORD`, and Google OAuth secrets if compromise is suspected.
   - Restart backend instances so active ephemeral or rotated secrets invalidate compromised JWTs immediately.
3. **Lock down compromised accounts:** Block abusive user accounts (`POST /api/admin/users/{id}/block`) or suspend affected host stations (`POST /api/admin/hosts/{id}/suspend`), and restrict admin access via `ADMIN_ALLOWED_IPS` if needed.

### Phase B — Regulatory & User Notification (India DPDP Act / CERT-In)
1. **CERT-In Reporting (Cyber Security Directions):** Report qualifying cyber security incidents to CERT-In (`incident@cert-in.org.in`) within **6 hours** of noticing or being brought to notice where required.
2. **Data Protection Board of India (DPB) & Data Principals:** In the event of a personal data breach likely to affect users under the Digital Personal Data Protection Act, 2023:
   - Notify the **Data Protection Board of India** without undue delay with the nature, categories/volume of records affected, likely impact, and mitigation taken.
   - Notify affected **Data Principals (users/hosts)** in plain language via registered email/in-app notice describing what occurred, protective steps taken, and Grievance Officer contact details.

### Phase C — Post-Incident Review & Evidence Preservation
- Preserve audit logs (`audit_logs`, `user_consents`), server logs, and schema migration records for forensic review.
- Add regression tests in `backend/tests/` before deploying permanent patches.

---

## 3. Supported Security Controls Summary
- Bcrypt password hashing (`>= 8` char user passwords; strong env-configured admin credentials)
- Short-lived HS256 JWTs (`httpOnly` / `Secure` / `SameSite` cookies + Origin CSRF verification + `flutter_secure_storage`)
- Magic-byte validated host image uploads (`<= 5 MB`, EXIF/GPS metadata stripped via Pillow, served via `nosniff` media endpoint)
- Strict explicit `CORS_ORIGINS`, security headers (`CSP`, `HSTS`, `X-Frame-Options: DENY`, `nosniff`), and rate limiting on auth, booking, AI explain, feedback, and grievance endpoints.
