"""Zeus quorum gate and write-once commit ledger.

Existing Zeus applies a write only after every reviewer approves.
This gate collects sidecar slices and decides whether one verified
HOP candidate may be offered to that write path. Query-time ``as_of``
and ``qd_ter_dilation`` are excluded from the idempotency key.
"""
from __future__ import annotations

import hashlib
from dataclasses import dataclass, field, replace
from typing import Any, Callable, Optional

from resileos.spectral.types_and_proxy import (
    AxisType,
    HopStatus,
    SemanticSlice,
    enforce_muse_unverified,
)


@dataclass(frozen=True)
class CommitDecision:
    approved: bool
    reason: str
    candidate: Optional[SemanticSlice] = None
    evidence_refs: tuple[str, ...] = ()
    reviewer_approvals: dict[str, bool] = field(default_factory=dict)
    idempotency_key: str = ""
    valid_to: Optional[str] = None


class ZeusQuorumGate:
    """Decide whether sidecar slices satisfy HOP quorum and reviewers."""

    def __init__(
        self,
        *,
        require_phase: bool = True,
        require_semantic: bool = False,
        require_tree: bool = False,
        min_order_param_R: float = 0.7,
        reviewers: Optional[
            dict[str, Callable[[SemanticSlice, tuple[SemanticSlice, ...]], bool]]
        ] = None,
    ):
        self.require_phase = require_phase
        self.require_semantic = require_semantic
        self.require_tree = require_tree
        self.min_order_param_R = min_order_param_R
        self.reviewers = reviewers or {}
        self._slices: list[SemanticSlice] = []

    def add(self, slc: SemanticSlice) -> None:
        self._slices.append(enforce_muse_unverified(slc))

    def _reset(self) -> None:
        self._slices.clear()

    @staticmethod
    def compute_idempotency_key(
        cand: SemanticSlice,
        evidence_refs: tuple[str, ...],
        *,
        valid_to: Optional[str] = None,
        packet_hash: str = "",
    ) -> str:
        ev_hash = hashlib.sha256(
            "|".join(sorted(evidence_refs)).encode("utf-8")
        ).hexdigest()
        payload = "|".join([
            cand.subject,
            cand.relation,
            cand.obj,
            cand.valid_from or "",
            valid_to or "",
            ev_hash,
            packet_hash,
        ])
        return hashlib.sha256(payload.encode("utf-8")).hexdigest()

    def decide(
        self, *, valid_to: Optional[str] = None, packet_hash: str = ""
    ) -> CommitDecision:
        try:
            bad = [
                s for s in self._slices
                if s.status in (
                    HopStatus.CONFLICT,
                    HopStatus.ABSTAINED,
                    HopStatus.SCAFFOLD,
                    HopStatus.BLOCKED,
                )
            ]
            if bad:
                names = ",".join(s.status.value for s in bad)
                return CommitDecision(False, f"Blocked by surfaced status: {names}")

            hops = [
                s for s in self._slices
                if s.axis == AxisType.HOP
                and s.status == HopStatus.ACCEPTED
                and s.verified
                and not s.is_vacuous
                and s.subject
                and s.relation
                and s.obj
            ]
            if not hops:
                return CommitDecision(False, "No verified non-vacuous HOP candidate")

            distinct = {(s.subject, s.relation, s.obj) for s in hops}
            if len(distinct) > 1:
                return CommitDecision(False, "Blocked by surfaced status: CONFLICT")

            candidate = hops[0]
            support = tuple(
                s for s in self._slices
                if s is not candidate
                and s.verified
                and not s.is_vacuous
                and s.as_of == candidate.as_of
            )
            support_axes = {s.axis for s in support}

            if self.require_phase and AxisType.PHASE not in support_axes:
                return CommitDecision(False, "Missing verified PHASE support")

            phase = next((s for s in support if s.axis == AxisType.PHASE), None)
            if self.require_phase and (
                phase is None or phase.order_param_R < self.min_order_param_R
            ):
                return CommitDecision(False, "PHASE coherence below quorum floor")

            if self.require_semantic and AxisType.SEMANTIC not in support_axes:
                return CommitDecision(False, "Missing SEMANTIC support")

            if self.require_tree and AxisType.TREE not in support_axes:
                return CommitDecision(False, "Missing TREE support")

            evidence_refs = tuple(dict.fromkeys(
                candidate.evidence_refs
                + tuple(ref for s in support for ref in s.evidence_refs)
            ))
            if not evidence_refs:
                return CommitDecision(False, "Missing evidence refs")

            approvals = {
                name: fn(candidate, support)
                for name, fn in self.reviewers.items()
            }
            if approvals and not all(approvals.values()):
                return CommitDecision(
                    False, "Reviewer quorum failed", reviewer_approvals=approvals
                )

            approved_cand = replace(candidate, evidence_refs=evidence_refs)
            idem_key = self.compute_idempotency_key(
                approved_cand,
                evidence_refs,
                valid_to=valid_to,
                packet_hash=packet_hash,
            )
            return CommitDecision(
                approved=True,
                reason="Quorum satisfied",
                candidate=approved_cand,
                evidence_refs=evidence_refs,
                reviewer_approvals=approvals,
                idempotency_key=idem_key,
                valid_to=valid_to,
            )
        finally:
            self._reset()


def _call_learn(
    learn_fn: Callable[..., Any],
    cand: SemanticSlice,
    decision: CommitDecision,
) -> Any:
    """Call learn with Titanos kwargs when the callable accepts them."""
    try:
        return learn_fn(
            cand.subject,
            cand.relation,
            cand.obj,
            valid_from=cand.valid_from,
            valid_to=decision.valid_to,
        )
    except TypeError:
        return learn_fn(cand.subject, cand.relation, cand.obj)


class ZeusCommitLedger:
    """Write-once ledger. Duplicate keys return the cached decision."""

    def __init__(
        self,
        learn_fn: Callable[..., Any],
        hades_checkpoint_fn: Callable[[CommitDecision], None] = lambda _: None,
    ):
        self._learn_fn = learn_fn
        self._hades_checkpoint_fn = hades_checkpoint_fn
        self._committed: dict[str, CommitDecision] = {}

    def execute_decision(self, decision: CommitDecision) -> tuple[CommitDecision, bool]:
        if not decision.approved or decision.candidate is None:
            return decision, False

        key = decision.idempotency_key
        if not key:
            raise ValueError("Approved CommitDecision missing idempotency_key")

        if key in self._committed:
            return self._committed[key], False

        cand = enforce_muse_unverified(decision.candidate)
        if not cand.verified or cand.is_vacuous:
            return CommitDecision(False, "Muse evidence cannot be committed"), False

        self._hades_checkpoint_fn(decision)
        try:
            _call_learn(self._learn_fn, cand, decision)
        except Exception as exc:
            return CommitDecision(False, f"learn rejected: {exc}"), False
        self._committed[key] = decision
        return decision, True
