"""Cinema pipeline, mix, optional tools, and evidence stay deterministic."""
from __future__ import annotations

import ast
from pathlib import Path

import numpy as np
import pytest

from resileos.agents.compute_gate import ComputeGate
from resileos.agents.contracts import STEP_COSTS
from resileos.storage.rslz_gate import TitanosKvStore, set_gate_store
from resileos.visual.audio_mix import MUSIC_DB, SFX_DB, VOICE_DB, clamp_sfx_db, mix_plan, mix_tracks
from resileos.visual.cinema_pipeline import BUILD_STEPS, artifact_file, build_cinema, edit_pass
from resileos.visual.cut_detector import detect_cuts
from resileos.visual.gpu_queue import reset_queue, submit_render
from resileos.visual.highlight_detector import find_highlights
from resileos.visual.manim_renderer import render_proof_animation
from resileos.visual.native_media_backend import ConditioningMap, NeuralPainter, get_backend, get_painter
from resileos.visual.remotion_batch import generate_batch
from resileos.visual.sfx_map import map_sfx, map_timeline
from resileos.visual.tooling import capabilities

ROOT = Path(__file__).resolve().parents[2]


@pytest.fixture(autouse=True)
def _fresh(tmp_path, monkeypatch):
    monkeypatch.setenv("RESILEOS_CINEMA_DIR", str(tmp_path / "cinema"))
    monkeypatch.setenv("RESILEOS_GPU", "cpu")
    set_gate_store(TitanosKvStore())
    reset_queue()
    yield
    reset_queue()
    set_gate_store(TitanosKvStore())


def _map() -> ConditioningMap:
    return ConditioningMap(
        depth_map="depth:aaa",
        pose_skeleton="pose:bbb",
        layout_mask="layout:ccc",
        lighting_bake="light:ddd",
        camera_path="cam:eee",
        character_seed="seed:fff",
    )


def test_sfx_map_is_deterministic():
    assert map_sfx("hit")["effect"] == "impact_thud"
    assert map_sfx("whoosh")["db"] == -12.0
    assert map_sfx("joke")["effect"] == "rimshot_tick"
    assert map_sfx("reveal")["effect"] == "shimmer_rise"
    assert map_sfx("cut")["effect"] == "splice_click"
    assert map_sfx("fail")["effect"] == "dull_drop"
    first = map_timeline(["whoosh", {"event": "hit", "t": 1.5}])
    second = map_timeline(["whoosh", {"event": "hit", "t": 1.5}])
    assert first == second
    with pytest.raises(ValueError):
        map_sfx("explode")


def test_audio_mix_levels_and_priority():
    plan = mix_plan(sfx_db=-12, voice_present=True)
    assert plan["voice_db"] == VOICE_DB == -6.0
    assert plan["sfx_db"] == SFX_DB == -12.0
    assert plan["music_db"] == MUSIC_DB == -20.0
    assert plan["music_ducked_db"] < plan["music_db"]
    assert plan["priority"] == ["voice", "sfx", "music"]
    assert clamp_sfx_db(-30) == -18.0
    assert clamp_sfx_db(0) == -6.0
    voice = np.ones(1600)
    sfx = np.ones(1600) * 0.2
    music = np.ones(1600) * 0.5
    mixed, used = mix_tracks(voice=voice, sfx=sfx, music=music)
    assert mixed.shape == (1600,)
    assert used["duck_under_voice"] is True
    assert float(np.max(np.abs(mixed))) <= 1.0


def test_cut_and_highlight_detectors():
    audio = np.concatenate([np.ones(1600), np.zeros(16000), np.ones(1600)])
    cuts = detect_cuts(audio, sr=16000)
    assert cuts
    highlights = find_highlights(
        [{"t": 0.0, "text": "hello"}],
        [0.1] * 10 + [0.9] * 30 + [0.2] * 20,
    )
    assert highlights
    assert highlights[0][1] - highlights[0][0] == 30


def test_neural_painter_and_queue_fallback():
    painter = get_painter("cinema", gpu_ok=False)
    assert isinstance(painter, NeuralPainter)
    frame = painter.render_frame(_map())
    assert frame.startswith(b"\x89PNG\r\n\x1a\n")
    assert painter.render_frame(_map()) == frame
    cpu = get_backend("3d_high_fidelity", gpu_available=False, model_path="/models/x")
    assert cpu.__class__.__name__ == "TruthFallback"
    job = submit_render(_map(), tier="3d_high_fidelity", remaining_steps=20)
    assert job["status"] == "done"
    assert job["progress"] == 100
    assert job["fallback"] is True
    assert job["meter"]["cost"] == STEP_COSTS["render_3d"] == 5
    refused = submit_render(_map(), tier="cinema", remaining_steps=1)
    assert refused["status"] == "refused"


