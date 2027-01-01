"""Deterministic meta-cognitive consensus. Observation, not authority.

Patterns are unsigned merit-candidates. This module never calls learn,
never writes the scar matrix, and never promotes LEARNED_STRUCTURAL.
A Soul's own recipe always wins.
"""
from __future__ import annotations

import copy
import hashlib
import time
from collections import defaultdict
from typing import Any, Iterable, Mapping

from resileos.agents.contracts import (
    SOCIAL_CONSENSUS_PARAMS,
    SOCIAL_INVARIANT_NAMES,
    SOCIAL_INVARIANTS,
    emit_merit_candidate,
)
from resileos.agents.contributor_standing import ContributorStanding, default_contributor_standing
from resileos.agents.schemas import CANDIDATE_DREAM
from resileos.storage.rslz_gate import default_gate_store, write

SCOPE_HUB = "hub"
SCOPE_LEGION = "legion"
SCOPE_GLOBAL = "global"


class ConsensusError(ValueError):
    """Raised when a consensus mutation is refused."""


class InvariantLocked(PermissionError):
    """Raised when code tries to treat an invariant as a tunable parameter."""


def live_params(overrides: Mapping[str, Any] | None = None) -> dict[str, float | int]:
    params = dict(SOCIAL_CONSENSUS_PARAMS)
    for key, value in dict(overrides or {}).items():
        if key in SOCIAL_INVARIANT_NAMES or key in SOCIAL_INVARIANTS:
            raise InvariantLocked(f"{key} is an invariant")
        if key not in SOCIAL_CONSENSUS_PARAMS:
            raise ConsensusError(f"unknown parameter {key}")
        params[key] = value  # type: ignore[assignment]
    return params


def assert_invariants_intact() -> dict[str, bool]:
    for name in SOCIAL_INVARIANT_NAMES:
        if SOCIAL_INVARIANTS.get(name) is not True:
            raise InvariantLocked(f"invariant {name} drifted")
    return dict(SOCIAL_INVARIANTS)


def suggest_parameter_change(
    name: str,
    value: float | int,
    *,
    reason: str,
) -> dict[str, Any]:
    """Dream cycles may suggest a parameter change. They never apply one."""
    assert_invariants_intact()
    if name in SOCIAL_INVARIANT_NAMES or name in SOCIAL_INVARIANTS:
        raise InvariantLocked(f"{name} cannot be suggested or tuned")
    if name not in SOCIAL_CONSENSUS_PARAMS:
        raise ConsensusError(f"unknown parameter {name}")
    return {
        "kind": "parameter_suggestion",
        "name": name,
        "from": SOCIAL_CONSENSUS_PARAMS[name],
        "to": value,
        "reason": reason,
        "applied": False,
        "needs_human": True,
        "plain_english": (
            f"The last week of use suggests changing {name.replace('_', ' ')} "
            f"from {SOCIAL_CONSENSUS_PARAMS[name]} to {value}. {reason} "
            "Nothing changes until a person approves."
        ),
    }


def apply_approved_parameter(
    name: str,
    value: float | int,
    *,
    human_approved: bool,
    live: dict[str, float | int],
) -> dict[str, float | int]:
    if not human_approved:
        raise PermissionError("parameter changes need a human approval")
    if name in SOCIAL_INVARIANT_NAMES or name in SOCIAL_INVARIANTS:
        raise InvariantLocked(f"{name} is an invariant")
    if name not in SOCIAL_CONSENSUS_PARAMS:
        raise ConsensusError(f"unknown parameter {name}")
    updated = dict(live)
    updated[name] = value
    return updated


def _scope_thresholds(scope: str, params: Mapping[str, Any]) -> tuple[int, float]:
    if scope == SCOPE_HUB:
        return int(params["hub_n"]), float(params["hub_confidence"])
    if scope == SCOPE_LEGION:
        return int(params["legion_n"]), float(params["legion_confidence"])
    if scope == SCOPE_GLOBAL:
        return int(params["global_n"]), float(params["global_confidence"])
    raise ConsensusError(f"unknown scope {scope}")


