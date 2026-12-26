"""Fact and Atlas projection → scene graph mapping.

PR 2 projects ``level_core.world_at`` nodes and derives edges from
``environment()``'s ``scene_graph`` overlay tree. External triples are an
optional overlay on that projection. The PR 1 triples-only path stays
available so existing callers keep working.

Confidence is the flat ``ControlPacket.confidence`` scalar for v1.
``residual_hash`` is required and fail-closed.
"""
from __future__ import annotations

from typing import Any, Iterable, Optional

from resileos.studio.world.atlas import (
    atlas_node_key,
    kind_render_hint,
    load_atlas_projection,
    overlay_edges_from_scene_graph,
    overlay_nodes_from_scene_graph,
)
from resileos.studio.world.canonical import scene_graph_hash
from resileos.studio.world.provenance import (
    edge_id,
    make_provenance,
    node_id,
    require_residual_hash,
)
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

# v1 uses one packet-level confidence. Later per-node min-aggregation can
# feed ``node_scores`` without changing SceneNode.confidence.
CONFIDENCE_ABSTAIN_THRESHOLD = 0.5
CONFIDENCE_MODE_FLAT = "packet_flat"


def _packet_get(packet: Any, name: str, default: Any = None) -> Any:
    if isinstance(packet, dict):
        return packet.get(name, default)
    return getattr(packet, name, default)


def _safe_confidence(raw: Any) -> Optional[float]:
    if raw is None:
        return None
    try:
        return float(raw)
    except (TypeError, ValueError):
        return None


def node_confidence(
    packet: Any,
    node_scores: Optional[Iterable[Any]] = None,
) -> float:
    """Return the node confidence written onto the graph.

    v1 ignores ``node_scores`` and uses the flat packet scalar. Passing
    scores later takes the min across the packet and those scores, so
    the SceneNode.confidence float contract stays intact.
    """
    packet_conf = _safe_confidence(_packet_get(packet, "confidence"))
    if node_scores is None:
        return 0.0 if packet_conf is None else packet_conf
    scores = []
    if packet_conf is not None:
        scores.append(packet_conf)
    for raw in node_scores:
        value = _safe_confidence(raw)
        if value is not None:
            scores.append(value)
    return min(scores) if scores else 0.0


def packet_abstain(packet: Any, confidence: Optional[float] = None) -> bool:
    """Abstain when the packet is not an allowed verified fact, or when
    confidence is missing or below the v1 threshold."""
    if _packet_get(packet, "risk_class") != "allow" or not bool(
        _packet_get(packet, "verified", False)
    ):
        return True
    raw = confidence if confidence is not None else _packet_get(packet, "confidence")
    value = _safe_confidence(raw)
    if value is None:
        return True
    return value < CONFIDENCE_ABSTAIN_THRESHOLD


def _zero_transform() -> dict:
    return {"x": 0.0, "y": 0.0, "z": 0.0, "rotation": 0.0}


def _temporal(packet: Any) -> Optional[str]:
    state = _packet_get(packet, "state") or {}
    return state.get("as_of") if isinstance(state, dict) else None


def _append_node(
    nodes: list[SceneNode],
    *,
    nid: str,
    label: str,
    render_hint: str,
    confidence: float,
    abstain: bool,
    temporal: Optional[str],
    provenance: dict,
) -> None:
    if any(n.id == nid for n in nodes):
        return
    nodes.append(
        SceneNode(
            id=nid,
            label=label,
            render_hint=render_hint,
            confidence=confidence,
            abstain=abstain,
            temporal=temporal,
            provenance=provenance,
            transform=_zero_transform(),
        )
    )


