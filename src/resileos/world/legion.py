"""Legions: M hubs in one social sector. Thresholds tighten with scope."""
from __future__ import annotations

from typing import Any

from resileos.agents.contracts import SOCIAL_CONSENSUS_PARAMS
from resileos.storage.rslz_gate import default_gate_store, write
from resileos.world.consensus import (
    SCOPE_GLOBAL,
    SCOPE_LEGION,
    default_consensus_store,
    observe_patterns,
)

LEGION_SECTORS = ("cinema", "code", "world", "open")


class LegionError(ValueError):
    """Raised when a legion mutation is refused."""


class LegionRegistry:
    def __init__(self) -> None:
        self.reset()

    def reset(self) -> None:
        self._members: dict[str, set[str]] = {sector: set() for sector in LEGION_SECTORS}

    def join(self, sector: str, hub_id: str) -> dict[str, Any]:
        name = str(sector or "").strip()
        hub = str(hub_id or "").strip()
        if name not in LEGION_SECTORS:
            raise LegionError("unknown legion")
        if not hub:
            raise LegionError("hub_id is required")
        self._members[name].add(hub)
        payload = {"sector": name, "hubs": sorted(self._members[name]), "hub_id": hub}
        write(f"legion:{name}", "social:legion", hub, payload, "legion", user_approved=True)
        return payload

    def leave(self, sector: str, hub_id: str) -> dict[str, Any]:
        name = str(sector or "").strip()
        hub = str(hub_id or "").strip()
        if name not in LEGION_SECTORS:
            raise LegionError("unknown legion")
        self._members[name].discard(hub)
        payload = {"sector": name, "hubs": sorted(self._members[name]), "hub_id": hub, "left": True}
        write(f"legion:{name}", "social:legion", f"left:{hub}", payload, "legion", user_approved=True)
        return payload

    def info(self, sector: str) -> dict[str, Any]:
        name = str(sector or "").strip()
        if name not in LEGION_SECTORS:
            raise LegionError("unknown legion")
        stored = default_gate_store().facts(f"legion:{name}", "social:legion")
        hubs = set(self._members[name])
        for value in stored.values():
            if isinstance(value, dict) and value.get("hub_id") and not value.get("left"):
                hubs.add(str(value["hub_id"]))
        return {
            "sector": name,
            "hubs": sorted(hubs),
            "hub_count": len(hubs),
            "badge": f"{name.title()} Legion",
            "threshold_hubs": int(SOCIAL_CONSENSUS_PARAMS["legion_n"]),
            "threshold_confidence": float(SOCIAL_CONSENSUS_PARAMS["legion_confidence"]),
        }

    def observe_legion(
        self,
        sector: str,
        hub_patterns: list[dict[str, Any]],
        *,
        now: float | None = None,
    ) -> dict[str, Any]:
        info = self.info(sector)
        observations = []
        for row in hub_patterns:
            observations.append(
                {
                    "hub_id": row.get("hub_id") or row.get("scope_id"),
                    "soul_id": row.get("soul_id") or row.get("hub_id"),
                    "param": row.get("param"),
                    "value": row.get("value"),
                    "confidence": row.get("confidence"),
                    "converged_at": row.get("converged_at") or row.get("promoted_at") or 0.0,
                }
            )
        result = observe_patterns(
            observations,
            scope=SCOPE_LEGION,
            scope_id=sector,
            eligible_count=max(info["hub_count"], 1),
            now=now,
            independence_key="hub_id",
        )
        default_consensus_store().write_patterns(f"legion:{sector}", result, source="consensus")
        return result

    def observe_global(
        self,
        legion_patterns: list[dict[str, Any]],
        *,
        now: float | None = None,
    ) -> dict[str, Any]:
        observations = []
        for row in legion_patterns:
            observations.append(
                {
                    "legion": row.get("legion") or row.get("scope_id"),
                    "hub_id": row.get("hub_id") or row.get("scope_id"),
                    "soul_id": row.get("soul_id") or row.get("legion"),
                    "param": row.get("param"),
                    "value": row.get("value"),
                    "confidence": row.get("confidence"),
                    "converged_at": row.get("converged_at") or row.get("promoted_at") or 0.0,
                }
            )
        eligible = len({str(row.get("legion") or row.get("scope_id") or "") for row in legion_patterns})
        result = observe_patterns(
            observations,
            scope=SCOPE_GLOBAL,
            scope_id="global",
            eligible_count=max(eligible, 1),
            now=now,
            independence_key="legion",
        )
        default_consensus_store().write_patterns("legion:global", result, source="consensus")
        return result


_LEGIONS: LegionRegistry | None = None


def default_legion_registry() -> LegionRegistry:
    global _LEGIONS
    if _LEGIONS is None:
        _LEGIONS = LegionRegistry()
    return _LEGIONS


def set_legion_registry(registry: LegionRegistry | None) -> None:
    global _LEGIONS
    _LEGIONS = registry
