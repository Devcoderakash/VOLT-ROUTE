"""Shared security utilities: input sanitization, Turnstile verification, rate limiting, CSRF guard, and EXIF-safe photo processing."""
import io
import math
import os
import re
import threading
import time
import uuid
from datetime import datetime, timezone
from typing import Any, Optional

import httpx
from fastapi import HTTPException, Request
from PIL import Image, ImageOps

CONSENT_VERSION = "2026-12-v1"
ALLOWED_CONSENT_PURPOSES = (
    "account_auth",
    "location_charging",
    "phone_booking_host",
    "essential_cookies",
)
MAX_PHOTO_UPLOAD_BYTES = 5 * 1024 * 1024  # 5 MB

_CONTROL_CHARS_RE = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")
_SCRIPT_BLOCK_RE = re.compile(r"<\s*(script|style|iframe|object|embed)[^>]*>.*?<\s*/\s*\1\s*>", re.IGNORECASE | re.DOTALL)
_HTML_TAG_RE = re.compile(r"<[^>]+>")


def sanitize_text(value: Optional[str], max_len: int = 500) -> Optional[str]:
    """Strip control characters, script/HTML blocks, and angle brackets from user-supplied text."""
    if value is None:
        return None
    cleaned = _CONTROL_CHARS_RE.sub("", str(value))
    cleaned = _SCRIPT_BLOCK_RE.sub("", cleaned)
    cleaned = _HTML_TAG_RE.sub("", cleaned)
    cleaned = cleaned.replace("<", "").replace(">", "").strip()
    if max_len > 0 and len(cleaned) > max_len:
        cleaned = cleaned[:max_len].strip()
    return cleaned


def mask_phone(phone: Optional[str]) -> str:
    digits = "".join(ch for ch in str(phone or "") if ch.isdigit())
    if len(digits) < 6:
        return "****"
    return f"{digits[:2]}****{digits[-4:]}"


def mask_upi(upi_id: Optional[str]) -> str:
    raw = str(upi_id or "").strip()
    if "@" not in raw:
        return "***"
    handle, provider = raw.split("@", 1)
    prefix = handle[:2] if len(handle) >= 2 else handle[:1]
    return f"{prefix}***@{provider}"


class SlidingRateLimiter:
    """Thread-safe per-key sliding-window rate limiter with temporary lockout."""

    def __init__(self, max_attempts: int = 10, window_sec: int = 60, lockout_sec: int = 120):
        self.max_attempts = max_attempts
        self.window_sec = window_sec
        self.lockout_sec = lockout_sec
        self._lock = threading.Lock()
        self._attempts: dict[str, list[float]] = {}
        self._locked_until: dict[str, float] = {}

    def _evict_expired(self, key: str, now: float) -> list[float]:
        cutoff = now - self.window_sec
        recent = [t for t in self._attempts.get(key, []) if t > cutoff]
        self._attempts[key] = recent
        return recent

    def check_allowed(self, key: str, message: str = "Rate limit exceeded. Please wait before trying again.") -> None:
        now = time.monotonic()
        with self._lock:
            locked = self._locked_until.get(key, 0.0)
            if locked > now:
                retry_after = max(1, math.ceil(locked - now))
                raise HTTPException(
                    status_code=429,
                    detail=f"{message} Retry after {retry_after}s.",
                    headers={"Retry-After": str(retry_after)},
                )
            recent = self._evict_expired(key, now)
            if len(recent) >= self.max_attempts:
                self._locked_until[key] = now + self.lockout_sec
                raise HTTPException(
                    status_code=429,
                    detail=f"{message} Locked for {self.lockout_sec}s.",
                    headers={"Retry-After": str(self.lockout_sec)},
                )

    def consume(self, key: str, message: str = "Too many requests. Please slow down.") -> None:
        now = time.monotonic()
        with self._lock:
            locked = self._locked_until.get(key, 0.0)
            if locked > now:
                retry_after = max(1, math.ceil(locked - now))
                raise HTTPException(
                    status_code=429,
                    detail=f"{message} Retry after {retry_after}s.",
                    headers={"Retry-After": str(retry_after)},
                )
            recent = self._evict_expired(key, now)
            if len(recent) >= self.max_attempts:
                self._locked_until[key] = now + self.lockout_sec
                raise HTTPException(
                    status_code=429,
                    detail=f"{message} Try again in {self.lockout_sec}s.",
                    headers={"Retry-After": str(self.lockout_sec)},
                )
            recent.append(now)
            self._attempts[key] = recent

    def record_failure(self, key: str) -> None:
        now = time.monotonic()
        with self._lock:
            recent = self._evict_expired(key, now)
            recent.append(now)
            self._attempts[key] = recent
            if len(recent) >= self.max_attempts:
                self._locked_until[key] = now + self.lockout_sec

    def clear(self, key: str) -> None:
        with self._lock:
            self._attempts.pop(key, None)
            self._locked_until.pop(key, None)


