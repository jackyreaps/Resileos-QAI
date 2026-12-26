"""HTTP export/import, Free-tier eviction, metering, and 429 receipts."""
from __future__ import annotations

import hashlib
import hmac
import json
import math
import time

import pytest

from resileos.security.golden_rotation import account_hash
from resileos.security.rslz_snapshot import build_snapshot, default_payload
from resileos.security.state_store import default_store
from resileos.telemetry.metering import default_meter

SECRET = "proxy-secret-value"
ADA = hashlib.sha256(b"account:ada@example.com").hexdigest()
BOB = hashlib.sha256(b"account:bob@example.com").hexdigest()


@pytest.fixture(autouse=True)
def _reset_state():
    default_store().reset()
    default_meter().reset()
    yield
    default_store().reset()
    default_meter().reset()


def _bypass(monkeypatch):
    import app as app_module

    monkeypatch.setattr(app_module, "_AUTH_BYPASS", True)
    monkeypatch.setenv("RESILEOS_AUTH_BYPASS", "1")
    monkeypatch.delenv("RESILEOS_ENV", raising=False)
    monkeypatch.delenv("RESILEOS_SNAPSHOT_SIGNING_SECRET", raising=False)


def _account_headers(account_id: str, tier: str = "FREE") -> dict[str, str]:
    ts = str(int(time.time()))
    proof = hmac.new(
        SECRET.encode(),
        f"account\n{account_id}\n{ts}\n".encode(),
        hashlib.sha256,
    ).hexdigest()
    return {
        "X-Resileos-Account": account_id,
        "X-Resileos-Account-Ts": ts,
        "X-Resileos-Account-Legacy": "",
        "X-Resileos-Account-Proof": proof,
        "X-Resileos-Tier": tier,
        "Content-Type": "application/json",
    }


def _headers(account: str, tier: str = "FREE") -> dict[str, str]:
    return {
        "X-Resileos-Account": account,
        "X-Resileos-Tier": tier,
        "X-Resileos-Plan": "free" if tier == "FREE" else tier.lower(),
        "Content-Type": "application/json",
    }


def test_state_export_import_round_trip(client, monkeypatch):
    _bypass(monkeypatch)
    headers = _headers("acct-ada")
    seeded = default_payload()
    seeded["vector"] = [0.5, 0.0, 0.0, 0.0]
    seeded["steps"] = 4
    put = client.post("/v1/state/seed", json={"payload": seeded}, headers=headers)
    assert put.status_code == 200, put.text

    exported = client.get("/v1/state/export", headers=headers)
    assert exported.status_code == 200, exported.text
    assert exported.headers["content-disposition"] == 'attachment; filename="state.rslz"'
    snapshot = exported.json()
    assert snapshot["format"] == "rslz"
    assert snapshot["account_hash"] == account_hash("acct-ada")
    assert snapshot["payload"]["steps"] == 4

    default_store().reset()
    imported = client.post("/v1/state/import", content=exported.content, headers=headers)
    assert imported.status_code == 200, imported.text
    body = imported.json()
    assert body["status"] == "imported"
    assert body["payload"]["vector"][0] == 0.5
    assert body["receipt"]["account_hash"] == account_hash("acct-ada")


def test_import_rejects_tamper_wrong_account_nan_psd_and_oversize(client, monkeypatch):
    _bypass(monkeypatch)
    ada = _headers("acct-ada")
    bob = _headers("acct-bob")
    exported = client.get("/v1/state/export", headers=ada)
    snapshot = exported.json()

    tampered = dict(snapshot)
    tampered["payload"] = dict(snapshot["payload"])
    tampered["payload"]["steps"] = 12
    denied = client.post("/v1/state/import", json=tampered, headers=ada)
    assert denied.status_code == 400, denied.text
    assert denied.json()["error"] == "bad_signature"

    wrong = client.post("/v1/state/import", json=snapshot, headers=bob)
    assert wrong.status_code == 403, wrong.text
    assert wrong.json()["error"] == "wrong_account"

    public = client.get("/v1/state/export?portable_public=true", headers=ada)
    crossed = client.post("/v1/state/import", json=public.json(), headers=bob)
    assert crossed.status_code == 200, crossed.text

    nan_payload = default_payload()
    nan_payload["vector"] = [0.0, math.nan, 0.0, 0.0]
    nan_snap = build_snapshot(default_payload(), account="acct-ada", created_at_ms=1)
    nan_snap["payload"] = nan_payload
    nan_body = json.dumps(nan_snap, allow_nan=True)
    nan_resp = client.post(
        "/v1/state/import",
        content=nan_body.encode("utf-8"),
        headers=ada,
    )
    assert nan_resp.status_code == 400, nan_resp.text
    assert nan_resp.json()["error"] == "non_finite"

    psd = default_payload()
    psd["covariance"][0][0] = -2.0
    seed_psd = client.post("/v1/state/seed", json={"payload": psd}, headers=ada)
    assert seed_psd.status_code == 400, seed_psd.text
    assert seed_psd.json()["error"] == "not_psd"

    psd_snap = build_snapshot(default_payload(), account="acct-ada", created_at_ms=1)
    psd_snap["payload"] = psd
    # Signature no longer matches; re-sign is impossible for a non-PSD payload
    # because build_snapshot validates first. Import still rejects the matrix
    # after a finite-number walk when we attach a freshly computed signature
    # over the tampered body with the development secret.
    from resileos.security.rslz_snapshot import sign_snapshot

    psd_snap["signature"] = sign_snapshot(psd_snap)
    psd_resp = client.post("/v1/state/import", json=psd_snap, headers=ada)
    assert psd_resp.status_code == 400, psd_resp.text
    assert psd_resp.json()["error"] == "not_psd"

    monkeypatch.setenv("RESILEOS_RSLZ_MAX_BYTES", "64")
    oversize = client.post(
        "/v1/state/import",
        content=b"{" + b"x" * 200 + b"}",
        headers=ada,
    )
    assert oversize.status_code == 413, oversize.text


