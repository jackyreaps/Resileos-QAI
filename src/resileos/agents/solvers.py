"""Built-in deterministic solvers wired by the default engine registry."""
from __future__ import annotations

import ast
import hashlib
import operator
from typing import Any

from resileos.agents.digest import canonical_json
from resileos.visual.keyframe_gen import generate as generate_keyframes
from resileos.visual.overlay_compositor import compose
from resileos.visual.schematic_solver import solve_layout
from resileos.visual.truth_renderer import render as truth_paint
from resileos.world.collision import physics_step
from resileos.world.diff import apply_diff, diff
from resileos.world.lighting import bake_lighting
from resileos.world.navmesh import find_path
from resileos.world.procedural import generate_terrain
from resileos.world.scene_graph import SceneGraph

_BINOPS = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.Div: operator.truediv,
    ast.FloorDiv: operator.floordiv,
    ast.Mod: operator.mod,
    ast.Pow: operator.pow,
}
_UNARY = {ast.UAdd: operator.pos, ast.USub: operator.neg}


def math_solve(payload: Any) -> dict[str, Any]:
    data = _as_dict(payload)
    expr = str(data.get("expr", data.get("expression", "0")))
    tree = ast.parse(expr, mode="eval")
    value = _eval_ast(tree.body)
    return {"expr": expr, "value": value, "conclusion": value}


def chain_proof(payload: Any) -> dict[str, Any]:
    data = _as_dict(payload)
    steps = list(data.get("steps", []))
    prev = str(data.get("genesis", ""))
    verified = []
    for i, step in enumerate(steps):
        body = step.get("data", step.get("claim", ""))
        expected = hashlib.sha3_256(f"{prev}|{canonical_json(body)}".encode()).hexdigest()
        given = str(step.get("hash", expected))
        ok = given == expected
        verified.append({"index": i, "hash": expected, "ok": ok})
        if not ok:
            return {
                "ok": False,
                "failed_at": i,
                "steps": verified,
                "conclusion": "chain broken",
            }
        prev = expected
    return {
        "ok": True,
        "tip": prev,
        "steps": verified,
        "conclusion": "chain intact",
    }


def recipe_compute(payload: Any) -> dict[str, Any]:
    data = _as_dict(payload)
    ingredients = dict(data.get("ingredients", {}))
    scale = float(data.get("scale", 1))
    scaled = {
        str(k): float(ingredients[k]) * scale for k in sorted(ingredients, key=str)
    }
    return {"scale": scale, "ingredients": scaled, "conclusion": "scaled"}


def hash_verify(payload: Any) -> dict[str, Any]:
    data = _as_dict(payload)
    raw = data.get("data", "")
    blob = raw if isinstance(raw, (bytes, bytearray)) else canonical_json(raw).encode()
    if isinstance(raw, str):
        blob = raw.encode("utf-8")
    algo = str(data.get("algo", "sha3_256"))
    if algo != "sha3_256":
        raise ValueError("only sha3_256 is supported")
    digest = hashlib.sha3_256(blob).hexdigest()
    expected = str(data.get("hash", digest))
    return {
        "hash": digest,
        "ok": digest == expected,
        "conclusion": "match" if digest == expected else "mismatch",
    }


def layout_solve(payload: Any) -> list[dict[str, Any]]:
    data = _as_dict(payload)
    return solve_layout(
        data.get("nodes", []),
        data.get("edges", []),
        float(data.get("w", 800)),
        float(data.get("h", 600)),
        int(data.get("iterations", 200)),
    )


def truth_render(payload: Any) -> dict[str, Any]:
    return truth_paint(_as_dict(payload))


def overlay_compose(payload: Any) -> dict[str, Any]:
    data = _as_dict(payload)
    return compose(
        data.get("overlays", []),
        int(data.get("w", 800)),
        int(data.get("h", 600)),
    )


def keyframe_gen(payload: Any) -> list[dict[str, Any]]:
    data = _as_dict(payload)
    return generate_keyframes(
        data.get("nodes", []),
        int(data.get("duration_ms", 800)),
        int(data.get("steps", 24)),
    )


