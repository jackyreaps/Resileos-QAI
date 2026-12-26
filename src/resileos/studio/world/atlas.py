"""Atlas overlay: project ``level_core`` world nodes and the scene-graph tree.

Atlas is the world-bearing map layer under Apollo. Nodes come from
``level_core.world_at``. Edges come from ``environment()``'s ``scene_graph``
overlay tree. External triples are an optional overlay on that projection.

Cascade math stays in ``level_core``: nesting ``12 ⊂ 9 ⊂ 3``, waist 36,
and ``frame_weight`` as ranking-only. This module never treats the address
as a visual gain, never learns, and never writes scars or Titanos.
"""
from __future__ import annotations

from typing import Any, Optional

from resileos.studio import level_core as core
from resileos.studio.world.provenance import edge_id, node_id

# Semantic render hints only. schema.py stays free of backend names.
KIND_RENDER_HINT = {
    "world": "entity",
    "place": "city",
    "faction": "entity",
    "scene": "camera_anchor",
    "asset": "label",
}

# Overlay-tree frames map back to world_at kinds.
_FRAME_KIND = {3: "world", 5: "place", 9: "scene", 12: "asset"}

# Parent → child nesting on the overlay tree is spatial.
OVERLAY_RELATION = "part_of"
OVERLAY_EDGE_HINT = "spatial"


def kind_render_hint(kind: Optional[str]) -> str:
    return KIND_RENDER_HINT.get(str(kind or ""), "entity")


def atlas_node_key(kind: str, ident: Any, name: Any) -> str:
    token = ident if ident not in (None, "") else name
    return node_id(str(kind or "entity"), str(token if token not in (None, "") else "unnamed"))


def load_atlas_projection(
    project: dict[str, Any],
    frame: int = 12,
    *,
    seed: Any = None,
    environment: Optional[dict[str, Any]] = None,
) -> dict[str, Any]:
    """Load world_at nodes and the environment scene_graph overlay tree."""
    world = core.world_at(project, frame)
    env = environment if environment is not None else core.environment(project, seed=seed)
    if not env.get("ok"):
        raise ValueError(env.get("reason") or "environment projection failed")
    scene_graph = env.get("scene_graph") or {}
    return {
        "world": world,
        "environment": env,
        "scene_graph": scene_graph,
        "frame": world.get("frame"),
        "depth": world.get("depth"),
    }


def _index_nodes(nodes: list[dict[str, Any]]) -> dict[str, dict[str, Any]]:
    index: dict[str, dict[str, Any]] = {}
    for node in nodes:
        for key in (node.get("id"), node.get("name"), node.get("label")):
            if key in (None, ""):
                continue
            index.setdefault(str(key), node)
    return index


def overlay_nodes_from_scene_graph(
    scene_graph: dict[str, Any],
    existing: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    """Add overlay-tree names that world_at did not already emit."""
    known = _index_nodes(existing)
    extra: list[dict[str, Any]] = []
    for inst in scene_graph.get("instances") or []:
        name = inst.get("name")
        if name in (None, "") or str(name) in known:
            continue
        frame = int(inst.get("frame") or 3)
        kind = _FRAME_KIND.get(frame, "entity")
        node = {
            "depth": frame,
            "kind": kind,
            "id": str(name),
            "name": str(name),
            "overlay_path": inst.get("path"),
            "overlay_frame": frame,
            # Address is recorded for ranking only; never a visual gain.
            "address": inst.get("address"),
            "span": inst.get("span"),
        }
        extra.append(node)
        known[str(name)] = node
    return extra


def overlay_edges_from_scene_graph(
    scene_graph: dict[str, Any],
    nodes: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    """Derive parent→child edges from the flattened overlay tree paths."""
    by_path = {
        str(inst.get("path")): inst for inst in (scene_graph.get("instances") or [])
    }
    index = _index_nodes(nodes)
    edges: list[dict[str, Any]] = []
    seen: set[str] = set()
    for inst in scene_graph.get("instances") or []:
        path = str(inst.get("path") or "")
        if "/" not in path:
            continue
        parent_path = path.rsplit("/", 1)[0]
        parent_inst = by_path.get(parent_path)
        if parent_inst is None:
            continue
        parent = index.get(str(parent_inst.get("name")))
        child = index.get(str(inst.get("name")))
        if parent is None or child is None:
            continue
        src_key = str(parent.get("id") or parent.get("name"))
        dst_key = str(child.get("id") or child.get("name"))
        eid = edge_id(src_key, OVERLAY_RELATION, dst_key)
        if eid in seen:
            continue
        seen.add(eid)
        edges.append(
            {
                "id": eid,
                "src_kind": parent.get("kind") or "entity",
                "src_key": src_key,
                "dst_kind": child.get("kind") or "entity",
                "dst_key": dst_key,
                "relation": OVERLAY_RELATION,
                "render_hint": OVERLAY_EDGE_HINT,
                "overlay_path": path,
                "parent_path": parent_path,
            }
        )
    return edges
