"""Residual-faithful world render. Incomplete residuals ABSTAIN; no invented pixels."""
from __future__ import annotations

import hashlib
from typing import Any

from resileos.visual.truth_renderer import render as truth_render
from resileos.visual.upscale_policy import _edges_set, _nodes_map, allowed_paint_fields
from resileos.world.scene_graph import SceneGraph

ABSTAIN_EVENTS: list[dict[str, Any]] = []
_ABSTAIN_CALLBACKS: list[Any] = []


def subscribe_abstain(callback: Any) -> Any:
    _ABSTAIN_CALLBACKS.append(callback)

    def _unsubscribe() -> None:
        if callback in _ABSTAIN_CALLBACKS:
            _ABSTAIN_CALLBACKS.remove(callback)

    return _unsubscribe


def emit_abstain_event(reason: str, extra: dict[str, Any] | None = None) -> dict[str, Any]:
    event = {
        "type": "conflict",
        "outcome": "ABSTAIN",
        "status": "ABSTAIN",
        "reason": str(reason),
        "conflict": True,
        "agentEye": "red",
    }
    if extra:
        event.update(extra)
    ABSTAIN_EVENTS.append(dict(event))
    for callback in list(_ABSTAIN_CALLBACKS):
        callback(dict(event))
    try:
        from resileos.storage.rslz_gate import emit_gate_event

        emit_gate_event(event)
    except Exception:
        pass
    return event


def reset_abstain_events() -> None:
    ABSTAIN_EVENTS.clear()


def canonical_sorted_payload(payload: Any) -> Any:
    if isinstance(payload, dict):
        return {str(key): canonical_sorted_payload(payload[key]) for key in sorted(payload, key=lambda k: str(k))}
    if isinstance(payload, (list, tuple)):
        return [canonical_sorted_payload(item) for item in payload]
    if isinstance(payload, SceneGraph):
        return canonical_sorted_payload(payload.to_dict())
    return payload


def sha3_canonical(payload: Any) -> str:
    import json

    blob = json.dumps(canonical_sorted_payload(payload), sort_keys=True, separators=(",", ":"), default=str)
    return hashlib.sha3_256(blob.encode("utf-8")).hexdigest()


def _scene_dict(scene: Any) -> dict[str, Any]:
    if isinstance(scene, SceneGraph):
        return {"nodes": scene.to_dict(), "edges": [], "lighting": {}}
    if isinstance(scene, dict):
        return dict(scene)
    if hasattr(scene, "to_dict"):
        data = scene.to_dict()
        if isinstance(data, dict):
            return data
    return {"nodes": {}, "edges": [], "lighting": {}}


def _lighting_map(scene: dict[str, Any], nodes: dict[str, Any]) -> dict[str, Any]:
    lighting = scene.get("lighting")
    if lighting is None:
        lighting = scene.get("lighting_bake")
    baked: dict[str, Any] = {}
    if isinstance(lighting, dict):
        baked.update({str(k): v for k, v in lighting.items()})
    for node_id, node in nodes.items():
        if not isinstance(node, dict):
            continue
        if node.get("lighting_bake") is not None:
            baked[node_id] = node.get("lighting_bake")
        elif node.get("lighting") is not None:
            baked[node_id] = node.get("lighting")
    return baked


def _mesh_ref(node: Any) -> str:
    if isinstance(node, dict):
        return str(node.get("mesh_ref", ""))
    return str(getattr(node, "mesh_ref", "") or "")


def residual_from_scene(scene: Any) -> dict[str, Any]:
    data = _scene_dict(scene)
    nodes = _nodes_map(data)
    lighting = _lighting_map(data, nodes)
    edges = []
    for src, dst in sorted(_edges_set(data)):
        edges.append({"from": src, "to": dst})
    residual_nodes = {}
    for node_id in sorted(nodes):
        item = nodes[node_id]
        packed = dict(item) if isinstance(item, dict) else {"node_id": node_id, "value": item}
        packed["node_id"] = node_id
        if node_id in lighting:
            packed["lighting_bake"] = lighting[node_id]
        residual_nodes[node_id] = packed
    return {
        "nodes": residual_nodes,
        "edges": edges,
        "lighting": {key: lighting[key] for key in sorted(lighting)},
    }


def _missing_residual(residual: dict[str, Any]) -> list[str]:
    missing: list[str] = []
    lighting = residual.get("lighting") or {}
    for node_id, node in (residual.get("nodes") or {}).items():
        if _mesh_ref(node) == "none":
            missing.append(f"{node_id}:mesh_ref")
        bake = None
        if isinstance(node, dict):
            bake = node.get("lighting_bake", node.get("lighting"))
        if bake is None:
            bake = lighting.get(node_id)
        if bake is None or bake == "" or bake == "none":
            missing.append(f"{node_id}:lighting_bake")
    return missing


def _paint_frame(residual: dict[str, Any], tier: str) -> dict[str, Any]:
    entities = list((residual.get("nodes") or {}).keys())
    edges = []
    for edge in residual.get("edges") or []:
        pair_from = edge.get("from") if isinstance(edge, dict) else None
        pair_to = edge.get("to") if isinstance(edge, dict) else None
        if pair_from and pair_to:
            edges.append((pair_from, "link", pair_to))
    painted = truth_render(
        {
            "abstained": False,
            "confidence": 1.0,
            "entities": entities,
            "edges": edges,
        }
    )
    fields = allowed_paint_fields(tier)
    nodes = []
    lighting = residual.get("lighting") or {}
    for node in painted.get("nodes") or []:
        row = dict(node)
        node_id = str(row.get("id") or "")
        if "pulse" in fields:
            row.setdefault("pulse", True)
        if "keyframes" in fields:
            row.setdefault("keyframes", [{"t": 0, "id": node_id}])
        if "depth" in fields:
            row.setdefault("depth", 0.0)
        if "lighting" in fields:
            row.setdefault("lighting", lighting.get(node_id))
        if "pbr" in fields:
            row.setdefault("pbr", {"metalness": 0.0, "roughness": 1.0})
        nodes.append(row)
    nodes.sort(key=lambda item: str(item.get("id") or ""))
    return {
        "tier": str(tier),
        "nodes": nodes,
        "edges": list(painted.get("edges") or []),
    }


def render_world(scene: Any, tier: str, *, rendered: dict[str, Any] | None = None) -> dict[str, Any]:
    """Render a residual world or ABSTAIN. Never invents pixels or structure."""
    residual = residual_from_scene(scene)
    residual_hash = sha3_canonical(residual)
    missing = _missing_residual(residual)
    if missing:
        emit_abstain_event("incomplete_residual", {"missing": list(missing), "residual_hash": residual_hash})
        return {
            "status": "ABSTAIN",
            "reason": "incomplete_residual",
            "missing": missing,
            "residual_hash": residual_hash,
        }

    frame = dict(rendered) if rendered is not None else _paint_frame(residual, tier)
    residual_ids = set((residual.get("nodes") or {}).keys())
    rendered_ids = set(_nodes_map(frame))
    if rendered_ids - residual_ids:
        emit_abstain_event(
            "render_invented_structure",
            {"residual_hash": residual_hash, "invented": sorted(rendered_ids - residual_ids)},
        )
        return {
            "status": "ABSTAIN",
            "reason": "render_invented_structure",
            "residual_hash": residual_hash,
        }

    render_hash = sha3_canonical(frame)
    return {
        "status": "OK",
        "tier": str(tier),
        "residual_hash": residual_hash,
        "render_hash": render_hash,
        "frame": frame,
        "residual": residual,
    }
