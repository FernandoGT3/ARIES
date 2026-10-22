"""Offline-only tests for S43-P independent shutdown and no-generation rehearsal."""

from __future__ import annotations

import hashlib
import json
import sys
from dataclasses import replace
from datetime import datetime, timedelta, timezone
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "extensions"))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "experimental"))

from s37_gcp.config import InferenceError
from s37_gcp.transport import Reply
from s41_p import workflow as s41_workflow
from s42_p import cloud, control, guest
from s43_p import rehearsal, safety

from aries.contracts import ContractError


def instance(state: str = "TERMINATED") -> dict[str, object]:
    return {
        "name": cloud.INSTANCE,
        "id": cloud.INSTANCE_ID,
        "selfLink": cloud.RESOURCE,
        "zone": f"{cloud.BASE}/zones/{cloud.ZONE}",
        "status": state,
        "scheduling": {
            "automaticRestart": True,
            "onHostMaintenance": "MIGRATE",
            "provisioningModel": "STANDARD",
        },
    }


@pytest.fixture
def plan() -> safety.ShutdownPlan:
    return safety.prepare_shutdown_plan(
        instance(),
        prepared_at_utc="2030-01-01T12:00:00+00:00",
        start_not_before_utc="2030-01-01T12:05:00+00:00",
        termination_time_utc="2030-01-01T13:05:00+00:00",
        shutdown_reserve_seconds=300,
        authorization_reference="TEST_ONLY_AUTHORIZATION",
    )


def authorization(plan: safety.ShutdownPlan) -> dict[str, object]:
    return {
        "schema": safety.APPROVAL_SCHEMA,
        "plan_sha256": plan.sha256,
        "approved_by": "TEST_ONLY",
        "reference": plan.authorization_reference,
        "expires_at": "2030-01-01T13:10:00+00:00",
        "revoked": False,
        "allow_set_scheduling": True,
        "allow_start": True,
        "allow_stop": True,
        "maximum_cost_usd": 1.0,
    }


def configured(plan: safety.ShutdownPlan, state: str = "TERMINATED") -> dict[str, object]:
    value = instance(state)
    scheduling = value["scheduling"]
    assert isinstance(scheduling, dict)
    scheduling.update(
        terminationTime=plan.termination_time_utc,
        instanceTerminationAction="STOP",
    )
    if state == "RUNNING":
        value["resourceStatus"] = {
            "scheduling": {"terminationTimestamp": plan.termination_time_utc}
        }
    return value


def test_guest_units_are_versioned_and_fingerprinted() -> None:
    expected = safety.guest_timer_expectation()
    expected.validate()
    assert expected.on_boot_seconds == 3300
    assert len(expected.timer_sha256) == len(expected.service_sha256) == 64
    root = Path(__file__).resolve().parents[1]
    timer = (root / "aries-gcp-endpoint/guest/systemd/aries-session-stop.timer").read_text()
    service = (root / "aries-gcp-endpoint/guest/systemd/aries-session-stop.service").read_text()
    assert "OnBootSec=55min" in timer and "Persistent=false" in timer
    assert "ExecStart=/usr/bin/systemctl poweroff" in service