def get_client_ip(request: Request) -> str:
    xff = request.headers.get("x-forwarded-for", "").strip()
    if xff:
        return xff.split(",")[0].strip()
    return request.client.host if request.client else "unknown"


def is_production_env() -> bool:
    return bool(
        os.environ.get("VERCEL")
        or os.environ.get("RENDER")
        or os.environ.get("APP_ENV", "").strip().lower() in ("prod", "production")
        or os.environ.get("ENV", "").strip().lower() in ("prod", "production")
    )


def should_expose_api_docs() -> bool:
    flag = os.environ.get("ENABLE_API_DOCS", "").strip().lower()
    if flag in ("1", "true", "yes"):
        return True
    if flag in ("0", "false", "no"):
        return False
    return not is_production_env()


def verify_turnstile_token(
    token: Optional[str],
    client_ip: str,
    expected_action: Optional[str] = None,
) -> None:
    """Verify Cloudflare Turnstile response token when TURNSTILE_SECRET_KEY is configured."""
    secret = os.environ.get("TURNSTILE_SECRET_KEY", "").strip()
    if not secret or secret.startswith("YOUR_") or secret.startswith("REPLACE_"):
        return

    tok = (token or "").strip()
    if not tok or len(tok) > 2048:
        raise HTTPException(status_code=403, detail="CAPTCHA verification required.")

    try:
        resp = httpx.post(
            "https://challenges.cloudflare.com/turnstile/v0/siteverify",
            data={
                "secret": secret,
                "response": tok,
                "remoteip": client_ip,
            },
            timeout=8.0,
        )
        if resp.status_code != 200:
            raise HTTPException(status_code=403, detail="CAPTCHA verification service failed.")
        payload = resp.json()
    except HTTPException:
        raise
    except Exception:
        raise HTTPException(status_code=403, detail="CAPTCHA verification failed.")

    if not payload.get("success"):
        raise HTTPException(status_code=403, detail="CAPTCHA verification failed. Please retry.")

    if expected_action and payload.get("action") and payload.get("action") != expected_action:
        raise HTTPException(status_code=403, detail="CAPTCHA action mismatch.")

    raw_hosts = os.environ.get("TURNSTILE_HOSTNAMES", "").strip()
    if raw_hosts:
        allowed_hosts = {h.strip().lower() for h in raw_hosts.split(",") if h.strip()}
        host = str(payload.get("hostname") or "").strip().lower()
        if allowed_hosts and host not in allowed_hosts:
            raise HTTPException(status_code=403, detail="CAPTCHA hostname mismatch.")


