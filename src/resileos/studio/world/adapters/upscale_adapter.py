"""Gemini Omni 1.2 Flash upscale fallback. Off the default render path.

This module is not imported by package inits or world_engine. Callers
load it only on an explicit opt-in.
"""
from __future__ import annotations

import hashlib
from typing import Any

from resileos.studio.world.adapters.base import RenderResult
from resileos.studio.world.schema import SceneGraph

# Gemini Omni 1.2 Flash — offline video upscaling.
OMNI_MODEL = "models/gemini-omni-1.2-flash"
OMNI_API_VERSION = "v1beta"
OMNI_MAX_CLIP_SECONDS = 15.0


class UpscaleAdapter:
    """
    Second-stage adapter: consume a captured Genie clip (≤15s) and upscale
    via Gemini Omni 1.2 Flash with task="upscale".

    Separate adapter on purpose:
      - Different pricing model (per-call, not $/s stream)
      - Different failure modes (clip too long, source resolution too low)
      - Its own render_hash in the evidence chain
    """

    name = "gemini_omni_upscale"
    USD_PER_CALL_ESTIMATE = 2.08512  # 15s × $0.139008/s, 720p→4K Google list ceiling

    def __init__(self, sdk):
        """
        sdk: object exposing `generate(model=..., api_version=..., ...)` —
        the Gemini Omni 1.2 Flash call shape for task="upscale".
        """
        self.sdk = sdk

    def render(self, graph: SceneGraph, packet: Any, **opts) -> RenderResult:
        clip = opts.get("clip")  # bytes, required
        clip_seconds = float(opts.get("clip_seconds", 0.0))
        source_resolution = opts.get("source_resolution", "720p")
        target = opts.get("target", "4k")

        if clip is None:
            raise ValueError("UpscaleAdapter requires opts['clip'] (bytes)")
        if clip_seconds > OMNI_MAX_CLIP_SECONDS:
            raise ValueError(
                f"clip {clip_seconds:.1f}s exceeds Omni upscale limit "
                f"({OMNI_MAX_CLIP_SECONDS}s) — trim to the coherent window first"
            )
        if source_resolution not in ("360p", "720p"):
            raise ValueError(f"unsupported source_resolution={source_resolution!r}")
        if target not in ("720p", "1080p", "4k"):
            raise ValueError(f"unsupported target={target!r}")
        if source_resolution == "360p" and target == "4k":
            # Omni supports 360p→720p/1080p, 720p→1080p/4k; 360p→4k is not a valid path.
            raise ValueError("360p→4k not supported by Omni 1.2 Flash")

        from resileos.studio.world.budget import omni_upscale_cost_usd

        usd_est = omni_upscale_cost_usd(
            seconds=clip_seconds,
            source_resolution=str(source_resolution),
            target=str(target),
        )
        resp = self.sdk.generate(
            model=OMNI_MODEL,
            api_version=OMNI_API_VERSION,
            input={"clip": clip, "task": "upscale", "target_resolution": target},
        )
        upscaled = resp["clip"]
        render_hash = hashlib.sha256(
            f"{graph.meta['scene_graph_hash']}:upscale:{target}:{hashlib.sha256(upscaled).hexdigest()}".encode()
        ).hexdigest()

        return RenderResult(
            adapter=self.name,
            artifact_uri=f"studio://upscaled/{render_hash[:16]}",
            duration_or_frames=int(clip_seconds * 24),
            compute_cost={
                "cpu_s": 0.0,
                "gpu_s": 0.0,
                "usd_est": usd_est,
            },
            render_hash=render_hash,
            graph_hash=graph.meta["scene_graph_hash"],
            raw_meta={
                "source_resolution": source_resolution,
                "target": target,
                "omni_model": OMNI_MODEL,
                "upstream_genie_session_id": opts.get("upstream_session_id"),
                "clip_hash": hashlib.sha256(clip).hexdigest(),
            },
        )
