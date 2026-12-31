"""Residual hashes, ABSTAIN paths, and projection-only upscaling."""
from __future__ import annotations

import pytest

from resileos.visual.native_media_backend import apply_upscale_policy
from resileos.visual.residual_render import render_world, reset_abstain_events, ABSTAIN_EVENTS
from resileos.visual.upscale_policy import validate_upscale

TIERS = ("2d_medallion", "2d_articulated", "25d_physics", "3d_high_fidelity")


def _complete_scene() -> dict:
    return {
        "nodes": {
            "b": {
                "node_id": "b",
                "mesh_ref": "mesh:b",
                "lighting_bake": [0.2, 0.2, 0.2],
                "transform": [1, 0, 0],
            },
            "a": {
                "node_id": "a",
                "mesh_ref": "mesh:a",
                "lighting_bake": [0.4, 0.4, 0.4],
                "transform": [0, 0, 0],
            },
        },
        "edges": [{"from": "a", "to": "b"}],
        "lighting": {"a": [0.4, 0.4, 0.4], "b": [0.2, 0.2, 0.2]},
    }


@pytest.fixture(autouse=True)
def _fresh_events():
    reset_abstain_events()
    yield
    reset_abstain_events()


def test_render_world_hashes_are_deterministic():
    scene = _complete_scene()
    shuffled = {
        "lighting": {"b": [0.2, 0.2, 0.2], "a": [0.4, 0.4, 0.4]},
        "edges": [{"to": "b", "from": "a"}],
        "nodes": {
            "a": scene["nodes"]["a"],
            "b": scene["nodes"]["b"],
        },
    }
    first = render_world(scene, "2d_medallion")
    second = render_world(shuffled, "2d_medallion")
    assert first["status"] == "OK"
    assert first["residual_hash"] == second["residual_hash"]
    assert first["render_hash"] == second["render_hash"]
    assert len(first["residual_hash"]) == 64
    assert len(first["render_hash"]) == 64
    again = render_world(scene, "2d_medallion")
    assert again["residual_hash"] == first["residual_hash"]
    assert again["render_hash"] == first["render_hash"]


def test_abstain_on_missing_mesh_or_lighting():
    missing_mesh = _complete_scene()
    missing_mesh["nodes"]["a"]["mesh_ref"] = "none"
    out = render_world(missing_mesh, "25d_physics")
    assert out["status"] == "ABSTAIN"
    assert out["reason"] == "incomplete_residual"
    assert any(item.endswith(":mesh_ref") for item in out["missing"])
    assert ABSTAIN_EVENTS[-1]["type"] == "conflict"
    assert ABSTAIN_EVENTS[-1]["agentEye"] == "red"

    missing_light = _complete_scene()
    missing_light["nodes"]["b"].pop("lighting_bake")
    missing_light["lighting"].pop("b")
    out = render_world(missing_light, "3d_high_fidelity")
    assert out["status"] == "ABSTAIN"
    assert out["reason"] == "incomplete_residual"
    assert any(item.endswith(":lighting_bake") for item in out["missing"])


def test_abstain_on_invented_nodes():
    scene = _complete_scene()
    invented = {
        "nodes": [
            {"id": "a", "color": "#38BDF8"},
            {"id": "ghost", "color": "#ffffff"},
        ],
        "edges": [],
    }
    out = render_world(scene, "2d_articulated", rendered=invented)
    assert out["status"] == "ABSTAIN"
    assert out["reason"] == "render_invented_structure"
    assert ABSTAIN_EVENTS[-1]["reason"] == "render_invented_structure"
    assert ABSTAIN_EVENTS[-1]["type"] == "conflict"


@pytest.mark.parametrize("tier", TIERS)
def test_validate_upscale_allows_lod_and_paint_rejects_invention(tier):
    residual = {
        "nodes": {
            "a": {"node_id": "a"},
            "b": {"node_id": "b"},
            "c": {"node_id": "c"},
        },
        "edges": [{"from": "a", "to": "b"}, {"from": "b", "to": "c"}],
    }
    lod = {
        "nodes": [
            {
                "id": "a",
                "color": "#38BDF8",
                "pulse": True,
                "keyframes": [{"t": 0}],
                "depth": 1.5,
                "lighting": [1, 1, 1],
                "pbr": {"metalness": 0.1, "roughness": 0.4},
            }
        ],
        "edges": [],
    }
    assert validate_upscale(residual, lod, tier) is True
    painted = {
        "nodes": [
            {"id": "a", "color": "#111111", "pulse": False},
            {"id": "b", "color": "#222222", "pbr": {"metalness": 1.0}},
        ],
        "edges": [{"from": "a", "to": "b"}],
    }
    assert validate_upscale(residual, painted, tier) is True
    invented_node = {
        "nodes": [{"id": "a"}, {"id": "invented"}],
        "edges": [{"from": "a", "to": "b"}],
    }
    assert validate_upscale(residual, invented_node, tier) is False
    invented_edge = {
        "nodes": [{"id": "a"}, {"id": "c"}],
        "edges": [{"from": "a", "to": "c"}],
    }
    assert validate_upscale(residual, invented_edge, tier) is False


@pytest.mark.parametrize("tier", TIERS)
def test_native_media_backend_abstains_on_upscale_violation(tier):
    residual = {
        "nodes": {"a": {"node_id": "a"}, "b": {"node_id": "b"}},
        "edges": [{"from": "a", "to": "b"}],
    }
    ok = apply_upscale_policy(
        residual,
        {"nodes": [{"id": "a", "color": "#38BDF8"}], "edges": []},
        tier,
    )
    assert ok["status"] == "OK"
    denied = apply_upscale_policy(
        residual,
        {"nodes": [{"id": "a"}, {"id": "ghost"}], "edges": [{"from": "a", "to": "ghost"}]},
        tier,
    )
    assert denied == {"status": "ABSTAIN", "reason": "upscale_invented_structure"}
