"""Read-only 3-probe demo crawl, SSRF guard, and world-status counters."""
from __future__ import annotations

from pathlib import Path

from resileos.demo_crawl import (
    PROBE_LIMIT,
    remaining_probes,
    reset_probe_limits,
    resolve_public,
    run_demo_crawl,
    world_status,
)
from resileos.demo_hub import get_demo_hub, reset_demo_hub
from resileos.kin.wiring import hercules_telemetry

ROOT = Path(__file__).resolve().parents[1]


class _FakeResponse:
    def __init__(self, text: str, url: str = "https://example.com/alice"):
        self.status_code = 200
        self.headers = {"content-type": "text/html; charset=utf-8"}
        self.text = text
        self.url = url


class _FakeClient:
    def __init__(self, text: str):
        self._text = text

    async def __aenter__(self):
        return self

    async def __aexit__(self, *args):
        return False

    async def get(self, *args, **kwargs):
        return _FakeResponse(self._text)


def setup_function():
    reset_demo_hub()
    reset_probe_limits()


def test_ssrf_guard_blocks_private_and_local_urls():
    blocked = (
        "http://127.0.0.1/",
        "http://localhost/admin",
        "http://10.0.0.8/secret",
        "http://192.168.1.9/",
        "http://169.254.169.254/latest/meta-data",
        "http://[::1]/",
        "file:///etc/passwd",
        "ftp://example.com/file",
    )
    for url in blocked:
        assert resolve_public(url) is None, url


def test_world_status_uses_live_counters_not_hardcoded_claims():
    reset_demo_hub()
    before = get_demo_hub().fingerprint()
    payload = world_status()
    herc = hercules_telemetry()
    assert payload["read_only"] is True
    assert payload["wrote"] is False
    assert payload["world"] == "world:demo"
    assert payload["facts"] == 4
    assert payload["verified_truths"] == herc["verified_truths"]
    assert payload["helical_cycle_count"] == herc["helical_cycle_count"]
    assert payload["latency_ms"] >= 0
    assert "14280" not in str(payload)
    assert get_demo_hub().fingerprint() == before


def test_demo_crawl_route_is_read_only_and_rate_limited(client, monkeypatch):
    import app as app_module
    from resileos import demo_crawl

    monkeypatch.setattr(app_module, "_AUTH_BYPASS", True)
    reset_demo_hub()
    reset_probe_limits()
    before_demo = get_demo_hub().fingerprint()
    titan = app_module.titanos_singleton
    before_live = list(getattr(titan, "facts", []) or [])

    async def fake_crawl(url, **kwargs):
        return {
            "status": "UNVERIFIED",
            "detail": "Read-only probe.",
            "url": url,
            "hops": [
                {"hop": 1, "label": "Source", "status": "ACCEPTED", "provenance": "RETROFITTED_FOLK"},
                {"hop": 2, "label": "Page claim", "status": "SCAFFOLD", "provenance": "RETROFITTED_FOLK"},
                {"hop": 3, "label": "Demo store hop", "status": "ABSTAINED", "provenance": ""},
            ],
            "read_only": True,
            "wrote": False,
        }

    monkeypatch.setattr(demo_crawl, "run_demo_crawl", fake_crawl)

    remaining = client.get("/api/v1/demo/crawl")
    assert remaining.status_code == 200, remaining.text
    assert remaining.json()["remaining"] == PROBE_LIMIT

    for left in (2, 1, 0):
        probed = client.post("/api/v1/demo/crawl", json={"url": "https://example.com/alice"})
        assert probed.status_code == 200, probed.text
        body = probed.json()
        assert body["wrote"] is False
        assert body["read_only"] is True
        assert body["remaining"] == left
        assert body["hops"][1]["status"] == "SCAFFOLD"

    blocked = client.post("/api/v1/demo/crawl", json={"url": "https://example.com/again"})
    assert blocked.status_code == 429
    detail = blocked.json()["detail"]
    assert detail["code"] == "probe_exhausted"
    assert detail["remaining"] == 0

    assert get_demo_hub().fingerprint() == before_demo
    assert list(getattr(titan, "facts", []) or []) == before_live
    assert remaining_probes("testclient") == 0


def test_demo_crawl_ssrf_and_quarantine(client, monkeypatch):
    import app as app_module

    monkeypatch.setattr(app_module, "_AUTH_BYPASS", True)
    reset_probe_limits()
    before = get_demo_hub().fingerprint()
    blocked = client.post("/api/v1/demo/crawl", json={"url": "http://127.0.0.1/latest"})
    assert blocked.status_code == 200, blocked.text
    body = blocked.json()
    assert body["status"] == "BLOCKED"
    assert body["wrote"] is False
    assert body["hops"][0]["status"] == "BLOCKED"
    assert get_demo_hub().fingerprint() == before


def test_run_demo_crawl_keeps_unverified_claims_in_scaffold():
    import asyncio

    reset_demo_hub()
    before = get_demo_hub().fingerprint()

    def factory():
        return _FakeClient("<html><title>Independent notes</title><p>Hello world.</p></html>")

    result = asyncio.run(
        run_demo_crawl(
            "https://example.com/notes",
            client_factory=factory,
            resolver=lambda url: "1.1.1.1",
        )
    )
    assert result["wrote"] is False
    assert result["read_only"] is True
    assert result["hops"][1]["status"] == "SCAFFOLD"
    assert result["hops"][1]["provenance"] == "RETROFITTED_FOLK"
    assert result["hops"][2]["status"] == "ABSTAINED"
    assert result["status"] in {"UNVERIFIED", "ABSTAINED"}
    assert get_demo_hub().fingerprint() == before


def test_world_status_route(client, monkeypatch):
    import app as app_module

    monkeypatch.setattr(app_module, "_AUTH_BYPASS", True)
    res = client.get("/api/v1/demo/world-status")
    assert res.status_code == 200, res.text
    body = res.json()
    assert body["facts"] == 4
    assert body["read_only"] is True
    assert "verified_truths" in body
    assert "helical_cycle_count" in body
    assert "latency_ms" in body
