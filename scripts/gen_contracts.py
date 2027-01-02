#!/usr/bin/env python3
"""Check guild-system v0.3 contract constants against the runtime copy.

``--apply`` regenerates ``RELIABILITY_PARAMS`` in ``contracts.py`` from a
human-approved dream-tuner payload. Locked invariants are never rewritten.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from resileos.agents.contracts import (  # noqa: E402
    CREST_MAP,
    LOCKED_INVARIANTS,
    MAX_ACTIVE_KEYS,
    RELIABILITY_PARAMS,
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
EXPECTED_INVARIANTS = {
    "subset_check": "12subset9subset3",
    "creator_dedup": True,
    "rslz_gate_table": True,
    "residual_hash_verify": True,
    "ed25519_verify": True,
    "append_only_chain": True,
    "no_auto_resume": True,
    "waist": 36,
    "phi_ranking_only": True,
    "penrose_orientation_only": True,
    "fibonacci_marks": (8, 13),
    "hash_chain": "residual_hash>scene_graph_hash>render_hash",
}
PARAM_KEYS = (
    "settlement_batch_size",
    "merit_decay_ratio",
    "pause_invalid_ratio",
    "pause_window_seconds",
    "anomaly_window_seconds",
    "dream_metrics_days",
    "dream_idle_threshold_min",
    "dream_min_turns",
)
CONTRACTS_PATH = SRC / "resileos" / "agents" / "contracts.py"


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
    if dict(LOCKED_INVARIANTS) != EXPECTED_INVARIANTS:
        errors.append("LOCKED_INVARIANTS mismatch")
    for key in PARAM_KEYS:
        if key not in RELIABILITY_PARAMS:
            errors.append(f"RELIABILITY_PARAMS missing {key}")
    return errors


def _format_params(params: dict) -> str:
    lines = ["RELIABILITY_PARAMS: dict[str, float | int] = {"]
    for key in PARAM_KEYS:
        value = params[key]
        if key in {"merit_decay_ratio", "pause_invalid_ratio"}:
            rendered = f"{float(value):.2f}"
        elif isinstance(value, float) and not float(value).is_integer():
            rendered = repr(float(value))
        else:
            rendered = str(int(value))
        lines.append(f'    "{key}": {rendered},')
    lines.append("}")
    return "\n".join(lines)


def apply_params(params: dict) -> None:
    unknown = [key for key in params if key not in PARAM_KEYS]
    if unknown:
        raise ValueError(f"refusing to write non-parameter keys: {unknown}")
    missing = [key for key in PARAM_KEYS if key not in params]
    if missing:
        raise ValueError(f"approved params missing {missing}")
    text = CONTRACTS_PATH.read_text(encoding="utf-8")
    start = text.index("RELIABILITY_PARAMS: dict[str, float | int] = {")
    end = text.index("}", start) + 1
    updated = text[:start] + _format_params(params) + text[end:]
    if "LOCKED_INVARIANTS" not in updated:
        raise RuntimeError("LOCKED_INVARIANTS block missing after regenerate")
    CONTRACTS_PATH.write_text(updated, encoding="utf-8")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="Fail if runtime constants drift")
    parser.add_argument("--apply", action="store_true", help="Regenerate RELIABILITY_PARAMS from approved JSON")
    parser.add_argument("--from-json", default="", help="Path to a human-approved parameter payload")
    args = parser.parse_args(argv)
    if args.apply:
        if not args.from_json:
            print("--apply requires --from-json", file=sys.stderr)
            return 2
        payload = json.loads(Path(args.from_json).read_text(encoding="utf-8"))
        params = payload.get("params") if isinstance(payload, dict) and "params" in payload else payload
        if not isinstance(params, dict):
            print("approved payload must be an object", file=sys.stderr)
            return 2
        apply_params(params)
        print("contracts regenerated")
        return 0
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
    print("RELIABILITY_PARAMS", RELIABILITY_PARAMS)
    print("LOCKED_INVARIANTS", LOCKED_INVARIANTS)
    return 0 if not errors else 1


if __name__ == "__main__":
    raise SystemExit(main())
