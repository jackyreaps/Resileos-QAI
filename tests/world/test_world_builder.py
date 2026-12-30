"""Internal world builder: determinism, collision, A*, lighting, diff."""
from __future__ import annotations

from resileos.world.collision import check_collision, resolve
from resileos.world.diff import apply_diff, diff
from resileos.world.lighting import bake_lighting
from resileos.world.navmesh import find_path
from resileos.world.procedural import generate_terrain
from resileos.world.scene_graph import Node, SceneGraph


def _node(node_id, x, y, z, scale=1.0, collider="box"):
    return Node(
        node_id=node_id,
        parent=None,
        transform=(x, y, z, 0.0, 0.0, 0.0, scale, scale, scale),
        mesh_ref="",
        visibility="visible",
        collider=collider,
    )


def test_terrain_is_deterministic():
    a = generate_terrain(7, 16, 8)
    b = generate_terrain(7, 16, 8)
    assert a == b
    assert len(a["positions"]) == 9 * 9
    assert len(a["normals"]) == 9 * 9
    assert len(a["indices"]) == 8 * 8 * 6
    c = generate_terrain(8, 16, 8)
    assert a["positions"] != c["positions"]


def test_scene_lod_and_frustum():
    scene = SceneGraph()
    scene.add(_node("near", 0, 0, 0))
    scene.add(_node("mid", 0, 0, 60))
    scene.add(_node("far", 0, 0, 150))
    scene.add(_node("off", 500, 0, 0))
    visible = scene.get_visible(
        (0, 0, 0),
        {"min": (-10, -10, -10), "max": (10, 10, 200)},
    )
    by_id = {n.node_id: n.visibility for n in visible}
    assert by_id["near"] == "visible"
    assert by_id["mid"] == "lod_1"
    assert by_id["far"] == "lod_2"
    assert "off" not in by_id


def test_scene_store_persist():
    store: dict = {}
    scene = SceneGraph(store, "w1")
    scene.add(_node("a", 1, 2, 3))
    assert "world:w1:scene" in store
    assert "a" in store["world:w1:scene"]


def test_collider_none_never_hits():
    a = _node("a", 0, 0, 0, collider="none")
    b = _node("b", 0, 0, 0, collider="box")
    assert check_collision(a, b) is False


def test_scale_changes_aabb():
    small_a = _node("a", 0, 0, 0, scale=1.0)
    small_b = _node("b", 1.5, 0, 0, scale=1.0)
    assert check_collision(small_a, small_b) is False
    big_a = _node("a", 0, 0, 0, scale=2.0)
    big_b = _node("b", 1.5, 0, 0, scale=2.0)
    assert check_collision(big_a, big_b) is True


def test_resolve_returns_new_nodes_and_separates():
    a = _node("a", 0, 0, 0)
    b = _node("b", 0.1, 0, 0)
    assert check_collision(a, b) is True
    out = resolve([a, b], iterations=4)
    assert out[0] is not a and out[1] is not b
    assert a.transform[0] == 0  # original frozen node unchanged
    assert check_collision(out[0], out[1]) is False


def test_astar_finds_deterministic_path():
    grid = [[True for _ in range(5)] for _ in range(5)]
    grid[2][1] = False
    grid[2][2] = False
    grid[2][3] = False
    p1 = find_path((0, 0), (4, 0), grid)
    p2 = find_path((0, 0), (4, 0), grid)
    assert p1 == p2
    assert p1[0] == (0, 0)
    assert p1[-1] == (4, 0)
    for x, z in p1:
        assert grid[x][z] is True


def test_astar_3d_preserves_y_and_blocks_oob():
    grid = [[True, True], [True, True]]
    path = find_path((0, 9, 0), (1, 9, 1), grid)
    assert path[0] == (0, 9, 0)
    assert path[-1] == (1, 9, 1)
    assert find_path((-1, 0), (0, 0), grid) == []
    blocked = [[False, True], [True, True]]
    assert find_path((0, 0), (1, 1), blocked) == []


def test_lighting_inverse_square_and_repeat():
    scene = SceneGraph(nodes=[_node("n", 0, 0, 0), _node("f", 10, 0, 0)])
    lights = [{"position": (0, 0, 0), "color": (1, 1, 1), "intensity": 1.0}]
    a = bake_lighting(scene, lights)
    b = bake_lighting(scene, lights)
    assert a == b
    assert a["n"][0] > a["f"][0]


def test_diff_apply_round_trip_does_not_mutate_base():
    scene_a = {
        "keep": {"transform": [0, 0, 0], "mesh_ref": "a"},
        "move": {"transform": [1, 0, 0], "mesh_ref": "m"},
        "gone": {"transform": [2, 0, 0], "mesh_ref": "g"},
    }
    scene_b = {
        "keep": {"transform": [0, 0, 0], "mesh_ref": "a"},
        "move": {"transform": [9, 0, 0], "mesh_ref": "m"},
        "new": {"transform": [3, 0, 0], "mesh_ref": "n"},
    }
    delta = diff(scene_a, scene_b)
    assert isinstance(delta["added"], dict)
    assert "new" in delta["added"]
    snapshot = {
        "keep": {"transform": [0, 0, 0], "mesh_ref": "a"},
        "move": {"transform": [1, 0, 0], "mesh_ref": "m"},
        "gone": {"transform": [2, 0, 0], "mesh_ref": "g"},
    }
    rebuilt = apply_diff(scene_a, delta)
    assert rebuilt == scene_b
    assert scene_a == snapshot
