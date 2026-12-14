"""Google Sign-In verification, user JWT session management, and dependencies."""
import json
import logging
import os
import re
import secrets
import uuid
from datetime import datetime, timedelta, timezone
from typing import Any, Optional

import jwt
from fastapi import APIRouter, Depends, Header, HTTPException, Request, Response
from google.auth.transport import requests as google_requests
from google.oauth2 import id_token as google_id_token
from pydantic import BaseModel, Field

from db import DEFAULT_NOTIFICATION_PREFS, get_conn, hash_password, verify_password
from security import (
    CONSENT_VERSION,
    SlidingRateLimiter,
    get_client_ip,
    is_production_env,
    record_user_consent_rows,
    sanitize_text,
    verify_turnstile_token,
)

logger = logging.getLogger("voltroute.auth")
auth_router = APIRouter(prefix="/api/auth", tags=["auth"])

JWT_ALGORITHM = "HS256"
USER_COOKIE_NAME = "voltroute_user_session"
_EPHEMERAL_USER_JWT_SECRET = secrets.token_hex(32)
_GOOGLE_REQUEST_ADAPTER = google_requests.Request()
_WARNED_EPHEMERAL_SECRET = False

google_auth_rate_limiter = SlidingRateLimiter(max_attempts=15, window_sec=60, lockout_sec=60)


def _user_jwt_secret() -> str:
    global _WARNED_EPHEMERAL_SECRET
    env_secret = os.environ.get("JWT_SECRET", "").strip()
    if env_secret:
        return env_secret
    if is_production_env() and not _WARNED_EPHEMERAL_SECRET:
        _WARNED_EPHEMERAL_SECRET = True
        logger.warning("JWT_SECRET is unset in production; using ephemeral process secret.")
    return _EPHEMERAL_USER_JWT_SECRET


def _jwt_expire_hours() -> int:
    try:
        return max(1, int(os.environ.get("JWT_EXPIRE_HOURS", "24")))
    except ValueError:
        return 24


def _allowed_google_client_ids() -> set[str]:
    ids: set[str] = set()
    for env_key in ("GOOGLE_CLIENT_ID_WEB", "GOOGLE_CLIENT_ID_ANDROID"):
        raw = os.environ.get(env_key, "")
        for part in raw.split(","):
            val = part.strip()
            if val:
                ids.add(val)
    return ids


def serialize_user(row: Any) -> dict[str, Any]:
    d = dict(row)
    prefs = DEFAULT_NOTIFICATION_PREFS.copy()
    raw_prefs = d.get("notification_prefs")
    if isinstance(raw_prefs, str) and raw_prefs.strip():
        try:
            parsed = json.loads(raw_prefs)
            if isinstance(parsed, dict):
                prefs.update({k: bool(v) for k, v in parsed.items()})
        except Exception:
            pass
    return {
        "id": d["id"],
        "email": d.get("email"),
        "name": d.get("name"),
        "picture_url": d.get("picture_url"),
        "phone": d.get("phone"),
        "phone_verified": bool(d.get("phone_verified")),
        "role": d.get("role") or "driver",
        "jwt_role": "user",
        "created_at": d.get("created_at"),
        "last_login": d.get("last_login"),
        "is_blocked": bool(d.get("is_blocked") or d.get("blocked")),
        "language": d.get("language") or "en",
        "notification_prefs": prefs,
        "wallet_balance_paise": int(d.get("wallet_balance_paise") or 0),
        "session_due_paise": int(d.get("session_due_paise") or 0),
        "green_credits": int(d.get("green_credits") or 0),
    }


def _create_user_token(user_row: dict[str, Any]) -> tuple[str, str, int]:
    hours = _jwt_expire_hours()
    now = datetime.now(timezone.utc)
    exp = now + timedelta(hours=hours)
    payload = {
        "sub": user_row["id"],
        "role": "user",
        "user_role": user_row.get("role") or "driver",
        "google_sub": user_row.get("google_sub"),
        "scope": "user",
        "iat": int(now.timestamp()),
        "exp": int(exp.timestamp()),
    }
    token = jwt.encode(payload, _user_jwt_secret(), algorithm=JWT_ALGORITHM)
    return token, exp.isoformat(), hours * 3600


