"""Deterministic grid A*. Manhattan heuristic. 2D or 3D coordinates."""
from __future__ import annotations

import heapq
from typing import Any


def find_path(
    start: tuple,
    goal: tuple,
    grid: list[list[bool]],
) -> list[tuple]:
    """``grid[x][z] is True`` means walkable. Returns [] when no path exists."""
    if not grid or not grid[0]:
        return []
    start_cell = _cell(start)
    goal_cell = _cell(goal)
    three_d = len(start) >= 3 or len(goal) >= 3
    y = start[1] if len(start) >= 3 else (goal[1] if len(goal) >= 3 else 0)

    if not _walkable(grid, start_cell) or not _walkable(grid, goal_cell):
        return []
    if start_cell == goal_cell:
        return [_emit(start_cell, y, three_d)]

    open_heap: list[tuple[int, int, int, tuple[int, int]]] = []
    heapq.heappush(open_heap, (_heuristic(start_cell, goal_cell), 0, 0, start_cell))
    came_from: dict[tuple[int, int], tuple[int, int]] = {}
    g_score: dict[tuple[int, int], int] = {start_cell: 0}
    closed: set[tuple[int, int]] = set()
    tie = 1

    while open_heap:
        _f, g, _t, current = heapq.heappop(open_heap)
        if current in closed:
            continue
        closed.add(current)
        if current == goal_cell:
            return [
                _emit(cell, y, three_d)
                for cell in _reconstruct(came_from, current)
            ]
        cx, cz = current
        for dx, dz in ((-1, 0), (1, 0), (0, -1), (0, 1)):
            nxt = (cx + dx, cz + dz)
            if not _walkable(grid, nxt) or nxt in closed:
                continue
            tentative = g + 1
            if tentative < g_score.get(nxt, 1 << 30):
                came_from[nxt] = current
                g_score[nxt] = tentative
                f = tentative + _heuristic(nxt, goal_cell)
                heapq.heappush(open_heap, (f, tentative, tie, nxt))
                tie += 1
    return []


def _cell(coord: tuple) -> tuple[int, int]:
    if len(coord) >= 3:
        return (int(coord[0]), int(coord[2]))
    if len(coord) == 2:
        return (int(coord[0]), int(coord[1]))
    raise ValueError("path coordinates must be 2D or 3D")


def _emit(cell: tuple[int, int], y: Any, three_d: bool) -> tuple:
    if three_d:
        return (cell[0], y, cell[1])
    return cell


def _walkable(grid: list[list[bool]], cell: tuple[int, int]) -> bool:
    x, z = cell
    if x < 0 or z < 0 or x >= len(grid) or z >= len(grid[x]):
        return False
    return bool(grid[x][z])


def _heuristic(a: tuple[int, int], b: tuple[int, int]) -> int:
    return abs(a[0] - b[0]) + abs(a[1] - b[1])


def _reconstruct(
    came_from: dict[tuple[int, int], tuple[int, int]],
    current: tuple[int, int],
) -> list[tuple[int, int]]:
    path = [current]
    while current in came_from:
        current = came_from[current]
        path.append(current)
    path.reverse()
    return path
