"""Default Remotion path and Genie prompt-only invariant."""
from resileos.harness.packet import ControlPacket
from resileos.studio.world.adapters.genie_adapter import GenieAdapter, prompt_synthesizer
from resileos.studio.world.adapters.remotion_adapter import RemotionAdapter
from resileos.studio.world.scene_builder import SceneBuilder

GOLDEN_TRIPLES = [
    {"subject": "Athens", "predicate": "capital_of", "object": "Greece", "confidence": 0.99},
    {"subject": "Greece", "predicate": "part_of", "object": "Europe", "confidence": 0.97},
]


def _packet():
    return ControlPacket(
        id="pkt-golden-1", risk_class="allow", verified=True, confidence=0.95
    )


def test_genie_receives_prompt_only_not_triples():
    captured = {}

    def fake_api(prompt, reference_image, seconds):
        captured["prompt"] = prompt
        return {
            "session_id": "s1",
            "stream_url": None,
            "duration_seconds": seconds,
            "raw_meta": {},
        }

    packet = _packet()
    graph = SceneBuilder.build(packet, GOLDEN_TRIPLES, residual_hash="resid:1")
    result = GenieAdapter(api_call=fake_api).render(graph, packet, seconds=10.0)
    assert "Athens" in captured["prompt"]
    assert "capital_of" in captured["prompt"]
    assert captured["prompt"] == prompt_synthesizer(graph)
    assert result.raw_meta["session_id"] == "s1"
    assert "verified" not in result.raw_meta


def test_remotion_default_path():
    packet = _packet()
    graph = SceneBuilder.build(packet, GOLDEN_TRIPLES, residual_hash="resid:1")
    result = RemotionAdapter().render(graph, packet)
    assert result.graph_hash == graph.meta["scene_graph_hash"]
    assert result.artifact_uri.startswith("studio://")
    assert result.adapter == "remotion"
