"""Packet 5 social consensus: 17 spec tests plus clarifications 3, 4, and 6."""
from __future__ import annotations

import ast
import hashlib
import time
from pathlib import Path

import pytest

from resileos.agents.contracts import (
    MONIKER_ALIAS_PATTERN,
    SOCIAL_CONSENSUS_PARAMS,
    SOCIAL_INVARIANT_NAMES,
    SOCIAL_INVARIANTS,
)
from resileos.agents.contributor_standing import (
    ContributorStanding,
    set_contributor_standing,
)
from resileos.agents.load_shedder import LoadShedder, set_load_shedder
from resileos.agents.moniker import MonikerRegistry, canonical_alias, moniker_id_for, set_moniker_registry
from resileos.agents.remix_chain import RemixChain, RemixError, set_remix_chain
from resileos.agents.soul_store import master_key
from resileos.agents.styx_ferry import StyxFerryBoundary
from resileos.storage.rslz_gate import TitanosKvStore, set_gate_store
from resileos.storage.rslz_store import RslzStore, default_store, set_store
from resileos.world.consensus import (
    ConsensusStore,
    InvariantLocked,
    apply_approved_parameter,
    default_consensus_store,
    observe_patterns,
    set_consensus_store,
    suggest_parameter_change,
)
from resileos.world.hub_dream import HubDream, set_hub_dream
from resileos.world.legion import LegionRegistry, set_legion_registry

ROOT = Path(__file__).resolve().parents[2]
SRC = ROOT / "src" / "resileos"
NOW = 1_800_000_000.0


@pytest.fixture(autouse=True)
def _fresh_social():
    set_gate_store(TitanosKvStore())
    set_store(RslzStore())
    standing = ContributorStanding()
    set_contributor_standing(standing)
    registry = MonikerRegistry()
    set_moniker_registry(registry)
    chain = RemixChain(ferry=StyxFerryBoundary(master_key()))
    set_remix_chain(chain)
    store = ConsensusStore()
    set_consensus_store(store)
    dream = HubDream(ferry=StyxFerryBoundary(master_key()))
    set_hub_dream(dream)
    set_legion_registry(LegionRegistry())
    set_load_shedder(LoadShedder())
    yield
    set_gate_store(TitanosKvStore())
    set_store(None)
    default_store().reset()
    set_contributor_standing(None)
    set_moniker_registry(None)
    set_remix_chain(None)
    set_consensus_store(None)
    set_hub_dream(None)
    set_legion_registry(None)
    set_load_shedder(None)


def _moniker(hub: str, soul: str, alias: str, **kwargs):
    from resileos.agents.moniker import default_moniker_registry

    payload = {
        "hub_id": hub,
        "soul_id": soul,
        "alias": alias,
        "display_alias": kwargs.pop("display_alias", alias),
        "soul_ref": kwargs.pop("soul_ref", f"anchor:{soul}"),
        "share_individual": kwargs.pop("share_individual", "alias"),
        "share_group": kwargs.pop("share_group", "contribute"),
    }
    payload.update(kwargs)
    return default_moniker_registry().upsert(**payload)


def _recipe(hub: str, soul: str, owner: str, value: str, conf: float = 0.82, age_days: float = 0.0, param: str = "lighting"):
    from resileos.world.hub_dream import default_hub_dream

    return default_hub_dream().record_recipe(
        hub,
        soul,
        param=param,
        value=value,
        confidence=conf,
        converged_at=NOW - age_days * 86400.0,
        owner_id=owner,
    )


def test_moniker_per_hub_independent():
    a = _moniker("hub_a", "soul1", "ash", display_alias="Ash")
    b = _moniker("hub_b", "soul1", "river", display_alias="River")
    assert a.alias != b.alias
    assert a.moniker_id == moniker_id_for("soul1", "ash")
    assert b.moniker_id == moniker_id_for("soul1", "river")
    assert a.display_alias == "Ash"
    assert canonical_alias("Ash") == "ash"
    assert canonical_alias("studio_director") == "studio-director"
    hyphen = _moniker("hub_a", "soul2", "ash-one", display_alias="Ash-One")
    assert hyphen.alias == "ash-one"
    assert hyphen.display_alias == "Ash-One"
    folded = _moniker("hub_b", "soul2", "studio_director", display_alias="Studio_Director")
    assert folded.alias == "studio-director"
    assert folded.display_alias == "Studio_Director"
    assert folded.alias != folded.display_alias
    assert MONIKER_ALIAS_PATTERN == r"^[a-z0-9-]{2,32}$"


