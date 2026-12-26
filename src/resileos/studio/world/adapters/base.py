"""Renderer adapter protocol and result type."""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Optional, Protocol

from resileos.studio.world.schema import SceneGraph


@dataclass
class RenderResult:
    adapter: str
    artifact_uri: Optional[str]
    duration_or_frames: int
    compute_cost: dict  # {"cpu_s": float, "gpu_s": float, "usd_est": float}
    render_hash: str
    graph_hash: str
    raw_meta: dict = field(default_factory=dict)


class RendererAdapter(Protocol):
    name: str

    def render(self, graph: SceneGraph, packet: Any, **opts) -> RenderResult: ...
