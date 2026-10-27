"""Pre-graph failures and shutdown evidence; no cloud or generation."""

from datetime import timedelta
from unittest.mock import Mock

import pytest
from s39_p import storage
from s41_p import diagnostics
from s42_p import cloud, control
from test_s42_p import FakeClock, FakeCloud, make
from test_s42_p import env as env
from test_s42_p import setup as setup

from aries.contracts import ContractError


@pytest.mark.parametrize("failure", ["admin", "poll", "ssh", "health", "guest"])
def test_pregraph_failure_is_sealed_before_cleanup(setup, monkeypatch, failure):
    c = make(setup)
    c.preflight()
    clock = FakeClock()
    monkeypatch.setattr(control.time, "monotonic", clock.monotonic)
    monkeypatch.setattr(control.time, "sleep", clock.sleep)
    original_change = c.cloud.change
    original_describe = c.cloud.describe
    if failure == "admin":

        def describe(timeout):
            if c.cloud.actions == ["start"]:
                raise ContractError("CLOUD_COMMAND_UNAVAILABLE_OR_TIMEOUT")
            return original_describe(timeout)

        monkeypatch.setattr(c.cloud, "describe", describe)
    if failure == "poll":

        def change(action, timeout):
            result = original_change(action, timeout)
            if action == "start":
                c.cloud.value["status"] = "STAGING"
            return result

        monkeypatch.setattr(c.cloud, "change", change)
    if failure in {"ssh", "health", "guest"}:
        code = {
            "ssh": "SSH_READINESS_TIMEOUT",
            "health": "MODEL_IDENTITY_MISMATCH",
            "guest": "GUEST_IDENTITY_MISMATCH",
        }[failure]
        monkeypatch.setattr(
            c,
            "open_tunnel" if failure == "ssh" else "health" if failure == "health" else "probe",
            Mock(side_effect=ContractError(code)),
        )
    real_close = c.close

    def close(deadline):
        rows = list(c.audit.glob("first-failure-*.json"))
        assert len(rows) == 1
        assert storage.unseal(rows[0])["start_claimed"] is True
        if failure == "admin":
            monkeypatch.setattr(c.cloud, "describe", original_describe)
        return real_close(deadline)

    monkeypatch.setattr(c, "close", close)
    with pytest.raises(ContractError):
        c.open(c.stop_at.isoformat())
    assert c.confirmed
    assert c.cloud.actions == ["start", "stop"]
    assert c.first_failure["code"] != "UNCLASSIFIED_ERROR"
    assert not c.audit.joinpath("graph").exists()


def test_persistence_and_cleanup_errors_do_not_replace_first_error(setup, monkeypatch):
    c = make(setup)
    c.preflight()
    monkeypatch.setattr(c, "open_tunnel", Mock(side_effect=ContractError("SSH_READINESS_TIMEOUT")))
    original_record = c.record

    def record(kind, value):
        if kind == "first-failure":
            raise OSError("SECRET must never be persisted")
        return original_record(kind, value)

    monkeypatch.setattr(c, "record", record)
    monkeypatch.setattr(c, "close", Mock(side_effect=RuntimeError("SECRET")))
    with pytest.raises(ContractError, match="^SSH_READINESS_TIMEOUT$"):
        c.open(c.stop_at.isoformat())
    c.close.assert_called_once()
    evidence = diagnostics.controller_evidence(c)
    assert evidence["first_failure"]["code"] == "SSH_READINESS_TIMEOUT"
    assert len(evidence["cleanup_failures"]) == 2
    assert "SECRET" not in str(evidence)


def test_running_is_confirmed_separately_from_async_start_acceptance(setup):
    c = make(setup)
    c.preflight()
    c.open(c.stop_at.isoformat())
    rows = sorted(
        (storage.unseal(p) for p in c.audit.glob("lifecycle-*.json")),
        key=lambda row: row["sequence"],
    )
    assert (rows[1]["stage"], rows[1]["outcome"]) == ("start_request", "ACCEPTED")
    assert any(r["stage"] == "running_validation" and r["outcome"] == "VERIFIED" for r in rows)
    assert c.close(c.finish_at.isoformat()) == "TERMINATED"


@pytest.mark.parametrize("scenario", ["late", "uncertain", "deferred", "unreadable"])
def test_shutdown_deadline_and_async_outcomes(monkeypatch, scenario):
    clock = FakeClock()
    epoch = cloud.utc()
    monkeypatch.setattr(cloud.time, "monotonic", clock.monotonic)
    monkeypatch.setattr(cloud.time, "sleep", clock.sleep)
    monkeypatch.setattr(cloud, "utc", lambda: epoch + timedelta(seconds=clock.now))
    fake = FakeCloud()
    fake.value["status"] = "STOPPING" if scenario == "deferred" else "RUNNING"
    if scenario == "uncertain":
        fake.stop_error = True
    if scenario == "unreadable":
        fake.describe_error = True
    if scenario == "late":

        def describe(timeout):
            clock.now += 4
            fake.value["status"] = "TERMINATED"
            return fake.value.copy()

        monkeypatch.setattr(fake, "describe", describe)
    status, evidence = cloud.stop_confirm(fake, epoch + timedelta(seconds=3))
    assert status == "SHUTDOWN_UNCONFIRMED"
    if scenario == "late":
        assert evidence["late_observation"] is True
        assert evidence["state"] == "TERMINATED"
    if scenario == "uncertain":
        assert fake.actions == ["stop"]
        assert evidence["stop_response"] == "UNCONFIRMED"
    else:
        assert fake.actions == []


def test_failure_vocabulary_never_serializes_exception_text():
    assert diagnostics.failure(RuntimeError("Bearer SECRET /private/path")) == {
        "code": "UNCLASSIFIED_ERROR",
        "exception_type": "RuntimeError",
    }
