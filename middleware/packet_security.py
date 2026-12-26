"""Programmatic packet-envelope middleware.

Strict ``FixedHeader128`` / ChaCha20-Poly1305 / replay checks apply only
to PRO_API and ENTERPRISE binary packet endpoints and requests. Browser
JSON and Pages session traffic from the FREE / PLUS web UI is left
untouched, including when a signed-in session also carries a legacy key.
"""
from __future__ import annotations

import os
from collections.abc import Mapping

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import JSONResponse

from resileos.config.tiers import (
    UPGRADE_PAYLOAD,
    api_access_allowed,
    normalize_tier,
)
from resileos.security.replay_guard import ReplayError, default_guard
from resileos.security.secure_packet import (
    PACKET_CONTENT_TYPES,
    PACKET_PATHS,
    PacketError,
    looks_like_packet,
    open_packet,
)

_JSON_TYPES = (
    "application/json",
    "application/problem+json",
    "multipart/form-data",
    "application/x-www-form-urlencoded",
    "text/plain",
    "text/event-stream",
)


def _header(headers: Mapping[str, str], name: str) -> str:
    value = headers.get(name)
    if value is None:
        value = headers.get(name.lower(), "")
    return str(value or "").strip()


def _content_type(headers: Mapping[str, str]) -> str:
    raw = _header(headers, "content-type").lower()
    return raw.split(";", 1)[0].strip()


def is_ui_session_request(headers: Mapping[str, str]) -> bool:
    """True when the Pages proxy signed a browser account session."""
    try:
        from middleware.proxy_identity import account_assertion
    except Exception:
        return False
    return account_assertion(headers) is not None


def is_browser_json_request(method: str, headers: Mapping[str, str]) -> bool:
    """Standard web-UI JSON / form / session traffic. Never packet-gated."""
    if method.upper() in {"GET", "HEAD", "OPTIONS"}:
        return True
    if is_ui_session_request(headers):
        return True
    if _header(headers, "x-resileos-trial") == "1":
        return True
    ctype = _content_type(headers)
    if not ctype:
        return False
    return any(ctype == item or ctype.endswith("+json") for item in _JSON_TYPES)


def is_packet_request(
    method: str,
    path: str,
    headers: Mapping[str, str],
    body: bytes | None = None,
) -> bool:
    """True only for programmatic binary packet endpoints or envelopes."""
    if is_browser_json_request(method, headers):
        return False
    normalized = path.rstrip("/") or "/"
    if normalized in PACKET_PATHS:
        return True
    ctype = _content_type(headers)
    if ctype in PACKET_CONTENT_TYPES:
        return True
    if body is not None and looks_like_packet(body):
        return True
    return False


def packet_tier_allowed(tier: str | None, plan: str | None = None) -> bool:
    return api_access_allowed(tier, plan)


def _decision_tier(request: Request) -> tuple[str, str, str]:
    decision = getattr(request.state, "resileos_decision", None)
    if decision is not None:
        return (
            str(getattr(decision, "kind", "") or ""),
            str(getattr(decision, "tier", "") or ""),
            str(getattr(decision, "plan", "") or ""),
        )
    try:
        from middleware.keyring import authenticate

        decision = authenticate(request.headers, increment=False)
    except Exception:
        return ("", "", "")
    request.state.resileos_decision = decision
    return (decision.kind, decision.tier, decision.plan)


def _packet_key(request: Request) -> bytes:
    raw = _header(request.headers, "x-api-key")
    if not raw:
        auth = _header(request.headers, "authorization")
        if auth.lower().startswith("bearer "):
            raw = auth[7:].strip()
    if raw:
        return raw.encode("utf-8")
    decision = getattr(request.state, "resileos_decision", None)
    key_id = str(getattr(decision, "key_id", "") or "")
    if key_id:
        return key_id.encode("utf-8")
    raise PacketError("missing packet key")


class PacketSecurityMiddleware(BaseHTTPMiddleware):
    """Validate binary packets for API-enabled tiers; skip browser JSON."""

    async def dispatch(self, request: Request, call_next):
        if os.getenv("RESILEOS_AUTH_BYPASS", "0") == "1":
            # Local bypass still leaves JSON alone. Packet paths continue
            # below so unit tests can exercise envelopes without keys.
            if not is_packet_request(
                request.method, request.url.path, request.headers
            ):
                return await call_next(request)

        body = b""
        if request.method.upper() not in {"GET", "HEAD", "OPTIONS"}:
            body = await request.body()

        if not is_packet_request(
            request.method, request.url.path, request.headers, body
        ):
            return await call_next(request)

        kind, tier, plan = _decision_tier(request)
        if kind == "session" or is_ui_session_request(request.headers):
            return await call_next(request)
        if not packet_tier_allowed(tier, plan):
            return JSONResponse(dict(UPGRADE_PAYLOAD), status_code=403)

        canonical = normalize_tier(tier, plan)
        if canonical not in {"PRO_API", "ENTERPRISE"}:
            return JSONResponse(dict(UPGRADE_PAYLOAD), status_code=403)

        try:
            opened = open_packet(body, _packet_key(request))
            identity = str(
                getattr(
                    getattr(request.state, "resileos_decision", None),
                    "key_id",
                    "",
                )
                or opened.header.key_id.hex()
            )
            default_guard().check(
                opened.header.nonce,
                opened.header.sequence,
                identity=identity,
            )
        except ReplayError:
            return JSONResponse(
                {"detail": "replayed packet nonce or sequence"},
                status_code=409,
            )
        except PacketError as exc:
            return JSONResponse({"detail": str(exc)}, status_code=400)
        except Exception:
            return JSONResponse({"detail": "packet rejected"}, status_code=400)

        request.state.resileos_packet = opened
        return await call_next(request)


__all__ = [
    "PacketSecurityMiddleware",
    "is_browser_json_request",
    "is_packet_request",
    "is_ui_session_request",
    "packet_tier_allowed",
]
