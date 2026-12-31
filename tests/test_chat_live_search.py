"""Chat search fallback: index miss -> live web -> cited unverified answer."""
from __future__ import annotations

import asyncio

from resileos.chat.assist import AssistBody, run_assist
from resileos.chat.live_search import chat_search, save_web_result
from resileos.storage.rslz_gate import TitanosKvStore, default_gate_store, set_gate_store


PAGES = [
    {
        "title": "Tokyo",
        "url": "https://en.wikipedia.org/wiki/Tokyo",
        "snippet": "Tokyo is the capital of Japan.",
        "origin_label": "From the web",
        "attestation": "UNVERIFIED_EXTERNAL",
    }
]


def test_index_miss_runs_web_search_and_does_not_learn(monkeypatch):
    writes = []

    async def chat_fn(*_a, **_k):
        return {
            "status": "ABSTAINED",
            "value": "I don't have a saved fact for that. I won't guess.",
            "reply_text": "I don't have a saved fact for that. I won't guess.",
            "verified": False,
        }

    async def fake_web(query, max_results=6):
        assert "capital of Japan" in query
        return {"status": "SUCCESS", "provider": "duckduckgo", "results": PAGES, "error": None}

    monkeypatch.setattr("resileos.chat.live_search.live_web_rows", fake_web)
    monkeypatch.setattr("resileos.chat.assist.native_chat_search", chat_search)

    out = asyncio.run(
        run_assist(
            AssistBody(message="What is the capital of Japan?"),
            titanos=type("T", (), {"learn": lambda *a, **k: writes.append(a), "ask_list": lambda *a, **k: []})(),
            chat_fn=chat_fn,
            crawl_top=0,
        )
    )
    assert writes == []
    assert out["verified"] is False
    assert out["from_web"] is True
    assert out["attestation"] == "UNVERIFIED_EXTERNAL"
    assert out["assist"]["learned"] is False
    assert "from the web" in out["reply_text"].lower()
    assert out["assist"]["sources"][0]["url"] == "https://en.wikipedia.org/wiki/Tokyo"
    assert "LEARNED_STRUCTURAL" not in str(out.get("attestation"))
    assert out.get("save_offer") is True


def test_plain_notes_do_not_auto_search(monkeypatch):
    called = []

    async def fake_web(query, max_results=6):
        called.append(query)
        return {"status": "SUCCESS", "provider": "duckduckgo", "results": PAGES, "error": None}

    monkeypatch.setattr("resileos.chat.live_search.live_web_rows", fake_web)
    out = asyncio.run(
        run_assist(
            AssistBody(message="Alice works at Acme."),
            titanos=None,
            crawl_top=0,
        )
    )
    assert called == []
    assert out.get("learned_proposals")


def test_user_search_followup_uses_live_web(monkeypatch):
    async def fake_web(query, max_results=6):
        return {"status": "SUCCESS", "provider": "duckduckgo", "results": PAGES, "error": None}

    monkeypatch.setattr("resileos.chat.live_search.live_web_rows", fake_web)
    packed = asyncio.run(chat_search("So you can't search"))
    assert packed["from_web"] is True
    assert packed["search"]["results"][0]["url"].startswith("https://")
    assert packed["verified"] is False
    assert "Our search index has nothing" not in packed["reply_text"]


def test_save_web_requires_approval_and_uses_the_gate():
    set_gate_store(TitanosKvStore())
    try:
        save_web_result(
            hub_id="anon",
            url="https://en.wikipedia.org/wiki/Tokyo",
            title="Tokyo",
            snippet="Tokyo is the capital of Japan.",
            user_approved=False,
        )
        raise AssertionError("save without approval should fail")
    except Exception as exc:
        assert "approval" in str(exc).lower() or "boundary" in str(exc).lower() or "user" in str(exc).lower()
    saved = save_web_result(
        hub_id="anon",
        url="https://en.wikipedia.org/wiki/Tokyo",
        title="Tokyo",
        snippet="Tokyo is the capital of Japan.",
        user_approved=True,
    )
    assert saved["status"] == "OK"
    assert saved["attestation"] == "UNVERIFIED_EXTERNAL"
    assert saved["learned_structural"] is False
    stored = default_gate_store().get("anon", "chat:web", saved["key"])
    assert stored["attestation"] == "UNVERIFIED_EXTERNAL"
    assert stored["url"] == "https://en.wikipedia.org/wiki/Tokyo"


def test_confirm_route_saves_web_page_only_after_approval(client, monkeypatch):
    import app as app_module

    monkeypatch.setattr(app_module, "_AUTH_BYPASS", True)
    set_gate_store(TitanosKvStore())
    denied = client.post(
        "/api/v1/memory/confirm",
        json={
            "hub_id": "anon",
            "from_web": True,
            "user_approved": False,
            "url": "https://en.wikipedia.org/wiki/Tokyo",
            "title": "Tokyo",
        },
    )
    assert denied.status_code == 403
    saved = client.post(
        "/api/v1/memory/confirm",
        json={
            "hub_id": "anon",
            "from_web": True,
            "user_approved": True,
            "url": "https://en.wikipedia.org/wiki/Tokyo",
            "title": "Tokyo",
            "snippet": "Tokyo is the capital of Japan.",
        },
    )
    assert saved.status_code == 200, saved.text
    body = saved.json()
    assert body["wrote"] is True
    assert body["attestation"] == "UNVERIFIED_EXTERNAL"
    assert body["learned_structural"] is False
