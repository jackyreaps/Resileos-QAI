"""Spectral HTTP client: robots, timeout, unverified tag."""
from __future__ import annotations

from resileos.spectral.crawlers import fetch_http_page, robots_allows


def test_robots_disallow_blocks_fetch():
    robots = "User-agent: *\nDisallow: /private\n"
    assert robots_allows("https://example.com/private/x", robots) is False
    assert robots_allows("https://example.com/public", robots) is True

    def fake(url, timeout=8.0):
        if url.endswith("/robots.txt"):
            return {"status": "SUCCESS", "content": robots}
        return {"status": "SUCCESS", "content": "<html>nope</html>", "url": url}

    blocked = fetch_http_page("https://example.com/private/x", fetch_fn=fake)
    assert blocked["status"] == "BLOCKED"
    assert blocked["attestation"] == "UNVERIFIED_EXTERNAL"
    ok = fetch_http_page("https://example.com/public", fetch_fn=fake)
    assert ok["status"] == "SUCCESS"
    assert ok["verified"] is False
    assert ok["taint"] == "UNVERIFIED_EXTERNAL"


def test_http_timeout_is_reported():
    def fake(url, timeout=8.0):
        return {"status": "TIMEOUT", "content": "", "reason": "timeout"}

    page = fetch_http_page("https://example.com/", fetch_fn=fake, robots_txt="")
    assert page["status"] == "TIMEOUT"
    assert page["attestation"] == "UNVERIFIED_EXTERNAL"
