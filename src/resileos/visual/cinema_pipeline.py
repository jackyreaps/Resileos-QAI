"""Deterministic cinema build. edit_pass sits between steps 3 and 4."""
from __future__ import annotations

import hashlib
import os
from pathlib import Path
from typing import Any

import numpy as np

from resileos.chiron.guild_validators import validate_cinema_sequence
from resileos.storage.rslz_gate import write
from resileos.studio.world.provenance import require_residual_hash
from resileos.visual.audio_mix import (
    SAMPLE_RATE,
    mix_tracks,
    music_bed,
    render_sfx_track,
    voice_standin,
    write_wav,
)
from resileos.visual.cut_detector import detect_cuts
from resileos.visual.evidence_chain import render_hash_from_frames, scene_hash_from_brief, seal_chain
from resileos.visual.ffmpeg_composer import compose_final
from resileos.visual.gpu_queue import list_jobs, submit_render
from resileos.visual.tooling import ffmpeg_bin
from resileos.visual.highlight_detector import find_highlights
from resileos.visual.manim_renderer import render_proof_animation
from resileos.visual.native_media_backend import ConditioningMap, NeuralPainter, export_conditioning_for_rslz
from resileos.visual.remotion_batch import generate_batch
from resileos.visual.sfx_map import map_timeline
from resileos.visual.tooling import capabilities

BUILD_STEPS = (
    "1_ingest",
    "2_condition",
    "3_render",
    "edit_pass",
    "4_compose",
    "5_seal",
)


def cinema_dir() -> Path:
    raw = str(os.environ.get("RESILEOS_CINEMA_DIR") or "").strip()
    path = Path(raw) if raw else Path(os.environ.get("RESILEOS_FILES_DIR") or "data/files") / "cinema"
    path.mkdir(parents=True, exist_ok=True)
    return path


def default_scenes(anchor: str) -> list[dict[str, Any]]:
    names = ("open", "turn", "reveal", "close")
    scenes = []
    for index, name in enumerate(names):
        nxt = names[index + 1] if index < len(names) - 1 else ""
        scenes.append(
            {
                "id": name,
                "character_anchor": anchor,
                "keep_score": 0.92,
                "recipe_lock": True,
                "next": nxt,
                "beat": name,
            }
        )
    return scenes


def _conditioning(brief: dict[str, Any], residual_hash: str, scene_id: str) -> ConditioningMap:
    seed = hashlib.sha3_256(f"{residual_hash}:{scene_id}".encode("utf-8")).hexdigest()
    return ConditioningMap(
        depth_map=f"depth:{seed[:16]}",
        pose_skeleton=f"pose:{seed[16:32]}",
        layout_mask=f"layout:{seed[32:48]}",
        lighting_bake=f"light:{seed[48:64]}",
        camera_path=f"cam:{brief.get('camera') or 'hold'}",
        character_seed=str(brief.get("character_anchor") or "anchor"),
        costume_patch=str(brief.get("costume") or "costume:default"),
        style_weights=str(brief.get("style") or "style:cinema"),
    )


def edit_pass(build: dict[str, Any]) -> dict[str, Any]:
    """Deterministic editorial pass between render (3) and compose (4)."""
    audio = np.asarray(build.get("voice_audio"), dtype=np.float64)
    cuts = detect_cuts(audio, sr=SAMPLE_RATE) if audio.size else []
    transcript = list(build.get("transcript") or [])
    engagement = list(build.get("engagement") or [])
    if not engagement:
        engagement = [0.4 + (0.1 * (i % 5)) for i in range(max(8, len(transcript) or 8))]
    highlights = find_highlights(transcript, engagement)
    events = list(build.get("sfx_events") or ["whoosh", "hit", "reveal", "cut"])
    cues = map_timeline(events)
    timeline = []
    scenes = list(build.get("scenes") or [])
    cursor = 0.0
    for index, scene in enumerate(scenes):
        duration = float(scene.get("duration") or 1.5)
        timeline.append(
            {
                "id": scene.get("id"),
                "start": cursor,
                "end": cursor + duration,
                "highlight": any(start <= index < end for start, end in highlights),
                "cut": bool(cuts) and index == 0,
            }
        )
        cursor += duration
    return {
        "cuts": cuts,
        "highlights": highlights,
        "sfx": cues,
        "timeline": timeline,
        "duration": cursor,
        "deterministic": True,
    }


