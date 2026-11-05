"""Prospective reserve comparison using existing contracts and virtual time only."""

from dataclasses import asdict
from datetime import datetime, timedelta, timezone

import pytest
from s41_p.contracts import Limits
from s42_p import cloud, watchdog
from s43_p import rehearsal, safety
from s49.operational import bind_temporal_limits, validate_prepared_temporal_projection
from test_s42_p import FakeClock, FakeCloud
from test_s43_p_safety import instance

from aries.contracts import ContractError
from aries.preprocessing.contracts import fingerprint


def _prepared_projection():
    start = datetime(2030, 1, 1, tzinfo=timezone.utc)
    finish = start + timedelta(seconds=2400)
    termination = start + timedelta(seconds=2160)
    shutdown = safety.prepare_shutdown_plan(
        instance(),
        prepared_at_utc=(start - timedelta(minutes=5)).isoformat(),
        start_not_before_utc=start.isoformat(),
        termination_time_utc=termination.isoformat(),
        shutdown_reserve_seconds=300,
        authorization_reference="TEST_ONLY_NOT_AN_APPROVAL",
    )
    # The template contributes non-temporal policy only; its valid placeholder
    # timing is deliberately replaced from the explicit shutdown window.
    template = Limits(3, 1000, 185, 300, 1, 0.3, 60000, start.isoformat(), False)
    limits = bind_temporal_limits(template, shutdown, finish.isoformat())
    plan = {"limits": asdict(limits)}
    config_sha256 = "a" * 64
    lease = watchdog.build_lease(
        provenance="GCP_ADMINISTRATIVE",
        config_sha256=config_sha256,
        plan_sha256=fingerprint(plan),
        stop_at=termination,
        finish_at=finish,
    )
    dossier = {
        "start_not_before_utc": shutdown.start_not_before_utc,
        "planned_stop_utc": shutdown.planned_stop_utc,
        "termination_time_utc": shutdown.termination_time_utc,
        "hard_success_deadline_utc": finish.isoformat(),
        "graph_plan_sha256": fingerprint(plan),
        "shutdown_plan_sha256": shutdown.sha256,
        "config_sha256": config_sha256,
        "watchdog_lease_sha256": fingerprint(lease),
        "max_seconds": 2400,
    }
    return plan, shutdown, lease, dossier


def _rebind(plan, shutdown, lease, dossier):
    lease = {
        **lease,
        "plan_sha256": fingerprint(plan),
    }
    dossier = {
        **dossier,
        "graph_plan_sha256": fingerprint(plan),
        "shutdown_plan_sha256": shutdown.sha256,
        "watchdog_lease_sha256": fingerprint(lease),
    }
    return lease, dossier


def test_prepared_projection_uses_one_canonical_window():
    plan, shutdown, lease, dossier = _prepared_projection()
    window = validate_prepared_temporal_projection(dossier, plan, shutdown, lease)
    assert window.stop_at == datetime(2030, 1, 1, 0, 31, tzinfo=timezone.utc)
    assert window.termination_at == datetime(2030, 1, 1, 0, 36, tzinfo=timezone.utc)
    assert window.finish_at == datetime(2030, 1, 1, 0, 40, tzinfo=timezone.utc)


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("deadline_utc", "2029-12-31T22:00:00+00:00"),
        ("session_seconds", 2159),
        ("shutdown_reserve_seconds", 299),
    ],
)
def test_prepared_projection_rejects_stale_or_divergent_graph_limits(field, value):
    plan, shutdown, lease, dossier = _prepared_projection()
    plan = {"limits": {**plan["limits"], field: value}}
    lease, dossier = _rebind(plan, shutdown, lease, dossier)
    with pytest.raises(ContractError, match="S41_S43_TEMPORAL_PROJECTION_MISMATCH"):
        validate_prepared_temporal_projection(dossier, plan, shutdown, lease)


def test_prepared_projection_rejects_shutdown_dossier_divergence():
    plan, shutdown, lease, dossier = _prepared_projection()
    dossier["termination_time_utc"] = "2030-01-01T00:35:59+00:00"
    with pytest.raises(ContractError, match="S49_TEMPORAL_DOSSIER_MISMATCH"):
        validate_prepared_temporal_projection(dossier, plan, shutdown, lease)


def test_prepared_projection_rejects_shutdown_window_divergence():
    plan, shutdown, lease, dossier = _prepared_projection()
    shutdown = safety.prepare_shutdown_plan(
        instance(),
        prepared_at_utc=shutdown.prepared_at_utc,
        start_not_before_utc=shutdown.start_not_before_utc,
        termination_time_utc="2030-01-01T00:36:01+00:00",
        shutdown_reserve_seconds=300,
        authorization_reference="TEST_ONLY_NOT_AN_APPROVAL",
    )
    dossier["planned_stop_utc"] = shutdown.planned_stop_utc
    dossier["termination_time_utc"] = shutdown.termination_time_utc
    dossier["shutdown_plan_sha256"] = shutdown.sha256
    with pytest.raises(ContractError, match="S41_S43_TEMPORAL_PROJECTION_MISMATCH"):
        validate_prepared_temporal_projection(dossier, plan, shutdown, lease)


def test_prepared_projection_rejects_watchdog_divergence():
    plan, shutdown, lease, dossier = _prepared_projection()
    lease["stop_at"] = "2030-01-01T00:35:59+00:00"
    dossier["watchdog_lease_sha256"] = fingerprint(lease)
    with pytest.raises(ContractError, match="S49_WATCHDOG_DOSSIER_MISMATCH"):
        validate_prepared_temporal_projection(dossier, plan, shutdown, lease)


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
