"""Shared pytest fixtures for the API tests."""
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture(scope="module")
def client():
    """FastAPI TestClient bound to the live app.

    Module-scoped so the singleton Titanos state (loaded once at import)
    is reused across the test file rather than reset per test.
    """
    if str(ROOT) not in sys.path:
        sys.path.insert(0, str(ROOT))
    from fastapi.testclient import TestClient
    from app import app
    return TestClient(app)


@pytest.fixture(autouse=True)
def _isolated_use_factors(tmp_path, monkeypatch):
    """Use factors from /assist go to a temp file, never the repo's data/."""
    monkeypatch.setenv("RESILEOS_FACTORS_PATH", str(tmp_path / "use_factors.jsonl"))
    monkeypatch.setenv("RESILEOS_FILES_DIR", str(tmp_path / "files"))
    monkeypatch.setenv("RESILEOS_HERMES_INDEX", str(tmp_path / "hermes_index.jsonl"))


@pytest.fixture(autouse=True)
def _offline_live_search(monkeypatch):
    """Keep the suite offline. Search tests override this with fake pages."""

    async def _empty(query, max_results=6):
        return {"status": "EMPTY", "provider": "duckduckgo", "results": [], "error": None}

    monkeypatch.setattr("resileos.chat.live_search.live_web_rows", _empty)
