"""Collaborative presence, CSG evidence, photo import, and social loops."""
from __future__ import annotations

import pytest

from resileos.agents.moniker import default_moniker_registry
from resileos.agents.soul_store import SoulStore, set_soul_store
from resileos.storage.rslz_gate import TitanosKvStore, default_gate_store, set_gate_store
from resileos.storage.rslz_store import RslzStore, set_store
from resileos.worlds.csg import apply_csg_op
from resileos.worlds.photo3d import import_photo_mesh, list_photo3d_backends
from resileos.worlds.presence import PresenceError, default_world_presence, set_world_presence, WorldPresence
from resileos.worlds.world_engine import WorldForgeEngine, set_world_engine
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
    set_world_presence(WorldPresence())
    default_moniker_registry().reset() if hasattr(default_moniker_registry(), "reset") else None
    engine = WorldForgeEngine(rslz_store=catalog, soul_store=souls, styx_ferry=souls.ferry)
    set_world_engine(engine)
    engine.ensure_seeds()
    yield {"engine": engine, "souls": souls}
    set_world_engine(None)
    set_world_catalog(None)
    set_world_presence(None)


def _souls(store: SoulStore):
    rows = store.list_souls()
    return store.get(rows[0]["soul_id"]), store.get(rows[1]["soul_id"])


def test_presence_respects_private_and_anonymous(forge):
    engine: WorldForgeEngine = forge["engine"]
    souls: SoulStore = forge["souls"]
    first, second = _souls(souls)
    world_id = engine.rslz_store.list_public_worlds()[0]["manifest"]["world_id"]
    engine.enter_world_session("p1", first, world_id)
    engine.enter_world_session("p2", second, world_id)
    engine.update_sharing(world_id, first.soul_id, share_individual="anonymous", share_group="private", alias="ash")
    engine.update_sharing(world_id, second.soul_id, share_individual="alias", share_group="open", alias="bea")
    seen_by_second = engine.presence_snapshot(world_id, second.soul_id)
    ids = {row.get("soul_id") for row in seen_by_second["actors"]}
    assert first.soul_id not in ids
    seen_by_first = engine.presence_snapshot(world_id, first.soul_id)
    assert any(row.get("appearance", {}).get("as") == "anon" or row.get("share_individual") == "anonymous" for row in seen_by_first["actors"])
    assert any(row.get("soul_id") == first.soul_id for row in seen_by_first["actors"])


def test_builder_role_required_for_csg(forge):
    engine: WorldForgeEngine = forge["engine"]
    souls: SoulStore = forge["souls"]
    first, second = _souls(souls)
    world_id = engine.rslz_store.list_public_worlds()[0]["manifest"]["world_id"]
    engine.enter_world_session(first.soul_id, first, world_id)
    engine.enter_world_session("p2", second, world_id)
    scene = engine._scenes[world_id]
    target = next(iter(scene["nodes"]))
    with pytest.raises(PresenceError):
        engine.apply_scene_op(world_id, second.soul_id, {"op": "dig", "target": target})
    engine.set_world_role(world_id, second.soul_id, "builder", actor_soul_id=first.soul_id)
    updated = engine.apply_scene_op(world_id, second.soul_id, {"op": "dig", "target": target})
    assert updated["meta"]["residual_hash"]
    assert updated["meta"]["scene_graph_hash"]
    assert updated["meta"]["render_hash"]
    assert updated["ops"][-1]["op"] == "dig"


def test_csg_cut_and_combine_are_deterministic():
    scene = {
        "nodes": {
            "a": {
                "node_id": "a",
                "transform": [1, 1, 1, 0, 0, 0, 1, 1, 1],
                "mesh_ref": "mesh:a",
                "visibility": "visible",
                "collider": "box",
                "lighting_bake": [0.5, 0.5, 0.5],
            },
            "b": {
                "node_id": "b",
                "transform": [3, 1, 1, 0, 0, 0, 1, 1, 1],
                "mesh_ref": "mesh:b",
                "visibility": "visible",
                "collider": "box",
                "lighting_bake": [0.4, 0.4, 0.4],
            },
        },
        "edges": [],
        "lighting": {"a": [0.5, 0.5, 0.5], "b": [0.4, 0.4, 0.4]},
        "meta": {},
    }
    cut = apply_csg_op(scene, {"op": "cut", "target": "a"})
    again = apply_csg_op(scene, {"op": "cut", "target": "a"})
    assert cut["meta"]["scene_graph_hash"] == again["meta"]["scene_graph_hash"]
    combined = apply_csg_op(scene, {"op": "combine", "target": "a", "tool": "b"})
    assert combined["meta"]["render_hash"]


