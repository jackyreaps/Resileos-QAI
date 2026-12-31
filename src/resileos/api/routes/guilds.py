"""Guild mastery and Sector Commons routes. Auth matches the Chiron Academy surface."""
from __future__ import annotations

from typing import Any

from resileos.chiron.evaluator import TrialLocked, TrialStepCapExceeded
from resileos.chiron.guild_curriculum import get_guild_by_sector, get_guild_track
from resileos.chiron.guild_engine import (
    AcademyQuotaExceeded,
    CommonsPublishRejected,
    default_guild_engine,
)
from resileos.storage.rslz_gate import BoundaryViolation
from resileos.storage.rslz_store import StoreError


def register_guild_routes(app: Any, auth_dep: Any) -> None:
    from fastapi import Body, Depends, HTTPException

    deps = [Depends(auth_dep)]

    @app.get("/api/guilds/tracks", dependencies=deps)
    def list_guild_tracks(soul_id: str = "") -> dict[str, Any]:
        engine = default_guild_engine()
        if soul_id:
            return engine.list_for_soul(soul_id)
        from resileos.agents.soul_store import default_soul_store

        souls = default_soul_store().list_souls()
        fallback = souls[0]["soul_id"] if souls else ""
        if fallback:
            return engine.list_for_soul(fallback)
        return {
            "soul_id": "",
            "foundational_graduated": False,
            "tracks": [],
            "step_cost_multiplier": engine.GUILD_STEP_MULTIPLIER,
        }

    @app.get("/api/guilds/{soul_id}/tracks", dependencies=deps)
    def list_soul_guild_tracks(soul_id: str) -> dict[str, Any]:
        return default_guild_engine().list_for_soul(soul_id)

    @app.post("/api/guilds/{soul_id}/trials/{guild_trial_id}/start", dependencies=deps)
    def start_guild_trial(soul_id: str, guild_trial_id: str) -> dict[str, Any]:
        try:
            module = get_guild_track(guild_trial_id)
        except KeyError as exc:
            raise HTTPException(404, "unknown guild trial") from exc
        try:
            return default_guild_engine().start_trial(soul_id, module)
        except TrialLocked as exc:
            raise HTTPException(403, str(exc)) from exc
        except BoundaryViolation as exc:
            raise HTTPException(403, str(exc)) from exc

    @app.post("/api/guilds/{guild_trial_id}/submit", dependencies=deps)
    def submit_guild_artifact(
        guild_trial_id: str,
        payload: dict[str, Any] | None = Body(default=None),
    ) -> dict[str, Any]:
        try:
            get_guild_track(guild_trial_id)
        except KeyError as exc:
            raise HTTPException(404, "unknown guild trial") from exc
        body = dict(payload or {})
        soul_id = str(body.get("soul_id") or "")
        if not soul_id:
            raise HTTPException(400, "soul_id is required")
        raw_steps = int(body.get("raw_steps") or body.get("steps") or 1)
        action = body.get("action") or body.get("chip")
        user_id = str(body.get("user_id") or "anon")
        artifact = body.get("artifact") or body.get("artifact_payload")
        try:
            return default_guild_engine().submit_guild_artifact(
                user_id,
                soul_id,
                guild_trial_id,
                dict(artifact) if isinstance(artifact, dict) else None,
                raw_steps,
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

    @app.post("/api/guilds/{soul_id}/trials/{guild_trial_id}/reset", dependencies=deps)
    def reset_guild_trial(soul_id: str, guild_trial_id: str) -> dict[str, Any]:
        try:
            get_guild_track(guild_trial_id)
        except KeyError as exc:
            raise HTTPException(404, "unknown guild trial") from exc
        try:
            return default_guild_engine().reset_trial(soul_id, guild_trial_id)
        except BoundaryViolation as exc:
            raise HTTPException(403, str(exc)) from exc

    @app.get("/api/sectors/{sector}/commons", dependencies=deps)
    def list_sector_commons(sector: str) -> dict[str, Any]:
        try:
            get_guild_by_sector(sector)
        except KeyError as exc:
            raise HTTPException(404, "unknown sector") from exc
        return default_guild_engine().list_commons(sector)

    @app.post("/api/sectors/{sector}/commons/publish", dependencies=deps)
    def publish_sector_commons(
        sector: str,
        payload: dict[str, Any] | None = Body(default=None),
    ) -> dict[str, Any]:
        try:
            get_guild_by_sector(sector)
        except KeyError as exc:
            raise HTTPException(404, "unknown sector") from exc
        body = dict(payload or {})
        soul_id = str(body.get("soul_id") or "")
        title = str(body.get("title") or "Guild artifact")
        raw = body.get("rslz_payload") or body.get("artifact") or {}
        attestation = str(body.get("attestation") or "LEARNED_STRUCTURAL")
        if not soul_id:
            raise HTTPException(400, "soul_id is required")
        try:
            return default_guild_engine().publish_to_sector_commons(
                soul_id,
                sector,
                title,
                dict(raw) if isinstance(raw, dict) else {"payload": raw},
                attestation=attestation,
                artifact_type=body.get("artifact_type"),
            )
        except CommonsPublishRejected as exc:
            raise HTTPException(403, str(exc)) from exc
        except BoundaryViolation as exc:
            raise HTTPException(403, str(exc)) from exc
        except StoreError as exc:
            raise HTTPException(400, str(exc)) from exc

    @app.post("/api/sectors/{sector}/commons/{contribution_id}/import", dependencies=deps)
    def import_sector_commons(
        sector: str,
        contribution_id: str,
        payload: dict[str, Any] | None = Body(default=None),
    ) -> dict[str, Any]:
        try:
            get_guild_by_sector(sector)
        except KeyError as exc:
            raise HTTPException(404, "unknown sector") from exc
        body = dict(payload or {})
        soul_id = str(body.get("soul_id") or "")
        if not soul_id:
            raise HTTPException(400, "soul_id is required")
        try:
            return default_guild_engine().import_commons_artifact(soul_id, sector, contribution_id)
        except KeyError as exc:
            raise HTTPException(404, "unknown commons artifact") from exc
        except BoundaryViolation as exc:
            raise HTTPException(403, str(exc)) from exc
        except StoreError as exc:
            raise HTTPException(409, str(exc)) from exc
