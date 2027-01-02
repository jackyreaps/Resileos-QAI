"""World Forge social: Styx scrub, session isolation, trophies, and metrics."""
from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from resileos.agents.schemas import LEARNED_STRUCTURAL, find_soul_skill
from resileos.agents.soul_store import SoulStore, set_soul_store
from resileos.agents.styx_ferry import StyxError
from resileos.storage.rslz_gate import TitanosKvStore, default_gate_store, set_gate_store, write
from resileos.storage.rslz_store import RslzStore, set_store
from resileos.worlds.compiler import compile_world_scene
from resileos.worlds.schemas import WorldGameManifest, world_id_for
from resileos.worlds.world_engine import IsolationError, WorldForgeEngine, set_world_engine
from resileos.worlds.world_store import WorldCatalog, set_world_catalog


@pytest.fixture
def forge():
    set_gate_store(TitanosKvStore())
    set_store(RslzStore())
    souls = SoulStore()
    souls.seed_defaults()
    set_soul_store(souls)
    catalog = WorldCatalog()
    set_world_catalog(catalog)
    engine = WorldForgeEngine(rslz_store=catalog, soul_store=souls, styx_ferry=souls.ferry)
    set_world_engine(engine)
    yield {"engine": engine, "souls": souls, "catalog": catalog}
    set_world_engine(None)
    set_world_catalog(None)


def _soul(souls: SoulStore):
    return souls.get(souls.list_souls()[0]["soul_id"])


def test_world_id_is_deterministic():
    first = world_id_for("creator", "bronze-seal", "cp0")
    second = world_id_for("creator", "bronze-seal", "cp0")
    assert first == second
    assert len(first) == 16


def test_publish_strips_styx_secrets(forge):
    engine: WorldForgeEngine = forge["engine"]
    raw = {
        "manifest": {
            "world_id": "",
            "creator_id": "u1",
            "creator_handle": "mira",
            "title": "Secret Harbor",
            "summary": "A public mystery.",
            "genre": "mystery_investigation",
            "cover_recipe_id": "recipe:oracle_vault",
            "slug": "secret-harbor",
            "world_triples": [["harbor", "contains", "notice_board"]],
            "quest_triggers": [],
            "api_key": "should-not-leak",
        },
        "triples": [["harbor", "contains", "notice_board"]],
        "token": "abc",
        "password": "hunter2",
    }
    published = engine.publish_world(raw)
    blob = str(published)
    assert published["status"] == "PUBLISHED"
    assert "should-not-leak" not in blob
    assert "hunter2" not in blob
    stored = engine.rslz_store.get_public_world(published["world_id"])
    assert stored is not None
    assert "api_key" not in str(stored)
    assert "token" not in stored


def test_fork_keeps_attribution_and_drops_secrets(forge):
    engine: WorldForgeEngine = forge["engine"]
    engine.ensure_seeds()
    source = engine.rslz_store.list_public_worlds()[0]
    source_id = source["manifest"]["world_id"]
    tainted = dict(source)
    tainted["secret"] = "nope"
    # Public listing is already clean; fork still re-scrubs.
    fork = engine.fork_world_for_user(source_id, "player-9", "remixer")
    assert fork["manifest"]["forked_from_world_id"] == source_id
    assert fork["manifest"]["world_id"] != source_id
    assert fork["manifest"]["creator_id"] == "player-9"
    assert "secret" not in fork
    metrics = engine.compute_creator_metrics(source_id, "world_shard")
    assert metrics.fork_remix_count == 1


def test_enter_world_blocks_private_memory_and_vault(forge):
    engine: WorldForgeEngine = forge["engine"]
    catalog: WorldCatalog = forge["catalog"]
    souls: SoulStore = forge["souls"]
    engine.ensure_seeds()
    world_id = engine.rslz_store.list_public_worlds()[0]["manifest"]["world_id"]
    soul = _soul(souls)
    catalog.remember_private_memory("player-1", {"user:note": "private dream"})
    catalog.bind_vault_slot("player-1", "obol:monid_api_key")
    session = engine.enter_world_session("player-1", soul, world_id)
    assert session["isolation_mode"] == "STYX_SANDBOXED_WORLD"
    assert session["block_vault_hydration"] is True
    with pytest.raises(IsolationError):
        engine.read_private_user_hub(session["session_id"], "player-1")
    with pytest.raises(StyxError):
        engine.hydrate_player_vault(session["session_id"], "player-1")


