"""Collect signals the app already produces and feed the improvement queue."""
from __future__ import annotations

import logging
import time
import traceback
from collections import defaultdict, deque
from typing import Any

from resileos.improve.queue import default_queue, fingerprint_for
from resileos.improve.redact import redact_path, redact_text

log = logging.getLogger("resileos.improve")

_FIVE_XX: dict[str, deque[float]] = defaultdict(lambda: deque(maxlen=40))
_GATE_HITS: dict[str, deque[float]] = defaultdict(lambda: deque(maxlen=40))
_ABSTAIN_STREAK: dict[str, int] = defaultdict(int)
_WINDOW = 120.0
_REPEAT = 3
_INSTALLED = False


def _safe_submit(payload: dict[str, Any]) -> None:
    try:
        default_queue().submit(payload)
    except Exception as exc:
        log.warning("improve collect failed: %s", type(exc).__name__)


def note_exception(exc: BaseException, *, path: str = "", where: str = "") -> None:
    stack = "".join(traceback.format_exception(type(exc), exc, exc.__traceback__))
    location = where or path or type(exc).__name__
    _safe_submit(
        {
            "kind": "bug",
            "class": "bug",
            "error_type": type(exc).__name__,
            "location": location,
            "title": f"Unhandled {type(exc).__name__} on {redact_path(path) or 'backend'}",
            "summary": f"The backend raised {type(exc).__name__} while handling a request.",
            "where": location,
            "path": path,
            "stack": stack,
            "source": "exception",
            "fingerprint": fingerprint_for(type(exc).__name__, location),
        }
    )


def note_status(path: str, status: int) -> None:
    if status < 500:
        return
    clean = redact_path(path)
    now = time.time()
    bucket = _FIVE_XX[clean]
    bucket.append(now)
    recent = [stamp for stamp in bucket if now - stamp <= _WINDOW]
    if len(recent) < _REPEAT and status < 500:
        return
    if len(recent) < _REPEAT:
        # First failures still queue once the same path repeats.
        if len(recent) < 2:
            return
    _safe_submit(
        {
            "kind": "bug",
            "class": "bug",
            "error_type": f"http_{status}",
            "location": clean,
            "title": f"Repeated {status} on {clean}",
            "summary": f"{clean} returned {status} {len(recent)} time(s) in two minutes.",
            "where": clean,
            "path": clean,
            "source": "http_5xx",
            "count": len(recent),
            "fingerprint": fingerprint_for(f"http_{status}", clean),
        }
    )


def note_frontend_error(payload: dict[str, Any], *, path: str = "") -> None:
    message = redact_text(payload.get("message") or payload.get("error") or "Frontend error", limit=240)
    location = redact_text(payload.get("where") or payload.get("source") or path or "frontend", limit=160)
    _safe_submit(
        {
            "kind": "bug",
            "class": "bug",
            "error_type": redact_text(payload.get("name") or "FrontendError", limit=80),
            "location": location,
            "title": f"Frontend error: {message[:80]}",
            "summary": "The Next.js app reported a runtime error.",
            "where": location,
            "path": redact_path(payload.get("path") or path),
            "stack": payload.get("stack") or "",
            "source": "frontend",
        }
    )


def note_failed_api(path: str, status: int) -> None:
    clean = redact_path(path)
    if status < 400:
        return
    _safe_submit(
        {
            "kind": "bug",
            "class": "bug",
            "error_type": f"api_{status}",
            "location": clean,
            "title": f"API call failed ({status}) on {clean}",
            "summary": f"A browser call to {clean} failed with status {status}.",
            "where": clean,
            "path": clean,
            "source": "failed_api",
            "fingerprint": fingerprint_for(f"api_{status}", clean),
        }
    )


def note_chat_result(body: dict[str, Any] | None, *, hub_id: str = "anon") -> None:
    if not isinstance(body, dict):
        return
    status = str(body.get("status") or "").upper()
    action = body.get("action_taken") or body.get("action") or {}
    klass = str(action.get("class") or "")
    dead_end = klass == "ABSTAIN_SURFACE" or (
        status in {"ABSTAINED", "NO_ROWS"} and not body.get("teach_affordance")
    )
    key = str(hub_id or "anon")
    if status in {"ABSTAINED", "NO_ROWS", "ABSTAIN"} or klass == "ABSTAIN_SURFACE":
        _ABSTAIN_STREAK[key] += 1
    else:
        _ABSTAIN_STREAK[key] = 0
        return
    if not dead_end and _ABSTAIN_STREAK[key] < 3:
        return
    _safe_submit(
        {
            "kind": "improvement",
            "class": "parameter",
            "error_type": "chat_abstain_dead_end",
            "location": "chat",
            "title": "Chat abstain ended without a next step",
            "summary": "A chat turn abstained and left the person without a useful follow-up. Review abstain pacing and teach prompts.",
            "where": "src/resileos/chat/router.py",
            "path": "/api/v1/chat",
            "source": "chat_abstain",
            "suggested_fix": "Offer a teach or rephrase prompt after repeated abstains.",
            "fingerprint": fingerprint_for("chat_abstain_dead_end", "chat"),
        }
    )


