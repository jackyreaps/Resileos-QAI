"""Portable .rslz snapshot signing, validation, and account locking."""
from __future__ import annotations

import json
import math

import numpy as np
import pytest

from resileos.security.golden_rotation import account_hash
from resileos.security.rslz_snapshot import (
    SnapshotError,
    SnapshotKeyError,
    build_snapshot,
    default_payload,
    dumps_snapshot,
    import_snapshot,
    signing_secret,
    validate_payload,
)
from resileos.security.state_store import EphemeralStateStore


def _payload(**overrides):
    body = default_payload(4)
    body.update(overrides)
    return body


def test_export_import_round_trip_binds_golden_metadata():
    payload = _payload(vector=[0.1, 0.2, 0.3, 0.4], steps=3)
    snapshot = build_snapshot(payload, account="acct-ada", created_at_ms=1)
    assert snapshot["magic"] == "RSLZ"
    assert snapshot["format"] == "rslz"
    assert snapshot["account_hash"] == account_hash("acct-ada")
    assert len(snapshot["key_id"]) == 64
    assert len(snapshot["prev_checkpoint_hash"]) == 64
    assert snapshot["portable_public"] is False
    imported = import_snapshot(dumps_snapshot(snapshot), account="acct-ada")
    assert imported["payload"]["vector"] == payload["vector"]
    assert imported["payload"]["steps"] == 3
    assert imported["account_hash"] == snapshot["account_hash"]


def test_tampered_signature_is_rejected():
    snapshot = build_snapshot(_payload(), account="acct-ada", created_at_ms=1)
    snapshot["payload"]["steps"] = 99
    with pytest.raises(SnapshotError, match="signature"):
        import_snapshot(snapshot, account="acct-ada")


def test_wrong_account_is_rejected_unless_portable_public():
    locked = build_snapshot(_payload(), account="acct-ada", created_at_ms=1)
    with pytest.raises(SnapshotError, match="account_hash") as denied:
        import_snapshot(locked, account="acct-bob")
    assert denied.value.status == 403

    public = build_snapshot(
        _payload(),
        account="acct-ada",
        portable_public=True,
        created_at_ms=1,
    )
    imported = import_snapshot(public, account="acct-bob")
    assert imported["portable_public"] is True
    assert imported["payload"]["dim"] == 4


def test_nan_inf_and_non_psd_and_dimension_errors_are_rejected():
    with pytest.raises(SnapshotError, match="non-finite"):
        validate_payload(_payload(vector=[0.0, math.nan, 0.0, 0.0]))
    with pytest.raises(SnapshotError, match="non-finite"):
        validate_payload(_payload(vector=[0.0, math.inf, 0.0, 0.0]))

    bad_dim = _payload()
    bad_dim["vector"] = [0.0, 0.0]
    with pytest.raises(SnapshotError, match="does not match dim"):
        validate_payload(bad_dim)

    not_psd = _payload()
    not_psd["covariance"] = [
        [1.0, 0.0, 0.0, 0.0],
        [0.0, 1.0, 0.0, 0.0],
        [0.0, 0.0, 1.0, 0.0],
        [0.0, 0.0, 0.0, -1.0],
    ]
    with pytest.raises(SnapshotError, match="positive semidefinite"):
        validate_payload(not_psd)

    asymmetric = _payload()
    asymmetric["metric"] = np.eye(4).tolist()
    asymmetric["metric"][0][1] = 0.5
    with pytest.raises(SnapshotError, match="symmetric"):
        validate_payload(asymmetric)

    huge = _payload(vector=[1.0e7, 0.0, 0.0, 0.0])
    with pytest.raises(SnapshotError, match="norm bound"):
        validate_payload(huge)


def test_oversize_payload_is_rejected(monkeypatch):
    monkeypatch.setenv("RESILEOS_RSLZ_MAX_BYTES", "128")
    snapshot = {
        "magic": "RSLZ",
        "format": "rslz",
        "version": 1,
        "blob": "x" * 400,
    }
    with pytest.raises(SnapshotError, match="size cap") as oversized:
        import_snapshot(json.dumps(snapshot).encode("utf-8"), account="acct-ada")
    assert oversized.value.status == 413


def test_production_signing_secret_fails_closed(monkeypatch):
    monkeypatch.delenv("RESILEOS_SNAPSHOT_SIGNING_SECRET", raising=False)
    monkeypatch.delenv("RESILEOS_ENV", raising=False)
    monkeypatch.delenv("ENV", raising=False)
    monkeypatch.delenv("APP_ENV", raising=False)
    monkeypatch.delenv("RESILEOS_PRODUCTION", raising=False)
    assert len(signing_secret()) == 32
    snapshot = build_snapshot(_payload(), account="acct-ada", created_at_ms=1)
    assert import_snapshot(snapshot, account="acct-ada")["payload"]["dim"] == 4

    monkeypatch.setenv("RESILEOS_ENV", "production")
    with pytest.raises(SnapshotKeyError):
        signing_secret()
    with pytest.raises(SnapshotKeyError):
        build_snapshot(_payload(), account="acct-ada")

    monkeypatch.setenv("RESILEOS_SNAPSHOT_SIGNING_SECRET", "prod-snapshot-secret")
    signed = build_snapshot(_payload(), account="acct-ada", created_at_ms=1)
    assert import_snapshot(signed, account="acct-ada")["payload"]["dim"] == 4


def test_free_tier_buffer_evicts_on_logout_and_timeout(monkeypatch):
    monkeypatch.setenv("RESILEOS_FREE_STATE_TTL_S", "5")
    clock = {"now": 100.0}
    store = EphemeralStateStore(clock=lambda: clock["now"])
    acct = account_hash("free-user")
    store.put_payload(acct, _payload(steps=7), tier="FREE", plan="free")
    assert store.peek(acct)["payload"]["steps"] == 7

    clock["now"] = 106.0
    assert store.peek(acct) is None

    store.put_payload(acct, _payload(steps=2), tier="FREE", plan="free")
    assert store.logout(acct, tier="FREE", plan="free") is True
    assert store.contains(acct) is False
    assert store.peek(acct) is None
