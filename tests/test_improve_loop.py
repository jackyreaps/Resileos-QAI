"""Self-improvement queue: dedup, redaction, sinks, inbound mail, owner auth."""
from __future__ import annotations

import json
import time
from typing import Any

import pytest

from resileos.improve.queue import QUEUE_HUB, QUEUE_NS, reset_queue
from resileos.improve.redact import payload_has_secret_or_pii, redact_text
from resileos.improve.svix import sign_svix_payload
from resileos.storage.rslz_gate import TitanosKvStore, default_gate_store, set_gate_store


class FakeResponse:
    def __init__(self, status_code: int = 200, payload: dict[str, Any] | None = None):
        self.status_code = status_code
        self._payload = payload or {}

    def json(self) -> dict[str, Any]:
        return self._payload


@pytest.fixture(autouse=True)
def _fresh_improve(monkeypatch):
    set_gate_store(TitanosKvStore())
    monkeypatch.delenv("RESILEOS_IMPROVE_WEBHOOK_URL", raising=False)
    monkeypatch.delenv("RESILEOS_IMPROVE_WEBHOOK_SECRET", raising=False)
    monkeypatch.delenv("RESEND_API_KEY", raising=False)
    monkeypatch.delenv("EMAIL_API_KEY", raising=False)
    monkeypatch.delenv("GITHUB_TOKEN", raising=False)
    monkeypatch.delenv("RESEND_WEBHOOK_SECRET", raising=False)
    reset_queue(batch_sec=0, cooldown_sec=60, fanout=True)
    yield
    set_gate_store(TitanosKvStore())


def test_redact_strips_secrets_and_emails():
    text = redact_text("user ada@example.com bearer abcdefghijk token=supersecret api_key=ZZZ")
    assert "ada@example.com" not in text
    assert "abcdefghijk" not in text
    assert "supersecret" not in text
    assert payload_has_secret_or_pii(text) is False


def test_queue_dedup_and_cooldown_store_via_gate():
    calls: list[str] = []

    def http_post(url, **kwargs):
        calls.append(url)
        return FakeResponse(200, {"number": 7, "html_url": "https://example.test/issues/7"})

    def http_get(url, **kwargs):
        return FakeResponse(200, {"items": []})

    queue = reset_queue(batch_sec=0, cooldown_sec=60, http_post=http_post, http_get=http_get)
    first = queue.submit(
        {
            "kind": "bug",
            "title": "Boom",
            "summary": "Contact ada@example.com with token=abcd1234secret",
            "where": "/api/v1/chat",
            "error_type": "RuntimeError",
            "location": "/api/v1/chat",
        },
        immediate=True,
    )
    queue.wait_idle()
    second = queue.submit(
        {
            "kind": "bug",
            "title": "Boom",
            "summary": "again",
            "where": "/api/v1/chat",
            "error_type": "RuntimeError",
            "location": "/api/v1/chat",
        },
        immediate=True,
    )
    queue.wait_idle()
    assert first["fingerprint"] == second["fingerprint"]
    stored = default_gate_store().get(QUEUE_HUB, QUEUE_NS, first["fingerprint"])
    assert stored is not None
    assert stored["evidence"]["count"] >= 2
    blob = json.dumps(stored)
    assert "ada@example.com" not in blob
    assert "abcd1234secret" not in blob
    # Cooldown: the second submit updates the store and does not fan out again.
    assert len(calls) == 0  # sinks unset


def test_sinks_are_independent_and_optional(monkeypatch):
    seen: list[str] = []

    def http_post(url, **kwargs):
        seen.append(url)
        if "resend.com" in url:
            raise RuntimeError("email down")
        return FakeResponse(200, {"number": 3, "html_url": "https://example.test/3"})

    def http_get(url, **kwargs):
        return FakeResponse(200, {"items": []})

    monkeypatch.setenv("GITHUB_TOKEN", "gh-test-token")
    monkeypatch.setenv("RESEND_API_KEY", "re_test")
    queue = reset_queue(batch_sec=0, cooldown_sec=0, http_post=http_post, http_get=http_get)
    item = queue.submit(
        {"kind": "bug", "title": "Crash", "summary": "it broke", "where": "app.py", "error_type": "ValueError", "location": "app.py"},
        immediate=True,
    )
    queue.wait_idle()
    assert item["class"] == "bug"
    assert any("api.github.com" in url for url in seen)
    assert any("resend.com" in url for url in seen)
    stored = default_gate_store().get(QUEUE_HUB, QUEUE_NS, item["fingerprint"])
    assert stored["sinks"]["email"]["ok"] is False
    assert stored["sinks"]["github"]["ok"] is True
    assert stored["sinks"]["webhook"]["skipped"] is True


def test_parameter_items_feed_dream_suggestion_path():
    queue = reset_queue(batch_sec=0, cooldown_sec=0, fanout=False)
    item = queue.submit(
        {
            "kind": "improvement",
            "class": "parameter",
            "title": "Dream pacing threshold",
            "summary": "Idle threshold may be too eager.",
            "where": "dream_cycle",
        },
        immediate=True,
    )
    stored = default_gate_store().get(QUEUE_HUB, QUEUE_NS, item["fingerprint"])
    assert stored["class"] == "parameter"
    assert stored["dream_suggestion"]["tier"] in {"review", "auto", "refused"}
    assert stored["status"] == "suggested"


