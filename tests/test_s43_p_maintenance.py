"""Regression tests for the actual S43 protected-maintenance orchestration path."""

from __future__ import annotations

import multiprocessing
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "extensions"))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "experimental"))

from s39_p import storage
from s42_p import cloud
from s43_p import safety
from s43_p.maintenance import AppendOnlyEventLog, MaintenanceOrchestrator

from aries.contracts import ContractError

SESSION = "s43-p-maintenance-test-append-only"


class Clock:
    def __init__(self) -> None:
        self.value = datetime(2030, 1, 1, tzinfo=timezone.utc)

    def now(self) -> datetime:
        return self.value

    def sleep(self, seconds: float) -> None:
        self.value += timedelta(seconds=seconds)


class Port:
    def __init__(
        self,
        *,
        states: list[str] | None = None,
        ssh: list[tuple[bool, str, bool]] | None = None,
        watchdog: list[bool] | None = None,
        authorization: list[bool] | None = None,
        administrative: list[tuple[bool, bool, str]] | None = None,
        shutdown_state: str = "TERMINATED",
        timer_changes: dict[str, Any] | None = None,
        install_failure: str | None = None,
    ) -> None:
        self.states = iter(states or ["RUNNING"])
        self.ssh = iter(ssh or [(True, "READY", False)])
        self.watchdog = iter(watchdog) if watchdog is not None else None
        self.authorization = iter(authorization) if authorization is not None else None
        self.administrative = iter(administrative or [(True, True, "VERIFIED")])
        self.shutdown_state = shutdown_state
        self.timer_changes = timer_changes or {}
        self.install_failure = install_failure
        self.starts = 0
        self.shutdowns = 0
        self.generation_calls = 0
        self.installs = 0

    def watchdog_alive(self) -> bool:
        if self.watchdog is None:
            return True
        return next(self.watchdog, False)

    def authorization_valid(self) -> bool:
        if self.authorization is None:
            return True
        return next(self.authorization, False)

    def start(self) -> str:
        self.starts += 1
        return "RUNNING"

    def describe_state(self) -> str:
        return next(self.states)

    def administrative_readiness(self, observation: int) -> tuple[bool, bool, str]:
        assert observation > 0
        return next(self.administrative)

    def ssh_readiness(self, attempt: int) -> tuple[bool, str, bool]:
        del attempt
        return next(self.ssh)

    def install_and_attest_timer(self) -> dict[str, Any]:
        self.installs += 1
        if self.install_failure is not None:
            raise ContractError(self.install_failure)
        expected = safety.guest_timer_expectation()
        value = {
            "guest_timer": True,
            "guest_timer_contract_version": expected.contract_version,
            "guest_timer_on_boot_seconds": expected.on_boot_seconds,
            "guest_timer_sha256": expected.timer_sha256,
            "guest_service_sha256": expected.service_sha256,
            "guest_timer_deadline_monotonic_usec": 3_300_000_000,
        }
        value.update(self.timer_changes)
        return value

    def shutdown(self) -> str:
        self.shutdowns += 1
        return self.shutdown_state


class GuardedPort(Port):
    def __init__(
        self,
        plan: safety.ShutdownPlan,
        payloads: list[dict[str, Any]],
        **kwargs: Any,
    ) -> None:
        super().__init__(states=["RUNNING"] * len(payloads), **kwargs)
        self.plan = plan
        self.payloads = iter(payloads)
        self.guard = safety.AdministrativeShutdownGuard()

    def administrative_readiness(self, observation: int) -> tuple[bool, bool, str]:
        assert observation > 0
        value = next(self.payloads)
        try:
            self.guard.verify_configured(value, self.plan, running=True)
        except ContractError as error:
            code = str(error)
            if code in {
                "TERMINATION_TIMESTAMP_NOT_OBSERVED",
                "TERMINATION_TIMESTAMP_INVALID",
                "TERMINATION_TIMESTAMP_MISMATCH",
            }:
                return False, safety.termination_timestamp_present(value), code
            raise
        return True, True, "VERIFIED"


