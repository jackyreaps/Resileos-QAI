"""Default renderer: graph → Remotion composition spec. Offline."""
from __future__ import annotations

import hashlib
from typing import Any

from resileos.studio.world.adapters.base import RenderResult
from resileos.studio.world.canonical import canonical_json
from resileos.studio.world.schema import SceneGraph


class RemotionAdapter:
    """
    Default path: graph -> Remotion composition spec.
    Actual <Composition> rendering happens in the existing Studio renderer;
    this adapter only emits the spec + deterministic ids so evidence chains line up.
    """

    name = "remotion"

    def __init__(self, fps: int = 24, seconds: float = 6.0):
        self.fps = fps
        self.seconds = seconds

    def _composition_spec(self, graph: SceneGraph) -> dict:
        return {
            "id": f"world-{graph.meta['scene_graph_hash'][:12]}",
            "fps": self.fps,
            "durationInFrames": int(self.fps * self.seconds),
            "scenes": [
                {
                    "nodeId": n.id,
                    "label": n.label,
                    "hint": n.render_hint,
                    "abstain": n.abstain,
                    "confidence": n.confidence,
                    "temporal": n.temporal,
                    "transform": n.transform,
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
        spec = self._composition_spec(graph)
        spec_hash = hashlib.sha256(canonical_json(spec).encode("utf-8")).hexdigest()
        frames = spec["durationInFrames"]
        compute_cost = {"cpu_s": frames * 0.05, "gpu_s": 0.0, "usd_est": 0.0}
        return RenderResult(
            adapter=self.name,
            artifact_uri=f"studio://composition/{spec['id']}",
            duration_or_frames=frames,
            compute_cost=compute_cost,
            render_hash=spec_hash,
            graph_hash=graph.meta["scene_graph_hash"],
            raw_meta={"spec": spec},
        )
