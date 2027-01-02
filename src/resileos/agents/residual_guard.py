"""Residual defense: ABSTAIN on incomplete hashes, report 15-minute anomalies.

Builds on the Genesis ABSTAIN gate. Invented structure, missing residual
hashes, and hash-chain breaks stay fail-closed. Anomalies are stored
through ``rslz_gate.write``. When the self-improvement queue is present
they also land in the ``improve:`` namespace; otherwise a local hook
keeps the same payload for a later merge.
"""
from __future__ import annotations

import time
from typing import Any, Callable

from resileos.agents.contracts import LOCKED_INVARIANTS, RELIABILITY_PARAMS
from resileos.kin.world_verify import verify_render
from resileos.storage.rslz_gate import write
from resileos.studio.world.provenance import require_residual_hash
from resileos.visual.upscale_policy import validate_upscale

GUARD_HUB = "guard:residual"
GUARD_NS = "guard:"
GUARD_SOURCE = "residual_guard"

ImproveHook = Callable[[dict[str, Any]], dict[str, Any] | None]


def subset_check(frame_sets: dict[int, set[Any]] | None) -> bool:
    """Locked 12 ⊂ 9 ⊂ 3 detail check."""
    if LOCKED_INVARIANTS["subset_check"] != "12subset9subset3":
        return False
    frames = frame_sets or {}
    kept_12 = set(frames.get(12) or ())
    kept_9 = set(frames.get(9) or ())
    kept_3 = set(frames.get(3) or ())
    return kept_12 <= kept_9 <= kept_3


def hash_chain_ok(residual_hash: str, scene_graph_hash: str, render_hash: str) -> bool:
    if LOCKED_INVARIANTS["hash_chain"] != "residual_hash>scene_graph_hash>render_hash":
        return False
    return all(str(item or "").strip() for item in (residual_hash, scene_graph_hash, render_hash))


def _default_improve_hook(anomaly: dict[str, Any]) -> dict[str, Any] | None:
    try:
        from resileos.improve.queue import default_queue
    except ImportError:
        return None
    return default_queue().submit(
        {
            "title": str(anomaly.get("title") or "Residual guard anomaly"),
            "summary": str(anomaly.get("summary") or anomaly.get("reason") or ""),
            "where": "residual_guard",
            "kind": "bug",
            "class": "bug",
            "source": "residual_guard",
            "fingerprint": str(anomaly.get("fingerprint") or ""),
        }
    )


