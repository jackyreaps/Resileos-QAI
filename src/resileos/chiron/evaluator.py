"""Deterministic Chiron trial engine: 0.25x academy metering and gate-backed badges."""
from __future__ import annotations

from typing import Any

from resileos.agents.schemas import LEARNED_STRUCTURAL, HadesSkillSequence
from resileos.agents.soul_store import SoulStore, default_soul_store, signing_key
from resileos.chiron.curriculum import get_trial, list_trials
from resileos.chiron.schemas import ChironTrialSpec, TrialProgressRecord
from resileos.storage.rslz_gate import default_gate_store
from resileos.storage.rslz_store import RslzStore, default_store
from resileos.telemetry.metering import (
    TRIAL_STEP_MULTIPLIER,
    AcademyLedger,
    QuotaExceeded,
    default_academy_ledger,
)

CHIP_ACTIONS: dict[str, dict[str, str]] = {
    "trial_01_memory_hall": {
        "Save a Rule": "save_rule",
        "Connect Clues": "connect_clues",
        "Test a Contradiction": "test_contradiction",
    },
    "trial_02_studio_forge": {
        "Forge Medallion Avatar": "studio_keep",
        "Lock Lighting Style": "studio_keep",
        "Save Visual Anchor": "studio_keep",
    },
    "trial_03_spectral_labyrinth": {
        "Audit Scroll A": "promote_scroll",
        "Inspect Root Evidence": "promote_scroll",
        "Quarantine Folk Trap": "quarantine_folk",
    },
    "trial_04_styx_arena": {
        "Bind Practice Obol": "bind_obol",
        "Run Autonomous Scan": "autonomous_scan",
        "Approve Gated Action": "approve_gate",
    },
}


class TrialStepCapExceeded(RuntimeError):
    """Raised when a trial attempt consumes more than ``max_trial_steps``."""


class TrialLocked(PermissionError):
    """Raised when a later trial is started before the previous one graduates."""


def sandbox_hub_id(soul_id: str, trial_id: str) -> str:
    return f"trial:{soul_id}:{trial_id}"


