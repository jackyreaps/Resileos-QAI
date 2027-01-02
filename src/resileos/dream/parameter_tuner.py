"""Seven-day dream-cycle parameter tuner.

Metrics collect for seven days, then a report, then a suggestion.
A human must approve. Approval regenerates ``contracts.py`` through
``scripts/gen_contracts.py``. Parameters may move. Locked invariants
never do.
"""
from __future__ import annotations

import copy
import time
from typing import Any

from resileos.agents.contracts import LOCKED_INVARIANTS, RELIABILITY_PARAMS
from resileos.storage.rslz_gate import write

TUNER_HUB = "dream:tuner"
TUNER_NS = "dream:"
TUNER_SOURCE = "dream_tuner"

TUNABLE = frozenset(RELIABILITY_PARAMS)


class InvariantLocked(PermissionError):
    """Raised when a suggestion tries to rewrite a locked invariant."""


class ParameterTuner:
    def __init__(self) -> None:
        self.reset()

    def reset(self) -> None:
        self._metrics: list[dict[str, Any]] = []
        self._suggestions: dict[str, dict[str, Any]] = {}
        self._approved: dict[str, Any] | None = None

    def record_metric(self, name: str, value: float, *, now: float | None = None) -> dict[str, Any]:
        stamp = float(time.time() if now is None else now)
        row = {"name": str(name), "value": float(value), "observed_at": stamp}
        self._metrics.append(row)
        write(TUNER_HUB, TUNER_NS, f"metric:{int(stamp * 1000)}:{name}", row, TUNER_SOURCE)
        return row

    def _window(self, now: float) -> list[dict[str, Any]]:
        days = float(RELIABILITY_PARAMS["dream_metrics_days"])
        horizon = days * 86400.0
        return [row for row in self._metrics if now - float(row["observed_at"]) <= horizon]

    def report(self, *, now: float | None = None) -> dict[str, Any]:
        stamp = float(time.time() if now is None else now)
        rows = self._window(stamp)
        by_name: dict[str, list[float]] = {}
        for row in rows:
            by_name.setdefault(str(row["name"]), []).append(float(row["value"]))
        summary = {
            name: {
                "count": len(values),
                "mean": (sum(values) / len(values)) if values else 0.0,
                "max": max(values) if values else 0.0,
            }
            for name, values in by_name.items()
        }
        payload = {
            "days": int(RELIABILITY_PARAMS["dream_metrics_days"]),
            "samples": len(rows),
            "summary": summary,
            "params": dict(RELIABILITY_PARAMS),
            "invariants": copy.deepcopy(LOCKED_INVARIANTS),
            "generated_at": stamp,
            "ready": bool(rows) and (stamp - min(float(r["observed_at"]) for r in rows) >= 0),
        }
        write(TUNER_HUB, TUNER_NS, f"report:{int(stamp)}", payload, TUNER_SOURCE)
        return payload

    def suggest(self, *, now: float | None = None) -> dict[str, Any]:
        report = self.report(now=now)
        proposed = dict(RELIABILITY_PARAMS)
        abstain_rate = float((report["summary"].get("abstain_rate") or {}).get("mean") or 0.0)
        invalid_rate = float((report["summary"].get("invalid_ratio") or {}).get("mean") or 0.0)
        if abstain_rate > 0.2:
            proposed["dream_idle_threshold_min"] = max(5, int(proposed["dream_idle_threshold_min"]) - 1)
            proposed["anomaly_window_seconds"] = int(proposed["anomaly_window_seconds"])
        if invalid_rate > 0.15:
            proposed["pause_invalid_ratio"] = min(0.4, float(proposed["pause_invalid_ratio"]))
        suggestion_id = f"sug:{int(report['generated_at'])}"
        suggestion = {
            "id": suggestion_id,
            "status": "pending_human",
            "report": report,
            "proposed": proposed,
            "plain": "These are parameter suggestions only. Locked invariants stay unchanged until a person approves.",
            "invariants_locked": True,
        }
        self._suggestions[suggestion_id] = suggestion
        write(TUNER_HUB, TUNER_NS, suggestion_id, suggestion, TUNER_SOURCE)
        return suggestion

    def approve(
        self,
        suggestion_id: str,
        *,
        human: bool,
        overrides: dict[str, Any] | None = None,
        apply: bool = True,
    ) -> dict[str, Any]:
        if not human:
            raise PermissionError("parameter changes require a human approval")
        suggestion = self._suggestions.get(str(suggestion_id))
        if suggestion is None:
            raise KeyError(f"unknown suggestion {suggestion_id}")
        proposed = dict(suggestion["proposed"])
        if overrides:
            for key, value in overrides.items():
                if key in LOCKED_INVARIANTS or key not in TUNABLE:
                    raise InvariantLocked(f"{key} is not a tunable parameter")
                proposed[key] = value
        for key in proposed:
            if key not in TUNABLE:
                raise InvariantLocked(f"{key} is not a tunable parameter")
        approved = {
            "id": suggestion_id,
            "status": "approved",
            "params": proposed,
            "invariants": copy.deepcopy(LOCKED_INVARIANTS),
            "human": True,
        }
        self._approved = approved
        suggestion["status"] = "approved"
        write(TUNER_HUB, TUNER_NS, f"approved:{suggestion_id}", approved, TUNER_SOURCE)
        if apply:
            self._regenerate_contracts(approved)
        return approved

    def _regenerate_contracts(self, approved: dict[str, Any]) -> None:
        import json
        import subprocess
        import sys
        import tempfile
        from pathlib import Path

        root = Path(__file__).resolve().parents[3]
        script = root / "scripts" / "gen_contracts.py"
        with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False, encoding="utf-8") as handle:
            json.dump({"params": approved["params"], "human": True}, handle)
            payload_path = handle.name
        proc = subprocess.run(
            [sys.executable, str(script), "--apply", "--from-json", payload_path],
            cwd=str(root),
            capture_output=True,
            text=True,
            check=False,
        )
        Path(payload_path).unlink(missing_ok=True)
        if proc.returncode != 0:
            raise RuntimeError(proc.stderr or proc.stdout or "contracts regenerate failed")
        approved["regenerated"] = True
        approved["gen_contracts"] = (proc.stdout or "").strip()

    def approved_params(self) -> dict[str, Any] | None:
        return copy.deepcopy(self._approved)

    def status(self) -> dict[str, Any]:
        return {
            "metrics": len(self._metrics),
            "suggestions": list(self._suggestions.values())[-8:],
            "approved": self._approved,
            "params": dict(RELIABILITY_PARAMS),
            "invariants": copy.deepcopy(LOCKED_INVARIANTS),
        }


_TUNER: ParameterTuner | None = None


def default_tuner() -> ParameterTuner:
    global _TUNER
    if _TUNER is None:
        _TUNER = ParameterTuner()
    return _TUNER


def set_tuner(tuner: ParameterTuner | None) -> None:
    global _TUNER
    _TUNER = tuner
