"""Offline-testable S43 maintenance orchestration with immutable event receipts."""

from __future__ import annotations

import re
import time
import uuid
from collections.abc import Callable
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Protocol

from s39_p import storage
from s41_p.contracts import require

from aries.classification.contracts import digest, instant_from_json
from aries.contracts import ContractError

from .safety import GuestTimerExpectation

EVENT_SCHEMA = "s43-maintenance-event-v1"
_EVENT_NAME = re.compile(r"event-(\d{6})\.json\Z")
_TOKEN = re.compile(r"[A-Z][A-Z0-9_]{0,63}\Z")
_SESSION = re.compile(r"s43-p-maintenance-[A-Za-z0-9][A-Za-z0-9-]{0,95}\Z")
_EVENT_ID = re.compile(r"[a-f0-9]{32}\Z")
_STATES = {"TERMINATED", "PROVISIONING", "STAGING", "RUNNING", "STOPPING"}
_KINDS = {
    "START_INTENT": {"generation_calls"},
    "START_ACCEPTED": {"operation_state"},
    "BOOT_STATE": {"state"},
    "ADMIN_READINESS": {
        "observation",
        "state",
        "field_path",
        "present",
        "result",
        "deadline_seconds",
    },
    "SSH_READINESS": {"attempt", "result", "transient"},
    "WATCHDOG_STATE": {"state"},
    "GUEST_TIMER": {"state", "timer_sha256", "service_sha256"},
    "FAILURE": {"code"},
    "SHUTDOWN": {"state"},
}


def _validate_payload(kind: str, payload: dict[str, Any]) -> None:
    require(kind in _KINDS and set(payload) == _KINDS[kind], "MAINTENANCE_EVENT_INVALID")
    if kind == "START_INTENT":
        require(payload["generation_calls"] == 0, "GENERATION_FORBIDDEN")
    elif kind == "START_ACCEPTED":
        require(
            isinstance(payload["operation_state"], str)
            and bool(_TOKEN.fullmatch(payload["operation_state"])),
            "MAINTENANCE_EVENT_INVALID",
        )
    elif kind in {"BOOT_STATE", "SHUTDOWN"}:
        require(payload["state"] in _STATES, "MAINTENANCE_EVENT_INVALID")
    elif kind == "ADMIN_READINESS":
        require(
            type(payload["observation"]) is int
            and payload["observation"] > 0
            and payload["state"] == "RUNNING"
            and payload["field_path"] == "resourceStatus.scheduling.terminationTimestamp"
            and type(payload["present"]) is bool
            and isinstance(payload["result"], str)
            and bool(_TOKEN.fullmatch(payload["result"]))
            and type(payload["deadline_seconds"]) is int
            and payload["deadline_seconds"] >= 0,
            "MAINTENANCE_EVENT_INVALID",
        )
    elif kind == "SSH_READINESS":
        require(
            type(payload["attempt"]) is int
            and payload["attempt"] > 0
            and isinstance(payload["result"], str)
            and bool(_TOKEN.fullmatch(payload["result"]))
            and type(payload["transient"]) is bool,
            "MAINTENANCE_EVENT_INVALID",
        )
    elif kind == "WATCHDOG_STATE":
        require(payload["state"] in {"ALIVE", "LOST"}, "MAINTENANCE_EVENT_INVALID")
    elif kind == "GUEST_TIMER":
        require(payload["state"] == "ATTESTED", "MAINTENANCE_EVENT_INVALID")
        digest(payload["timer_sha256"])
        digest(payload["service_sha256"])
    elif kind == "FAILURE":
        require(
            isinstance(payload["code"], str) and bool(_TOKEN.fullmatch(payload["code"])),
            "MAINTENANCE_EVENT_INVALID",
        )