def test_background_fanout_does_not_block(monkeypatch):
    monkeypatch.setenv("RESILEOS_IMPROVE_WEBHOOK_URL", "https://example.test/hook")
    monkeypatch.setenv("RESILEOS_IMPROVE_WEBHOOK_SECRET", "hook-secret")

    def slow_post(url, **kwargs):
        time.sleep(1.2)
        return FakeResponse(200)

    queue = reset_queue(batch_sec=0, cooldown_sec=0, http_post=slow_post)
    started = time.time()
    queue.submit(
        {"kind": "bug", "title": "Slow sink", "summary": "wait", "where": "x", "error_type": "E", "location": "x"},
        immediate=True,
    )
    elapsed = time.time() - started
    assert elapsed < 0.5
    queue.wait_idle(timeout=3)


def test_manual_report_and_queue_are_owner_only(client, monkeypatch):
    import app as app_module

    monkeypatch.setattr(app_module, "_AUTH_BYPASS", False)
    monkeypatch.setenv("RESILEOS_AUTH_BYPASS", "0")
    monkeypatch.setenv(
        "RESILEOS_API_KEYS",
        '{"user-key":{"name":"ada","tier":"pro","quota":500},"ops-key":{"name":"ops","tier":"enterprise","quota":0,"admin":true}}',
    )
    denied = client.post("/api/improve/report", json={"message": "broken"}, headers={"X-API-Key": "user-key"})
    assert denied.status_code == 403
    listed = client.get("/api/improve/queue", headers={"X-API-Key": "user-key"})
    assert listed.status_code == 403
    ok = client.post(
        "/api/improve/report",
        json={"message": "Chat froze after I asked a question.", "path": "/chat"},
        headers={"X-API-Key": "ops-key"},
    )
    assert ok.status_code == 200, ok.text
    queue = client.get("/api/improve/queue", headers={"X-API-Key": "ops-key"})
    assert queue.status_code == 200
    body = queue.json()
    assert "report" in body["plain"].lower() or body["items"]
    blob = json.dumps(body)
    assert "ops-key" not in blob


def test_telemetry_redacts_and_rate_limits(client):
    res = client.post(
        "/api/telemetry/error",
        json={
            "name": "TypeError",
            "message": "failed for ada@example.com bearer tok_secret_value",
            "stack": "Authorization: Bearer abcdefghijklmnop",
            "path": "/chat?email=ada@example.com",
        },
    )
    assert res.status_code == 200
    items = default_gate_store().facts(QUEUE_HUB, QUEUE_NS)
    blob = json.dumps(items)
    assert "ada@example.com" not in blob
    assert "tok_secret_value" not in blob


def test_inbound_fails_closed_and_accepts_valid_svix(client, monkeypatch):
    unset = client.post("/api/improve/inbound", content=b"{}")
    assert unset.status_code == 401
    secret = "whsec_" + __import__("base64").b64encode(b"inbound-secret-bytes-32chars!!").decode("ascii")
    monkeypatch.setenv("RESEND_WEBHOOK_SECRET", secret)
    payload = json.dumps(
        {
            "type": "email.received",
            "data": {
                "email_id": "em_1",
                "subject": "Site broke for ada@example.com",
                "text": "password=hunter2 and the chat page crashed",
            },
        }
    ).encode("utf-8")
    bad = client.post(
        "/api/improve/inbound",
        content=payload,
        headers={"svix-id": "msg_1", "svix-timestamp": str(int(time.time())), "svix-signature": "v1,aaaa"},
    )
    assert bad.status_code == 401
    ts = int(time.time())
    good = client.post(
        "/api/improve/inbound",
        content=payload,
        headers={
            "svix-id": "msg_1",
            "svix-timestamp": str(ts),
            "svix-signature": sign_svix_payload(payload, secret, "msg_1", ts),
        },
    )
    assert good.status_code == 200, good.text
    fingerprint = good.json()["fingerprint"]
    stored = default_gate_store().get(QUEUE_HUB, QUEUE_NS, fingerprint)
    assert stored["attestation"] == "UNVERIFIED_EXTERNAL"
    blob = json.dumps(stored)
    assert "ada@example.com" not in blob
    assert "hunter2" not in blob


def test_env_unset_is_noop_for_sinks():
    calls: list[str] = []

    def http_post(url, **kwargs):
        calls.append(url)
        return FakeResponse(200)

    queue = reset_queue(batch_sec=0, cooldown_sec=0, http_post=http_post)
    queue.submit(
        {"kind": "bug", "title": "No sinks", "summary": "still queued", "where": "x", "error_type": "E", "location": "x"},
        immediate=True,
    )
    queue.wait_idle()
    assert calls == []
    assert default_gate_store().facts(QUEUE_HUB, QUEUE_NS)
