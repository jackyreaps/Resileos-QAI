"""Metis + Athena fail-closed Soul executor.

Every step re-verifies the soul:charter HMAC-SHA3-256 signature and the
domain allow-list. Autonomous actions run immediately. Gated actions
pause at AWAITING_APPROVAL until a single-use 5-minute HMAC token is
consumed. External outputs are tagged UNVERIFIED_EXTERNAL.
"""
from __future__ import annotations

import hashlib
import json
from typing import Any, Callable, Mapping
from urllib.parse import urlparse

from resileos.agents.compute_gate import ComputeGate, ComputeGateError
from resileos.agents.contracts import CREST_MAP, STEP_COSTS
from resileos.agents.internal_dispatch import default_engines, try_internal
from resileos.agents.schemas import (
    LEARNED_STRUCTURAL,
    UNVERIFIED_EXTERNAL,
    AgentSoulManifest,
)
from resileos.agents.styx_ferry import StyxFerryBoundary, zero_secret_dict

EXTERNAL_ACTIONS = frozenset({"monid_runner", "export_asset", "deploy_scene"})


class ExecutorBlocked(PermissionError):
    """Fail-closed executor refusal."""


def necessity_audit(output: Mapping[str, Any] | None, *, attestation: str, checkpoint_hash: str) -> bool:
    """Promote only after a structural audit and a verified checkpoint."""
    if not output:
        return False
    if str(attestation) != LEARNED_STRUCTURAL:
        return False
    digest = str(checkpoint_hash or "")
    return len(digest) == 64 and all(c in "0123456789abcdef" for c in digest.lower())


def tag_unverified_external(output: Any, *, source: str = "external") -> dict[str, Any]:
    payload = dict(output) if isinstance(output, Mapping) else {"value": output}
    payload["taint"] = UNVERIFIED_EXTERNAL
    payload["attestation"] = UNVERIFIED_EXTERNAL
    payload["provenance"] = UNVERIFIED_EXTERNAL
    payload["source"] = source
    payload["promotable"] = False
    return payload


def _domain_of(step: Mapping[str, Any]) -> str:
    if step.get("domain"):
        return str(step.get("domain") or "")
    url = str(step.get("url") or step.get("input", {}).get("url") or "")
    if url:
        host = urlparse(url).hostname or ""
        return host
    return ""


def _hash_entry(entry: Mapping[str, Any]) -> str:
    body = {k: v for k, v in entry.items() if k != "hash"}
    raw = json.dumps(body, sort_keys=True, separators=(",", ":"), default=str)
    return hashlib.sha3_256(raw.encode("utf-8")).hexdigest()