class ResidualGuard:
    def __init__(self, *, improve_hook: ImproveHook | None = None) -> None:
        self._improve_hook = improve_hook if improve_hook is not None else _default_improve_hook
        self.reset()

    def reset(self) -> None:
        self._events: list[dict[str, Any]] = []
        self._hook_log: list[dict[str, Any]] = []

    def inspect(
        self,
        *,
        residual_hash: str | None,
        residual: dict[str, Any] | None = None,
        rendered: dict[str, Any] | None = None,
        scene_graph_hash: str = "",
        render_hash: str = "",
        frame_sets: dict[int, set[Any]] | None = None,
        packet: Any = None,
        graph: Any = None,
        result: Any = None,
        tier: str = "2d_medallion",
        now: float | None = None,
    ) -> dict[str, Any]:
        stamp = float(time.time() if now is None else now)
        reasons: list[str] = []
        status = "OK"
        try:
            digest = require_residual_hash(residual_hash)
        except ValueError as exc:
            digest = ""
            reasons.append(str(exc))
            status = "ABSTAIN"
        if digest and LOCKED_INVARIANTS["residual_hash_verify"] and residual:
            for node in (residual.get("nodes") or {}).values() if isinstance(residual.get("nodes"), dict) else residual.get("nodes") or []:
                node_hash = ""
                if isinstance(node, dict):
                    node_hash = str(node.get("residual_hash") or digest)
                if node_hash and node_hash != digest:
                    reasons.append("residual_hash_mismatch")
                    status = "ABSTAIN"
                    break
        if rendered is not None and residual is not None:
            if not validate_upscale(residual, rendered, tier):
                reasons.append("invented_structure")
                status = "ABSTAIN"
        if scene_graph_hash or render_hash:
            if not hash_chain_ok(digest, scene_graph_hash, render_hash):
                reasons.append("hash_chain_break")
                status = "ABSTAIN"
        if frame_sets is not None and not subset_check(frame_sets):
            reasons.append("subset_check_failed")
            status = "ABSTAIN"
        if packet is not None and graph is not None and result is not None and digest:
            ok, errs = verify_render(packet, graph, result, residual_hash=digest)
            if not ok:
                reasons.extend(errs)
                status = "ABSTAIN"
        report = {
            "status": status,
            "gate": "ABSTAIN" if status == "ABSTAIN" else "OK",
            "residual_hash": digest,
            "reasons": reasons,
            "observed_at": stamp,
            "window_seconds": int(RELIABILITY_PARAMS["anomaly_window_seconds"]),
        }
        self._events.append(report)
        write(GUARD_HUB, GUARD_NS, f"inspect:{int(stamp * 1000)}", report, GUARD_SOURCE)
        if status == "ABSTAIN":
            self.report_anomaly(
                {
                    "title": "Residual guard abstained",
                    "summary": "; ".join(reasons) or "incomplete residual",
                    "reason": reasons[0] if reasons else "abstain",
                    "fingerprint": digest or "missing-residual",
                    "observed_at": stamp,
                }
            )
        return report

    def report_anomaly(self, anomaly: dict[str, Any], *, now: float | None = None) -> dict[str, Any]:
        stamp = float(time.time() if now is None else now)
        row = dict(anomaly)
        row["observed_at"] = stamp
        row["window_seconds"] = int(RELIABILITY_PARAMS["anomaly_window_seconds"])
        write(
            GUARD_HUB,
            GUARD_NS,
            f"anomaly:{int(stamp * 1000)}",
            row,
            GUARD_SOURCE,
        )
        hooked = self._improve_hook(row)
        hook_row = {
            "queued": hooked is not None,
            "improve_present": hooked is not None,
            "payload": row,
            "result": hooked,
        }
        if hooked is None:
            hook_row["hook"] = "improve_queue_absent"
            hook_row["plain"] = "Self-improvement queue is not on this build. The anomaly is stored on the guard log."
        self._hook_log.append(hook_row)
        return hook_row

    def temporal_report(self, *, now: float | None = None) -> dict[str, Any]:
        stamp = float(time.time() if now is None else now)
        window = float(RELIABILITY_PARAMS["anomaly_window_seconds"])
        recent = [row for row in self._events if stamp - float(row.get("observed_at") or 0) <= window]
        abstain = [row for row in recent if row.get("status") == "ABSTAIN"]
        report = {
            "window_seconds": int(window),
            "window_minutes": int(window // 60),
            "events": len(recent),
            "abstain": len(abstain),
            "ok": len(recent) - len(abstain),
            "anomaly": bool(abstain),
            "recent": recent[-20:],
            "generated_at": stamp,
        }
        write(GUARD_HUB, GUARD_NS, f"temporal:{int(stamp)}", report, GUARD_SOURCE)
        if report["anomaly"]:
            self.report_anomaly(
                {
                    "title": "15-minute residual defense anomaly",
                    "summary": f"{len(abstain)} ABSTAIN event(s) in the last {int(window // 60)} minutes.",
                    "reason": "temporal_abstain_burst",
                    "fingerprint": f"temporal:{int(stamp // window)}",
                    "observed_at": stamp,
                },
                now=stamp,
            )
        return report

    def status(self) -> dict[str, Any]:
        return {
            "events": len(self._events),
            "hooks": list(self._hook_log[-12:]),
            "latest": self._events[-1] if self._events else None,
            "window_seconds": int(RELIABILITY_PARAMS["anomaly_window_seconds"]),
        }


_GUARD: ResidualGuard | None = None


def default_guard() -> ResidualGuard:
    global _GUARD
    if _GUARD is None:
        _GUARD = ResidualGuard()
    return _GUARD


def set_guard(guard: ResidualGuard | None) -> None:
    global _GUARD
    _GUARD = guard
