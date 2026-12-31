"""Chiron Academy trial routes. Auth matches the existing soul/agent surface."""
from __future__ import annotations

from typing import Any

from resileos.agents.schemas import ACADEMY_ARCHETYPES
from resileos.agents.soul_store import default_soul_store
from resileos.chiron.curriculum import get_trial
from resileos.chiron.evaluator import (
    AcademyQuotaExceeded,
    TrialLocked,
    TrialStepCapExceeded,
    default_engine,
)
from resileos.storage.rslz_gate import BoundaryViolation


def register_chiron_routes(app: Any, auth_dep: Any) -> None:
    from fastapi import Body, Depends, HTTPException

    deps = [Depends(auth_dep)]

    @app.get("/api/chiron/archetypes", dependencies=deps)
    def list_archetypes() -> dict[str, Any]:
        return {
            "archetypes": [dict(item) for item in ACADEMY_ARCHETYPES],
            "render_tier": "2d_articulated",
        }

    @app.post("/api/chiron/forge", dependencies=deps)
    def forge_archetype(payload: dict[str, Any] = Body(...)) -> dict[str, Any]:
        store = default_soul_store()
        archetype_id = str(payload.get("archetype_id") or payload.get("blueprint_id") or "")
        allowed = {item["archetype_id"] for item in ACADEMY_ARCHETYPES}
        if archetype_id not in allowed:
            raise HTTPException(400, "unknown academy archetype")
        try:
            manifest = store.create_from_blueprint(archetype_id, name=payload.get("name"))
        except KeyError as exc:
            raise HTTPException(400, str(exc)) from exc
        except PermissionError as exc:
            raise HTTPException(403, str(exc)) from exc
        view = store.public_view(manifest.soul_id)
        view["render_tier"] = "2d_articulated"
        view["academy_archetype"] = archetype_id
        return view

    @app.get("/api/chiron/{soul_id}/trials", dependencies=deps)
    def list_soul_trials(soul_id: str) -> dict[str, Any]:
        return default_engine().list_for_soul(soul_id)

    @app.post("/api/chiron/{soul_id}/trials/{trial_id}/start", dependencies=deps)
    def start_trial(soul_id: str, trial_id: str) -> dict[str, Any]:
        try:
            spec = get_trial(trial_id)
        except KeyError as exc:
            raise HTTPException(404, "unknown trial") from exc
        try:
            return default_engine().start_trial(soul_id, spec)
        except TrialLocked as exc:
            raise HTTPException(403, str(exc)) from exc
        except BoundaryViolation as exc:
            raise HTTPException(403, str(exc)) from exc

    @app.post("/api/chiron/{soul_id}/trials/{trial_id}/evaluate", dependencies=deps)
    def evaluate_trial(
        soul_id: str,
        trial_id: str,
        payload: dict[str, Any] | None = Body(default=None),
    ) -> dict[str, Any]:
        try:
            get_trial(trial_id)
        except KeyError as exc:
            raise HTTPException(404, "unknown trial") from exc
        body = dict(payload or {})
        raw_steps = int(body.get("raw_steps") or body.get("steps") or 1)
        action = body.get("action") or body.get("chip")
        user_id = str(body.get("user_id") or "anon")
        try:
            return default_engine().evaluate(
                user_id,
                soul_id,
                trial_id,
                raw_steps=raw_steps,
                action=str(action) if action else None,
            )
        except TrialLocked as exc:
            raise HTTPException(403, str(exc)) from exc
        except TrialStepCapExceeded as exc:
            raise HTTPException(429, str(exc)) from exc
        except AcademyQuotaExceeded as exc:
            raise HTTPException(429, str(exc)) from exc
        except ValueError as exc:
            raise HTTPException(400, str(exc)) from exc
        except RuntimeError as exc:
            raise HTTPException(409, str(exc)) from exc

    @app.post("/api/chiron/{soul_id}/trials/{trial_id}/reset", dependencies=deps)
    def reset_trial(soul_id: str, trial_id: str) -> dict[str, Any]:
        try:
            get_trial(trial_id)
        except KeyError as exc:
            raise HTTPException(404, "unknown trial") from exc
        try:
            return default_engine().reset_trial(soul_id, trial_id)
        except BoundaryViolation as exc:
            raise HTTPException(403, str(exc)) from exc
