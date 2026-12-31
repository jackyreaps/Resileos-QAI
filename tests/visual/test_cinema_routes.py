"""Cinema HTTP surface is reachable and stays honest."""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


def test_cinema_page_and_build(client, monkeypatch, tmp_path):
    import app as app_module

    monkeypatch.setenv("RESILEOS_CINEMA_DIR", str(tmp_path / "cinema"))
    monkeypatch.setenv("RESILEOS_AUTH_BYPASS", "1")
    monkeypatch.setattr(app_module, "_AUTH_BYPASS", True)
    page = client.get("/studio/cinema")
    assert page.status_code == 200
    assert "Studio cinema" in page.text
    assert "Nothing is faked" in page.text
    status = client.get("/api/v1/studio/cinema")
    assert status.status_code == 200
    body = status.json()
    assert body["costs"]["cinema_sequence"] == 20
    assert body["costs"]["render_3d"] == 5
    built = client.post(
        "/api/v1/studio/cinema",
        json={
            "prompt": "Hold the lantern.",
            "voice_text": "Hold the lantern.",
            "residual_hash": "resid:route",
            "character_anchor": "soul:local",
        },
    )
    assert built.status_code == 200
    payload = built.json()
    assert payload["status"] == "OK"
    artifact = payload["artifact_id"]
    frame = client.get(f"/api/v1/studio/cinema/frame/{artifact}/open")
    assert frame.status_code == 200
    assert frame.content.startswith(b"\x89PNG")
    mix = client.get(f"/api/v1/studio/cinema/mix/{artifact}")
    assert mix.status_code == 200
    queue = client.get("/api/v1/studio/cinema/queue")
    assert queue.status_code == 200
    assert "jobs" in queue.json()
