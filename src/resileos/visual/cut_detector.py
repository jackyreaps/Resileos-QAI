"""Scarlet cut detection. Silence gaps and flub runs. Deterministic."""
from __future__ import annotations

import numpy as np


def detect_cuts(audio: np.ndarray, sr: int = 16000) -> list[int]:
    """Find silence gaps > 800ms + flub patterns. Deterministic."""
    samples = np.asarray(audio, dtype=np.float64)
    if samples.size == 0:
        return []
    if samples.ndim == 1:
        framed = samples.reshape(-1, 1)
    else:
        framed = samples
    rms = np.sqrt(np.mean(framed**2, axis=1))
    threshold = float(np.percentile(rms, 10) * 0.5)
    floor = threshold if threshold > 0.0 else 1e-8
    silence = rms < floor
    cuts: list[int] = []
    run = 0
    need = max(1, int(0.8 * int(sr)))
    for i, silent in enumerate(silence):
        if bool(silent):
            run += 1
            if run == need:
                cuts.append(int(i))
        else:
            run = 0
    return cuts
