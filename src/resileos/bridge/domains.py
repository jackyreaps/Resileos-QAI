"""Deterministic domain vocabulary tables. Extensible registry."""
from __future__ import annotations

from copy import deepcopy
from typing import Any

TABLES: dict[str, dict[str, dict[Any, str]]] = {
    "game": {
        "genre": {
            "platformer": "pl",
            "puzzle": "pz",
            "rpg": "rpg",
        },
        "physics": {"rapier": "rap", "jolt": "jolt"},
        "export": {"exe": "ex", "apk": "ap", "app": "a2"},
        "style": {"vox": "vox", "papercraft": "pc"},
    },
    "3d": {
        "pbr": {"full": "p1", "basic": "p0"},
        "camera": {"3/4": "34", "top": "tp", "iso": "is"},
    },
    "video": {
        "codec": {"h264": "h4", "h265": "h5", "av1": "a1"},
        "style": {"vox": "vox", "papercraft": "pc"},
    },
}


def register_domain(name: str, table: dict[str, dict[Any, str]]) -> None:
    """Add or replace a domain vocabulary. Reverse maps must stay unique."""
    TABLES[name] = deepcopy(table)


def table_for(domain: str) -> dict[str, dict[Any, str]]:
    return TABLES.get(domain, {})


def reverse_table(domain: str) -> dict[str, dict[str, Any]]:
    """code → original value, per field. Deterministic."""
    rev: dict[str, dict[str, Any]] = {}
    for field, mapping in table_for(domain).items():
        field_rev: dict[str, Any] = {}
        for original, code in mapping.items():
            if code in field_rev and field_rev[code] != original:
                raise ValueError(
                    f"domain {domain!r} field {field!r} maps two values to {code!r}"
                )
            field_rev[str(code)] = original
        rev[field] = field_rev
    return rev
