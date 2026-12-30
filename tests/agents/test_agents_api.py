"""HTTP surface for /api/agents and /api/souls."""
from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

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
    yield TestClient(app_module.app)
    set_soul_store(None)
    reset_agent_runtime()


def test_agents_list_create_credentials_and_export(client):
    listed = client.get("/api/agents")
    assert listed.status_code == 200
    agents = listed.json()["agents"]
    assert agents
    created = client.post("/api/agents", json={"blueprint_id": "research_fact_audit"})
    assert created.status_code == 200
    agent_id = created.json()["soul_id"]
    bound = client.post(
        f"/api/agents/{agent_id}/credentials",
        json={"name": "obol:monid_api_key", "secret": "live-secret-value"},
    )
    assert bound.status_code == 200
    assert bound.json()["secret_returned"] is False
    meta = client.get(f"/api/agents/{agent_id}/credentials")
    assert meta.status_code == 200
    blob = str(meta.json())
    assert "live-secret-value" not in blob
    exported = client.post(f"/api/agents/{agent_id}/export")
    assert exported.status_code == 200
    exported_blob = str(exported.json()).lower()
    assert "live-secret-value" not in exported_blob
    assert "ciphertext" not in exported_blob


def test_gated_task_approval_round_trip(client):
    listed = client.get("/api/agents").json()["agents"]
    studio = next(row for row in listed if "studio" in row["soul_id"] or "Studio" in row["role_title"])
    paused = client.post(f"/api/agents/{studio['soul_id']}/tasks", json={"action": "export_asset"})
    assert paused.status_code == 200
    body = paused.json()
    assert body["status"] == "AWAITING_APPROVAL"
    approved = client.post(
        f"/api/agents/{studio['soul_id']}/tasks/{body['task_id']}/approval",
        json={"decision": "approve"},
    )
    assert approved.status_code == 200
    assert approved.json()["status"] == "COMPLETED"
    lessons = client.get(f"/api/agents/{studio['soul_id']}/hades-lessons")
    assert lessons.status_code == 200
    assert lessons.json()["lessons"]
