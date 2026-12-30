"""Deterministic scene graph. Optional store persistence. No 3D library."""
from __future__ import annotations

from dataclasses import asdict, dataclass, replace
from typing import Any, Iterable, Optional


LOD_NEAR = 50.0
LOD_MID = 100.0


@dataclass(frozen=True)
class Node:
    node_id: str
    parent: str | None
    transform: tuple  # (x, y, z, rx, ry, rz, sx, sy, sz)
    mesh_ref: str
    visibility: str  # "visible" | "culled" | "lod_1" | "lod_2"
    collider: str  # "box" | "sphere" | "mesh" | "none"

    def to_dict(self) -> dict[str, Any]:
        d = asdict(self)
        d["transform"] = list(self.transform)
        return d

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "Node":
        transform = data.get("transform", (0, 0, 0, 0, 0, 0, 1, 1, 1))
        return cls(
            node_id=str(data["node_id"] if "node_id" in data else data["id"]),
            parent=data.get("parent"),
            transform=tuple(transform),
            mesh_ref=str(data.get("mesh_ref", "")),
            visibility=str(data.get("visibility", "visible")),
            collider=str(data.get("collider", "box")),
        )


class SceneGraph:
    def __init__(
        self,
        rslz_store: Any = None,
        world_id: str = "default",
        nodes: Optional[Iterable[Node]] = None,
    ):
        self._store = rslz_store
        self._world_id = world_id
        self._nodes: dict[str, Node] = {}
        if nodes:
            for node in nodes:
                self._nodes[node.node_id] = node

    @property
    def nodes(self) -> dict[str, Node]:
        return dict(self._nodes)

    def add(self, node: Node) -> None:
        self._nodes[node.node_id] = node
        self._persist()

    def remove(self, node_id: str) -> None:
        self._nodes.pop(node_id, None)
        self._persist()

    def get(self, node_id: str) -> Node | None:
        return self._nodes.get(node_id)

    def get_visible(self, camera_pos: tuple, frustum: dict | None) -> list[Node]:
        """Frustum culling + distance LOD. Deterministic node_id order."""
        visible: list[Node] = []
        cam = _xyz(camera_pos)
        for node_id in sorted(self._nodes):
            n = self._nodes[node_id]
            pos = _xyz(n.transform)
            if not _in_frustum(pos, frustum):
                continue
            dist = _dist(cam, pos)
            if dist < LOD_NEAR:
                lod = "visible"
            elif dist < LOD_MID:
                lod = "lod_1"
            else:
                lod = "lod_2"
            visible.append(replace(n, visibility=lod))
        return visible

    def to_dict(self) -> dict[str, dict[str, Any]]:
        return {k: self._nodes[k].to_dict() for k in sorted(self._nodes)}

    @classmethod
    def from_dict(
        cls,
        data: dict[str, Any],
        rslz_store: Any = None,
        world_id: str = "default",
    ) -> "SceneGraph":
        nodes = []
        raw_nodes = data.get("nodes", data)
        if isinstance(raw_nodes, list):
            for item in raw_nodes:
                nodes.append(Node.from_dict(item))
        else:
            for key in sorted(raw_nodes):
                item = raw_nodes[key]
                if "node_id" not in item and "id" not in item:
                    item = dict(item)
                    item["node_id"] = key
                nodes.append(Node.from_dict(item))
        return cls(rslz_store=rslz_store, world_id=world_id, nodes=nodes)

    def _persist(self) -> None:
        if self._store is None:
            return
        payload = {k: asdict(v) for k, v in self._nodes.items()}
        key = f"world:{self._world_id}:scene"
        if hasattr(self._store, "set"):
            self._store.set(key, payload)
        elif isinstance(self._store, dict):
            self._store[key] = payload


def _xyz(transform: tuple) -> tuple[float, float, float]:
    x = float(transform[0]) if len(transform) > 0 else 0.0
    y = float(transform[1]) if len(transform) > 1 else 0.0
    z = float(transform[2]) if len(transform) > 2 else 0.0
    return (x, y, z)


def _dist(a: tuple, b: tuple) -> float:
    ax, ay, az = _xyz(a)
    bx, by, bz = _xyz(b)
    dx, dy, dz = ax - bx, ay - by, az - bz
    return (dx * dx + dy * dy + dz * dz) ** 0.5


def _in_frustum(pos: tuple[float, float, float], frustum: dict | None) -> bool:
    if not frustum:
        return True
    if "min" in frustum and "max" in frustum:
        mn, mx = frustum["min"], frustum["max"]
        for i in range(3):
            if pos[i] < float(mn[i]) or pos[i] > float(mx[i]):
                return False
        return True
    planes = frustum.get("planes")
    if planes:
        x, y, z = pos
        for plane in planes:
            a, b, c, d = plane
            if a * x + b * y + c * z + d < 0:
                return False
        return True
    return True