def _build_from_triples(
    packet: Any,
    triples: list[dict],
    residual_hash: str,
    confidence: float,
    abstain: bool,
    temporal: Optional[str],
) -> tuple[list[SceneNode], list[SceneEdge]]:
    nodes: list[SceneNode] = []
    edges: list[SceneEdge] = []
    triples_sorted = sorted(
        triples, key=lambda t: (t["subject"], t["predicate"], t["object"])
    )
    for t in triples_sorted:
        subj = t["subject"]
        rel = t["predicate"]
        obj = t["object"]
        provenance = make_provenance(packet, t, residual_hash)
        for role, name in (("entity", subj), ("entity", obj)):
            _append_node(
                nodes,
                nid=node_id(role, name),
                label=name,
                render_hint=_NODE_HINT_BY_ROLE.get(role, "entity"),
                confidence=confidence,
                abstain=abstain,
                temporal=t.get("as_of", temporal),
                provenance=provenance,
            )
        edges.append(
            SceneEdge(
                id=edge_id(subj, rel, obj),
                src=node_id("entity", subj),
                dst=node_id("entity", obj),
                relation=rel,
                render_hint=_EDGE_HINT_BY_REL.get(rel, "overlay"),
                provenance=provenance,
            )
        )
    return nodes, edges


def _label_index(nodes: list[SceneNode]) -> dict[str, SceneNode]:
    index: dict[str, SceneNode] = {}
    for node in nodes:
        index.setdefault(node.label, node)
        index.setdefault(node.id, node)
    return index


def _overlay_triples(
    packet: Any,
    triples: list[dict],
    nodes: list[SceneNode],
    edges: list[SceneEdge],
    residual_hash: str,
    confidence: float,
    abstain: bool,
    temporal: Optional[str],
) -> None:
    """Optional external triples sit on top of the Atlas projection."""
    existing_edges = {e.id for e in edges}
    labels = _label_index(nodes)
    triples_sorted = sorted(
        triples, key=lambda t: (t["subject"], t["predicate"], t["object"])
    )
    for t in triples_sorted:
        subj = t["subject"]
        rel = t["predicate"]
        obj = t["object"]
        provenance = make_provenance(
            packet,
            t,
            residual_hash,
            source={"overlay": "triples"},
        )
        endpoints = []
        for name in (subj, obj):
            found = labels.get(name)
            if found is None:
                nid = node_id("entity", name)
                _append_node(
                    nodes,
                    nid=nid,
                    label=name,
                    render_hint="entity",
                    confidence=confidence,
                    abstain=abstain,
                    temporal=t.get("as_of", temporal),
                    provenance=provenance,
                )
                found = next(n for n in nodes if n.id == nid)
                labels[name] = found
                labels[nid] = found
            endpoints.append(found)
        eid = edge_id(subj, rel, obj)
        if eid in existing_edges:
            continue
        existing_edges.add(eid)
        edges.append(
            SceneEdge(
                id=eid,
                src=endpoints[0].id,
                dst=endpoints[1].id,
                relation=rel,
                render_hint=_EDGE_HINT_BY_REL.get(rel, "overlay"),
                provenance=provenance,
            )
        )


def _build_from_atlas(
    packet: Any,
    project: dict[str, Any],
    residual_hash: str,
    confidence: float,
    abstain: bool,
    temporal: Optional[str],
    *,
    frame: int,
    seed: Any,
    environment: Optional[dict[str, Any]],
) -> tuple[list[SceneNode], list[SceneEdge], dict[str, Any]]:
    projection = load_atlas_projection(
        project, frame, seed=seed, environment=environment
    )
    world_nodes = list(projection["world"].get("nodes") or [])
    scene_graph = projection["scene_graph"]
    atlas_nodes = world_nodes + overlay_nodes_from_scene_graph(scene_graph, world_nodes)

    nodes: list[SceneNode] = []
    key_to_id: dict[tuple[str, str], str] = {}
    for raw in atlas_nodes:
        kind = str(raw.get("kind") or "entity")
        ident = raw.get("id")
        name = raw.get("name")
        label = str(name if name not in (None, "") else ident or "unnamed")
        key = str(ident if ident not in (None, "") else label)
        nid = atlas_node_key(kind, ident, name)
        key_to_id[(kind, key)] = nid
        key_to_id[("name", label)] = nid
        source = {
            "projection": "atlas",
            "kind": kind,
            "world_id": ident,
            "depth": raw.get("depth"),
            "overlay_path": raw.get("overlay_path"),
        }
        # Address stays ranking metadata. Transform is never scaled by it.
        if raw.get("address") is not None:
            source["address"] = raw.get("address")
        _append_node(
            nodes,
            nid=nid,
            label=label,
            render_hint=kind_render_hint(kind),
            confidence=confidence,
            abstain=abstain,
            temporal=temporal,
            provenance=make_provenance(
                packet, None, residual_hash, source=source
            ),
        )

    edges: list[SceneEdge] = []
    for raw_edge in overlay_edges_from_scene_graph(scene_graph, atlas_nodes):
        src = key_to_id.get((raw_edge["src_kind"], raw_edge["src_key"])) or key_to_id.get(
            ("name", raw_edge["src_key"])
        )
        dst = key_to_id.get((raw_edge["dst_kind"], raw_edge["dst_key"])) or key_to_id.get(
            ("name", raw_edge["dst_key"])
        )
        if not src or not dst:
            continue
        edges.append(
            SceneEdge(
                id=raw_edge["id"],
                src=src,
                dst=dst,
                relation=raw_edge["relation"],
                render_hint=raw_edge["render_hint"],
                provenance=make_provenance(
                    packet,
                    None,
                    residual_hash,
                    source={
                        "projection": "atlas",
                        "overlay_path": raw_edge.get("overlay_path"),
                        "parent_path": raw_edge.get("parent_path"),
                    },
                ),
            )
        )
    meta_extra = {
        "projection": "atlas",
        "project_id": project.get("id"),
        "frame": frame,
        "world_depth": projection.get("depth"),
        "overlay": "scene_graph",
    }
    return nodes, edges, meta_extra


