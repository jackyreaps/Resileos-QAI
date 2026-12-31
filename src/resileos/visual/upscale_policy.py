"""Projection-only upscaling: richer paint is allowed, invented structure is not."""
from __future__ import annotations

from typing import Any

RENDER_TIERS = (
    "2d_medallion",
    "2d_articulated",
    "25d_physics",
    "3d_high_fidelity",
)

TIER_PAINT_FIELDS: dict[str, tuple[str, ...]] = {
    "2d_medallion": ("color",),
    "2d_articulated": ("color", "pulse", "keyframes"),
    "25d_physics": ("color", "pulse", "keyframes", "depth", "lighting"),
    "3d_high_fidelity": ("color", "pulse", "keyframes", "depth", "lighting", "pbr"),
}


def _node_id(item: Any) -> str:
    if isinstance(item, dict):
        return str(item.get("node_id") or item.get("id") or "")
    return str(getattr(item, "node_id", getattr(item, "id", item)) or "")


def _nodes_map(payload: Any) -> dict[str, Any]:
    if payload is None:
        return {}
    if isinstance(payload, dict) and "nodes" in payload:
        raw = payload.get("nodes")
    else:
        raw = payload
    if isinstance(raw, dict):
        out: dict[str, Any] = {}
        for key, item in raw.items():
            ident = _node_id(item) or str(key)
            if ident:
                out[ident] = item
        return out
    if isinstance(raw, (list, tuple)):
        out = {}
        for item in raw:
            ident = _node_id(item)
            if ident:
                out[ident] = item
        return out
    return {}


def _edge_pair(item: Any) -> tuple[str, str] | None:
    if isinstance(item, dict):
        src = item.get("from", item.get("src", item.get("a")))
        dst = item.get("to", item.get("dst", item.get("c", item.get("b"))))
        if src is None or dst is None:
            return None
        return (str(src), str(dst))
    if isinstance(item, (list, tuple)) and len(item) >= 2:
        if len(item) >= 3:
            return (str(item[0]), str(item[2]))
        return (str(item[0]), str(item[1]))
    return None


def _edges_set(payload: Any) -> set[tuple[str, str]]:
    if payload is None:
        return set()
    raw = payload.get("edges") if isinstance(payload, dict) else payload
    found: set[tuple[str, str]] = set()
    if isinstance(raw, dict):
        for key, item in raw.items():
            pair = _edge_pair(item)
            if pair is None and isinstance(key, str) and "->" in key:
                left, right = key.split("->", 1)
                pair = (left, right)
            if pair is not None:
                found.add(pair)
        return found
    if isinstance(raw, (list, tuple, set)):
        for item in raw:
            pair = _edge_pair(item)
            if pair is not None:
                found.add(pair)
    return found


def allowed_paint_fields(tier: str) -> tuple[str, ...]:
    name = str(tier or "")
    return TIER_PAINT_FIELDS.get(name, TIER_PAINT_FIELDS["2d_medallion"])


def validate_upscale(residual: dict, rendered: dict, tier: str) -> bool:
    """Hard-fail invented nodes or edges. LOD subsets and paint detail pass."""
    _ = allowed_paint_fields(tier)
    residual_nodes = set(_nodes_map(residual or {}))
    rendered_nodes = set(_nodes_map(rendered or {}))
    if rendered_nodes - residual_nodes:
        return False
    residual_edges = _edges_set(residual or {})
    rendered_edges = _edges_set(rendered or {})
    if rendered_edges - residual_edges:
        return False
    return True
