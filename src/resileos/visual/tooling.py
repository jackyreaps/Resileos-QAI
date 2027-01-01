"""Optional native media tools. Missing binaries stay labeled fallbacks."""
from __future__ import annotations

import importlib.util
import os
import shutil
from typing import Any


def _which(name: str) -> str | None:
    found = shutil.which(name)
    return str(found) if found else None


def ffmpeg_bin() -> str | None:
    override = str(os.environ.get("RESILEOS_FFMPEG") or "").strip()
    if override:
        return override if os.path.isfile(override) or _which(override) else None
    return _which("ffmpeg")


def manim_available() -> bool:
    try:
        return importlib.util.find_spec("manim") is not None
    except Exception:
        return False


def remotion_available() -> bool:
    if str(os.environ.get("RESILEOS_REMOTION") or "").strip().lower() in {"0", "off", "false"}:
        return False
    return _which("npx") is not None and _which("remotion") is not None


def gpu_available() -> bool:
    flag = str(os.environ.get("RESILEOS_GPU") or "").strip().lower()
    if flag in {"0", "off", "false", "cpu"}:
        return False
    if flag in {"1", "on", "true", "cuda"}:
        return True
    try:
        import torch

        return bool(torch.cuda.is_available())
    except Exception:
        return False


def capabilities() -> dict[str, Any]:
    ffmpeg = ffmpeg_bin()
    gpu = gpu_available()
    manim = manim_available()
    remotion = remotion_available()
    return {
        "ffmpeg": {
            "available": bool(ffmpeg),
            "path": ffmpeg or "",
            "fallback": "stdlib WAV mix + PNG/GIF sequence",
            "label": "FFmpeg ready" if ffmpeg else "FFmpeg missing — CPU compose fallback",
        },
        "manim": {
            "available": manim,
            "fallback": "CPU proof storyboard",
            "label": "Manim ready" if manim else "Manim missing — CPU proof storyboard",
        },
        "remotion": {
            "available": remotion,
            "fallback": "composition spec JSON only",
            "label": "Remotion ready" if remotion else "Remotion missing — spec-only fallback",
        },
        "gpu": {
            "available": gpu,
            "fallback": "NeuralPainter CPU",
            "label": "GPU worker ready" if gpu else "GPU missing — NeuralPainter CPU fallback",
        },
        "cpu_host": True,
    }
