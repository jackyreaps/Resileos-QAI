"""PR A: route parity, session usage, packet isolation, and chat errors."""
from __future__ import annotations

import hashlib
import hmac
import time
from pathlib import Path

from resileos.security.golden_rotation import account_hash
from resileos.security.state_store import default_store
from resileos.telemetry.metering import default_meter

ROOT = Path(__file__).resolve().parents[1]
PUBLIC = ROOT / "landing" / "public"
SECRET = "proxy-secret-value"
ADA = hashlib.sha256(b"account:ada@example.com").hexdigest()


def _account_headers(account_id: str = ADA) -> dict[str, str]:
    ts = str(int(time.time()))
    proof = hmac.new(
        SECRET.encode(),
        f"account\n{account_id}\n{ts}\n".encode(),
        hashlib.sha256,
    ).hexdigest()
    return {
        "X-Resileos-Account": account_id,
        "X-Resileos-Account-Ts": ts,
        "X-Resileos-Account-Legacy": "",
        "X-Resileos-Account-Proof": proof,
        "Content-Type": "application/json",
    }


def test_state_routes_exist_on_api_v1_and_legacy_prefixes(client, monkeypatch):
    import app as app_module

    monkeypatch.setattr(app_module, "_AUTH_BYPASS", True)
    monkeypatch.setenv("RESILEOS_AUTH_BYPASS", "1")
    default_store().reset()
    default_meter().reset()
    headers = {
        "X-Resileos-Account": "parity-ada",
        "X-Resileos-Tier": "FREE",
        "Content-Type": "application/json",
    }
    for prefix in ("/v1/state", "/api/v1/state"):
        exported = client.get(f"{prefix}/export", headers=headers)
        assert exported.status_code == 200, exported.text
        assert exported.headers["content-disposition"] == 'attachment; filename="state.rslz"'
        imported = client.post(f"{prefix}/import", content=exported.content, headers=headers)
        assert imported.status_code == 200, imported.text
        telemetry = client.get(f"{prefix}/telemetry", headers=headers)
        assert telemetry.status_code == 200, telemetry.text
        assert "remaining_quota" in telemetry.json()


def test_browser_session_can_export_import_on_api_v1(client, monkeypatch, tmp_path):
    monkeypatch.setenv("USAGE_PATH", str(tmp_path / "usage.json"))
    monkeypatch.setenv("RESILEOS_PROXY_SECRET", SECRET)
    monkeypatch.delenv("RESILEOS_AUTH_BYPASS", raising=False)
    import app as app_module

    monkeypatch.setattr(app_module, "_AUTH_BYPASS", False)
    default_store().reset()
    default_meter().reset()
    headers = _account_headers()
    exported = client.get("/api/v1/state/export", headers=headers)
    assert exported.status_code == 200, exported.text
    assert exported.json()["account_hash"] == account_hash(ADA)
    imported = client.post("/api/v1/state/import", content=exported.content, headers=headers)
    assert imported.status_code == 200, imported.text
    telemetry = client.get("/api/v1/state/telemetry", headers=headers)
    assert telemetry.status_code == 200, telemetry.text


def test_session_usage_does_not_require_an_api_key(client, monkeypatch, tmp_path):
    monkeypatch.setenv("USAGE_PATH", str(tmp_path / "usage.json"))
    monkeypatch.setenv("API_KEYS_PATH", str(tmp_path / "api_keys.json"))
    monkeypatch.setenv("RESILEOS_PROXY_SECRET", SECRET)
    monkeypatch.delenv("RESILEOS_AUTH_BYPASS", raising=False)
    import app as app_module
    from middleware.keyring import set_kv_reader

    monkeypatch.setattr(app_module, "_AUTH_BYPASS", False)
    set_kv_reader(None)
    missing = client.get("/api/v1/usage")
    assert missing.status_code == 401
    usage = client.get("/api/v1/usage", headers=_account_headers())
    assert usage.status_code == 200, usage.text
    body = usage.json()
    assert body["tier"] == "FREE"
    assert body["prefix"] == ""
    assert "count" in body


def test_json_rslz_import_is_not_packet_gated(client, monkeypatch, tmp_path):
    monkeypatch.setenv("USAGE_PATH", str(tmp_path / "usage.json"))
    monkeypatch.setenv("RESILEOS_PROXY_SECRET", SECRET)
    monkeypatch.delenv("RESILEOS_AUTH_BYPASS", raising=False)
    import app as app_module

    monkeypatch.setattr(app_module, "_AUTH_BYPASS", False)
    default_store().reset()
    headers = _account_headers()
    exported = client.get("/api/v1/state/export", headers=headers)
    imported = client.post(
        "/api/v1/state/import",
        content=exported.content,
        headers=headers,
    )
    assert imported.status_code == 200, imported.text
    trial = client.post(
        "/api/v1/chat",
        json={"message": "hello"},
        headers={
            "X-Resileos-Trial": "1",
            "Content-Type": "application/json",
        },
    )
    # Trial headers without a valid proof still fail auth, not packet checks.
    assert trial.status_code in {401, 403}


def test_chat_ui_has_explicit_errors_and_memory_controls():
    html = (PUBLIC / "chat.html").read_text(encoding="utf-8")
    assert "Daily trial limit reached. Sign in to continue, or sign in to save your .rslz memory." in html
    assert "This period's memory-step budget is used up." in html
    assert "This period's extra reasoning budget is used up." in html
    assert "Sign in required." in html
    assert "The backend is temporarily unavailable. Try again in a moment." in html
    assert "/state/export" in html
    assert "/state/import" in html
    assert "Save memory" in html
    assert "Restore memory" in html
    assert "X-API-Key" not in html
    account = (PUBLIC / "account.html").read_text(encoding="utf-8")
    assert "Create free key" not in account
    assert "Create API key" in account
    assert "api_access" in account
    public_js = "\n".join(
        path.read_text(encoding="utf-8")
        for path in (PUBLIC / "assets").glob("*.js")
    )
    assert "X-API-Key" not in public_js
    assert "/api/free-key" not in public_js
