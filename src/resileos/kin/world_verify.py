"""Apollo-side render verification. The only place world evidence may be promoted.

``residual_hash`` is an explicit argument. ControlPacket has neither
``residual_hash`` nor ``meta``. Missing or empty hashes fail closed.
"""
from __future__ import annotations

from typing import Any, Optional

from resileos.studio.world.provenance import require_residual_hash
from resileos.studio.world.scene_builder import SceneBuilder


def _packet_get(packet: Any, name: str, default: Any = None) -> Any:
    if isinstance(packet, dict):
        return packet.get(name, default)
    return getattr(packet, name, default)


def verify_render(
    packet,
    graph,
    result,
    triple_source=None,
    residual_hash: Optional[str] = None,
    project=None,
    frame: int = 12,
    seed=None,
    environment=None,
) -> tuple[bool, list[str]]:
    """
    Two checks, both cheap:
      1. graph-level: re-derive and compare hash (catches builder nondeterminism)
      2. residual-level: every node's residual_hash still matches the caller-supplied hash
    """
    residual_hash = require_residual_hash(residual_hash)
    errors: list[str] = []

    if triple_source is not None or project is not None:
        rederived = SceneBuilder.build(
            packet,
            triple_source,
            residual_hash=residual_hash,
            project=project,
            frame=frame,
            seed=seed,
            environment=environment,
        )
        if rederived.meta["scene_graph_hash"] != graph.meta["scene_graph_hash"]:
            errors.append(
                f"graph hash drift: {graph.meta['scene_graph_hash'][:12]} != "
                f"{rederived.meta['scene_graph_hash'][:12]}"
            )

    for n in graph.nodes:
        node_hash = n.provenance.get("residual_hash")
        if node_hash and node_hash != residual_hash:
            errors.append(
                f"node {n.id} stale: provenance={node_hash[:12]} "
                f"current={residual_hash[:12]}"
            )

    ok = not errors
    evidence = _packet_get(packet, "evidence")
    if evidence:
        for ev in evidence:
            if ev.get("type") == "world_render" and ev.get("render_hash") == result.render_hash:
                if ok:
                    ev["verified"] = True
                    ev["verify_errors"] = []
                else:
                    ev["verify_errors"] = errors
    return ok, errors
