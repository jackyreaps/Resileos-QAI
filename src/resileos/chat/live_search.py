"""Live web search for Chat when saved memory has nothing.

Chat checks the local crawl index first. When that index misses, this
module runs the already-wired DuckDuckGo helper (no API key). Results
are tagged UNVERIFIED_EXTERNAL: they are shown with source links and
never written as LEARNED_STRUCTURAL unless the user taps Save.

Muse stays evidence-only and is never used as a search provider.
"""
from __future__ import annotations

import html
import os
import re
from typing import Any, Awaitable, Callable
from urllib.parse import parse_qs, unquote, urlparse

UNVERIFIED_EXTERNAL = "UNVERIFIED_EXTERNAL"
PROVIDER_DUCKDUCKGO = "duckduckgo"
PROVIDER_MONID = "monid"

WebSearchFn = Callable[[str, int], Awaitable[dict[str, Any]]]

_TAG = re.compile(r"<[^>]+>")
_MISS_MARKS = (
    "don't have a saved fact",
    "do not have a saved fact",
    "won't guess",
    "will not guess",
    "no rows were returned",
    "nothing saved",
    "our search index has nothing",
    "that is not a stored fact",
    "i don't have that saved",
    "i do not have that saved",
    "no channel",
    "don't have a verified fact",
    "do not have a verified fact",
)
_SEARCH_FOLLOW = re.compile(
    r"(?i)\b(?:can(?:'|no)?t search|cannot search|could you search|search (?:the )?web|"
    r"look (?:it|that|this) up|find (?:it|that) online)\b"
)
_QUESTION = re.compile(
    r"\?$|^(?:what|who|where|when|why|how|which|is|are|do|does|did|can|could|would)\b",
    re.I,
)


def _plain(text: Any, cap: int = 400) -> str:
    raw = html.unescape(_TAG.sub(" ", str(text or "")))
    return " ".join(raw.split())[:cap]


def unwrap_result_url(url: str) -> str:
    """Turn a DuckDuckGo redirect into the destination URL when present."""
    raw = str(url or "").strip()
    if raw.startswith("//"):
        raw = "https:" + raw
    parsed = urlparse(raw)
    host = (parsed.hostname or "").lower()
    if host.endswith("duckduckgo.com") and parsed.path.startswith("/l/"):
        target = parse_qs(parsed.query).get("uddg") or parse_qs(parsed.query).get("u")
        if target:
            return unquote(target[0])
    return raw


def configured_provider() -> str:
    name = (os.environ.get("RESILEOS_CHAT_SEARCH") or os.environ.get("RESILEOS_SEARCH_FALLBACK") or PROVIDER_DUCKDUCKGO)
    return str(name).strip().lower() or PROVIDER_DUCKDUCKGO


def monid_key() -> str:
    return str(os.environ.get("MONID_API_KEY") or os.environ.get("RESILEOS_MONID_API_KEY") or "").strip()


def provider_status() -> dict[str, Any]:
    """Which live search backend Chat will use, and whether it can run."""
    provider = configured_provider()
    if provider == PROVIDER_MONID:
        if not monid_key():
            return {
                "provider": PROVIDER_MONID,
                "ready": False,
                "needs_env": "MONID_API_KEY",
                "detail": "Web search isn't set up yet. The owner needs to set MONID_API_KEY.",
            }
        return {"provider": PROVIDER_MONID, "ready": True, "needs_env": "", "detail": ""}
    if provider in {"off", "none", "disabled"}:
        return {
            "provider": provider,
            "ready": False,
            "needs_env": "RESILEOS_CHAT_SEARCH",
            "detail": "Web search is turned off on this host.",
        }
    return {"provider": PROVIDER_DUCKDUCKGO, "ready": True, "needs_env": "", "detail": ""}


def memory_miss(reply: dict[str, Any] | None) -> bool:
    """True when Chat has no saved fact to answer from."""
    body = reply or {}
    status = str(body.get("status") or "").upper()
    if status == "CONFLICT":
        return False
    if body.get("verified") is True and status == "ACCEPTED":
        return False
    if status in {"ABSTAINED", "NO_ROWS", "ABSTAIN", "MOUTH_CLOSED"}:
        return True
    text = str(body.get("reply_text") or body.get("value") or "").lower()
    return any(mark in text for mark in _MISS_MARKS)


def wants_search_followup(message: str) -> bool:
    return bool(_SEARCH_FOLLOW.search(message or ""))


