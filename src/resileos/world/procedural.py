"""Deterministic layered-noise terrain. Pure Python, no external call."""
from __future__ import annotations

import math
from typing import Any


def generate_terrain(seed: int, size: int, resolution: int) -> dict[str, Any]:
    """Return positions, normals, and triangle indices for a height grid."""
    if resolution < 1:
        raise ValueError("resolution must be >= 1")
    positions: list[tuple[float, float, float]] = []
    indices: list[int] = []
    for x in range(resolution + 1):
        for z in range(resolution + 1):
            nx = x / resolution * size
            nz = z / resolution * size
            y = _sdf_height(nx, nz, seed)
            positions.append((nx, y, nz))
    stride = resolution + 1
    for x in range(resolution):
        for z in range(resolution):
            i = x * stride + z
            indices.extend(
                [i, i + 1, i + stride, i + 1, i + stride + 1, i + stride]
            )
    return {
        "positions": positions,
        "normals": _compute_normals(positions, resolution),
        "indices": indices,
    }


def _sdf_height(x: float, z: float, seed: int) -> float:
    h = 0.0
    for octave in range(5):
        freq = 2**octave
        amp = 1.0 / (2**octave)
        h += amp * _value_noise(x * freq * 0.08, z * freq * 0.08, seed + octave)
    return h * 10.0


def _fade(t: float) -> float:
    return t * t * t * (t * (t * 6.0 - 15.0) + 10.0)


def _lerp(a: float, b: float, t: float) -> float:
    return a + (b - a) * t


def _hash2(ix: int, iz: int, seed: int) -> float:
    n = (ix * 374761393 + iz * 668265263 + seed * 1274126177) & 0xFFFFFFFF
    n = (n ^ (n >> 13)) * 1274126177 & 0xFFFFFFFF
    n = n ^ (n >> 16)
    return (n & 0xFFFFFF) / float(0xFFFFFF)


def _value_noise(x: float, z: float, seed: int) -> float:
    x0 = math.floor(x)
    z0 = math.floor(z)
    fx = _fade(x - x0)
    fz = _fade(z - z0)
    v00 = _hash2(int(x0), int(z0), seed)
    v10 = _hash2(int(x0) + 1, int(z0), seed)
    v01 = _hash2(int(x0), int(z0) + 1, seed)
    v11 = _hash2(int(x0) + 1, int(z0) + 1, seed)
    return _lerp(_lerp(v00, v10, fx), _lerp(v01, v11, fx), fz) * 2.0 - 1.0


def _compute_normals(
    positions: list[tuple[float, float, float]], resolution: int
) -> list[tuple[float, float, float]]:
    stride = resolution + 1
    normals: list[tuple[float, float, float]] = []
    for x in range(stride):
        for z in range(stride):
            i = x * stride + z
            left = positions[i - stride] if x > 0 else positions[i]
            right = positions[i + stride] if x < resolution else positions[i]
            down = positions[i - 1] if z > 0 else positions[i]
            up = positions[i + 1] if z < resolution else positions[i]
            dx = right[1] - left[1]
            dz = up[1] - down[1]
            nx, ny, nz = -dx, 2.0, -dz
            length = math.sqrt(nx * nx + ny * ny + nz * nz) or 1.0
            normals.append((nx / length, ny / length, nz / length))
    return normals