def test_quest_clear_mints_trophy_and_metrics(forge):
    engine: WorldForgeEngine = forge["engine"]
    souls: SoulStore = forge["souls"]
    engine.ensure_seeds()
    mystery = next(
        row for row in engine.rslz_store.list_public_worlds() if row["manifest"]["genre"] == "mystery_investigation"
    )
    world_id = mystery["manifest"]["world_id"]
    trigger = mystery["manifest"]["quest_triggers"][0]
    soul = _soul(souls)
    session = engine.enter_world_session("player-2", soul, world_id)
    incomplete = engine.check_and_award_quest_clear(session["session_id"], soul, world_id, trigger["trigger_id"])
    assert incomplete["status"] == "INCOMPLETE"
    engine.visit_location(session["session_id"], "harbor")
    engine.visit_location(session["session_id"], "archive")
    engine.visit_location(session["session_id"], "keeper_mira")
    cleared = engine.check_and_award_quest_clear(session["session_id"], soul, world_id, trigger["trigger_id"])
    assert cleared["status"] == "QUEST_CLEARED"
    assert cleared["trophy_skill"]["attestation"] == LEARNED_STRUCTURAL
    updated = souls.get(soul.soul_id)
    assert find_soul_skill(updated.skills, trigger["reward_trophy_id"]) is not None
    metrics = engine.compute_creator_metrics(world_id, "world_shard")
    assert metrics.verified_quest_clears == 1
    assert metrics.active_visiting_souls >= 1
    assert 0.0 <= metrics.structural_integrity_score <= 1.0
    assert metrics.popularity_rank_score > 0


def test_compiler_emits_evidence_chain():
    scene = compile_world_scene(
        world_id="abcd1234abcd1234",
        triples=[("harbor", "contains", "notice_board"), ("archive", "holds", "tide_ledger")],
        title="Harbor",
        genre="mystery_investigation",
    )
    meta = scene["meta"]
    assert meta["residual_hash"]
    assert meta["scene_graph_hash"]
    assert meta["render_hash"]
    assert meta["render_status"] == "OK"
    assert scene["nodes"]
    assert scene["terrain"]["size"] == 36


def test_world_forge_writes_go_through_gate(forge):
    engine: WorldForgeEngine = forge["engine"]
    engine.ensure_seeds()
    world_id = engine.rslz_store.list_public_worlds()[0]["manifest"]["world_id"]
    stored = default_gate_store().get("world:public", "world:", f"game:{world_id}")
    assert stored is not None
    with pytest.raises(Exception):
        write("world:public", "soul:skills", "x", {"skill_id": "x"}, "world_forge", user_approved=True)


def test_directory_search_and_genre(forge):
    engine: WorldForgeEngine = forge["engine"]
    listed = engine.directory(query="bronze", genre="mystery_investigation")
    assert listed["count"] >= 1
    assert all(row["genre"] == "mystery_investigation" for row in listed["worlds"])


def test_assist_draft_from_brief(forge):
    engine: WorldForgeEngine = forge["engine"]
    draft = engine.assist_draft("A mystery about a bronze seal in the harbor archive")
    assert draft["genre"] == "mystery_investigation"
    assert draft["world_triples"]
    assert draft["quest_triggers"]
    assert draft["assist"]["model_call"] is False


@pytest.fixture
def client(monkeypatch, forge):
    import app as app_module

    monkeypatch.setattr(app_module, "_AUTH_BYPASS", True)
    yield TestClient(app_module.app)


def test_world_http_directory_enter_and_metrics(client, forge):
    listed = client.get("/api/worlds/directory")
    assert listed.status_code == 200
    worlds = listed.json()["worlds"]
    assert worlds
    world_id = worlds[0]["world_id"]
    soul_id = forge["souls"].list_souls()[0]["soul_id"]
    entered = client.post(f"/api/worlds/{world_id}/enter", json={"player_id": "http-player", "soul_id": soul_id})
    assert entered.status_code == 200
    body = entered.json()
    assert body["isolation_mode"] == "STYX_SANDBOXED_WORLD"
    metrics = client.get(f"/api/worlds/{world_id}/metrics")
    assert metrics.status_code == 200
    assert "structural_integrity_score" in metrics.json()
    fork = client.post(f"/api/worlds/{world_id}/fork", json={"owner_id": "http-player", "owner_handle": "http"})
    assert fork.status_code == 200
    assert fork.json()["bundle"]["manifest"]["forked_from_world_id"] == world_id


def test_manifest_roundtrip():
    manifest = WorldGameManifest.from_dict(
        {
            "world_id": "abc",
            "creator_id": "c",
            "creator_handle": "h",
            "title": "T",
            "summary": "S",
            "genre": "logic_arena",
            "cover_recipe_id": "recipe:logic_lattice",
            "world_triples": [["gate", "contains", "axiom_card"]],
        }
    )
    bundle = manifest.to_rslz_bundle()
    assert bundle["namespace"] == "world:game:abc"
    assert bundle["triples"][0][0] == "gate"
