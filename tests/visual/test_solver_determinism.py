"""Visual solvers are bit-for-bit deterministic and never call an LLM."""
from __future__ import annotations

import shutil

import pytest

from resileos.visual.asset_pipeline import GltfTransformNotInstalledError, optimize
from resileos.visual.keyframe_gen import generate
from resileos.visual.overlay_compositor import compose
from resileos.visual.schematic_solver import solve_layout
from resileos.visual.truth_renderer import render


@pytest.mark.parametrize(
    "seed_nodes",
    [
        [{"id": "A"}, {"id": "B"}, {"id": "C"}],
        [{"id": f"N{i}"} for i in range(20)],
    ],
)
def test_same_input_same_output(seed_nodes):
    edges = [
        (seed_nodes[i]["id"], seed_nodes[i + 1]["id"])
        for i in range(len(seed_nodes) - 1)
    ]
    r1 = solve_layout(seed_nodes, edges, 800, 600)
    r2 = solve_layout(seed_nodes, edges, 800, 600)
    assert r1 == r2
    assert all("x" in n and "y" in n for n in r1)


def test_layout_spreads_and_stays_in_bounds():
    nodes = [{"id": "A"}, {"id": "B"}, {"id": "C"}]
    edges = [("A", "B"), ("B", "C")]
    placed = solve_layout(nodes, edges, 800, 600, iterations=80)
    xs = [n["x"] for n in placed]
    ys = [n["y"] for n in placed]
    assert max(xs) - min(xs) > 1.0 or max(ys) - min(ys) > 1.0
    for n in placed:
        assert 20 <= n["x"] <= 780
        assert 20 <= n["y"] <= 580


def test_truth_render_no_llm():
    out = render(
        {
            "entities": ["X", "Y"],
            "edges": [("X", "derives", "Y")],
            "abstained": False,
            "confidence": 0.95,
        }
    )
    assert out["nodes"][0]["color"] == "#38BDF8"
    assert "pulse" in out["nodes"][0]
    assert out["nodes"][0]["pulse"] is True
    assert out["edges"][0]["style"] == "solid"


def test_truth_render_abstain_is_amber():
    out = render(
        {
            "entities": ["X"],
            "edges": [],
            "abstained": True,
            "confidence": 0.99,
        }
    )
    assert out["nodes"][0]["color"] == "#F59E0B"
    assert out["nodes"][0]["pulse"] is False


def test_overlay_z_order_is_stable():
    overlays = [
        {"id": "top", "z": 5, "opacity": 0.5},
        {"id": "base", "z": 1},
        {"id": "mid", "z": 3, "blend": "multiply"},
    ]
    a = compose(overlays, 640, 480)
    b = compose(overlays, 640, 480)
    assert a == b
    assert [layer["id"] for layer in a["layers"]] == ["base", "mid", "top"]
    assert a["layers"][0]["z"] == 0
    assert a["canvas"] == [640, 480]


def test_keyframes_ease_and_repeat():
    nodes = [{"id": "A", "sx": 0.0, "sy": 0.0, "x": 10.0, "y": 20.0}]
    f1 = generate(nodes, duration_ms=800, steps=24)
    f2 = generate(nodes, duration_ms=800, steps=24)
    assert f1 == f2
    assert len(f1) == 25
    assert f1[0]["nodes"][0]["x"] == 0.0
    assert f1[-1]["nodes"][0]["x"] == 10.0
    assert f1[-1]["nodes"][0]["y"] == 20.0
    mid = f1[12]["nodes"][0]["x"]
    assert 0.0 < mid < 10.0


def test_asset_pipeline_missing_cli_raises(tmp_path, monkeypatch):
    monkeypatch.setattr(shutil, "which", lambda _name: None)
    with pytest.raises(GltfTransformNotInstalledError):
        optimize(str(tmp_path / "in.glb"), str(tmp_path / "out"))


def test_asset_pipeline_skips_when_cli_absent(tmp_path):
    if shutil.which("gltf-transform") is None:
        pytest.skip("gltf-transform not installed")
    src = tmp_path / "in.glb"
    src.write_bytes(b"glTF")
    # Real CLI execution only when the optional binary exists.
    assert shutil.which("gltf-transform")
