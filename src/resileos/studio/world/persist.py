"""Reloadable world artifacts. Still evidence, never a fact."""
from __future__ import annotations

import json

from resileos.studio.world.canonical import canonical_json


def save_artifact(graph, result, *, store_path: str):
    """
    Write a reloadable world artifact: graph JSON + render metadata + hashes.
    Use as a Hades lesson payload; still never a fact.
    """
    payload = {
        "scene_graph": graph.to_dict()
        if hasattr(graph, "to_dict")
        else json.loads(canonical_json(graph)),
        "render": {
            "adapter": result.adapter,
            "artifact_uri": result.artifact_uri,
            "render_hash": result.render_hash,
            "graph_hash": result.graph_hash,
            "compute_cost": result.compute_cost,
        },
        "residual_hashes": graph.meta.get("residual_hashes", []),
    }
    with open(store_path, "w", encoding="utf-8") as f:
        json.dump(payload, f, sort_keys=True, indent=2)
    return store_path


def load_artifact(store_path: str) -> dict:
    with open(store_path, encoding="utf-8") as f:
        return json.load(f)
