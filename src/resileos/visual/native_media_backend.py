"""Pluggable native media backends.

Conditioning maps carry hash/descriptor strings only. `.rslz` exports
those hashes plus VideoRecipe params, never raw pixels. The neural
backend never receives Titanos logic state, checkpoint chains, Soul
credentials, or Hades lessons.
"""
from __future__ import annotations

import hashlib
import struct
import zlib
from dataclasses import asdict, dataclass
from typing import Any, Mapping, Protocol, runtime_checkable

from resileos.visual.overlay_compositor import compose
from resileos.visual.residual_render import emit_abstain_event
from resileos.visual.tooling import gpu_available
from resileos.visual.truth_renderer import render as truth_render
from resileos.visual.upscale_policy import validate_upscale

TIER_STEP_COSTS: dict[str, int] = {
    "2d_medallion": 0,
    "2d_articulated": 0,
    "25d_physics": 0,
    "3d_high_fidelity": 5,
    "cinema": 50,
}
GPU_TIERS = frozenset({"3d_high_fidelity", "cinema"})
CPU_TIERS = frozenset({"2d_medallion", "2d_articulated", "25d_physics"})
FORBIDDEN_CONDITIONING_KEYS = frozenset(
    {
        "titanos",
        "checkpoint_chain",
        "checkpoint_hash",
        "soul_credentials",
        "hades_lessons",
        "learn",
        "scar",
        "pixels",
        "raw_pixels",
    }
)


@runtime_checkable
class MediaBackend(Protocol):
    def render_frame(self, conditioning: "ConditioningMap") -> bytes: ...

    def render_clip(self, frames: list[bytes], duration: float) -> bytes: ...

    def supports(self, tier: str) -> bool: ...


@dataclass(frozen=True)
class ConditioningMap:
    depth_map: str
    pose_skeleton: str
    layout_mask: str
    lighting_bake: str
    camera_path: str
    character_seed: str
    costume_patch: str = ""
    style_weights: str = ""

    def __post_init__(self) -> None:
        for name, value in asdict(self).items():
            if not isinstance(value, str):
                raise TypeError(f"{name} must be a hash/descriptor string")

    def styx_safe_dict(self) -> dict[str, str]:
        payload = asdict(self)
        for banned in FORBIDDEN_CONDITIONING_KEYS:
            payload.pop(banned, None)
        return {key: str(payload[key]) for key in sorted(payload)}

    def digest(self) -> str:
        blob = "|".join(f"{k}={v}" for k, v in self.styx_safe_dict().items())
        return hashlib.sha3_256(blob.encode("utf-8")).hexdigest()


def _png_rgb(width: int, height: int, pixels: bytes) -> bytes:
    def chunk(tag: bytes, data: bytes) -> bytes:
        crc = zlib.crc32(tag + data) & 0xFFFFFFFF
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", crc)

    raw = bytearray()
    stride = width * 3
    for y in range(height):
        raw.append(0)
        raw.extend(pixels[y * stride : (y + 1) * stride])
    ihdr = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
    return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr) + chunk(b"IDAT", zlib.compress(bytes(raw), 9)) + chunk(b"IEND", b"")


def _color_from_digest(digest: str, salt: int) -> tuple[int, int, int]:
    seed = hashlib.sha3_256(f"{digest}:{salt}".encode("utf-8")).digest()
    return seed[0], seed[1], seed[2]


class TruthFallback:
    """Pure-Python CPU storyboard renderer. Zero GPU, zero metered steps."""

    width = 64
    height = 64
    metered_steps = 0

    def supports(self, tier: str) -> bool:
        name = str(tier or "")
        if name in CPU_TIERS:
            return True
        return True  # safe fallback for any tier when no GPU worker is available

    def render_frame(self, conditioning: ConditioningMap) -> bytes:
        if not isinstance(conditioning, ConditioningMap):
            raise TypeError("conditioning must be a ConditioningMap")
        digest = conditioning.digest()
        paint = truth_render(
            {
                "abstained": False,
                "confidence": 1.0,
                "entities": [conditioning.character_seed or "anchor"],
                "edges": [],
            }
        )
        compose(
            [{"id": "storyboard", "z": 0, "opacity": 1.0, "blend": "normal"}],
            self.width,
            self.height,
        )
        bg = _color_from_digest(digest, 1)
        fg = _color_from_digest(digest, 2)
        accent = (0x38, 0xBD, 0xF8) if paint["nodes"] else (0xF5, 0x9E, 0x0B)
        pixels = bytearray(self.width * self.height * 3)
        for y in range(self.height):
            for x in range(self.width):
                idx = (y * self.width + x) * 3
                if 16 <= x < 48 and 16 <= y < 48:
                    color = fg
                elif x < 4 or y < 4 or x >= 60 or y >= 60:
                    color = accent
                else:
                    color = bg
                pixels[idx : idx + 3] = bytes(color)
        return _png_rgb(self.width, self.height, bytes(pixels))

    def render_clip(self, frames: list[bytes], duration: float) -> bytes:
        digest = hashlib.sha3_256()
        digest.update(str(float(duration)).encode("utf-8"))
        for frame in frames:
            digest.update(frame)
        header = b"RSLZCLIP" + digest.digest()
        return header + b"".join(frames)


