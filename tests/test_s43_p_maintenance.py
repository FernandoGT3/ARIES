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
        shutdown_state: str = "TERMINATED",
    ) -> None:
        self.states = iter(states or ["RUNNING"])
        self.ssh = iter(ssh or [(True, "READY", False)])
        self.watchdog = iter(watchdog) if watchdog is not None else None
        self.shutdown_state = shutdown_state
        self.starts = 0
        self.shutdowns = 0
        self.generation_calls = 0
        self.installs = 0

    def watchdog_alive(self) -> bool:
        if self.watchdog is None:
            return True
        return next(self.watchdog, False)

    def start(self) -> str:
        self.starts += 1
        return "RUNNING"

    def describe_state(self) -> str:
        return next(self.states)

    def ssh_readiness(self, attempt: int) -> tuple[bool, str, bool]:
        del attempt
        return next(self.ssh)

    def install_and_attest_timer(self) -> tuple[str, str]:
        self.installs += 1
        return "1" * 64, "2" * 64

    def shutdown(self) -> str:
        self.shutdowns += 1
        return self.shutdown_state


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
