"""Unit tests for state-step and HDRIFT quota metering."""
from __future__ import annotations

import pytest

from resileos.telemetry.metering import QuotaExceeded, QuotaMeter


def test_receipt_tracks_usage_and_remaining(monkeypatch):
    monkeypatch.setenv("RESILEOS_TIER_FREE_STATE_STEPS", "3")
    monkeypatch.setenv("RESILEOS_TIER_FREE_HDRIFT_ESCALATIONS", "2")
    meter = QuotaMeter()
    first = meter.consume("acct", "state_steps", tier="FREE", plan="free")
    assert first["tier"] == "FREE"
    assert first["account_hash"] == "acct"
    assert first["state_steps"] == 1
    assert first["remaining_quota"]["state_steps"] == 2
    meter.consume("acct", "hdrift_escalations", tier="FREE", plan="free")
    snap = meter.snapshot("acct", tier="FREE", plan="free")
    assert snap["hdrift_escalations"] == 1
    assert snap["remaining_quota"]["hdrift_escalations"] == 1


def test_exhausted_quota_raises_429_with_human_message(monkeypatch):
    monkeypatch.setenv("RESILEOS_TIER_FREE_STATE_STEPS", "1")
    meter = QuotaMeter()
    meter.consume("acct", "state_steps", tier="FREE", plan="free")
    with pytest.raises(QuotaExceeded) as caught:
        meter.consume("acct", "state_steps", tier="FREE", plan="free")
    assert caught.value.status == 429
    assert "quota exhausted" in str(caught.value).lower()
    assert caught.value.receipt["remaining_quota"]["state_steps"] == 0


def test_enterprise_tier_is_unlimited():
    meter = QuotaMeter()
    for _ in range(5):
        receipt = meter.consume("org", "state_steps", tier="ENTERPRISE", plan="org")
    assert receipt["state_steps"] == 5
    assert receipt["remaining_quota"]["state_steps"] is None
