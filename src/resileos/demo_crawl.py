"""Anonymous read-only web-to-fact probe for the public demo.

Fetches one public http(s) page through the existing SSRF guard, extracts
an unverified page claim, and runs the spectral hop-audit path against the
isolated demo hub. Nothing here calls Titanos.learn(), writes scars, or
touches a shared persistent hub. Unverified web claims stay SCAFFOLD or
ABSTAINED; disagreeing demo facts stay CONFLICT.
"""
from __future__ import annotations

import html
import re
import threading
import time
from datetime import datetime, timezone
from typing import Any, Callable, Optional
from urllib.parse import urlparse

from resileos.chat.assist import guarded_fetch, resolve_public
from resileos.demo_hub import STARTERS, answer_demo, get_demo_hub, hub_public_state
from resileos.spectral.crawlers import (
    EtymologyProvenance,
    HermesAtlasGate,
    ObserverHopVector,
    step_crawler,
)
from resileos.spectral.types_and_proxy import AxisType, HopStatus

PROBE_LIMIT = 3
MAX_URL_CHARS = 2048
_TITLE = re.compile(r"<title[^>]*>(.*?)</title>", re.I | re.S)
_TAG = re.compile(r"<[^>]+>")

_lock = threading.Lock()
_counts: dict[tuple[str, str], int] = {}


def _utc_day(now: Optional[datetime] = None) -> str:
    stamp = now or datetime.now(timezone.utc)
    if stamp.tzinfo is None:
        stamp = stamp.replace(tzinfo=timezone.utc)
    return stamp.astimezone(timezone.utc).date().isoformat()


def reset_probe_limits() -> None:
    with _lock:
        _counts.clear()


def remaining_probes(visitor: str, *, now: Optional[datetime] = None) -> int:
    key = (str(visitor or "anon"), _utc_day(now))
    with _lock:
        used = _counts.get(key, 0)
    return max(PROBE_LIMIT - used, 0)


def consume_probe(visitor: str, *, now: Optional[datetime] = None) -> int:
    """Spend one probe. Returns remaining after the spend, or -1 if exhausted."""
    key = (str(visitor or "anon"), _utc_day(now))
    with _lock:
        used = _counts.get(key, 0)
        if used >= PROBE_LIMIT:
            return -1
        _counts[key] = used + 1
        return PROBE_LIMIT - used - 1


def visitor_key(request: Any) -> str:
    headers = getattr(request, "headers", {}) or {}
    forwarded = ""
    try:
        forwarded = str(headers.get("x-forwarded-for") or headers.get("X-Forwarded-For") or "")
    except Exception:
        forwarded = ""
    if forwarded:
        return forwarded.split(",")[0].strip() or "anon"
    client = getattr(request, "client", None)
    host = getattr(client, "host", None) if client is not None else None
    return str(host or "anon")


def _plain(text: str) -> str:
    return " ".join(html.unescape(_TAG.sub(" ", text or "")).split())


def extract_page_claim(content: str, url: str) -> dict[str, str]:
    raw = content or ""
    title_match = _TITLE.search(raw)
    title = _plain(title_match.group(1) if title_match else "")[:180]
    host = urlparse(url).hostname or "page"
    if not title:
        title = _plain(raw)[:180]
    return {
        "subject": host,
        "relation": "page_title",
        "obj": title or host,
        "source": url,
    }


def _slice_payload(slc: Any) -> dict[str, Any]:
    status = slc.status.value if hasattr(slc.status, "value") else str(slc.status)
    return {
        "slice_id": slc.slice_id,
        "subject": slc.subject,
        "relation": slc.relation,
        "obj": slc.obj,
        "status": status,
        "verified": bool(slc.verified),
        "evidence_refs": list(slc.evidence_refs or ()),
    }


def _hop(
    index: int,
    *,
    label: str,
    status: str,
    provenance: str,
    source: str,
    detail: str,
    verified: bool = False,
) -> dict[str, Any]:
    return {
        "hop": index,
        "label": label,
        "status": status,
        "provenance": provenance,
        "source": source,
        "detail": detail,
        "verified": verified,
        "quarantine": status in {HopStatus.SCAFFOLD.value, HopStatus.CONFLICT.value, "UNVERIFIED"},
    }


def _match_demo_facts(text: str) -> Optional[tuple[str, str]]:
    low = (text or "").lower()
    if "alice" in low and ("acme" in low or "seattle" in low or "located" in low or "works" in low):
        return ("world:alice", "works_at")
    if "capital of france" in low or ("france" in low and "capital" in low):
        return ("world:france", "capital")
    if "unobtainium" in low:
        return ("world:unobtainium", "boiling_point")
    return None


def world_status() -> dict[str, Any]:
    """Read-only world: demo counters plus live Hercules telemetry."""
    from resileos.kin.wiring import hercules_telemetry

    hub = get_demo_hub()
    before = hub.fingerprint()
    started = time.perf_counter()
    answer_demo(STARTERS[0]["prompt"])
    latency_ms = (time.perf_counter() - started) * 1000.0
    if hub.fingerprint() != before or not hub.unchanged():
        raise RuntimeError("demo hub mutated during world-status")
    public = hub_public_state()
    herc = hercules_telemetry()
    return {
        "world": public["world"],
        "facts": int(public["facts"]),
        "fingerprint": public["fingerprint"],
        "verified_truths": int(herc.get("verified_truths") or 0),
        "helical_cycle_count": int(herc.get("helical_cycle_count") or 0),
        "active_feat_layer": int(herc.get("active_feat_layer") or 0),
        "live_sessions": int(herc.get("live_sessions") or 0),
        "latency_ms": round(latency_ms, 2),
        "latency_kind": "in-process demo chain",
        "read_only": True,
        "wrote": False,
        "hercules": {
            "verified_truths": int(herc.get("verified_truths") or 0),
            "helical_cycle_count": int(herc.get("helical_cycle_count") or 0),
            "active_feat_layer": int(herc.get("active_feat_layer") or 0),
            "live_sessions": int(herc.get("live_sessions") or 0),
        },
    }


