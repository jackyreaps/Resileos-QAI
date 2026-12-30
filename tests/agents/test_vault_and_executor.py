"""Credential vault isolation and policy-gated executor."""
from __future__ import annotations

import os
import stat

from resileos.agents.credential_vault import AgentVault, derive_vault_key
from resileos.agents.schemas import research_fact_audit_blueprint, studio_director_blueprint
from resileos.agents.soul_store import SoulStore
from resileos.agents.task_executor import PolicyGatedTaskExecutor, TaskExecutor


def test_vault_isolation_and_metadata_only_export(tmp_path):
    path_a = tmp_path / "a.vault"
    vault_a = AgentVault("user-key", "agent-a", path=path_a)
    vault_b = AgentVault("user-key", "agent-b", path=tmp_path / "b.vault")
    vault_a.set("obol:monid_api_key", "secret-a")
    vault_b.set("obol:monid_api_key", "secret-b")
    assert vault_a.get("obol:monid_api_key") == b"secret-a"
    try:
        AgentVault("user-key", "agent-b")._key = vault_a._key  # type: ignore[misc]
    except Exception:
        pass
    stolen = AgentVault("user-key", "agent-b")
    stolen._slots = dict(vault_a._slots)
    try:
        stolen.get("obol:monid_api_key")
        raise AssertionError("foreign agent_id must not decrypt")
    except Exception:
        pass
    meta = vault_a.export_metadata()
    assert meta[0]["name"] == "obol:monid_api_key"
    assert "created_at" in meta[0] and "updated_at" in meta[0]
    assert "secret-a" not in str(meta)
    assert "ciphertext" not in str(meta)
    mode = stat.S_IMODE(os.stat(path_a).st_mode)
    assert mode == 0o600
    reloaded = AgentVault("user-key", "agent-a", path=path_a)
    assert reloaded.get("obol:monid_api_key") == b"secret-a"
    vault_a.revoke("obol:monid_api_key")
    assert vault_a.export_metadata() == []
    assert derive_vault_key("user-key", "agent-a") != derive_vault_key("user-key", "agent-b")


def test_policy_gated_executor_approve_decline_and_chain():
    store = SoulStore()
    store.signing_key = b"charter-signing-key-for-tests!!"
    research = store._sign(research_fact_audit_blueprint("research"))
    studio = store._sign(studio_director_blueprint("studio"))
    inner = TaskExecutor(signing_key=store.signing_key, ferry=store.ferry)
    executor = PolicyGatedTaskExecutor(inner)
    ready = executor.evaluate_step_gate(research, {"action": "read", "domain": "api.monid.ai"})
    assert ready["status"] == "READY"
    blocked = executor.evaluate_step_gate(research, {"action": "export_asset"})
    assert blocked["status"] == "BLOCKED"
    paused = executor.run_step(studio, {"action": "deploy_scene"})
    assert paused["status"] == "AWAITING_APPROVAL"
    declined = executor.decline(paused["task_id"])
    assert declined["status"] == "DECLINED"
    paused = executor.run_step(studio, {"action": "export_asset"})
    done = executor.approve(paused["task_id"])
    assert done["status"] == "COMPLETED"
    assert executor.chain.verify() is True
    assert executor.hades.lessons("studio")
    executor.chain.entries[0]["hash"] = "0" * 64
    assert executor.chain.verify() is False
