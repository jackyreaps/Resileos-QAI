"""Read-only world: demo hub, starter answers, and .rslz export."""
from __future__ import annotations

import json
from pathlib import Path

from resileos.demo_hub import (
    DEMO_FACTS,
    STARTERS,
    answer_demo,
    export_demo_snapshot,
    get_demo_hub,
    reset_demo_hub,
)
from resileos.security.rslz_snapshot import import_snapshot
from resileos.spectral.types_and_proxy import TitanosReadView

ROOT = Path(__file__).resolve().parents[1]
PUBLIC = ROOT / "landing" / "public"


def setup_function():
    reset_demo_hub()


def test_demo_hub_is_isolated_and_read_only():
    hub = get_demo_hub()
    assert isinstance(hub.view, TitanosReadView)
    assert not hasattr(hub.view, "learn")
    before = hub.fingerprint()
    try:
        hub.refuse_write("world:alice", "works_at", "world:evil")
        raise AssertionError("write should fail")
    except PermissionError:
        pass
    chain = answer_demo(STARTERS[0]["prompt"])
    conflict = answer_demo(STARTERS[1]["prompt"])
    abstain = answer_demo(STARTERS[2]["prompt"])
    assert chain["status"] == "ACCEPTED"
    assert "seattle" in chain["reply_text"].lower()
    assert chain["action_taken"]["wrote"] is False
    assert chain["audit"]["provenance"] == "LEARNED_STRUCTURAL"
    assert conflict["status"] == "CONFLICT"
    assert "disagree" in conflict["reply_text"].lower()
    assert conflict["audit"]["hop_status"] == "CONFLICT"
    assert abstain["status"] == "ABSTAINED"
    assert "won't guess" in abstain["reply_text"].lower()
    assert hub.fingerprint() == before
    assert hub.unchanged()
    assert len(DEMO_FACTS) == 4


def test_demo_export_is_portable_public_rslz():
    body, snapshot = export_demo_snapshot()
    assert snapshot["format"] == "rslz"
    assert snapshot["portable_public"] is True
    imported = import_snapshot(body, account="someone-else")
    assert imported["portable_public"] is True
    payload = json.loads(body.decode("utf-8"))
    assert payload["portable_public"] is True


def test_demo_routes_answer_and_refuse_writes(client, monkeypatch):
    import app as app_module

    monkeypatch.setattr(app_module, "_AUTH_BYPASS", True)
    reset_demo_hub()
    before = get_demo_hub().fingerprint()
    state = client.get("/api/v1/demo")
    assert state.status_code == 200, state.text
    assert state.json()["read_only"] is True
    assert len(state.json()["starters"]) == 3

    chain = client.post("/api/v1/demo/ask", json={"message": STARTERS[0]["prompt"]})
    assert chain.status_code == 200, chain.text
    assert chain.json()["status"] == "ACCEPTED"
    assert chain.json()["read_only"] is True

    conflict = client.post("/api/v1/chat", json={"message": STARTERS[1]["prompt"]})
    assert conflict.status_code == 200, conflict.text
    assert conflict.json()["status"] == "CONFLICT"

    abstain = client.post("/api/v1/assist", json={"message": STARTERS[2]["prompt"], "demo": True})
    assert abstain.status_code == 200, abstain.text
    assert abstain.json()["assist"]["learned"] is False
    assert abstain.json().get("from_web") is True or abstain.json()["status"] in {"ABSTAINED", "NO_ROWS", "ACCEPTED"}

    blocked = client.post("/api/v1/demo/learn", json={"subject": "world:alice", "relation": "works_at", "obj": "x"})
    assert blocked.status_code == 403

    exported = client.get("/api/v1/demo/export")
    assert exported.status_code == 200, exported.text
    assert exported.headers["x-resileos-snapshot-format"] == "rslz"
    snap = json.loads(exported.content.decode("utf-8"))
    assert snap["portable_public"] is True
    assert get_demo_hub().fingerprint() == before


def test_live_store_is_not_mutated_by_demo_queries(client, monkeypatch):
    import app as app_module

    monkeypatch.setattr(app_module, "_AUTH_BYPASS", True)
    titan = app_module.titanos_singleton
    before = list(getattr(titan, "facts", []) or [])
    client.post("/api/v1/demo/ask", json={"message": STARTERS[0]["prompt"]})
    client.post("/api/v1/assist", json={"message": STARTERS[1]["prompt"]})
    after = list(getattr(titan, "facts", []) or [])
    assert after == before


def test_teach_lines_are_not_treated_as_demo_starters():
    from resileos.demo_hub import starter_id, wants_demo

    assert starter_id("remember alice works_at acme") is None
    assert wants_demo("remember alice works_at acme") is False
    assert starter_id(STARTERS[0]["prompt"]) == "chain"


def test_chat_html_has_starters_demo_export_and_palette():
    html = (PUBLIC / "chat.html").read_text(encoding="utf-8")
    js = (PUBLIC / "assets" / "chat-demo.js").read_text(encoding="utf-8")
    for prompt in (
        "Where is the company Alice works at located?",
        "What is the capital of France?",
        "What is the boiling point of unobtainium?",
    ):
        assert prompt in html
    assert "Export Demo .rslz" in html
    assert "Export Memory (.rslz)" in html
    assert "Load Memory" in html
    assert 'id="starter-chips"' in html
    assert "/assets/chat-demo.js" in html
    assert "/demo/export" in js
    assert "+ Learned (Verified)" in js
    assert "Unverified · Needs Confirmation" in html or "needs-confirm" in html
    assert "Cmd+K" in html or "metaKey" in js
    assert "ctrlKey" in js
    assert "/memory/confirm" in js
    assert "Inspect saved memory and conflicts" in js