def test_optional_tools_are_labeled(tmp_path):
    caps = capabilities()
    assert "label" in caps["ffmpeg"]
    assert "label" in caps["manim"]
    proof = render_proof_animation({"edges": [("A", "holds", "B")]}, str(tmp_path / "proof.mp4"))
    assert proof["status"] == "OK"
    assert proof["label"]
    batch = generate_batch("cinema-beat", [{"scene": "open"}], str(tmp_path / "remo"))
    assert batch["count"] == 1
    assert batch["label"]


def test_edit_pass_sits_between_render_and_compose():
    assert BUILD_STEPS.index("edit_pass") == BUILD_STEPS.index("3_render") + 1
    assert BUILD_STEPS.index("4_compose") == BUILD_STEPS.index("edit_pass") + 1
    edited = edit_pass(
        {
            "voice_audio": np.concatenate([np.ones(800), np.zeros(14000)]),
            "transcript": [{"t": 0.0, "text": "hi"}],
            "engagement": [0.2] * 40,
            "sfx_events": ["whoosh", "reveal"],
            "scenes": [{"id": "open"}, {"id": "close"}],
        }
    )
    assert edited["deterministic"] is True
    assert edited["sfx"][0]["event"] == "whoosh"


def test_build_cinema_meters_seals_and_persists():
    result = build_cinema(
        {
            "residual_hash": "resid:cinema-test",
            "prompt": "Hold the lantern.",
            "voice_text": "Hold the lantern.",
            "character_anchor": "soul:local",
            "hub_id": "anon",
        }
    )
    assert result["status"] == "OK"
    assert result["cost"] == STEP_COSTS["cinema_sequence"] == 20
    assert result["steps_done"] == list(BUILD_STEPS)
    assert result["evidence"]["residual_hash"] == "resid:cinema-test"
    assert len(result["evidence"]["scene_graph_hash"]) == 64
    assert len(result["evidence"]["render_hash"]) == 64
    assert result["muse"]["learned"] is False
    assert result["guild"]["passed"] is True
    assert result["persist"]["neural"]["status"] == "OK"
    frame = artifact_file(result["artifact_id"], "frame", "open")
    mix = artifact_file(result["artifact_id"], "mix")
    assert frame is not None and frame.is_file()
    assert mix is not None and mix.is_file()
    again = build_cinema(
        {
            "residual_hash": "resid:cinema-test",
            "prompt": "Hold the lantern.",
            "voice_text": "Hold the lantern.",
            "character_anchor": "soul:local",
            "hub_id": "anon",
        }
    )
    assert again["evidence"]["render_hash"] == result["evidence"]["render_hash"]


def test_cinema_refuses_when_budget_is_short():
    result = build_cinema({"residual_hash": "resid:x", "remaining_steps": 3})
    assert result["status"] == "REFUSED"
    gate = ComputeGate(20)
    admitted = gate.admit("cinema_sequence")
    assert admitted["cost"] == 20


def test_new_visual_modules_have_no_noqa_todo_or_direct_store_set():
    files = [
        ROOT / "src/resileos/visual/cinema_pipeline.py",
        ROOT / "src/resileos/visual/gpu_queue.py",
        ROOT / "src/resileos/visual/sfx_map.py",
        ROOT / "src/resileos/visual/audio_mix.py",
        ROOT / "src/resileos/visual/ffmpeg_composer.py",
        ROOT / "src/resileos/visual/manim_renderer.py",
        ROOT / "src/resileos/visual/cut_detector.py",
        ROOT / "src/resileos/visual/highlight_detector.py",
        ROOT / "src/resileos/visual/remotion_batch.py",
        ROOT / "src/resileos/visual/tooling.py",
        ROOT / "src/resileos/visual/evidence_chain.py",
        ROOT / "src/resileos/studio/cinema_page.py",
    ]
    for path in files:
        source = path.read_text(encoding="utf-8")
        assert "# noqa" not in source
        assert "# TODO" not in source
        tree = ast.parse(source)
        for node in ast.walk(tree):
            if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute):
                if node.func.attr == "set" and isinstance(node.func.value, ast.Name):
                    assert node.func.value.id != "_store"
            if isinstance(node, ast.Attribute) and node.attr == "learn":
                raise AssertionError(f"{path} calls learn")
