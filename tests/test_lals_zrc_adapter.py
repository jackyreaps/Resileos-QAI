"""LALS/ZRC mask/unmask invertibility and backend hook."""
from __future__ import annotations

import os

import pytest

from resileos.security.lals_zrc_adapter import (
    PurePythonLalsZrcBackend,
    bind_lean_bridge,
    get_lals_zrc_backend,
    lals_zrc_mask,
    lals_zrc_unmask,
    set_lals_zrc_backend,
)


@pytest.fixture(autouse=True)
def _restore_backend():
    previous = get_lals_zrc_backend()
    set_lals_zrc_backend(None)
    yield
    set_lals_zrc_backend(previous)


@pytest.mark.parametrize(
    "payload",
    [
        b"",
        b"a",
        b"hello world",
        bytes(range(256)),
        os.urandom(1),
        os.urandom(17),
        os.urandom(64),
        os.urandom(255),
    ],
)
def test_mask_unmask_round_trip(payload):
    key = b"mask-key-v1"
    masked = lals_zrc_mask(payload, key)
    assert lals_zrc_unmask(masked, key) == payload
    if payload:
        assert masked != payload or len(payload) == 0
    assert lals_zrc_mask(payload, key) == masked


def test_wrong_key_does_not_unmask():
    payload = b"portable-snapshot-bytes"
    masked = lals_zrc_mask(payload, b"key-a")
    assert lals_zrc_unmask(masked, b"key-b") != payload
    assert lals_zrc_unmask(masked, b"key-a") == payload


def test_empty_key_is_rejected():
    with pytest.raises(ValueError):
        lals_zrc_mask(b"abc", b"")
    with pytest.raises(ValueError):
        lals_zrc_unmask(b"abc", b"")


def test_backend_hook_is_ready_for_a_future_lean_bridge():
    class EchoBackend:
        name = "test-bridge"

        def mask(self, data: bytes, key: bytes) -> bytes:
            return bytes(b ^ key[0] for b in data)

        def unmask(self, data: bytes, key: bytes) -> bytes:
            return bytes(b ^ key[0] for b in data)

    previous = bind_lean_bridge(EchoBackend())
    assert isinstance(previous, PurePythonLalsZrcBackend)
    assert get_lals_zrc_backend().name == "test-bridge"
    masked = lals_zrc_mask(b"xyz", b"\x11")
    assert masked == bytes(b ^ 0x11 for b in b"xyz")
    assert lals_zrc_unmask(masked, b"\x11") == b"xyz"
    set_lals_zrc_backend(None)
    assert get_lals_zrc_backend().name == "pure-python"