def _fresh(converged_at: float, now: float, recency_days: int) -> bool:
    return (now - float(converged_at)) <= float(recency_days) * 86400.0


def _pattern_id(scope: str, scope_id: str, param: str, value: Any) -> str:
    material = f"{scope}:{scope_id}:{param}:{value}".encode("utf-8")
    return hashlib.sha3_256(material).hexdigest()[:16]


def observe_patterns(
    observations: Iterable[Mapping[str, Any]],
    *,
    scope: str,
    scope_id: str,
    eligible_count: int,
    standing: ContributorStanding | None = None,
    params: Mapping[str, Any] | None = None,
    now: float | None = None,
    independence_key: str = "soul_id",
) -> dict[str, Any]:
    """Return promoted defaults, candidates, and contested params.

    ``independence_key`` is ``soul_id`` at hub scope (then creator-deduped
    to owners), ``hub_id`` at legion scope, and ``legion`` at global scope.
    """
    assert_invariants_intact()
    held = standing if standing is not None else default_contributor_standing()
    cfg = live_params(params)
    stamp = float(time.time() if now is None else now)
    need_n, need_conf = _scope_thresholds(scope, cfg)
    recency = int(cfg["recency_days"])
    share_floor = float(cfg["heterogeneity_share"])

    grouped: dict[str, dict[Any, list[dict[str, Any]]]] = defaultdict(lambda: defaultdict(list))
    for raw in observations:
        row = dict(raw)
        if not _fresh(float(row.get("converged_at") or 0.0), stamp, recency):
            continue
        if float(row.get("confidence") or 0.0) < need_conf:
            continue
        soul_id = str(row.get("soul_id") or "")
        if soul_id and not held.counts_as_supporter(soul_id):
            continue
        param = str(row.get("param") or "")
        if not param:
            continue
        grouped[param][row.get("value")].append(row)

    promoted: list[dict[str, Any]] = []
    candidates: list[dict[str, Any]] = []
    contested: list[dict[str, Any]] = []
    eye = "green"

    for param, by_value in grouped.items():
        scored: list[dict[str, Any]] = []
        for value, rows in by_value.items():
            if independence_key == "soul_id":
                supporters = list(held.independent_owners([str(r.get("soul_id") or "") for r in rows]))
                supporter_souls = []
                seen_owners: set[str] = set()
                for row in rows:
                    soul = str(row.get("soul_id") or "")
                    owner = held.owner_of(soul)
                    if owner in supporters and owner not in seen_owners:
                        seen_owners.add(owner)
                        supporter_souls.append(soul)
            else:
                seen: set[str] = set()
                supporters = []
                supporter_souls = []
                for row in rows:
                    ident = str(row.get(independence_key) or "")
                    if not ident or ident in seen:
                        continue
                    seen.add(ident)
                    supporters.append(ident)
                    supporter_souls.append(str(row.get("soul_id") or ident))
            confidence = round(sum(float(r.get("confidence") or 0.0) for r in rows) / max(len(rows), 1), 4)
            scored.append(
                {
                    "param": param,
                    "value": value,
                    "supporters": supporter_souls,
                    "independent": supporters,
                    "support_count": len(supporters),
                    "confidence": confidence,
                    "rows": rows,
                }
            )
        scored.sort(key=lambda item: (-int(item["support_count"]), str(item["value"])))
        if not scored:
            continue
        winner = scored[0]
        rivals = scored[1:]
        plurality = all(int(winner["support_count"]) > int(rival["support_count"]) for rival in rivals)
        share = (int(winner["support_count"]) / float(eligible_count)) if eligible_count else 0.0
        clears = (
            int(winner["support_count"]) >= need_n
            and float(winner["confidence"]) >= need_conf
            and plurality
            and share >= share_floor
        )
        pattern = _pack_pattern(
            winner,
            scope=scope,
            scope_id=scope_id,
            status="promoted" if clears else "candidate",
            now=stamp,
        )
        if clears:
            promoted.append(pattern)
        else:
            candidates.append(pattern)
            if rivals and int(winner["support_count"]) == int(rivals[0]["support_count"]):
                contested.append(
                    {
                        "param": param,
                        "values": [winner["value"], rivals[0]["value"]],
                        "support_count": winner["support_count"],
                        "reason": "tie",
                    }
                )
                eye = "yellow"
            elif int(winner["support_count"]) < need_n:
                eye = "yellow" if eye != "red" else eye
        for rival in rivals:
            candidates.append(
                _pack_pattern(rival, scope=scope, scope_id=scope_id, status="candidate", now=stamp)
            )

    if contested:
        eye = "yellow"
    if not promoted and (candidates or contested):
        if eye == "green":
            eye = "yellow"
    return {
        "scope": scope,
        "scope_id": scope_id,
        "promoted": promoted,
        "candidates": candidates,
        "contested": contested,
        "agent_eye": eye if promoted or contested or candidates else "green",
        "authoritative": False,
        "params": dict(cfg),
    }


