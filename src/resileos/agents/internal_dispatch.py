"""Gate before any external LLM/tool call. Deterministic work stays in-process."""
from __future__ import annotations

from typing import Any, Callable

from resileos.agents import solvers

INTERNAL_ACTIONS = frozenset(
    {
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
        "math_animate",
        "compose_video",
        "detect_cuts",
        "find_highlights",
        "remotion_batch",
        "cinema_build",
    }
)


def try_internal(step_spec: dict[str, Any], engines: dict[str, Callable]) -> dict | None:
    """Run a deterministic internal action, or return None to fall through."""
    action = step_spec.get("action")
    if action not in INTERNAL_ACTIONS:
        return None
    handler = engines.get(action)
    if handler is None:
        return None
    payload = step_spec.get("input", {})
    result = handler(payload)
    return {
        "status": "COMPLETED",
        "source": "internal",
        "tokens_used": 0,
        "output": result,
    }


def default_engines() -> dict[str, Callable]:
    """Wire built-in solvers for every INTERNAL_ACTIONS entry."""
    return {
        "math_solve": solvers.math_solve,
        "chain_proof": solvers.chain_proof,
        "recipe_compute": solvers.recipe_compute,
        "hash_verify": solvers.hash_verify,
        "layout_solve": solvers.layout_solve,
        "truth_render": solvers.truth_render,
        "overlay_compose": solvers.overlay_compose,
        "keyframe_gen": solvers.keyframe_gen,
        "physics_step": solvers.world_physics,
        "world_query": solvers.world_query,
        "world_gen": solvers.world_gen,
        "world_physics": solvers.world_physics,
        "world_path": solvers.world_path,
        "world_light": solvers.world_light,
        "world_diff": solvers.world_diff,
        "math_animate": solvers.math_animate,
        "compose_video": solvers.compose_video,
        "detect_cuts": solvers.detect_cuts,
        "find_highlights": solvers.find_highlights,
        "remotion_batch": solvers.remotion_batch,
        "cinema_build": solvers.cinema_build,
    }