class ChironTrialEngine:
    TRIAL_STEP_MULTIPLIER = TRIAL_STEP_MULTIPLIER

    def __init__(
        self,
        rslz_store: RslzStore | None = None,
        metering_ledger: AcademyLedger | None = None,
        signing_key_bytes: bytes | None = None,
        soul_store: SoulStore | None = None,
    ) -> None:
        self.rslz_store = rslz_store if rslz_store is not None else default_store()
        self.metering_ledger = metering_ledger if metering_ledger is not None else default_academy_ledger()
        self.signing_key = signing_key_bytes if signing_key_bytes is not None else signing_key()
        self.soul_store = soul_store if soul_store is not None else default_soul_store()

    def _blank_progress(self, soul_id: str, trial_id: str, status: str = "AVAILABLE") -> TrialProgressRecord:
        return TrialProgressRecord(
            soul_id=soul_id,
            trial_id=trial_id,
            status=status,  # type: ignore[arg-type]
            steps_consumed=0.0,
            objectives_met=(),
        )

    def _load_progress(self, soul_id: str, trial_id: str) -> TrialProgressRecord | None:
        raw = self.rslz_store.get_trial_progress(soul_id, trial_id)
        if not raw:
            return None
        return TrialProgressRecord.from_dict(raw)

    def _status_for(self, soul_id: str, spec: ChironTrialSpec) -> TrialProgressRecord:
        current = self._load_progress(soul_id, spec.trial_id)
        if current is not None:
            if current.status == "GRADUATED":
                return current
            if current.status == "IN_PROGRESS":
                return current
        if spec.order_index <= 1:
            return current or self._blank_progress(soul_id, spec.trial_id, "AVAILABLE")
        if spec.order_index > 4:
            first = self._load_progress(soul_id, "trial_01_memory_hall")
            if first is not None and first.status == "GRADUATED":
                return current or self._blank_progress(soul_id, spec.trial_id, "AVAILABLE")
            return self._blank_progress(soul_id, spec.trial_id, "LOCKED")
        previous = next(item for item in list_trials() if item.order_index == spec.order_index - 1)
        prior = self._load_progress(soul_id, previous.trial_id)
        if prior is not None and prior.status == "GRADUATED":
            return current or self._blank_progress(soul_id, spec.trial_id, "AVAILABLE")
        return self._blank_progress(soul_id, spec.trial_id, "LOCKED")

    def list_for_soul(self, soul_id: str) -> dict[str, Any]:
        rows = []
        active = None
        for spec in list_trials():
            progress = self._status_for(soul_id, spec)
            row = {
                "trial": spec.to_dict(),
                "progress": progress.to_dict(),
                "billing_rate": f"{int(self.TRIAL_STEP_MULTIPLIER * 100)}% Academy Rate",
                "render_tier": "2d_articulated",
            }
            rows.append(row)
            if progress.status == "IN_PROGRESS":
                active = row
        soul = None
        try:
            soul = self.soul_store.public_view(soul_id)
        except KeyError:
            soul = None
        return {
            "soul_id": soul_id,
            "soul": soul,
            "trials": rows,
            "active": active,
            "step_cost_multiplier": self.TRIAL_STEP_MULTIPLIER,
            "render_tier": "2d_articulated",
            "skills": self.rslz_store.list_soul_skills(soul_id),
        }

    def start_trial(self, soul_id: str, spec: ChironTrialSpec) -> dict[str, Any]:
        progress = self._status_for(soul_id, spec)
        if progress.status == "LOCKED":
            raise TrialLocked(f"{spec.trial_id} is locked")
        hub = sandbox_hub_id(soul_id, spec.trial_id)
        self.rslz_store.reset_and_seed_sandbox(hub, spec.seeded_world_triples)
        if progress.status == "GRADUATED":
            record = progress
        else:
            record = TrialProgressRecord(
                soul_id=soul_id,
                trial_id=spec.trial_id,
                status="IN_PROGRESS",
                steps_consumed=0.0,
                objectives_met=(),
            )
            self.rslz_store.save_trial_progress(soul_id, record)
        return {
            "sandbox_hub_id": hub,
            "trial": spec.to_dict(),
            "progress": record.to_dict(),
            "billing_rate": f"{int(self.TRIAL_STEP_MULTIPLIER * 100)}% Academy Rate",
            "render_tier": "2d_articulated",
            "contextual_chips": list(spec.contextual_chips),
        }

    def apply_chip(self, soul_id: str, spec: ChironTrialSpec, chip: str) -> dict[str, Any]:
        chip_name = str(chip or "").strip()
        action = CHIP_ACTIONS.get(spec.trial_id, {}).get(chip_name)
        if not action and chip_name in spec.contextual_chips and spec.order_index > 4:
            action = "practice_step"
        if not action:
            raise ValueError(f"unknown trial action {chip!r}")
        hub = sandbox_hub_id(soul_id, spec.trial_id)
        telemetry = self.rslz_store.get_sandbox_telemetry(hub, soul_id)
        if action == "save_rule":
            telemetry["learned_structural_count"] = int(telemetry.get("learned_structural_count") or 0) + 1
        elif action == "connect_clues":
            telemetry["verified_chain_count"] = max(int(telemetry.get("verified_chain_count") or 0), 1)
        elif action == "test_contradiction":
            telemetry["abstention_or_conflict_caught"] = max(
                int(telemetry.get("abstention_or_conflict_caught") or 0), 1
            )
        elif action == "studio_keep":
            telemetry["studio_keep_count"] = int(telemetry.get("studio_keep_count") or 0) + 1
        elif action == "promote_scroll":
            promoted = int(telemetry.get("learned_scrolls_promoted") or 0) + 1
            telemetry["learned_scrolls_promoted"] = promoted
            telemetry["learned_structural_count"] = promoted
        elif action == "quarantine_folk":
            telemetry["folk_traps_quarantined"] = max(int(telemetry.get("folk_traps_quarantined") or 0), 1)
        elif action == "bind_obol":
            telemetry["obol_bound"] = True
        elif action == "autonomous_scan":
            telemetry["autonomous_scan_ran"] = True
        elif action == "approve_gate":
            if telemetry.get("obol_bound") and telemetry.get("autonomous_scan_ran"):
                telemetry["styx_gated_step_completed"] = True
        elif action == "practice_step":
            telemetry["practice_step_count"] = int(telemetry.get("practice_step_count") or 0) + 1
        self.rslz_store.save_sandbox_telemetry(hub, telemetry)
        return telemetry

    def record_trial_step(
        self,
        user_id: str,
        soul_id: str,
        spec: ChironTrialSpec,
        raw_steps_executed: int,
        *,
        action: str | None = None,
    ) -> TrialProgressRecord:
        current = self._status_for(soul_id, spec)
        if current.status == "LOCKED":
            raise TrialLocked(f"{spec.trial_id} is locked")
        if current.status == "GRADUATED":
            return current
        if current.status != "IN_PROGRESS":
            raise RuntimeError("start the trial before evaluating it")

        if action:
            self.apply_chip(soul_id, spec, action)

        discounted_cost = round(max(int(raw_steps_executed), 0) * spec.step_cost_multiplier, 3)
        new_total = round(current.steps_consumed + discounted_cost, 3)
        if new_total > spec.max_trial_steps:
            raise TrialStepCapExceeded(
                f"Trial step cap ({spec.max_trial_steps}) reached. Reset trial sandbox to retry."
            )

        if discounted_cost:
            self.metering_ledger.charge_academy_steps(
                user_id=user_id,
                soul_id=soul_id,
                trial_id=spec.trial_id,
                billed_steps=discounted_cost,
            )

        hub = sandbox_hub_id(soul_id, spec.trial_id)
        met = self._evaluate_predicates(hub, soul_id, spec.completion_predicate)
        updated = TrialProgressRecord(
            soul_id=soul_id,
            trial_id=spec.trial_id,
            status="IN_PROGRESS",
            steps_consumed=new_total,
            objectives_met=tuple(met),
        )
        required_keys = set(spec.completion_predicate.keys())
        if required_keys.issubset(set(met)):
            cp_hash = self._checkpoint_hash(soul_id)
            updated = updated.sign_receipt(self.signing_key, cp_hash)
            self._mint_graduation_skill(soul_id, spec, cp_hash)
        self.rslz_store.save_trial_progress(soul_id, updated)
        return updated

    def evaluate(
        self,
        user_id: str,
        soul_id: str,
        trial_id: str,
        *,
        raw_steps: int = 1,
        action: str | None = None,
    ) -> dict[str, Any]:
        spec = get_trial(trial_id)
        record = self.record_trial_step(
            user_id,
            soul_id,
            spec,
            raw_steps,
            action=action,
        )
        return {
            "sandbox_hub_id": sandbox_hub_id(soul_id, trial_id),
            "trial": spec.to_dict(),
            "progress": record.to_dict(),
            "billing_rate": f"{int(self.TRIAL_STEP_MULTIPLIER * 100)}% Academy Rate",
            "receipt": record.graduation_receipt_hash,
            "objectives": list(spec.objectives),
        }

    def reset_trial(self, soul_id: str, trial_id: str) -> dict[str, Any]:
        spec = get_trial(trial_id)
        hub = sandbox_hub_id(soul_id, trial_id)
        current = self._load_progress(soul_id, trial_id)
        from resileos.storage.rslz_gate import reset_trial_sandbox

        reset_trial_sandbox(hub)
        if current is not None and current.status == "GRADUATED":
            kept = current
        else:
            unlocked = self._status_for(soul_id, spec).status != "LOCKED"
            kept = self._blank_progress(soul_id, trial_id, "AVAILABLE" if unlocked else "LOCKED")
            if kept.status == "AVAILABLE":
                self.rslz_store.save_trial_progress(soul_id, kept)
        return {
            "sandbox_hub_id": hub,
            "wiped": True,
            "progress": kept.to_dict(),
            "skills": self.rslz_store.list_soul_skills(soul_id),
            "badges_preserved": True,
        }

    def _checkpoint_hash(self, soul_id: str) -> str:
        try:
            return str(self.soul_store.current_checkpoint(soul_id))
        except KeyError:
            return str(default_gate_store().current_checkpoint_hash(soul_id))

    def _evaluate_predicates(
        self,
        sandbox_hub_id: str,
        soul_id: str,
        predicate: dict[str, Any],
    ) -> list[str]:
        met: list[str] = []
        stats = self.rslz_store.get_sandbox_telemetry(sandbox_hub_id, soul_id)

        if "min_learned_structural" in predicate:
            if stats.get("learned_structural_count", 0) >= predicate["min_learned_structural"]:
                met.append("min_learned_structural")

        if "min_chain_derivations" in predicate:
            if stats.get("verified_chain_count", 0) >= predicate["min_chain_derivations"]:
                met.append("min_chain_derivations")

        if "min_abstentions_caught" in predicate:
            if stats.get("abstention_or_conflict_caught", 0) >= predicate["min_abstentions_caught"]:
                met.append("min_abstentions_caught")

        if "min_studio_keeps" in predicate:
            if stats.get("studio_keep_count", 0) >= predicate["min_studio_keeps"]:
                met.append("min_studio_keeps")

        if "quarantined_folk_traps" in predicate:
            if stats.get("folk_traps_quarantined", 0) >= predicate["quarantined_folk_traps"]:
                met.append("quarantined_folk_traps")

        if "approved_styx_gate" in predicate:
            if stats.get("styx_gated_step_completed", False) is True:
                met.append("approved_styx_gate")

        if "min_practice_steps" in predicate:
            if stats.get("practice_step_count", 0) >= predicate["min_practice_steps"]:
                met.append("min_practice_steps")

        return met

    def _mint_graduation_skill(self, soul_id: str, spec: ChironTrialSpec, cp_hash: str) -> None:
        skill = HadesSkillSequence(
            skill_id=spec.reward_skill_id,
            intent_signature=f"chiron:{spec.trial_id}",
            verified_steps=(spec.trial_id, spec.app_target, "verified"),
            success_count=1,
            last_verified_checkpoint=cp_hash,
            attestation=LEARNED_STRUCTURAL,
        )
        try:
            self.soul_store.append_soul_skill(soul_id, skill)
        except KeyError:
            self.rslz_store.append_soul_skill(soul_id, skill)


_ENGINE: ChironTrialEngine | None = None


def default_engine() -> ChironTrialEngine:
    global _ENGINE
    if _ENGINE is None:
        _ENGINE = ChironTrialEngine()
    return _ENGINE


def set_engine(engine: ChironTrialEngine | None) -> None:
    global _ENGINE
    _ENGINE = engine


# Imported by routes for 429 mapping.
AcademyQuotaExceeded = QuotaExceeded
