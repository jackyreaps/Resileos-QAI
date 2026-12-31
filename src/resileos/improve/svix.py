"""Verify Resend / Svix Standard Webhooks signatures. Fail closed."""
from __future__ import annotations

import base64
import hashlib
import hmac
import time
from typing import Mapping

SKEW_SEC = 300


def _header(headers: Mapping[str, str], *names: str) -> str:
    lowered = {str(k).lower(): str(v) for k, v in headers.items()}
    for name in names:
        value = lowered.get(name.lower(), "").strip()
        if value:
            return value
    return ""


def _secret_bytes(secret: str) -> bytes | None:
    raw = str(secret or "").strip()
    if not raw:
        return None
    if raw.startswith("whsec_"):
        raw = raw[6:]
    try:
        return base64.b64decode(raw)
    except Exception:
        return raw.encode("utf-8")


def verify_svix_signature(
    payload: bytes,
    headers: Mapping[str, str],
    secret: str,
    *,
    now: float | None = None,
) -> bool:
    """True only when the Standard Webhooks signature matches."""
    key = _secret_bytes(secret)
    if not key:
        return False
    msg_id = _header(headers, "svix-id", "webhook-id")
    timestamp = _header(headers, "svix-timestamp", "webhook-timestamp")
    signatures = _header(headers, "svix-signature", "webhook-signature")
    if not (msg_id and timestamp and signatures):
        return False
    try:
        ts = int(timestamp)
    except ValueError:
        return False
    clock = time.time() if now is None else float(now)
    if abs(clock - ts) > SKEW_SEC:
        return False
    signed = f"{msg_id}.{timestamp}.".encode("utf-8") + payload
    digest = hmac.new(key, signed, hashlib.sha256).digest()
    expected = base64.b64encode(digest).decode("ascii")
    for piece in signatures.split():
        version, _, value = piece.partition(",")
        if version != "v1" or not value:
            continue
        if hmac.compare_digest(value, expected):
            return True
    return False


def sign_svix_payload(payload: bytes, secret: str, msg_id: str, timestamp: int) -> str:
    """Test helper: build a v1 signature header for ``payload``."""
    key = _secret_bytes(secret)
    if not key:
        raise ValueError("secret required")
    signed = f"{msg_id}.{timestamp}.".encode("utf-8") + payload
    digest = hmac.new(key, signed, hashlib.sha256).digest()
    return "v1," + base64.b64encode(digest).decode("ascii")
