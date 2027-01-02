"""World engine: graph reuse, evidence chain, opt-in legion, fallbacks stay out."""
from __future__ import annotations

import ast
import sys
from pathlib import Path

import pytest

from resileos.harness.packet import ControlPacket
from resileos.kin.legions import kin_catalogue, list_legions, reset_legions
from resileos.kin.world_engine import (
    register_atlas_legion,
    register_world_engine_legion,
    render_world,
)
from resileos.kin.world_verify import verify_render
from resileos.studio.world.adapters.remotion_adapter import RemotionAdapter
from resileos.studio.world.budget import _TABLE
from resileos.studio.world.panel import on_upscale
from resileos.studio.world.scene_builder import SceneBuilder

ROOT = Path(__file__).resolve().parents[1]
GOLDEN_TRIPLES = [
    {"subject": "Athens", "predicate": "capital_of", "object": "Greece", "confidence": 0.99},
    {"subject": "Greece", "predicate": "part_of", "object": "Europe", "confidence": 0.97},
]
RESIDUAL = "resid:golden:0001"

_MAIN_BUILD = (
    ROOT / "src/resileos/studio/__init__.py",
    ROOT / "src/resileos/studio/world/__init__.py",
    ROOT / "src/resileos/studio/world/adapters/__init__.py",
    ROOT / "src/resileos/studio/world/genie/__init__.py",
    ROOT / "src/resileos/kin/__init__.py",
    ROOT / "src/resileos/kin/world_engine.py",
)
_FALLBACK_MARKERS = (
    "genie_adapter",
    "upscale_adapter",
    "live_call",
    "session_broker",
    "genie_selfhost",
    "fallbacks",
)


def _packet():
    return ControlPacket(
        id="pkt-golden-1",
        risk_class="allow",
        verified=True,
        confidence=0.95,
        budget_remaining={"cost": 5.0},
    )


def test_omni_budget_placeholder():
    assert _TABLE["gemini_omni_upscale"]["usd_per_call"] > 0.0
    packet = _packet()
    packet.budget_remaining = {"cost": 0.0}
    graph = SceneBuilder.build(packet, GOLDEN_TRIPLES, residual_hash=RESIDUAL)
    from resileos.kin.world_engine import is_allowed

    ok, reason = is_allowed(packet, graph, "gemini_omni_upscale")
    assert ok is False
    assert "budget" in reason


def test_render_world_reuses_graph_kwarg():
    packet = _packet()
    graph = SceneBuilder.build(packet, GOLDEN_TRIPLES, residual_hash=RESIDUAL)
    rebuilt, result = render_world(
        packet, triples=None, graph=graph, residual_hash=RESIDUAL
    )
    assert rebuilt is graph
    assert result.adapter == "remotion"
    assert packet.evidence[-1]["verified"] is False
    assert packet.evidence[-1]["residual_hashes"] == [RESIDUAL]
    keys = list(packet.evidence[-1].keys())
    assert keys.index("residual_hashes") < keys.index("scene_graph_hash")
    assert keys.index("scene_graph_hash") < keys.index("render_hash")


def test_verify_render_takes_explicit_residual_hash():
    packet = _packet()
    graph, result = render_world(packet, GOLDEN_TRIPLES, residual_hash=RESIDUAL)
    ok, errors = verify_render(
        packet, graph, result, triple_source=GOLDEN_TRIPLES, residual_hash=RESIDUAL
    )
    assert ok and errors == []
    assert packet.evidence[-1]["verified"] is True


WORLD = {
    "id": "0123456789abcdef",
    "name": "Salt Coast",
    "bible": {
        "places": [{"id": "pa", "name": "Harbor"}, {"id": "pb", "name": "Hill Fort"}],
        "factions": [{"id": "fa", "name": "Guild"}],
        "timeline": [],
        "lore": [],
    },
    "scenes": [
        {"id": "s1", "title": "Arrival", "place": "pa", "shots": [{"asset": "x1", "hold": 1}]},
        {"id": "s2", "title": "Nowhere", "place": "", "shots": []},
    ],
}


def test_render_world_projects_atlas_from_level_core():
    packet = _packet()
    graph, result = render_world(packet, project=WORLD, residual_hash=RESIDUAL)
    assert result.adapter == "remotion"
    assert graph.meta["projection"] == "atlas"
    assert packet.evidence[-1]["verified"] is False
    assert packet.evidence[-1]["residual_hashes"] == [RESIDUAL]
    keys = list(packet.evidence[-1].keys())
    assert keys.index("residual_hashes") < keys.index("scene_graph_hash")
    assert keys.index("scene_graph_hash") < keys.index("render_hash")
    ok, errors = verify_render(
        packet, graph, result, project=WORLD, residual_hash=RESIDUAL
    )
    assert ok and errors == []
    assert packet.evidence[-1]["verified"] is True


def test_world_engine_legion_is_opt_in_and_off_by_default():
    reset_legions()
    assert register_world_engine_legion() == []
    names = {row["name"] for row in kin_catalogue("apollo")}
    assert "world_engine" not in names
    assert "atlas" not in names
    register_world_engine_legion(enable=True)
    names = {row["name"] for row in kin_catalogue("apollo")}
    assert "world_engine" in names
    assert "atlas" in names
    reset_legions()


