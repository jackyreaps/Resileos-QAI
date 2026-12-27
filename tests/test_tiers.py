"""Tier config defaults, env overrides, and the programmatic API gate."""
from __future__ import annotations

import hashlib
import hmac
import json
import subprocess
import time
from pathlib import Path

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from middleware.auth import APIKeyMiddleware
from middleware.keyring import AuthError, authenticate, describe_usage, set_kv_reader
from resileos.config.tiers import (
    UPGRADE_PAYLOAD,
    api_access_allowed,
    default_snapshot,
    load_tiers,
    normalize_tier,
)

ROOT = Path(__file__).resolve().parents[1]
SECRET = "proxy-secret-value"
ADA = hashlib.sha256(b"account:ada@example.com").hexdigest()


def _isolate(monkeypatch, tmp_path):
    monkeypatch.setenv("USAGE_PATH", str(tmp_path / "usage.json"))
    monkeypatch.setenv("API_KEYS_PATH", str(tmp_path / "api_keys.json"))
    monkeypatch.delenv("RESILEOS_API_KEYS", raising=False)
    monkeypatch.delenv("RESILEOS_API_KEY", raising=False)
    monkeypatch.delenv("RESILEOS_AUTH_BYPASS", raising=False)
    monkeypatch.delenv("RESILEOS_PROXY_SECRET", raising=False)
    set_kv_reader(None)


def _client():
    app = FastAPI()

    @app.post("/api/v1/ping")
    def ping():
        return {"ok": True}

    app.add_middleware(APIKeyMiddleware)
    return TestClient(app)


def _account_headers(acct: str = ADA) -> dict[str, str]:
    ts = str(int(time.time()))
    proof = hmac.new(
        SECRET.encode(),
        f"account\n{acct}\n{ts}\n".encode(),
        hashlib.sha256,
    ).hexdigest()
    return {
        "X-Resileos-Account": acct,
        "X-Resileos-Account-Ts": ts,
        "X-Resileos-Account-Legacy": "",
        "X-Resileos-Account-Proof": proof,
    }


def test_placeholder_defaults_match_the_locked_pr1_table():
    tiers = load_tiers({})
    assert tiers["FREE"]["access_mode"] == "UI_ONLY"
    assert tiers["FREE"]["price_usd"] == 0
    assert tiers["FREE"]["state_steps"] == 500
    assert tiers["FREE"]["state_steps_period"] == "day"
    assert tiers["FREE"]["hdrift_escalations"] == 15
    assert tiers["PLUS"]["access_mode"] == "UI_ONLY"
    assert tiers["PLUS"]["price_usd"] == 20
    assert tiers["PLUS"]["state_steps"] == 20000
    assert tiers["PLUS"]["hdrift_escalations"] == 600
    assert tiers["PRO_API"]["access_mode"] == "API_ENABLED"
    assert tiers["PRO_API"]["price_usd"] == 79
    assert tiers["PRO_API"]["metered_overage"] is True
    assert tiers["PRO_API"]["state_steps"] == 100000
    assert tiers["PRO_API"]["hdrift_escalations"] == 2500
    assert tiers["ENTERPRISE"]["access_mode"] == "API_ENABLED"
    assert tiers["ENTERPRISE"]["price_usd"] is None
    assert tiers["ENTERPRISE"]["state_steps"] is None
    assert tiers["ENTERPRISE"]["hdrift_escalations"] is None


def test_env_overrides_replace_prices_and_quotas():
    tiers = load_tiers({
        "RESILEOS_TIER_FREE_PRICE_USD": "1.5",
        "RESILEOS_TIER_FREE_STATE_STEPS": "42",
        "RESILEOS_TIER_PLUS_HDRIFT_ESCALATIONS": "9",
        "RESILEOS_TIER_PRO_API_PRICE_USD": "99",
        "RESILEOS_TIER_ENTERPRISE_STATE_STEPS": "unlimited",
        "RESILEOS_TIER_ENTERPRISE_HDRIFT_ESCALATIONS": "8000",
        "RESILEOS_TIER_ENTERPRISE_PRICE_USD": "1200",
    })
    assert tiers["FREE"]["price_usd"] == 1.5
    assert tiers["FREE"]["state_steps"] == 42
    assert tiers["PLUS"]["hdrift_escalations"] == 9
    assert tiers["PRO_API"]["price_usd"] == 99
    assert tiers["ENTERPRISE"]["state_steps"] is None
    assert tiers["ENTERPRISE"]["hdrift_escalations"] == 8000
    assert tiers["ENTERPRISE"]["price_usd"] == 1200


def test_legacy_tier_names_normalize_onto_canonical_labels():
    assert normalize_tier("free") == "FREE"
    assert normalize_tier("plus") == "PLUS"
    assert normalize_tier("pro") == "PRO_API"
    assert normalize_tier("builder") == "PRO_API"
    assert normalize_tier("enterprise") == "ENTERPRISE"
    assert normalize_tier("org") == "ENTERPRISE"
    assert api_access_allowed("free") is False
    assert api_access_allowed("PLUS") is False
    assert api_access_allowed("pro") is True
    assert api_access_allowed("ENTERPRISE") is True


