"""Soul CRUD, clone isolation, obol bind/revoke, step execution, .rslz export."""
from __future__ import annotations

from typing import Any, Callable, Optional

from resileos.agents.commitment import check_gate
from resileos.agents.compute_gate import ComputeGate
from resileos.agents.contracts import emit_for_output
from resileos.agents.schemas import RENDER_TIERS, list_blueprints
from resileos.agents.soul_store import default_soul_store
from resileos.agents.task_executor import TaskExecutor
from resileos.spectral.types_and_proxy import TitanosReadView


def _executor(store, get_titanos: Callable[[], Any] | None = None) -> TaskExecutor:
    view = None
    if get_titanos is not None:
        try:
            view = TitanosReadView.from_titanos(get_titanos())
        except Exception:
            view = None
    remaining = int(store.commitment.remaining_steps or 0)
    return TaskExecutor(
        signing_key=store.signing_key,
        ferry=store.ferry,
        compute_gate=ComputeGate(remaining),
        read_view=view,
        vault_lookup=store.ciphertext,
        on_checkpoint=store.append_checkpoint,
    )


def register_soul_routes(
    app: Any,
    auth_dep: Any,
    *,
    get_titanos: Optional[Callable[[], Any]] = None,
) -> None:
    from fastapi import Body, Depends, HTTPException, Query

    deps = [Depends(auth_dep)]

    @app.get("/api/souls", dependencies=deps)
    def list_souls() -> dict[str, Any]:
        store = default_soul_store()
        return {
            "souls": store.list_souls(),
            "blueprints": list_blueprints(),
            "commitment_tier": store.commitment.tier,
        }

    @app.post("/api/souls", dependencies=deps)
    def create_soul(payload: dict[str, Any] = Body(...)) -> dict[str, Any]:
        store = default_soul_store()
        blueprint_id = str(payload.get("blueprint_id") or "research_fact_audit")
        try:
            manifest = store.create_from_blueprint(blueprint_id, name=payload.get("name"))
        except KeyError as exc:
            raise HTTPException(400, str(exc)) from exc
        except PermissionError as exc:
            raise HTTPException(403, str(exc)) from exc
        return store.public_view(manifest.soul_id)

    @app.get("/api/souls/{soul_id}", dependencies=deps)
    def get_soul(soul_id: str) -> dict[str, Any]:
        store = default_soul_store()
        try:
            return store.public_view(soul_id)
        except KeyError as exc:
            raise HTTPException(404, "unknown soul") from exc

    @app.put("/api/souls/{soul_id}", dependencies=deps)
    def update_soul(soul_id: str, payload: dict[str, Any] = Body(...)) -> dict[str, Any]:
        store = default_soul_store()
        wanted = payload.get("default_tier")
        if wanted is not None:
            tier = str(wanted)
            if tier not in RENDER_TIERS:
                raise HTTPException(400, "unknown render tier")
            if not check_gate(store.commitment, "render", render_tier=tier):
                raise HTTPException(403, "render tier exceeds commitment cap")
        costume = payload.get("equipped_costume")
        if costume:
            try:
                wardrobe = {item.costume_id for item in store.get(soul_id).wardrobe}
            except KeyError as exc:
                raise HTTPException(404, "unknown soul") from exc
            if str(costume) not in wardrobe:
                raise HTTPException(400, "costume is not in this Soul wardrobe")
        try:
            store.update(soul_id, payload)
            return store.public_view(soul_id)
        except KeyError as exc:
            raise HTTPException(404, "unknown soul") from exc
        except PermissionError as exc:
            raise HTTPException(403, str(exc)) from exc

    @app.get("/api/souls/{soul_id}/chronicle", dependencies=deps)
    def soul_chronicle(soul_id: str) -> dict[str, Any]:
        store = default_soul_store()
        try:
            view = store.public_view(soul_id)
        except KeyError as exc:
            raise HTTPException(404, "unknown soul") from exc
        chain = list(store.chains.get(soul_id) or [])
        birth = str((chain[0] or {}).get("hash") or view.get("checkpoint_hash") or "")
        skills = view.get("skills") or []
        wardrobe = view.get("wardrobe") or []
        events = [
            {"kind": "birth", "label": f"Born at {birth[:8]}…" if birth else "Born"},
            {
                "kind": "skill",
                "label": f"{len(skills)} verified skill sequence" + ("" if len(skills) == 1 else "s"),
            },
        ]
        if view.get("equipped_costume"):
            events.append({"kind": "costume", "label": f"Wearing {view.get('equipped_costume')}"})
        elif wardrobe:
            events.append({"kind": "costume", "label": f"{len(wardrobe)} costume pack" + ("" if len(wardrobe) == 1 else "s")})
        return {
            "soul_id": soul_id,
            "name": view.get("name"),
            "birth_hash": birth,
            "checkpoint_hash": view.get("checkpoint_hash"),
            "chain_length": len(chain),
            "derivations": max(0, len(chain) - 1),
            "skills": skills,
            "wardrobe": wardrobe,
            "equipped_costume": view.get("equipped_costume"),
            "default_tier": view.get("default_tier"),
            "parent_soul_id": view.get("parent_soul_id"),
            "events": events,
        }

    @app.delete("/api/souls/{soul_id}", dependencies=deps)
    def delete_soul(soul_id: str) -> dict[str, Any]:
        store = default_soul_store()
        try:
            store.delete(soul_id)
        except KeyError as exc:
            raise HTTPException(404, "unknown soul") from exc
        return {"deleted": True, "soul_id": soul_id}

    @app.post("/api/souls/{soul_id}/clone", dependencies=deps)
    def clone_soul(soul_id: str) -> dict[str, Any]:
        store = default_soul_store()
        try:
            cloned = store.clone(soul_id)
        except KeyError as exc:
            raise HTTPException(404, "unknown soul") from exc
        except PermissionError as exc:
            raise HTTPException(403, str(exc)) from exc
        view = store.public_view(cloned.soul_id)
        view["parent_soul_id"] = soul_id
        view["obols_unbound"] = True
        return view

    @app.post("/api/souls/{soul_id}/obols/{slot_id}/bind", dependencies=deps)
    def bind_obol(soul_id: str, slot_id: str, payload: dict[str, Any] = Body(...)) -> dict[str, Any]:
        store = default_soul_store()
        secret = str(payload.get("secret") or payload.get("value") or "")
        if not secret:
            raise HTTPException(400, "secret is required to bind an obol")
        try:
            result = store.bind_obol(soul_id, slot_id, secret)
        except KeyError as exc:
            raise HTTPException(404, "unknown soul or slot") from exc
        except PermissionError as exc:
            raise HTTPException(403, str(exc)) from exc
        result["secret_stored"] = False
        return result

    @app.post("/api/souls/{soul_id}/obols/{slot_id}/revoke", dependencies=deps)
    def revoke_obol(soul_id: str, slot_id: str) -> dict[str, Any]:
        store = default_soul_store()
        try:
            return store.revoke_obol(soul_id, slot_id)
        except KeyError as exc:
            raise HTTPException(404, "unknown soul") from exc

    @app.post("/api/souls/{soul_id}/steps", dependencies=deps)
    def execute_step(soul_id: str, payload: dict[str, Any] = Body(...)) -> dict[str, Any]:
        store = default_soul_store()
        try:
            soul = store.get(soul_id)
        except KeyError as exc:
            raise HTTPException(404, "unknown soul") from exc
        executor = _executor(store, get_titanos)
        try:
            result = executor.execute_step(
                soul,
                payload,
                approval_token=payload.get("approval_token"),
            )
        except PermissionError as exc:
            raise HTTPException(403, str(exc)) from exc
        store.commitment.remaining_steps = executor.compute_gate.remaining_steps if executor.compute_gate else store.commitment.remaining_steps
        if result.get("status") == "AWAITING_APPROVAL":
            token = store.ferry.mint_approval_token(soul_id, str(payload.get("action") or ""))
            pending_id = token["nonce"]
            store.pending[pending_id] = {
                "soul_id": soul_id,
                "step": dict(payload),
                "token": token,
            }
            result["pending_id"] = pending_id
            result["expires_at"] = token["expires_at"]
            result["approval_token"] = {
                "nonce": token["nonce"],
                "expires_at": token["expires_at"],
                "issued_at": token["issued_at"],
                "ttl_seconds": token["ttl_seconds"],
                "action": token["action"],
                "soul_id": token["soul_id"],
            }
        if result.get("status") == "COMPLETED":
            output = result.get("output") or {}
            taint = str(output.get("taint") or result.get("taint") or "")
            if taint:
                result["guild"] = emit_for_output(
                    attestation=taint if taint != "LEARNED_STRUCTURAL" else "UNVERIFIED_EXTERNAL",
                    artifact_ref=f"soul:{soul_id}:{payload.get('action')}",
                    artifact_hash=str(result.get("checkpoint_hash") or ""),
                )
        return result

    @app.post("/api/souls/{soul_id}/steps/approve", dependencies=deps)
    def approve_step(soul_id: str, payload: dict[str, Any] = Body(...)) -> dict[str, Any]:
        store = default_soul_store()
        pending_id = str(payload.get("pending_id") or payload.get("nonce") or "")
        pending = store.pending.get(pending_id)
        if not pending or pending.get("soul_id") != soul_id:
            raise HTTPException(404, "unknown pending step")
        try:
            soul = store.get(soul_id)
        except KeyError as exc:
            raise HTTPException(404, "unknown soul") from exc
        token = dict(pending["token"])
        executor = _executor(store, get_titanos)
        result = executor.execute_step(soul, pending["step"], approval_token=token)
        store.pending.pop(pending_id, None)
        return result

    @app.post("/api/souls/{soul_id}/steps/decline", dependencies=deps)
    def decline_step(soul_id: str, payload: dict[str, Any] = Body(...)) -> dict[str, Any]:
        store = default_soul_store()
        pending_id = str(payload.get("pending_id") or payload.get("nonce") or "")
        pending = store.pending.pop(pending_id, None)
        if not pending or pending.get("soul_id") != soul_id:
            raise HTTPException(404, "unknown pending step")
        return {"status": "DECLINED", "soul_id": soul_id, "pending_id": pending_id}

    @app.get("/api/souls/{soul_id}/export", dependencies=deps)
    def export_soul(soul_id: str, download: bool = Query(False)) -> dict[str, Any]:
        store = default_soul_store()
        try:
            payload = store.export_rslz(soul_id)
        except KeyError as exc:
            raise HTTPException(404, "unknown soul") from exc
        payload["download"] = bool(download)
        return payload
