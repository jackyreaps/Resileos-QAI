"""Canonical hashing is stable, order-independent, and idempotent."""
from resileos.harness.packet import ControlPacket
from resileos.studio.world.canonical import scene_graph_hash
from resileos.studio.world.scene_builder import SceneBuilder

GOLDEN_TRIPLES = [
    {"subject": "Athens", "predicate": "capital_of", "object": "Greece", "confidence": 0.99},
    {"subject": "Greece", "predicate": "part_of", "object": "Europe", "confidence": 0.97},
]
RESIDUAL = "resid:golden:0001"


def _packet(pid="pkt-1"):
    return ControlPacket(
        id=pid, risk_class="allow", verified=True, confidence=0.95
    )


def test_hash_stability():
    g1 = SceneBuilder.build(_packet("pkt-1"), GOLDEN_TRIPLES, residual_hash=RESIDUAL)
    g2 = SceneBuilder.build(_packet("pkt-1"), GOLDEN_TRIPLES, residual_hash=RESIDUAL)
    assert g1.meta["scene_graph_hash"] == g2.meta["scene_graph_hash"]


def test_triple_order_independent():
    g1 = SceneBuilder.build(_packet(), GOLDEN_TRIPLES, residual_hash=RESIDUAL)
    g2 = SceneBuilder.build(
        _packet(), list(reversed(GOLDEN_TRIPLES)), residual_hash=RESIDUAL
    )
    assert g1.meta["scene_graph_hash"] == g2.meta["scene_graph_hash"]


def test_scene_graph_hash_strips_hash_and_is_idempotent():
    graph = SceneBuilder.build(_packet(), GOLDEN_TRIPLES, residual_hash=RESIDUAL)
    first = scene_graph_hash(graph)
    graph.meta["scene_graph_hash"] = first
    second = scene_graph_hash(graph)
    assert first == second
    graph.meta["scene_graph_hash"] = "tampered"
    assert scene_graph_hash(graph) == first