def should_search_after_miss(message: str, reply: dict[str, Any] | None) -> bool:
    text = (message or "").strip()
    if not text:
        return False
    low = text.lower()
    if low.startswith(("remember", "learn", "forget")):
        return False
    try:
        from resileos.kin.iris import classify_intent

        intent = classify_intent(text)
        if intent in {"greeting", "smalltalk", "meta"}:
            return False
    except Exception:
        pass
    if wants_search_followup(text):
        return True
    if not _QUESTION.search(text):
        return False
    return memory_miss(reply)


async def live_web_rows(query: str, max_results: int = 6) -> dict[str, Any]:
    """Fetch live web rows from the configured provider. Never writes."""
    status = provider_status()
    if not status["ready"]:
        return {
            "status": "UNAVAILABLE",
            "provider": status["provider"],
            "results": [],
            "error": status["detail"],
            "needs_env": status["needs_env"],
        }
    if status["provider"] == PROVIDER_MONID:
        return await _monid_rows(query, max_results)
    return await _duckduckgo_rows(query, max_results)


async def _duckduckgo_rows(query: str, max_results: int) -> dict[str, Any]:
    from resileos.harness.legions.search import web_search

    raw = await web_search(query, max_results=max_results)
    if not isinstance(raw, dict) or raw.get("status") != "SUCCESS":
        return {
            "status": "ERROR",
            "provider": PROVIDER_DUCKDUCKGO,
            "results": [],
            "error": (raw or {}).get("error") if isinstance(raw, dict) else "search failed",
        }
    rows = []
    for item in raw.get("results") or []:
        if not isinstance(item, dict):
            continue
        url = unwrap_result_url(str(item.get("url") or ""))
        if not url.startswith(("http://", "https://")):
            continue
        rows.append(
            {
                "title": _plain(item.get("title") or url, 160),
                "url": url,
                "snippet": _plain(item.get("snippet") or "", 300),
                "origin": "web",
                "origin_label": "From the web",
                "attestation": UNVERIFIED_EXTERNAL,
                "provenance": UNVERIFIED_EXTERNAL,
            }
        )
    return {
        "status": "SUCCESS" if rows else "EMPTY",
        "provider": PROVIDER_DUCKDUCKGO,
        "results": rows[:max_results],
        "error": None,
    }


async def _monid_rows(query: str, max_results: int) -> dict[str, Any]:
    """Optional Monid path. Unused unless RESILEOS_CHAT_SEARCH=monid and a key is set."""
    import httpx

    key = monid_key()
    try:
        async with httpx.AsyncClient(timeout=10.0) as client:
            resp = await client.get(
                "https://api.monid.ai/v1/search",
                params={"q": query, "limit": max_results},
                headers={"Authorization": f"Bearer {key}", "Accept": "application/json"},
            )
            resp.raise_for_status()
            payload = resp.json()
    except Exception as exc:
        return {
            "status": "ERROR",
            "provider": PROVIDER_MONID,
            "results": [],
            "error": str(exc),
        }
    rows = []
    for item in payload.get("results") or payload.get("data") or []:
        if not isinstance(item, dict):
            continue
        url = str(item.get("url") or item.get("link") or "").strip()
        if not url.startswith(("http://", "https://")):
            continue
        rows.append(
            {
                "title": _plain(item.get("title") or url, 160),
                "url": url,
                "snippet": _plain(item.get("snippet") or item.get("description") or "", 300),
                "origin": "web",
                "origin_label": "From the web",
                "attestation": UNVERIFIED_EXTERNAL,
                "provenance": UNVERIFIED_EXTERNAL,
            }
        )
    return {
        "status": "SUCCESS" if rows else "EMPTY",
        "provider": PROVIDER_MONID,
        "results": rows[:max_results],
        "error": None,
    }


def cited_reply(query: str, rows: list[dict[str, Any]], *, searched_web: bool) -> str:
    if not rows:
        if searched_web:
            return (
                "I don't have that saved, and I couldn't find a clear page on the web either. "
                "Try different words, paste a link, or teach me with a short note."
            )
        return (
            "I don't have that saved. I can search the web if you ask, or you can paste a link."
        )
    lead = (
        "I don't have that saved, so I searched the web. These pages are from the web and are not saved facts:"
        if searched_web
        else "Here's what I found. These pages are not saved facts:"
    )
    lines = [lead]
    for row in rows[:5]:
        title = row.get("title") or row.get("url")
        snippet = str(row.get("snippet") or "")
        if len(snippet) > 140:
            snippet = snippet[:137].rstrip() + "…"
        bit = f"- {title}"
        if snippet:
            bit += f": {snippet}"
        lines.append(bit)
    lines.append("Tap Save this if you want to keep a page. Nothing is stored until you approve it.")
    return "\n".join(lines)


