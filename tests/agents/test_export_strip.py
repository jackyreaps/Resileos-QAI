"""`.rslz` export refuses secrets and never writes on SecurityViolation."""
from __future__ import annotations

import json

import pytest

from resileos.agents.credential_vault import AgentVault
from resileos.agents.rslz_exporter import SecurityViolation, export, strip_for_rslz_export
from resileos.agents.styx_ferry import FORBIDDEN_EXPORT_KEYS, StyxFerryBoundary


def test_forbidden_export_keys_has_eight_patterns():
    assert len(FORBIDDEN_EXPORT_KEYS) == 8


def test_export_strips_and_byte_scans(tmp_path):
    ferry = StyxFerryBoundary(b"styx-master-key-for-tests-32b!!")
    payload = {
        "soul_id": "s1",
        "api_key": "should-go",
        "password": "nope",
        "cookie": "sid",
        "authorization": "Bearer abc",
        "private_key": "zzz",
        "token": "t",
        "secret": "s",
        "ciphertext": "deadbeef",
        "name": "Analyst",
    }
    cleaned = ferry.scrub_export(payload)
    assert cleaned == {"soul_id": "s1", "name": "Analyst"}
    stripped = strip_for_rslz_export({"soul_id": "s1", "token": "abc", "role": "analyst"})
    assert "token" not in stripped
    dest = tmp_path / "soul.rslz"
    written = export({"soul_id": "s1", "name": "Analyst"}, path=dest, ferry=ferry)
    assert dest.exists()
    assert json.loads(dest.read_text())["soul_id"] == "s1"
    assert written["name"] == "Analyst"


def test_assert_no_secrets_raises_without_writing(tmp_path):
    dest = tmp_path / "leak.rslz"
    vault = AgentVault("user-key", "agent-a")
    vault.set("obol:monid_api_key", "live-secret")
    leak = {
        "soul_id": "s1",
        "ciphertext": vault.ciphertext_map()["obol:monid_api_key"].hex(),
        "api_key": "sk-live-secret99",
    }
    with pytest.raises((SecurityViolation, Exception)):
        export(leak, path=dest, vault=vault)
    assert not dest.exists()