def note_gate_event(event: dict[str, Any]) -> None:
    outcome = str(event.get("outcome") or event.get("status") or "")
    if outcome not in {"DENIED", "ABSTAIN"}:
        return
    namespace = redact_text(event.get("namespace") or "", limit=80)
    source = redact_text(event.get("source") or "", limit=40)
    reason = redact_text(event.get("reason") or outcome, limit=80)
    key = f"{outcome}|{source}|{namespace}|{reason}"
    now = time.time()
    bucket = _GATE_HITS[key]
    bucket.append(now)
    recent = [stamp for stamp in bucket if now - stamp <= _WINDOW]
    if len(recent) < 2:
        return
    _safe_submit(
        {
            "kind": "bug",
            "class": "bug",
            "error_type": f"rslz_gate_{outcome}",
            "location": f"{source}:{namespace}",
            "title": f"rslz_gate {outcome} for {source or 'unknown'} writing {namespace or 'unknown'}",
            "summary": f"The .rslz gate returned {outcome} ({reason}) {len(recent)} time(s). AgentEye can see the same event.",
            "where": "src/resileos/storage/rslz_gate.py",
            "path": "/rslz_gate",
            "source": "rslz_gate",
            "count": len(recent),
            "fingerprint": fingerprint_for(f"rslz_gate_{outcome}", f"{source}:{namespace}:{reason}"),
        }
    )


def note_dream_diff(diff: Any, *, hub_id: str = "anon") -> None:
    payload = diff.to_dict() if hasattr(diff, "to_dict") else dict(diff or {})
    visual = payload.get("visual_proposals") or []
    discarded = 0
    kept = 0
    for recipe in visual:
        if isinstance(recipe, dict):
            discarded += int(recipe.get("discarded_count") or 0)
            kept += int(recipe.get("kept_count") or 0)
        else:
            discarded += int(getattr(recipe, "discarded_count", 0) or 0)
            kept += int(getattr(recipe, "kept_count", 0) or 0)
    if discarded >= 3 and discarded > kept:
        _safe_submit(
            {
                "kind": "improvement",
                "class": "parameter",
                "error_type": "dream_discard_rate",
                "location": "dream_cycle",
                "title": "Dream cycle is discarding more renders than it keeps",
                "summary": "Studio feedback shows more DISCARD than KEEP. Review keep-score thresholds and dream pacing.",
                "where": "src/resileos/dream/expression_consolidator.py",
                "source": "dream_cycle",
                "suggested_fix": "Raise the keep-score floor or wait for more KEEP votes before staging a recipe.",
                "fingerprint": fingerprint_for("dream_discard_rate", "dream_cycle"),
            }
        )
    items = payload.get("plain_english_items") or []
    if not items and (kept + discarded) == 0:
        _safe_submit(
            {
                "kind": "improvement",
                "class": "parameter",
                "error_type": "dream_empty",
                "location": "dream_cycle",
                "title": "Dream cycle ran with nothing to stage",
                "summary": "A dream cycle finished without proposals. Idle threshold or minimum turns may be too eager.",
                "where": "src/resileos/dream/cycle_scheduler.py",
                "source": "dream_cycle",
                "suggested_fix": "Keep idle_threshold_min at 15 and min_turns at 5 unless the hub is quieter.",
                "fingerprint": fingerprint_for("dream_empty", str(hub_id or "anon")),
            }
        )


def note_temporal_report(report: dict[str, Any] | None) -> None:
    """Reuse a temporal / spectral dream report when one is present."""
    if not isinstance(report, dict):
        return
    conflicts = report.get("surfaced_conflicts") or report.get("conflicts") or []
    if conflicts:
        _safe_submit(
            {
                "kind": "improvement",
                "class": "parameter",
                "error_type": "temporal_conflicts",
                "location": "spectral.temporal.dream",
                "title": "Temporal dream cycle surfaced unresolved slices",
                "summary": "The temporal dream report listed conflicted or abstained slices. Review wake coherence and compaction floors.",
                "where": "src/resileos/spectral/operator_and_temporal.py",
                "source": "temporal_report",
                "count": len(conflicts) if isinstance(conflicts, list) else 1,
                "suggested_fix": "Leave wake_coherence_threshold at 0.75 unless held-out checks say otherwise.",
                "fingerprint": fingerprint_for("temporal_conflicts", "spectral.temporal.dream"),
            }
        )


def install_improve_hooks(app: Any) -> None:
    global _INSTALLED
    if _INSTALLED:
        return
    _INSTALLED = True

    try:
        from resileos.storage.rslz_gate import subscribe_gate

        subscribe_gate(note_gate_event)
    except Exception as exc:
        log.warning("gate subscribe failed: %s", type(exc).__name__)

    @app.middleware("http")
    async def _improve_observe(request, call_next):
        path = request.url.path
        try:
            response = await call_next(request)
        except Exception as exc:
            if not path.startswith("/api/improve") and path != "/api/telemetry/error":
                note_exception(exc, path=path, where=path)
            raise
        if response.status_code >= 500 and not path.startswith("/api/improve"):
            note_status(path, response.status_code)
        return response

    from fastapi import Request
    from fastapi.responses import JSONResponse

    @app.exception_handler(Exception)
    async def _improve_unhandled(request: Request, exc: Exception):
        from fastapi.exception_handlers import http_exception_handler
        from starlette.exceptions import HTTPException as StarletteHTTPException

        if isinstance(exc, StarletteHTTPException):
            return await http_exception_handler(request, exc)
        note_exception(exc, path=request.url.path, where=request.url.path)
        return JSONResponse({"detail": "internal error"}, status_code=500)
