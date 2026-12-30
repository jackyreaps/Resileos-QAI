"""Internal dispatch stays in-process, uses zero tokens, and falls through."""
from __future__ import annotations

import hashlib

from resileos.agents.digest import digest
from resileos.agents.internal_dispatch import (
    INTERNAL_ACTIONS,
    default_engines,
    try_internal,
)
from resileos.agents.solvers import chain_proof


REQUIRED = {
    "math_solve",
    "chain_proof",
    "recipe_compute",
    "hash_verify",
    "layout_solve",
    "truth_render",
    "overlay_compose",
    "keyframe_gen",
    "physics_step",
    "world_query",
    "world_gen",
    "world_physics",
    "world_path",
    "world_light",
    "world_diff",
}


def test_internal_actions_cover_required():
    assert REQUIRED <= set(INTERNAL_ACTIONS)


def test_unknown_action_falls_through():
    engines = default_engines()
    assert try_internal({"action": "llm_explain", "input": {}}, engines) is None


def test_missing_handler_falls_through():
    assert try_internal({"action": "math_solve", "input": {"expr": "1+1"}}, {}) is None


def test_math_solve_zero_tokens():
    result = try_internal(
        {"action": "math_solve", "input": {"expr": "2 + 3 * 4"}},
        default_engines(),
    )
    assert result is not None
    assert result["status"] == "COMPLETED"
    assert result["source"] == "internal"
    assert result["tokens_used"] == 0
    assert result["output"]["value"] == 14


def test_layout_and_truth_dispatch():
    engines = default_engines()
    layout = try_internal(
        {
            "action": "layout_solve",
            "input": {
                "nodes": [{"id": "A"}, {"id": "B"}],
                "edges": [("A", "B")],
                "w": 400,
                "h": 300,
                "iterations": 20,
            },
        },
        engines,
    )
    assert layout["tokens_used"] == 0
    assert layout["output"][0]["id"] == "A"
    truth = try_internal(
        {
            "action": "truth_render",
            "input": {
                "entities": ["X"],
                "edges": [],
                "abstained": False,
                "confidence": 0.95,
            },
        },
        engines,
    )
    assert truth["output"]["nodes"][0]["color"] == "#38BDF8"


def test_world_actions_dispatch():
    engines = default_engines()
    gen = try_internal(
        {
            "action": "world_gen",
            "input": {"seed": 1, "size": 8, "resolution": 4},
        },
        engines,
    )
    assert gen["source"] == "internal"
    assert gen["tokens_used"] == 0
    assert "positions" in gen["output"]

    grid = [[True, True], [True, True]]
    path = try_internal(
        {"action": "world_path", "input": {"start": (0, 0), "goal": (1, 1), "grid": grid}},
        engines,
    )
    assert path["output"][0] == (0, 0)
    assert path["output"][-1] == (1, 1)


def test_hash_verify_and_chain_proof():
    engines = default_engines()
    payload = "resileos"
    digest_hex = hashlib.sha3_256(payload.encode()).hexdigest()
    verified = try_internal(
        {
            "action": "hash_verify",
            "input": {"data": payload, "hash": digest_hex},
        },
        engines,
    )
    assert verified["output"]["ok"] is True

    proof = chain_proof({"genesis": "g", "steps": [{"data": "a"}, {"data": "b"}]})
    assert proof["ok"] is True
    again = chain_proof({"genesis": "g", "steps": [{"data": "a"}, {"data": "b"}]})
    assert proof == again


def test_recipe_compute():
    result = try_internal(
        {
            "action": "recipe_compute",
            "input": {"ingredients": {"flour": 2, "water": 1}, "scale": 3},
        },
        default_engines(),
    )
    assert result["output"]["ingredients"]["flour"] == 6.0


def test_digest_canonical_and_hash_prefix():
    small = {"b": 2, "a": 1}
    assert digest(small) == '{"a":1,"b":2}'
    big = {"conclusion": "done", "blob": "x" * 2000}
    summary = digest(big, max_tokens=20)
    assert "Hash:" in summary
    assert "SHA3-256:" in summary
    assert digest(big, max_tokens=20) == summary


def test_physics_step_dispatch():
    nodes = [
        {
            "node_id": "a",
            "parent": None,
            "transform": [0, 0, 0, 0, 0, 0, 1, 1, 1],
            "mesh_ref": "",
            "visibility": "visible",
            "collider": "box",
        },
        {
            "node_id": "b",
            "parent": None,
            "transform": [0.1, 0, 0, 0, 0, 0, 1, 1, 1],
            "mesh_ref": "",
            "visibility": "visible",
            "collider": "box",
        },
    ]
    result = try_internal(
        {"action": "physics_step", "input": {"nodes": nodes, "iterations": 4}},
        default_engines(),
    )
    assert result["tokens_used"] == 0
    out = result["output"]["nodes"]
    assert out[0]["transform"][0] != out[1]["transform"][0]