def test_share_individual_anonymous():
    from resileos.agents.remix_chain import default_remix_chain

    moniker = _moniker("hub1", "soul1", "ash", share_individual="anonymous")
    default_remix_chain().seed_root("look1", {"lighting": "day"}, author_soul_id="soul1")
    post = default_remix_chain().create_post(
        hub_id="hub1",
        moniker=moniker,
        asset_type="vis",
        asset_ref="look1",
        diff={"l": "a"},
        caption="rim",
        timestamp=NOW,
    )
    assert post["moniker"] == moniker.moniker_id
    assert post["appearance"]["as"] == "anon"
    assert "alias" not in post["appearance"]
    blob = str({k: v for k, v in post.items() if k != "appearance"})
    assert "soul1" not in blob
    assert "credential" not in blob


def test_share_group_private():
    from resileos.world.hub_dream import default_hub_dream

    _moniker("hub1", "soul1", "ash", share_group="private")
    _moniker("hub1", "soul2", "bea", share_group="contribute")
    _recipe("hub1", "soul1", "owner1", "amber", 0.9)
    _recipe("hub1", "soul2", "owner2", "amber", 0.9)
    report = default_hub_dream().run("hub1", now=NOW)
    assert report["consensus"]["promoted"] == []


def test_share_group_contribute():
    from resileos.world.hub_dream import default_hub_dream

    _moniker("hub1", "soul1", "ash", share_group="contribute")
    _moniker("hub1", "soul2", "bea", share_group="contribute")
    default_hub_dream().record_hades_lesson("soul1", {"skill_id": "secret_plan", "note": "keep"})
    _recipe("hub1", "soul1", "owner1", "amber", 0.9)
    _recipe("hub1", "soul2", "owner2", "amber", 0.9)
    report = default_hub_dream().run("hub1", now=NOW)
    assert report["consensus"]["promoted"]
    assert report["hades_evidence"] == []
    assert "secret_plan" not in str(report["consensus"])


def test_share_group_open_hades_is_evidence_only():
    from resileos.storage.rslz_store import default_store
    from resileos.world.hub_dream import default_hub_dream

    _moniker("hub1", "soul1", "ash", share_group="open")
    _moniker("hub1", "soul2", "bea", share_group="open")
    default_hub_dream().record_hades_lesson(
        "soul1",
        {"skill_id": "rim_note", "api_key": "sk-secretvalue", "verified_steps": ["keep"]},
    )
    _recipe("hub1", "soul1", "owner1", "amber", 0.9)
    _recipe("hub1", "soul2", "owner2", "amber", 0.9)
    report = default_hub_dream().run("hub1", now=NOW)
    assert report["hades_evidence"]
    assert all(row.get("evidence_only") is True for row in report["hades_evidence"])
    assert all(row.get("learned_structural") is False for row in report["hades_evidence"])
    assert "sk-secretvalue" not in str(report)
    assert default_store().list_soul_skills("soul2") == []
    assert report["learned_structural_written"] is False


def test_cross_pollination_requires_2_souls():
    from resileos.world.hub_dream import default_hub_dream

    _moniker("hub1", "soul1", "ash")
    _recipe("hub1", "soul1", "owner1", "amber", 0.9)
    report = default_hub_dream().run("hub1", now=NOW)
    assert report["consensus"]["promoted"] == []


def test_cross_pollination_confidence_gate():
    from resileos.world.hub_dream import default_hub_dream

    _moniker("hub1", "soul1", "ash")
    _moniker("hub1", "soul2", "bea")
    _recipe("hub1", "soul1", "owner1", "amber", 0.74)
    _recipe("hub1", "soul2", "owner2", "amber", 0.74)
    report = default_hub_dream().run("hub1", now=NOW)
    assert report["consensus"]["promoted"] == []


