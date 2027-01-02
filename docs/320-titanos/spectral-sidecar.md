---
doc: RES-346
title: Spectral sidecar beside Titanos
status: implemented
depends_on: [RES-320, RES-324, RES-325, RES-332]
---

# Spectral sidecar

The sidecar lives in `src/resileos/spectral/`. It measures beside
Titanos. It does not add a Kin, and it does not replace Zeus, Hermes,
Apollo, Eat, or the cascade address.

| Packet path | Repo path |
|---|---|
| `resileos_qai/spectral/types_and_proxy.py` | `src/resileos/spectral/types_and_proxy.py` |
| `resileos_qai/spectral/perception.py` | `src/resileos/spectral/perception.py` |
| `resileos_qai/spectral/crawlers.py` | `src/resileos/spectral/crawlers.py` |
| `resileos_qai/spectral/operator_and_temporal.py` | `src/resileos/spectral/operator_and_temporal.py` |
| `resileos_qai/spectral/quorum_and_routes.py` | `src/resileos/spectral/quorum.py`, `src/resileos/spectral/routes.py` |
| `resileos_qai/spectral/chiral_shtuka.py` | `src/resileos/spectral/chiral_shtuka.py` |
| `tests/test_spectral_bridge.py` | `tests/test_spectral_bridge.py` |

## Names reused from the suite

- Frames `(3, 5, 9, 12)` and `phi_address` come from `cascade_address`.
- The waist is `WAIST = 36`.
- `PHI` comes from `suite_constants`.
- Weyl carriers use `ω_k = 2π · frac(k · φ)`, the same formula as `BandCarriers`.
- Titanos `ask` still returns `Answer`. The read view maps `ACCEPTED`,
  `ABSTAINED`, and `CONFLICT`. `CANDIDATE` maps to `SCAFFOLD`.
- Eat remains the live write filter. `/api/v1/spectral/zeus/commit` is
  the only spectral route that receives a learn callable, and `app.py`
  binds that callable through `eat_and_learn`.

## Safety

- `TitanosReadView` exposes `ask` only.
- TREE `verified` is local expansion permission, not world truth.
- Muse slices stay unverified.
- Dream replay does not call `learn`.
- Query-time `as_of` is not copied into `valid_from`.

Routes: `/api/v1/spectral/status`, `/crawl/step`, `/crawl/http`,
`/context/compact`, `/temporal/*`, `/zeus/commit`. Crawl slices enter
the dormancy channel so dream replay has a ledger. A rejected Eat
decision returns 422 and does not write. Perception and chiral
grafting stay callable from `resileos.spectral`; they have no HTTP
route in the packets. Pages proxies `/api/v1/spectral/*` to the
FastAPI host. HTTP crawl honors robots.txt, times out, and tags every
page `UNVERIFIED_EXTERNAL`.

HTTP crawl keeps the crawler fail-closed necessity default, so a
Titanos `ACCEPTED` hop parks as `SCAFFOLD` until a caller supplies a
necessity audit in process.