def test_browser_session_json_export_is_not_packet_gated(client, monkeypatch, tmp_path):
    monkeypatch.setenv("USAGE_PATH", str(tmp_path / "usage.json"))
    monkeypatch.setenv("RESILEOS_PROXY_SECRET", SECRET)
    monkeypatch.delenv("RESILEOS_AUTH_BYPASS", raising=False)
    import app as app_module

    monkeypatch.setattr(app_module, "_AUTH_BYPASS", False)
    response = client.get("/v1/state/export", headers=_account_headers(ADA))
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["format"] == "rslz"
    assert body["account_hash"] == account_hash(ADA)
    imported = client.post(
        "/v1/state/import",
        json=body,
        headers=_account_headers(ADA),
    )
    assert imported.status_code == 200, imported.text


def test_free_tier_eviction_on_logout_and_timeout(client, monkeypatch):
    _bypass(monkeypatch)
    monkeypatch.setenv("RESILEOS_FREE_STATE_TTL_S", "1")
    headers = _headers("free-logout", tier="FREE")
    seeded = default_payload()
    seeded["steps"] = 9
    assert client.post("/v1/state/seed", json={"payload": seeded}, headers=headers).status_code == 200
    digest = account_hash("free-logout")
    assert default_store().peek(digest)["payload"]["steps"] == 9

    logged = client.post("/v1/state/logout", headers=headers)
    assert logged.status_code == 200, logged.text
    assert logged.json()["evicted"] is True
    assert logged.json()["buffer_present"] is False
    assert default_store().peek(digest) is None

    assert client.post("/v1/state/seed", json={"payload": seeded}, headers=headers).status_code == 200
    time.sleep(1.1)
    default_store().evict_expired()
    assert default_store().peek(digest) is None
    exported = client.get("/v1/state/export", headers=headers)
    assert exported.status_code == 200, exported.text
    assert exported.json()["payload"]["steps"] == 0


def test_state_step_and_hdrift_metering_receipts_and_429(client, monkeypatch):
    _bypass(monkeypatch)
    monkeypatch.setenv("RESILEOS_TIER_FREE_STATE_STEPS", "2")
    monkeypatch.setenv("RESILEOS_TIER_FREE_HDRIFT_ESCALATIONS", "1")
    headers = _headers("meter-free", tier="FREE")

    first = client.post("/v1/state/step", headers=headers)
    assert first.status_code == 200, first.text
    receipt = first.json()["receipt"]
    assert receipt["tier"] == "FREE"
    assert receipt["account_hash"] == account_hash("meter-free")
    assert receipt["state_steps"] == 1
    assert receipt["hdrift_escalations"] == 0
    assert receipt["remaining_quota"]["state_steps"] == 1

    second = client.post("/v1/state/step", headers=headers)
    assert second.status_code == 200, second.text
    assert second.json()["receipt"]["remaining_quota"]["state_steps"] == 0

    exhausted = client.post("/v1/state/step", headers=headers)
    assert exhausted.status_code == 429, exhausted.text
    body = exhausted.json()
    assert body["error"] == "quota_exhausted"
    assert "quota exhausted" in body["detail"].lower()
    assert body["receipt"]["remaining_quota"]["state_steps"] == 0
    assert body["meter"] == "state_steps"

    hdrift = client.post("/v1/state/hdrift", headers=headers)
    assert hdrift.status_code == 200, hdrift.text
    assert hdrift.json()["receipt"]["hdrift_escalations"] == 1
    assert hdrift.json()["receipt"]["remaining_quota"]["hdrift_escalations"] == 0

    hdrift_done = client.post("/v1/state/hdrift", headers=headers)
    assert hdrift_done.status_code == 429, hdrift_done.text
    assert "hdrift" in hdrift_done.json()["detail"].lower()

    telemetry = client.get("/v1/state/telemetry", headers=headers)
    assert telemetry.status_code == 200, telemetry.text
    snap = telemetry.json()
    assert snap["state_steps"] == 2
    assert snap["hdrift_escalations"] == 1
    assert snap["remaining_quota"]["state_steps"] == 0
    api_telemetry = client.get("/api/v1/state/telemetry", headers=headers)
    assert api_telemetry.status_code == 200, api_telemetry.text
    assert api_telemetry.json()["state_steps"] == 2
