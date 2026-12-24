"""Hosted Genie 4 fallback. Graph in, prompt out. Never raw triples.

This module is not imported by the default render path or package inits.
Callers load it only on an explicit opt-in.
"""
from __future__ import annotations

import hashlib
from typing import Any

from resileos.studio.world.adapters.base import RenderResult
from resileos.studio.world.schema import SceneGraph

# --- Prompt synthesizer lives HERE, not upstream. Genie never sees raw triples. ---


def prompt_synthesizer(graph: SceneGraph) -> str:
    """
    Deterministic: same graph -> same prompt -> same prompt_hash.
    Consumes semantic render_hint only; no adapter-specific hacks.
    """
    parts = ["Interactive world visualization based on verified facts."]
    if graph.meta.get("cascade_address"):
        parts.append(f"Address: {graph.meta['cascade_address']}.")
    if graph.nodes:
        entities = ", ".join(
            sorted(n.label for n in graph.nodes if n.render_hint in ("entity", "city"))
        )
        parts.append(f"Entities: {entities}.")
    if graph.edges:
        rels = ", ".join(
            sorted(
                {
                    f"{e.relation}({e.src.split(':')[-1]}->{e.dst.split(':')[-1]})"
                    for e in graph.edges
                }
            )
        )
        parts.append(f"Relations: {rels}.")
    abstains = [n.label for n in graph.nodes if n.abstain]
    if abstains:
        parts.append(f"Mark uncertain: {', '.join(sorted(abstains))}.")
    return " ".join(parts)


class GenieAdapter:
    """
    Evidence-only. Fallback only. Graph in, prompt out, never raw triples.
    The actual API call is delegated to a callable passed at init so this file
    has no hard dependency on google-genai and stays offline-safe.
    """

    name = "genie"
    USD_PER_SECOND = 0.10

    def __init__(self, api_call, *, max_seconds: float = 120.0):
        """
        api_call: callable(prompt: str, reference_image: bytes | None, seconds: float) -> dict
                  returns {"session_id", "stream_url", "duration_seconds", "raw_meta"}
        Kept injectable so tests use a mock and offline runs never touch the network.
        """
        self._api_call = api_call
        self.max_seconds = max_seconds

    def render(self, graph: SceneGraph, packet: Any, **opts) -> RenderResult:
        prompt = prompt_synthesizer(graph)
        prompt_hash = hashlib.sha256(prompt.encode()).hexdigest()
        seconds = min(float(opts.get("seconds", 60.0)), self.max_seconds)
        ref = opts.get("reference_image")  # bytes or None

        resp = self._api_call(prompt=prompt, reference_image=ref, seconds=seconds)

        duration = float(resp["duration_seconds"])
        cost_usd = duration * self.USD_PER_SECOND
        session_id = resp["session_id"]
        return RenderResult(
            adapter=self.name,
            artifact_uri=resp.get("stream_url"),
            duration_or_frames=int(duration * 24),
            compute_cost={"cpu_s": 0.0, "gpu_s": 0.0, "usd_est": cost_usd},
            render_hash=hashlib.sha256(
                f"{graph.meta['scene_graph_hash']}:{prompt_hash}:{session_id}".encode()
            ).hexdigest(),
            graph_hash=graph.meta["scene_graph_hash"],
            raw_meta={
                "session_id": session_id,
                "prompt_hash": prompt_hash,
                "synthid_watermarked": True,
                "raw": resp.get("raw_meta", {}),
            },
        )
