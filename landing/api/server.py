"""Billing + free-key API for the Resileos landing site.

Endpoints (public, CORS open to RESILEOS_LANDING_ORIGIN):
  GET  /healthz
  POST /api/free-key                 issue a free-tier key (no card)
  POST /api/create-checkout-session  Stripe Checkout for Plus / Pro API / top-up
  POST /api/stripe/webhook           Stripe webhooks
  GET  /api/config                   public price/link config (no secrets)

Key records are written in the same hashed format as Resileos-QAI
configs/api_keys.json so the API host can point API_KEYS_PATH at the
same file (or sync it).
"""
from __future__ import annotations

import hashlib
import hmac
import json
import os
import sys
import time
from collections import defaultdict
from pathlib import Path

_SRC = Path(__file__).resolve().parents[2] / "src"
if str(_SRC) not in sys.path:
    sys.path.insert(0, str(_SRC))

from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field, field_validator

from keys import (
    count_keys_for_email,
    downgrade_customer_to_free,
    mint_key,
    upgrade_by_customer,
)
from resileos.config.tiers import (
    checkout_plan,
    load_credit_pack,
    stripe_price_env,
)
from resileos.telemetry.metering import default_meter

ROOT = Path(__file__).resolve().parents[1]
PUBLIC = ROOT / "public"

app = FastAPI(title="Resileos Landing API", version="1.0.0")

_origin = os.getenv("RESILEOS_LANDING_ORIGIN", "*")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"] if _origin == "*" else [_origin],
    allow_credentials=False,
    allow_methods=["GET", "POST", "OPTIONS"],
    allow_headers=["*"],
)

def load_stripe():
    """Return the Stripe SDK when installed, else None.

    Preview fallback and webhook unit paths must work on hosts that never
    installed ``stripe``. Checkout session creation still uses the SDK when
    it is present and ``STRIPE_SECRET_KEY`` is set.
    """
    try:
        import stripe
    except ImportError:
        return None
    stripe.api_key = os.getenv("STRIPE_SECRET_KEY", "")
    return stripe


def stripe_secret_key() -> str:
    return os.getenv("STRIPE_SECRET_KEY", "").strip()


def verify_stripe_signature(payload: bytes, header: str, secret: str, now: float | None = None) -> bool:
    """Verify a Stripe ``t=,v1=`` webhook signature with HMAC-SHA256."""
    raw = str(header or "")
    secret_text = str(secret or "").strip()
    if not raw or not secret_text:
        return False
    parts: dict[str, str] = {}
    for piece in raw.split(","):
        key, _, value = piece.partition("=")
        parts[key.strip()] = value.strip()
    timestamp = parts.get("t", "")
    expected = parts.get("v1", "")
    if not timestamp or not expected:
        return False
    try:
        age = abs((time.time() if now is None else now) - float(timestamp))
    except ValueError:
        return False
    if age > 300:
        return False
    signed = f"{timestamp}.".encode("utf-8") + payload
    digest = hmac.new(secret_text.encode("utf-8"), signed, hashlib.sha256).hexdigest()
    return hmac.compare_digest(digest, expected)


# In-memory IP rate limit for free keys (process-local).
_free_hits: dict[str, list[float]] = defaultdict(list)
_FREE_RATE = int(os.getenv("FREE_KEY_RATE_PER_HOUR", "5"))


def _check_email(v: str | None) -> str | None:
    if v is None or v == "":
        return None
    v = v.strip()
    if "@" not in v or "." not in v.split("@")[-1]:
        raise ValueError("invalid email")
    return v


class FreeKeyRequest(BaseModel):
    email: str | None = None
    name: str = Field(default="free", max_length=64)

    @field_validator("email")
    @classmethod
    def _email(cls, v: str | None) -> str | None:
        return _check_email(v)


class CheckoutRequest(BaseModel):
    plan: str  # plus | pro_api | topup_10
    email: str | None = None

    @field_validator("email")
    @classmethod
    def _email(cls, v: str | None) -> str | None:
        return _check_email(v)


def _client_ip(request: Request) -> str:
    forwarded = request.headers.get("x-forwarded-for", "")
    if forwarded:
        return forwarded.split(",")[0].strip()
    if request.client:
        return request.client.host or "unknown"
    return "unknown"


def _rate_ok(ip: str) -> bool:
    now = time.monotonic()
    window = _free_hits[ip]
    cutoff = now - 3600.0
    while window and window[0] < cutoff:
        window.pop(0)
    if len(window) >= _FREE_RATE:
        return False
    window.append(now)
    return True


@app.get("/healthz")
def healthz() -> dict:
    return {"ok": True}


