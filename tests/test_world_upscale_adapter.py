"""Omni 1.2 Flash upscale adapter: happy path and rejections."""
import pytest

from resileos.harness.packet import ControlPacket
from resileos.studio.world.adapters.upscale_adapter import UpscaleAdapter
from resileos.studio.world.scene_builder import SceneBuilder

GOLDEN_TRIPLES = [
    {"subject": "Athens", "predicate": "capital_of", "object": "Greece", "confidence": 0.99},
    {"subject": "Greece", "predicate": "part_of", "object": "Europe", "confidence": 0.97},
]
RESIDUAL = "resid:golden:0001"


class FakeOmni:
    def __init__(self):
        self.calls = []

    def generate(self, **kwargs):
        self.calls.append(kwargs)
        return {"clip": b"upscaled-bytes"}


def _graph():
    packet = ControlPacket(id="pkt-up", risk_class="allow", verified=True, confidence=0.9)
    return packet, SceneBuilder.build(packet, GOLDEN_TRIPLES, residual_hash=RESIDUAL)


def test_upscale_happy_path():
    packet, graph = _graph()
    sdk = FakeOmni()
    result = UpscaleAdapter(sdk).render(
        graph,
        packet,
        clip=b"source-clip",
        clip_seconds=8.0,
        source_resolution="720p",
        target="4k",
        upstream_session_id="ix-1",
    )
    assert result.adapter == "gemini_omni_upscale"
    assert result.graph_hash == graph.meta["scene_graph_hash"]
    assert result.raw_meta["upstream_genie_session_id"] == "ix-1"
    assert sdk.calls[0]["input"]["task"] == "upscale"
    assert "verified" not in result.raw_meta
    assert result.compute_cost["usd_est"] > 0.0


def test_upscale_rejects_clip_too_long():
    packet, graph = _graph()
    with pytest.raises(ValueError, match="exceeds Omni upscale limit"):
        UpscaleAdapter(FakeOmni()).render(
            graph,
            packet,
            clip=b"source-clip",
            clip_seconds=15.1,
            source_resolution="720p",
            target="1080p",
        )


def test_upscale_rejects_invalid_source_resolution():
    packet, graph = _graph()
    with pytest.raises(ValueError, match="unsupported source_resolution"):
        UpscaleAdapter(FakeOmni()).render(
            graph,
            packet,
            clip=b"source-clip",
            clip_seconds=4.0,
            source_resolution="1080p",
            target="4k",
        )


def test_upscale_rejects_360p_to_4k():
    packet, graph = _graph()
    with pytest.raises(ValueError, match="360p→4k"):
        UpscaleAdapter(FakeOmni()).render(
            graph,
            packet,
            clip=b"source-clip",
            clip_seconds=4.0,
            source_resolution="360p",
            target="4k",
        )
