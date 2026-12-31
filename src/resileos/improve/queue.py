"""One improvement queue: dedup, classify, store through rslz_gate."""
from __future__ import annotations

import hashlib
import logging
import os
import subprocess
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from typing import Any, Callable

from resileos.agents.schemas import UNVERIFIED_EXTERNAL
from resileos.improve.redact import redact_obj, redact_path, redact_text
from resileos.improve.sinks import fan_out
from resileos.storage.rslz_gate import default_gate_store, write

log = logging.getLogger("resileos.improve")

QUEUE_HUB = "improve:system"
QUEUE_NS = "improve:"
QUEUE_SOURCE = "improve"
CLASSES = ("bug", "parameter", "feature")

_PARAM_HINTS = (
    "threshold",
    "pacing",
    "idle",
    "min_turns",
    "confidence",
    "tuning",
    "cooldown",
    "rate limit",
)
_FEATURE_HINTS = ("feature", "please add", "wish", "could you add", "support for")


def _now_iso(ts: float | None = None) -> str:
    stamp = time.time() if ts is None else ts
    return datetime.fromtimestamp(stamp, tz=timezone.utc).isoformat()


def app_version() -> str:
    for name in ("RESILEOS_GIT_SHA", "GIT_SHA", "GITHUB_SHA"):
        value = str(os.getenv(name, "") or "").strip()
        if value:
            return value[:40]
    try:
        out = subprocess.check_output(
            ["git", "rev-parse", "HEAD"],
            stderr=subprocess.DEVNULL,
            timeout=2,
        )
        return out.decode("utf-8").strip()[:40]
    except Exception:
        return "unknown"


def classify_report(kind_hint: str, title: str, summary: str, where: str) -> str:
    blob = f"{kind_hint} {title} {summary} {where}".lower()
    if kind_hint in CLASSES:
        return kind_hint
    if kind_hint == "improvement" and any(hint in blob for hint in _PARAM_HINTS):
        return "parameter"
    if any(hint in blob for hint in _PARAM_HINTS):
        return "parameter"
    if any(hint in blob for hint in _FEATURE_HINTS):
        return "feature"
    if kind_hint == "improvement":
        return "feature"
    return "bug"


def fingerprint_for(error_type: str, location: str) -> str:
    seed = f"{error_type.strip().lower()}|{location.strip().lower()}"
    return hashlib.sha256(seed.encode("utf-8")).hexdigest()[:16]


