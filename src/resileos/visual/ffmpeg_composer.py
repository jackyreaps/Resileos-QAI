"""Deterministic FFmpeg composition with a labeled CPU fallback."""
from __future__ import annotations

import subprocess
from pathlib import Path
from typing import Any

from resileos.visual.audio_mix import SAMPLE_RATE, mix_tracks, write_wav
from resileos.visual.tooling import ffmpeg_bin

import numpy as np


def compose_final(
    video: str,
    voiceover: str,
    music: str,
    captions: str,
    out: str,
    *,
    sfx: str | None = None,
) -> dict[str, Any]:
    """Deterministic spec in, video out. Falls back when FFmpeg is absent."""
    binary = ffmpeg_bin()
    target = str(out)
    Path(target).parent.mkdir(parents=True, exist_ok=True)
    if binary:
        cmd = [
            binary,
            "-y",
            "-i",
            video,
            "-i",
            voiceover,
            "-i",
            music,
        ]
        filter_complex = (
            "[1:a]volume=0.501187[vo];[2:a]volume=0.1[mu];"
            "[vo][mu]amix=inputs=2:duration=longest[a]"
        )
        if sfx:
            cmd.extend(["-i", sfx])
            filter_complex = (
                "[1:a]volume=0.501187[vo];[2:a]volume=0.1[mu];"
                "[3:a]volume=0.251189[fx];"
                "[vo][fx][mu]amix=inputs=3:duration=longest[a]"
            )
        cmd.extend(
            [
                "-filter_complex",
                filter_complex,
                "-map",
                "0:v",
                "-map",
                "[a]",
                "-c:v",
                "libx264",
                "-crf",
                "23",
                "-c:a",
                "aac",
                "-b:a",
                "192k",
            ]
        )
        if captions and Path(captions).is_file():
            cmd.extend(["-vf", f"subtitles={captions}"])
        cmd.append(target)
        subprocess.run(cmd, check=True, capture_output=True)
        return {
            "status": "OK",
            "engine": "ffmpeg",
            "fallback": False,
            "label": "FFmpeg composition",
            "path": target,
        }
    mixed_path = str(Path(target).with_suffix(".wav"))
    voice = _read_wav(voiceover)
    music_audio = _read_wav(music)
    sfx_audio = _read_wav(sfx) if sfx else None
    mixed, plan = mix_tracks(voice=voice, sfx=sfx_audio, music=music_audio)
    write_wav(mixed_path, mixed, sr=SAMPLE_RATE)
    marker = Path(target)
    marker.write_text(
        "FFMPEG_FALLBACK\n"
        f"video={video}\n"
        f"audio={mixed_path}\n"
        f"captions={captions}\n",
        encoding="utf-8",
    )
    return {
        "status": "OK",
        "engine": "cpu_fallback",
        "fallback": True,
        "label": "FFmpeg missing — CPU compose fallback",
        "path": str(marker),
        "audio_path": mixed_path,
        "mix": plan,
        "captions": captions,
        "source_video": video,
    }


def _read_wav(path: str | None) -> np.ndarray | None:
    if not path:
        return None
    target = Path(path)
    if not target.is_file():
        return None
    import wave

    with wave.open(str(target), "rb") as handle:
        frames = handle.readframes(handle.getnframes())
        width = handle.getsampwidth()
        channels = handle.getnchannels()
    if width != 2:
        return None
    data = np.frombuffer(frames, dtype=np.int16).astype(np.float64) / 32767.0
    if channels > 1:
        data = data.reshape(-1, channels).mean(axis=1)
    return data
