# Pricing and unit economics

Empirical hardware cost floor for the packet and snapshot primitives
that sit under `.rslz` portable state. List prices and state-step / HDRIFT quotas live in
`src/resileos/config/tiers.py`. The public `/pricing` page reads those
same figures. Stripe Price IDs come from environment variables.

This document records one measured run. It is not a hosted-API sample
and not a quote for another machine.

## Measurement

Command, from the repo root:

```bash
PYTHONPATH=src python3 scripts/ops/bench_unit_economics.py \
  --out artifacts/report_unit_economics.json
```

Raw output: [`artifacts/report_unit_economics.json`](../artifacts/report_unit_economics.json).

| Field | Value |
|---|---|
| Date | 2026-12-26 |
| System | Linux 6.12.120+ x86_64 |
| Python | 3.12.3 |
| CPU | Intel(R) Xeon(R) Processor, 4 CPUs |
| Payload | 64 bytes per operation |
| Batch sizes N | 1,000 / 10,000 / 100,000 / 1,000,000 |
| AEAD backend | `cryptography` ChaCha20-Poly1305 if importable, else the stdlib RFC 8439 path in `secure_packet.py` |

Each row is wall-clock time for N serial calls of one primitive.
Throughput is `N / wall_s`. Per-op latency is `wall_s / N`. Memory
peaks are `tracemalloc` over a 256-call sample taken after the timed
batch, so the allocator probe does not inflate the wall clock. RSS is
the process high-water mark from `resource.getrusage`.

## Measured latency, throughput, and memory

### N = 1,000

| Primitive | Wall (s) | Ops/s | Latency (µs) | tracemalloc peak (bytes) | RSS after (bytes) |
|---|---:|---:|---:|---:|---:|
| Golden Spiral `rotate_key` | 0.008430 | 118628.07 | 8.430 | 918 | 40833024 |
| `lals_zrc_mask` | 0.063577 | 15728.95 | 63.577 | 2465 | 40833024 |
| `lals_zrc_unmask` | 0.082246 | 12158.60 | 82.246 | 2658 | 40833024 |
| ChaCha20-Poly1305 seal | 0.013287 | 75260.74 | 13.287 | 43361 | 41095168 |
| ChaCha20-Poly1305 open | 0.012487 | 80085.45 | 12.487 | 53427 | 41095168 |
| `verify_svm_commitment` | 0.015611 | 64057.99 | 15.611 | 1485 | 41095168 |

### N = 10,000

| Primitive | Wall (s) | Ops/s | Latency (µs) | tracemalloc peak (bytes) | RSS after (bytes) |
|---|---:|---:|---:|---:|---:|
| Golden Spiral `rotate_key` | 0.101700 | 98328.77 | 10.170 | 918 | 41226240 |
| `lals_zrc_mask` | 0.626937 | 15950.56 | 62.694 | 2465 | 41226240 |
| `lals_zrc_unmask` | 0.845104 | 11832.87 | 84.510 | 2658 | 41226240 |
| ChaCha20-Poly1305 seal | 0.133310 | 75012.93 | 13.331 | 51102 | 41226240 |
| ChaCha20-Poly1305 open | 0.123407 | 81032.85 | 12.341 | 56718 | 41226240 |
| `verify_svm_commitment` | 0.152805 | 65442.89 | 15.280 | 1485 | 41226240 |

### N = 100,000

| Primitive | Wall (s) | Ops/s | Latency (µs) | tracemalloc peak (bytes) | RSS after (bytes) |
|---|---:|---:|---:|---:|---:|
| Golden Spiral `rotate_key` | 0.792569 | 126172.03 | 7.926 | 918 | 41226240 |
| `lals_zrc_mask` | 6.284010 | 15913.41 | 62.840 | 2465 | 41226240 |
| `lals_zrc_unmask` | 9.710130 | 10298.52 | 97.101 | 2658 | 41226240 |
| ChaCha20-Poly1305 seal | 1.289709 | 77536.90 | 12.897 | 56542 | 41226240 |
| ChaCha20-Poly1305 open | 1.232112 | 81161.42 | 12.321 | 56627 | 41226240 |
| `verify_svm_commitment` | 1.523446 | 65640.65 | 15.234 | 1485 | 41226240 |