def _pack_pattern(
    scored: Mapping[str, Any],
    *,
    scope: str,
    scope_id: str,
    status: str,
    now: float,
) -> dict[str, Any]:
    pattern_id = _pattern_id(scope, scope_id, str(scored["param"]), scored["value"])
    artifact_ref = f"consensus:{scope}:{scope_id}:{scored['param']}:{scored['value']}"
    candidate = emit_merit_candidate(
        artifact_ref=artifact_ref,
        artifact_hash=hashlib.sha256(artifact_ref.encode("utf-8")).hexdigest(),
        attestation=CANDIDATE_DREAM,
        issuer_moniker="consensus",
        beneficiary_moniker="hub-default",
        score=int(round(float(scored["confidence"]) * 100)),
        log_ref=f"consensus:{pattern_id}",
    )
    why = (
        f"{int(scored['support_count'])} independent creators landed on "
        f"{scored['value']} for {str(scored['param']).replace('_', ' ')} "
        f"(average confidence {scored['confidence']})."
    )
    return {
        "pattern_id": pattern_id,
        "param": scored["param"],
        "value": scored["value"],
        "supporters": list(scored["supporters"]),
        "independent": list(scored["independent"]),
        "support_count": int(scored["support_count"]),
        "confidence": float(scored["confidence"]),
        "scope": scope,
        "scope_id": scope_id,
        "status": status,
        "promoted_at": now if status == "promoted" else None,
        "attestation": CANDIDATE_DREAM,
        "authoritative": False,
        "merit_candidate": candidate,
        "why": why,
        "plain_english": why,
    }