def test_atlas_legion_registers_under_apollo_only():
    reset_legions()
    assert register_atlas_legion() == []
    assert "atlas" not in list_legions()
    registered = register_atlas_legion(enable=True)
    assert "atlas" in registered
    names = {row["name"] for row in kin_catalogue("apollo")}
    assert "atlas" in names
    assert "atlas" not in {row["name"] for row in kin_catalogue("iris")}
    reset_legions()


def _imported_modules(path: Path) -> set[str]:
    tree = ast.parse(path.read_text(encoding="utf-8"))
    names: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            names.update(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module:
            names.add(node.module)
            names.update(f"{node.module}.{alias.name}" for alias in node.names)
    return names


def test_main_build_does_not_import_fallback_adapters():
    for path in _MAIN_BUILD:
        imported = _imported_modules(path)
        joined = " ".join(sorted(imported))
        for marker in _FALLBACK_MARKERS:
            assert marker not in joined, (path.name, marker, imported)
    # Importing the default engine must not load fallback modules.
    for name in list(sys.modules):
        if name.startswith("resileos.studio.world.adapters.genie"):
            del sys.modules[name]
        if name.startswith("resileos.studio.world.adapters.upscale"):
            del sys.modules[name]
        if name.startswith("resileos.studio.world.genie"):
            del sys.modules[name]
        if name == "resileos.studio.world.fallbacks":
            del sys.modules[name]
    import resileos.kin.world_engine as engine  # noqa: F401
    import resileos.studio.world as world  # noqa: F401

    assert "resileos.studio.world.adapters.genie_adapter" not in sys.modules
    assert "resileos.studio.world.adapters.upscale_adapter" not in sys.modules
    assert "resileos.studio.world.genie.live_call" not in sys.modules
    assert "resileos.studio.world.fallbacks" not in sys.modules
    assert isinstance(engine._DEFAULT_ADAPTER, RemotionAdapter)


def test_schema_has_no_backend_names():
    text = (ROOT / "src/resileos/studio/world/schema.py").read_text(encoding="utf-8")
    for banned in ("genie", "omni", "remotion", "tencent", "selfhost"):
        assert banned not in text.lower()


def test_world_engine_never_learns_or_writes_scars():
    for rel in (
        "src/resileos/kin/world_engine.py",
        "src/resileos/kin/world_verify.py",
        "src/resileos/studio/world/scene_builder.py",
        "src/resileos/studio/world/atlas.py",
        "src/resileos/studio/world/panel.py",
    ):
        tree = ast.parse((ROOT / rel).read_text(encoding="utf-8"))
        used = {n.attr for n in ast.walk(tree) if isinstance(n, ast.Attribute)} | {
            n.id for n in ast.walk(tree) if isinstance(n, ast.Name)
        }
        for banned in ("learn", "learn_fn", "write_scar", "add_scar"):
            assert banned not in used, (rel, banned)


def test_on_upscale_propagates_session_id():
    packet = _packet()
    graph = SceneBuilder.build(packet, GOLDEN_TRIPLES, residual_hash=RESIDUAL)

    class FakeOmni:
        def generate(self, **kwargs):
            return {"clip": b"upscaled"}

    graph_out, result = on_upscale(
        packet,
        graph,
        session_id="ix-upstream",
        clip=b"src",
        clip_seconds=5.0,
        source_resolution="360p",
        target="720p",
        sdk=FakeOmni(),
        residual_hash=RESIDUAL,
    )
    assert graph_out is graph
    assert result.raw_meta["upstream_genie_session_id"] == "ix-upstream"
    assert packet.evidence[-1]["genie_session_id"] == "ix-upstream"
    js = (ROOT / "landing/public/assets/studio-app.js").read_text(encoding="utf-8")
    assert "opts.upstream_session_id = sessionId" in js
    assert "onUpscale" in js


def test_live_call_keeps_pump_assumption():
    text = (
        ROOT / "src/resileos/studio/world/genie/live_call.py"
    ).read_text(encoding="utf-8")
    assert "# ASSUMPTION:" in text
    assert "session.pump(timeout=tick)" in text


def test_scene_builder_projects_from_world_at():
    imported = _imported_modules(ROOT / "src/resileos/studio/world/atlas.py")
    assert any("level_core" in name for name in imported)
    tree = ast.parse(
        (ROOT / "src/resileos/studio/world/atlas.py").read_text(encoding="utf-8")
    )
    called = {
        n.func.attr if isinstance(n.func, ast.Attribute) else getattr(n.func, "id", "")
        for n in ast.walk(tree)
        if isinstance(n, ast.Call)
    }
    assert "world_at" in called
    assert "environment" in called


def test_render_world_and_verify_refuse_missing_residual_hash():
    packet = _packet()
    with pytest.raises(ValueError, match="residual_hash"):
        render_world(packet, GOLDEN_TRIPLES)
    with pytest.raises(ValueError, match="residual_hash"):
        render_world(packet, GOLDEN_TRIPLES, residual_hash="")
    graph = SceneBuilder.build(packet, GOLDEN_TRIPLES, residual_hash=RESIDUAL)
    rebuilt, result = render_world(
        packet, graph=graph, residual_hash=RESIDUAL
    )
    with pytest.raises(ValueError, match="residual_hash"):
        verify_render(packet, rebuilt, result, triple_source=GOLDEN_TRIPLES)
    with pytest.raises(ValueError, match="residual_hash"):
        verify_render(
            packet, rebuilt, result, triple_source=GOLDEN_TRIPLES, residual_hash=" "
        )
