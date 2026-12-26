"""Packet middleware isolation: browser JSON/session vs programmatic packets."""
from __future__ import annotations

import hashlib
import hmac
import json
import time

from fastapi import FastAPI, Request
from fastapi.testclient import TestClient

from middleware.auth import APIKeyMiddleware
from middleware.keyring import set_kv_reader
from middleware.packet_security import PacketSecurityMiddleware
from resileos.config.tiers import UPGRADE_PAYLOAD
from resileos.security.golden_rotation import account_hash, key_id
from resileos.security.replay_guard import default_guard
from resileos.security.secure_packet import seal_packet

SECRET = "proxy-secret-value"
ADA = hashlib.sha256(b"account:ada@example.com").hexdigest()
PRO_KEY = "pro-packet-key"
ENT_KEY = "ent-packet-key"
FREE_KEY = "free-packet-key"


def _isolate(monkeypatch, tmp_path):
    monkeypatch.setenv("USAGE_PATH", str(tmp_path / "usage.json"))
    monkeypatch.setenv("API_KEYS_PATH", str(tmp_path / "api_keys.json"))
    monkeypatch.setenv("RESILEOS_PROXY_SECRET", SECRET)
    monkeypatch.delenv("RESILEOS_API_KEY", raising=False)
    monkeypatch.delenv("RESILEOS_AUTH_BYPASS", raising=False)
    monkeypatch.delenv("HARDCODED_SVM_KEY_ROOT", raising=False)
    monkeypatch.delenv("RESILEOS_ENV", raising=False)
    monkeypatch.setenv(
        "RESILEOS_API_KEYS",
        json.dumps(
            {
                FREE_KEY: {"name": "free", "tier": "free", "quota": 50, "plan": "free"},
                PRO_KEY: {"name": "pro", "tier": "PRO_API", "quota": 50, "plan": "pro_api"},
                ENT_KEY: {"name": "ent", "tier": "enterprise", "quota": 0, "plan": "org"},
            }
        ),
    )
    set_kv_reader(None)
    default_guard().reset()


def _account_headers() -> dict[str, str]:
    ts = str(int(time.time()))
    proof = hmac.new(
        SECRET.encode(),
        f"account\n{ADA}\n{ts}\n".encode(),
        hashlib.sha256,
    ).hexdigest()
    return {
        "X-Resileos-Account": ADA,
        "X-Resileos-Account-Ts": ts,
        "X-Resileos-Account-Legacy": "",
        "X-Resileos-Account-Proof": proof,
        "Content-Type": "application/json",
    }


def _client():
    app = FastAPI()

    @app.post("/api/v1/chat")
    async def chat(request: Request):
        payload = await request.json()
        return {"ok": True, "echo": payload, "packet": False}

    @app.post("/api/v1/packet")
    async def packet(request: Request):
        opened = getattr(request.state, "resileos_packet", None)
        if opened is None:
            return {"ok": False, "packet": False}
        return {
            "ok": True,
            "packet": True,
            "sequence": opened.header.sequence,
            "nbytes": len(opened.plaintext),
        }

    app.add_middleware(PacketSecurityMiddleware)
    app.add_middleware(APIKeyMiddleware)
    return TestClient(app)


def _packet(key: str, sequence: int, nonce: bytes, payload: bytes = b"hello-packet") -> bytes:
    return seal_packet(
        payload,
        key.encode("utf-8"),
        sequence=sequence,
        key_id=key_id(key),
        account_hash=account_hash("acct"),
        nonce=nonce,
        timestamp_ms=1,
    )


def test_browser_json_and_session_requests_pass_without_packet_headers(monkeypatch, tmp_path):
    _isolate(monkeypatch, tmp_path)
    client = _client()
    session = client.post(
        "/api/v1/chat",
        json={"message": "hello from the web ui"},
        headers=_account_headers(),
    )
    assert session.status_code == 200, session.text
    assert session.json()["echo"]["message"] == "hello from the web ui"
    assert session.json()["packet"] is False

    mixed = {"X-API-Key": FREE_KEY, **_account_headers()}
    mixed_ok = client.post("/api/v1/chat", json={"message": "plus ui"}, headers=mixed)
    assert mixed_ok.status_code == 200, mixed_ok.text

    pro_json = client.post(
        "/api/v1/chat",
        json={"message": "programmatic json stays json"},
        headers={"X-API-Key": PRO_KEY},
    )
    assert pro_json.status_code == 200, pro_json.text
    assert pro_json.json()["echo"]["message"] == "programmatic json stays json"


def test_pro_and_enterprise_binary_packets_are_validated(monkeypatch, tmp_path):
    _isolate(monkeypatch, tmp_path)
    client = _client()
    headers = {
        "X-API-Key": PRO_KEY,
        "Content-Type": "application/x-resileos-packet",
    }
    ok = client.post("/api/v1/packet", content=_packet(PRO_KEY, 1, b"\x11" * 12), headers=headers)
    assert ok.status_code == 200, ok.text
    assert ok.json() == {"ok": True, "packet": True, "sequence": 1, "nbytes": 12}

    ent = client.post(
        "/api/v1/packet",
        content=_packet(ENT_KEY, 1, b"\x12" * 12),
        headers={"X-API-Key": ENT_KEY, "Content-Type": "application/octet-stream"},
    )
    assert ent.status_code == 200, ent.text
    assert ent.json()["packet"] is True


def test_tampered_replayed_and_free_packets_are_rejected(monkeypatch, tmp_path):
    _isolate(monkeypatch, tmp_path)
    client = _client()
    headers = {
        "X-API-Key": PRO_KEY,
        "Content-Type": "application/x-resileos-packet",
    }
    blob = bytearray(_packet(PRO_KEY, 7, b"\x21" * 12))
    first = client.post("/api/v1/packet", content=bytes(blob), headers=headers)
    assert first.status_code == 200, first.text

    replay = client.post("/api/v1/packet", content=bytes(blob), headers=headers)
    assert replay.status_code == 409, replay.text

    blob[-1] ^= 0xFF
    tampered = client.post("/api/v1/packet", content=bytes(blob), headers=headers)
    assert tampered.status_code == 400, tampered.text

    denied = client.post(
        "/api/v1/packet",
        content=_packet(FREE_KEY, 1, b"\x31" * 12),
        headers={"X-API-Key": FREE_KEY, "Content-Type": "application/x-resileos-packet"},
    )
    assert denied.status_code == 403, denied.text
    assert denied.json() == UPGRADE_PAYLOAD


def test_live_browser_json_chat_is_unaffected(client, monkeypatch, tmp_path):
    monkeypatch.setenv("USAGE_PATH", str(tmp_path / "usage.json"))
    monkeypatch.setenv("RESILEOS_PROXY_SECRET", SECRET)
    monkeypatch.delenv("RESILEOS_AUTH_BYPASS", raising=False)
    import app as app_module

    monkeypatch.setattr(app_module, "_AUTH_BYPASS", False)
    default_guard().reset()
    response = client.post(
        "/api/v1/chat",
        json={"message": "hello"},
        headers=_account_headers(),
    )
    assert response.status_code == 200, response.text
    exported = client.get("/api/v1/state/export", headers=_account_headers())
    assert exported.status_code == 200, exported.text
    imported = client.post(
        "/api/v1/state/import",
        content=exported.content,
        headers=_account_headers(),
    )
    assert imported.status_code == 200, imported.text
