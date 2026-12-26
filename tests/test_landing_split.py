"""PR C: homepage stays a product page; deep notes live on How It Works and Kin."""
from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PUBLIC = ROOT / "landing" / "public"


def read(rel: str) -> str:
    return (PUBLIC / rel).read_text(encoding="utf-8")


def test_homepage_is_a_short_product_page():
    html = read("index.html")
    assert "Try Live Demo" in html
    assert "Stores · Derives · Abstains" in html
    assert "starter prompt" in html.lower() or "starter prompts" in html
    assert "pre-seeded demo hub" in html
    assert ".rslz" in html
    assert "Store → Derive → Abstain" in html
    assert "Portable .rslz memory" in html
    assert 'href="/chat"' in html
    assert 'href="/how-it-works"' in html
    assert "Start free in Chat with downloadable .rslz memory. Pro API unlocks programmatic X-API-Key access." in html
    assert "Export demo memory" in html
    assert "Get a free key" not in html
    assert "Sign in for a free key" not in html
    assert "Start free. Sign in for a free key." not in html
    assert "/assets/gods/zeus.webp" not in html
    assert "ILLUSTRATIVE TRACE" not in html
    assert "0/141" not in html
    assert "Moirai" not in html
    assert "Legions and Forge" not in html
    assert "Golden Spiral" not in html
    assert "LALS" not in html


def test_how_it_works_holds_engine_and_packet_notes():
    html = read("how-it-works.html")
    assert "ILLUSTRATIVE TRACE · TITANOS" in html
    assert "float32 default" in html
    assert "0 false conflicts out of 141" in html
    assert 'id="rslz"' in html
    assert "HMAC-SHA3-256" in html
    assert "1,048,576" in html
    assert 'id="security"' in html
    assert "Golden Spiral" in html
    assert "LALS" in html
    assert 'id="economics"' in html
    assert "8.670820" in html
    assert "$0.01124910" in html
    assert 'href="/kin"' in html
    assert "FREE and PLUS" in html
    assert "PRO_API" in html


def test_kin_holds_patron_map():
    html = read("kin.html")
    for name in ("Demi-gods", "Moirai", "Legions", "Forge", "Clotho", "Hephaestus"):
        assert name in html, name
    assert 'href="/how-it-works"' in html


def test_chat_drop_bridges_existing_attach_and_memory_load():
    html = read("chat.html")
    media = read("assets/media.js")
    assert "Drop or paste pictures and files onto the Chat area or composer." in html
    assert "extractPdfText" in media
    assert ".pdf" in html
    assert "Sign in to load a .rslz memory file" in html
    assert "restoreMemory" in html
    assert "sessionState.signed_in" in html
    assert "/state/import" in html
    assert "learn(" not in html
