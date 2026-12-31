"""Agent vault, task, party, and export routes.

User auth runs first. Every mutation also passes ``check_gate()``.
"""
from __future__ import annotations

from typing import Any, Callable, Optional

from resileos.agents.commitment import check_gate
from resileos.agents.compute_gate import ComputeGate
from resileos.agents.credential_vault import AgentVault, VaultError
from resileos.agents.party_orchestrator import PartyOrchestrator
from resileos.agents.rslz_exporter import SecurityViolation, export as export_rslz
from resileos.agents.schemas import list_blueprints
from resileos.agents.soul_store import default_soul_store, master_key
from resileos.agents.task_executor import PolicyGatedTaskExecutor, TaskExecutor

_VAULTS: dict[str, AgentVault] = {}
_EXECUTORS: dict[str, PolicyGatedTaskExecutor] = {}
_PARTIES: dict[str, dict[str, Any]] = {}


def _vault(agent_id: str) -> AgentVault:
    if agent_id not in _VAULTS:
        _VAULTS[agent_id] = AgentVault(master_key(), agent_id)
    return _VAULTS[agent_id]


def _policy(store) -> PolicyGatedTaskExecutor:
    remaining = int(store.commitment.remaining_steps or 0)
    inner = TaskExecutor(
        signing_key=store.signing_key,
        ferry=store.ferry,
        compute_gate=ComputeGate(remaining),
        vault_lookup=store.ciphertext,
        on_checkpoint=store.append_checkpoint,
    )
    return PolicyGatedTaskExecutor(inner)


def _executor_for(store, agent_id: str) -> PolicyGatedTaskExecutor:
    if agent_id not in _EXECUTORS:
        _EXECUTORS[agent_id] = _policy(store)
    return _EXECUTORS[agent_id]


def reset_agent_runtime() -> None:
    _VAULTS.clear()
    _EXECUTORS.clear()
    _PARTIES.clear()