def _extract_user_jwt(request: Request, authorization: Optional[str]) -> Optional[str]:
    if authorization and authorization.lower().startswith("bearer "):
        tok = authorization[7:].strip()
        if tok:
            return tok
    cookie_tok = request.cookies.get(USER_COOKIE_NAME)
    if cookie_tok and cookie_tok.strip():
        return cookie_tok.strip()
    return None


def get_current_user(
    request: Request,
    authorization: Optional[str] = Header(default=None),
) -> dict[str, Any]:
    token = _extract_user_jwt(request, authorization)
    if not token:
        raise HTTPException(status_code=401, detail="Sign in with Google required")
    try:
        payload = jwt.decode(token, _user_jwt_secret(), algorithms=[JWT_ALGORITHM])
    except jwt.ExpiredSignatureError:
        raise HTTPException(status_code=401, detail="Session expired. Please sign in again.")
    except jwt.InvalidTokenError:
        raise HTTPException(status_code=401, detail="Invalid authentication token")

    if payload.get("scope") != "user" or payload.get("role") != "user":
        raise HTTPException(status_code=401, detail="Invalid user token scope")

    user_id = payload.get("sub")
    with get_conn() as conn:
        row = conn.execute(
            "SELECT * FROM users WHERE id = ? AND is_deleted = 0",
            (user_id,),
        ).fetchone()
    if not row:
        raise HTTPException(status_code=401, detail="User account not found")
    if row["is_blocked"] or row["blocked"]:
        raise HTTPException(status_code=403, detail="Your account has been suspended by an administrator.")
    return serialize_user(row)


class GoogleAuthRequest(BaseModel):
    id_token: str = Field(..., min_length=20, max_length=10000)
    age_confirmed_18_plus: Optional[bool] = None
    consent_accepted: Optional[bool] = None
    consent_version: str = Field(default=CONSENT_VERSION, max_length=32)
    cf_turnstile_response: Optional[str] = Field(default=None, max_length=2048)


def _enforce_signup_dpdp(age_ok: Optional[bool], consent_ok: Optional[bool], strict_required: bool) -> tuple[bool, bool]:
    if age_ok is False or (strict_required and age_ok is not True):
        raise HTTPException(status_code=422, detail="You must confirm you are 18 years or older to create an account.")
    if consent_ok is False or (strict_required and consent_ok is not True):
        raise HTTPException(status_code=422, detail="Explicit privacy consent is required to create an account.")
    return bool(age_ok), bool(consent_ok)


