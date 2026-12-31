"""Internal world builder. Scene graph, generation, collision, path, light, diff.

Never calls learn. Never writes the scar matrix. Evidence and geometry only.
"""

from resileos.world.collision import check_collision, resolve
from resileos.world.diff import apply_diff, diff
from resileos.world.hub_session import HubSession
from resileos.world.lighting import bake_lighting
from resileos.world.navmesh import find_path
from resileos.world.procedural import generate_terrain
from resileos.world.scene_graph import Node, SceneGraph

__all__ = [
    "HubSession",
    "Node",
    "SceneGraph",
    "apply_diff",
    "bake_lighting",
    "check_collision",
    "diff",
    "find_path",
    "generate_terrain",
    "resolve",
]
