"""Local interactive preview: graph → scene JSON. Not a fallback backend."""
from __future__ import annotations

import hashlib
from typing import Any

from resileos.studio.world.adapters.base import RenderResult
from resileos.studio.world.canonical import canonical_json
from resileos.studio.world.schema import SceneGraph


class ThreeAdapter:
    """Graph -> R3F-compatible scene JSON. Interactive preview path."""

    name = "three"

    def _scene(self, graph: SceneGraph) -> dict:
        return {
            "nodes": [
                {
                    "id": n.id,
                    "label": n.label,
                    "hint": n.render_hint,
                    "position": [
                        n.transform.get("x", 0.0),
                        n.transform.get("y", 0.0),
                        n.transform.get("z", 0.0),
                    ],
                    "rotation": n.transform.get("rotation", 0.0),
                    "opacity": 0.4 if n.abstain else 1.0,
                    "color": "#888888" if n.abstain else None,
                    "meta": {"confidence": n.confidence, "temporal": n.temporal},
                }
                for n in graph.nodes
            ],
            "edges": [
                {"id": e.id, "src": e.src, "dst": e.dst, "hint": e.render_hint}
                for e in graph.edges
            ],
            "meta": graph.meta,
        }

    def render(self, graph: SceneGraph, packet: Any, **opts) -> RenderResult:
        scene = self._scene(graph)
        blob = canonical_json(scene).encode("utf-8")
        return RenderResult(
            adapter=self.name,
            artifact_uri=None,  # interactive; consumed client-side
            duration_or_frames=0,
            compute_cost={"cpu_s": 0.0, "gpu_s": 0.0, "usd_est": 0.0},
            render_hash=hashlib.sha256(blob).hexdigest(),
            graph_hash=graph.meta["scene_graph_hash"],
            raw_meta={"scene": scene},
        )
