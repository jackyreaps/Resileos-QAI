"""Native media backends stay CPU-safe, Styx-safe, and deterministic."""
from __future__ import annotations

import pytest

from resileos.visual.native_media_backend import (
    ConditioningMap,
    GpuDiffusion,
    TIER_STEP_COSTS,
    TruthFallback,
    export_conditioning_for_rslz,
    get_backend,
    tier_step_cost,
)


def _map() -> ConditioningMap:
    return ConditioningMap(
        depth_map="depth:aaa",
        pose_skeleton="pose:bbb",
        layout_mask="layout:ccc",
        lighting_bake="light:ddd",
        camera_path="cam:eee",
        character_seed="seed:fff",
        costume_patch="costume:ggg",
        style_weights="style:hhh",
    )


def test_conditioning_map_is_immutable_and_styx_safe():
    conditioning = _map()
    with pytest.raises(Exception):
        conditioning.depth_map = "mutated"  # type: ignore[misc]
    exported = export_conditioning_for_rslz(conditioning, {"style": "storyboard", "pacing": "slow"})
    blob = str(exported)
    assert "pixels" not in blob
    assert exported["conditioning"]["character_seed"] == "seed:fff"
    assert exported["video_recipe"]["style"] == "storyboard"
    assert len(exported["conditioning_digest"]) == 64


def test_get_backend_is_deterministic_and_cpu_falls_back():
    cpu = get_backend("3d_high_fidelity", gpu_available=False, model_path="/models/x")
    assert isinstance(cpu, TruthFallback)
    no_model = get_backend("cinema", gpu_available=True, model_path=None)
    assert isinstance(no_model, TruthFallback)
    gpu = get_backend("3d_high_fidelity", gpu_available=True, model_path="/models/x")
    assert isinstance(gpu, GpuDiffusion)
    again = get_backend("2d_medallion", gpu_available=True, model_path="/models/x")
    assert isinstance(again, TruthFallback)
    assert get_backend("25d_physics", False).__class__ is get_backend("25d_physics", False).__class__


def test_truth_fallback_png_and_zero_gpu():
    backend = TruthFallback()
    frame = backend.render_frame(_map())
    assert frame.startswith(b"\x89PNG\r\n\x1a\n")
    assert backend.render_frame(_map()) == frame
    clip = backend.render_clip([frame, frame], 1.5)
    assert clip.startswith(b"RSLZCLIP")
    assert backend.supports("2d_medallion")
    assert backend.supports("25d_physics")
    assert backend.metered_steps == 0
    gpu = GpuDiffusion(model_path=None)
    assert gpu.supports("3d_high_fidelity")
    assert gpu.supports("cinema")
    with pytest.raises(RuntimeError):
        gpu.render_frame(_map())


def test_tier_step_costs():
    assert TIER_STEP_COSTS["2d_medallion"] == 0
    assert TIER_STEP_COSTS["25d_physics"] == 0
    assert TIER_STEP_COSTS["3d_high_fidelity"] == 5
    assert TIER_STEP_COSTS["cinema"] == 50
    assert tier_step_cost("cinema") == 50