async def run_demo_crawl(
    url: str,
    *,
    client_factory: Optional[Callable[[], Any]] = None,
    resolver: Optional[Callable[[str], Optional[str]]] = None,
) -> dict[str, Any]:
    target = (url or "").strip()
    if not target or len(target) > MAX_URL_CHARS:
        return {
            "status": "ABSTAINED",
            "detail": "Paste a public http or https URL.",
            "hops": [
                _hop(
                    1,
                    label="Source",
                    status=HopStatus.ABSTAINED.value,
                    provenance="",
                    source=target,
                    detail="No public URL was given.",
                )
            ],
            "read_only": True,
            "wrote": False,
        }

    resolve = resolver or resolve_public
    if resolve(target) is None:
        return {
            "status": "BLOCKED",
            "detail": "Only public http or https URLs can be probed.",
            "hops": [
                _hop(
                    1,
                    label="Source",
                    status=HopStatus.BLOCKED.value,
                    provenance="",
                    source=target,
                    detail="The address is not a public http(s) URL.",
                )
            ],
            "read_only": True,
            "wrote": False,
        }

    fetched = await guarded_fetch(target, client_factory=client_factory, resolver=resolve)
    hops: list[dict[str, Any]] = []
    if fetched.get("status") != "SUCCESS":
        hops.append(
            _hop(
                1,
                label="Source",
                status=HopStatus.ABSTAINED.value,
                provenance="",
                source=target,
                detail="The page could not be read.",
            )
        )
        return {
            "status": "ABSTAINED",
            "detail": "The page could not be read. Nothing was stored.",
            "hops": hops,
            "read_only": True,
            "wrote": False,
            "url": target,
        }

    final_url = str(fetched.get("url") or target)
    hops.append(
        _hop(
            1,
            label="Source",
            status=HopStatus.ACCEPTED.value,
            provenance=EtymologyProvenance.RETROFITTED_FOLK.value,
            source=final_url,
            detail="Fetched one public page. The text is unchecked.",
            verified=False,
        )
    )

    claim = extract_page_claim(str(fetched.get("content") or ""), final_url)
    hops.append(
        _hop(
            2,
            label="Page claim",
            status=HopStatus.SCAFFOLD.value,
            provenance=EtymologyProvenance.RETROFITTED_FOLK.value,
            source=final_url,
            detail=f"{claim['subject']} · {claim['relation']} · {claim['obj']}",
            verified=False,
        )
    )

    hub = get_demo_hub()
    before = hub.fingerprint()
    if hasattr(hub.view, "learn"):
        raise RuntimeError("SECURITY INVARIANT VIOLATION: demo view exposes .learn")

    gate = HermesAtlasGate()
    blob = claim["obj"] + " " + claim["subject"] + " " + str(fetched.get("content") or "")[:2000]
    match = _match_demo_facts(blob)
    crawler = ObserverHopVector(
        crawler_id="demo-probe",
        hop_path=(match[0],) if match else (claim["subject"],),
        budget=2,
        verified=False,
    )
    if match:
        crawler, slc = step_crawler(
            crawler,
            AxisType.HOP,
            gate,
            relation=match[1],
            titanos=hub.view,
        )
        hop_status = slc.status.value
        provenance = (
            EtymologyProvenance.LEARNED_STRUCTURAL.value
            if hop_status == HopStatus.ACCEPTED.value
            else EtymologyProvenance.RETROFITTED_FOLK.value
        )
        hops.append(
            _hop(
                3,
                label="Demo store hop",
                status=hop_status,
                provenance=provenance,
                source="demo hub",
                detail=f"{slc.subject} · {slc.relation} · {slc.obj or 'empty'}",
                verified=bool(slc.verified),
            )
        )
        audit_slice = _slice_payload(slc)
    else:
        crawler, slc = step_crawler(
            crawler,
            AxisType.HOP,
            gate,
            relation="page_title",
            titanos=hub.view,
        )
        hops.append(
            _hop(
                3,
                label="Demo store hop",
                status=HopStatus.ABSTAINED.value,
                provenance="",
                source="demo hub",
                detail="The isolated demo store has no matching saved fact.",
                verified=False,
            )
        )
        audit_slice = _slice_payload(slc)

    if hub.fingerprint() != before or not hub.unchanged():
        raise RuntimeError("demo hub mutated during a crawl probe")

    statuses = {hop["status"] for hop in hops}
    if HopStatus.CONFLICT.value in statuses:
        status = "CONFLICT"
    elif hops[-1]["status"] == HopStatus.ACCEPTED.value:
        status = "ACCEPTED"
    elif HopStatus.SCAFFOLD.value in statuses:
        status = "UNVERIFIED"
    else:
        status = "ABSTAINED"

    return {
        "status": status,
        "detail": "Read-only probe. Web claims stay unchecked until they match a saved fact.",
        "url": final_url,
        "claim": claim,
        "hops": hops,
        "audit": {
            "provenance": hops[-1]["provenance"],
            "hop_status": hops[-1]["status"],
            "verified": False,
            "read_only": True,
            "wrote": False,
            "slice": audit_slice,
        },
        "read_only": True,
        "wrote": False,
        "save_cta": "Sign in to save as .rslz",
    }
