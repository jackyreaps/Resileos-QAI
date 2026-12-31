"""World Forge and social lobby routes. Auth matches the soul/chiron surface."""
from __future__ import annotations

from typing import Any

from resileos.agents.rslz_exporter import ExportRejected
from resileos.agents.soul_store import default_soul_store
from resileos.agents.styx_ferry import StyxError
from resileos.storage.rslz_gate import BoundaryViolation, ConflictViolation, TaintViolation
from resileos.worlds.world_engine import IsolationError, default_world_engine
from resileos.worlds.world_store import default_world_catalog


def register_world_routes(app: Any, auth_dep: Any) -> None:
    from fastapi import Body, Depends, HTTPException, Query

    deps = [Depends(auth_dep)]

    def _engine():
        return default_world_engine()

    def _http_error(exc: Exception) -> HTTPException:
        if isinstance(exc, KeyError):
            return HTTPException(404, str(exc).strip("'") or "not found")
        if isinstance(exc, (PermissionError, IsolationError, StyxError, BoundaryViolation, TaintViolation)):
            return HTTPException(403, str(exc))
        if isinstance(exc, (ValueError, ConflictViolation, ExportRejected)):
            return HTTPException(400, str(exc))
        return HTTPException(500, "world forge failed")

    @app.get("/api/worlds/directory", dependencies=deps)
    def list_world_directory(
        q: str = Query(default=""),
        genre: str = Query(default=""),
        sort: str = Query(default="rank"),
    ) -> dict[str, Any]:
        return _engine().directory(query=q, genre=genre, sort=sort)

    @app.get("/api/worlds/mine", dependencies=deps)
    def list_my_worlds(owner_id: str = Query(default="anon")) -> dict[str, Any]:
        return {"owner_id": owner_id, "worlds": _engine().list_mine(owner_id)}

    @app.post("/api/worlds/assist", dependencies=deps)
    def assist_world_draft(payload: dict[str, Any] = Body(...)) -> dict[str, Any]:
        brief = str(payload.get("brief") or payload.get("prompt") or "")
        return _engine().assist_draft(
            brief,
            genre=payload.get("genre"),
            title=payload.get("title"),
            creator_handle=str(payload.get("creator_handle") or "creator"),
        )

    @app.post("/api/worlds/draft", dependencies=deps)
    def save_world_draft(payload: dict[str, Any] = Body(...)) -> dict[str, Any]:
        owner_id = str(payload.get("owner_id") or payload.get("creator_id") or "anon")
        draft_id = str(payload.get("draft_id") or "draft")
        revision = int(payload.get("revision") or 1)
        try:
            saved = _engine().save_draft(owner_id, draft_id, revision, payload)
        except Exception as exc:
            raise _http_error(exc) from exc
        return {"status": "SAVED", "draft": saved}

    @app.post("/api/worlds/publish", dependencies=deps)
    def publish_world(payload: dict[str, Any] = Body(...)) -> dict[str, Any]:
        bundle = dict(payload.get("bundle") or payload)
        try:
            return _engine().publish_world(bundle)
        except Exception as exc:
            raise _http_error(exc) from exc

    @app.get("/api/worlds/sessions/{session_id}", dependencies=deps)
    def get_world_session(session_id: str) -> dict[str, Any]:
        try:
            return _engine().session_state(session_id)
        except Exception as exc:
            raise _http_error(exc) from exc

    @app.get("/api/worlds/{world_id}/metrics", dependencies=deps)
    def world_metrics(world_id: str) -> dict[str, Any]:
        _engine().ensure_seeds()
        if default_world_catalog().get_public_world(world_id) is None:
            raise HTTPException(404, f"World '{world_id}' not found.")
        return _engine().compute_creator_metrics(world_id, "world_shard").to_dict()

    @app.get("/api/worlds/{world_id}", dependencies=deps)
    def world_detail(world_id: str) -> dict[str, Any]:
        try:
            return _engine().world_detail(world_id)
        except Exception as exc:
            raise _http_error(exc) from exc

    @app.post("/api/worlds/{world_id}/fork", dependencies=deps)
    def fork_world(world_id: str, payload: dict[str, Any] | None = Body(default=None)) -> dict[str, Any]:
        body = dict(payload or {})
        owner_id = str(body.get("owner_id") or body.get("creator_id") or "anon")
        handle = str(body.get("owner_handle") or body.get("creator_handle") or owner_id)
        try:
            bundle = _engine().fork_world_for_user(
                world_id,
                owner_id,
                handle,
                custom_title=body.get("title") or body.get("custom_title"),
            )
        except Exception as exc:
            raise _http_error(exc) from exc
        return {"status": "FORKED", "bundle": bundle, "world_id": bundle["manifest"]["world_id"]}

    @app.post("/api/worlds/{world_id}/enter", dependencies=deps)
    def enter_world(world_id: str, payload: dict[str, Any] | None = Body(default=None)) -> dict[str, Any]:
        body = dict(payload or {})
        player_id = str(body.get("player_id") or body.get("owner_id") or "anon")
        soul_id = str(body.get("soul_id") or "")
        store = default_soul_store()
        try:
            if soul_id:
                soul = store.get(soul_id)
            else:
                souls = store.list_souls()
                if not souls:
                    store.seed_defaults()
                    souls = store.list_souls()
                soul = store.get(str(souls[0]["soul_id"]))
            return _engine().enter_world_session(player_id, soul, world_id)
        except Exception as exc:
            raise _http_error(exc) from exc

    @app.post("/api/worlds/{world_id}/sessions/{session_id}/visit", dependencies=deps)
    def visit_world_location(
        world_id: str,
        session_id: str,
        payload: dict[str, Any] | None = Body(default=None),
    ) -> dict[str, Any]:
        body = dict(payload or {})
        try:
            state = _engine().session_state(session_id)
            if str(state.get("world_id") or "") != world_id:
                raise KeyError("session does not belong to this world")
            return _engine().visit_location(session_id, str(body.get("location") or body.get("location_id") or ""))
        except Exception as exc:
            raise _http_error(exc) from exc

    @app.post("/api/worlds/{world_id}/sessions/{session_id}/prove", dependencies=deps)
    def prove_world_conclusion(
        world_id: str,
        session_id: str,
        payload: dict[str, Any] | None = Body(default=None),
    ) -> dict[str, Any]:
        body = dict(payload or {})
        try:
            state = _engine().session_state(session_id)
            if str(state.get("world_id") or "") != world_id:
                raise KeyError("session does not belong to this world")
            return _engine().prove_conclusion(session_id, str(body.get("conclusion") or ""))
        except Exception as exc:
            raise _http_error(exc) from exc

    @app.post("/api/worlds/{world_id}/sessions/{session_id}/verify-quest", dependencies=deps)
    def verify_world_quest(
        world_id: str,
        session_id: str,
        payload: dict[str, Any] | None = Body(default=None),
    ) -> dict[str, Any]:
        body = dict(payload or {})
        trigger_id = str(body.get("trigger_id") or "")
        soul_id = str(body.get("soul_id") or "")
        store = default_soul_store()
        try:
            state = _engine().session_state(session_id)
            soul_id = soul_id or str(state.get("soul_id") or "")
            soul = store.get(soul_id)
            return _engine().check_and_award_quest_clear(session_id, soul, world_id, trigger_id)
        except Exception as exc:
            raise _http_error(exc) from exc