def test_photo_import_writes_visual_and_world_through_gate(forge):
    backends = list_photo3d_backends()
    assert any(row["name"] == "cpu_placeholder" for row in backends)
    result = import_photo_mesh(world_id="worlddemo", image_bytes=b"png-bytes", backend_name="trellis2")
    assert "CPU placeholder" in result["backend"]["label"]
    visual = default_gate_store().get("worlddemo", "visual:", result["visual"]["recipe_id"])
    world = default_gate_store().get("world:scene:worlddemo", "world:", result["node"]["node_id"])
    assert visual is not None
    assert world is not None


def test_like_showcase_and_coop(forge):
    engine: WorldForgeEngine = forge["engine"]
    souls: SoulStore = forge["souls"]
    first, second = _souls(souls)
    world_id = engine.rslz_store.list_public_worlds()[0]["manifest"]["world_id"]
    liked = engine.like_world(world_id, first.soul_id)
    assert liked["likes"] == 1
    post = engine.showcase_world(world_id, first.soul_id, hub_id="studio")
    again = engine.showcase_world(world_id, first.soul_id, hub_id="studio")
    assert post["asset_type"] == "world"
    assert again["post_id"] == post["post_id"]
    assert len(engine.list_showcases("studio")) == 1
    started = engine.start_coop_quest(world_id, "quest:demo", [first.soul_id, second.soul_id])
    assert started["party"]
    mid = engine.contribute_coop(world_id, "quest:demo", first.soul_id, ["clue"])
    assert mid["ready"] is False
    done = engine.contribute_coop(world_id, "quest:demo", second.soul_id, ["seal"])
    assert done["ready"] is True
    moved = engine.move_npc(world_id, next(iter(engine._scenes.get(world_id, {}).get("nodes") or {"x": {}})), next(iter(engine._scenes.get(world_id, {}).get("nodes") or {"x": {}})))
    assert "runtime" in moved


def test_reenter_keeps_owner_role_and_sharing_axes(forge):
    engine: WorldForgeEngine = forge["engine"]
    souls: SoulStore = forge["souls"]
    first, _second = _souls(souls)
    world_id = engine.rslz_store.list_public_worlds()[0]["manifest"]["world_id"]
    engine.enter_world_session(first.soul_id, first, world_id)
    engine.update_sharing(world_id, first.soul_id, share_individual="anonymous", share_group="open", alias="ash")
    engine.heartbeat_presence(world_id, first.soul_id, {"x": 80, "y": 90})
    again = engine.enter_world_session(first.soul_id, first, world_id)
    joins = [row for row in engine.presence_snapshot(world_id, first.soul_id)["activity"] if row.get("kind") == "join"]
    assert len(joins) == 1
    kept = default_world_presence().get_actor(world_id, first.soul_id)
    assert kept is not None
    assert float((kept.get("cursor") or {}).get("x") or 0) == 80
    actor = engine.presence_snapshot(world_id, first.soul_id)["actors"]
    mine = next(row for row in actor if row.get("soul_id") == first.soul_id or row.get("share_individual") == "anonymous")
    assert mine["role"] == "owner"
    assert mine["share_individual"] == "anonymous"
    assert mine["share_group"] == "open"
    assert again["preview"]["meta"]["scene_graph_hash"]


def test_csg_persists_live_scene_through_gate(forge):
    engine: WorldForgeEngine = forge["engine"]
    souls: SoulStore = forge["souls"]
    first, _second = _souls(souls)
    world_id = engine.rslz_store.list_public_worlds()[0]["manifest"]["world_id"]
    engine.enter_world_session(first.soul_id, first, world_id)
    target = next(iter(engine._scenes[world_id]["nodes"]))
    before = engine._scenes[world_id]["meta"]["scene_graph_hash"]
    updated = engine.apply_scene_op(world_id, first.soul_id, {"op": "dig", "target": target})
    stored = engine.rslz_store.latest_scene(world_id)
    assert stored is not None
    assert stored["meta"]["scene_graph_hash"] == updated["meta"]["scene_graph_hash"]
    assert stored["meta"]["scene_graph_hash"] != before
    detail = engine.world_detail(world_id)
    assert detail["preview"]["meta"]["render_hash"] == updated["meta"]["render_hash"]


def test_presence_heartbeat_skips_unchanged_cursor(forge):
    engine: WorldForgeEngine = forge["engine"]
    souls: SoulStore = forge["souls"]
    first, _second = _souls(souls)
    world_id = engine.rslz_store.list_public_worlds()[0]["manifest"]["world_id"]
    engine.enter_world_session(first.soul_id, first, world_id)
    first_beat = engine.heartbeat_presence(world_id, first.soul_id, {"x": 12, "y": 18})
    second_beat = engine.heartbeat_presence(world_id, first.soul_id, {"x": 12.1, "y": 18.1})
    moved = engine.heartbeat_presence(world_id, first.soul_id, {"x": 40, "y": 50})
    assert first_beat["revision"] == second_beat["revision"]
    assert moved["revision"] == first_beat["revision"] + 1
