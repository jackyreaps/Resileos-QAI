"""residual_hash → scene_graph_hash → render_hash evidence chain."""
from __future__ import annotations

import hashlib
from typing import Any

from resileos.studio.world.canonical import canonical_json
from resileos.studio.world.provenance import require_residual_hash


def scene_hash_from_brief(brief: dict[str, Any], residual_hash: str) -> str:
    body = {
        "residual_hash": residual_hash,
        "scenes": brief.get("scenes") or [],
        "character_anchor": brief.get("character_anchor") or "",
        "world": brief.get("world") or {},
    }
    return hashlib.sha256(canonical_json(body).encode("utf-8")).hexdigest()


def render_hash_from_frames(scene_graph_hash: str, frames: list[bytes], mix_digest: str) -> str:
    digest = hashlib.sha256()
    digest.update(str(scene_graph_hash).encode("utf-8"))
    digest.update(str(mix_digest).encode("utf-8"))
    for frame in frames:
        digest.update(frame)
    return digest.hexdigest()


def seal_chain(
    *,
    residual_hash: str,
    scene_graph_hash: str,
    render_hash: str,
) -> dict[str, str]:
    residual = require_residual_hash(residual_hash)
    graph = str(scene_graph_hash or "").strip()
    rendered = str(render_hash or "").strip()
    if len(graph) != 64 or len(rendered) != 64:
        raise ValueError("scene_graph_hash and render_hash must be sha256 hex")
    link = hashlib.sha256(f"{residual}:{graph}:{rendered}".encode("utf-8")).hexdigest()
    return {
        "residual_hash": residual,
        "scene_graph_hash": graph,
        "render_hash": rendered,
        "chain_hash": link,
    }