class SceneBuilder:
    """
    Pure fact / Atlas projection -> scene graph mapping.
    Deterministic: same packet + project/triples + residual_hash => same graph => same hash.
    No I/O. No renderer imports. No side effects.
    """

    @staticmethod
    def build(
        packet: Any,
        triples: Optional[Iterable[dict]] = None,
        cascade_address: Optional[str] = None,
        direction: Optional[dict] = None,  # Constructive Head hook; None for now
        residual_hash: Optional[str] = None,
        *,
        project: Optional[dict[str, Any]] = None,
        frame: int = 12,
        seed: Any = None,
        environment: Optional[dict[str, Any]] = None,
        node_scores: Optional[Iterable[Any]] = None,
    ) -> SceneGraph:
        residual_hash = require_residual_hash(residual_hash)
        triple_list = list(triples or [])
        if project is None and not triple_list:
            raise ValueError(
                "SceneBuilder.build requires a project projection or triples"
            )

        risk_class = _packet_get(packet, "risk_class")
        verified = bool(_packet_get(packet, "verified", False))
        packet_confidence = _safe_confidence(_packet_get(packet, "confidence"))
        # v1: flat packet confidence. node_scores is the later min-aggregation hook.
        confidence = node_confidence(packet, node_scores)
        abstain = packet_abstain(
            packet,
            None if packet_confidence is None and node_scores is None else confidence,
        )
        temporal = _temporal(packet)

        meta_extra: dict[str, Any] = {
            "confidence_mode": CONFIDENCE_MODE_FLAT,
            "confidence_threshold": CONFIDENCE_ABSTAIN_THRESHOLD,
        }
        if project is not None:
            nodes, edges, atlas_meta = _build_from_atlas(
                packet,
                project,
                residual_hash,
                confidence,
                abstain,
                temporal,
                frame=frame,
                seed=seed,
                environment=environment,
            )
            meta_extra.update(atlas_meta)
            if triple_list:
                _overlay_triples(
                    packet,
                    triple_list,
                    nodes,
                    edges,
                    residual_hash,
                    confidence,
                    abstain,
                    temporal,
                )
                meta_extra["triples_overlay"] = True
        else:
            nodes, edges = _build_from_triples(
                packet,
                triple_list,
                residual_hash,
                confidence,
                abstain,
                temporal,
            )
            meta_extra["projection"] = "triples"

        residual_hashes = sorted(
            {
                n.provenance["residual_hash"]
                for n in nodes
                if n.provenance.get("residual_hash")
            }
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
                **meta_extra,
            },
            nodes=sorted(nodes, key=lambda n: n.id),
            edges=sorted(edges, key=lambda e: e.id),
        )
        graph.meta["scene_graph_hash"] = scene_graph_hash(graph)
        return graph