class TaskExecutor:
    def __init__(
        self,
        *,
        signing_key: bytes | str,
        ferry: StyxFerryBoundary,
        compute_gate: ComputeGate | None = None,
        engines: dict[str, Callable] | None = None,
        read_view: Any = None,
        chain: list[dict[str, Any]] | None = None,
        vault_lookup: Callable[[str, str], bytes | None] | None = None,
        on_checkpoint: Callable[[str, dict[str, Any]], str] | None = None,
    ):
        self.signing_key = signing_key
        self.ferry = ferry
        self.compute_gate = compute_gate
        self.engines = engines if engines is not None else default_engines()
        self.read_view = read_view
        self.chain = chain if chain is not None else []
        self.vault_lookup = vault_lookup
        self.on_checkpoint = on_checkpoint
        self.last_secret_ctx: dict[str, Any] | None = None

    def _verify_charter(self, soul: AgentSoulManifest) -> None:
        if soul.charter.soul_id != soul.soul_id:
            raise ExecutorBlocked("soul:charter soul_id mismatch")
        if not soul.charter.verify(self.signing_key):
            raise ExecutorBlocked("tampered soul:charter")

    def execute_step(
        self,
        soul: AgentSoulManifest,
        step: Mapping[str, Any],
        *,
        approval_token: Mapping[str, Any] | None = None,
        bound_slots: Mapping[str, bytes] | None = None,
        now: float | None = None,
        raise_inside: bool = False,
    ) -> dict[str, Any]:
        self._verify_charter(soul)
        action = str(step.get("action") or "")
        domain = _domain_of(step)
        if domain and not soul.charter.allows_domain(domain):
            return self._blocked(soul, action, "out-of-charter domain")
        tier = soul.charter.action_tier(action)
        if tier == "FORBIDDEN":
            return self._blocked(soul, action, "out-of-charter action")
        if self.compute_gate is not None:
            try:
                self.compute_gate.admit(action)
            except ComputeGateError as exc:
                return self._blocked(soul, action, str(exc))
        if tier == "GATED_WRITE":
            if not approval_token:
                return {
                    "status": "AWAITING_APPROVAL",
                    "action": action,
                    "soul_id": soul.soul_id,
                    "ttl_seconds": 300,
                    "taint": None,
                }
            if not self.ferry.verify_and_consume_approval_token(
                approval_token, soul_id=soul.soul_id, action=action, now=now
            ):
                return self._blocked(soul, action, "invalid, expired, or reused approval token")

        secret_ctx: dict[str, Any] = {}
        self.last_secret_ctx = secret_ctx
        try:
            slots = dict(bound_slots or {})
            if not slots and self.vault_lookup is not None:
                for obol in soul.required_obols:
                    blob = self.vault_lookup(soul.soul_id, obol.slot_id)
                    if blob:
                        slots[obol.slot_id] = blob
            if slots:
                hydrated = self.ferry.hydrate_for_execution(soul.soul_id, slots)
                secret_ctx.update(hydrated)
            if raise_inside:
                raise RuntimeError("forced executor failure")
            output = self._run_action(soul, action, step, secret_ctx)
            external = action in EXTERNAL_ACTIONS or bool(step.get("external"))
            if external:
                tagged = tag_unverified_external(output, source=action)
                if self.read_view is not None:
                    tagged["read_view_taint"] = UNVERIFIED_EXTERNAL
                    tagged["titanos_read_view"] = "UNVERIFIED_EXTERNAL"
                output = tagged
            checkpoint = self._record(soul, action, output)
            return {
                "status": "COMPLETED",
                "action": action,
                "soul_id": soul.soul_id,
                "output": output,
                "taint": output.get("taint") if isinstance(output, dict) else None,
                "checkpoint_hash": checkpoint,
                "event": "AGENT_STEP_EXECUTED",
            }
        finally:
            zero_secret_dict(secret_ctx)
            self.last_secret_ctx = secret_ctx

    def _run_action(
        self,
        soul: AgentSoulManifest,
        action: str,
        step: Mapping[str, Any],
        secret_ctx: Mapping[str, Any],
    ) -> dict[str, Any]:
        internal = try_internal({"action": action, "input": step.get("input") or {}}, self.engines)
        if internal is not None:
            return {"result": internal, "soul_id": soul.soul_id, "action": action}
        if action in {"read", "monid_runner"}:
            query = (step.get("input") or {}).get("query") or step.get("query") or ""
            viewed = None
            if self.read_view is not None and hasattr(self.read_view, "ask") and query:
                viewed = {"ask": str(query), "note": "read-only Titanos view"}
            return {
                "provider": "monid" if action == "monid_runner" else "local",
                "query": query,
                "hydrated_slots": sorted(secret_ctx),
                "view": viewed,
                "result": (step.get("input") or {}).get("fixture") or f"audit:{query or 'empty'}",
            }
        if action in {"preview_scene", "export_asset", "deploy_scene"}:
            return {
                "action": action,
                "scene": (step.get("input") or {}).get("scene") or "preview",
                "hydrated_slots": sorted(secret_ctx),
            }
        return {"action": action, "echo": dict(step.get("input") or {})}

    def _record(self, soul: AgentSoulManifest, action: str, output: Any) -> str:
        prev = self.chain[-1]["hash"] if self.chain else soul.checkpoint_hash
        entry = {
            "action": "AGENT_STEP_EXECUTED",
            "soul_id": soul.soul_id,
            "step": action,
            "prev_hash": prev,
            "output_digest": hashlib.sha3_256(
                json.dumps(output, sort_keys=True, default=str).encode("utf-8")
            ).hexdigest(),
        }
        entry["hash"] = _hash_entry(entry)
        self.chain.append(entry)
        if self.on_checkpoint is not None:
            return self.on_checkpoint(soul.soul_id, entry)
        return str(entry["hash"])

    def _blocked(self, soul: AgentSoulManifest, action: str, reason: str) -> dict[str, Any]:
        return {
            "status": "BLOCKED",
            "action": action,
            "soul_id": soul.soul_id,
            "reason": reason,
        }

    def promote_skill(self, soul: AgentSoulManifest, output: Mapping[str, Any], checkpoint_hash: str) -> bool:
        taint = str(output.get("taint") or output.get("attestation") or "")
        if taint == UNVERIFIED_EXTERNAL:
            if not necessity_audit(output, attestation=LEARNED_STRUCTURAL, checkpoint_hash=checkpoint_hash):
                return False
            return False
        return necessity_audit(output, attestation=str(output.get("attestation") or ""), checkpoint_hash=checkpoint_hash)


