"""Packet 5 moniker GET/PUT must match main: no in-memory shadow route."""
from __future__ import annotations

import importlib.util

import pytest
from fastapi.testclient import TestClient

from resileos.agents.contributor_standing import ContributorStanding, set_contributor_standing
from resileos.agents.moniker import MonikerRegistry, default_moniker_registry, set_moniker_registry
from resileos.storage.rslz_gate import TitanosKvStore, set_gate_store
from resileos.storage.rslz_store import RslzStore, set_store


@pytest.fixture
def client(monkeypatch):
    import app as app_module

    monkeypatch.setattr(app_module, "_AUTH_BYPASS", True)
    set_gate_store(TitanosKvStore())
    set_store(RslzStore())
    set_contributor_standing(ContributorStanding())
    set_moniker_registry(MonikerRegistry())
    yield TestClient(app_module.app)
    set_moniker_registry(None)
    set_contributor_standing(None)
    set_store(None)
    set_gate_store(TitanosKvStore())


def test_social_share_shadow_module_is_gone():
    assert importlib.util.find_spec("resileos.api.routes.social_share") is None


def test_moniker_rejects_invalid_alias_like_main(client):
    response = client.put(
        "/api/social/moniker",
        json={"hub_id": "anon", "soul_id": "soul-parity", "alias": "Bad Alias!!"},
    )
    assert response.status_code == 400
    assert default_moniker_registry().get("anon", "soul-parity") is None


def test_moniker_get_put_preserves_packet5_fields(client):
    saved = client.put(
        "/api/social/moniker",
        json={
            "hub_id": "anon",
            "soul_id": "soul-parity",
            "alias": "ash",
            "display_alias": "Ash",
            "legion": "open",
            "share_individual": "anonymous",
            "share_group": "private",
            "tier_badge": "2d_medallion",
            "crest_count": 2,
        },
    )
    assert saved.status_code == 200
    body = saved.json()
    moniker = body["moniker"]
    assert moniker["alias"] == "ash"
    assert moniker["display_alias"] == "Ash"
    assert moniker["legion"] == "open"
    assert moniker["share_individual"] == "anonymous"
    assert moniker["share_group"] == "private"
    assert moniker["crest_count"] == 2
    assert body["appearance"]["as"] == "anon"

    loaded = client.get("/api/social/moniker?hub_id=anon&soul_id=soul-parity")
    assert loaded.status_code == 200
    row = loaded.json()["moniker"]
    assert row["alias"] == "ash"
    assert row["display_alias"] == "Ash"
    assert row["legion"] == "open"
    assert row["share_individual"] == "anonymous"
    assert row["share_group"] == "private"
    stored = default_moniker_registry().get("anon", "soul-parity")
    assert stored is not None
    assert stored.display_alias == "Ash"
    assert stored.legion == "open"


def test_moniker_get_requires_soul_id_like_main(client):
    response = client.get("/api/social/moniker?hub_id=anon")
    assert response.status_code == 400