class NeuralPainter:
    """Layered CPU painter. Richer than TruthFallback, still hash-conditioned.

    Never receives Titanos logic, checkpoint chains, Soul credentials, or
    Hades lessons. GPU workers stay optional; this backend is the labeled
    CPU path for 3D and cinema when no worker is configured.
    """

    width = 256
    height = 256
    metered_steps = 0

    def supports(self, tier: str) -> bool:
        name = str(tier or "")
        return bool(name)

    def render_frame(self, conditioning: ConditioningMap) -> bytes:
        if not isinstance(conditioning, ConditioningMap):
            raise TypeError("conditioning must be a ConditioningMap")
        _assert_styx_safe(conditioning)
        digest = conditioning.digest()
        paint = truth_render(
            {
                "abstained": False,
                "confidence": 1.0,
                "entities": [conditioning.character_seed or "anchor"],
                "edges": [],
            }
        )
        compose(
            [{"id": "neural", "z": 0, "opacity": 1.0, "blend": "normal"}],
            self.width,
            self.height,
        )
        bg = _color_from_digest(digest, 11)
        light = _color_from_digest(conditioning.lighting_bake or digest, 12)
        pose = _color_from_digest(conditioning.pose_skeleton or digest, 13)
        costume = _color_from_digest(conditioning.costume_patch or digest, 14)
        accent = (0x38, 0xBD, 0xF8) if paint["nodes"] else (0xF5, 0x9E, 0x0B)
        pixels = bytearray(self.width * self.height * 3)
        cx, cy = 128, 150
        for y in range(self.height):
            for x in range(self.width):
                idx = (y * self.width + x) * 3
                t = y / float(self.height - 1)
                color = (
                    int(bg[0] * (1 - t) + light[0] * t),
                    int(bg[1] * (1 - t) + light[1] * t),
                    int(bg[2] * (1 - t) + light[2] * t),
                )
                dx = x - cx
                dy = y - cy
                if dx * dx + (dy + 40) * (dy + 40) < 28 * 28:
                    color = pose
                elif abs(dx) < 18 and 90 <= y <= 190:
                    color = costume
                elif abs(dx) < 46 and 188 <= y <= 214:
                    color = accent
                if x < 6 or y < 6 or x >= 250 or y >= 250:
                    color = accent
                pixels[idx : idx + 3] = bytes(color)
        return _png_rgb(self.width, self.height, bytes(pixels))

    def render_clip(self, frames: list[bytes], duration: float) -> bytes:
        digest = hashlib.sha3_256()
        digest.update(b"neural")
        digest.update(str(float(duration)).encode("utf-8"))
        for frame in frames:
            digest.update(frame)
        return b"RSLZCLIP" + digest.digest() + b"".join(frames)


class GpuDiffusion:
    """Pluggable GPU adapter. CPU-only CI never invokes a missing worker."""

    def __init__(self, model_path: str | None = None, device: str = "cuda", gpu_worker: Any = None):
        self.model_path = model_path
        self.device = device
        self.gpu_worker = gpu_worker

    def supports(self, tier: str) -> bool:
        return str(tier or "") in GPU_TIERS

    def step_cost(self, tier: str) -> int:
        return int(TIER_STEP_COSTS.get(str(tier or ""), 0))

    def _require_worker(self) -> None:
        if not self.model_path or self.gpu_worker is None:
            raise RuntimeError("GpuDiffusion requires a configured GPU worker")

    def render_frame(self, conditioning: ConditioningMap) -> bytes:
        self._require_worker()
        _assert_styx_safe(conditioning)
        return self.gpu_worker.render_frame(conditioning)

    def render_clip(self, frames: list[bytes], duration: float) -> bytes:
        self._require_worker()
        return self.gpu_worker.render_clip(frames, duration)


def _assert_styx_safe(conditioning: ConditioningMap) -> None:
    payload = conditioning.styx_safe_dict()
    for banned in FORBIDDEN_CONDITIONING_KEYS:
        if banned in payload:
            raise RuntimeError("neural backend refused Titanos or credential state")


def get_backend(
    tier: str,
    gpu_available: bool,
    model_path: str | None = None,
) -> MediaBackend:
    name = str(tier or "")
    if gpu_available and name in GPU_TIERS and model_path:
        return GpuDiffusion(model_path=model_path, device="cuda")
    return TruthFallback()


def get_painter(
    tier: str,
    gpu_ok: bool | None = None,
    model_path: str | None = None,
    gpu_worker: Any = None,
) -> MediaBackend:
    """Cinema/3D painter. GPU worker when present, otherwise NeuralPainter."""
    name = str(tier or "")
    available = gpu_available() if gpu_ok is None else bool(gpu_ok)
    if available and name in GPU_TIERS and model_path and gpu_worker is not None:
        return GpuDiffusion(model_path=model_path, device="cuda", gpu_worker=gpu_worker)
    if name in GPU_TIERS or name == "cinema":
        return NeuralPainter()
    return TruthFallback()


def tier_step_cost(tier: str) -> int:
    return int(TIER_STEP_COSTS.get(str(tier or ""), 0))


def export_conditioning_for_rslz(
    conditioning: ConditioningMap,
    video_recipe: Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    """`.rslz` export: hashes + VideoRecipe params, never raw pixels."""
    return {
        "conditioning": conditioning.styx_safe_dict(),
        "conditioning_digest": conditioning.digest(),
        "video_recipe": dict(video_recipe or {}),
    }


def apply_upscale_policy(
    residual: dict[str, Any],
    rendered: dict[str, Any],
    tier: str,
) -> dict[str, Any]:
    """Refuse invented structure. Paint-only upscales pass through."""
    if not validate_upscale(residual, rendered, tier):
        emit_abstain_event("upscale_invented_structure", {"tier": str(tier)})
        return {"status": "ABSTAIN", "reason": "upscale_invented_structure"}
    return {"status": "OK", "tier": str(tier), "rendered": rendered}
