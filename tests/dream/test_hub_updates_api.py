"""HTTP surface for dream evolution and hub updates."""
from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from resileos.storage.rslz_store import default_store, set_store, RslzStore


@pytest.fixture
def client(monkeypatch):
    import app as app_module

    monkeypatch.setattr(app_module, "_AUTH_BYPASS", True)
    set_store(RslzStore())
    yield TestClient(app_module.app)
    set_store(None)
    default_store().reset()


def test_hub_updates_returns_real_consolidation_counts(client):
    response = client.get("/api/hub/updates", params={"hub_id": "anon"})
    assert response.status_code == 200
    body = response.json()
    assert body["hub_id"] == "anon"
    assert body["checkpoint_hash"]
    assert isinstance(body["consolidations"], list)
    assert body["consolidations"]
    first = body["consolidations"][0]
    assert first["triple_count"] >= 1
    assert first["derived_count"] >= 0
    assert body["kept_renders"] == 0
    assert body["evolutions"] == []
    assert body["read_only_core"] is True


def test_dream_run_approve_revert_round_trip(client):
    hub = "hub1"
    for _ in range(2):
        recorded = client.post(
            f"/api/hub/{hub}/turns",
            json={
                "confirmed": True,
                "user_text": "call hash sequence tamper-evident proof chain",
                "domain": "security",
            },
        )
        assert recorded.status_code == 200
    ran = client.post(f"/api/hub/{hub}/dream/run", json={"force": True})
    assert ran.status_code == 200
    diff = ran.json()
    assert diff["verbal_proposals"]
    assert diff["verbal_proposals"][0]["attestation"] == "CANDIDATE_DREAM"
    item_id = diff["verbal_proposals"][0]["rule_id"]
    staged = client.get(f"/api/hub/{hub}/dream/diff", params={"status": "staged"})
    assert staged.status_code == 200
    assert any(item["item_id"] == item_id for item in staged.json()["items"])

    before = client.get("/api/hub/updates", params={"hub_id": hub}).json()["checkpoint_hash"]
    approved = client.post(
        f"/api/hub/{hub}/dream/diff/{item_id}/approve",
        json={"category": "verbal"},
    )
    assert approved.status_code == 200
    assert approved.json()["checkpoint_hash"] != before
    reverted = client.post(
        f"/api/hub/{hub}/dream/diff/{item_id}/revert",
        json={"category": "verbal"},
    )
    assert reverted.status_code == 200
    updates = client.get("/api/hub/updates", params={"hub_id": hub}).json()
    assert updates["style_version"] == 0


def test_mouth_render_raises_http_conflict_on_invariant_break(client):
    hub = "hub1"
    store = default_store()
    # Approve a rule that would strip SHA-256 if it were applied blindly.
    from resileos.dream.schemas import DreamEvolutionDiff, AphroditeStyleRule

    rule = AphroditeStyleRule(
        rule_id="strip1",
        hub_id=hub,
        pattern_type="lexicon_alias",
        trigger_context="domain:security",
        source_phrase="SHA-256",
        preferred_expression="SHA-256 => the hash",
        attestation="CANDIDATE_DREAM",
        support_count=2,
        confidence=0.74,
        checkpoint_hash=store.current_checkpoint_hash(hub),
    )
    diff = DreamEvolutionDiff(
        diff_id="d1",
        hub_id=hub,
        base_checkpoint_hash=store.current_checkpoint_hash(hub),
        verbal_proposals=[rule],
        plain_english_items=[{"item_id": "strip1", "category": "verbal", "title": "x", "description": "y"}],
    )
    store.stage_dream_diff(hub, diff)
    store.approve_item(hub, "strip1", category="verbal")
    response = client.post(
        f"/api/hub/{hub}/mouth/render",
        json={
            "type": "proof",
            "domain": "security",
            "entities": ["SHA-256"],
            "numbers": [42],
            "edges": [],
            "raw_text": "SHA-256 confirms 42.",
        },
    )
    assert response.status_code == 409
