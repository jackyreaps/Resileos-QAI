"""Deterministic multi-Soul party routing. No LLM. Least privilege."""
from __future__ import annotations

import hashlib
import json
from typing import Any, Mapping

from resileos.agents.commitment import CommitmentState, form_party
from resileos.agents.compute_gate import ComputeGate
from resileos.agents.schemas import UNVERIFIED_EXTERNAL, AgentSoulManifest
from resileos.agents.task_executor import TaskExecutor, tag_unverified_external


def _digest(payload: Any) -> str:
    raw = json.dumps(payload, sort_keys=True, separators=(",", ":"), default=str)
    return hashlib.sha3_256(raw.encode("utf-8")).hexdigest()


class PartyOrchestrator:
    def __init__(
        self,
        souls: Mapping[str, AgentSoulManifest],
        executor: TaskExecutor,
        *,
        commitment: CommitmentState | None = None,
        compute_gate: ComputeGate | None = None,
    ):
        self.souls = dict(souls)
        self.executor = executor
        self.commitment = commitment or CommitmentState(tier="SPECIALIST")
        self.compute_gate = compute_gate

    def open_party(self, soul_ids: list[str]) -> dict[str, Any]:
        return form_party(self.commitment, soul_ids)

    def route(self, intent_signature: str, party_ids: list[str]) -> AgentSoulManifest:
        """Pick the first matching Hades skill in soul_id order. No model call."""
        wanted = str(intent_signature or "")
        for soul_id in sorted(party_ids):
            soul = self.souls[soul_id]
            for skill in soul.skills:
                if skill.intent_signature == wanted and skill.attestation == "LEARNED_STRUCTURAL":
                    return soul
        raise PermissionError(f"no party Soul holds a verified skill for {wanted}")

    def execute_party_step(
        self,
        party_ids: list[str],
        step: Mapping[str, Any],
        *,
        approval_tokens: Mapping[str, Mapping[str, Any]] | None = None,
        inbound_taint: str | None = None,
    ) -> dict[str, Any]:
        self.open_party(party_ids)
        intent = str(step.get("intent_signature") or step.get("action") or "")
        actor = self.route(intent, party_ids) if step.get("intent_signature") else self.souls[sorted(party_ids)[0]]
        action = str(step.get("action") or "")
        token = None
        if approval_tokens:
            token = approval_tokens.get(actor.soul_id)
        if actor.charter.action_tier(action) == "GATED_WRITE" and not token:
            return {
                "status": "BLOCKED",
                "reason": "gated_actions require a per-Soul approval token",
                "soul_id": actor.soul_id,
                "taint": inbound_taint,
            }
        if self.compute_gate is not None:
            self.compute_gate.admit("party_step")
        result = self.executor.execute_step(actor, step, approval_token=token)
        output = result.get("output")
        taint = inbound_taint or result.get("taint")
        if taint == UNVERIFIED_EXTERNAL or (isinstance(output, dict) and output.get("taint") == UNVERIFIED_EXTERNAL):
            tagged = tag_unverified_external(output or {}, source="party")
            result["output"] = tagged
            result["taint"] = UNVERIFIED_EXTERNAL
        receipt = {
            "party": list(party_ids),
            "actor": actor.soul_id,
            "action": action,
            "status": result.get("status"),
            "taint": result.get("taint"),
            "checkpoint_hash": result.get("checkpoint_hash"),
        }
        receipt["digest"] = _digest(receipt)
        result["receipt"] = receipt
        result["handoff"] = {
            "from": actor.soul_id,
            "taint": result.get("taint") or inbound_taint,
            "result_is_data": True,
        }
        return result

    def handoff(
        self,
        producer: str,
        consumer: str,
        result: Mapping[str, Any],
    ) -> dict[str, Any]:
        taint = result.get("taint") or (result.get("output") or {}).get("taint")
        payload = {
            "from": producer,
            "to": consumer,
            "result": dict(result),
            "taint": taint,
            "authority_transferred": False,
        }
        if taint == UNVERIFIED_EXTERNAL:
            payload["taint"] = UNVERIFIED_EXTERNAL
            payload["promotable"] = False
        payload["digest"] = _digest(payload)
        return payload
