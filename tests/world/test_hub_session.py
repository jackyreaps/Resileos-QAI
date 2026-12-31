"""Hub session capacity, concurrency, and a hub chain separate from Souls."""
from __future__ import annotations

import threading

import pytest

from resileos.agents.contracts import TIER_LIMITS
from resileos.world.hub_session import HubSession
from resileos.world.scene_graph import SceneGraph


@pytest.mark.parametrize(
    "tier,limit",
    [
        ("VISITOR", 1),
        ("COMPANION", 3),
        ("SPECIALIST", 10),
        ("ARCHITECT", 50),
    ],
)
def test_capacity_matches_tier_limits(tier, limit):
    assert TIER_LIMITS[tier]["max_souls"] == limit
    session = HubSession("hub-cap", tier=tier)
    assert session.max_souls == limit
    admitted = [session.enter(f"soul-{i}") for i in range(limit)]
    assert admitted == [True] * limit
    assert session.enter("soul-overflow") is False
    assert session.occupancy() == limit
    assert session.leave("soul-0") is True
    assert session.enter("soul-overflow") is True
    assert session.occupancy() == limit


def test_enter_is_idempotent_and_leave_releases_slot():
    session = HubSession("hub-one", tier="VISITOR")
    assert session.enter("ada") is True
    assert session.enter("ada") is True
    assert session.occupancy() == 1
    assert session.enter("grace") is False
    assert session.leave("ada") is True
    assert session.enter("grace") is True


def test_concurrent_enter_leave_respects_capacity():
    session = HubSession("hub-race", tier="COMPANION")
    results: list[bool] = []
    lock = threading.Lock()

    def _enter(soul_id: str) -> None:
        ok = session.enter(soul_id)
        with lock:
            results.append(ok)

    threads = [threading.Thread(target=_enter, args=(f"s{i}",)) for i in range(12)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    assert results.count(True) == 3
    assert session.occupancy() == 3

    leavers = list(session.souls)
    threads = [threading.Thread(target=session.leave, args=(soul_id,)) for soul_id in leavers]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    assert session.occupancy() == 0


def test_hub_checkpoint_chain_is_separate_from_soul_chains():
    soul_chains = {
        "ada": [{"action": "genesis", "hash": "soul-genesis", "prev_hash": ""}],
    }
    scene = SceneGraph(world_id="hub-chain")
    session = HubSession("hub-chain", tier="COMPANION", scene=scene, soul_chains=soul_chains)
    genesis = session.hub_checkpoint_hash()
    assert session.enter("ada") is True
    session.update_guild("motd", "hello")
    session.update_soul("ada", {"mood": "ready"})
    hub_chain = session.hub_chain()
    assert hub_chain[0]["hash"] == genesis
    assert len(hub_chain) >= 4
    assert all(entry.get("scope") == "hub" for entry in hub_chain)
    assert session.soul_chain("ada") == soul_chains["ada"]
    assert session.soul_chain("ada")[-1]["hash"] != session.hub_checkpoint_hash()
    assert session.guild["motd"] == "hello"
    assert session.scene is scene