class AppendOnlyEventLog:
    """Ordered receipts; latest state is derived and no mutable pointer is written."""

    def __init__(self, directory: Path, session_id: str) -> None:
        require(bool(_SESSION.fullmatch(session_id)), "MAINTENANCE_SESSION_ID_INVALID")
        self.directory = storage.private(directory)
        private_root = (Path.cwd() / "data").resolve()
        require(
            self.directory.is_dir()
            and self.directory.name == session_id
            and self.directory.parent == private_root,
            "MAINTENANCE_EVENT_DIRECTORY_REQUIRED",
        )
        self.session_id = session_id

    def events(self) -> list[dict[str, Any]]:
        result: list[dict[str, Any]] = []
        identifiers: set[str] = set()
        files: list[tuple[int, Path]] = []
        for path in self.directory.glob("event-*.json"):
            match = _EVENT_NAME.fullmatch(path.name)
            if match is None:
                raise ContractError("MAINTENANCE_EVENT_NAME_INVALID")
            files.append((int(match.group(1)), path))
        for expected, (sequence, path) in enumerate(sorted(files), 1):
            require(sequence == expected, "MAINTENANCE_EVENT_SEQUENCE_INVALID")
            value = storage.unseal(path)
            require(
                set(value)
                == {"schema", "session_id", "sequence", "event_id", "kind", "at_utc", "payload"}
                and value["schema"] == EVENT_SCHEMA
                and value["session_id"] == self.session_id
                and value["sequence"] == sequence
                and isinstance(value["event_id"], str)
                and bool(_EVENT_ID.fullmatch(value["event_id"]))
                and value["event_id"] not in identifiers
                and isinstance(value["kind"], str)
                and isinstance(value["at_utc"], str)
                and isinstance(value["payload"], dict),
                "MAINTENANCE_EVENT_INVALID",
            )
            instant_from_json(value["at_utc"])
            _validate_payload(value["kind"], value["payload"])
            identifiers.add(value["event_id"])
            result.append(value)
        return result

    def append(
        self,
        kind: str,
        payload: dict[str, Any],
        *,
        event_id: str | None = None,
        at_utc: str | None = None,
    ) -> dict[str, Any]:
        require(kind != "START_INTENT", "START_INTENT_REQUIRES_ATOMIC_CLAIM")
        identifier = event_id or uuid.uuid4().hex
        require(bool(_EVENT_ID.fullmatch(identifier)), "MAINTENANCE_EVENT_ID_INVALID")
        _validate_payload(kind, payload)
        observed = at_utc or datetime.now(timezone.utc).isoformat()
        instant_from_json(observed)
        for _ in range(100):
            previous = self.events()
            require(
                all(item["event_id"] != identifier for item in previous),
                "MAINTENANCE_EVENT_DUPLICATE",
            )
            sequence = len(previous) + 1
            value = {
                "schema": EVENT_SCHEMA,
                "session_id": self.session_id,
                "sequence": sequence,
                "event_id": identifier,
                "kind": kind,
                "at_utc": observed,
                "payload": dict(payload),
            }
            target = self.directory / f"event-{sequence:06d}.json"
            try:
                storage.save(target, value)
                return value
            except ContractError:
                if not target.exists():
                    raise
                # A competing writer consumed this sequence. Reopen it before retrying.
                self.events()
        raise ContractError("MAINTENANCE_EVENT_CONTENTION")

    def claim_start_intent(
        self, *, event_id: str | None = None, at_utc: str | None = None
    ) -> dict[str, Any]:
        """Consume the session exactly once before the provider start request."""
        identifier = event_id or uuid.uuid4().hex
        require(bool(_EVENT_ID.fullmatch(identifier)), "MAINTENANCE_EVENT_ID_INVALID")
        observed = at_utc or datetime.now(timezone.utc).isoformat()
        instant_from_json(observed)
        require(not self.events(), "SESSION_START_ALREADY_CONSUMED")
        value = {
            "schema": EVENT_SCHEMA,
            "session_id": self.session_id,
            "sequence": 1,
            "event_id": identifier,
            "kind": "START_INTENT",
            "at_utc": observed,
            "payload": {"generation_calls": 0},
        }
        try:
            storage.save(self.directory / "event-000001.json", value)
        except ContractError as error:
            if (self.directory / "event-000001.json").exists():
                raise ContractError("SESSION_START_ALREADY_CONSUMED") from error
            raise
        return value

    def latest(self, kind: str | None = None) -> dict[str, Any] | None:
        values = self.events()
        if kind is not None:
            values = [value for value in values if value["kind"] == kind]
        return values[-1] if values else None


class MaintenancePort(Protocol):
    """Narrow injected boundary; implementations own cloud/SSH/shutdown details."""

    def watchdog_alive(self) -> bool: ...

    def authorization_valid(self) -> bool: ...

    def start(self) -> str: ...

    def describe_state(self) -> str: ...

    def administrative_readiness(self, observation: int) -> tuple[bool, bool, str]: ...

    def ssh_readiness(self, attempt: int) -> tuple[bool, str, bool]: ...

    def install_and_attest_timer(self) -> dict[str, Any]: ...

    def shutdown(self) -> str: ...


