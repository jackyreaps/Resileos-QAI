#!/usr/bin/env python3
"""Empirical unit-economics benchmark for packet and snapshot primitives.

Measures wall-clock latency, throughput, and memory for Golden Spiral
rotation, LALS/ZRC mask/unmask, ChaCha20-Poly1305 seal/open, and
``verify_svm_commitment`` at N in {1K, 10K, 100K, 1M}.

Usage:
    PYTHONPATH=src python scripts/ops/bench_unit_economics.py
    PYTHONPATH=src python scripts/ops/bench_unit_economics.py --smoke
"""
from __future__ import annotations

import argparse
import json
import os
import platform
import resource
import sys
import time
import tracemalloc
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT))

from resileos.security.golden_rotation import (  # noqa: E402
    account_hash,
    key_id,
    prev_checkpoint_hash,
    rotate_key,
)
from resileos.security.lals_zrc_adapter import lals_zrc_mask, lals_zrc_unmask  # noqa: E402
from resileos.security.secure_packet import (  # noqa: E402
    aead_open,
    aead_seal,
    seal_packet,
    verify_svm_commitment,
)

DEFAULT_NS = (1_000, 10_000, 100_000, 1_000_000)
SMOKE_NS = (32,)
PAYLOAD = bytes((i * 17) % 256 for i in range(64))
AEAD_KEY = bytes(range(32))
AEAD_NONCE = bytes(range(12))
AEAD_AAD = b"resileos-unit-economics"
MASK_KEY = b"unit-economics-mask-key"
ROTATE_ROOT = b"unit-economics-rotate-root"


def _cpu_model() -> str:
    try:
        for line in Path("/proc/cpuinfo").read_text(encoding="utf-8").splitlines():
            if line.lower().startswith("model name"):
                return line.split(":", 1)[1].strip()
    except OSError:
        return ""
    return ""


def environment() -> dict:
    return {
        "system": platform.system(),
        "release": platform.release(),
        "machine": platform.machine(),
        "python": platform.python_version(),
        "cpu_count": os.cpu_count(),
        "cpu_model": _cpu_model() or None,
        "payload_bytes": len(PAYLOAD),
    }


def _rss_bytes() -> int:
    usage = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    # Linux reports kilobytes; macOS reports bytes.
    if sys.platform == "darwin":
        return int(usage)
    return int(usage) * 1024


def _time_loop(fn, n: int) -> dict:
    """Time ``n`` calls. Memory is sampled on a short prefix so tracemalloc
    does not inflate the wall-clock measurement of the full batch."""
    rss_before = _rss_bytes()
    started = time.perf_counter()
    for index in range(n):
        fn(index)
    elapsed = time.perf_counter() - started
    rss_after = _rss_bytes()

    sample_n = min(int(n), 256)
    tracemalloc.start()
    for index in range(sample_n):
        fn(index)
    _current, peak = tracemalloc.get_traced_memory()
    tracemalloc.stop()

    ops_per_s = (n / elapsed) if elapsed > 0 else 0.0
    return {
        "n": n,
        "wall_s": elapsed,
        "ops_per_s": ops_per_s,
        "latency_us": (elapsed / n) * 1_000_000 if n else 0.0,
        "tracemalloc_peak_bytes": int(peak),
        "tracemalloc_sample_n": sample_n,
        "rss_before_bytes": rss_before,
        "rss_after_bytes": rss_after,
        "rss_delta_bytes": rss_after - rss_before,
    }


def _prepare() -> dict:
    kid = key_id(ROTATE_ROOT)
    acct = account_hash("bench-account")
    prev = prev_checkpoint_hash(b"bench-checkpoint")
    masked = lals_zrc_mask(PAYLOAD, MASK_KEY)
    sealed = aead_seal(AEAD_KEY, AEAD_NONCE, PAYLOAD, AEAD_AAD)
    packet = seal_packet(
        PAYLOAD,
        AEAD_KEY,
        sequence=1,
        key_id=kid,
        account_hash=acct,
        prev_checkpoint_hash=prev,
        nonce=AEAD_NONCE,
        timestamp_ms=1,
    )
    return {
        "kid": kid,
        "acct": acct,
        "prev": prev,
        "masked": masked,
        "sealed": sealed,
        "packet": packet,
    }


def run_benchmark(ns: tuple[int, ...] | list[int]) -> dict:
    prepared = _prepare()
    kid = prepared["kid"]
    acct = prepared["acct"]
    prev = prepared["prev"]
    masked = prepared["masked"]
    sealed = prepared["sealed"]
    packet = prepared["packet"]

    operations = {
        "golden_rotation": lambda _i: rotate_key(
            ROTATE_ROOT,
            step=_i,
            key_id=kid,
            account_hash=acct,
            prev_checkpoint_hash=prev,
        ),
        "lals_zrc_mask": lambda _i: lals_zrc_mask(PAYLOAD, MASK_KEY),
        "lals_zrc_unmask": lambda _i: lals_zrc_unmask(masked, MASK_KEY),
        "aead_seal": lambda _i: aead_seal(AEAD_KEY, AEAD_NONCE, PAYLOAD, AEAD_AAD),
        "aead_open": lambda _i: aead_open(AEAD_KEY, AEAD_NONCE, sealed, AEAD_AAD),
        "verify_svm_commitment": lambda _i: verify_svm_commitment(packet),
    }

    # Warm the import path and any lazy crypto backend.
    for fn in operations.values():
        fn(0)

    results = []
    for n in ns:
        row = {"n": int(n), "ops": {}}
        for name, fn in operations.items():
            measured = _time_loop(fn, int(n))
            row["ops"][name] = measured
            print(
                f"N={n} {name}: wall_s={measured['wall_s']:.6f} "
                f"ops_per_s={measured['ops_per_s']:.2f} "
                f"latency_us={measured['latency_us']:.3f}",
                file=sys.stderr,
                flush=True,
            )
        results.append(row)
    return {
        "environment": environment(),
        "payload_bytes": len(PAYLOAD),
        "results": results,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--smoke", action="store_true", help="Run a tiny N for tests")
    parser.add_argument(
        "--out",
        default=str(ROOT / "artifacts" / "report_unit_economics.json"),
        help="JSON artifact path",
    )
    args = parser.parse_args(argv)
    ns = SMOKE_NS if args.smoke else DEFAULT_NS
    report = run_benchmark(ns)
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
