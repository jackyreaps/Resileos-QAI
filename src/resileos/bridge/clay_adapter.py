"""Clay Engine bridge. Local CLI only. Publish is fail-closed."""
from __future__ import annotations

import json
import pathlib
import shutil
import subprocess
from typing import Any

CLAY_OBOL = {
    "slot_id": "obol:clay_engine",
    "provider": "clay",
    "required_scopes": ["local_runtime"],
    "human_label": "Clay Engine (local CLI, free)",
}


class ClayNotInstalledError(RuntimeError):
    """Raised when the optional ``clay`` CLI is not on PATH."""


class ClayPublishDeniedError(PermissionError):
    """Raised when publish is requested without explicit approval."""


def clay_available() -> bool:
    return shutil.which("clay") is not None


def build_game(spec: dict[str, Any], out_dir: str) -> str:
    """Encode a game spec into a Clay TypeScript project. Returns project path."""
    _require_clay()
    project = pathlib.Path(out_dir) / "soul-game"
    subprocess.run(["clay", "new", str(project)], check=True)
    src = project / "src"
    src.mkdir(parents=True, exist_ok=True)
    (src / "settings.ts").write_text(_generate_settings(spec), encoding="utf-8")
    (project / "clay.json").write_text(_generate_clay_json(spec), encoding="utf-8")
    return str(project)


def run_game(out_dir: str) -> None:
    """Run a local Clay project. Requires ``clay`` on PATH."""
    _require_clay()
    subprocess.run(["clay", "run"], cwd=out_dir, check=True)


def publish_game(out_dir: str, approved: bool = False) -> None:
    """Fail-closed native build. ``approved`` must be exactly True."""
    if approved is not True:
        raise ClayPublishDeniedError(
            "clay publish requires explicit approved=True"
        )
    _require_clay()
    subprocess.run(["clay", "build"], cwd=out_dir, check=True)


def _require_clay() -> str:
    binary = shutil.which("clay")
    if binary is None:
        raise ClayNotInstalledError("clay is not installed or not on PATH")
    return binary


def _generate_settings(spec: dict[str, Any]) -> str:
    rooms = int(spec.get("rooms", 3))
    physics = spec.get("physics", "rapier")
    navmesh = bool(spec.get("navmesh", True))
    style = spec.get("style", "vox")
    genre = spec.get("genre", "platformer")
    return (
        f"export const ROOMS = {json.dumps(rooms)};\n"
        f"export const PHYSICS = {json.dumps(physics)};\n"
        f"export const NAVMESH = {json.dumps(navmesh)};\n"
        f"export const STYLE = {json.dumps(style)};\n"
        f"export const GENRE = {json.dumps(genre)};\n"
    )


def _generate_clay_json(spec: dict[str, Any]) -> str:
    payload = {
        "title": spec.get("title", "Soul Game"),
        "export": spec.get("export", "exe"),
        "genre": spec.get("genre", "platformer"),
    }
    return json.dumps(payload, indent=2, sort_keys=True) + "\n"
