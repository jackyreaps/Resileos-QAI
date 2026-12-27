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


def test_credit_pack_is_consumed_before_429(monkeypatch):
    monkeypatch.setenv("RESILEOS_TIER_FREE_STATE_STEPS", "1")
    monkeypatch.setenv("RESILEOS_TIER_FREE_HDRIFT_ESCALATIONS", "1")
    meter = QuotaMeter()
    granted = meter.grant_credit_pack("acct", event_id="evt_1", session_id="cs_test_1")
    assert granted["granted"] is True
    assert granted["credits"]["state_steps"] == 25000
    meter.consume("acct", "state_steps", tier="FREE", plan="free")
    receipt = meter.consume("acct", "state_steps", tier="FREE", plan="free")
    assert receipt["remaining_quota"]["state_steps"] == 0
    assert receipt["credits"]["state_steps"] == 24999
    assert receipt["hosted_session"] is True
    duplicate = meter.grant_credit_pack("acct", event_id="evt_1", session_id="cs_test_1")
    assert duplicate["duplicate"] is True
    assert duplicate["credits"]["state_steps"] == 24999


def test_pro_api_records_metered_overage_when_enabled(monkeypatch):
    monkeypatch.setenv("RESILEOS_TIER_PRO_API_STATE_STEPS", "1")
    monkeypatch.setenv("RESILEOS_PRO_OVERAGE_ENABLED", "1")
    meter = QuotaMeter()
    meter.consume("pro", "state_steps", tier="PRO_API", plan="pro_api")
    receipt = meter.consume("pro", "state_steps", tier="PRO_API", plan="pro_api")
    assert receipt["remaining_quota"]["state_steps"] == 0
    assert receipt["overage"]["state_steps"] == 1


def test_pro_api_overage_uses_credits_before_metered_overage(monkeypatch):
    monkeypatch.setenv("RESILEOS_TIER_PRO_API_STATE_STEPS", "1")
    monkeypatch.setenv("STRIPE_PRICE_PRO_OVERAGE", "price_overage")
    meter = QuotaMeter()
    meter.grant_credit_pack("pro", event_id="evt_pack")
    meter.consume("pro", "state_steps", tier="PRO_API", plan="pro_api")
    receipt = meter.consume("pro", "state_steps", tier="PRO_API", plan="pro_api")
    assert receipt["credits"]["state_steps"] == 24999
    assert receipt["overage"]["state_steps"] == 0
