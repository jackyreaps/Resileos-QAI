"""Smoke test for the unit-economics benchmark harness."""
from __future__ import annotations

import json
from pathlib import Path

import importlib.util

_SPEC = importlib.util.spec_from_file_location(
    "bench_unit_economics",
    Path(__file__).resolve().parents[1] / "scripts" / "ops" / "bench_unit_economics.py",
)
_MOD = importlib.util.module_from_spec(_SPEC)
assert _SPEC.loader is not None
_SPEC.loader.exec_module(_MOD)
run_benchmark = _MOD.run_benchmark


def test_benchmark_smoke_measures_all_primitives(tmp_path):
    report = run_benchmark((8,))
    assert report["payload_bytes"] == 64
    assert report["results"][0]["n"] == 8
    ops = report["results"][0]["ops"]
    for name in (
        "golden_rotation",
        "lals_zrc_mask",
        "lals_zrc_unmask",
        "aead_seal",
        "aead_open",
        "verify_svm_commitment",
    ):
        row = ops[name]
        assert row["n"] == 8
        assert row["wall_s"] >= 0.0
        assert row["ops_per_s"] > 0.0
        assert row["latency_us"] > 0.0
        assert row["tracemalloc_peak_bytes"] >= 0
        assert row["tracemalloc_sample_n"] == 8
    out = tmp_path / "report.json"
    out.write_text(json.dumps(report), encoding="utf-8")
    loaded = json.loads(Path(out).read_text(encoding="utf-8"))
    assert loaded["results"][0]["ops"]["golden_rotation"]["n"] == 8