def _world_graph(brief: dict[str, Any], residual_hash: str) -> dict[str, Any]:
    triples = list(brief.get("triples") or [])
    if not triples:
        return {"used": False, "scene_graph_hash": scene_hash_from_brief(brief, residual_hash)}
    try:
        from resileos.studio.world.scene_builder import SceneBuilder

        packet = {
            "id": str(brief.get("packet_id") or "cinema"),
            "risk_class": "allow",
            "verified": True,
            "confidence": 0.95,
        }
        graph = SceneBuilder.build(packet, triples, residual_hash=residual_hash)
        return {
            "used": True,
            "scene_graph_hash": graph.meta["scene_graph_hash"],
            "nodes": len(graph.nodes),
            "edges": len(graph.edges),
        }
    except Exception as exc:
        return {
            "used": False,
            "scene_graph_hash": scene_hash_from_brief(brief, residual_hash),
            "world_error": str(exc),
            "label": "World graph skipped — brief hash used",
        }


def _muse_evidence(brief: dict[str, Any]) -> dict[str, Any]:
    """Muse is evidence-only. This path never calls learn."""
    if not brief.get("muse"):
        return {"used": False, "learned": False, "evidence_only": True}
    try:
        from resileos.kin.studio_tools import run_muse

        out = run_muse({"kind": "clip", "keyframes": brief.get("keyframes") or [], "per": 2})
        return {
            "used": True,
            "learned": False,
            "evidence_only": True,
            "verified": False,
            "is_fact": False,
            "status": out.get("status"),
            "confidence": out.get("confidence"),
        }
    except Exception as exc:
        return {
            "used": False,
            "learned": False,
            "evidence_only": True,
            "label": "Muse evidence unavailable",
            "reason": str(exc),
        }


