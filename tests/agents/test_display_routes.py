"""Display-layer routes: commitment snapshot, chronicle, and share axes."""
from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from resileos.agents.moniker import MonikerRegistry, set_moniker_registry
from resileos.agents.soul_store import SoulStore, set_soul_store
from resileos.api.routes.agents import reset_agent_runtime


@pytest.fixture
def client(monkeypatch):
    import app as app_module

    monkeypatch.setattr(app_module, "_AUTH_BYPASS", True)
    store = SoulStore()
    store.seed_defaults()
    set_soul_store(store)
    reset_agent_runtime()
    set_moniker_registry(MonikerRegistry())
    yield TestClient(app_module.app)
    set_soul_store(None)
    reset_agent_runtime()
    set_moniker_registry(None)


def test_commitment_snapshot_is_not_pay_to_win(client):
    payload = client.get("/api/agents/commitment").json()
    assert payload["tier"]
    assert payload["pay_to_win"] is False
    assert payload["truth"]["pay_to_win"] is False
    assert "tier_cap" in payload["limits"]


def test_soul_chronicle_reads_checkpoint_chain(client):
    soul_id = client.get("/api/souls").json()["souls"][0]["soul_id"]
    payload = client.get(f"/api/souls/{soul_id}/chronicle").json()
    assert payload["soul_id"] == soul_id
    assert payload["chain_length"] >= 1
    assert payload["birth_hash"]


def test_share_axes_round_trip(client):
    saved = client.put(
        "/api/social/moniker",
        json={
            "hub_id": "anon",
            "soul_id": "research_fact_audit",
            "share_individual": "anonymous",
            "share_group": "private",
            "alias": "ash",
            "display_alias": "Ash",
        },
    )
    assert saved.status_code == 200
    loaded = client.get("/api/social/moniker?hub_id=anon&soul_id=research_fact_audit").json()
    assert loaded["moniker"]["share_individual"] == "anonymous"
    assert loaded["moniker"]["share_group"] == "private"
    assert loaded["moniker"]["display_alias"] == "Ash"