def test_legion_threshold_5_hubs():
    from resileos.world.legion import default_legion_registry

    legion = default_legion_registry()
    patterns = []
    for index in range(4):
        hub = f"hub{index}"
        legion.join("cinema", hub)
        patterns.append(
            {
                "hub_id": hub,
                "param": "lighting",
                "value": "amber",
                "confidence": 0.86,
                "converged_at": NOW,
            }
        )
    result = legion.observe_legion("cinema", patterns, now=NOW)
    assert result["promoted"] == []
    legion.join("cinema", "hub4")
    patterns.append(
        {
            "hub_id": "hub4",
            "param": "lighting",
            "value": "amber",
            "confidence": 0.86,
            "converged_at": NOW,
        }
    )
    promoted = legion.observe_legion("cinema", patterns, now=NOW)
    assert promoted["promoted"]
    assert promoted["promoted"][0]["value"] == "amber"


def test_global_threshold_3_legions():
    from resileos.world.legion import default_legion_registry

    legion = default_legion_registry()
    two = [
        {"legion": "cinema", "param": "lighting", "value": "amber", "confidence": 0.93, "converged_at": NOW},
        {"legion": "code", "param": "lighting", "value": "amber", "confidence": 0.93, "converged_at": NOW},
    ]
    assert legion.observe_global(two, now=NOW)["promoted"] == []
    three = two + [
        {"legion": "world", "param": "lighting", "value": "amber", "confidence": 0.93, "converged_at": NOW}
    ]
    result = legion.observe_global(three, now=NOW)
    assert result["promoted"]
    assert result["promoted"][0]["scope"] == "global"


def test_consensus_non_authoritative():
    store = default_consensus_store()
    assert store.resolve_value("cool_blue", "amber") == "cool_blue"
    assert store.resolve_value(None, "amber") == "amber"


def test_consensus_reversible():
    from resileos.world.hub_dream import default_hub_dream

    _moniker("hub1", "soul1", "ash")
    _moniker("hub1", "soul2", "bea")
    _recipe("hub1", "soul1", "owner1", "amber", 0.9)
    _recipe("hub1", "soul2", "owner2", "amber", 0.9)
    report = default_hub_dream().run("hub1", now=NOW)
    pattern_id = report["consensus"]["promoted"][0]["pattern_id"]
    reverted = default_consensus_store().revert_pattern("hub1", pattern_id)
    assert reverted["status"] == "reverted"
    live = default_consensus_store().get_pattern("hub1", pattern_id)
    assert live["status"] == "reverted"
    promoted = default_consensus_store().list_patterns("hub1", status="promoted")
    assert promoted == []


def test_consensus_decay():
    from resileos.world.hub_dream import default_hub_dream

    _moniker("hub1", "soul1", "ash")
    _moniker("hub1", "soul2", "bea")
    _recipe("hub1", "soul1", "owner1", "amber", 0.9)
    _recipe("hub1", "soul2", "owner2", "amber", 0.9)
    first = default_hub_dream().run("hub1", now=NOW)
    pattern_id = first["consensus"]["promoted"][0]["pattern_id"]
    dream = default_hub_dream()
    dream._recipes[("hub1", "soul2")] = []
    _recipe("hub1", "soul2", "owner2", "blue", 0.9)
    second = dream.run("hub1", now=NOW)
    stored = default_consensus_store().get_pattern("hub1", pattern_id)
    assert stored is not None
    assert stored["status"] == "candidate"
    assert stored["status"] != "reverted"
    assert second["consensus"]["promoted"] == [] or all(
        row["pattern_id"] != pattern_id for row in second["consensus"]["promoted"]
    )


def test_contention_no_majority():
    observations = []
    for index, value in enumerate(["amber", "amber", "amber", "amber", "blue", "blue", "blue", "blue"]):
        observations.append(
            {
                "soul_id": f"soul{index}",
                "param": "lighting",
                "value": value,
                "confidence": 0.9,
                "converged_at": NOW,
            }
        )
        from resileos.agents.contributor_standing import default_contributor_standing

        default_contributor_standing().bind_soul(f"soul{index}", f"owner{index}")
    result = observe_patterns(
        observations,
        scope="hub",
        scope_id="hub1",
        eligible_count=8,
        now=NOW,
    )
    assert result["promoted"] == []
    assert result["contested"]
    assert result["agent_eye"] == "yellow"


