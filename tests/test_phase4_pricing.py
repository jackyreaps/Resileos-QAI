"""Phase 4 pricing, Stripe fallback, and credit-pack entitlements."""
from __future__ import annotations

import hashlib
import hmac
import json
import sys
import time
from pathlib import Path

from fastapi.testclient import TestClient

from resileos.config.tiers import (
    api_access_allowed,
    checkout_plan,
    credit_pack_snapshot,
    default_snapshot,
    load_credit_pack,
    load_tiers,
    stripe_price_env,
)
from resileos.telemetry.metering import default_meter

ROOT = Path(__file__).resolve().parents[1]
PUBLIC = ROOT / "landing" / "public"
API_DIR = ROOT / "landing" / "api"
if str(API_DIR) not in sys.path:
    sys.path.insert(0, str(API_DIR))


def test_plus_quotas_and_credit_pack_defaults():
    tiers = load_tiers({})
    pack = load_credit_pack({})
    assert tiers["FREE"]["price_usd"] == 0
    assert tiers["PLUS"]["price_usd"] == 20
    assert tiers["PLUS"]["state_steps"] == 20000
    assert tiers["PLUS"]["hdrift_escalations"] == 600
    assert tiers["PRO_API"]["price_usd"] == 79
    assert tiers["PRO_API"]["state_steps"] == 100000
    assert tiers["PRO_API"]["hdrift_escalations"] == 2500
    assert tiers["PRO_API"]["overage_usd"] == 5
    assert tiers["PRO_API"]["overage_state_steps"] == 50000
    assert pack["plan"] == "topup_5"
    assert pack["price_usd"] == 5
    assert pack["state_steps"] == 10000
    assert pack["hdrift_escalations"] == 250
    assert pack["stripe_price_env"] == "STRIPE_PRICE_TOPUP_5"
    assert pack["unlocks_api_key"] is False
    assert credit_pack_snapshot()["unlocks_hosted_session"] is True
    assert set(default_snapshot()) == {"FREE", "PLUS", "PRO_API", "ENTERPRISE"}


def test_topup_does_not_unlock_api_keys_for_free_or_plus():
    assert api_access_allowed("FREE") is False
    assert api_access_allowed("PLUS") is False
    assert api_access_allowed("PRO_API") is True
    assert api_access_allowed("ENTERPRISE") is True
    pack = load_credit_pack({})
    assert pack["unlocks_api_key"] is False
    assert checkout_plan("topup_5") == "topup_5"
    assert checkout_plan("topup_10") == "topup_5"
    assert stripe_price_env("topup_5") == "STRIPE_PRICE_TOPUP_5"


def test_pricing_page_matches_phase4_architecture():
    html = (PUBLIC / "pricing.html").read_text(encoding="utf-8")
    for text in (
        "Free",
        "$0",
        "Plus",
        "$20",
        "Pro API",
        "$79",
        "100,000 state_steps",
        "2,500 hdrift_escalations",
        "$5 per +50,000 state_steps",
        "$5 credit pack",
        "10,000 state_steps",
        "250 hdrift_escalations",
        "UI_ONLY",
        "X-API-Key",
        ".rslz",
        "41,226,240",
        "$0.01124910",
        'href="/how-it-works#economics"',
        'data-checkout="plus"',
        'data-checkout="pro_api"',
        'data-checkout="topup_5"',
    ):
        assert text in html, text
    for gone in (
        "Builder",
        "$29",
        "Founding Builder",
        "Team $99",
        "$99 / mo",
        "$10 credit pack",
        "25,000 state_steps",
        'data-checkout="topup_10"',
    ):
        assert gone not in html, gone


def _billing_client(monkeypatch, tmp_path, **env):
    monkeypatch.setenv("API_KEYS_PATH", str(tmp_path / "api_keys.json"))
    monkeypatch.setenv("CLAIM_DIR", str(tmp_path / "claims"))
    for key in (
        "STRIPE_SECRET_KEY",
        "STRIPE_PRICE_PLUS",
        "STRIPE_PRICE_PRO_API",
        "STRIPE_PRICE_TOPUP_5",
        "STRIPE_PRICE_PRO_OVERAGE",
        "STRIPE_WEBHOOK_SECRET",
    ):
        monkeypatch.delenv(key, raising=False)
    for key, value in env.items():
        monkeypatch.setenv(key, value)
    import importlib
    import server as billing

    importlib.reload(billing)
    return TestClient(billing.app), billing


