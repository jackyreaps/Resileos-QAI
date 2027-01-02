"""Coarse pre-flight cost table. Tune from post-render reconciliation."""
from __future__ import annotations

from typing import Any, Optional

from resileos.studio.world.schema import SceneGraph

# Gemini Omni 1.2 Flash standalone upscale, Google list rates (USD / second).
# Duration is clamped to 3–15 seconds. The default call prices the 15s 720p→4K
# ceiling so the USD budget gate fires instead of treating the adapter as free.
OMNI_USD_PER_SECOND = {
    ("360p", "720p"): 0.034752,
    ("360p", "1080p"): 0.069504,
    ("720p", "1080p"): 0.034752,
    ("720p", "4k"): 0.139008,
}
OMNI_MIN_BILLED_SECONDS = 3.0
OMNI_MAX_CLIP_SECONDS = 15.0
OMNI_DEFAULT_USD_PER_CALL = round(OMNI_MAX_CLIP_SECONDS * OMNI_USD_PER_SECOND[("720p", "4k")], 6)

# Coarse pre-flight table. Tune from post-render reconciliation.
_TABLE = {
    "remotion": {"cpu_s_per_node": 0.10, "gpu_s_per_node": 0.0, "usd_per_gpu_s": 0.0},
    "three": {"cpu_s_per_node": 0.02, "gpu_s_per_node": 0.0, "usd_per_gpu_s": 0.0},
    "genie": {"usd_per_second": 0.10, "default_seconds": 60.0},
    "gemini_omni_upscale": {"usd_per_call": OMNI_DEFAULT_USD_PER_CALL},
}


def omni_upscale_cost_usd(
    *,
    seconds: float | None = None,
    source_resolution: str = "720p",
    target: str = "4k",
) -> float:
    duration = OMNI_MAX_CLIP_SECONDS if seconds is None else float(seconds)
    billed = min(OMNI_MAX_CLIP_SECONDS, max(OMNI_MIN_BILLED_SECONDS, duration))
    rate = OMNI_USD_PER_SECOND.get((str(source_resolution), str(target)))
    if rate is None:
        rate = OMNI_USD_PER_SECOND[("720p", "4k")]
    return round(billed * float(rate), 6)


def estimate(graph: SceneGraph, adapter: str, opts: Optional[dict] = None) -> dict:
    opts = opts or {}
    if adapter == "genie":
        secs = float(opts.get("seconds", _TABLE["genie"]["default_seconds"]))
        return {"cost_usd": secs * _TABLE["genie"]["usd_per_second"], "seconds": secs}
    if adapter == "gemini_omni_upscale":
        cost = omni_upscale_cost_usd(
            seconds=opts.get("seconds", opts.get("clip_seconds")),
            source_resolution=str(opts.get("source_resolution") or "720p"),
            target=str(opts.get("target") or "4k"),
        )
        return {"cost_usd": cost, "usd_per_call": float(_TABLE["gemini_omni_upscale"]["usd_per_call"])}
    row = _TABLE[adapter]
    n = len(graph.nodes)
    return {
        "cost_usd": n * row["gpu_s_per_node"] * row["usd_per_gpu_s"],
        "cpu_s": n * row["cpu_s_per_node"],
        "gpu_s": n * row["gpu_s_per_node"],
    }


def reconcile(packet: Any, result) -> None:
    """Write actual cost back to packet.generative_cost (no learn, no residual write)."""
    cost = dict(result.compute_cost)
    if isinstance(packet, dict):
        packet["generative_cost"] = cost
    else:
        packet.generative_cost = cost