def administrative_instance(
    plan: safety.ShutdownPlan, timestamp: object = "EXPECTED"
) -> dict[str, Any]:
    value: dict[str, Any] = {
        "name": cloud.INSTANCE,
        "id": cloud.INSTANCE_ID,
        "selfLink": cloud.RESOURCE,
        "zone": f"{cloud.BASE}/zones/{cloud.ZONE}",
        "status": "RUNNING",
        "scheduling": {
            "automaticRestart": True,
            "onHostMaintenance": "MIGRATE",
            "provisioningModel": "STANDARD",
            "terminationTime": plan.termination_time_utc,
            "instanceTerminationAction": "STOP",
        },
    }
    if timestamp != "ABSENT":
        value["resourceStatus"] = {
            "scheduling": {
                "terminationTimestamp": (
                    plan.termination_time_utc if timestamp == "EXPECTED" else timestamp
                )
            }
        }
    return value


@pytest.fixture
def shutdown_plan() -> safety.ShutdownPlan:
    terminated: dict[str, Any] = {
        "name": cloud.INSTANCE,
        "id": cloud.INSTANCE_ID,
        "selfLink": cloud.RESOURCE,
        "zone": f"{cloud.BASE}/zones/{cloud.ZONE}",
        "status": "TERMINATED",
        "scheduling": {
            "automaticRestart": True,
            "onHostMaintenance": "MIGRATE",
            "provisioningModel": "STANDARD",
        },
    }
    return safety.prepare_shutdown_plan(
        terminated,
        prepared_at_utc="2030-01-01T00:00:00Z",
        start_not_before_utc="2030-01-01T00:00:00Z",
        termination_time_utc="2030-01-01T01:00:00Z",
        shutdown_reserve_seconds=300,
        authorization_reference="TEST_ONLY",
    )