class MaintenanceOrchestrator:
    """One-start maintenance path; it has no classifier or generation dependency."""

    def __init__(
        self,
        port: MaintenancePort,
        events: AppendOnlyEventLog,
        *,
        deadline_utc: datetime,
        timer_expectation: GuestTimerExpectation,
        now: Callable[[], datetime] | None = None,
        sleep: Callable[[float], None] = time.sleep,
        poll_seconds: float = 1.0,
    ) -> None:
        require(deadline_utc.tzinfo is not None, "UTC_REQUIRED")
        require(poll_seconds > 0, "POLL_INTERVAL_INVALID")
        self.port = port
        self.events = events
        self.deadline_utc = deadline_utc.astimezone(timezone.utc)
        timer_expectation.validate()
        self.timer_expectation = timer_expectation
        self.now = now or (lambda: datetime.now(timezone.utc))
        self.sleep = sleep
        self.poll_seconds = poll_seconds

    def _append(self, kind: str, payload: dict[str, Any]) -> None:
        self.events.append(kind, payload, at_utc=self.now().astimezone(timezone.utc).isoformat())

    def _gate(self) -> None:
        require(self.now().astimezone(timezone.utc) < self.deadline_utc, "SESSION_DEADLINE")
        require(self.port.authorization_valid(), "MAINTENANCE_AUTHORIZATION_INVALID")
        alive = self.port.watchdog_alive()
        self._append("WATCHDOG_STATE", {"state": "ALIVE" if alive else "LOST"})
        require(alive, "WATCHDOG_LOST")

    def run(self) -> dict[str, Any]:
        require(self.events.latest("START_INTENT") is None, "SESSION_START_ALREADY_CONSUMED")
        claimed = False
        failure: ContractError | None = None
        try:
            require(self.now().astimezone(timezone.utc) < self.deadline_utc, "SESSION_DEADLINE")
            require(self.port.authorization_valid(), "MAINTENANCE_AUTHORIZATION_INVALID")
            require(self.port.watchdog_alive(), "WATCHDOG_LOST")
            self.events.claim_start_intent(at_utc=self.now().astimezone(timezone.utc).isoformat())
            claimed = True  # A start error may still mean that the provider accepted it.
            operation_state = self.port.start()
            self._append("START_ACCEPTED", {"operation_state": operation_state})
            administrative_observation = 0
            while True:
                self._gate()
                state = self.port.describe_state()
                self._append("BOOT_STATE", {"state": state})
                if state == "RUNNING":
                    administrative_observation += 1
                    ready, present, result = self.port.administrative_readiness(
                        administrative_observation
                    )
                    self._append(
                        "ADMIN_READINESS",
                        {
                            "observation": administrative_observation,
                            "state": "RUNNING",
                            "field_path": "resourceStatus.scheduling.terminationTimestamp",
                            "present": present,
                            "result": result,
                            "deadline_seconds": max(
                                0,
                                int(
                                    (
                                        self.deadline_utc - self.now().astimezone(timezone.utc)
                                    ).total_seconds()
                                ),
                            ),
                        },
                    )
                    if ready:
                        require(result == "VERIFIED" and present, "ADMIN_READINESS_INVALID")
                        break
                    require(result == "TERMINATION_TIMESTAMP_NOT_OBSERVED", result)
                else:
                    require(
                        state in {"TERMINATED", "PROVISIONING", "STAGING"},
                        "BOOT_FAILED",
                    )
                self.sleep(self.poll_seconds)
            attempt = 0
            while True:
                self._gate()
                attempt += 1
                ready, result, transient = self.port.ssh_readiness(attempt)
                self._append(
                    "SSH_READINESS",
                    {"attempt": attempt, "result": result, "transient": transient},
                )
                if ready:
                    break
                require(transient, result)
                self.sleep(self.poll_seconds)
            self._gate()
            attestation = self.port.install_and_attest_timer()
            expected = self.timer_expectation
            require(
                attestation.get("guest_timer") is True
                and attestation.get("guest_timer_contract_version") == expected.contract_version
                and attestation.get("guest_timer_on_boot_seconds") == expected.on_boot_seconds
                and attestation.get("guest_timer_sha256") == expected.timer_sha256
                and attestation.get("guest_service_sha256") == expected.service_sha256
                and type(attestation.get("guest_timer_deadline_monotonic_usec")) is int
                and attestation["guest_timer_deadline_monotonic_usec"] > 0
                and attestation["guest_timer_deadline_monotonic_usec"]
                <= expected.on_boot_seconds * 1_000_000 + 1_000_000,
                "GUEST_TIMER_ATTESTATION_MISMATCH",
            )
            self._append(
                "GUEST_TIMER",
                {
                    "state": "ATTESTED",
                    "timer_sha256": expected.timer_sha256,
                    "service_sha256": expected.service_sha256,
                },
            )
        except ContractError as error:
            failure = error
            code = str(error)
            if not _TOKEN.fullmatch(code):
                code = "MAINTENANCE_FAILED"
            try:
                self._append("FAILURE", {"code": code})
            except ContractError:
                pass  # The original storage/gate failure remains authoritative.
        finally:
            if claimed:
                state = self.port.shutdown()
                try:
                    self._append("SHUTDOWN", {"state": state})
                except ContractError:
                    if failure is None:
                        raise
                if state != "TERMINATED" and failure is None:
                    failure = ContractError("SHUTDOWN_UNCONFIRMED")
        if failure is not None:
            raise failure
        return {
            "schema": "s43-maintenance-result-v2",
            "status": "MAINTENANCE_SUCCEEDED",
            "final_state": "TERMINATED",
            "generation_calls": 0,
            "latest_event": self.events.latest(),
        }
