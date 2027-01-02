"""Deterministic scene-graph CSG ops for dig, cut, and combine.

The browser may preview with three-bvh-csg. Durable state is the op log
plus the rebuilt scene hashes: residual_hash → scene_graph_hash → render_hash.
"""
from __future__ import annotations

import copy
import hashlib
from typing import Any

from resileos.studio.world.canonical import scene_graph_hash
from resileos.visual.residual_render import render_world, residual_from_scene, sha3_canonical

CSG_OPS = ("dig", "cut", "combine")


class CsgError(ValueError):
    """Raised when a CSG op cannot be applied."""


def _node(scene: dict[str, Any], node_id: str) -> dict[str, Any]:
    nodes = scene.get("nodes") or {}
    node = nodes.get(node_id)
    if not isinstance(node, dict):
        raise CsgError(f"unknown node {node_id}")
    return dict(node)


def apply_csg_op(scene: dict[str, Any], op: dict[str, Any]) -> dict[str, Any]:
    kind = str(op.get("op") or "")
    if kind not in CSG_OPS:
        raise CsgError("op must be dig, cut, or combine")
    next_scene = copy.deepcopy(scene)
    nodes = dict(next_scene.get("nodes") or {})
    target_id = str(op.get("target") or "")
    target = _node(next_scene, target_id)
    digest = hashlib.sha3_256(f"{kind}:{target_id}:{op.get('tool') or ''}".encode("utf-8")).hexdigest()[:8]

    if kind == "dig":
        transform = list(target.get("transform") or [0, 0, 0, 0, 0, 0, 1, 1, 1])
        while len(transform) < 9:
            transform.append(1.0 if len(transform) >= 6 else 0.0)
        transform[1] = float(transform[1]) - 0.75
        transform[7] = max(0.25, float(transform[7]) * 0.85)
        target["transform"] = transform
        target["csg"] = "dug"
        nodes[target_id] = target
        cavity_id = f"{target_id}:cavity:{digest}"
        nodes[cavity_id] = {
            "node_id": cavity_id,
            "parent": target_id,
            "transform": [transform[0], transform[1] - 0.4, transform[2], 0, 0, 0, 0.6, 0.3, 0.6],
            "mesh_ref": f"mesh:cavity:{digest}",
            "visibility": "visible",
            "collider": "box",
            "lighting_bake": target.get("lighting_bake") or [0.3, 0.3, 0.35],
            "label": "cavity",
        }
    elif kind == "cut":
        transform = list(target.get("transform") or [0, 0, 0, 0, 0, 0, 1, 1, 1])
        left_id = f"{target_id}:cut_a:{digest}"
        right_id = f"{target_id}:cut_b:{digest}"
        left = dict(target)
        right = dict(target)
        left["node_id"] = left_id
        right["node_id"] = right_id
        left["transform"] = [float(transform[0]) - 0.6, *transform[1:]]
        right["transform"] = [float(transform[0]) + 0.6, *transform[1:]]
        left["mesh_ref"] = f"mesh:cut_a:{digest}"
        right["mesh_ref"] = f"mesh:cut_b:{digest}"
        left["label"] = f"{target.get('label') or target_id} a"
        right["label"] = f"{target.get('label') or target_id} b"
        nodes.pop(target_id, None)
        nodes[left_id] = left
        nodes[right_id] = right
    else:
        other_id = str(op.get("tool") or "")
        other = _node(next_scene, other_id)
        combined_id = f"{target_id}:union:{digest}"
        t = list(target.get("transform") or [0, 0, 0, 0, 0, 0, 1, 1, 1])
        o = list(other.get("transform") or [0, 0, 0, 0, 0, 0, 1, 1, 1])
        nodes.pop(target_id, None)
        nodes.pop(other_id, None)
        nodes[combined_id] = {
            "node_id": combined_id,
            "parent": None,
            "transform": [
                (float(t[0]) + float(o[0])) / 2.0,
                (float(t[1]) + float(o[1])) / 2.0,
                (float(t[2]) + float(o[2])) / 2.0,
                0,
                0,
                0,
                max(float(t[6]), float(o[6])),
                max(float(t[7]), float(o[7])),
                max(float(t[8]), float(o[8])),
            ],
            "mesh_ref": f"mesh:union:{digest}",
            "visibility": "visible",
            "collider": "box",
            "lighting_bake": target.get("lighting_bake") or [0.5, 0.5, 0.55],
            "label": "combined",
        }

    next_scene["nodes"] = nodes
    ops = list(next_scene.get("ops") or [])
    recorded = {
        "op": kind,
        "target": target_id,
        "tool": op.get("tool") or "",
        "digest": digest,
    }
    ops.append(recorded)
    next_scene["ops"] = ops
    residual = residual_from_scene(next_scene)
    residual_hash = sha3_canonical(residual)
    graph_hash = scene_graph_hash(next_scene)
    rendered = render_world(next_scene, "2d_articulated")
    meta = dict(next_scene.get("meta") or {})
    meta["residual_hash"] = residual_hash
    meta["scene_graph_hash"] = graph_hash
    meta["render_hash"] = rendered.get("render_hash") or ""
    meta["render_status"] = rendered.get("status")
    next_scene["meta"] = meta
    next_scene["last_op"] = recorded
    return next_scene
