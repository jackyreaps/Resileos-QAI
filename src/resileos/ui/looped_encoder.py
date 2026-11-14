"""Looped residual encoder (Dory-style depth without new weights).

A shared residual block is applied k times. Before each pass the
original input state is added back and the sum is L2-normalized so
the original token/frame representation stays in view. Depth scales
with k; parameter count does not.

This is the encoding-layer counterpart to Kin recursive cycles.
It does not learn. It does not write a scar. It only deepens the
pass over an existing residual state.
"""
from __future__ import annotations

from typing import Any, Callable

import numpy as np


def _as_vector(x: Any) -> np.ndarray:
    a = np.asarray(x, dtype=np.float64).ravel()
    if a.size == 0:
        raise ValueError("empty state")
    return a


def l2_normalize(x: np.ndarray, eps: float = 1e-12) -> np.ndarray:
    n = float(np.linalg.norm(x))
    if n < eps:
        return x.copy()
    return x / n


def residual_block(state: np.ndarray, factors: np.ndarray | None = None) -> np.ndarray:
    """One shared residual step.

    If factors are supplied (bipolar residual factors from the codec),
    project through them and back. Otherwise apply a fixed bipolar
    mix that reuses the same weights every loop.
    """
    s = _as_vector(state)
    if factors is None:
        # fixed shared mix: sign pattern from index, no new params
        f = np.where((np.arange(s.size) % 2) == 0, 1.0, -1.0)
    else:
        f = _as_vector(factors)
        if f.size != s.size:
            # tile or crop to match
            reps = int(np.ceil(s.size / f.size))
            f = np.tile(f, reps)[: s.size]
    # project, residual add, keep scale
    proj = f * np.dot(s, f) / (float(np.dot(f, f)) + 1e-12)
    return s + proj


def looped_pass(
    x: Any,
    *,
    k: int = 2,
    factors: np.ndarray | None = None,
    block_fn: Callable[[np.ndarray, np.ndarray | None], np.ndarray] | None = None,
) -> dict[str, Any]:
    """Run the shared residual block k times with residual re-injection.

    Before every pass: state = L2(state + x). Then state = block(state).
    k is clamped to [1, 4] to match the practical range in the reference.
    """
    k = max(1, min(int(k), 4))
    x0 = _as_vector(x)
    state = x0.copy()
    block = block_fn or residual_block
    for _ in range(k):
        state = l2_normalize(state + x0)
        state = block(state, factors)
    return {
        "state": state,
        "k": k,
        "dim": int(state.size),
        "norm": float(np.linalg.norm(state)),
        "note": "looped residual; shared block; no new weights",
    }


def embed_looped(
    arr: np.ndarray,
    *,
    k: int = 2,
    belt: int = 0,
    frame: int = 0,
    scale: str | None = None,
) -> dict[str, Any]:
    """Frame embed deepened by looped residual passes.

    Uses the same address surface as residual_embed.embed_frame, then
    runs looped_pass on a compact feature vector so depth can rise
    without growing the scar or the factor bank.
    """
    from resileos.ui.residual_embed import embed_frame

    base = embed_frame(arr, belt=belt, frame=frame, scale=scale)
    # compact feature from the base embed scalars
    feat = np.array(
        [
            float(base.get("mean_luma", 0.0)),
            float(base.get("edge_density", 0.0)),
            float(base.get("debt", 1.0)),
            float(base.get("belt", 0)),
            float(base.get("frame", 0)),
        ],
        dtype=np.float64,
    )
    looped = looped_pass(feat, k=k)
    out = dict(base)
    out["looped"] = {
        "k": looped["k"],
        "norm": looped["norm"],
        "state": looped["state"].tolist(),
    }
    out["note"] = "looped residual embed; shared block; no new weights"
    return out