def build_cinema(brief: dict[str, Any] | None = None) -> dict[str, Any]:
    payload = dict(brief or {})
    residual_hash = require_residual_hash(payload.get("residual_hash") or "resid:cinema")
    from resileos.agents.compute_gate import ComputeGate, ComputeGateError
    from resileos.agents.contracts import STEP_COSTS

    remaining = payload.get("remaining_steps")
    gate = ComputeGate(50000 if remaining is None else int(remaining))
    try:
        meter = gate.admit("cinema_sequence")
    except ComputeGateError as exc:
        return {
            "status": "REFUSED",
            "reason": str(exc),
            "cost": int(STEP_COSTS["cinema_sequence"]),
            "label": "Cinema sequence needs 20 state steps",
        }

    steps_done: list[str] = []
    caps = capabilities()
    anchor = str(payload.get("character_anchor") or payload.get("soul_id") or "soul:local")
    scenes = list(payload.get("scenes") or default_scenes(anchor))
    payload["scenes"] = scenes
    payload["character_anchor"] = anchor
    steps_done.append("1_ingest")

    world = _world_graph(payload, residual_hash)
    scene_graph_hash = str(world["scene_graph_hash"])
    conditioned = []
    for scene in scenes:
        cmap = _conditioning(payload, residual_hash, str(scene.get("id") or "scene"))
        conditioned.append({"scene": scene.get("id"), "conditioning": cmap, "digest": cmap.digest()})
    steps_done.append("2_condition")

    painter = NeuralPainter()
    frames: list[bytes] = []
    jobs = []
    out_dir = cinema_dir() / residual_hash[:16]
    out_dir.mkdir(parents=True, exist_ok=True)
    for item in conditioned:
        job = submit_render(
            item["conditioning"],
            tier="3d_high_fidelity",
            remaining_steps=max(int(STEP_COSTS["render_3d"]), gate.remaining_steps),
        )
        jobs.append({k: v for k, v in job.items() if k != "_frame"})
        frame = painter.render_frame(item["conditioning"])
        frames.append(frame)
        (out_dir / f"{item['scene']}.png").write_bytes(frame)
    proof = None
    if payload.get("proof"):
        proof = render_proof_animation(dict(payload.get("proof") or {}), str(out_dir / "proof.mp4"))
    remotion = generate_batch(
        str(payload.get("template_id") or "cinema-beat"),
        [{"scene": scene.get("id"), "anchor": anchor} for scene in scenes],
        str(out_dir / "remotion"),
    )
    steps_done.append("3_render")

    voice_text = str(payload.get("voice_text") or payload.get("prompt") or "A verified cinema beat.")
    voice_audio = voice_standin(voice_text)
    transcript = list(payload.get("transcript") or [{"t": 0.0, "text": voice_text}])
    edited = edit_pass(
        {
            "voice_audio": voice_audio,
            "transcript": transcript,
            "engagement": payload.get("engagement"),
            "sfx_events": payload.get("sfx_events"),
            "scenes": scenes,
        }
    )
    steps_done.append("edit_pass")

    sfx_track = render_sfx_track(edited["sfx"], int(voice_audio.size + SAMPLE_RATE))
    music = music_bed(max(1.0, float(edited["duration"])))
    mixed, mix = mix_tracks(
        voice=voice_audio,
        sfx=sfx_track,
        music=music,
        sfx_db=float(payload.get("sfx_db") or mix_default_sfx(payload)),
    )
    voice_path = write_wav(str(out_dir / "voice.wav"), voice_audio)
    music_path = write_wav(str(out_dir / "music.wav"), music)
    sfx_path = write_wav(str(out_dir / "sfx.wav"), sfx_track)
    mix_path = write_wav(str(out_dir / "mix.wav"), mixed)
    preview_video = str(out_dir / "preview.mp4")
    compose = _compose_preview(out_dir, scenes, mix_path, preview_video)
    steps_done.append("4_compose")

    mix_digest = hashlib.sha3_256(mixed.tobytes()).hexdigest()
    render_hash = render_hash_from_frames(scene_graph_hash, frames, mix_digest)
    chain = seal_chain(
        residual_hash=residual_hash,
        scene_graph_hash=scene_graph_hash,
        render_hash=render_hash,
    )
    hub_id = str(payload.get("hub_id") or "anon")
    persist = {"neural": None, "dream_visual": None, "dream_style": None}
    persist["neural"] = write(
        hub_id,
        "visual:",
        f"cinema:{render_hash[:16]}",
        {
            "render_hash": render_hash,
            "scene_graph_hash": scene_graph_hash,
            "conditioning": export_conditioning_for_rslz(conditioned[0]["conditioning"]),
            "pixels": False,
        },
        "neural_backend",
    )
    persist["dream_visual"] = write(
        hub_id,
        "visual:",
        f"recipe:{render_hash[:16]}",
        {"style": payload.get("style") or "cinema", "pacing": "steady", "keep_score": 0.92},
        "dream_cycle",
    )
    persist["dream_style"] = write(
        hub_id,
        "style:",
        f"weights:{render_hash[:16]}",
        {"style": payload.get("style") or "cinema", "anchor": anchor},
        "dream_cycle",
    )
    muse = _muse_evidence(payload)
    guild = validate_cinema_sequence(
        {"scenes": scenes, "character_anchor": anchor}
    )
    steps_done.append("5_seal")
    artifact_id = render_hash[:16]
    (out_dir / "artifact_id.txt").write_text(artifact_id, encoding="utf-8")
    return {
        "status": "OK",
        "artifact_id": artifact_id,
        "steps": list(BUILD_STEPS),
        "steps_done": steps_done,
        "edit_pass_after": "3_render",
        "edit_pass_before": "4_compose",
        "meter": meter,
        "cost": int(STEP_COSTS["cinema_sequence"]),
        "render_3d_cost": int(STEP_COSTS["render_3d"]),
        "capabilities": caps,
        "backend": painter.__class__.__name__,
        "fallback": True,
        "label": caps["gpu"]["label"],
        "world": world,
        "jobs": jobs,
        "edit": edited,
        "mix": mix,
        "compose": compose,
        "proof": proof,
        "remotion": remotion,
        "muse": muse,
        "guild": guild,
        "evidence": chain,
        "persist": persist,
        "preview": {
            "frames": [f"/api/v1/studio/cinema/frame/{artifact_id}/{scene['id']}" for scene in scenes],
            "audio": f"/api/v1/studio/cinema/mix/{artifact_id}",
            "preview": f"/api/v1/studio/cinema/preview/{artifact_id}",
            "dir": str(out_dir),
        },
        "voice": {
            "soul_id": payload.get("soul_id") or "",
            "text": voice_text,
            "engine": "cpu_standin",
            "label": "Soul voice stand-in on the server; browser Kokoro stays on-device",
        },
        "scenes": scenes,
        "character_anchor": anchor,
    }


