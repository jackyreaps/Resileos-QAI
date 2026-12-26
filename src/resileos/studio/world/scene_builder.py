"""Standalone fact → scene graph mapping.

PR 1 keeps this builder. It does not call ``level_core.world_at``.
That projection is PR 2, after the mapping questions are decided.
"""
from __future__ import annotations

from typing import Any, Iterable, Optional

from resileos.studio.world.canonical import scene_graph_hash
from resileos.studio.world.provenance import edge_id, make_provenance, node_id
from resileos.studio.world.schema import SCHEMA_VERSION, SceneEdge, SceneGraph, SceneNode

# Semantic render hints — adapters map these. No backend names here.
_NODE_HINT_BY_ROLE = {
    "entity": "entity",
    "city": "city",
    "label": "label",
    "camera_anchor": "camera_anchor",
}
_EDGE_HINT_BY_REL = {
    "capital_of": "spatial",
    "part_of": "spatial",
    "same_as": "overlay",
}


def _packet_get(packet: Any, name: str, default: Any = None) -> Any:
    if isinstance(packet, dict):
        return packet.get(name, default)
    return getattr(packet, name, default)


class SceneBuilder:
    """
    Pure fact -> scene graph mapping.
    Deterministic: same packet + triples + residual_hash => same graph => same hash.
    No I/O. No renderer imports. No side effects.
    """

    @staticmethod
    def build(
        packet: Any,
        triples: Iterable[dict],
        cascade_address: Optional[str] = None,
        direction: Optional[dict] = None,  # Constructive Head hook; None for now
        residual_hash: Optional[str] = None,
    ) -> SceneGraph:
        triples = list(triples)
        nodes: list[SceneNode] = []
        edges: list[SceneEdge] = []

        # Deterministic ordering: sort triples before iterating.
        triples_sorted = sorted(
            triples, key=lambda t: (t["subject"], t["predicate"], t["object"])
        )

        risk_class = _packet_get(packet, "risk_class")
        verified = bool(_packet_get(packet, "verified", False))
        abstain = risk_class != "allow" or not verified
        packet_confidence = _packet_get(packet, "confidence")
        # ControlPacket has no meta. Optional as_of lives on packet.state.
        state = _packet_get(packet, "state") or {}
        temporal = state.get("as_of") if isinstance(state, dict) else None

        for t in triples_sorted:
            subj = t["subject"]
            rel = t["predicate"]
            obj = t["object"]

            for role, name in (("entity", subj), ("entity", obj)):
                nid = node_id(role, name)
                if any(n.id == nid for n in nodes):
                    continue
                raw_conf = t.get("confidence", packet_confidence)
                confidence = float(raw_conf) if raw_conf is not None else 0.0
                nodes.append(
                    SceneNode(
                        id=nid,
                        label=name,
                        render_hint=_NODE_HINT_BY_ROLE.get(role, "entity"),
                        confidence=confidence,
                        abstain=abstain,
                        temporal=t.get("as_of", temporal),
                        provenance=make_provenance(packet, t, residual_hash),
                        transform={"x": 0.0, "y": 0.0, "z": 0.0, "rotation": 0.0},
                    )
                )

            eid = edge_id(subj, rel, obj)
            edges.append(
                SceneEdge(
                    id=eid,
                    src=node_id("entity", subj),
                    dst=node_id("entity", obj),
                    relation=rel,
                    render_hint=_EDGE_HINT_BY_REL.get(rel, "overlay"),
                    provenance=make_provenance(packet, t, residual_hash),
                )
            )

        residual_hashes = sorted(
            {n.provenance["residual_hash"] for n in nodes if n.provenance.get("residual_hash")}
        )
        graph = SceneGraph(
            schema_version=SCHEMA_VERSION,
            meta={
                "packet_id": _packet_get(packet, "id"),
                "risk_class": risk_class,
                "verified": verified,
                "cascade_address": cascade_address,
                "residual_hashes": residual_hashes,
                "direction": direction,
            },
            nodes=sorted(nodes, key=lambda n: n.id),
            edges=sorted(edges, key=lambda e: e.id),
        )
        graph.meta["scene_graph_hash"] = scene_graph_hash(graph)
        return graph