def test_python_and_js_default_tables_stay_in_parity():
    script = (
        "import { DEFAULT_TIERS, loadTiers } from './landing/functions/_tiers.js';"
        "const env = {"
        "RESILEOS_TIER_FREE_STATE_STEPS: '42',"
        "RESILEOS_TIER_PRO_API_PRICE_USD: '99'"
        "};"
        "console.log(JSON.stringify({ defaults: DEFAULT_TIERS, overridden: loadTiers(env) }));"
    )
    raw = subprocess.check_output(["node", "--input-type=module", "-e", script], cwd=ROOT, text=True)
    payload = json.loads(raw)
    assert payload["defaults"] == json.loads(json.dumps(default_snapshot()))
    pack_script = (
        "import { CREDIT_PACK } from './landing/functions/_tiers.js';"
        "console.log(JSON.stringify(CREDIT_PACK));"
    )
    pack_raw = subprocess.check_output(["node", "--input-type=module", "-e", pack_script], cwd=ROOT, text=True)
    from resileos.config.tiers import credit_pack_snapshot
    assert json.loads(pack_raw) == json.loads(json.dumps(credit_pack_snapshot()))
    py = load_tiers({
        "RESILEOS_TIER_FREE_STATE_STEPS": "42",
        "RESILEOS_TIER_PRO_API_PRICE_USD": "99",
    })
    assert payload["overridden"]["FREE"]["state_steps"] == py["FREE"]["state_steps"] == 42
    assert payload["overridden"]["PRO_API"]["price_usd"] == py["PRO_API"]["price_usd"] == 99


def test_free_and_plus_raw_keys_are_forbidden(monkeypatch, tmp_path):
    _isolate(monkeypatch, tmp_path)
    monkeypatch.setenv(
        "RESILEOS_API_KEYS",
        json.dumps({
            "free-key": {"name": "free", "tier": "free", "quota": 50, "plan": "free"},
            "plus-key": {"name": "plus", "tier": "PLUS", "quota": 50, "plan": "plus"},
            "pro-key": {"name": "pro", "tier": "PRO_API", "quota": 50, "plan": "pro_api"},
            "ent-key": {"name": "ent", "tier": "enterprise", "quota": 0, "plan": "org"},
        }),
    )
    client = _client()
    for key in ("free-key", "plus-key"):
        denied = client.post("/api/v1/ping", headers={"X-API-Key": key})
        assert denied.status_code == 403, denied.text
        assert denied.json() == UPGRADE_PAYLOAD
        with pytest.raises(AuthError) as caught:
            authenticate({"x-api-key": key}, increment=False)
        assert caught.value.extra == UPGRADE_PAYLOAD
    assert client.post("/api/v1/ping", headers={"X-API-Key": "pro-key"}).status_code == 200
    assert client.post("/api/v1/ping", headers={"X-API-Key": "ent-key"}).status_code == 200


def test_ui_session_hmac_allows_free_accounts_without_a_programmatic_key(monkeypatch, tmp_path):
    _isolate(monkeypatch, tmp_path)
    monkeypatch.setenv("RESILEOS_PROXY_SECRET", SECRET)
    monkeypatch.setenv(
        "RESILEOS_API_KEYS",
        json.dumps({"free-key": {"name": "free", "tier": "free", "quota": 50, "plan": "free"}}),
    )
    client = _client()
    session = _account_headers()
    assert client.post("/api/v1/ping", headers=session).status_code == 200
    mixed = {"X-API-Key": "free-key", **session}
    assert client.post("/api/v1/ping", headers=mixed).status_code == 200
    raw = client.post("/api/v1/ping", headers={"X-API-Key": "free-key"})
    assert raw.status_code == 403
    assert raw.json() == UPGRADE_PAYLOAD


def test_live_api_returns_the_upgrade_payload_for_free_keys(client, monkeypatch, tmp_path):
    _isolate(monkeypatch, tmp_path)
    import app as app_module

    monkeypatch.setattr(app_module, "_AUTH_BYPASS", False)
    monkeypatch.setenv(
        "RESILEOS_API_KEYS",
        '{"free-key":{"name":"ada","tier":"free","quota":50},"pro-key":{"name":"ada","tier":"pro","quota":50}}',
    )
    denied = client.post("/api/v1/chat", json={"message": "hello"}, headers={"X-API-Key": "free-key"})
    assert denied.status_code == 403, denied.text
    assert denied.json() == UPGRADE_PAYLOAD
    allowed = client.get("/api/v1/usage", headers={"X-API-Key": "pro-key"})
    assert allowed.status_code == 200, allowed.text
    usage_denied = client.get("/api/v1/usage", headers={"X-API-Key": "free-key"})
    assert usage_denied.status_code == 403
    assert usage_denied.json() == UPGRADE_PAYLOAD
    assert describe_usage("pro-key")["quota"] == 50