class CheckpointChain:
    """Append-only SHA3-256 checkpoint chain."""

    def __init__(self) -> None:
        self.entries: list[dict[str, Any]] = []

    def append(self, payload: Mapping[str, Any]) -> str:
        prev = str(self.entries[-1]["hash"]) if self.entries else ""
        entry = dict(payload)
        entry["prev_hash"] = prev
        entry["hash"] = _hash_entry({k: v for k, v in entry.items() if k != "hash"})
        self.entries.append(entry)
        return str(entry["hash"])

    def verify(self) -> bool:
        prev = ""
        for entry in self.entries:
            if str(entry.get("prev_hash") or "") != prev:
                return False
            expected = _hash_entry({k: v for k, v in entry.items() if k != "hash"})
            if str(entry.get("hash") or "") != expected:
                return False
            prev = str(entry["hash"])
        return True


class HadesCache:
    """In-memory Hades lesson cache. Lessons stay local to the Soul."""

    def __init__(self) -> None:
        self._lessons: dict[str, list[dict[str, Any]]] = {}

    def remember(self, soul_id: str, lesson: Mapping[str, Any]) -> None:
        self._lessons.setdefault(str(soul_id), []).append(dict(lesson))

    def lessons(self, soul_id: str) -> list[dict[str, Any]]:
        return [dict(row) for row in self._lessons.get(str(soul_id), [])]


class PolicyGatedTaskExecutor:
    """Charter-gated executor with approval, Hades cache, and checkpoint chain."""

    def __init__(self, inner: TaskExecutor, hades: HadesCache | None = None):
        self.inner = inner
        self.hades = hades or HadesCache()
        self.chain = CheckpointChain()
        self.pending: dict[str, dict[str, Any]] = {}
        self.step_costs = dict(STEP_COSTS)
        self.crest_map = dict(CREST_MAP)

    def evaluate_step_gate(self, soul: AgentSoulManifest, step: Mapping[str, Any]) -> dict[str, Any]:
        try:
            self.inner._verify_charter(soul)
        except ExecutorBlocked as exc:
            return {"allowed": False, "status": "BLOCKED", "reason": str(exc)}
        action = str(step.get("action") or "")
        domain = _domain_of(step)
        if domain and not soul.charter.allows_domain(domain):
            return {"allowed": False, "status": "BLOCKED", "reason": "out-of-charter domain"}
        tier = soul.charter.action_tier(action)
        if tier == "FORBIDDEN":
            return {"allowed": False, "status": "BLOCKED", "reason": "out-of-charter action"}
        if tier == "GATED_WRITE":
            return {"allowed": False, "status": "AWAITING_APPROVAL", "tier": tier, "action": action}
        return {"allowed": True, "status": "READY", "tier": tier, "action": action}

    def run_step(
        self,
        soul: AgentSoulManifest,
        step: Mapping[str, Any],
        *,
        approval_token: Mapping[str, Any] | None = None,
        task_id: str | None = None,
    ) -> dict[str, Any]:
        gate = self.evaluate_step_gate(soul, step)
        if gate["status"] == "BLOCKED":
            return gate
        result = self.inner.execute_step(soul, step, approval_token=approval_token)
        if result.get("status") == "AWAITING_APPROVAL":
            token = self.inner.ferry.mint_approval_token(soul.soul_id, str(step.get("action") or ""))
            tid = task_id or str(token["nonce"])
            self.pending[tid] = {"soul": soul, "step": dict(step), "token": token}
            result["task_id"] = tid
            result["expires_at"] = token["expires_at"]
            result["approval_token"] = token
            return result
        if result.get("status") == "COMPLETED":
            digest = self.chain.append(
                {
                    "action": "AGENT_STEP_EXECUTED",
                    "soul_id": soul.soul_id,
                    "step": step.get("action"),
                    "status": result.get("status"),
                }
            )
            result["chain_hash"] = digest
            result["chain_ok"] = self.chain.verify()
            self.hades.remember(
                soul.soul_id,
                {
                    "action": step.get("action"),
                    "status": result.get("status"),
                    "taint": result.get("taint"),
                    "checkpoint_hash": digest,
                },
            )
        return result

    def approve(self, task_id: str) -> dict[str, Any]:
        pending = self.pending.get(task_id)
        if not pending:
            return {"status": "BLOCKED", "reason": "unknown task"}
        result = self.run_step(
            pending["soul"],
            pending["step"],
            approval_token=pending["token"],
            task_id=task_id,
        )
        self.pending.pop(task_id, None)
        return result

    def decline(self, task_id: str) -> dict[str, Any]:
        pending = self.pending.pop(task_id, None)
        if not pending:
            return {"status": "BLOCKED", "reason": "unknown task"}
        return {"status": "DECLINED", "task_id": task_id, "soul_id": pending["soul"].soul_id}
