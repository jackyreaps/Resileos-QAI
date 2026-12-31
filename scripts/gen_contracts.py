#!/usr/bin/env python3
"""Check guild-system v0.3 contract constants against the runtime copy."""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from resileos.agents.contracts import (  # noqa: E402
    CREST_MAP,
    MAX_ACTIVE_KEYS,
    SIGNING_KEY_REGISTRY,
    STEP_COSTS,
    TIER_LIMITS,
)

EXPECTED_TIER_LIMITS = {
    "VISITOR": {
        "max_souls": 1,
        "max_party": 1,
        "max_worlds": 0,
        "steps": 50,
        "hdrift": 0,
        "tier_cap": "2d_medallion",
        "obols": 0,
    },
    "COMPANION": {
        "max_souls": 3,
        "max_party": 1,
        "max_worlds": 1,
        "steps": 500,
        "hdrift": 1,
        "tier_cap": "25d_physics",
        "obols": 2,
    },
    "SPECIALIST": {
        "max_souls": 10,
        "max_party": 4,
        "max_worlds": 5,
        "steps": 5000,
        "hdrift": 5,
        "tier_cap": "3d_high_fidelity",
        "obols": 10,
    },
    "ARCHITECT": {
        "max_souls": 50,
        "max_party": 16,
        "max_worlds": 50,
        "steps": 50000,
        "hdrift": 20,
        "tier_cap": "3d_high_fidelity",
        "obols": 50,
    },
}
EXPECTED_STEP_COSTS = {
    "chat_turn": 1,
    "dream_cycle": 5,
    "render_2d": 1,
    "render_25d": 3,
    "render_3d": 5,
    "cinema_sequence": 20,
    "procedural_world": 50,
    "party_step": 2,
    "clay_build": 100,
}
EXPECTED_CREST_MAP = {
    "chiron_verified": "2d_articulated",
    "guild_cleared": "25d_physics",
    "guild_master": "3d_high_fidelity",
}


def _tier_core(row: dict) -> dict:
    return {key: row[key] for key in EXPECTED_TIER_LIMITS["VISITOR"]}


def check() -> list[str]:
    errors: list[str] = []
    if SIGNING_KEY_REGISTRY != "schemas/registry/signing-keys.v1.json":
        errors.append("SIGNING_KEY_REGISTRY mismatch")
    if MAX_ACTIVE_KEYS != 2:
        errors.append("MAX_ACTIVE_KEYS mismatch")
    if STEP_COSTS != EXPECTED_STEP_COSTS:
        errors.append("STEP_COSTS mismatch")
    if CREST_MAP != EXPECTED_CREST_MAP:
        errors.append("CREST_MAP mismatch")
    if set(TIER_LIMITS) != set(EXPECTED_TIER_LIMITS):
        errors.append("TIER_LIMITS tiers mismatch")
    for tier, expected in EXPECTED_TIER_LIMITS.items():
        actual = TIER_LIMITS.get(tier) or {}
        if _tier_core(actual) != expected:
            errors.append(f"TIER_LIMITS[{tier}] mismatch")
    return errors


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="Fail if runtime constants drift")
    args = parser.parse_args(argv)
    errors = check()
    if args.check:
        if errors:
            for item in errors:
                print(item, file=sys.stderr)
            return 1
        print("contracts ok")
        return 0
    print("TIER_LIMITS", TIER_LIMITS)
    print("STEP_COSTS", STEP_COSTS)
    print("CREST_MAP", CREST_MAP)
    return 0 if not errors else 1


if __name__ == "__main__":
    raise SystemExit(main())
