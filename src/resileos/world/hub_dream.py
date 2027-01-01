"""Hub cross-pollination dream. Extends Packet 1 idle/manual dream cycles.

Reads contributing Souls, observes independent convergence, and writes
hub defaults as unsigned candidates. Never calls learn. Never writes
another Soul's LEARNED_STRUCTURAL skills. Parameter changes are
suggestions only.
"""
from __future__ import annotations

import time
from typing import Any, Mapping

from resileos.agents.contracts import SOCIAL_CONSENSUS_PARAMS
from resileos.agents.contributor_standing import default_contributor_standing
from resileos.agents.moniker import default_moniker_registry
from resileos.agents.schemas import CANDIDATE_DREAM
from resileos.agents.soul_store import default_soul_store
from resileos.agents.styx_ferry import StyxFerryBoundary
from resileos.storage.rslz_gate import write
from resileos.storage.rslz_store import default_store
from resileos.world.consensus import (
    SCOPE_HUB,
    default_consensus_store,
    observe_patterns,
    suggest_parameter_change,
)


class HubDream:
    def __init__(self, ferry: StyxFerryBoundary | None = None) -> None:
        self.ferry = ferry if ferry is not None else default_soul_store().ferry
        self._recipes: dict[tuple[str, str], list[dict[str, Any]]] = {}
        self._hades: dict[str, list[dict[str, Any]]] = {}

    def reset(self) -> None:
        self._recipes.clear()
        self._hades.clear()

    def record_recipe(
        self,
        hub_id: str,
        soul_id: str,
        *,
        param: str,
        value: Any,
        confidence: float,
        converged_at: float | None = None,
        owner_id: str | None = None,
    ) -> dict[str, Any]:
        hub = str(hub_id or "").strip() or "anon"
        soul = str(soul_id or "").strip()
        if owner_id:
            default_contributor_standing().bind_soul(soul, owner_id)
        row = {
            "hub_id": hub,
            "soul_id": soul,
            "param": str(param),
            "value": value,
            "confidence": float(confidence),
            "converged_at": float(time.time() if converged_at is None else converged_at),
            "attestation": CANDIDATE_DREAM,
        }
        self._recipes.setdefault((hub, soul), []).append(row)
        return row

    def record_hades_lesson(self, soul_id: str, lesson: Mapping[str, Any]) -> None:
        self._hades.setdefault(str(soul_id), []).append(dict(lesson))

    def _visible_recipes(self, hub_id: str) -> tuple[list[dict[str, Any]], list[dict[str, Any]], int]:
        registry = default_moniker_registry()
        standing = default_contributor_standing()
        observations: list[dict[str, Any]] = []
        evidence: list[dict[str, Any]] = []
        eligible_owners: set[str] = set()
        souls = {soul for (hub, soul) in self._recipes if hub == hub_id}
        souls.update(row.soul_id for row in registry.list_hub(hub_id))
        for soul_id in sorted(souls):
            moniker = registry.get(hub_id, soul_id)
            share_group = moniker.share_group if moniker is not None else "contribute"
            if share_group == "private":
                continue
            if not standing.counts_as_supporter(soul_id):
                continue
            eligible_owners.add(standing.owner_of(soul_id))
            recipes = list(self._recipes.get((hub_id, soul_id), []))
            if not recipes:
                recipes.extend(self._recipes_from_store(hub_id, soul_id))
            for recipe in recipes:
                conf = float(recipe.get("confidence") or 0.0)
                if share_group == "contribute" and conf < float(SOCIAL_CONSENSUS_PARAMS["hub_confidence"]):
                    continue
                observations.append(dict(recipe))
            if share_group == "open":
                evidence.extend(self._scrubbed_hades(soul_id))
        return observations, evidence, len(eligible_owners)

    def _recipes_from_store(self, hub_id: str, soul_id: str) -> list[dict[str, Any]]:
        rows: list[dict[str, Any]] = []
        store = default_store()
        for item in store.active_items(hub_id, "visual"):
            params = item.get("parameters") or {}
            for param, value in params.items():
                rows.append(
                    {
                        "hub_id": hub_id,
                        "soul_id": soul_id,
                        "param": str(param),
                        "value": value,
                        "confidence": float(item.get("keep_score") or item.get("confidence") or 0.0),
                        "converged_at": float(item.get("approved_at") or time.time()),
                    }
                )
        return rows

    def _scrubbed_hades(self, soul_id: str) -> list[dict[str, Any]]:
        lessons = list(self._hades.get(soul_id) or [])
        try:
            stored = default_store().list_soul_skills(soul_id)
        except Exception:
            stored = []
        lessons.extend(stored)
        cleaned: list[dict[str, Any]] = []
        for lesson in lessons:
            scrubbed = self.ferry.strip_for_rslz_export(lesson)
            if isinstance(scrubbed, dict):
                packed = dict(scrubbed)
                packed["evidence_only"] = True
                packed["learned_structural"] = False
                packed["source_soul"] = soul_id
                cleaned.append(packed)
        return cleaned

    def run(self, hub_id: str, *, now: float | None = None, manual: bool = True) -> dict[str, Any]:
        hub = str(hub_id or "").strip() or "anon"
        observations, evidence, eligible = self._visible_recipes(hub)
        store = default_consensus_store()
        result = observe_patterns(
            observations,
            scope=SCOPE_HUB,
            scope_id=hub,
            eligible_count=max(eligible, 1),
            standing=default_contributor_standing(),
            params=store.params,
            now=now,
        )
        store.decay_if_needed(
            hub,
            observations,
            scope=SCOPE_HUB,
            scope_id=hub,
            eligible_count=max(eligible, 1),
            standing=default_contributor_standing(),
            now=now,
        )
        defaults = {
            "hub_id": hub,
            "defaults": [
                {"param": row["param"], "value": row["value"], "why": row["why"]}
                for row in result["promoted"]
            ],
            "evidence": evidence,
            "manual": bool(manual),
            "authoritative": False,
        }
        write(hub, "social:hub", "defaults", defaults, "hub_dream", user_approved=True)
        suggestions = self._suggest_from_metrics(result)
        report = {
            "hub_id": hub,
            "plain_english": self._plain_report(result, evidence),
            "consensus": result,
            "defaults": defaults["defaults"],
            "hades_evidence": evidence,
            "suggestions": suggestions,
            "invariants_locked": True,
            "learned_structural_written": False,
        }
        write(hub, "social:hub", "report", report, "hub_dream", user_approved=True)
        return report

    def _suggest_from_metrics(self, result: Mapping[str, Any]) -> list[dict[str, Any]]:
        suggestions: list[dict[str, Any]] = []
        if result.get("contested"):
            suggestions.append(
                suggest_parameter_change(
                    "hub_n",
                    int(SOCIAL_CONSENSUS_PARAMS["hub_n"]),
                    reason="Creators split on the same choice, so the hub stayed quiet.",
                )
            )
        store = default_consensus_store()
        for row in suggestions:
            store.remember_suggestion(row)
        return suggestions

    def _plain_report(self, result: Mapping[str, Any], evidence: list[dict[str, Any]]) -> str:
        promoted = list(result.get("promoted") or [])
        if not promoted:
            if result.get("contested"):
                return "Creators in this hub split on the same choice, so no shared starting point was set."
            return "This hub does not yet have a shared starting point. Keep making things; patterns show up when independent creators land on the same choice."
        first = promoted[0]
        extra = f" {len(evidence)} shared lessons were kept as notes only." if evidence else ""
        return (
            f"{first['support_count']} creators in this hub landed on {first['value']} "
            f"for {str(first['param']).replace('_', ' ')}.{extra}"
        )

    def residual(self, hub_id: str) -> dict[str, Any]:
        hub = str(hub_id or "").strip() or "anon"
        stored = default_store()
        from resileos.storage.rslz_gate import default_gate_store

        defaults = default_gate_store().get(hub, "social:hub", "defaults") or {}
        report = default_gate_store().get(hub, "social:hub", "report") or {}
        return {
            "hub_id": hub,
            "defaults": (defaults or {}).get("defaults") or [],
            "report": report,
            "patterns": default_consensus_store().list_patterns(hub),
            "checkpoint_hash": stored.current_checkpoint_hash(hub),
        }


_DREAM: HubDream | None = None


def default_hub_dream() -> HubDream:
    global _DREAM
    if _DREAM is None:
        _DREAM = HubDream()
    return _DREAM


def set_hub_dream(dream: HubDream | None) -> None:
    global _DREAM
    _DREAM = dream
