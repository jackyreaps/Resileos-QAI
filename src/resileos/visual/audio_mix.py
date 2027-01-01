"""Voice / SFX / music mix. Priority is voice, then SFX, then music."""
from __future__ import annotations

import io
import wave
from typing import Any

import numpy as np

VOICE_DB = -6.0
SFX_DB = -12.0
SFX_DB_MIN = -18.0
SFX_DB_MAX = -6.0
MUSIC_DB = -20.0
MUSIC_DUCK_DB = -28.0
PRIORITY = ("voice", "sfx", "music")
SAMPLE_RATE = 16000


def db_to_linear(db: float) -> float:
    return float(10.0 ** (float(db) / 20.0))


def clamp_sfx_db(db: float) -> float:
    value = float(db)
    if value < SFX_DB_MIN:
        return SFX_DB_MIN
    if value > SFX_DB_MAX:
        return SFX_DB_MAX
    return value


def mix_plan(
    *,
    sfx_db: float = SFX_DB,
    voice_present: bool = True,
) -> dict[str, Any]:
    sfx = clamp_sfx_db(sfx_db)
    music = MUSIC_DUCK_DB if voice_present else MUSIC_DB
    return {
        "voice_db": VOICE_DB,
        "sfx_db": sfx,
        "music_db": MUSIC_DB,
        "music_ducked_db": music,
        "priority": list(PRIORITY),
        "voice_linear": db_to_linear(VOICE_DB),
        "sfx_linear": db_to_linear(sfx),
        "music_linear": db_to_linear(music),
        "duck_under_voice": bool(voice_present),
    }


def _as_mono(samples: np.ndarray | None, length: int) -> np.ndarray:
    if samples is None:
        return np.zeros(length, dtype=np.float64)
    audio = np.asarray(samples, dtype=np.float64).reshape(-1)
    if audio.size >= length:
        return audio[:length]
    out = np.zeros(length, dtype=np.float64)
    out[: audio.size] = audio
    return out


def tone(hz: float, ms: int, *, sr: int = SAMPLE_RATE, amp: float = 0.4) -> np.ndarray:
    n = max(1, int(sr * (ms / 1000.0)))
    t = np.arange(n, dtype=np.float64) / float(sr)
    env = np.linspace(1.0, 0.05, n)
    return (amp * env * np.sin(2.0 * np.pi * float(hz) * t)).astype(np.float64)


def voice_standin(text: str, *, sr: int = SAMPLE_RATE) -> np.ndarray:
    """Labeled CPU stand-in when no Soul voice file is supplied."""
    words = [part for part in str(text or "resileos").split() if part] or ["resileos"]
    chunks = []
    for index, word in enumerate(words[:24]):
        hz = 180.0 + (sum(ord(ch) for ch in word) % 80)
        chunks.append(tone(hz, 90 + (len(word) * 8), sr=sr, amp=0.35))
        chunks.append(np.zeros(int(sr * 0.04), dtype=np.float64))
        if index > 40:
            break
    return np.concatenate(chunks) if chunks else tone(196.0, 200, sr=sr)


def music_bed(seconds: float, *, sr: int = SAMPLE_RATE) -> np.ndarray:
    n = max(1, int(sr * max(0.25, float(seconds))))
    t = np.arange(n, dtype=np.float64) / float(sr)
    pad = 0.18 * np.sin(2.0 * np.pi * 110.0 * t) + 0.08 * np.sin(2.0 * np.pi * 164.8 * t)
    return pad.astype(np.float64)


def render_sfx_track(cues: list[dict[str, Any]], length: int, *, sr: int = SAMPLE_RATE) -> np.ndarray:
    track = np.zeros(length, dtype=np.float64)
    for cue in cues:
        start = int(float(cue.get("t") or 0.0) * sr)
        wave_part = tone(float(cue.get("hz") or 440.0), int(cue.get("ms") or 80), sr=sr)
        gain = db_to_linear(clamp_sfx_db(float(cue.get("db") or SFX_DB)))
        end = min(length, start + wave_part.size)
        if start >= length or end <= start:
            continue
        track[start:end] += wave_part[: end - start] * gain
    return track


def mix_tracks(
    *,
    voice: np.ndarray | None,
    sfx: np.ndarray | None,
    music: np.ndarray | None,
    sfx_db: float = SFX_DB,
) -> tuple[np.ndarray, dict[str, Any]]:
    length = 1
    for part in (voice, sfx, music):
        if part is not None:
            length = max(length, int(np.asarray(part).reshape(-1).size))
    voice_m = _as_mono(voice, length)
    sfx_m = _as_mono(sfx, length)
    music_m = _as_mono(music, length)
    plan = mix_plan(sfx_db=sfx_db, voice_present=bool(np.max(np.abs(voice_m)) > 1e-6))
    ducked = music_m * float(plan["music_linear"])
    mixed = (
        voice_m * float(plan["voice_linear"])
        + sfx_m * float(plan["sfx_linear"])
        + ducked
    )
    peak = float(np.max(np.abs(mixed))) if mixed.size else 0.0
    if peak > 1.0:
        mixed = mixed / peak
    return mixed.astype(np.float64), plan


def write_wav(path: str, samples: np.ndarray, *, sr: int = SAMPLE_RATE) -> str:
    audio = np.asarray(samples, dtype=np.float64).reshape(-1)
    clipped = np.clip(audio, -1.0, 1.0)
    pcm = (clipped * 32767.0).astype(np.int16)
    with wave.open(path, "wb") as handle:
        handle.setnchannels(1)
        handle.setsampwidth(2)
        handle.setframerate(int(sr))
        handle.writeframes(pcm.tobytes())
    return path


def wav_bytes(samples: np.ndarray, *, sr: int = SAMPLE_RATE) -> bytes:
    buf = io.BytesIO()
    audio = np.asarray(samples, dtype=np.float64).reshape(-1)
    pcm = (np.clip(audio, -1.0, 1.0) * 32767.0).astype(np.int16)
    with wave.open(buf, "wb") as handle:
        handle.setnchannels(1)
        handle.setsampwidth(2)
        handle.setframerate(int(sr))
        handle.writeframes(pcm.tobytes())
    return buf.getvalue()