def check_cookie_csrf(request: Request, cookie_name: str, allowed_origins: list[str]) -> None:
    """Enforce Origin check on state-changing requests authenticated solely by cookies."""
    if request.method in ("GET", "HEAD", "OPTIONS"):
        return
    auth_header = (request.headers.get("authorization") or "").strip()
    if auth_header.lower().startswith("bearer "):
        return
    if not request.cookies.get(cookie_name):
        return

    origin = (request.headers.get("origin") or "").strip().rstrip("/")
    referer = (request.headers.get("referer") or "").strip()
    if origin:
        if origin not in allowed_origins and not origin.startswith("http://localhost") and not origin.startswith("http://127.0.0.1"):
            raise HTTPException(status_code=403, detail="Cross-site request blocked (CSRF protection).")
        return
    if referer:
        from urllib.parse import urlparse
        parsed = urlparse(referer)
        ref_origin = f"{parsed.scheme}://{parsed.netloc}".rstrip("/")
        if ref_origin and ref_origin not in allowed_origins and not ref_origin.startswith("http://localhost") and not ref_origin.startswith("http://127.0.0.1"):
            raise HTTPException(status_code=403, detail="Cross-site referer blocked (CSRF protection).")


def validate_and_strip_image(raw_bytes: bytes, max_bytes: int = MAX_PHOTO_UPLOAD_BYTES) -> tuple[bytes, str, str]:
    """
    Validate magic bytes strictly (JPEG/PNG/WebP only), enforce max size, verify pixel data,
    and re-encode cleanly to strip all EXIF/GPS metadata.
    Returns: (clean_bytes, mime_type, extension)
    """
    if not raw_bytes:
        raise HTTPException(status_code=400, detail="Uploaded image file is empty.")
    if len(raw_bytes) > max_bytes:
        raise HTTPException(status_code=413, detail="Image size exceeds the 5 MB upload limit.")

    fmt: Optional[str] = None
    if raw_bytes.startswith(b"\xff\xd8\xff"):
        fmt = "JPEG"
    elif raw_bytes.startswith(b"\x89PNG\r\n\x1a\n"):
        fmt = "PNG"
    elif len(raw_bytes) >= 12 and raw_bytes[:4] == b"RIFF" and raw_bytes[8:12] == b"WEBP":
        fmt = "WEBP"
    else:
        raise HTTPException(status_code=400, detail="Only valid JPG, PNG, or WebP images are permitted.")

    try:
        with Image.open(io.BytesIO(raw_bytes)) as probe:
            probe.verify()
        with Image.open(io.BytesIO(raw_bytes)) as img:
            if img.format != fmt:
                raise HTTPException(status_code=400, detail="Image content does not match supported format.")
            oriented = ImageOps.exif_transpose(img)
            oriented.thumbnail((1600, 1600))
            clean_mode = "RGBA" if (fmt in ("PNG", "WEBP") and oriented.mode in ("RGBA", "LA", "PA")) else "RGB"
            # Build fresh Image from raw pixels so zero EXIF/GPS/comment chunks survive
            clean_img = Image.new(clean_mode, oriented.size)
            clean_img.paste(oriented.convert(clean_mode))
            out_buf = io.BytesIO()
            if fmt == "JPEG":
                clean_img.save(out_buf, format="JPEG", quality=85, optimize=True)
                return out_buf.getvalue(), "image/jpeg", "jpg"
            if fmt == "PNG":
                clean_img.save(out_buf, format="PNG", optimize=True)
                return out_buf.getvalue(), "image/png", "png"
            clean_img.save(out_buf, format="WEBP", quality=85)
            return out_buf.getvalue(), "image/webp", "webp"
    except HTTPException:
        raise
    except Exception:
        raise HTTPException(status_code=400, detail="Corrupted or unsupported image payload.")


def record_user_consent_rows(
    conn: Any,
    user_id: str,
    purposes: list[str],
    granted: bool,
    consent_text: str,
    ip_address: Optional[str] = None,
    version: str = CONSENT_VERSION,
) -> None:
    now_iso = datetime.now(timezone.utc).isoformat()
    for p in purposes:
        if p not in ALLOWED_CONSENT_PURPOSES:
            continue
        conn.execute(
            """
            INSERT INTO user_consents (
                consent_id, user_id, purpose, version, granted, consent_text, ip_address, created_at, withdrawn_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                f"CNS-{uuid.uuid4().hex[:10].upper()}",
                user_id,
                p,
                version,
                1 if granted else 0,
                sanitize_text(consent_text, max_len=400),
                sanitize_text(ip_address, max_len=64),
                now_iso,
                None if granted else now_iso,
            ),
        )