@app.get("/api/config")
def public_config() -> dict:
    """Non-secret config the landing page can fetch at runtime."""
    return {
        "api_base_url": os.getenv(
            "RESILEOS_API_BASE_URL", "https://api.yourdomain.dev/api/v1"
        ),
        "checkout_enabled": bool(os.getenv("STRIPE_SECRET_KEY")),
        "plans": {
            "free": {"price_display": "$0", "quota": 5000, "access_mode": "UI_ONLY"},
            "plus": {
                "price_display": "$20/mo",
                "quota": 20000,
                "access_mode": "UI_ONLY",
                "checkout": bool(os.getenv("STRIPE_SECRET_KEY") and os.getenv("STRIPE_PRICE_PLUS")),
            },
            "pro_api": {
                "price_display": "$79/mo",
                "quota": 100_000,
                "access_mode": "API_ENABLED",
                "checkout": bool(os.getenv("STRIPE_SECRET_KEY") and os.getenv("STRIPE_PRICE_PRO_API")),
                "overage": "$5 per +50,000 state_steps",
            },
            "topup_10": {
                "price_display": "$10 one-time",
                "state_steps": 25000,
                "hdrift_escalations": 500,
                "checkout": bool(os.getenv("STRIPE_SECRET_KEY") and os.getenv("STRIPE_PRICE_TOPUP_10")),
            },
            "enterprise": {"price_display": "Custom", "quota": 0, "access_mode": "API_ENABLED"},
        },
        "demo_namespace": {
            "status": "coming_soon",
            "note": (
                "A shared pre-seeded demo namespace is planned. "
                "It is not mounted on the API today."
            ),
        },
        "mouth_default": "off",
    }


@app.post("/api/free-key")
def issue_free_key(body: FreeKeyRequest, request: Request):
    """FREE and PLUS accounts cannot mint programmatic API keys."""
    from resileos.config.tiers import UPGRADE_PAYLOAD

    return JSONResponse(UPGRADE_PAYLOAD, status_code=403)


@app.post("/api/create-checkout-session")
def create_checkout(body: CheckoutRequest) -> dict:
    plan = checkout_plan(body.plan)
    price_env = stripe_price_env(plan) if plan else None
    if not plan or not price_env:
        raise HTTPException(400, detail="plan must be plus, pro_api, or topup_10")
    if not stripe_secret_key():
        raise HTTPException(
            503,
            detail="Stripe is not configured in this preview. Set STRIPE_SECRET_KEY to enable checkout.",
        )
    price_id = os.getenv(price_env, "")
    if not price_id:
        raise HTTPException(
            503,
            detail=f"Checkout is not configured in this preview. Missing {price_env}.",
        )
    stripe = load_stripe()
    if stripe is None:
        raise HTTPException(
            503,
            detail="Stripe is not configured in this preview. The stripe package is not installed.",
        )
    success = os.getenv("STRIPE_SUCCESS_URL", "").strip()
    site = os.getenv("RESILEOS_SITE_URL", "http://127.0.0.1:8787").rstrip("/")
    if not success:
        success = site + "/chat?checkout=success"
    elif "resileosai.fun" in success and "/chat" not in success.split("?", 1)[0]:
        origin = site if "resileosai.fun" in site else "https://resileosai.fun"
        success = origin.rstrip("/") + "/chat?checkout=success"
    joiner = "&" if "?" in success else "?"
    cancel = os.getenv(
        "STRIPE_CANCEL_URL",
        os.getenv("RESILEOS_SITE_URL", "http://127.0.0.1:8787") + "/#pricing",
    )
    try:
        session = stripe.checkout.Session.create(
            mode="payment" if plan == "topup_10" else "subscription",
            line_items=[{"price": price_id, "quantity": 1}],
            success_url=success + joiner + "session_id={CHECKOUT_SESSION_ID}",
            cancel_url=cancel,
            customer_email=str(body.email) if body.email else None,
            metadata={"plan": plan},
            allow_promotion_codes=True,
        )
    except Exception as e:
        raise HTTPException(502, detail=f"Stripe error: {e}") from e
    return {"id": session.id, "url": session.url}