class ConsensusStore:
    def __init__(self) -> None:
        self.reset()

    def reset(self) -> None:
        self._live_params = dict(SOCIAL_CONSENSUS_PARAMS)
        self._suggestions: list[dict[str, Any]] = []
        self._patterns: dict[str, dict[str, Any]] = {}

    @property
    def params(self) -> dict[str, float | int]:
        return dict(self._live_params)

    def remember_suggestion(self, suggestion: Mapping[str, Any]) -> dict[str, Any]:
        row = dict(suggestion)
        self._suggestions.append(row)
        return row

    def suggestions(self) -> list[dict[str, Any]]:
        return [dict(row) for row in self._suggestions]

    def approve_suggestion(self, name: str, value: float | int, *, human_approved: bool) -> dict[str, Any]:
        self._live_params = apply_approved_parameter(
            name, value, human_approved=human_approved, live=self._live_params
        )
        return {"name": name, "value": value, "applied": True, "params": self.params}

    def write_patterns(self, hub_id: str, result: Mapping[str, Any], *, source: str = "consensus") -> dict[str, Any]:
        hub = str(hub_id or "").strip() or "anon"
        written = []
        for pattern in list(result.get("promoted") or []) + list(result.get("candidates") or []):
            payload = dict(pattern)
            payload["attestation"] = CANDIDATE_DREAM
            write(hub, "social:consensus", str(payload["pattern_id"]), payload, source, user_approved=True)
            self._patterns[str(payload["pattern_id"])] = payload
            written.append(payload)
        summary = {
            "scope": result.get("scope"),
            "scope_id": result.get("scope_id"),
            "agent_eye": result.get("agent_eye"),
            "promoted_ids": [row["pattern_id"] for row in result.get("promoted") or []],
            "contested": list(result.get("contested") or []),
            "authoritative": False,
        }
        write(hub, "social:consensus", "summary", summary, source, user_approved=True)
        return {"written": written, "summary": summary}

    def list_patterns(self, hub_id: str, *, status: str | None = None) -> list[dict[str, Any]]:
        hub = str(hub_id or "").strip() or "anon"
        facts = default_gate_store().facts(hub, "social:consensus")
        rows = []
        for value in facts.values():
            if not isinstance(value, dict) or not value.get("pattern_id"):
                continue
            if status and str(value.get("status") or "") != status:
                continue
            rows.append(dict(value))
        return rows

    def get_pattern(self, hub_id: str, pattern_id: str) -> dict[str, Any] | None:
        stored = default_gate_store().get(str(hub_id or "anon"), "social:consensus", str(pattern_id))
        return dict(stored) if isinstance(stored, dict) else None

    def decay_if_needed(
        self,
        hub_id: str,
        observations: Iterable[Mapping[str, Any]],
        *,
        scope: str,
        scope_id: str,
        eligible_count: int,
        standing: ContributorStanding | None = None,
        now: float | None = None,
        independence_key: str = "soul_id",
    ) -> dict[str, Any]:
        result = observe_patterns(
            observations,
            scope=scope,
            scope_id=scope_id,
            eligible_count=eligible_count,
            standing=standing,
            params=self._live_params,
            now=now,
            independence_key=independence_key,
        )
        promoted_ids = {row["pattern_id"] for row in result["promoted"]}
        hub = str(hub_id or "").strip() or "anon"
        for existing in self.list_patterns(hub):
            if existing.get("status") == "promoted" and existing["pattern_id"] not in promoted_ids:
                decayed = dict(existing)
                decayed["status"] = "candidate"
                decayed["promoted_at"] = None
                decayed["agent_eye"] = "red"
                write(hub, "social:consensus", str(decayed["pattern_id"]), decayed, "consensus", user_approved=True)
                result.setdefault("decayed", []).append(decayed)
                result["agent_eye"] = "red"
        self.write_patterns(hub, result)
        return result

    def revert_pattern(self, hub_id: str, pattern_id: str) -> dict[str, Any]:
        hub = str(hub_id or "").strip() or "anon"
        current = self.get_pattern(hub, pattern_id)
        if current is None:
            raise ConsensusError("unknown pattern")
        reverted = dict(current)
        reverted["status"] = "reverted"
        reverted["promoted_at"] = None
        write(hub, "social:consensus", str(pattern_id), reverted, "consensus", user_approved=True)
        return reverted

    def resolve_value(self, soul_value: Any, hub_default: Any) -> Any:
        """A Soul's own recipe always wins."""
        if soul_value is not None and soul_value != "":
            return soul_value
        return hub_default


_STORE: ConsensusStore | None = None


def default_consensus_store() -> ConsensusStore:
    global _STORE
    if _STORE is None:
        _STORE = ConsensusStore()
    return _STORE


def set_consensus_store(store: ConsensusStore | None) -> None:
    global _STORE
    _STORE = store


def hub_default_for(hub_id: str, param: str) -> Any:
    for row in default_consensus_store().list_patterns(hub_id, status="promoted"):
        if str(row.get("param") or "") == param:
            return row.get("value")
    return None
