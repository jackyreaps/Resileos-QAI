"""Starter .rslz templates, read-only quarantine, and plain-English proposals."""
from __future__ import annotations

import asyncio
from pathlib import Path

from resileos.chat.assist import AssistBody, extract_plain_triples, run_assist
from resileos.demo_hub import (
    TEMPLATES,
    export_template_snapshot,
    get_demo_hub,
    get_template,
    get_template_hub,
    list_templates,
    reset_demo_hub,
    reset_template_hubs,
    template_consolidation,
)
from resileos.security.state_store import default_store
from resileos.telemetry.metering import default_meter

ROOT = Path(__file__).resolve().parents[1]
PUBLIC = ROOT / "landing" / "public"


def setup_function():
    reset_demo_hub()
    reset_template_hubs()
    default_store().reset()
    default_meter().reset()


def _bypass(monkeypatch):
    import app as app_module

    monkeypatch.setattr(app_module, "_AUTH_BYPASS", True)
    monkeypatch.setenv("RESILEOS_AUTH_BYPASS", "1")


def test_four_templates_are_listed_with_real_counts_and_snapshots():
    body = list_templates()
    assert body["read_only"] is True
    assert body["count"] == 4
    ids = [row["id"] for row in body["templates"]]
    assert ids == [
        "codebase-auditor",
        "research-citation",
        "contract-timeline",
        "world-bible",
    ]
    for row, spec in zip(body["templates"], TEMPLATES):
        assert row["triple_count"] == len(spec["facts"])
        assert row["snapshot_bytes"] > 0
        exported, _snapshot = export_template_snapshot(row["id"])
        assert row["snapshot_bytes"] == len(exported)
        assert row["consolidation"]["triple_count"] == len(spec["facts"])
        assert row["consolidation"]["derived_count"] == len(row["consolidation"]["derived"])
        assert row["read_only"] is True


def test_template_consolidation_is_deterministic_from_real_triples():
    first = template_consolidation("codebase-auditor")
    second = template_consolidation("codebase-auditor")
    assert first == second
    ends = {(row["start"], tuple(row["via"]), row["end"]) for row in first["derived"]}
    assert ("world:api_gateway", ("depends_on", "depends_on"), "world:user_store") in ends
    assert ("world:auth_service", ("depends_on", "located_in"), "us-east") in ends
    assert first["derived_count"] == len(first["derived"])
    assert "derived multi-hop" in first["summary"]


def test_template_reads_do_not_mutate_demo_or_template_hubs(client, monkeypatch):
    _bypass(monkeypatch)
    before_demo = get_demo_hub().fingerprint()
    before_tpl = get_template_hub("world-bible").fingerprint()
    listed = client.get("/api/v1/demo/templates")
    assert listed.status_code == 200
    assert listed.json()["count"] == 4
    detail = client.get("/api/v1/demo/templates/research-citation")
    assert detail.status_code == 200
    assert detail.json()["triple_count"] == 6
    export = client.get("/api/v1/demo/templates/contract-timeline/export")
    assert export.status_code == 200
    assert export.headers["x-resileos-snapshot-bytes"] == str(len(export.content))
    conflict = client.post(
        "/api/v1/demo/templates/world-bible/ask",
        json={"message": "When was the chronicle founded?"},
    )
    assert conflict.status_code == 200
    assert conflict.json()["status"] == "CONFLICT"
    assert conflict.json()["read_only"] is True
    assert get_demo_hub().fingerprint() == before_demo
    assert get_template_hub("world-bible").fingerprint() == before_tpl
    assert get_template_hub("research-citation").unchanged()


