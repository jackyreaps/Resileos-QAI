"""Manim proof animation. Deterministic CPU storyboard when Manim is absent."""
from __future__ import annotations

import hashlib
from pathlib import Path
from typing import Any

from resileos.visual.tooling import manim_available


def render_proof_animation(titanos_output: dict, out_path: str) -> dict[str, Any]:
    """Deterministic. Same proof → same video. Always."""
    payload = dict(titanos_output or {})
    edges = list(payload.get("edges") or [])
    target = Path(out_path)
    target.parent.mkdir(parents=True, exist_ok=True)
    digest = hashlib.sha3_256(repr(edges).encode("utf-8")).hexdigest()
    if manim_available():
        try:
            return _render_manim(edges, str(target), digest)
        except Exception as exc:
            fallback = _render_cpu_storyboard(edges, str(target), digest)
            fallback["manim_error"] = str(exc)
            fallback["label"] = "Manim failed — CPU proof storyboard"
            return fallback
    return _render_cpu_storyboard(edges, str(target), digest)


def _render_manim(edges: list[Any], out_path: str, digest: str) -> dict[str, Any]:
    from manim import Arrow, Scene, Text, Write, GrowArrow, tempconfig

    class ProofScene(Scene):
        def construct(self) -> None:
            for edge in edges:
                src = Text(str(edge[0]))
                dst = Text(str(edge[2]))
                arrow = Arrow(src, dst, buff=0.3)
                label = Text(str(edge[1])).scale(0.7)
                self.play(Write(src), Write(dst))
                self.play(GrowArrow(arrow), Write(label))
                self.wait(0.5)

    with tempconfig({"output_file": out_path, "format": "mp4", "fps": 30, "verbosity": "ERROR"}):
        ProofScene().render()
    return {
        "status": "OK",
        "engine": "manim",
        "fallback": False,
        "label": "Manim proof animation",
        "path": out_path,
        "digest": digest,
        "edges": len(edges),
    }


def _render_cpu_storyboard(edges: list[Any], out_path: str, digest: str) -> dict[str, Any]:
    from PIL import Image, ImageDraw

    frames_dir = Path(out_path).with_suffix("")
    frames_dir.mkdir(parents=True, exist_ok=True)
    paths: list[str] = []
    rows = edges or [("start", "holds", "end")]
    for index, edge in enumerate(rows):
        image = Image.new("RGB", (640, 360), (12, 16, 28))
        draw = ImageDraw.Draw(image)
        src = str(edge[0]) if len(edge) > 0 else "src"
        rel = str(edge[1]) if len(edge) > 1 else "rel"
        dst = str(edge[2]) if len(edge) > 2 else "dst"
        draw.rectangle((40, 140, 200, 220), outline=(56, 189, 248), width=3)
        draw.rectangle((440, 140, 600, 220), outline=(245, 158, 11), width=3)
        draw.line((200, 180, 440, 180), fill=(238, 241, 247), width=3)
        draw.text((56, 168), src[:18], fill=(238, 241, 247))
        draw.text((456, 168), dst[:18], fill=(238, 241, 247))
        draw.text((270, 150), rel[:16], fill=(167, 139, 250))
        draw.text((24, 24), f"proof frame {index + 1}/{len(rows)}", fill=(154, 163, 181))
        frame_path = frames_dir / f"frame_{index:03d}.png"
        image.save(frame_path)
        paths.append(str(frame_path))
    gif_path = str(Path(out_path).with_suffix(".gif"))
    images = [Image.open(path) for path in paths]
    images[0].save(gif_path, save_all=True, append_images=images[1:], duration=500, loop=0)
    return {
        "status": "OK",
        "engine": "cpu_fallback",
        "fallback": True,
        "label": "Manim missing — CPU proof storyboard",
        "path": gif_path,
        "frames": paths,
        "digest": digest,
        "edges": len(rows),
    }
