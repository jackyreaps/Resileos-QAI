"""Scene graph schema. Render hints are semantic; no backend names."""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional

SCHEMA_VERSION = "1.0.0"

# Semantic render hints only — adapters map these. No backend names.
NODE_HINTS = ("entity", "city", "label", "camera_anchor")
EDGE_HINTS = ("spatial", "overlay")


@dataclass
class SceneNode:
    id: str
    label: str
    render_hint: str  # one of NODE_HINTS
    confidence: float
    abstain: bool
    temporal: Optional[str]
    provenance: dict  # {"residual_hash", "triple", "packet_id"}
    transform: dict = field(
        default_factory=lambda: {"x": 0.0, "y": 0.0, "z": 0.0, "rotation": 0.0}
    )

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "label": self.label,
            "render_hint": self.render_hint,
            "confidence": self.confidence,
            "abstain": self.abstain,
            "temporal": self.temporal,
            "provenance": self.provenance,
            "transform": self.transform,
        }


@dataclass
class SceneEdge:
    id: str
    src: str
    dst: str
    relation: str
    render_hint: str  # one of EDGE_HINTS
    provenance: dict

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "src": self.src,
            "dst": self.dst,
            "relation": self.relation,
            "render_hint": self.render_hint,
            "provenance": self.provenance,
        }


@dataclass
class SceneGraph:
    schema_version: str
    meta: dict
    nodes: list[SceneNode]
    edges: list[SceneEdge]

    def to_dict(self) -> dict:
        return {
            "schema_version": self.schema_version,
            "meta": self.meta,
            "nodes": [n.to_dict() for n in self.nodes],
            "edges": [e.to_dict() for e in self.edges],
        }

    @classmethod
    def from_dict(cls, d: dict) -> "SceneGraph":
        nodes = [SceneNode(**n) for n in d["nodes"]]
        edges = [SceneEdge(**e) for e in d["edges"]]
        return cls(
            schema_version=d["schema_version"],
            meta=d["meta"],
            nodes=nodes,
            edges=edges,
        )
