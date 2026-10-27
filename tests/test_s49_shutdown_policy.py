"""Prospective reserve comparison using existing contracts and virtual time only."""

from datetime import datetime, timedelta, timezone

import pytest
from s41_p.contracts import Limits
from s42_p import cloud, watchdog
from s43_p import rehearsal, safety
from test_s42_p import FakeClock, FakeCloud
from test_s43_p_safety import instance


@pytest.mark.parametrize("reserve", [90, 180, 240])
def test_prospective_reserve_preserves_single_projection(reserve):
    start = datetime(2030, 1, 1, tzinfo=timezone.utc)
    finish = start + timedelta(seconds=2400)
    termination = finish - timedelta(seconds=reserve)
    plan = safety.prepare_shutdown_plan(
        instance(),
        prepared_at_utc=(start - timedelta(minutes=5)).isoformat(),
        start_not_before_utc=start.isoformat(),
        termination_time_utc=termination.isoformat(),
        shutdown_reserve_seconds=300,
        authorization_reference="TEST_ONLY_NOT_AN_APPROVAL",
    )
    limits = Limits(3, 2400 - reserve, 185, 300, 1, 0.3, 60000, termination.isoformat(), False)
    safety.validate_maintenance_window(plan, 2400)
    window = rehearsal.validate_temporal_projection(limits, plan, finish)
    lease = watchdog.build_lease(
        provenance="SIMULATED",
        config_sha256="a" * 64,
        plan_sha256=plan.sha256,
        stop_at=window.termination_at,
        finish_at=window.finish_at,
    )
    assert watchdog.validate_lease(lease) == (termination, finish)
    assert window.stop_at == termination - timedelta(seconds=300)
    # Boot plus three unchanged worker limits fit before logical STOP at t0.
    assert start + timedelta(seconds=300 + 3 * limits.attempt_seconds) < window.stop_at
    assert limits.max_calls == 3 and limits.max_total_tokens == 60000


@pytest.mark.parametrize("reserve", [90, 180, 240])
@pytest.mark.parametrize("observed_after", [144.647875, 173.370, 200, 241])
def test_deferred_stop_and_readback_must_fit_reserve(monkeypatch, reserve, observed_after):
    clock = FakeClock()
    epoch = cloud.utc()
    monkeypatch.setattr(cloud.time, "monotonic", clock.monotonic)
    monkeypatch.setattr(cloud.time, "sleep", clock.sleep)
    monkeypatch.setattr(cloud, "utc", lambda: epoch + timedelta(seconds=clock.now))
    fake = FakeCloud()
    # GCE already owns the stop: no duplicate mutation by the local observer.
    fake.value["status"] = "STOPPING"

    def describe(timeout):
        clock.now += min(timeout, 1)
        value = fake.value.copy()
        if clock.now >= observed_after:
            value["status"] = "TERMINATED"
        return value

    monkeypatch.setattr(fake, "describe", describe)
    status, _ = cloud.stop_confirm(fake, epoch + timedelta(seconds=reserve))
    assert (status == "TERMINATED") == (observed_after < reserve)
    assert fake.actions == []
    assert clock.now <= reserve


@pytest.mark.parametrize("offset", [0, 1])
def test_confirmation_at_or_after_ceiling_is_not_success(monkeypatch, offset):
    clock = FakeClock()
    epoch = cloud.utc()
    monkeypatch.setattr(cloud.time, "monotonic", clock.monotonic)
    monkeypatch.setattr(cloud.time, "sleep", clock.sleep)
    monkeypatch.setattr(cloud, "utc", lambda: epoch + timedelta(seconds=clock.now))
    fake = FakeCloud()

    def describe(timeout):
        clock.now = 180 + offset
        return {**fake.value, "status": "TERMINATED"}

    monkeypatch.setattr(fake, "describe", describe)
    status, evidence = cloud.stop_confirm(fake, epoch + timedelta(seconds=180))
    assert status == "SHUTDOWN_UNCONFIRMED"
    assert evidence["late_observation"] is True
    assert fake.actions == []