@pytest.fixture
def event_log(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> AppendOnlyEventLog:
    monkeypatch.chdir(tmp_path)
    directory = tmp_path / "data" / SESSION
    directory.mkdir(parents=True)
    return AppendOnlyEventLog(directory, SESSION)


def orchestrator(port: Port, events: AppendOnlyEventLog, clock: Clock) -> MaintenanceOrchestrator:
    return MaintenanceOrchestrator(
        port,
        events,
        deadline_utc=clock.now() + timedelta(seconds=30),
        timer_expectation=safety.guest_timer_expectation(),
        now=clock.now,
        sleep=clock.sleep,
    )


def test_staging_to_running_to_ssh_ready_uses_unique_ordered_receipts(
    event_log: AppendOnlyEventLog,
) -> None:
    clock = Clock()
    port = Port(states=["STAGING", "STAGING", "RUNNING"])
    result = orchestrator(port, event_log, clock).run()
    values = event_log.events()
    boot = [value for value in values if value["kind"] == "BOOT_STATE"]
    assert [value["payload"]["state"] for value in boot] == ["STAGING", "STAGING", "RUNNING"]
    assert [value["sequence"] for value in values] == list(range(1, len(values) + 1))
    assert sorted(path.name for path in event_log.directory.glob("event-*.json")) == [
        f"event-{sequence:06d}.json" for sequence in range(1, len(values) + 1)
    ]
    assert result["generation_calls"] == port.generation_calls == 0
    assert result["final_state"] == "TERMINATED"
    assert port.starts == port.shutdowns == port.installs == 1


def test_administrative_readiness_waits_for_nested_timestamp_before_ssh(
    event_log: AppendOnlyEventLog,
    shutdown_plan: safety.ShutdownPlan,
) -> None:
    clock = Clock()
    port = GuardedPort(
        shutdown_plan,
        [
            administrative_instance(shutdown_plan, "ABSENT"),
            administrative_instance(shutdown_plan),
        ],
    )
    result = orchestrator(port, event_log, clock).run()
    readiness = [
        value["payload"] for value in event_log.events() if value["kind"] == "ADMIN_READINESS"
    ]
    assert [value["result"] for value in readiness] == [
        "TERMINATION_TIMESTAMP_NOT_OBSERVED",
        "VERIFIED",
    ]
    assert [value["present"] for value in readiness] == [False, True]
    assert result["generation_calls"] == port.generation_calls == 0
    assert port.starts == port.shutdowns == port.installs == 1


def test_missing_administrative_timestamp_until_deadline_never_opens_ssh(
    event_log: AppendOnlyEventLog,
    shutdown_plan: safety.ShutdownPlan,
) -> None:
    clock = Clock()
    port = GuardedPort(
        shutdown_plan,
        [administrative_instance(shutdown_plan, "ABSENT") for _ in range(40)],
        ssh=[(True, "READY", False)],
    )
    with pytest.raises(ContractError, match="SESSION_DEADLINE"):
        orchestrator(port, event_log, clock).run()
    assert port.starts == port.shutdowns == 1
    assert port.installs == port.generation_calls == 0
    assert not any(value["kind"] == "SSH_READINESS" for value in event_log.events())
    assert event_log.latest("SHUTDOWN")["payload"]["state"] == "TERMINATED"


@pytest.mark.parametrize(
    ("timestamp", "code"),
    [
        ("2030-01-01T01:01:00Z", "TERMINATION_TIMESTAMP_MISMATCH"),
        ("not-a-time", "TERMINATION_TIMESTAMP_INVALID"),
    ],
)
def test_invalid_or_divergent_administrative_timestamp_fails_permanently(
    event_log: AppendOnlyEventLog,
    shutdown_plan: safety.ShutdownPlan,
    timestamp: str,
    code: str,
) -> None:
    clock = Clock()
    port = GuardedPort(
        shutdown_plan,
        [administrative_instance(shutdown_plan, timestamp)],
    )
    with pytest.raises(ContractError, match=code):
        orchestrator(port, event_log, clock).run()
    receipt = event_log.latest("ADMIN_READINESS")["payload"]
    assert receipt["result"] == code and receipt["present"] is True
    assert port.starts == port.shutdowns == 1
    assert port.installs == port.generation_calls == 0
    assert not any(value["kind"] == "SSH_READINESS" for value in event_log.events())


def test_watchdog_loss_during_administrative_polling_stops_without_ssh(
    event_log: AppendOnlyEventLog,
    shutdown_plan: safety.ShutdownPlan,
) -> None:
    clock = Clock()
    port = GuardedPort(
        shutdown_plan,
        [administrative_instance(shutdown_plan, "ABSENT")],
        watchdog=[True, True, False],
    )
    with pytest.raises(ContractError, match="WATCHDOG_LOST"):
        orchestrator(port, event_log, clock).run()
    assert port.starts == port.shutdowns == 1
    assert port.installs == port.generation_calls == 0
    assert not any(value["kind"] == "SSH_READINESS" for value in event_log.events())


def test_authorization_revocation_during_administrative_polling_stops_without_ssh(
    event_log: AppendOnlyEventLog,
    shutdown_plan: safety.ShutdownPlan,
) -> None:
    clock = Clock()
    port = GuardedPort(
        shutdown_plan,
        [administrative_instance(shutdown_plan, "ABSENT")],
        authorization=[True, True, False],
    )
    with pytest.raises(ContractError, match="MAINTENANCE_AUTHORIZATION_INVALID"):
        orchestrator(port, event_log, clock).run()
    assert port.starts == port.shutdowns == 1
    assert port.installs == port.generation_calls == 0
    assert not any(value["kind"] == "SSH_READINESS" for value in event_log.events())


def test_admin_readiness_receipt_rejects_arbitrary_or_sensitive_payload(
    event_log: AppendOnlyEventLog,
) -> None:
    with pytest.raises(ContractError, match="MAINTENANCE_EVENT_INVALID"):
        event_log.append(
            "ADMIN_READINESS",
            {
                "observation": 1,
                "state": "RUNNING",
                "field_path": "resourceStatus.scheduling.terminationTimestamp",
                "present": False,
                "result": "TERMINATION_TIMESTAMP_NOT_OBSERVED",
                "deadline_seconds": 10,
                "raw_payload": "secret",
            },
        )


def test_resume_derives_next_sequence_and_latest_without_pointer(
    event_log: AppendOnlyEventLog,
) -> None:
    first = event_log.append(
        "BOOT_STATE", {"state": "STAGING"}, event_id="1" * 32, at_utc="2030-01-01T00:00:00Z"
    )
    reopened = AppendOnlyEventLog(event_log.directory, SESSION)
    second = reopened.append(
        "BOOT_STATE", {"state": "RUNNING"}, event_id="2" * 32, at_utc="2030-01-01T00:00:01Z"
    )
    assert first["sequence"] == 1 and second["sequence"] == 2
    assert reopened.latest("BOOT_STATE") == second
    assert not (event_log.directory / "latest-boot-state.json").exists()


def test_duplicate_identifier_is_explicit(event_log: AppendOnlyEventLog) -> None:
    event_log.append("BOOT_STATE", {"state": "STAGING"}, event_id="a" * 32)
    with pytest.raises(ContractError, match="MAINTENANCE_EVENT_DUPLICATE"):
        event_log.append("BOOT_STATE", {"state": "RUNNING"}, event_id="a" * 32)


def test_start_intent_is_an_atomic_single_use_claim(event_log: AppendOnlyEventLog) -> None:
    claim = event_log.claim_start_intent(event_id="d" * 32, at_utc="2030-01-01T00:00:00Z")
    assert claim["sequence"] == 1
    assert claim["payload"] == {"generation_calls": 0}
    with pytest.raises(ContractError, match="SESSION_START_ALREADY_CONSUMED"):
        event_log.claim_start_intent(event_id="e" * 32)
    with pytest.raises(ContractError, match="START_INTENT_REQUIRES_ATOMIC_CLAIM"):
        event_log.append("START_INTENT", {"generation_calls": 0})


def test_write_failure_is_not_silently_lost(
    event_log: AppendOnlyEventLog, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(
        storage,
        "save",
        lambda *_args, **_kwargs: (_ for _ in ()).throw(ContractError("TEST_WRITE_FAILED")),
    )
    with pytest.raises(ContractError, match="TEST_WRITE_FAILED"):
        event_log.append("BOOT_STATE", {"state": "STAGING"})
    assert event_log.events() == []


def test_orchestrator_storage_failure_after_start_still_shuts_down(
    event_log: AppendOnlyEventLog, monkeypatch: pytest.MonkeyPatch
) -> None:
    original = storage.save
    failed = False

    def fail_boot_once(path: Path, value: dict[str, Any]) -> None:
        nonlocal failed
        if value.get("kind") == "BOOT_STATE" and not failed:
            failed = True
            raise ContractError("TEST_WRITE_FAILED")
        original(path, value)

    monkeypatch.setattr(storage, "save", fail_boot_once)
    clock = Clock()
    port = Port()
    with pytest.raises(ContractError, match="TEST_WRITE_FAILED"):
        orchestrator(port, event_log, clock).run()
    assert port.starts == port.shutdowns == 1
    assert event_log.latest("SHUTDOWN")["payload"]["state"] == "TERMINATED"


def _append_in_process(directory: str, event_id: str, barrier: Any) -> None:
    barrier.wait()
    AppendOnlyEventLog(Path(directory), SESSION).append(
        "BOOT_STATE", {"state": "STAGING"}, event_id=event_id
    )


def test_concurrent_processes_allocate_distinct_sequences(event_log: AppendOnlyEventLog) -> None:
    context = multiprocessing.get_context("fork")
    barrier = context.Barrier(2)
    processes = [
        context.Process(
            target=_append_in_process,
            args=(str(event_log.directory), character * 32, barrier),
        )
        for character in ("b", "c")
    ]
    for process in processes:
        process.start()
    for process in processes:
        process.join(5)
        assert process.exitcode == 0
    values = event_log.events()
    assert [value["sequence"] for value in values] == [1, 2]
    assert {value["event_id"] for value in values} == {"b" * 32, "c" * 32}


def test_deadline_aborts_and_still_confirms_shutdown(event_log: AppendOnlyEventLog) -> None:
    clock = Clock()
    port = Port(states=["STAGING"] * 40)
    runner = MaintenanceOrchestrator(
        port,
        event_log,
        deadline_utc=clock.now() + timedelta(seconds=2),
        timer_expectation=safety.guest_timer_expectation(),
        now=clock.now,
        sleep=clock.sleep,
    )
    with pytest.raises(ContractError, match="SESSION_DEADLINE"):
        runner.run()
    assert port.starts == port.shutdowns == 1
    assert event_log.latest()["payload"]["state"] == "TERMINATED"


def test_watchdog_loss_aborts_before_ssh_and_no_second_start(
    event_log: AppendOnlyEventLog,
) -> None:
    clock = Clock()
    port = Port(states=["STAGING"], watchdog=[True, False])
    runner = orchestrator(port, event_log, clock)
    with pytest.raises(ContractError, match="WATCHDOG_LOST"):
        runner.run()
    assert port.starts == port.shutdowns == 1
    assert not any(value["kind"] == "SSH_READINESS" for value in event_log.events())
    with pytest.raises(ContractError, match="SESSION_START_ALREADY_CONSUMED"):
        runner.run()
    assert port.starts == port.shutdowns == 1


def test_permanent_ssh_failure_aborts_before_guest_change(event_log: AppendOnlyEventLog) -> None:
    clock = Clock()
    port = Port(ssh=[(False, "SSH_ACCESS_DENIED", False)])
    with pytest.raises(ContractError, match="SSH_ACCESS_DENIED"):
        orchestrator(port, event_log, clock).run()
    assert port.installs == port.generation_calls == 0
    assert port.shutdowns == 1


@pytest.mark.parametrize(
    "timer_changes",
    [
        {"guest_timer_sha256": "0" * 64},
        {"guest_service_sha256": "0" * 64},
        {"guest_timer": False},
        {"guest_timer_deadline_monotonic_usec": 0},
        {"guest_timer_deadline_monotonic_usec": 3_301_000_001},
    ],
)
def test_timer_mismatch_disabled_or_bad_deadline_fails_closed(
    event_log: AppendOnlyEventLog, timer_changes: dict[str, Any]
) -> None:
    clock = Clock()
    port = Port(timer_changes=timer_changes)
    with pytest.raises(ContractError, match="GUEST_TIMER_ATTESTATION_MISMATCH"):
        orchestrator(port, event_log, clock).run()
    assert port.installs == port.shutdowns == 1
    assert event_log.latest("GUEST_TIMER") is None


def test_initially_absent_timer_is_installed_then_attested(event_log: AppendOnlyEventLog) -> None:
    clock = Clock()
    port = Port()
    assert port.installs == 0
    result = orchestrator(port, event_log, clock).run()
    assert port.installs == 1
    assert result["status"] == "MAINTENANCE_SUCCEEDED"
    assert event_log.latest("GUEST_TIMER")["payload"]["state"] == "ATTESTED"


def test_installation_failure_still_shuts_down(event_log: AppendOnlyEventLog) -> None:
    clock = Clock()
    port = Port(install_failure="GUEST_TIMER_INSTALL_FAILED")
    with pytest.raises(ContractError, match="GUEST_TIMER_INSTALL_FAILED"):
        orchestrator(port, event_log, clock).run()
    assert port.shutdowns == 1


def test_revoked_maintenance_approval_is_reopened_after_start(
    event_log: AppendOnlyEventLog,
) -> None:
    clock = Clock()
    port = Port(authorization=[True, False])
    with pytest.raises(ContractError, match="MAINTENANCE_AUTHORIZATION_INVALID"):
        orchestrator(port, event_log, clock).run()
    assert port.starts == port.shutdowns == 1
    assert event_log.latest("BOOT_STATE") is None


def test_event_directory_must_be_the_unique_session_path(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.chdir(tmp_path)
    wrong = tmp_path / "data" / "other" / SESSION
    wrong.mkdir(parents=True)
    with pytest.raises(ContractError, match="MAINTENANCE_EVENT_DIRECTORY_REQUIRED"):
        AppendOnlyEventLog(wrong, SESSION)


def test_unconfirmed_shutdown_is_not_success(event_log: AppendOnlyEventLog) -> None:
    clock = Clock()
    port = Port(shutdown_state="STOPPING")
    with pytest.raises(ContractError, match="SHUTDOWN_UNCONFIRMED"):
        orchestrator(port, event_log, clock).run()
    assert event_log.latest("SHUTDOWN")["payload"]["state"] == "STOPPING"


def test_sensitive_or_unknown_event_payload_is_rejected(event_log: AppendOnlyEventLog) -> None:
    with pytest.raises(ContractError, match="MAINTENANCE_EVENT_INVALID"):
        event_log.append("BOOT_STATE", {"state": "STAGING", "stderr": "secret"})
    with pytest.raises(ContractError, match="MAINTENANCE_EVENT_INVALID"):
        event_log.append("FAILURE", {"code": "raw command output"})