### N = 1,000,000

| Primitive | Wall (s) | Ops/s | Latency (µs) | tracemalloc peak (bytes) | RSS after (bytes) |
|---|---:|---:|---:|---:|---:|
| Golden Spiral `rotate_key` | 8.670820 | 115329.35 | 8.671 | 918 | 41226240 |
| `lals_zrc_mask` | 78.582874 | 12725.42 | 78.583 | 2465 | 41226240 |
| `lals_zrc_unmask` | 99.867557 | 10013.26 | 99.868 | 2658 | 41226240 |
| ChaCha20-Poly1305 seal | 17.650178 | 56656.65 | 17.650 | 56718 | 41226240 |
| ChaCha20-Poly1305 open | 13.954615 | 71660.88 | 13.955 | 56627 | 41226240 |
| `verify_svm_commitment` | 19.490288 | 51307.61 | 19.490 | 1485 | 41226240 |

At N = 1,000,000 the process RSS settled at 41,226,240 bytes. The
pure-Python LALS/ZRC mask and unmask dominate wall time. Golden Spiral
rotation is the cheapest primitive in this run.

## Hardware cost-floor tables

The cost floor converts the measured N = 1,000,000 wall times into
dollars with one labeled public list price. The VM that produced the
timings has 4 vCPUs. A comparable public instance is AWS `c6i.xlarge`
(4 vCPU, 8 GiB). The on-demand Linux price used here is **$0.17 per
hour**, as listed for `c6i.xlarge` on
[Vantage](https://instances.vantage.sh/aws/ec2/c6i.xlarge) and updated
2026-12-26. That dollar rate is a public list price, not a measurement
of this VM's bill.

Formula, using the measured 1,000,000-op wall time `W`:

```
cpu_hours_per_million = W / 3600
usd_per_million       = cpu_hours_per_million * 0.17
usd_per_op            = usd_per_million / 1_000_000
```

| Primitive | Measured W at N=1e6 (s) | CPU-hours / million | USD / million ops | USD / op |
|---|---:|---:|---:|---:|
| Golden Spiral `rotate_key` | 8.670820 | 0.002408561 | 0.00040946 | 4.09e-10 |
| `lals_zrc_mask` | 78.582874 | 0.021828576 | 0.00371086 | 3.71e-09 |
| `lals_zrc_unmask` | 99.867557 | 0.027740988 | 0.00471597 | 4.72e-09 |
| ChaCha20-Poly1305 seal | 17.650178 | 0.004902827 | 0.00083348 | 8.33e-10 |
| ChaCha20-Poly1305 open | 13.954615 | 0.003876282 | 0.00065897 | 6.59e-10 |
| `verify_svm_commitment` | 19.490288 | 0.005413969 | 0.00092037 | 9.20e-10 |

A serial mask + seal + SVM verify path, summing the three independent
1,000,000-op wall times, is 115.723340 s, or **$0.00546471 per million**
of those combined packets on the labeled $0.17/hour floor. Summing all
six primitives is 238.216332 s, or **$0.01124910 per million**.

These floors cover CPU time for the measured primitives only. They do
not include storage, egress, support, or the placeholder subscription
prices in the tier table.

## Tier quotas used by metering

`state_steps` and `hdrift_escalations` are metered in process against
`src/resileos/config/tiers.py`. Exhausted quotas return HTTP 429 with a
human-readable message and a telemetry receipt.

| Tier | State steps | Period | HDRIFT escalations | Period |
|---|---:|---|---:|---|
| FREE | 500 | day | 15 | day |
| PLUS | 20000 | month | 600 | month |
| TOPUP_10 credit pack | 25000 | non-expiring | 500 | non-expiring |
| PRO_API | 100000 | month | 2500 | month |
| ENTERPRISE | unlimited | reserved | unlimited | sla |

Environment variables `RESILEOS_TIER_<TIER>_STATE_STEPS` and
`RESILEOS_TIER_<TIER>_HDRIFT_ESCALATIONS` override the numeric quotas.
