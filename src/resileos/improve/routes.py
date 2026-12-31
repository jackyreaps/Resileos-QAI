"""HTTP routes for telemetry, owner reports, inbound mail, and queue status."""
from __future__ import annotations

import json
import logging
import os
import time
from collections import defaultdict, deque
from typing import Any

from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.responses import JSONResponse

from resileos.improve.queue import default_queue
from resileos.improve.redact import redact_text
from resileos.improve.signals import note_failed_api, note_frontend_error
from resileos.improve.svix import verify_svix_signature

log = logging.getLogger("resileos.improve")

_RATE: dict[str, deque[float]] = defaultdict(lambda: deque(maxlen=60))
_RATE_LIMIT = 20
_RATE_WINDOW = 60.0


def _client_ip(request: Request) -> str:
    forwarded = (request.headers.get("x-forwarded-for") or "").split(",")[0].strip()
    return forwarded or (request.client.host if request.client else "unknown")


def _rate_ok(key: str) -> bool:
    now = time.time()
    bucket = _RATE[key]
    while bucket and now - bucket[0] > _RATE_WINDOW:
        bucket.popleft()
    if len(bucket) >= _RATE_LIMIT:
        return False
    bucket.append(now)
    return True


def is_owner(request: Request) -> bool:
    if os.getenv("RESILEOS_AUTH_BYPASS", "0") == "1":
        return True
    try:
        from app import _AUTH_BYPASS

        if _AUTH_BYPASS:
            return True
    except Exception:
        pass
    from middleware.proxy_identity import admin_assertion, key_is_admin

    if key_is_admin(request.headers):
        return True
    path = request.url.path
    if admin_assertion(request.headers, request.method, path):
        return True
    # Admin proofs for non-/api/v1 paths are bound to the full path.
    secret = os.getenv("RESILEOS_PROXY_SECRET", "").strip()
    if len(secret) >= 16:
        import hashlib
        import hmac

        acct = (request.headers.get("x-resileos-admin") or "").strip().lower()
        ts = (request.headers.get("x-resileos-admin-ts") or "").strip()
        proof = (request.headers.get("x-resileos-admin-proof") or "").strip().lower()
        if acct and ts and proof:
            try:
                fresh = abs(time.time() - int(ts)) <= 300
            except ValueError:
                fresh = False
            message = f"admin\n{acct}\n{ts}\n{request.method.upper()}\n{path}"
            expect = hmac.new(secret.encode("utf-8"), message.encode("utf-8"), hashlib.sha256).hexdigest()
            if fresh and hmac.compare_digest(expect, proof):
                return True
    return False


def require_owner(request: Request) -> None:
    if not is_owner(request):
        raise HTTPException(403, "This page is for the owner.")


def _fetch_received_email(email_id: str) -> dict[str, Any]:
    key = (os.getenv("RESEND_API_KEY") or os.getenv("EMAIL_API_KEY") or "").strip()
    if not key or not email_id:
        return {}
    try:
        import requests

        response = requests.get(
            f"https://api.resend.com/emails/receiving/{email_id}",
            headers={"Authorization": f"Bearer {key}"},
            timeout=8,
        )
        if response.status_code >= 400:
            return {}
        data = response.json()
        return data if isinstance(data, dict) else {}
    except Exception as exc:
        log.warning("resend receive fetch failed: %s", type(exc).__name__)
        return {}


def register_improve_routes(app: FastAPI, auth_dep: Any) -> None:
    @app.post("/api/telemetry/error")
    async def telemetry_error(request: Request) -> dict[str, Any]:
        if not _rate_ok(_client_ip(request)):
            raise HTTPException(429, "Too many error reports. Wait a minute.")
        try:
            payload = await request.json()
        except Exception:
            payload = {}
        if not isinstance(payload, dict):
            payload = {}
        kind = str(payload.get("kind") or "frontend")
        if kind == "failed_api":
            note_failed_api(str(payload.get("path") or ""), int(payload.get("status") or 0))
        else:
            note_frontend_error(payload, path=str(payload.get("path") or ""))
        return {"ok": True}

    @app.post("/api/improve/report")
    async def manual_report(request: Request, _: None = Depends(auth_dep)) -> dict[str, Any]:
        require_owner(request)
        try:
            payload = await request.json()
        except Exception:
            payload = {}
        if not isinstance(payload, dict):
            payload = {}
        title = redact_text(payload.get("title") or payload.get("message") or "Owner report", limit=160)
        summary = redact_text(payload.get("summary") or payload.get("message") or title, limit=800)
        item = default_queue().submit(
            {
                "kind": payload.get("kind") or "bug",
                "class": payload.get("class"),
                "title": title,
                "summary": summary,
                "where": payload.get("where") or payload.get("path") or "owner",
                "path": payload.get("path") or "",
                "source": "owner",
                "suggested_fix": payload.get("suggested_fix") or "",
            },
            immediate=True,
        )
        return {"ok": True, "fingerprint": item.get("fingerprint"), "plain": "Thanks. The report is in the improvement queue."}

    @app.get("/api/improve/queue")
    async def queue_status(request: Request, _: None = Depends(auth_dep)) -> dict[str, Any]:
        require_owner(request)
        return default_queue().status_plain()

    @app.post("/api/improve/inbound")
    async def inbound_email(request: Request) -> JSONResponse:
        secret = (os.getenv("RESEND_WEBHOOK_SECRET") or "").strip()
        raw = await request.body()
        if not secret or not verify_svix_signature(raw, request.headers, secret):
            return JSONResponse({"detail": "Inbound email signature rejected."}, status_code=401)
        try:
            event = json.loads(raw.decode("utf-8") or "{}")
        except Exception:
            return JSONResponse({"detail": "Invalid webhook payload."}, status_code=400)
        if str(event.get("type") or "") not in {"email.received", "email.received.v1"}:
            return JSONResponse({"ok": True, "ignored": True})
        data = event.get("data") if isinstance(event.get("data"), dict) else {}
        email_id = str(data.get("email_id") or data.get("id") or "")
        fetched = {}
        if not (data.get("text") or data.get("html") or data.get("body")):
            fetched = _fetch_received_email(email_id)
        subject = redact_text(data.get("subject") or fetched.get("subject") or "Inbound email", limit=160)
        text = redact_text(
            data.get("text") or data.get("body") or fetched.get("text") or fetched.get("html") or subject,
            limit=800,
        )
        item = default_queue().submit(
            {
                "kind": "bug",
                "title": subject,
                "summary": text or subject,
                "where": "inbound-email",
                "source": "inbound_email",
                "unverified": True,
                "error_type": "inbound_email",
                "location": "inbound-email",
            },
            immediate=True,
        )
        return JSONResponse({"ok": True, "fingerprint": item.get("fingerprint")})
