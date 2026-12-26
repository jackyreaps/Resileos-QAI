"""Standalone SceneBuilder. Does not call level_core.world_at."""
from resileos.harness.packet import ControlPacket
from resileos.studio.world.scene_builder import SceneBuilder

GOLDEN_TRIPLES = [
    {"subject": "Athens", "predicate": "capital_of", "object": "Greece", "confidence": 0.99},
    {"subject": "Greece", "predicate": "part_of", "object": "Europe", "confidence": 0.97},
]


def test_abstain_on_non_allow():
    packet = ControlPacket(
        id="pkt-review", risk_class="review", verified=False, confidence=0.4
    )
    graph = SceneBuilder.build(packet, GOLDEN_TRIPLES, residual_hash="resid:1")
    assert all(n.abstain for n in graph.nodes)


def test_verified_allow_not_abstain():
    packet = ControlPacket(
        id="pkt-allow", risk_class="allow", verified=True, confidence=0.95
    )
    graph = SceneBuilder.build(packet, GOLDEN_TRIPLES, residual_hash="resid:1")
    assert all(not n.abstain for n in graph.nodes)


def test_residual_hash_is_explicit_and_packet_has_no_meta():
    packet = ControlPacket(
        id="pkt-allow", risk_class="allow", verified=True, confidence=0.95
    )
    assert not hasattr(packet, "residual_hash")
    assert not hasattr(packet, "meta")
    graph = SceneBuilder.build(packet, GOLDEN_TRIPLES, residual_hash="resid:explicit")
    assert graph.meta["residual_hashes"] == ["resid:explicit"]
    assert all(n.provenance["residual_hash"] == "resid:explicit" for n in graph.nodes)
