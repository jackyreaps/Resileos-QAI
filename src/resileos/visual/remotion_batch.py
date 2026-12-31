"""Remotion bulk generation. Spec-only fallback when the CLI is absent."""
from __future__ import annotations

import json
import subprocess
from pathlib import Path
from typing import Any

from resileos.visual.tooling import remotion_available


def generate_batch(template_id: str, variables: list[dict], out_dir: str) -> dict[str, Any]:
    """100 videos from 1 template. No LLM. Spec fallback stays labeled."""
    target = Path(out_dir)
    target.mkdir(parents=True, exist_ok=True)
    outputs: list[str] = []
    specs: list[dict[str, Any]] = []
    use_cli = remotion_available()
    for i, raw in enumerate(variables or []):
        props = dict(raw or {})
        spec = {
            "id": f"{template_id}-{i:03d}",
            "template": str(template_id),
            "props": props,
        }
        specs.append(spec)
        if use_cli:
            out = str(target / f"video_{i:03d}.mp4")
            subprocess.run(
                [
                    "npx",
                    "remotion",
                    "render",
                    str(template_id),
                    out,
                    "--props",
                    json.dumps(props, sort_keys=True),
                ],
                check=True,
                capture_output=True,
            )
            outputs.append(out)
        else:
            out = str(target / f"video_{i:03d}.json")
            Path(out).write_text(json.dumps(spec, sort_keys=True, indent=2), encoding="utf-8")
            outputs.append(out)
    return {
        "status": "OK",
        "engine": "remotion" if use_cli else "spec_fallback",
        "fallback": not use_cli,
        "label": "Remotion batch" if use_cli else "Remotion missing — spec-only fallback",
        "outputs": outputs,
        "specs": specs,
        "count": len(outputs),
    }
