"""In-process GPU/CPU render queue with labeled fallbacks and progress."""
from __future__ import annotations

import hashlib
import threading
import time
import uuid
from typing import Any

from resileos.visual.native_media_backend import ConditioningMap, get_painter
from resileos.visual.tooling import capabilities, gpu_available

_LOCK = threading.RLock()
_JOBS: dict[str, dict[str, Any]] = {}


def reset_queue() -> None:
    with _LOCK:
        _JOBS.clear()


def _public(job: dict[str, Any]) -> dict[str, Any]:
    row = dict(job)
    row.pop("_frame", None)
    return row


def list_jobs() -> list[dict[str, Any]]:
    with _LOCK:
        rows = [_public(job) for job in _JOBS.values()]
    rows.sort(key=lambda row: (float(row.get("created") or 0.0), str(row.get("id") or "")))
    return rows


def get_job(job_id: str) -> dict[str, Any] | None:
    with _LOCK:
        job = _JOBS.get(str(job_id))
        return _public(job) if job else None


def _meter(operation: str, remaining_steps: int | None) -> dict[str, Any]:
    from resileos.agents.compute_gate import ComputeGate, ComputeGateError
    from resileos.agents.contracts import STEP_COSTS

    budget = 50000 if remaining_steps is None else int(remaining_steps)
    gate = ComputeGate(budget)
    try:
        admitted = gate.admit(operation)
    except ComputeGateError as exc:
        return {
            "admitted": False,
            "operation": operation,
            "cost": int(STEP_COSTS.get(operation, 0)),
            "remaining_steps": budget,
            "reason": str(exc),
        }
    return admitted


def submit_render(
    conditioning: ConditioningMap | dict[str, str],
    *,
    tier: str = "3d_high_fidelity",
    remaining_steps: int | None = None,
    gpu_worker: Any = None,
    model_path: str | None = None,
) -> dict[str, Any]:
    if isinstance(conditioning, dict):
        conditioning = ConditioningMap(**conditioning)
    operation = "cinema_sequence" if str(tier) == "cinema" else "render_3d"
    if str(tier) in {"2d_medallion", "2d_articulated"}:
        operation = "render_2d"
    elif str(tier) == "25d_physics":
        operation = "render_25d"
    meter = _meter(operation, remaining_steps)
    job_id = "job-" + uuid.uuid4().hex[:12]
    caps = capabilities()
    painter = get_painter(tier, gpu_ok=gpu_available(), model_path=model_path, gpu_worker=gpu_worker)
    fallback = painter.__class__.__name__ != "GpuDiffusion"
    job = {
        "id": job_id,
        "status": "queued",
        "progress": 0,
        "tier": str(tier),
        "operation": operation,
        "meter": meter,
        "backend": painter.__class__.__name__,
        "fallback": fallback,
        "label": caps["gpu"]["label"] if fallback else "GPU diffusion worker",
        "created": time.time(),
        "frame_sha3": "",
        "error": "",
    }
    with _LOCK:
        _JOBS[job_id] = job
    if not meter.get("admitted"):
        job["status"] = "refused"
        job["progress"] = 100
        job["error"] = str(meter.get("reason") or "insufficient state_steps")
        with _LOCK:
            _JOBS[job_id] = job
        return dict(job)
    job["status"] = "running"
    job["progress"] = 35
    with _LOCK:
        _JOBS[job_id] = dict(job)
    try:
        frame = painter.render_frame(conditioning)
        digest = hashlib.sha3_256(frame).hexdigest()
        job["status"] = "done"
        job["progress"] = 100
        job["frame_sha3"] = digest
        job["bytes"] = len(frame)
        job["png_prefix"] = frame[:8].hex()
        job["_frame"] = frame
    except Exception as exc:
        job["status"] = "failed"
        job["progress"] = 100
        job["error"] = str(exc)
        job["fallback"] = True
        job["label"] = "Render failed — no fake frame"
    with _LOCK:
        stored = dict(job)
        stored.pop("_frame", None)
        _JOBS[job_id] = stored
        _JOBS[job_id]["_frame"] = job.get("_frame")
    public = dict(job)
    public.pop("_frame", None)
    return public