def pack_search_reply(
    query: str,
    rows: list[dict[str, Any]],
    *,
    searched_web: bool,
    provider: str,
    error: str | None = None,
    needs_env: str = "",
) -> dict[str, Any]:
    if error and not rows:
        text = error if needs_env or "set " in error.lower() or "turned off" in error.lower() else (
            "I don't have that saved, and web search didn't work just now. Try again in a moment, or paste a link."
        )
        status = "NO_ROWS"
    else:
        text = cited_reply(query, rows, searched_web=searched_web)
        status = "ACCEPTED" if rows else "NO_ROWS"
    sources = [
        {
            "title": row.get("title") or row.get("url"),
            "url": row.get("url"),
            "snippet": row.get("snippet") or "",
            "origin_label": "From the web",
            "attestation": UNVERIFIED_EXTERNAL,
        }
        for row in rows
        if row.get("url")
    ]
    return {
        "status": status,
        "value": text,
        "reply_text": text,
        "verified": False,
        "source": "web_search",
        "message_kind": "search",
        "from_web": bool(rows) or searched_web,
        "attestation": UNVERIFIED_EXTERNAL,
        "provenance": UNVERIFIED_EXTERNAL,
        "learned": False,
        "save_offer": bool(rows),
        "sources": sources,
        "search": {
            "query": query,
            "status": "SUCCESS" if rows else ("UNAVAILABLE" if needs_env else "EMPTY"),
            "results": rows,
            "fallback_used": provider if searched_web else None,
            "provider": provider,
            "attestation": UNVERIFIED_EXTERNAL,
            "needs_env": needs_env,
        },
    }


async def chat_search(
    query: str,
    *,
    web_fn: WebSearchFn | None = None,
    max_results: int = 6,
) -> dict[str, Any]:
    """Index first, then live web search. Results stay unverified."""
    from resileos.kin import hermes_crawl

    query = str(query or "").strip()
    if not query:
        return pack_search_reply("", [], searched_web=False, provider=configured_provider())

    found = hermes_crawl.native_search(
        query, index=hermes_crawl.shared_index(), fallback=None, max_results=max_results
    )
    native_rows = [
        {
            "title": p.get("title") or p.get("url"),
            "url": p.get("url"),
            "snippet": p.get("snippet") or "",
            "origin": p.get("origin") or "native",
            "origin_label": p.get("origin_label") or "Our index",
            "domain": p.get("domain"),
            "retrieved_at": p.get("retrieved_at"),
            "attestation": UNVERIFIED_EXTERNAL,
            "provenance": UNVERIFIED_EXTERNAL,
        }
        for p in found.get("packets") or []
        if p.get("url")
    ]
    if native_rows:
        packed = pack_search_reply(
            query, native_rows, searched_web=False, provider="native"
        )
        packed["search"]["fallback_used"] = None
        packed["from_web"] = False
        return packed

    fetch = web_fn or live_web_rows
    live = await fetch(query, max_results)
    rows = [row for row in (live.get("results") or []) if isinstance(row, dict)]
    return pack_search_reply(
        query,
        rows,
        searched_web=True,
        provider=str(live.get("provider") or configured_provider()),
        error=live.get("error"),
        needs_env=str(live.get("needs_env") or ""),
    )


def save_web_result(
    *,
    hub_id: str,
    url: str,
    title: str = "",
    snippet: str = "",
    query: str = "",
    user_approved: bool = False,
) -> dict[str, Any]:
    """Save one web page through the gate. Requires the user's approval tap."""
    from resileos.storage.rslz_gate import write

    target = unwrap_result_url(url)
    if not target.startswith(("http://", "https://")):
        raise ValueError("A web address is required.")
    key = re.sub(r"[^a-zA-Z0-9._:-]+", "-", target)[:120] or "page"
    value = {
        "attestation": UNVERIFIED_EXTERNAL,
        "taint": UNVERIFIED_EXTERNAL,
        "provenance": UNVERIFIED_EXTERNAL,
        "title": _plain(title or target, 200),
        "url": target,
        "snippet": _plain(snippet, 400),
        "query": _plain(query, 200),
        "saved_from": "web",
        "subject": "web",
        "relation": "cites",
        "obj": _plain(title or target, 200),
    }
    result = write(
        hub_id or "anon",
        "chat:web",
        key,
        value,
        "user",
        bool(user_approved),
    )
    result["saved"] = True
    result["attestation"] = UNVERIFIED_EXTERNAL
    result["from_web"] = True
    result["learned_structural"] = False
    return result