def test_guest_unit_tampering_fails_closed(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    timer = tmp_path / safety.GUEST_TIMER_NAME
    service = tmp_path / safety.GUEST_SERVICE_NAME
    timer.write_text("[Timer]\nOnBootSec=4h\n", encoding="utf-8")
    service.write_text("[Service]\nExecStart=/bin/true\n", encoding="utf-8")
    monkeypatch.setattr(safety, "_unit_paths", lambda: (timer, service))
    with pytest.raises(ContractError, match="GUEST_TIMER_UNIT_INVALID"):
        safety.guest_timer_expectation()


def test_guest_probe_attests_active_enabled_timer(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    timer = tmp_path / "timer"
    service = tmp_path / "service"
    timer.write_bytes(b"timer")
    service.write_bytes(b"service")
    expected = {
        "contract_version": guest.SESSION_TIMER_VERSION,
        "timer_name": guest.SESSION_TIMER_UNIT,
        "service_name": guest.SESSION_SERVICE_UNIT,
        "on_boot_seconds": 3300,
        "timer_sha256": hashlib.sha256(b"timer").hexdigest(),
        "service_sha256": hashlib.sha256(b"service").hexdigest(),
    }
    monkeypatch.setattr(guest, "SESSION_TIMER", timer)
    monkeypatch.setattr(guest, "SESSION_SERVICE", service)
    monkeypatch.setattr(guest, "monotonic_uptime_usec", lambda: 100_000_000)

    def command(args: list[str]) -> str:
        if args[:2] == ["systemctl", "is-active"]:
            return "active"
        if args[:2] == ["systemctl", "is-enabled"]:
            return "enabled"
        if args[0] == "busctl":
            return "t 3300000000"
        raise AssertionError("UNEXPECTED_COMMAND")

    monkeypatch.setattr(guest, "read_command", command)
    result = guest.prospective_timer(expected)
    assert result["guest_timer"] is True
    assert result["guest_timer_deadline_monotonic_usec"] == 3_300_000_000


@pytest.mark.parametrize("failure", ["inactive", "disabled", "late", "missing"])
def test_guest_timer_divergence_is_not_attested(
    failure: str, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    timer = tmp_path / "timer"
    service = tmp_path / "service"
    timer.write_bytes(b"timer")
    service.write_bytes(b"service")
    expected = {
        "contract_version": guest.SESSION_TIMER_VERSION,
        "timer_name": guest.SESSION_TIMER_UNIT,
        "service_name": guest.SESSION_SERVICE_UNIT,
        "on_boot_seconds": 3300,
        "timer_sha256": hashlib.sha256(b"timer").hexdigest(),
        "service_sha256": hashlib.sha256(b"service").hexdigest(),
    }
    if failure == "missing":
        timer.unlink()
    monkeypatch.setattr(guest, "SESSION_TIMER", timer)
    monkeypatch.setattr(guest, "SESSION_SERVICE", service)
    monkeypatch.setattr(guest, "monotonic_uptime_usec", lambda: 100_000_000)

    def command(args: list[str]) -> str:
        if args[:2] == ["systemctl", "is-active"]:
            return "inactive" if failure == "inactive" else "active"
        if args[:2] == ["systemctl", "is-enabled"]:
            return "disabled" if failure == "disabled" else "enabled"
        return "t 3400000000" if failure == "late" else "t 3300000000"

    monkeypatch.setattr(guest, "read_command", command)
    if failure == "missing":
        with pytest.raises(FileNotFoundError):
            guest.prospective_timer(expected)
    else:
        assert guest.prospective_timer(expected)["guest_timer"] is False


def test_guest_timer_rejects_incompatible_contract() -> None:
    with pytest.raises(ValueError, match="TIMER_EXPECTATION_INVALID"):
        guest.prospective_timer({"contract_version": "other"})


def test_shutdown_plan_and_command_are_exact_without_execution(plan: safety.ShutdownPlan) -> None:
    commands = Mock()
    guard = safety.AdministrativeShutdownGuard(cloud.GCloud(commands))
    command = guard.application_command(
        instance(),
        plan,
        authorization(plan),
        datetime(2030, 1, 1, 12, 1, tzinfo=timezone.utc),
    )
    assert command[:5] == ["gcloud", "compute", "instances", "set-scheduling", cloud.INSTANCE]
    assert f"--termination-time={plan.termination_time_utc}" in command
    assert "--instance-termination-action=STOP" in command
    assert all("DELETE" not in argument for argument in command)
    commands.run.assert_not_called()


@pytest.mark.parametrize(
    ("mutation", "code"),
    [
        (("id", "wrong"), "RESOURCE_IDENTITY_MISMATCH"),
        (("status", "RUNNING"), "INSTANCE_MUST_BE_TERMINATED"),
    ],
)
def test_shutdown_plan_rejects_identity_or_state(mutation: tuple[str, str], code: str) -> None:
    value = instance()
    value[mutation[0]] = mutation[1]
    with pytest.raises(ContractError, match=code):
        safety.prepare_shutdown_plan(
            value,
            prepared_at_utc="2030-01-01T12:00:00+00:00",
            start_not_before_utc="2030-01-01T12:05:00+00:00",
            termination_time_utc="2030-01-01T13:05:00+00:00",
            shutdown_reserve_seconds=300,
            authorization_reference="TEST_ONLY",
        )


def test_shutdown_plan_requires_explicit_scheduling() -> None:
    value = instance()
    del value["scheduling"]
    with pytest.raises(ContractError, match="SCHEDULING_INVALID"):
        safety.prepare_shutdown_plan(
            value,
            prepared_at_utc="2030-01-01T12:00:00+00:00",
            start_not_before_utc="2030-01-01T12:05:00+00:00",
            termination_time_utc="2030-01-01T13:05:00+00:00",
            shutdown_reserve_seconds=300,
            authorization_reference="TEST_ONLY",
        )


@pytest.mark.parametrize(
    "field", ["terminationTime", "instanceTerminationAction", "maxRunDuration"]
)
def test_preexisting_scheduling_requires_review(field: str) -> None:
    value = instance()
    scheduling = value["scheduling"]
    assert isinstance(scheduling, dict)
    scheduling[field] = "PREEXISTING"
    with pytest.raises(ContractError, match="PREEXISTING_SCHEDULING_REVIEW_REQUIRED"):
        safety.prepare_shutdown_plan(
            value,
            prepared_at_utc="2030-01-01T12:00:00+00:00",
            start_not_before_utc="2030-01-01T12:05:00+00:00",
            termination_time_utc="2030-01-01T13:05:00+00:00",
            shutdown_reserve_seconds=300,
            authorization_reference="TEST_ONLY",
        )


def test_shutdown_plan_rejects_bad_windows_action_and_authorization(
    plan: safety.ShutdownPlan,
) -> None:
    with pytest.raises(ContractError, match="SHUTDOWN_PLAN_EXPIRED"):
        plan.validate(datetime(2030, 1, 1, 13, 6, tzinfo=timezone.utc))
    with pytest.raises(ContractError, match="SHUTDOWN_PLAN_NOT_YET_VALID"):
        plan.validate(datetime(2030, 1, 1, 11, 59, tzinfo=timezone.utc))
    insufficient_stop = (
        datetime.fromisoformat(plan.termination_time_utc) - timedelta(seconds=30)
    ).isoformat()
    with pytest.raises(ContractError, match="SHUTDOWN_PLAN_WINDOW_INVALID"):
        replace(plan, shutdown_reserve_seconds=30, planned_stop_utc=insufficient_stop).validate()
    with pytest.raises(ContractError, match="TERMINATION_ACTION_FORBIDDEN"):
        replace(plan, termination_action="DELETE").validate()
    bad = authorization(plan)
    bad["allow_start"] = False
    with pytest.raises(ContractError, match="SHUTDOWN_AUTHORIZATION_INVALID"):
        safety.validate_authorization(bad, plan, datetime(2030, 1, 1, 12, 1, tzinfo=timezone.utc))
    with pytest.raises(ContractError, match="PROVIDER_TERMINATION_WINDOW_INVALID"):
        safety.AdministrativeShutdownGuard().application_command(
            instance(),
            plan,
            authorization(plan),
            datetime(2030, 1, 1, 13, 4, 45, tzinfo=timezone.utc),
        )


def test_shutdown_plan_binds_current_guest_artifacts(plan: safety.ShutdownPlan) -> None:
    altered = dict(plan.guest_timer)
    altered["timer_sha256"] = "0" * 64
    with pytest.raises(ContractError, match="GUEST_TIMER_ARTIFACT_MISMATCH"):
        replace(plan, guest_timer=altered).validate()


def test_maintenance_window_keeps_provider_and_confirmation_margin_inside_ceiling() -> None:
    safe = safety.prepare_shutdown_plan(
        instance(),
        prepared_at_utc="2030-01-01T12:00:00+00:00",
        start_not_before_utc="2030-01-01T12:05:00+00:00",
        termination_time_utc="2030-01-01T12:23:30+00:00",
        shutdown_reserve_seconds=300,
        authorization_reference="TEST_ONLY",
    )
    safety.validate_maintenance_window(safe, 1200)
    assert safe.session_seconds == 1110
    assert (
        safe.session_seconds
        + safe.provider_delay_seconds
        + safety.MIN_TERMINATION_CONFIRMATION_MARGIN_SECONDS
        == 1200
    )


def test_maintenance_window_rejects_termination_at_the_rigid_ceiling(
    plan: safety.ShutdownPlan,
) -> None:
    assert plan.session_seconds == 3600
    with pytest.raises(ContractError, match="MAINTENANCE_WINDOW_MARGIN_REQUIRED"):
        safety.validate_maintenance_window(plan, 3600)


def test_concurrent_scheduling_change_blocks_application(plan: safety.ShutdownPlan) -> None:
    value = instance()
    scheduling = value["scheduling"]
    assert isinstance(scheduling, dict)
    scheduling["automaticRestart"] = False
    with pytest.raises(ContractError, match="SCHEDULING_CONCURRENT_CHANGE"):
        safety.AdministrativeShutdownGuard().application_command(
            value,
            plan,
            authorization(plan),
            datetime(2030, 1, 1, 12, 1, tzinfo=timezone.utc),
        )


def test_configured_protection_and_runtime_timestamp_are_reopened(
    plan: safety.ShutdownPlan,
) -> None:
    guard = safety.AdministrativeShutdownGuard()
    assert guard.verify_configured(configured(plan), plan).termination_action == "STOP"
    assert (
        guard.verify_configured(configured(plan, "RUNNING"), plan, running=True).state == "RUNNING"
    )
    wrong = configured(plan, "RUNNING")
    wrong["resourceStatus"]["scheduling"]["terminationTimestamp"] = "2030-01-01T13:06:00+00:00"
    with pytest.raises(ContractError, match="TERMINATION_TIMESTAMP_MISMATCH"):
        guard.verify_configured(wrong, plan, running=True)


def test_runtime_timestamp_uses_documented_nested_path_and_normalizes_rfc3339(
    plan: safety.ShutdownPlan,
) -> None:
    value = configured(plan, "RUNNING")
    value["resourceStatus"]["scheduling"]["terminationTimestamp"] = (
        "2030-01-01T08:05:00.000000-05:00"
    )
    evidence = safety.AdministrativeShutdownGuard().verify_configured(value, plan, running=True)
    assert evidence.termination_timestamp == "2030-01-01T08:05:00.000000-05:00"
    assert safety.termination_timestamp_present(value) is True


def test_missing_invalid_and_root_level_runtime_timestamps_fail_distinctly(
    plan: safety.ShutdownPlan,
) -> None:
    guard = safety.AdministrativeShutdownGuard()
    missing = configured(plan, "RUNNING")
    del missing["resourceStatus"]
    with pytest.raises(ContractError, match="TERMINATION_TIMESTAMP_NOT_OBSERVED"):
        guard.verify_configured(missing, plan, running=True)

    root_only = dict(missing, terminationTimestamp=plan.termination_time_utc)
    with pytest.raises(ContractError, match="TERMINATION_TIMESTAMP_NOT_OBSERVED"):
        guard.verify_configured(root_only, plan, running=True)

    malformed = configured(plan, "RUNNING")
    malformed["resourceStatus"]["scheduling"]["terminationTimestamp"] = "not-a-time"
    with pytest.raises(ContractError, match="TERMINATION_TIMESTAMP_INVALID"):
        guard.verify_configured(malformed, plan, running=True)

    malformed_structure = configured(plan, "RUNNING")
    malformed_structure["resourceStatus"] = {"scheduling": []}
    with pytest.raises(ContractError, match="TERMINATION_TIMESTAMP_INVALID"):
        guard.verify_configured(malformed_structure, plan, running=True)


def test_running_payload_still_rejects_scheduling_action_and_identity_changes(
    plan: safety.ShutdownPlan,
) -> None:
    guard = safety.AdministrativeShutdownGuard()
    wrong_time = configured(plan, "RUNNING")
    wrong_time["scheduling"]["terminationTime"] = "2030-01-01T13:06:00+00:00"
    with pytest.raises(ContractError, match="SCHEDULING_PROTECTION_MISMATCH"):
        guard.verify_configured(wrong_time, plan, running=True)

    wrong_action = configured(plan, "RUNNING")
    wrong_action["scheduling"]["instanceTerminationAction"] = "DELETE"
    with pytest.raises(ContractError, match="SCHEDULING_PROTECTION_MISMATCH"):
        guard.verify_configured(wrong_action, plan, running=True)

    wrong_identity = configured(plan, "RUNNING")
    wrong_identity["id"] = "999"
    with pytest.raises(ContractError, match="RESOURCE_IDENTITY_MISMATCH"):
        guard.verify_configured(wrong_identity, plan, running=True)


def test_rollback_is_only_prepared_after_termination_and_verified_state(
    plan: safety.ShutdownPlan,
) -> None:
    commands = Mock()
    guard = safety.AdministrativeShutdownGuard(cloud.GCloud(commands))
    with pytest.raises(ContractError, match="ROLLBACK_ACTIVE_INSTANCE_FORBIDDEN"):
        guard.rollback_command(configured(plan, "RUNNING"), plan)
    command = guard.rollback_command(configured(plan), plan)
    assert "--clear-termination-time" in command
    assert "--clear-instance-termination-action" in command
    commands.run.assert_not_called()
    guard.verify_rolled_back(instance(), plan)


def recovery_authorization(plan: safety.SchedulingRecoveryPlan) -> dict[str, object]:
    return {
        "schema": safety.RECOVERY_APPROVAL_SCHEMA,
        "recovery_plan_sha256": plan.sha256,
        "approved_by": "TEST_ONLY",
        "reference": plan.authorization_reference,
        "expires_at": "2030-01-02T00:00:00+00:00",
        "revoked": False,
        "allow_clear_expired_scheduling": True,
    }


def test_expired_scheduling_recovery_is_explicit_and_requires_new_authorization(
    plan: safety.ShutdownPlan,
) -> None:
    expired = configured(plan)
    recovery = safety.prepare_scheduling_recovery(
        expired,
        plan,
        prepared_at_utc="2030-01-01T14:00:00+00:00",
        authorization_reference="TEST_RECOVERY_APPROVAL",
    )
    commands = Mock()
    guard = safety.AdministrativeShutdownGuard(cloud.GCloud(commands))
    command = guard.recovery_command(
        expired,
        recovery,
        recovery_authorization(recovery),
        datetime(2030, 1, 1, 14, 1, tzinfo=timezone.utc),
    )
    assert "--clear-termination-time" in command
    assert "--clear-instance-termination-action" in command
    commands.run.assert_not_called()
    guard.verify_recovered(instance(), recovery)


def test_expired_scheduling_recovery_fails_closed_on_active_or_changed_state(
    plan: safety.ShutdownPlan,
) -> None:
    recovery = safety.prepare_scheduling_recovery(
        configured(plan),
        plan,
        prepared_at_utc="2030-01-01T14:00:00+00:00",
        authorization_reference="TEST_RECOVERY_APPROVAL",
    )
    guard = safety.AdministrativeShutdownGuard()
    with pytest.raises(ContractError, match="RECOVERY_ACTIVE_INSTANCE_FORBIDDEN"):
        guard.recovery_command(
            configured(plan, "RUNNING"),
            recovery,
            recovery_authorization(recovery),
            datetime(2030, 1, 1, 14, 1, tzinfo=timezone.utc),
        )
    changed = configured(plan)
    changed["scheduling"]["automaticRestart"] = False  # type: ignore[index]
    with pytest.raises(ContractError, match="RECOVERY_SCHEDULING_CONCURRENT_CHANGE"):
        guard.recovery_command(
            changed,
            recovery,
            recovery_authorization(recovery),
            datetime(2030, 1, 1, 14, 1, tzinfo=timezone.utc),
        )


def test_expired_scheduling_recovery_rejects_reused_or_fabricated_approval(
    plan: safety.ShutdownPlan,
) -> None:
    recovery = safety.prepare_scheduling_recovery(
        configured(plan),
        plan,
        prepared_at_utc="2030-01-01T14:00:00+00:00",
        authorization_reference="TEST_RECOVERY_APPROVAL",
    )
    now = datetime(2030, 1, 1, 14, 1, tzinfo=timezone.utc)
    with pytest.raises(ContractError, match="RECOVERY_AUTHORIZATION_INVALID"):
        safety.AdministrativeShutdownGuard().recovery_command(
            configured(plan), recovery, authorization(plan), now
        )
    rejected = recovery_authorization(recovery)
    rejected["revoked"] = True
    with pytest.raises(ContractError, match="RECOVERY_AUTHORIZATION_INVALID"):
        safety.AdministrativeShutdownGuard().recovery_command(
            configured(plan), recovery, rejected, now
        )


def test_probe_command_preserves_sudo_and_passes_canonical_expectation(
    plan: safety.ShutdownPlan,
) -> None:
    session = object.__new__(control.GcpSessionControl)
    command = session.guest_probe_command(True, plan.guest_timer)
    assert command.startswith("sudo -n python3 -c ")
    assert "Bearer " not in command and "secret-value" not in command
    assert json.dumps(plan.guest_timer, sort_keys=True, separators=(",", ":")) in command


class FakeRehearsal:
    def __init__(self, plan: safety.ShutdownPlan, *, fail_open: bool = False) -> None:
        self.shutdown_plan = plan
        self.success_deadline = datetime.fromisoformat(plan.termination_time_utc) + timedelta(
            seconds=90
        )
        self.fail_open = fail_open
        self.calls: list[str] = []

    def preflight(self) -> SimpleNamespace:
        self.calls.append("preflight")
        return SimpleNamespace(evidence_reference="TEST_PREFLIGHT")

    def open(self, deadline: str) -> None:
        self.calls.append("open")
        assert deadline == self.shutdown_plan.planned_stop_utc
        if self.fail_open:
            raise ContractError("TEST_OPEN_FAILURE")

    def observe(self) -> SimpleNamespace:
        self.calls.append("observe")
        return SimpleNamespace(evidence_reference="TEST_OBSERVATION")

    def close(self, deadline: str) -> str:
        self.calls.append("close")
        assert deadline == self.success_deadline.isoformat()
        return "TERMINATED"


def test_no_generation_rehearsal_has_diagnostic_only_flow(plan: safety.ShutdownPlan) -> None:
    fake = FakeRehearsal(plan)
    result = rehearsal.run_no_generation_rehearsal(fake)  # type: ignore[arg-type]
    assert fake.calls == ["preflight", "open", "observe", "close"]
    assert result["generation_calls"] == 0
    assert result["shutdown"] == "TERMINATED"


def test_no_generation_rehearsal_closes_after_open_failure(plan: safety.ShutdownPlan) -> None:
    fake = FakeRehearsal(plan, fail_open=True)
    with pytest.raises(ContractError, match="TEST_OPEN_FAILURE"):
        rehearsal.run_no_generation_rehearsal(fake)  # type: ignore[arg-type]
    assert fake.calls == ["preflight", "open", "close"]


def test_rehearsal_reopens_its_own_authorization_and_observes_revocation(
    plan: safety.ShutdownPlan, monkeypatch: pytest.MonkeyPatch
) -> None:
    approved = authorization(plan)
    revoked = dict(approved, revoked=True)
    values = iter((approved, revoked))
    monkeypatch.setattr(rehearsal.storage, "unseal", lambda _path: next(values))
    monkeypatch.setattr(
        rehearsal,
        "utc",
        lambda: datetime(2030, 1, 1, 12, 1, tzinfo=timezone.utc),
    )
    session = object.__new__(rehearsal.GovernedRehearsalControl)
    session.shutdown_plan = plan
    session.shutdown_authorization = Path("data/test-only-authorization.json")
    session.plan_authorization_gate()
    with pytest.raises(ContractError, match="SHUTDOWN_AUTHORIZATION_INVALID"):
        session.plan_authorization_gate()


def test_rehearsal_authorization_cannot_authorize_s41_live_generation(
    plan: safety.ShutdownPlan, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(s41_workflow.storage, "unseal", lambda _path: authorization(plan))
    with pytest.raises(ContractError, match="INVALID_AUTHORIZATION"):
        s41_workflow.approval(
            Path("data/test-only-authorization.json"),
            "0" * 64,
            "LIVE",
            datetime(2030, 1, 1, 12, 1, tzinfo=timezone.utc),
        )


def test_rehearsal_start_waits_for_approved_absolute_window(
    plan: safety.ShutdownPlan, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(rehearsal.storage, "unseal", lambda _path: authorization(plan))
    session = object.__new__(rehearsal.GovernedRehearsalControl)
    session.shutdown_plan = plan
    session.shutdown_authorization = Path("data/test-only-authorization.json")
    session.shutdown_guard = safety.AdministrativeShutdownGuard()
    monkeypatch.setattr(
        rehearsal,
        "utc",
        lambda: datetime(2030, 1, 1, 12, 4, 59, tzinfo=timezone.utc),
    )
    with pytest.raises(ContractError, match="SESSION_START_NOT_YET_AUTHORIZED"):
        session.start_gate(configured(plan))
    monkeypatch.setattr(
        rehearsal,
        "utc",
        lambda: datetime(2030, 1, 1, 12, 5, tzinfo=timezone.utc),
    )
    session.start_gate(configured(plan))


def test_rehearsal_running_gate_waits_only_for_absent_derived_timestamp(
    plan: safety.ShutdownPlan, monkeypatch: pytest.MonkeyPatch
) -> None:
    session = object.__new__(rehearsal.GovernedRehearsalControl)
    session.shutdown_plan = plan
    session.shutdown_guard = safety.AdministrativeShutdownGuard()
    session.shutdown_authorization_gate = Mock()
    session.record = Mock()
    session.stop_at = datetime(2030, 1, 1, 13, 0, tzinfo=timezone.utc)
    session.monotonic_end = 600.0
    monkeypatch.setattr(rehearsal, "utc", lambda: datetime(2030, 1, 1, 12, 30, tzinfo=timezone.utc))
    monkeypatch.setattr(rehearsal.time, "monotonic", lambda: 0.0)

    missing = configured(plan, "RUNNING")
    del missing["resourceStatus"]
    assert session.running_gate(missing) is False
    first = session.record.call_args.args[1]
    assert first == {
        "state": "RUNNING",
        "identity_validated": True,
        "field_path": "resourceStatus.scheduling.terminationTimestamp",
        "present": False,
        "validation": "PENDING",
        "code": "TERMINATION_TIMESTAMP_NOT_OBSERVED",
        "observation": 1,
        "deadline_seconds": 600,
    }

    assert session.running_gate(configured(plan, "RUNNING")) is True
    assert session.record.call_args.args[1]["validation"] == "VERIFIED"

    wrong = configured(plan, "RUNNING")
    wrong["resourceStatus"]["scheduling"]["terminationTimestamp"] = "2030-01-01T13:06:00Z"
    with pytest.raises(ContractError, match="TERMINATION_TIMESTAMP_MISMATCH"):
        session.running_gate(wrong)
    assert session.record.call_args.args[1]["validation"] == "REJECTED"


def test_rehearsal_http_uses_only_get_and_records_ready_without_loading(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    calls: list[tuple[str, str]] = []

    class Transport:
        def __init__(self, *_args: object, **_kwargs: object) -> None:
            pass

        def request(self, method: str, path: str) -> Reply:
            calls.append((method, path))
            payload = {"status": "ok"} if path == "/health" else {"data": [{"id": "gpt-oss-20b"}]}
            return Reply(payload, 0.01, 0.01)

    session = object.__new__(rehearsal.GovernedRehearsalControl)
    session.config = SimpleNamespace(local_port=18080, api_key_path="TEST_KEY")
    session.loading_503_observed = False
    session.http_ready_verified = False
    session.model_discovery_verified = False
    session.remaining = Mock(return_value=6)
    session.record = Mock()
    monkeypatch.setattr(rehearsal, "HttpTransport", Transport)
    session.health()
    assert calls == [("GET", "/health"), ("GET", "/v1/models")]
    assert session.http_ready_verified is session.model_discovery_verified is True
    assert session.record.call_args.args[1]["loading_503"] == "NOT_OBSERVED"


def test_rehearsal_http_records_strict_loading_without_model_request(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    class Transport:
        def __init__(self, *_args: object, **_kwargs: object) -> None:
            pass

        def request(self, method: str, path: str) -> Reply:
            assert (method, path) == ("GET", "/health")
            raise InferenceError("MODEL_LOADING")

    session = object.__new__(rehearsal.GovernedRehearsalControl)
    session.config = SimpleNamespace(local_port=18080, api_key_path="TEST_KEY")
    session.loading_503_observed = False
    session.http_ready_verified = False
    session.model_discovery_verified = False
    session.remaining = Mock(return_value=6)
    session.record = Mock()
    monkeypatch.setattr(rehearsal, "HttpTransport", Transport)
    with pytest.raises(InferenceError) as error:
        session.health()
    assert error.value.code == "MODEL_LOADING"
    assert session.loading_503_observed is True
    assert session.record.call_args.args[1] == {
        "endpoint": "/health",
        "status": 503,
        "result": "MODEL_LOADING",
    }


def test_no_gcloud_or_ssh_process_is_spawned(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(
        cloud.subprocess,
        "Popen",
        Mock(side_effect=AssertionError("NO EXTERNAL PROCESS")),
    )
    safety.guest_timer_expectation()
    cloud.GCloud().scheduling_command("2030-01-01T13:05:00+00:00", "STOP")
    cloud.GCloud().clear_scheduling_command()
