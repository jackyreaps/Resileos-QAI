"""Coarse pre-flight cost table. Tune from post-render reconciliation."""
from __future__ import annotations

from typing import Any, Optional

from resileos.studio.world.schema import SceneGraph

# Coarse pre-flight table. Tune from post-render reconciliation.
_TABLE = {
    "remotion": {"cpu_s_per_node": 0.10, "gpu_s_per_node": 0.0, "usd_per_gpu_s": 0.0},
    "three": {"cpu_s_per_node": 0.02, "gpu_s_per_node": 0.0, "usd_per_gpu_s": 0.0},
    "genie": {"usd_per_second": 0.10, "default_seconds": 60.0},
    # Placeholder until Omni 1.2 Flash pricing is pinned.
    "gemini_omni_upscale": {"usd_per_call": 0.0},
}


def estimate(graph: SceneGraph, adapter: str, opts: Optional[dict] = None) -> dict:
    opts = opts or {}
    if adapter == "genie":
        secs = float(opts.get("seconds", _TABLE["genie"]["default_seconds"]))
        return {"cost_usd": secs * _TABLE["genie"]["usd_per_second"], "seconds": secs}
    if adapter == "gemini_omni_upscale":
        return {"cost_usd": float(_TABLE["gemini_omni_upscale"]["usd_per_call"])}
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
