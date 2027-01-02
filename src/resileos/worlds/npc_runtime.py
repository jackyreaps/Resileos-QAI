"""NPC Soul movement using the internal navmesh and collision resolver.

Browser worlds may also load Rapier and recast-navigation. This module is
the deterministic CPU authority that records paths into the world session.
"""
from __future__ import annotations

from typing import Any

from resileos.world.collision import resolve
from resileos.world.navmesh import find_path
from resileos.world.scene_graph import Node, SceneGraph


def _grid(size: int = 9) -> list[list[bool]]:
    return [[True for _ in range(size)] for _ in range(size)]


def step_npc(
    scene: dict[str, Any],
    *,
    npc_id: str,
    goal_node: str,
) -> dict[str, Any]:
    nodes = scene.get("nodes") or {}
    start = nodes.get(npc_id) or next(iter(nodes.values()), None)
    goal = nodes.get(goal_node)
    if not isinstance(start, dict) or not isinstance(goal, dict):
        return {
            "status": "ABSTAINED",
            "reason": "missing_nodes",
            "path": [],
            "runtime": runtime_labels(),
        }
    start_cell = (int(float(start.get("transform", [0])[0])) % 9, int(float((start.get("transform") or [0, 0, 0])[2])) % 9)
    goal_tf = goal.get("transform") or [0, 0, 0]
    goal_cell = (int(float(goal_tf[0])) % 9, int(float(goal_tf[2] if len(goal_tf) > 2 else 0)) % 9)
    path = find_path(start_cell, goal_cell, _grid())
    graph_nodes = []
    for node_id, raw in nodes.items():
        if not isinstance(raw, dict):
            continue
        graph_nodes.append(
            Node(
                node_id=str(raw.get("node_id") or node_id),
                parent=raw.get("parent"),
                transform=tuple(raw.get("transform") or (0, 0, 0, 0, 0, 0, 1, 1, 1)),
                mesh_ref=str(raw.get("mesh_ref") or "mesh:npc"),
                visibility=str(raw.get("visibility") or "visible"),
                collider=str(raw.get("collider") or "box"),
            )
        )
    resolved = resolve(graph_nodes, iterations=2)
    return {
        "status": "OK",
        "npc_id": npc_id,
        "goal_node": goal_node,
        "path": [list(step) for step in path],
        "resolved_count": len(resolved),
        "runtime": runtime_labels(),
        "scene_nodes": SceneGraph(nodes=resolved).to_dict(),
    }


def runtime_labels() -> dict[str, str]:
    return {
        "physics_authority": "internal_collision_cpu",
        "nav_authority": "internal_navmesh_cpu",
        "browser_physics": "Rapier when the world viewport loads",
        "browser_nav": "recast-navigation when the world viewport loads",
        "particles": "three.quarks when the world viewport loads",
        "audio": "Tone.js biome ambience when the world viewport loads",
    }