def test_checkout_preview_fallback_when_stripe_env_unset(monkeypatch, tmp_path):
    client, _billing = _billing_client(monkeypatch, tmp_path)
    missing_secret = client.post("/api/create-checkout-session", json={"plan": "plus"})
    assert missing_secret.status_code == 503
    assert "preview" in missing_secret.json()["detail"].lower()
    client, _billing = _billing_client(
        monkeypatch, tmp_path, STRIPE_SECRET_KEY="sk_test_preview"
    )
    missing_price = client.post("/api/create-checkout-session", json={"plan": "pro_api"})
    assert missing_price.status_code == 503
    assert "STRIPE_PRICE_PRO_API" in missing_price.json()["detail"]
    bad_plan = client.post("/api/create-checkout-session", json={"plan": "starter"})
    assert bad_plan.status_code == 400


def _sign(payload: bytes, secret: str) -> str:
    ts = str(int(time.time()))
    digest = hmac.new(secret.encode(), f"{ts}.".encode() + payload, hashlib.sha256).hexdigest()
    return f"t={ts},v1={digest}"


def test_webhook_topup_is_idempotent_and_does_not_mint_keys(monkeypatch, tmp_path):
    default_meter().reset()
    secret = "whsec_test_phase4"
    client, billing = _billing_client(
        monkeypatch,
        tmp_path,
        STRIPE_WEBHOOK_SECRET=secret,
        STRIPE_SECRET_KEY="sk_test_preview",
    )
    event = {
        "id": "evt_topup_1",
        "type": "checkout.session.completed",
        "data": {
            "object": {
                "id": "cs_test_topup1",
                "customer": "cus_1",
                "customer_email": "free@example.com",
                "metadata": {"plan": "topup_5"},
            }
        },
    }
    payload = json.dumps(event).encode()
    headers = {"stripe-signature": _sign(payload, secret)}
    first = client.post("/api/stripe/webhook", content=payload, headers=headers)
    assert first.status_code == 200, first.text
    second = client.post("/api/stripe/webhook", content=payload, headers=headers)
    assert second.status_code == 200, second.text
    credits = default_meter().credits("free@example.com")
    assert credits["state_steps"] == 10000
    assert credits["hdrift_escalations"] == 250
    keys_path = tmp_path / "api_keys.json"
    if keys_path.exists():
        stored = json.loads(keys_path.read_text(encoding="utf-8"))
        assert stored == {}
    billing.default_meter().reset()


def test_legacy_topup_10_webhook_credits_the_five_dollar_pack(monkeypatch, tmp_path):
    default_meter().reset()
    secret = "whsec_test_legacy_topup"
    client, billing = _billing_client(
        monkeypatch,
        tmp_path,
        STRIPE_WEBHOOK_SECRET=secret,
        STRIPE_SECRET_KEY="sk_test_preview",
    )
    event = {
        "id": "evt_topup_legacy",
        "type": "checkout.session.completed",
        "data": {
            "object": {
                "id": "cs_test_legacy",
                "customer": "cus_legacy",
                "customer_email": "legacy@example.com",
                "metadata": {"plan": "topup_10"},
            }
        },
    }
    payload = json.dumps(event).encode()
    headers = {"stripe-signature": _sign(payload, secret)}
    response = client.post("/api/stripe/webhook", content=payload, headers=headers)
    assert response.status_code == 200, response.text
    credits = default_meter().credits("legacy@example.com")
    assert credits["state_steps"] == 10000
    assert credits["hdrift_escalations"] == 250
    billing.default_meter().reset()


def test_billing_preview_and_webhook_work_without_stripe_package(monkeypatch, tmp_path):
    """CI does not install stripe; fallback and signed webhooks must still work."""
    default_meter().reset()
    client, billing = _billing_client(
        monkeypatch,
        tmp_path,
        STRIPE_WEBHOOK_SECRET="whsec_missing_sdk",
        STRIPE_SECRET_KEY="sk_test_preview",
        STRIPE_PRICE_PLUS="price_plus_preview",
    )
    monkeypatch.setattr(billing, "load_stripe", lambda: None)

    missing_price = client.post("/api/create-checkout-session", json={"plan": "pro_api"})
    assert missing_price.status_code == 503
    assert "preview" in missing_price.json()["detail"].lower()

    configured = client.post("/api/create-checkout-session", json={"plan": "plus"})
    assert configured.status_code == 503
    assert "stripe package is not installed" in configured.json()["detail"].lower()

    event = {
        "id": "evt_topup_nosdk",
        "type": "checkout.session.completed",
        "data": {
            "object": {
                "id": "cs_test_nosdk",
                "customer": "cus_nosdk",
                "customer_email": "nosdk@example.com",
                "metadata": {"plan": "topup_5"},
            }
        },
    }
    payload = json.dumps(event).encode()
    headers = {"stripe-signature": _sign(payload, "whsec_missing_sdk")}
    first = client.post("/api/stripe/webhook", content=payload, headers=headers)
    assert first.status_code == 200, first.text
    second = client.post("/api/stripe/webhook", content=payload, headers=headers)
    assert second.status_code == 200, second.text
    credits = default_meter().credits("nosdk@example.com")
    assert credits["state_steps"] == 10000
    billing.default_meter().reset()