class ImprovementQueue:
    def __init__(
        self,
        *,
        cooldown_sec: float = 900.0,
        batch_sec: float = 1.5,
        clock: Callable[[], float] | None = None,
        http_post: Callable[..., Any] | None = None,
        http_get: Callable[..., Any] | None = None,
        fanout: bool = True,
    ) -> None:
        self.cooldown_sec = float(cooldown_sec)
        self.batch_sec = float(batch_sec)
        self.clock = clock or time.time
        self.http_post = http_post
        self.http_get = http_get
        self.fanout_enabled = fanout
        self._lock = threading.RLock()
        self._pending: dict[str, dict[str, Any]] = {}
        self._last_sent: dict[str, float] = {}
        self._pool = ThreadPoolExecutor(max_workers=2, thread_name_prefix="improve")
        self._upgrade_report = None
        self._inflight = 0
        self.sink_log: list[dict[str, Any]] = []

    def reset(self) -> None:
        with self._lock:
            self._pending.clear()
            self._last_sent.clear()
            self.sink_log.clear()
            self._upgrade_report = None
            self._inflight = 0

    def submit(self, raw: dict[str, Any], *, immediate: bool = False) -> dict[str, Any]:
        item = self._normalize(raw)
        fingerprint = item["fingerprint"]
        now = self.clock()
        with self._lock:
            pending = self._pending.get(fingerprint)
            stored_prev = default_gate_store().get(QUEUE_HUB, QUEUE_NS, fingerprint)
            if pending is None:
                prior = 0
                first_seen = item["evidence"].get("first_seen") or _now_iso(now)
                if isinstance(stored_prev, dict):
                    prior = int((stored_prev.get("evidence") or {}).get("count") or 0)
                    first_seen = (stored_prev.get("evidence") or {}).get("first_seen") or first_seen
                item["evidence"]["count"] = prior + int(item["evidence"].get("count") or 1)
                item["evidence"]["first_seen"] = first_seen
                item["evidence"]["last_seen"] = _now_iso(now)
                self._pending[fingerprint] = item
            else:
                pending["evidence"]["count"] = int(pending["evidence"].get("count") or 1) + int(
                    item["evidence"].get("count") or 1
                )
                pending["evidence"]["last_seen"] = _now_iso(now)
                if item.get("summary"):
                    pending["summary"] = item["summary"]
                item = pending
            last = self._last_sent.get(fingerprint, 0.0)
            cooling = (now - last) < self.cooldown_sec and last > 0
        stored = self._store(item)
        if immediate or self.batch_sec <= 0:
            if not cooling:
                self._emit(fingerprint)
            return stored
        if not cooling:
            timer = threading.Timer(self.batch_sec, self._emit, args=(fingerprint,))
            timer.daemon = True
            timer.start()
        return stored

    def flush(self) -> list[dict[str, Any]]:
        with self._lock:
            keys = list(self._pending)
        emitted = []
        for key in keys:
            row = self._emit(key)
            if row:
                emitted.append(row)
        return emitted

    def wait_idle(self, timeout: float = 5.0) -> None:
        deadline = time.time() + timeout
        while time.time() < deadline:
            with self._lock:
                busy = self._inflight > 0
            if not busy:
                return
            time.sleep(0.02)

    def list_items(self) -> list[dict[str, Any]]:
        store = default_gate_store()
        rows = []
        for key, value in store.facts(QUEUE_HUB, QUEUE_NS).items():
            if isinstance(value, dict):
                rows.append(dict(value))
        rows.sort(key=lambda row: str((row.get("evidence") or {}).get("last_seen") or ""), reverse=True)
        return rows

    def status_plain(self) -> dict[str, Any]:
        items = self.list_items()
        counts = {name: 0 for name in CLASSES}
        for item in items:
            klass = str(item.get("class") or "bug")
            if klass in counts:
                counts[klass] += 1
        lines = [
            f"{len(items)} report(s) in the improvement queue.",
            f"{counts['bug']} bug(s), {counts['parameter']} tuning item(s), {counts['feature']} feature request(s).",
        ]
        if not items:
            lines.append("Nothing is waiting. New errors, owner reports, and inbound mail land here.")
        return {
            "ok": True,
            "plain": " ".join(lines),
            "counts": counts,
            "items": items,
            "sinks": {
                "webhook": bool(os.getenv("RESILEOS_IMPROVE_WEBHOOK_URL") and os.getenv("RESILEOS_IMPROVE_WEBHOOK_SECRET")),
                "email": bool(os.getenv("RESEND_API_KEY") or os.getenv("EMAIL_API_KEY")),
                "github": bool(os.getenv("GITHUB_TOKEN")),
            },
        }

    def _normalize(self, raw: dict[str, Any]) -> dict[str, Any]:
        title = redact_text(raw.get("title") or "Untitled report", limit=160)
        summary = redact_text(raw.get("summary") or title, limit=800)
        where = redact_text(raw.get("where") or raw.get("path") or "unknown", limit=200)
        error_type = redact_text(raw.get("error_type") or raw.get("kind") or "report", limit=80)
        location = redact_text(raw.get("location") or where, limit=160)
        fingerprint = str(raw.get("fingerprint") or fingerprint_for(error_type, location))
        klass = classify_report(str(raw.get("class") or raw.get("kind") or ""), title, summary, where)
        evidence_in = raw.get("evidence") if isinstance(raw.get("evidence"), dict) else {}
        evidence = redact_obj(
            {
                "stack": redact_text(evidence_in.get("stack") or raw.get("stack") or "", limit=1500),
                "count": int(evidence_in.get("count") or raw.get("count") or 1),
                "first_seen": evidence_in.get("first_seen"),
                "last_seen": evidence_in.get("last_seen"),
                "sample_path": redact_path(evidence_in.get("sample_path") or raw.get("path") or where),
                "source": redact_text(raw.get("source") or "app", limit=40),
            }
        )
        item = {
            "kind": "bug" if klass == "bug" else "improvement",
            "class": klass,
            "title": title,
            "summary": summary,
            "where": where,
            "evidence": evidence,
            "suggested_fix": redact_text(raw.get("suggested_fix") or "", limit=400) or None,
            "fingerprint": fingerprint,
            "app_version": app_version(),
            "status": "queued",
            "taint": raw.get("taint") or None,
            "attestation": raw.get("attestation") or None,
        }
        if raw.get("unverified"):
            item["taint"] = UNVERIFIED_EXTERNAL
            item["attestation"] = UNVERIFIED_EXTERNAL
        return item

    def _store(self, item: dict[str, Any]) -> dict[str, Any]:
        payload = dict(item)
        write(
            QUEUE_HUB,
            QUEUE_NS,
            item["fingerprint"],
            payload,
            QUEUE_SOURCE,
            user_approved=False,
        )
        return payload

    def _emit(self, fingerprint: str) -> dict[str, Any] | None:
        with self._lock:
            item = self._pending.pop(fingerprint, None)
            if item is None:
                return None
            now = self.clock()
            last = self._last_sent.get(fingerprint, 0.0)
            if last and (now - last) < self.cooldown_sec:
                self._store(item)
                return item
            self._last_sent[fingerprint] = now
        stored = self._store(item)
        self._act(stored)
        if self.fanout_enabled:
            with self._lock:
                self._inflight += 1
            self._pool.submit(self._fan_out_safe, dict(stored))
        return stored

    def _act(self, item: dict[str, Any]) -> None:
        if item.get("class") != "parameter":
            return
        try:
            from resileos.persona.upgrade_report import UpgradeReport

            if self._upgrade_report is None:
                self._upgrade_report = UpgradeReport()
            proposal = self._upgrade_report.emit(
                {
                    "fingerprint": item.get("fingerprint"),
                    "verified": False,
                    "count": (item.get("evidence") or {}).get("count") or 1,
                    "evidence": {"summary": item.get("summary")},
                },
                kind="tighter_method",
                target="tuning_params",
                value=None,
                paths=["param.tuning_params"],
            )
            item["dream_suggestion"] = {
                "proposal_id": proposal.get("id"),
                "tier": proposal.get("tier"),
                "status": proposal.get("proposal_status"),
                "plain": "Queued as a dream-cycle / upgrade suggestion. It stays on review until a person approves it.",
            }
            item["status"] = "suggested"
            self._store(item)
        except Exception as exc:
            log.warning("parameter suggestion failed: %s", type(exc).__name__)

    def _fan_out_safe(self, item: dict[str, Any]) -> None:
        try:
            result = fan_out(item, http_post=self.http_post, http_get=self.http_get)
            with self._lock:
                self.sink_log.append({"fingerprint": item.get("fingerprint"), "result": result})
            item["sinks"] = {
                name: {"ok": bool(row.get("ok")), "skipped": bool(row.get("skipped"))}
                for name, row in result.items()
            }
            if result.get("github", {}).get("url"):
                item["github_issue"] = result["github"].get("url")
            self._store(item)
        except Exception as exc:
            log.warning("improve fan-out failed: %s", type(exc).__name__)
        finally:
            with self._lock:
                self._inflight = max(0, self._inflight - 1)


_QUEUE: ImprovementQueue | None = None
_QUEUE_LOCK = threading.Lock()


def default_queue() -> ImprovementQueue:
    global _QUEUE
    with _QUEUE_LOCK:
        if _QUEUE is None:
            _QUEUE = ImprovementQueue()
        return _QUEUE


def reset_queue(**kwargs: Any) -> ImprovementQueue:
    global _QUEUE
    with _QUEUE_LOCK:
        _QUEUE = ImprovementQueue(**kwargs)
        return _QUEUE
