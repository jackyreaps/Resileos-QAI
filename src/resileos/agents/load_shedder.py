"""Scoped auto-pause for compute dispatch.

Over 25% invalid work on a node pauses NEW dispatch to that node only.
When every observed node is over 25% inside a one-hour window, global
dispatch pauses. In-flight work is never cancelled. Resume is always
human; a global resume also needs quorum.
"""
from __future__ import annotations

import time
from typing import Any

from resileos.agents.contracts import (
    LOCKED_INVARIANTS,
    RELIABILITY_PARAMS,
    SOCIAL_CONSENSUS_PARAMS,
    SOCIAL_INVARIANTS,
)


def _pause_threshold() -> float:
    if "pause_invalid_ratio" in RELIABILITY_PARAMS:
        return float(RELIABILITY_PARAMS["pause_invalid_ratio"])
    return float(SOCIAL_CONSENSUS_PARAMS["pause_invalid_ratio"])


def _pause_window() -> float:
    if "pause_window_seconds" in RELIABILITY_PARAMS:
        return float(RELIABILITY_PARAMS["pause_window_seconds"])
    return float(SOCIAL_CONSENSUS_PARAMS["pause_window_seconds"])


def _no_auto_resume() -> bool:
    if "no_auto_resume" in LOCKED_INVARIANTS:
        return bool(LOCKED_INVARIANTS["no_auto_resume"])
    return bool(SOCIAL_INVARIANTS["no_auto_resume"])


class LoadShedder:
    """Deterministic pause of NEW dispatch. In-flight work is never cancelled."""

    def __init__(self) -> None:
        self.reset()

    def reset(self) -> None:
        self._nodes: dict[str, dict[str, Any]] = {}
        self._paused_nodes: set[str] = set()
        self._global_pause = False
        self._reports: list[dict[str, Any]] = []

    def observe_node(
        self,
        node_id: str,
        invalid_ratio: float,
        *,
        now: float | None = None,
    ) -> dict[str, Any]:
        ident = str(node_id or "").strip()
        if not ident:
            raise ValueError("node_id is required")
        stamp = float(time.time() if now is None else now)
        ratio = float(invalid_ratio)
        self._nodes[ident] = {"invalid_ratio": ratio, "observed_at": stamp}
        threshold = _pause_threshold()
        window = _pause_window()
        if ratio > threshold:
            self._paused_nodes.add(ident)
        recent = [
            row
            for row in self._nodes.values()
            if stamp - float(row["observed_at"]) <= window
        ]
        all_breach = (
            bool(self._nodes)
            and len(recent) == len(self._nodes)
            and all(
                float(row["invalid_ratio"]) > threshold
                and stamp - float(row["observed_at"]) <= window
                for row in self._nodes.values()
            )
        )
        if all_breach:
            self._global_pause = True
        report = {
            "node_id": ident,
            "invalid_ratio": ratio,
            "paused_node": ident in self._paused_nodes,
            "paused_global": self._global_pause,
            "new_dispatch_allowed": self.new_dispatch_allowed(ident),
            "in_flight_continues": True,
            "resume": "human",
            "observed_only": True,
        }
        self._reports.append(report)
        return report

    def new_dispatch_allowed(self, node_id: str) -> bool:
        if self._global_pause:
            return False
        return str(node_id) not in self._paused_nodes

    def resume(
        self,
        *,
        human: bool,
        node_id: str | None = None,
        quorum: bool = False,
    ) -> dict[str, Any]:
        if _no_auto_resume() and not human:
            raise PermissionError("resume always requires a human")
        if self._global_pause and node_id is None:
            if not quorum:
                raise PermissionError("global resume requires a human and quorum")
            self._global_pause = False
            self._paused_nodes.clear()
            return {"resumed": "global", "human": True, "quorum": True}
        ident = str(node_id or "").strip()
        if ident:
            self._paused_nodes.discard(ident)
            return {"resumed": ident, "human": True, "scope": "node"}
        raise ValueError("node_id is required unless resuming a global pause")

    def state(self) -> dict[str, Any]:
        return {
            "paused_nodes": sorted(self._paused_nodes),
            "paused_global": self._global_pause,
            "nodes": dict(self._nodes),
            "reports": list(self._reports[-20:]),
            "dispatcher_wired": True,
            "threshold": _pause_threshold(),
            "window_seconds": int(_pause_window()),
        }


_SHEDDER: LoadShedder | None = None


def default_load_shedder() -> LoadShedder:
    global _SHEDDER
    if _SHEDDER is None:
        _SHEDDER = LoadShedder()
    return _SHEDDER


def set_load_shedder(shedder: LoadShedder | None) -> None:
    global _SHEDDER
    _SHEDDER = shedder
