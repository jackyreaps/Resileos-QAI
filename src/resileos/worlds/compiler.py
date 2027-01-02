"""Compile a ``world:game`` shard through the internal world engine.

Uses scene_graph, procedural terrain, collision, navmesh, and lighting.
Evidence stays residual_hash → scene_graph_hash → render_hash.
"""
from __future__ import annotations

import hashlib
from typing import Any

from resileos.studio.world.canonical import scene_graph_hash
from resileos.ui.cascade_address import FIBONACCI_MARKS, WAIST
from resileos.visual.residual_render import render_world, residual_from_scene, sha3_canonical
from resileos.world.collision import resolve
from resileos.world.lighting import bake_lighting
from resileos.world.navmesh import find_path
from resileos.world.procedural import generate_terrain
from resileos.world.scene_graph import Node, SceneGraph

# Locked display caps: Fibonacci marks 8/13, waist 36. Ranking stays φ-only elsewhere.
LOCATION_CAP = int(FIBONACCI_MARKS[1])
PATH_CAP = int(FIBONACCI_MARKS[0])
NODE_CAP = int(WAIST)


def _seed_from(world_id: str) -> int:
    digest = hashlib.sha3_256(str(world_id).encode("utf-8")).hexdigest()
    return int(digest[:8], 16)


def _slug(text: str) -> str:
    cleaned = "".join(ch.lower() if ch.isalnum() else "_" for ch in str(text or "").strip())
    return cleaned.strip("_") or "node"


def location_ids(triples: list[tuple[str, str, str]] | list[list[str]]) -> list[str]:
    found: list[str] = []
    seen: set[str] = set()
    for item in triples:
        subject, relation, obj = (list(item) + ["", "", ""])[:3]
        for token, rel in ((subject, relation), (obj, relation)):
            name = str(token or "").strip()
            if not name or name in seen:
                continue
            if str(rel) in {"contains", "located_in", "connects", "guards", "holds"} or token is subject:
                seen.add(name)
                found.append(name)
            if len(found) >= LOCATION_CAP:
                return found
    return found[:LOCATION_CAP]


def compile_world_scene(
    *,
    world_id: str,
    triples: list[Any],
    title: str = "",
    genre: str = "collaborative_sandbox",
) -> dict[str, Any]:
    """Build a deterministic scene, paths, lighting bake, and evidence hashes."""
    rows = []
    for item in triples or []:
        if isinstance(item, dict):
            rows.append(
                (
                    str(item.get("subject") or ""),
                    str(item.get("relation") or ""),
                    str(item.get("object") or item.get("obj") or ""),
                )
            )
        else:
            values = list(item)
            while len(values) < 3:
                values.append("")
            rows.append((str(values[0]), str(values[1]), str(values[2])))

    seed = _seed_from(world_id)
    terrain = generate_terrain(seed=seed, size=36, resolution=8)
    locations = location_ids(rows) or ["plaza"]
    graph = SceneGraph(world_id=world_id)
    positions: dict[str, tuple[float, float, float]] = {}
    height_grid = terrain["positions"]
    stride = 9
    for index, loc in enumerate(locations[:NODE_CAP]):
        sample = height_grid[min(index * 3, len(height_grid) - 1)]
        x = 4.0 + (index % 5) * 6.0
        z = 4.0 + (index // 5) * 6.0
        y = float(sample[1])
        node = Node(
            node_id=f"loc:{_slug(loc)}",
            parent=None,
            transform=(x, y, z, 0.0, 0.0, 0.0, 1.0, 1.0, 1.0),
            mesh_ref=f"mesh:{_slug(loc)}",
            visibility="visible",
            collider="box",
        )
        graph.add(node)
        positions[loc] = (x, y, z)

    resolved = resolve(list(graph.nodes.values()), iterations=3)
    graph = SceneGraph(world_id=world_id, nodes=resolved)

    walk = [[True for _ in range(stride)] for _ in range(stride)]
    paths: list[dict[str, Any]] = []
    loc_nodes = [f"loc:{_slug(loc)}" for loc in locations]
    for index in range(min(len(loc_nodes) - 1, PATH_CAP)):
        start_id = loc_nodes[index]
        goal_id = loc_nodes[index + 1]
        start_node = graph.get(start_id)
        goal_node = graph.get(goal_id)
        if start_node is None or goal_node is None:
            continue
        start = (int(start_node.transform[0]) % stride, int(start_node.transform[2]) % stride)
        goal = (int(goal_node.transform[0]) % stride, int(goal_node.transform[2]) % stride)
        route = find_path(start, goal, walk)
        paths.append({"from": start_id, "to": goal_id, "steps": [list(step) for step in route]})

    lights = [
        {"position": (18.0, 22.0, 18.0), "intensity": 80.0, "color": (1.0, 0.92, 0.78)},
        {"position": (6.0, 10.0, 28.0), "intensity": 36.0, "color": (0.55, 0.7, 1.0)},
    ]
    lighting = bake_lighting(graph, lights, resolution=32)
    nodes = {}
    for node_id, node in graph.to_dict().items():
        packed = dict(node)
        packed["lighting_bake"] = list(lighting.get(node_id) or (0.4, 0.4, 0.45))
        packed["label"] = node_id.split(":", 1)[-1].replace("_", " ")
        nodes[node_id] = packed

    edges = []
    for path in paths:
        edges.append({"from": path["from"], "to": path["to"], "relation": "path"})
    for subject, relation, obj in rows:
        src = f"loc:{_slug(subject)}"
        dst = f"loc:{_slug(obj)}"
        if src in nodes and dst in nodes and src != dst:
            edges.append({"from": src, "to": dst, "relation": relation})

    scene = {
        "world_id": world_id,
        "title": title,
        "genre": genre,
        "nodes": nodes,
        "edges": edges,
        "lighting": {key: list(value) for key, value in lighting.items()},
        "terrain": {
            "seed": seed,
            "size": 36,
            "resolution": 8,
            "heights": [round(float(pos[1]), 4) for pos in terrain["positions"][:NODE_CAP]],
        },
        "paths": paths,
        "locations": locations,
        "meta": {},
    }
    residual = residual_from_scene(scene)
    residual_hash = sha3_canonical(residual)
    graph_hash = scene_graph_hash(scene)
    rendered = render_world(scene, "2d_articulated")
    scene["meta"] = {
        "residual_hash": residual_hash,
        "scene_graph_hash": graph_hash,
        "render_hash": rendered.get("render_hash") or "",
        "render_status": rendered.get("status"),
        "location_cap": LOCATION_CAP,
        "path_cap": PATH_CAP,
        "node_cap": NODE_CAP,
    }
    scene["render"] = {
        "status": rendered.get("status"),
        "tier": rendered.get("tier"),
        "residual_hash": rendered.get("residual_hash"),
        "render_hash": rendered.get("render_hash"),
        "missing": rendered.get("missing") or [],
    }
    return scene