def world_query(payload: Any) -> list[dict[str, Any]]:
    data = _as_dict(payload)
    scene = SceneGraph.from_dict(data.get("scene", data))
    camera = tuple(data.get("camera", (0, 0, 0)))
    frustum = data.get("frustum")
    return [n.to_dict() for n in scene.get_visible(camera, frustum)]


def world_gen(payload: Any) -> dict[str, Any]:
    data = _as_dict(payload)
    return generate_terrain(
        int(data.get("seed", 0)),
        int(data.get("size", 16)),
        int(data.get("resolution", 8)),
    )


def world_physics(payload: Any) -> dict[str, Any]:
    return physics_step(_as_dict(payload))


def world_path(payload: Any) -> list[tuple]:
    data = _as_dict(payload)
    return find_path(
        tuple(data.get("start", (0, 0))),
        tuple(data.get("goal", (0, 0))),
        data.get("grid", [[True]]),
    )


def world_light(payload: Any) -> dict[str, tuple[float, float, float]]:
    data = _as_dict(payload)
    scene = data.get("scene", data)
    if isinstance(scene, dict) and "nodes" not in scene and "camera" not in data:
        graph = SceneGraph.from_dict(scene)
    else:
        graph = SceneGraph.from_dict(data.get("scene", scene))
    baked = bake_lighting(
        graph,
        list(data.get("lights", [])),
        int(data.get("resolution", 32)),
    )
    return baked


def math_animate(payload: Any) -> dict[str, Any]:
    from resileos.visual.manim_renderer import render_proof_animation

    data = _as_dict(payload)
    out_path = str(data.get("out_path") or "data/files/cinema/proof.mp4")
    return render_proof_animation(data, out_path)


def compose_video(payload: Any) -> dict[str, Any]:
    from resileos.visual.ffmpeg_composer import compose_final

    data = _as_dict(payload)
    return compose_final(
        str(data.get("video") or ""),
        str(data.get("voiceover") or ""),
        str(data.get("music") or ""),
        str(data.get("captions") or ""),
        str(data.get("out") or "data/files/cinema/compose.mp4"),
        sfx=str(data.get("sfx") or "") or None,
    )


def detect_cuts(payload: Any) -> dict[str, Any]:
    import numpy as np

    from resileos.visual.cut_detector import detect_cuts as _detect

    data = _as_dict(payload)
    audio = np.asarray(data.get("audio") or [], dtype=np.float64)
    cuts = _detect(audio, sr=int(data.get("sr") or 16000))
    return {"cuts": cuts, "count": len(cuts)}


def find_highlights(payload: Any) -> dict[str, Any]:
    from resileos.visual.highlight_detector import find_highlights as _find

    data = _as_dict(payload)
    spans = _find(list(data.get("transcript") or []), list(data.get("engagement") or []))
    return {"highlights": spans}


def remotion_batch(payload: Any) -> dict[str, Any]:
    from resileos.visual.remotion_batch import generate_batch

    data = _as_dict(payload)
    return generate_batch(
        str(data.get("template_id") or "cinema-beat"),
        list(data.get("variables") or []),
        str(data.get("out_dir") or "data/files/cinema/remotion"),
    )


def cinema_build(payload: Any) -> dict[str, Any]:
    from resileos.visual.cinema_pipeline import build_cinema

    return build_cinema(_as_dict(payload))


def world_diff(payload: Any) -> dict[str, Any]:
    data = _as_dict(payload)
    if "apply" in data:
        return apply_diff(data.get("scene", {}), data["apply"])
    return diff(data.get("scene_a", {}), data.get("scene_b", {}))


def _as_dict(payload: Any) -> dict[str, Any]:
    if payload is None:
        return {}
    if isinstance(payload, dict):
        return payload
    return {"value": payload}


def _eval_ast(node: ast.AST) -> float | int:
    if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)):
        return node.value
    if isinstance(node, ast.UnaryOp) and type(node.op) in _UNARY:
        return _UNARY[type(node.op)](_eval_ast(node.operand))
    if isinstance(node, ast.BinOp) and type(node.op) in _BINOPS:
        return _BINOPS[type(node.op)](_eval_ast(node.left), _eval_ast(node.right))
    raise ValueError("unsupported math expression")