@auth_router.post("/google")
def google_sign_in(body: GoogleAuthRequest, request: Request, response: Response):
    ip = get_client_ip(request)
    google_auth_rate_limiter.check_allowed(ip)
    verify_turnstile_token(body.cf_turnstile_response, ip, expected_action="google_auth")

    allowed_ids = _allowed_google_client_ids()
    if not allowed_ids:
        raise HTTPException(
            status_code=503,
            detail="Google OAuth client IDs are not configured on the backend.",
        )

    try:
        idinfo = google_id_token.verify_oauth2_token(body.id_token, _GOOGLE_REQUEST_ADAPTER)
    except Exception:
        google_auth_rate_limiter.record_failure(ip)
        raise HTTPException(status_code=401, detail="Invalid or expired Google ID token")

    issuer = idinfo.get("iss")
    aud = idinfo.get("aud")
    email_verified = idinfo.get("email_verified")
    google_sub = idinfo.get("sub")
    email = (idinfo.get("email") or "").strip().lower()

    if issuer not in ("accounts.google.com", "https://accounts.google.com"):
        google_auth_rate_limiter.record_failure(ip)
        raise HTTPException(status_code=401, detail="Invalid Google token issuer")

    if aud not in allowed_ids:
        google_auth_rate_limiter.record_failure(ip)
        raise HTTPException(status_code=401, detail="Google token audience mismatch")

    if email_verified is not True:
        google_auth_rate_limiter.record_failure(ip)
        raise HTTPException(status_code=401, detail="Google account email must be verified")

    if not google_sub or not email:
        google_auth_rate_limiter.record_failure(ip)
        raise HTTPException(status_code=401, detail="Incomplete Google identity claims")

    google_name = sanitize_text(idinfo.get("name") or email.split("@")[0], max_len=80) or "EV Driver"
    google_pic = (idinfo.get("picture") or "").strip() or None
    now = datetime.now(timezone.utc).isoformat()
    strict_dpdp = os.environ.get("STRICT_DPDP_SIGNUP", "false").strip().lower() == "true"

    with get_conn() as conn:
        existing = conn.execute(
            "SELECT * FROM users WHERE google_sub = ?",
            (google_sub,),
        ).fetchone()

        if existing:
            if existing["is_blocked"] or existing["blocked"]:
                raise HTTPException(status_code=403, detail="Your account has been suspended by an administrator.")
            age_val = 1 if (existing["age_confirmed_18_plus"] or body.age_confirmed_18_plus is True) else 0
            conn.execute(
                """
                UPDATE users
                SET email = ?, name = COALESCE(NULLIF(name, ''), ?),
                    picture_url = COALESCE(?, picture_url),
                    last_login = ?, last_seen_at = ?,
                    age_confirmed_18_plus = ?
                WHERE id = ?
                """,
                (email, google_name, google_pic, now, now, age_val, existing["id"]),
            )
            if body.consent_accepted is True:
                record_user_consent_rows(
                    conn,
                    existing["id"],
                    ["account_auth", "essential_cookies"],
                    granted=True,
                    consent_text="Google Sign-In DPDP privacy consent accepted.",
                    ip_address=ip,
                    version=sanitize_text(body.consent_version, max_len=32) or CONSENT_VERSION,
                )
            user_row = dict(conn.execute("SELECT * FROM users WHERE id = ?", (existing["id"],)).fetchone())
        else:
            age_confirmed, consent_granted = _enforce_signup_dpdp(
                body.age_confirmed_18_plus, body.consent_accepted, strict_dpdp
            )
            user_id = f"USR-{uuid.uuid4().hex[:12].upper()}"
            conn.execute(
                """
                INSERT INTO users (
                    id, driver_token, google_sub, email, name, picture_url,
                    phone_verified, role, created_at, last_login, last_seen_at,
                    is_blocked, blocked, language, notification_prefs, is_deleted,
                    age_confirmed_18_plus
                ) VALUES (?, ?, ?, ?, ?, ?, 0, 'driver', ?, ?, ?, 0, 0, 'en', ?, 0, ?)
                """,
                (
                    user_id,
                    user_id,
                    google_sub,
                    email,
                    google_name,
                    google_pic,
                    now,
                    now,
                    now,
                    json.dumps(DEFAULT_NOTIFICATION_PREFS),
                    1 if age_confirmed else 0,
                ),
            )
            if consent_granted:
                record_user_consent_rows(
                    conn,
                    user_id,
                    ["account_auth", "essential_cookies"],
                    granted=True,
                    consent_text="Account creation & essential cookies DPDP privacy consent accepted.",
                    ip_address=ip,
                    version=sanitize_text(body.consent_version, max_len=32) or CONSENT_VERSION,
                )
            user_row = dict(conn.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone())

    google_auth_rate_limiter.clear(ip)
    return _issue_user_auth_response(user_row, request, response)


@auth_router.get("/me")
def auth_me(user: dict[str, Any] = Depends(get_current_user)):
    return user


@auth_router.post("/logout")
def auth_logout(request: Request, response: Response):
    secure_flag, samesite_flag = _cookie_policy(request)
    response.delete_cookie(key=USER_COOKIE_NAME, path="/", secure=secure_flag, samesite=samesite_flag)
    return {"ok": True}


EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
email_auth_rate_limiter = SlidingRateLimiter(max_attempts=8, window_sec=60, lockout_sec=120)


class EmailRegisterRequest(BaseModel):
    name: str = Field(..., min_length=2, max_length=80)
    email: str = Field(..., min_length=5, max_length=160)
    password: str = Field(..., min_length=8, max_length=128)
    phone: Optional[str] = Field(None, max_length=20)
    age_confirmed_18_plus: Optional[bool] = None
    consent_accepted: Optional[bool] = None
    consent_version: str = Field(default=CONSENT_VERSION, max_length=32)
    cf_turnstile_response: Optional[str] = Field(default=None, max_length=2048)


class EmailLoginRequest(BaseModel):
    email: str = Field(..., min_length=5, max_length=160)
    password: str = Field(..., min_length=1, max_length=128)
    cf_turnstile_response: Optional[str] = Field(default=None, max_length=2048)


class ForgotPasswordRequest(BaseModel):
    email: str = Field(..., min_length=5, max_length=160)


def _cookie_policy(request: Request) -> tuple[bool, str]:
    is_https = bool(
        os.environ.get("VERCEL")
        or os.environ.get("RENDER")
        or request.url.scheme == "https"
        or request.headers.get("x-forwarded-proto", "").lower() == "https"
    )
    origin = (request.headers.get("origin") or "").strip().lower()
    host = (request.headers.get("host") or "").strip().lower()
    cross_site = bool(origin.startswith("https://") and host and not origin.endswith(f"://{host}"))
    if is_https and cross_site:
        return True, "none"
    return is_https, "lax"


def _issue_user_auth_response(user_row: dict[str, Any], request: Request, response: Response) -> dict[str, Any]:
    token, exp_iso, max_age = _create_user_token(user_row)
    secure_flag, samesite_flag = _cookie_policy(request)
    response.set_cookie(
        key=USER_COOKIE_NAME,
        value=token,
        httponly=True,
        secure=secure_flag,
        samesite=samesite_flag,
        max_age=max_age,
        path="/",
    )
    return {
        "access_token": token,
        "token_type": "bearer",
        "expires_at": exp_iso,
        "expires_in_seconds": max_age,
        "user": serialize_user(user_row),
    }