def test_remix_lineage_reconstructable():
    from resileos.agents.remix_chain import default_remix_chain

    chain = default_remix_chain()
    a = _moniker("hub1", "soul1", "ash")
    b = _moniker("hub1", "soul2", "bea")
    chain.seed_root("look1", {"lighting": "day", "tone": "warm"}, author_soul_id="soul1")
    post_a = chain.create_post(
        hub_id="hub1",
        moniker=a,
        asset_type="vis",
        asset_ref="look1",
        diff={"lighting": "rim"},
        caption="a",
        timestamp=NOW,
        original_author="soul1",
    )
    post_b = chain.create_post(
        hub_id="hub1",
        moniker=b,
        asset_type="vis",
        asset_ref="look1",
        diff={"tone": "cool"},
        caption="b",
        forked_from=post_a["post_id"],
        timestamp=NOW + 1,
    )
    rebuilt = chain.reconstruct("hub1", post_b["post_id"])
    assert rebuilt["asset"]["lighting"] == "rim"
    assert rebuilt["asset"]["tone"] == "cool"
    assert rebuilt["lineage"] == [post_a["post_id"], post_b["post_id"]]


def test_remix_styx_safe():
    from resileos.agents.remix_chain import default_remix_chain

    chain = default_remix_chain()
    moniker = _moniker("hub1", "soul1", "ash")
    chain.seed_root("look1", {"lighting": "day"}, author_soul_id="soul1")
    post = chain.create_post(
        hub_id="hub1",
        moniker=moniker,
        asset_type="vis",
        asset_ref="look1",
        diff={"lighting": "rim"},
        caption="ok",
        timestamp=NOW,
    )
    blob = str(post).lower()
    assert "api_key" not in blob
    assert "password" not in blob
    assert ".mp4" not in blob
    with pytest.raises(RemixError):
        chain.create_post(
            hub_id="hub1",
            moniker=moniker,
            asset_type="vis",
            asset_ref="clip.mp4",
            diff={"lighting": "rim"},
            caption="no",
            timestamp=NOW,
        )


def test_merit_on_remix():
    from resileos.agents.remix_chain import default_remix_chain

    chain = default_remix_chain()
    a = _moniker("hub1", "soul1", "ash")
    b = _moniker("hub1", "soul2", "bea")
    chain.seed_root("look1", {"lighting": "day"}, author_soul_id="soul1")
    post_a = chain.create_post(
        hub_id="hub1",
        moniker=a,
        asset_type="vis",
        asset_ref="look1",
        diff={"l": "r"},
        caption="a",
        timestamp=NOW,
        original_author="soul1",
    )
    chain.create_post(
        hub_id="hub1",
        moniker=b,
        asset_type="vis",
        asset_ref="look1",
        diff={"l": "c"},
        caption="b",
        forked_from=post_a["post_id"],
        timestamp=NOW + 1,
    )
    assert chain.metrics_for("soul1")["fork_remix_count"] == 1


def test_legion_threshold_tighter_than_hub():
    assert float(SOCIAL_CONSENSUS_PARAMS["legion_confidence"]) > float(SOCIAL_CONSENSUS_PARAMS["hub_confidence"])
    assert float(SOCIAL_CONSENSUS_PARAMS["global_confidence"]) > float(SOCIAL_CONSENSUS_PARAMS["legion_confidence"])
    assert int(SOCIAL_CONSENSUS_PARAMS["legion_n"]) > int(SOCIAL_CONSENSUS_PARAMS["hub_n"])


def test_stale_pattern_decays():
    from resileos.world.hub_dream import default_hub_dream

    _moniker("hub1", "soul1", "ash")
    _moniker("hub1", "soul2", "bea")
    _recipe("hub1", "soul1", "owner1", "amber", 0.9, age_days=31)
    _recipe("hub1", "soul2", "owner2", "amber", 0.9, age_days=31)
    report = default_hub_dream().run("hub1", now=NOW)
    assert report["consensus"]["promoted"] == []


def test_contention_plurality_and_share_floor():
    from resileos.agents.contributor_standing import default_contributor_standing

    standing = default_contributor_standing()
    observations = []
    # 5 amber vs 3 blue: amber has plurality, N, confidence, and >=30% of 8.
    values = ["amber"] * 5 + ["blue"] * 3
    for index, value in enumerate(values):
        standing.bind_soul(f"soul{index}", f"owner{index}")
        observations.append(
            {
                "soul_id": f"soul{index}",
                "param": "lighting",
                "value": value,
                "confidence": 0.88,
                "converged_at": NOW,
            }
        )
    result = observe_patterns(observations, scope="hub", scope_id="hub1", eligible_count=8, now=NOW)
    assert len(result["promoted"]) == 1
    assert result["promoted"][0]["value"] == "amber"
    # 2 of 8 is 25% < 30%, even with N=2.
    sparse = observations[:2]
    low = observe_patterns(sparse, scope="hub", scope_id="hub1", eligible_count=8, now=NOW)
    assert low["promoted"] == []