def test_plain_english_extraction_and_signed_out_read_only(client, monkeypatch):
    _bypass(monkeypatch)
    triples = extract_plain_triples("Alice works at Acme.")
    assert triples and triples[0]["relation"] == "works_at"
    before = get_demo_hub().fingerprint()
    import app as app_module

    writes = []
    monkeypatch.setattr(app_module.titanos_singleton, "learn", lambda *a, **k: writes.append(a))
    signed_out = client.post(
        "/api/v1/assist",
        json={"message": "Alice works at Acme.", "hub_id": "anon"},
        headers={"X-Resileos-Trial": "1"},
    )
    assert signed_out.status_code == 200
    body = signed_out.json()
    proposals = body.get("learned_proposals") or body.get("assist", {}).get("learned_proposals") or []
    assert proposals
    assert proposals[0]["wrote"] is False
    assert writes == []
    assert get_demo_hub().fingerprint() == before

    confirm = client.post(
        "/api/v1/memory/confirm",
        json={"hub_id": "anon", "relation": "works_at", "obj": "acme", "subject": "alice"},
        headers={"X-Resileos-Trial": "1"},
    )
    assert confirm.status_code == 200
    other = client.post(
        "/api/v1/memory/confirm",
        json={"hub_id": "ada", "relation": "works_at", "obj": "acme", "subject": "alice"},
        headers={"X-Resileos-Trial": "1"},
    )
    assert other.status_code == 401


def test_signed_in_user_hub_gets_confirmable_proposals(client, monkeypatch):
    _bypass(monkeypatch)
    res = client.post(
        "/api/v1/assist",
        json={"message": "The capital of France is Paris.", "hub_id": "ada"},
        headers={"X-Resileos-Account": "ada"},
    )
    assert res.status_code == 200
    proposals = res.json().get("learned_proposals") or []
    assert proposals
    assert proposals[0]["confirm_allowed"] is True
    assert proposals[0]["read_only"] is False
    confirm = client.post(
        "/api/v1/memory/confirm",
        json={"hub_id": "ada", "relation": "capital", "obj": "paris", "subject": "france"},
        headers={"X-Resileos-Account": "ada"},
    )
    assert confirm.status_code == 200
    assert confirm.json()["wrote"] is True


def test_demo_and_world_hubs_reject_proposal_confirm_and_template_fork(client, monkeypatch):
    _bypass(monkeypatch)
    world = client.post(
        "/api/v1/memory/confirm",
        json={"hub_id": "world:demo", "relation": "capital", "obj": "paris"},
        headers={"X-Resileos-Account": "ada"},
    )
    assert world.status_code == 403
    signed_out_fork = client.post(
        "/api/v1/demo/templates/codebase-auditor/fork",
        json={"hub_id": "ada"},
        headers={"X-Resileos-Trial": "1"},
    )
    assert signed_out_fork.status_code == 401
    before = get_template_hub("codebase-auditor").fingerprint()
    world_fork = client.post(
        "/api/v1/demo/templates/codebase-auditor/fork",
        json={"hub_id": "world:demo"},
        headers={"X-Resileos-Account": "ada"},
    )
    assert world_fork.status_code == 403
    assert get_template_hub("codebase-auditor").fingerprint() == before


def test_signed_in_fork_copies_template_into_user_hub_only(client, monkeypatch):
    _bypass(monkeypatch)
    before = get_template_hub("contract-timeline").fingerprint()
    demo_before = get_demo_hub().fingerprint()
    res = client.post(
        "/api/v1/demo/templates/contract-timeline/fork",
        json={"hub_id": "ada"},
        headers={"X-Resileos-Account": "ada"},
    )
    assert res.status_code == 200
    assert res.json()["wrote"] is True
    assert res.json()["template_id"] == "contract-timeline"
    assert get_template_hub("contract-timeline").fingerprint() == before
    assert get_demo_hub().fingerprint() == demo_before
    memory = client.get("/api/v1/memory?hub_id=ada")
    assert memory.status_code == 200
    assert memory.json()["triples"]


def test_fast_path_commands_are_not_rewritten_as_proposals():
    out = asyncio.run(
        run_assist(
            AssistBody(message="What is the capital of France?", demo=True),
            titanos=None,
            signed_in=False,
        )
    )
    assert out["status"] == "CONFLICT"
    assert not out.get("learned_proposals")


def test_workspace_markup_keeps_honest_inspector_hooks():
    html = (PUBLIC / "chat.html").read_text(encoding="utf-8")
    js = (PUBLIC / "assets" / "workspace.js").read_text(encoding="utf-8")
    assert 'id="hub-rail"' in html
    assert 'id="inspect-tab-memory"' in html
    assert "/assets/workspace.js" in html
    assert "Inspect Hops & Proof" in js
    assert "35 ms" not in js and "3 hops" not in js and "~41 KB" not in js
    detail = get_template("codebase-auditor")
    assert detail["snapshot_bytes"] > 0