@auth_router.post("/register")
def email_register(body: EmailRegisterRequest, request: Request, response: Response):
    ip = get_client_ip(request)
    email_auth_rate_limiter.check_allowed(ip)
    verify_turnstile_token(body.cf_turnstile_response, ip, expected_action="signup")

    email = sanitize_text(body.email, max_len=160).lower()
    if not EMAIL_RE.match(email):
        raise HTTPException(status_code=422, detail="Enter a valid email address")

    name = sanitize_text(body.name, max_len=80) or ""
    if len(name) < 2:
        raise HTTPException(status_code=422, detail="Name must be at least 2 characters")

    if len(body.password.strip()) < 8:
        raise HTTPException(status_code=422, detail="Password must be at least 8 characters")

    strict_dpdp = os.environ.get("STRICT_DPDP_SIGNUP", "false").strip().lower() == "true"
    age_confirmed, consent_granted = _enforce_signup_dpdp(
        body.age_confirmed_18_plus, body.consent_accepted, strict_dpdp
    )

    clean_phone: Optional[str] = None
    if body.phone and body.phone.strip():
        digits = re.sub(r"\D", "", body.phone)
        if len(digits) < 10 or len(digits) > 15:
            raise HTTPException(status_code=422, detail="Phone number must have 10 to 15 digits")
        clean_phone = sanitize_text(body.phone, max_len=20)

    now_iso = datetime.now(timezone.utc).isoformat()
    uid = str(uuid.uuid4())
    drv_tok = f"drv_{uuid.uuid4().hex[:16]}"
    pw_hash = hash_password(body.password)

    with get_conn() as conn:
        existing = conn.execute(
            "SELECT * FROM users WHERE LOWER(email) = LOWER(?) AND is_deleted = 0",
            (email,),
        ).fetchone()
        if existing:
            if existing["google_sub"] and not existing["password_hash"]:
                raise HTTPException(
                    status_code=409,
                    detail="This email uses Google Sign-In. Please continue with Google.",
                )
            raise HTTPException(status_code=409, detail="An account with this email already exists")

        conn.execute(
            """
            INSERT INTO users (
                id, driver_token, google_sub, email, password_hash, name, picture_url,
                phone, phone_verified, role, created_at, last_login, last_seen_at,
                language, notification_prefs, age_confirmed_18_plus
            ) VALUES (?, ?, NULL, ?, ?, ?, NULL, ?, 0, 'driver', ?, ?, ?, 'en', ?, ?)
            """,
            (
                uid,
                drv_tok,
                email,
                pw_hash,
                name,
                clean_phone,
                now_iso,
                now_iso,
                now_iso,
                json.dumps(DEFAULT_NOTIFICATION_PREFS),
                1 if age_confirmed else 0,
            ),
        )
        if consent_granted:
            purposes = ["account_auth", "essential_cookies"]
            if clean_phone:
                purposes.append("phone_booking_host")
            record_user_consent_rows(
                conn,
                uid,
                purposes,
                granted=True,
                consent_text="Email sign-up DPDP privacy consent accepted.",
                ip_address=ip,
                version=sanitize_text(body.consent_version, max_len=32) or CONSENT_VERSION,
            )
        created = conn.execute("SELECT * FROM users WHERE id = ?", (uid,)).fetchone()
        user_row = dict(created)

    email_auth_rate_limiter.clear(ip)
    return _issue_user_auth_response(user_row, request, response)


@auth_router.post("/login")
def email_login(body: EmailLoginRequest, request: Request, response: Response):
    ip = get_client_ip(request)
    email_auth_rate_limiter.check_allowed(ip)
    verify_turnstile_token(body.cf_turnstile_response, ip, expected_action="login")

    email = body.email.strip().lower()
    if not EMAIL_RE.match(email):
        raise HTTPException(status_code=422, detail="Enter a valid email address")

    now_iso = datetime.now(timezone.utc).isoformat()
    with get_conn() as conn:
        row = conn.execute(
            "SELECT * FROM users WHERE LOWER(email) = LOWER(?) AND is_deleted = 0",
            (email,),
        ).fetchone()
        if not row or not row["password_hash"]:
            email_auth_rate_limiter.record_failure(ip)
            raise HTTPException(status_code=401, detail="Invalid email or password")

        if not verify_password(body.password, row["password_hash"]):
            email_auth_rate_limiter.record_failure(ip)
            raise HTTPException(status_code=401, detail="Invalid email or password")

        if row["is_blocked"] or row["blocked"]:
            raise HTTPException(status_code=403, detail="Your account has been suspended by an administrator.")

        conn.execute(
            "UPDATE users SET last_login = ?, last_seen_at = ? WHERE id = ?",
            (now_iso, now_iso, row["id"]),
        )
        refreshed = conn.execute("SELECT * FROM users WHERE id = ?", (row["id"],)).fetchone()
        user_row = dict(refreshed)

    email_auth_rate_limiter.clear(ip)
    return _issue_user_auth_response(user_row, request, response)


@auth_router.post("/forgot-password")
def forgot_password(body: ForgotPasswordRequest, request: Request):
    ip = get_client_ip(request)
    email_auth_rate_limiter.check_allowed(ip)
    email_auth_rate_limiter.record_failure(ip)

    email = body.email.strip().lower()
    if not EMAIL_RE.match(email):
        raise HTTPException(status_code=422, detail="Enter a valid email address")

    # TODO: Integrate an email/OTP delivery provider (SMTP/Resend) and signed reset tokens.
    return {
        "ok": True,
        "status": "todo",
        "message": "Password reset email delivery is not configured yet (TODO: email service). Please sign in with Google or contact support.",
    }
