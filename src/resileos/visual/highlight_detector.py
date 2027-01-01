"""NeonClipping highlights. Deterministic top windows."""
from __future__ import annotations


def find_highlights(
    transcript: list[dict],
    engagement: list[float],
) -> list[tuple]:
    """
    transcript: [{"t": 0.0, "text": "..."}, ...]
    engagement: per-second engagement score (from platform API)
    Returns: [(start, end), ...] top 3 highlights
    """
    _ = transcript
    scores = [float(item) for item in (engagement or [])]
    if not scores:
        return []
    window = 30 if len(scores) >= 30 else max(1, len(scores))
    step = 10 if window == 30 else max(1, window // 3)
    windows: list[tuple[int, float]] = []
    last = max(0, len(scores) - window)
    for i in range(0, last + 1, step):
        chunk = scores[i : i + window]
        avg = sum(chunk) / float(len(chunk))
        windows.append((i, avg))
    windows.sort(key=lambda item: (-item[1], item[0]))
    picked: list[tuple[int, int]] = []
    for start, _avg in windows:
        span = (int(start), int(start + window))
        if span not in picked:
            picked.append(span)
        if len(picked) == 3:
            break
    return picked
