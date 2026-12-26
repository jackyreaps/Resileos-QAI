"""SceneBuilder: Atlas projection, triples overlay, confidence, residual_hash."""
import pytest

from resileos.harness.packet import ControlPacket
from resileos.studio import level_core as core
from resileos.studio.world.scene_builder import (
    CONFIDENCE_ABSTAIN_THRESHOLD,
    SceneBuilder,
    node_confidence,
)

GOLDEN_TRIPLES = [
    {"subject": "Athens", "predicate": "capital_of", "object": "Greece", "confidence": 0.99},
    {"subject": "Greece", "predicate": "part_of", "object": "Europe", "confidence": 0.97},
]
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
RESIDUAL = "resid:atlas:0001"


def _allow(**overrides):
    packet = ControlPacket(
        id="pkt-allow", risk_class="allow", verified=True, confidence=0.95
    )
    for key, value in overrides.items():
        setattr(packet, key, value)
    return packet


def test_abstain_on_non_allow():
    packet = ControlPacket(
        id="pkt-review", risk_class="review", verified=False, confidence=0.4
    )
    graph = SceneBuilder.build(packet, GOLDEN_TRIPLES, residual_hash="resid:1")
    assert all(n.abstain for n in graph.nodes)


def test_verified_allow_not_abstain():
    packet = _allow()
    graph = SceneBuilder.build(packet, GOLDEN_TRIPLES, residual_hash="resid:1")
    assert all(not n.abstain for n in graph.nodes)


def test_residual_hash_is_explicit_and_packet_has_no_meta():
    packet = _allow()
    assert not hasattr(packet, "residual_hash")
    assert not hasattr(packet, "meta")
    graph = SceneBuilder.build(packet, GOLDEN_TRIPLES, residual_hash="resid:explicit")
    assert graph.meta["residual_hashes"] == ["resid:explicit"]
    assert all(n.provenance["residual_hash"] == "resid:explicit" for n in graph.nodes)


def test_build_refuses_missing_or_empty_residual_hash():
    packet = _allow()
    with pytest.raises(ValueError, match="residual_hash"):
        SceneBuilder.build(packet, GOLDEN_TRIPLES)
    with pytest.raises(ValueError, match="residual_hash"):
        SceneBuilder.build(packet, GOLDEN_TRIPLES, residual_hash="")
    with pytest.raises(ValueError, match="residual_hash"):
        SceneBuilder.build(packet, GOLDEN_TRIPLES, residual_hash="   ")
    with pytest.raises(ValueError, match="residual_hash"):
        SceneBuilder.build(packet, project=WORLD, residual_hash=None)


def test_flat_packet_confidence_and_none_abstain():
    packet = _allow(confidence=0.95)
    graph = SceneBuilder.build(packet, GOLDEN_TRIPLES, residual_hash=RESIDUAL)
    assert graph.meta["confidence_mode"] == "packet_flat"
    assert all(n.confidence == 0.95 for n in graph.nodes)
    # Per-triple confidence is ignored in v1.
    assert all(n.confidence != 0.99 for n in graph.nodes)

    missing = _allow(confidence=None)
    graph_missing = SceneBuilder.build(missing, GOLDEN_TRIPLES, residual_hash=RESIDUAL)
    assert all(n.confidence == 0.0 for n in graph_missing.nodes)
    assert all(n.abstain for n in graph_missing.nodes)

    low = _allow(confidence=CONFIDENCE_ABSTAIN_THRESHOLD - 0.01)
    graph_low = SceneBuilder.build(low, GOLDEN_TRIPLES, residual_hash=RESIDUAL)
    assert all(n.abstain for n in graph_low.nodes)


def test_node_confidence_hook_accepts_later_min_aggregation():
    packet = _allow(confidence=0.9)
    assert node_confidence(packet) == 0.9
    assert node_confidence(packet, node_scores=[0.8, 0.4]) == 0.4
    graph = SceneBuilder.build(
        packet, GOLDEN_TRIPLES, residual_hash=RESIDUAL, node_scores=[0.8, 0.4]
    )
    # Data contract stays a float on every node.
    assert all(isinstance(n.confidence, float) for n in graph.nodes)
    assert all(n.confidence == 0.4 for n in graph.nodes)


def test_atlas_projects_world_at_and_environment_overlay():
    packet = _allow()
    world = core.world_at(WORLD, 12)
    env = core.environment(WORLD)
    graph = SceneBuilder.build(
        packet, project=WORLD, residual_hash=RESIDUAL, environment=env
    )
    labels = {n.label for n in graph.nodes}
    for node in world["nodes"]:
        assert node["name"] in labels
    assert "x1" in labels  # overlay shot asset, even without project.assets
    hints = {n.label: n.render_hint for n in graph.nodes}
    assert hints["Salt Coast"] == "entity"
    assert hints["Harbor"] == "city"
    assert hints["Guild"] == "entity"
    assert hints["Arrival"] == "camera_anchor"
    assert hints["x1"] == "label"
    relations = {(e.relation, e.render_hint) for e in graph.edges}
    assert ("part_of", "spatial") in relations
    # Overlay tree: world -> Harbor -> Arrival -> x1, and world -> Hill Fort.
    by_label = {n.label: n.id for n in graph.nodes}
    edge_pairs = {(e.src, e.dst) for e in graph.edges}
    assert (by_label["Salt Coast"], by_label["Harbor"]) in edge_pairs
    assert (by_label["Harbor"], by_label["Arrival"]) in edge_pairs
    assert (by_label["Arrival"], by_label["x1"]) in edge_pairs
    assert (by_label["Salt Coast"], by_label["Hill Fort"]) in edge_pairs
    assert graph.meta["projection"] == "atlas"
    assert graph.meta["overlay"] == "scene_graph"
    # Address is ranking-only: transforms stay identity, never a visual gain.
    assert all(n.transform == {"x": 0.0, "y": 0.0, "z": 0.0, "rotation": 0.0} for n in graph.nodes)
    assert env["detail"]["nesting"] == "12 ⊂ 9 ⊂ 3"
    assert env["detail"]["waist"] == 36


def test_optional_triples_overlay_on_atlas_projection():
    packet = _allow()
    overlay = [
        {"subject": "Harbor", "predicate": "same_as", "object": "Port"},
        {"subject": "Guild", "predicate": "rules", "object": "Harbor"},
    ]
    graph = SceneBuilder.build(
        packet, overlay, project=WORLD, residual_hash=RESIDUAL
    )
    labels = {n.label for n in graph.nodes}
    assert "Port" in labels
    assert graph.meta["triples_overlay"] is True
    by_label = {n.label: n.id for n in graph.nodes}
    overlay_edges = [e for e in graph.edges if e.relation in {"same_as", "rules"}]
    assert {(e.src, e.dst, e.relation) for e in overlay_edges} == {
        (by_label["Harbor"], by_label["Port"], "same_as"),
        (by_label["Guild"], by_label["Harbor"], "rules"),
    }
    same_as = next(e for e in overlay_edges if e.relation == "same_as")
    assert same_as.render_hint == "overlay"
