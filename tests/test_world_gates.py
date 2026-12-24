"""World-engine gates: risk, budget, and broker-backed Genie concurrency."""
from resileos.harness.packet import ControlPacket
from resileos.kin.world_engine import is_allowed
from resileos.studio.world.scene_builder import SceneBuilder

GOLDEN_TRIPLES = [
    {"subject": "Athens", "predicate": "capital_of", "object": "Greece", "confidence": 0.99},
    {"subject": "Greece", "predicate": "part_of", "object": "Europe", "confidence": 0.97},
]


def _allow_packet(**overrides):
    packet = ControlPacket(
        id="pkt-golden-1",
        risk_class="allow",
        verified=True,
        confidence=0.95,
        budget_remaining={"cost": 5.0},
    )
    for key, value in overrides.items():
        setattr(packet, key, value)
    return packet


def test_risk_blocks():
    packet = _allow_packet(risk_class="review", verified=False)
    graph = SceneBuilder.build(packet, GOLDEN_TRIPLES, residual_hash="resid:1")
    ok, _ = is_allowed(packet, graph, "remotion")
    assert not ok


def test_budget_blocks():
    packet = _allow_packet(budget_remaining={"cost": 0.0})
    graph = SceneBuilder.build(packet, GOLDEN_TRIPLES, residual_hash="resid:1")
    ok, _ = is_allowed(packet, graph, "genie", opts={"seconds": 60.0})
    assert not ok


def test_allow_passes():
    packet = _allow_packet()
    graph = SceneBuilder.build(packet, GOLDEN_TRIPLES, residual_hash="resid:1")
    ok, _ = is_allowed(packet, graph, "remotion")
    assert ok


class _Broker:
    def __init__(self, active):
        self._active = active

    def active_count(self):
        return self._active


def test_genie_concurrency_reads_broker_state():
    packet = _allow_packet()
    graph = SceneBuilder.build(packet, GOLDEN_TRIPLES, residual_hash="resid:1")
    ok, reason = is_allowed(
        packet, graph, "genie", opts={"seconds": 10.0, "session_broker": _Broker(2)}
    )
    assert not ok
    assert "concurrency" in reason
    ok, _ = is_allowed(
        packet, graph, "genie", opts={"seconds": 10.0, "session_broker": _Broker(1)}
    )
    assert ok