@app.post("/api/stripe/webhook")
async def stripe_webhook(request: Request) -> dict:
    payload = await request.body()
    sig = request.headers.get("stripe-signature", "")
    secret = os.getenv("STRIPE_WEBHOOK_SECRET", "")
    if not secret:
        raise HTTPException(503, detail="STRIPE_WEBHOOK_SECRET not set")
    stripe = load_stripe()
    if stripe is not None:
        try:
            event = stripe.Webhook.construct_event(payload, sig, secret)
        except Exception as e:
            raise HTTPException(400, detail=f"Webhook signature error: {e}") from e
        if hasattr(event, "to_dict"):
            event = event.to_dict()
    else:
        if not verify_stripe_signature(payload, sig, secret):
            raise HTTPException(400, detail="Webhook signature error.")
        try:
            event = json.loads(payload.decode("utf-8"))
        except Exception as e:
            raise HTTPException(400, detail=f"Invalid webhook payload: {e}") from e
    etype = event["type"]
    data = event["data"]["object"]
    if hasattr(data, "to_dict"):
        data = data.to_dict()

    if etype == "checkout.session.completed":
        plan = checkout_plan((data.get("metadata") or {}).get("plan") or "plus") or "plus"
        email = data.get("customer_details", {}).get("email") or data.get(
            "customer_email"
        )
        customer_id = data.get("customer")
        sid = data.get("id")
        event_id = event.get("id")
        claim_dir = Path(os.getenv("CLAIM_DIR", str(ROOT / "data" / "claims")))
        claim_dir.mkdir(parents=True, exist_ok=True)
        seen_path = claim_dir / f"seen-{(event_id or sid or 'unknown')}.json"
        if seen_path.exists() or (sid and (claim_dir / f"seen-{sid}.json").exists()):
            return {"received": True, "duplicate": True}
        payload = {
            "plan": plan,
            "email": email,
            "attached": False,
            "api_access": plan in {"pro_api", "builder", "founding_builder", "team"},
            "base_url": os.getenv(
                "RESILEOS_API_BASE_URL",
                "https://api.yourdomain.dev/api/v1",
            ),
        }
        if plan == "topup_10":
            pack = load_credit_pack()
            account_key = str(email or customer_id or sid or "anonymous")
            granted = default_meter().grant_credit_pack(
                account_key, event_id=event_id, session_id=sid
            )
            payload.update(
                {
                    "tier": "FREE",
                    "credits": granted["credits"],
                    "duplicate": granted["duplicate"],
                    "state_steps": pack["state_steps"],
                    "hdrift_escalations": pack["hdrift_escalations"],
                    "header": None,
                }
            )
        elif plan == "plus":
            if customer_id:
                upgrade_by_customer(customer_id, plan="plus", email=email)
            payload.update({"tier": "PLUS", "quota": 20000, "header": None})
        else:
            mapped = plan if plan in ("builder", "founding_builder", "team", "pro_api") else "pro_api"
            if customer_id:
                upgrade_by_customer(customer_id, plan=mapped, email=email)
            payload.update({"tier": "PRO_API", "quota": 100000, "header": "X-API-Key"})
        if sid:
            (claim_dir / f"{sid}.json").write_text(
                __import__("json").dumps(payload),
                encoding="utf-8",
            )
        seen_path.write_text(__import__("json").dumps({"plan": plan}), encoding="utf-8")
        if sid:
            (claim_dir / f"seen-{sid}.json").write_text("{}", encoding="utf-8")

    elif etype == "customer.subscription.deleted":
        customer_id = data.get("customer")
        if customer_id:
            downgrade_customer_to_free(customer_id)

    elif etype in ("customer.subscription.updated",):
        customer_id = data.get("customer")
        items = ((data.get("items") or {}).get("data") or [])
        price_id = ((items[0] or {}).get("price") or {}).get("id") if items else None
        if customer_id and price_id:
            if price_id == os.getenv("STRIPE_PRICE_PLUS"):
                upgrade_by_customer(customer_id, plan="plus")
            elif price_id == os.getenv("STRIPE_PRICE_PRO_API"):
                upgrade_by_customer(customer_id, plan="pro_api")

    return {"received": True}


@app.get("/api/claim/{session_id}")
def claim_checkout_key(session_id: str) -> dict:
    """One-time redeem of the key issued by checkout.session.completed."""
    claim_dir = Path(os.getenv("CLAIM_DIR", str(ROOT / "data" / "claims")))
    path = claim_dir / f"{session_id}.json"
    if not path.exists():
        raise HTTPException(
            404,
            detail=(
                "Key not ready yet (webhook pending) or already claimed. "
                "Refresh in a few seconds, or check your email once mailer is wired."
            ),
        )
    import json

    payload = json.loads(path.read_text(encoding="utf-8"))
    path.unlink(missing_ok=True)
    return payload


# Serve the static site from the same process in local/dev deploys.
if PUBLIC.exists():
    index = PUBLIC / "index.html"
    assets_dir = PUBLIC / "assets"

    @app.get("/")
    def index_page():
        return FileResponse(index)

    if assets_dir.exists():
        app.mount("/assets", StaticFiles(directory=assets_dir), name="assets")