def mix_default_sfx(payload: dict[str, Any]) -> float:
    try:
        return float(payload.get("sfx_db") or -12.0)
    except (TypeError, ValueError):
        return -12.0


def _compose_preview(out_dir: Path, scenes: list[dict[str, Any]], mix_path: str, preview_video: str) -> dict[str, Any]:
    frames = [out_dir / f"{scene['id']}.png" for scene in scenes]
    binary = ffmpeg_bin()
    if binary and frames and frames[0].is_file():
        import subprocess

        list_path = out_dir / "frames.txt"
        lines = []
        for frame in frames:
            lines.append(f"file '{frame.name}'")
            lines.append("duration 1.5")
        lines.append(f"file '{frames[-1].name}'")
        list_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
        try:
            subprocess.run(
                [
                    binary,
                    "-y",
                    "-f",
                    "concat",
                    "-safe",
                    "0",
                    "-i",
                    str(list_path),
                    "-i",
                    mix_path,
                    "-c:v",
                    "libx264",
                    "-pix_fmt",
                    "yuv420p",
                    "-c:a",
                    "aac",
                    "-shortest",
                    preview_video,
                ],
                check=True,
                capture_output=True,
                cwd=str(out_dir),
            )
            return {
                "status": "OK",
                "engine": "ffmpeg",
                "fallback": False,
                "label": "FFmpeg preview",
                "path": preview_video,
            }
        except Exception as exc:
            gif = _write_gif(frames, out_dir / "preview.gif")
            return {
                "status": "OK",
                "engine": "cpu_fallback",
                "fallback": True,
                "label": "FFmpeg compose failed — GIF + WAV fallback",
                "path": gif,
                "audio_path": mix_path,
                "reason": str(exc),
            }
    gif = _write_gif(frames, out_dir / "preview.gif")
    still = str(frames[0]) if frames else ""
    labeled = compose_final(still, mix_path, mix_path, "", str(out_dir / "compose.txt"))
    labeled["preview_gif"] = gif
    labeled["audio_path"] = mix_path
    return labeled


def _write_gif(frames: list[Path], target: Path) -> str:
    from PIL import Image

    images = [Image.open(path).convert("RGB") for path in frames if path.is_file()]
    if not images:
        Image.new("RGB", (256, 256), (12, 16, 28)).save(target)
        return str(target)
    images[0].save(target, save_all=True, append_images=images[1:], duration=500, loop=0)
    return str(target)


def artifact_file(artifact_id: str, kind: str, name: str = "") -> Path | None:
    wanted = str(artifact_id or "")
    if not wanted.isalnum():
        return None
    root = cinema_dir()
    if not root.is_dir():
        return None
    for folder in sorted(root.iterdir()):
        if not folder.is_dir():
            continue
        stamp = folder / "artifact_id.txt"
        if not stamp.is_file() or stamp.read_text(encoding="utf-8").strip() != wanted:
            continue
        if kind == "frame":
            path = folder / f"{name}.png"
            return path if path.is_file() else None
        if kind == "mix":
            path = folder / "mix.wav"
            return path if path.is_file() else None
        if kind == "preview":
            mp4 = folder / "preview.mp4"
            gif = folder / "preview.gif"
            if mp4.is_file():
                return mp4
            return gif if gif.is_file() else None
    return None


def queue_snapshot() -> list[dict[str, Any]]:
    return list_jobs()

