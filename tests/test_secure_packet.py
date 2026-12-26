"""FixedHeader128, ChaCha20-Poly1305 seal/open, and SVM commitments."""
from __future__ import annotations

import hashlib
import hmac

import pytest

from resileos.security import secure_packet as SP
from resileos.security.golden_rotation import account_hash, key_id, prev_checkpoint_hash
from resileos.security.secure_packet import (
    HEADER_SIZE,
    MAGIC,
    FixedHeader128,
    PacketError,
    SvmKeyError,
    open_packet,
    seal_packet,
    svm_key_root,
    verify_svm_commitment,
)

# RFC 8439 Appendix A.5 AEAD_CHACHA20_POLY1305 vector.
_RFC_KEY = bytes.fromhex(
    "808182838485868788898a8b8c8d8e8f909192939495969798999a9b9c9d9e9f"
)
_RFC_NONCE = bytes.fromhex("070000004041424344454647")
_RFC_AAD = bytes.fromhex("50515253c0c1c2c3c4c5c6c7")
_RFC_PLAIN = (
    b"Ladies and Gentlemen of the class of '99: If I could offer you "
    b"only one tip for the future, sunscreen would be it."
)
_RFC_SEALED = bytes.fromhex(
    "d31a8d34648e60db7b86afbc53ef7ec2a4aded51296e08fea9e2b5a736ee62d6"
    "3dbea45e8ca9671282fafb69da92728b1a71de0a9e060b2905d6a5b67ecd3b36"
    "92ddbd7f2d778b8c9803aee328091b58fab324e4fad675945585808b4831d7bc"
    "3ff4def08e4b7a9de576d26586cec64b6116"
    "1ae10b594f09e26a7e902ecbd0600691"
)


def test_rfc8439_chacha20_poly1305_vector_stdlib_and_public_api():
    sealed = SP._aead_seal_stdlib(_RFC_KEY, _RFC_NONCE, _RFC_PLAIN, _RFC_AAD)
    assert sealed == _RFC_SEALED
    assert SP._aead_open_stdlib(_RFC_KEY, _RFC_NONCE, sealed, _RFC_AAD) == _RFC_PLAIN
    public = SP.aead_seal(_RFC_KEY, _RFC_NONCE, _RFC_PLAIN, _RFC_AAD)
    assert public == _RFC_SEALED
    assert SP.aead_open(_RFC_KEY, _RFC_NONCE, public, _RFC_AAD) == _RFC_PLAIN


def test_fixed_header_is_exactly_128_bytes_and_round_trips():
    header = FixedHeader128(
        sequence=9,
        timestamp_ms=1_700_000_000_000,
        nonce=b"\x11" * 12,
        key_id=key_id("k"),
        account_hash=account_hash("acct"),
        prev_checkpoint_hash=prev_checkpoint_hash(b"prev"),
        payload_len=4,
        svm_commitment=b"\x22" * 32,
    )
    blob = header.pack()
    assert len(blob) == HEADER_SIZE == 128
    parsed = FixedHeader128.parse(blob)
    assert parsed.magic == MAGIC
    assert parsed.sequence == 9
    assert parsed.payload_len == 4
    assert parsed.nonce == b"\x11" * 12
    assert parsed.svm_commitment == b"\x22" * 32
    assert parsed.pack() == blob


def test_seal_open_round_trip_and_helpers_land_in_the_header():
    key = b"programmatic-pro-api-key"
    plain = b'{"op":"ping","n":1}'
    kid = key_id(key, epoch=2)
    acct = account_hash("acct-42")
    prev = prev_checkpoint_hash(b"checkpoint-1")
    packet = seal_packet(
        plain,
        key,
        sequence=3,
        key_id=kid,
        account_hash=acct,
        prev_checkpoint_hash=prev,
        nonce=b"\x01" * 12,
        timestamp_ms=123456,
    )
    assert packet[:4] == MAGIC
    assert len(packet) == HEADER_SIZE + len(plain) + 16
    opened = open_packet(packet, key)
    assert opened.plaintext == plain
    assert opened.header.sequence == 3
    assert opened.header.timestamp_ms == 123456
    assert opened.header.key_id == bytes.fromhex(kid)[:16]
    assert opened.header.account_hash == bytes.fromhex(acct)[:16]
    assert opened.header.prev_checkpoint_hash == bytes.fromhex(prev)[:16]
    assert verify_svm_commitment(packet) is True


def test_tamper_and_wrong_key_are_rejected():
    key = b"correct-key"
    packet = bytearray(
        seal_packet(b"secret-payload", key, sequence=1, key_id=key_id(key), nonce=b"\x02" * 12)
    )
    with pytest.raises(PacketError):
        open_packet(bytes(packet), b"wrong-key")

    tampered_payload = bytearray(packet)
    tampered_payload[-20] ^= 0x01
    with pytest.raises(PacketError):
        open_packet(bytes(tampered_payload), key)
    assert verify_svm_commitment(bytes(tampered_payload)) is False

    tampered_header = bytearray(packet)
    tampered_header[8] ^= 0x01
    with pytest.raises(PacketError):
        open_packet(bytes(tampered_header), key)

    truncated = bytes(packet[:40])
    with pytest.raises(PacketError):
        open_packet(truncated, key)


def test_svm_dev_fallback_and_production_fail_closed(monkeypatch):
    packet = seal_packet(b"abc", b"k", sequence=1, key_id="kid", nonce=b"\x03" * 12)
    monkeypatch.delenv("HARDCODED_SVM_KEY_ROOT", raising=False)
    monkeypatch.delenv("RESILEOS_ENV", raising=False)
    monkeypatch.delenv("ENV", raising=False)
    monkeypatch.delenv("APP_ENV", raising=False)
    monkeypatch.delenv("RESILEOS_PRODUCTION", raising=False)
    assert svm_key_root() == hashlib.sha3_256(b"resileos-dev-svm-root-v1").digest()
    assert verify_svm_commitment(packet) is True

    monkeypatch.setenv("HARDCODED_SVM_KEY_ROOT", "unit-test-root")
    resealed = seal_packet(b"abc", b"k", sequence=1, key_id="kid", nonce=b"\x03" * 12)
    assert verify_svm_commitment(resealed) is True
    assert verify_svm_commitment(packet) is False
    root = hashlib.sha3_256(b"unit-test-root").digest()
    header = FixedHeader128.parse(resealed)
    expected = hmac.new(root, header.aad_bytes() + resealed[HEADER_SIZE:], hashlib.sha3_256).digest()
    assert header.svm_commitment == expected

    monkeypatch.delenv("HARDCODED_SVM_KEY_ROOT", raising=False)
    monkeypatch.setenv("RESILEOS_ENV", "production")
    with pytest.raises(SvmKeyError):
        svm_key_root()
    assert verify_svm_commitment(resealed) is False
    with pytest.raises(SvmKeyError):
        seal_packet(b"abc", b"k", sequence=2, key_id="kid", nonce=b"\x04" * 12)

    monkeypatch.setenv("HARDCODED_SVM_KEY_ROOT", "prod-root")
    prod_packet = seal_packet(b"abc", b"k", sequence=2, key_id="kid", nonce=b"\x04" * 12)
    assert verify_svm_commitment(prod_packet) is True