def test_creator_dedup_blocks_sybil_souls():
    from resileos.agents.contributor_standing import default_contributor_standing
    from resileos.world.hub_dream import default_hub_dream

    standing = default_contributor_standing()
    _moniker("hub1", "soul_a", "ash")
    _moniker("hub1", "soul_b", "bea")
    standing.bind_soul("soul_a", "same_owner")
    standing.bind_soul("soul_b", "same_owner")
    _recipe("hub1", "soul_a", "same_owner", "amber", 0.9)
    _recipe("hub1", "soul_b", "same_owner", "amber", 0.9)
    report = default_hub_dream().run("hub1", now=NOW)
    assert report["consensus"]["promoted"] == []


def test_suspended_and_zero_multiplier_do_not_count():
    from resileos.agents.contributor_standing import default_contributor_standing
    from resileos.world.hub_dream import default_hub_dream

    standing = default_contributor_standing()
    _moniker("hub1", "soul1", "ash")
    _moniker("hub1", "soul2", "bea")
    _moniker("hub1", "soul3", "cy")
    standing.bind_soul("soul1", "owner1")
    standing.bind_soul("soul2", "owner2")
    standing.bind_soul("soul3", "owner3")
    standing.set_status("owner2", "suspended")
    standing.set_multiplier("owner3", 0.0)
    _recipe("hub1", "soul1", "owner1", "amber", 0.9)
    _recipe("hub1", "soul2", "owner2", "amber", 0.9)
    _recipe("hub1", "soul3", "owner3", "amber", 0.9)
    report = default_hub_dream().run("hub1", now=NOW)
    assert report["consensus"]["promoted"] == []


def test_dream_cannot_mutate_invariants():
    before = dict(SOCIAL_INVARIANTS)
    for name in SOCIAL_INVARIANT_NAMES:
        with pytest.raises(InvariantLocked):
            suggest_parameter_change(name, 0, reason="nope")
        with pytest.raises(InvariantLocked):
            apply_approved_parameter(name, 0, human_approved=True, live=dict(SOCIAL_CONSENSUS_PARAMS))
    with pytest.raises(TypeError):
        SOCIAL_INVARIANTS["subset_check"] = False  # type: ignore[index]
    assert dict(SOCIAL_INVARIANTS) == before
    suggestion = suggest_parameter_change("hub_n", 3, reason="More creators joined.")
    assert suggestion["applied"] is False
    assert suggestion["needs_human"] is True
    with pytest.raises(PermissionError):
        default_consensus_store().approve_suggestion("hub_n", 3, human_approved=False)

    banned = ("SOCIAL_INVARIANTS", "subset_check", "creator_dedup", "no_auto_resume")
    for rel in (
        "world/consensus.py",
        "world/hub_dream.py",
        "world/legion.py",
        "agents/moniker.py",
        "agents/remix_chain.py",
    ):
        source = (SRC / rel).read_text(encoding="utf-8")
        tree = ast.parse(source)
        for node in ast.walk(tree):
            if isinstance(node, ast.Assign):
                for target in node.targets:
                    if isinstance(target, ast.Name) and target.id in banned:
                        raise AssertionError(f"{rel} assigns invariant {target.id}")
                    if isinstance(target, ast.Subscript) and isinstance(target.value, ast.Name):
                        if target.value.id == "SOCIAL_INVARIANTS":
                            raise AssertionError(f"{rel} mutates SOCIAL_INVARIANTS")
            if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute):
                if node.func.attr == "learn":
                    raise AssertionError(f"{rel} calls learn")
    digest = hashlib.sha3_256(b"ok").hexdigest()
    assert len(digest) == 64
    assert SOCIAL_INVARIANTS["ed25519_verify"] is True
    assert SOCIAL_INVARIANTS["residual_hash_verify"] is True
    assert SOCIAL_INVARIANTS["append_only_chain"] is True
    assert SOCIAL_INVARIANTS["rslz_gate_boundary_table"] is True
