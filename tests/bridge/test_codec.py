"""Codec determinism, lossless round-trip, and Clay fail-closed gates."""
from __future__ import annotations

import json
import pathlib
import shutil

import pytest

from resileos.bridge.clay_adapter import (
    ClayNotInstalledError,
    ClayPublishDeniedError,
    _generate_clay_json,
    _generate_settings,
    build_game,
    publish_game,
    run_game,
)
from resileos.bridge.codec import decode, encode, ref_hash
from resileos.bridge.domains import register_domain, table_for


def test_same_spec_same_encoding():
    spec = {"genre": "platformer", "physics": "rapier", "rooms": 5}
    assert encode(spec, "game") == encode(spec, "game")


def test_key_order_does_not_change_encoding():
    a = {"rooms": 5, "physics": "rapier", "genre": "platformer"}
    b = {"genre": "platformer", "physics": "rapier", "rooms": 5}
    assert encode(a, "game") == encode(b, "game")


def test_cross_domain_reference_stable():
    char = {"tris": 67000, "pbr": "full"}
    h1 = encode(char, "3d")
    h2 = encode(char, "3d")
    assert h1 == h2
    assert ref_hash(char, "3d") == ref_hash(char, "3d")
    assert len(ref_hash(char, "3d")) == 12


def test_round_trip_game_spec():
    spec = {
        "genre": "platformer",
        "physics": "rapier",
        "rooms": 5,
        "navmesh": True,
        "export": "exe",
    }
    encoded = encode(spec, "game")
    assert decode(encoded) == spec


def test_round_trip_preserves_types_and_escaping():
    spec = {
        "flag": False,
        "count": 3,
        "ratio": 1.25,
        "note": "a|b=c\\d",
        "nested": {"z": 1, "a": [2, 3]},
        "missing": None,
        "pbr": "full",
    }
    encoded = encode(spec, "3d")
    assert decode(encoded) == spec


def test_hades_cache_hit_and_store():
    spec = {"codec": "h264", "style": "vox"}
    encoded = encode(spec, "video")
    cache: dict = {}
    first = decode(encoded, cache)
    assert first == spec
    assert encoded in cache
    cache[encoded] = {"codec": "h264", "style": "vox", "cached": True}
    second = decode(encoded, cache)
    assert second["cached"] is True


def test_vocab_compacts_known_values():
    encoded = encode({"physics": "rapier", "export": "exe"}, "game")
    assert "rap" in encoded
    assert "ex" in encoded
    assert decode(encoded)["physics"] == "rapier"


def test_register_domain_extends_tables():
    register_domain("audio", {"fmt": {"wav": "wv"}})
    assert table_for("audio")["fmt"]["wav"] == "wv"
    spec = {"fmt": "wav", "hz": 48000}
    assert decode(encode(spec, "audio")) == spec


def test_clay_settings_escape_injection():
    evil = {
        "rooms": 3,
        "physics": 'rapier"; process.exit(1); //',
        "style": "vox",
        "genre": "platformer",
        "navmesh": True,
        "export": 'exe"}\nmalicious',
        "title": 'Soul "Game"',
    }
    settings = _generate_settings(evil)
    clay_json = _generate_clay_json(evil)
    assert 'rapier"; process.exit(1); //' not in settings
    assert json.dumps(evil["physics"]) in settings
    parsed = json.loads(clay_json)
    assert parsed["export"] == evil["export"]
    assert parsed["title"] == evil["title"]


def test_clay_missing_cli_raises(tmp_path, monkeypatch):
    monkeypatch.setattr(shutil, "which", lambda _name: None)
    with pytest.raises(ClayNotInstalledError):
        build_game({"genre": "platformer", "rooms": 3}, str(tmp_path))
    with pytest.raises(ClayNotInstalledError):
        run_game(str(tmp_path))


def test_publish_fail_closed_without_approval(tmp_path, monkeypatch):
    monkeypatch.setattr(shutil, "which", lambda _name: "/usr/bin/clay")
    with pytest.raises(ClayPublishDeniedError):
        publish_game(str(tmp_path), approved=False)
    with pytest.raises(ClayPublishDeniedError):
        publish_game(str(tmp_path))


def test_clay_adapter_produces_valid_project(tmp_path):
    if not shutil.which("clay"):
        pytest.skip("clay not installed")
    path = build_game({"genre": "platformer", "rooms": 3}, str(tmp_path))
    assert (pathlib.Path(path) / "clay.json").exists()