def register_agent_routes(
    app: Any,
    auth_dep: Any,
    *,
    get_titanos: Optional[Callable[[], Any]] = None,
) -> None:
    from fastapi import Body, Depends, HTTPException, Query

    deps = [Depends(auth_dep)]

    def _require_soul(agent_id: str):
        store = default_soul_store()
        try:
            return store, store.get(agent_id)
        except KeyError as exc:
            raise HTTPException(404, "unknown agent") from exc

    def _mutate_gate(action: str, **kwargs: Any) -> None:
        store = default_soul_store()
        if not check_gate(store.commitment, action, **kwargs):
            raise HTTPException(403, f"commitment gate refused {action}")

    @app.get("/api/agents", dependencies=deps)
    def list_agents() -> dict[str, Any]:
        store = default_soul_store()
        return {
            "agents": store.list_souls(),
            "blueprints": list_blueprints(),
            "commitment_tier": store.commitment.tier,
            "remaining_steps": store.commitment.remaining_steps,
        }

    @app.get("/api/agents/commitment", dependencies=deps)
    def commitment_status() -> dict[str, Any]:
        from resileos.agents.commitment import limits_for, truth_verification_budget
        from resileos.agents.contracts import STEP_COSTS, TIER_LIMITS

        store = default_soul_store()
        limits = limits_for(store.commitment)
        return {
            "tier": store.commitment.tier,
            "souls": store.commitment.souls or len(store.souls),
            "worlds": store.commitment.worlds,
            "remaining_steps": store.commitment.remaining_steps,
            "limits": limits,
            "tiers": TIER_LIMITS,
            "step_costs": STEP_COSTS,
            "truth": truth_verification_budget(store.commitment),
            "pay_to_win": False,
        }

    @app.post("/api/agents", dependencies=deps)
    def create_agent(payload: dict[str, Any] = Body(...)) -> dict[str, Any]:
        _mutate_gate("create_soul")
        store = default_soul_store()
        blueprint_id = str(payload.get("blueprint_id") or "research_fact_audit")
        try:
            manifest = store.create_from_blueprint(blueprint_id, name=payload.get("name"))
        except KeyError as exc:
            raise HTTPException(400, str(exc)) from exc
        except PermissionError as exc:
            raise HTTPException(403, str(exc)) from exc
        return store.public_view(manifest.soul_id)

    @app.get("/api/agents/{agent_id}/credentials", dependencies=deps)
    def list_credentials(agent_id: str) -> dict[str, Any]:
        _require_soul(agent_id)
        vault = _vault(agent_id)
        return {"agent_id": agent_id, "credentials": vault.export_metadata()}

    @app.post("/api/agents/{agent_id}/credentials", dependencies=deps)
    def set_credential(agent_id: str, payload: dict[str, Any] = Body(...)) -> dict[str, Any]:
        _require_soul(agent_id)
        _mutate_gate("bind_obol")
        name = str(payload.get("name") or payload.get("slot_id") or "")
        secret = str(payload.get("secret") or payload.get("value") or "")
        if not name or not secret:
            raise HTTPException(400, "name and secret are required")
        store = default_soul_store()
        try:
            store.bind_obol(agent_id, name, secret)
        except KeyError:
            pass
        meta = _vault(agent_id).set(name, secret)
        return {"agent_id": agent_id, "credential": meta, "secret_returned": False}

    @app.delete("/api/agents/{agent_id}/credentials", dependencies=deps)
    def delete_credential(agent_id: str, name: str = Query(...)) -> dict[str, Any]:
        _require_soul(agent_id)
        _mutate_gate("bind_obol")
        store = default_soul_store()
        try:
            store.revoke_obol(agent_id, name)
        except KeyError as exc:
            raise HTTPException(404, "unknown agent") from exc
        result = _vault(agent_id).revoke(name)
        return {"agent_id": agent_id, **result}

    @app.post("/api/agents/{agent_id}/tasks", dependencies=deps)
    def create_task(agent_id: str, payload: dict[str, Any] = Body(...)) -> dict[str, Any]:
        store, soul = _require_soul(agent_id)
        _mutate_gate("spend_steps")
        executor = _executor_for(store, agent_id)
        try:
            result = executor.run_step(soul, payload, approval_token=payload.get("approval_token"))
        except PermissionError as exc:
            raise HTTPException(403, str(exc)) from exc
        if executor.inner.compute_gate is not None:
            store.commitment.remaining_steps = executor.inner.compute_gate.remaining_steps
        return result

    @app.post("/api/agents/{agent_id}/tasks/{task_id}/approval", dependencies=deps)
    def approve_task(agent_id: str, task_id: str, payload: dict[str, Any] = Body(default={})) -> dict[str, Any]:
        store, _soul = _require_soul(agent_id)
        _mutate_gate("spend_steps")
        executor = _executor_for(store, agent_id)
        decision = str((payload or {}).get("decision") or (payload or {}).get("action") or "approve").lower()
        if decision in {"decline", "deny", "reject"}:
            return executor.decline(task_id)
        return executor.approve(task_id)

    @app.get("/api/agents/{agent_id}/hades-lessons", dependencies=deps)
    def hades_lessons(agent_id: str) -> dict[str, Any]:
        store, _soul = _require_soul(agent_id)
        executor = _executor_for(store, agent_id)
        return {"agent_id": agent_id, "lessons": executor.hades.lessons(agent_id)}

    @app.post("/api/agents/{agent_id}/export", dependencies=deps)
    def export_agent(agent_id: str) -> dict[str, Any]:
        store, _soul = _require_soul(agent_id)
        _mutate_gate("spend_steps")
        payload = store.export_rslz(agent_id)
        try:
            scrubbed = export_rslz(payload, vault=_vault(agent_id), ferry=store.ferry)
        except SecurityViolation as exc:
            raise HTTPException(409, str(exc)) from exc
        return scrubbed

    @app.post("/api/agents/{agent_id}/party", dependencies=deps)
    def open_party(agent_id: str, payload: dict[str, Any] = Body(...)) -> dict[str, Any]:
        store, _soul = _require_soul(agent_id)
        members = [str(item) for item in (payload.get("members") or payload.get("soul_ids") or [])]
        if agent_id not in members:
            members = [agent_id, *members]
        _mutate_gate("form_party", party_size=len(members))
        souls = {sid: store.get(sid) for sid in members}
        executor = _executor_for(store, agent_id)
        party = PartyOrchestrator(souls, executor.inner, commitment=store.commitment)
        try:
            formed = party.open_party(members)
        except PermissionError as exc:
            raise HTTPException(403, str(exc)) from exc
        _PARTIES[agent_id] = {"members": members, "formed": formed}
        return formed

    @app.get("/api/agents/{agent_id}/party/plan", dependencies=deps)
    def party_plan(agent_id: str, intent: str = Query("fact_audit")) -> dict[str, Any]:
        store, _soul = _require_soul(agent_id)
        party = _PARTIES.get(agent_id)
        if not party:
            return {"agent_id": agent_id, "plan": [], "formed": False}
        members = list(party["members"])
        souls = {sid: store.get(sid) for sid in members}
        executor = _executor_for(store, agent_id)
        orchestrator = PartyOrchestrator(souls, executor.inner, commitment=store.commitment)
        try:
            actor = orchestrator.route(intent, members)
            routed = actor.soul_id
        except PermissionError:
            routed = None
        return {
            "agent_id": agent_id,
            "intent": intent,
            "members": members,
            "routed_soul_id": routed,
            "formed": True,
        }
