"""Pure preparation and validation for independent S43-P shutdown controls."""

from __future__ import annotations

from dataclasses import asdict, dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, cast

from s41_p.contracts import number, require
from s42_p.cloud import INSTANCE_ID, RESOURCE, GCloud, identity

from aries.classification.contracts import digest, instant_from_json
from aries.contracts import ContractError
from aries.extraction.workflow import file_hash
from aries.preprocessing.contracts import fingerprint

SCHEMA = "s43-independent-shutdown-v1"
APPROVAL_SCHEMA = "s43-independent-shutdown-approval-v1"
RECOVERY_SCHEMA = "s43-expired-scheduling-recovery-v1"
RECOVERY_APPROVAL_SCHEMA = "s43-expired-scheduling-recovery-approval-v1"
GUEST_CONTRACT_VERSION = "s43-guest-timer-v1"
GUEST_TIMER_NAME = "aries-session-stop.timer"
GUEST_SERVICE_NAME = "aries-session-stop.service"
GUEST_TIMER_ON_BOOT_SECONDS = 3300
MAX_SESSION_SECONDS = 3600
MIN_SESSION_SECONDS = 30
MAX_PROVIDER_WINDOW_SECONDS = 120 * 24 * 60 * 60
MIN_SHUTDOWN_RESERVE_SECONDS = 60
MAX_SHUTDOWN_RESERVE_SECONDS = 300
PROVIDER_DELAY_SECONDS = 30
MIN_TERMINATION_CONFIRMATION_MARGIN_SECONDS = 60


def _utc(value: str) -> datetime:
    parsed = instant_from_json(value)
    require(parsed.utcoffset() == timedelta(0), "UTC_REQUIRED")
    return parsed.astimezone(timezone.utc)


def _root() -> Path:
    return Path(__file__).resolve().parents[2]


def _unit_paths() -> tuple[Path, Path]:
    directory = _root() / "aries-gcp-endpoint" / "guest" / "systemd"
    return directory / GUEST_TIMER_NAME, directory / GUEST_SERVICE_NAME


def _unit_lines(path: Path) -> set[str]:
    require(path.is_file() and not path.is_symlink(), "GUEST_UNIT_MISSING")
    return {
        line.strip()
        for line in path.read_text(encoding="utf-8").splitlines()
        if line.strip() and not line.lstrip().startswith("#")
    }


@dataclass(frozen=True)
class GuestTimerExpectation:
    contract_version: str
    timer_name: str
    service_name: str
    on_boot_seconds: int
    timer_sha256: str
    service_sha256: str

    def validate(self) -> None:
        require(
            self.contract_version == GUEST_CONTRACT_VERSION
            and self.timer_name == GUEST_TIMER_NAME
            and self.service_name == GUEST_SERVICE_NAME
            and self.on_boot_seconds == GUEST_TIMER_ON_BOOT_SECONDS,
            "GUEST_TIMER_CONTRACT_MISMATCH",
        )
        digest(self.timer_sha256)
        digest(self.service_sha256)

    def to_mapping(self) -> dict[str, Any]:
        self.validate()
        return asdict(self)


def guest_timer_expectation() -> GuestTimerExpectation:
    timer, service = _unit_paths()
    timer_lines = _unit_lines(timer)
    service_lines = _unit_lines(service)
    require(
        {
            "[Timer]",
            "OnBootSec=55min",
            "AccuracySec=1s",
            "RandomizedDelaySec=0",
            "Persistent=false",
            f"Unit={GUEST_SERVICE_NAME}",
            "[Install]",
            "WantedBy=timers.target",
        }.issubset(timer_lines),
        "GUEST_TIMER_UNIT_INVALID",
    )
    require(
        {
            "[Service]",
            "Type=oneshot",
            "ExecStart=/usr/bin/systemctl poweroff",
        }.issubset(service_lines),
        "GUEST_TIMER_SERVICE_INVALID",
    )
    expectation = GuestTimerExpectation(
        GUEST_CONTRACT_VERSION,
        GUEST_TIMER_NAME,
        GUEST_SERVICE_NAME,
        GUEST_TIMER_ON_BOOT_SECONDS,
        file_hash(timer),
        file_hash(service),
    )
    expectation.validate()
    return expectation


@dataclass(frozen=True)
class SchedulingEvidence:
    state: str
    scheduling_sha256: str
    baseline_sha256: str
    termination_time: str | None
    termination_action: str | None
    max_run_duration: Any
    termination_timestamp: str | None


def termination_timestamp_present(value: dict[str, Any]) -> bool:
    """Report only field presence at the documented REST path; never return its value."""
    resource_status = value.get("resourceStatus")
    if not isinstance(resource_status, dict):
        return False
    resource_scheduling = resource_status.get("scheduling")
    return isinstance(resource_scheduling, dict) and "terminationTimestamp" in resource_scheduling


def scheduling_evidence(value: dict[str, Any]) -> SchedulingEvidence:
    state = identity(value)
    raw_scheduling = value.get("scheduling")
    require(isinstance(raw_scheduling, dict), "SCHEDULING_INVALID")
    scheduling = cast(dict[str, Any], raw_scheduling)
    termination_time = scheduling.get("terminationTime")
    action = scheduling.get("instanceTerminationAction")
    max_run_duration = scheduling.get("maxRunDuration")
    require(termination_time is None or isinstance(termination_time, str), "SCHEDULING_INVALID")
    require(action is None or isinstance(action, str), "SCHEDULING_INVALID")
    baseline = dict(scheduling)
    for key in ("terminationTime", "instanceTerminationAction", "maxRunDuration"):
        baseline.pop(key, None)
    resource_status = value.get("resourceStatus")
    if resource_status is None:
        timestamp = None
    else:
        require(isinstance(resource_status, dict), "TERMINATION_TIMESTAMP_INVALID")
        resource_scheduling = resource_status.get("scheduling")
        if resource_scheduling is None:
            timestamp = None
        else:
            require(
                isinstance(resource_scheduling, dict),
                "TERMINATION_TIMESTAMP_INVALID",
            )
            timestamp = resource_scheduling.get("terminationTimestamp")
            require(
                timestamp is None or isinstance(timestamp, str),
                "TERMINATION_TIMESTAMP_INVALID",
            )
    return SchedulingEvidence(
        state,
        fingerprint(scheduling),
        fingerprint(baseline),
        termination_time,
        action,
        max_run_duration,
        timestamp,
    )


@dataclass(frozen=True)
class ShutdownPlan:
    schema: str
    resource: str
    instance_id: str
    prepared_at_utc: str
    start_not_before_utc: str
    termination_time_utc: str
    planned_stop_utc: str
    session_seconds: int
    shutdown_reserve_seconds: int
    provider_delay_seconds: int
    termination_action: str
    previous_scheduling_sha256: str
    baseline_scheduling_sha256: str
    authorization_reference: str
    guest_timer: dict[str, Any]

    def validate(self, now: datetime | None = None) -> None:
        require(
            self.schema == SCHEMA and self.resource == RESOURCE and self.instance_id == INSTANCE_ID,
            "SHUTDOWN_PLAN_IDENTITY_MISMATCH",
        )
        prepared = _utc(self.prepared_at_utc)
        start = _utc(self.start_not_before_utc)
        termination = _utc(self.termination_time_utc)
        stop = _utc(self.planned_stop_utc)
        require(prepared <= start < stop < termination, "SHUTDOWN_PLAN_TIME_ORDER")
        require(
            int((termination - start).total_seconds()) == self.session_seconds
            and int((termination - stop).total_seconds()) == self.shutdown_reserve_seconds,
            "SHUTDOWN_PLAN_TIME_MISMATCH",
        )
        require(
            type(self.session_seconds) is int
            and MIN_SESSION_SECONDS <= self.session_seconds <= MAX_SESSION_SECONDS
            and type(self.shutdown_reserve_seconds) is int
            and MIN_SHUTDOWN_RESERVE_SECONDS
            <= self.shutdown_reserve_seconds
            <= MAX_SHUTDOWN_RESERVE_SECONDS
            and self.session_seconds > self.shutdown_reserve_seconds
            and self.provider_delay_seconds == PROVIDER_DELAY_SECONDS
            and self.shutdown_reserve_seconds > self.provider_delay_seconds,
            "SHUTDOWN_PLAN_WINDOW_INVALID",
        )
        require(self.termination_action == "STOP", "TERMINATION_ACTION_FORBIDDEN")
        digest(self.previous_scheduling_sha256)
        digest(self.baseline_scheduling_sha256)
        require(
            isinstance(self.authorization_reference, str)
            and bool(self.authorization_reference.strip()),
            "SHUTDOWN_AUTHORIZATION_REFERENCE_REQUIRED",
        )
        expectation = GuestTimerExpectation(**self.guest_timer)
        expectation.validate()
        require(expectation == guest_timer_expectation(), "GUEST_TIMER_ARTIFACT_MISMATCH")
        if now is not None:
            current = now.astimezone(timezone.utc)
            require(current >= prepared, "SHUTDOWN_PLAN_NOT_YET_VALID")
            require(current < termination, "SHUTDOWN_PLAN_EXPIRED")

    @property
    def sha256(self) -> str:
        self.validate()
        return fingerprint(asdict(self))


@dataclass(frozen=True)
class SchedulingRecoveryPlan:
    """Explicit transition from one consumed, expired scheduling protection."""

    schema: str
    resource: str
    instance_id: str
    prepared_at_utc: str
    expired_termination_time_utc: str
    consumed_shutdown_plan_sha256: str
    observed_scheduling_sha256: str
    baseline_scheduling_sha256: str
    authorization_reference: str

    def validate(self, now: datetime | None = None) -> None:
        require(
            self.schema == RECOVERY_SCHEMA
            and self.resource == RESOURCE
            and self.instance_id == INSTANCE_ID,
            "RECOVERY_PLAN_IDENTITY_MISMATCH",
        )
        prepared = _utc(self.prepared_at_utc)
        expired = _utc(self.expired_termination_time_utc)
        require(expired <= prepared, "RECOVERY_SCHEDULING_NOT_EXPIRED")
        for value in (
            self.consumed_shutdown_plan_sha256,
            self.observed_scheduling_sha256,
            self.baseline_scheduling_sha256,
        ):
            digest(value)
        require(bool(self.authorization_reference.strip()), "RECOVERY_AUTHORIZATION_REQUIRED")
        if now is not None:
            current = now.astimezone(timezone.utc)
            require(current >= prepared and current >= expired, "RECOVERY_PLAN_NOT_YET_VALID")

    @property
    def sha256(self) -> str:
        self.validate()
        return fingerprint(asdict(self))


def prepare_scheduling_recovery(
    value: dict[str, Any],
    consumed_plan: ShutdownPlan,
    *,
    prepared_at_utc: str,
    authorization_reference: str,
) -> SchedulingRecoveryPlan:
    consumed_plan.validate()
    evidence = scheduling_evidence(value)
    require(evidence.state == "TERMINATED", "RECOVERY_ACTIVE_INSTANCE_FORBIDDEN")
    require(
        evidence.termination_time is not None
        and _utc(evidence.termination_time) == _utc(consumed_plan.termination_time_utc)
        and evidence.termination_action == "STOP"
        and evidence.max_run_duration is None
        and evidence.baseline_sha256 == consumed_plan.baseline_scheduling_sha256,
        "RECOVERY_CONSUMED_PLAN_MISMATCH",
    )
    plan = SchedulingRecoveryPlan(
        RECOVERY_SCHEMA,
        RESOURCE,
        INSTANCE_ID,
        prepared_at_utc,
        consumed_plan.termination_time_utc,
        consumed_plan.sha256,
        evidence.scheduling_sha256,
        evidence.baseline_sha256,
        authorization_reference,
    )
    plan.validate()
    return plan


def validate_recovery_authorization(
    value: dict[str, Any], plan: SchedulingRecoveryPlan, now: datetime
) -> None:
    require(
        set(value)
        == {
            "schema",
            "recovery_plan_sha256",
            "approved_by",
            "reference",
            "expires_at",
            "revoked",
            "allow_clear_expired_scheduling",
        },
        "RECOVERY_AUTHORIZATION_INVALID",
    )
    plan.validate(now)
    require(
        value["schema"] == RECOVERY_APPROVAL_SCHEMA
        and value["recovery_plan_sha256"] == plan.sha256
        and value["reference"] == plan.authorization_reference
        and value["revoked"] is False
        and value["allow_clear_expired_scheduling"] is True
        and isinstance(value["approved_by"], str)
        and bool(value["approved_by"].strip())
        and now.astimezone(timezone.utc) < _utc(value["expires_at"]),
        "RECOVERY_AUTHORIZATION_INVALID",
    )


def prepare_shutdown_plan(
    value: dict[str, Any],
    *,
    prepared_at_utc: str,
    start_not_before_utc: str,
    termination_time_utc: str,
    shutdown_reserve_seconds: int,
    authorization_reference: str,
) -> ShutdownPlan:
    evidence = scheduling_evidence(value)
    require(evidence.state == "TERMINATED", "INSTANCE_MUST_BE_TERMINATED")
    require(
        evidence.termination_time is None
        and evidence.termination_action is None
        and evidence.max_run_duration is None,
        "PREEXISTING_SCHEDULING_REVIEW_REQUIRED",
    )
    start = _utc(start_not_before_utc)
    termination = _utc(termination_time_utc)
    session_seconds = int((termination - start).total_seconds())
    stop = termination - timedelta(seconds=shutdown_reserve_seconds)
    plan = ShutdownPlan(
        SCHEMA,
        RESOURCE,
        INSTANCE_ID,
        prepared_at_utc,
        start_not_before_utc,
        termination_time_utc,
        stop.isoformat(),
        session_seconds,
        shutdown_reserve_seconds,
        PROVIDER_DELAY_SECONDS,
        "STOP",
        evidence.scheduling_sha256,
        evidence.baseline_sha256,
        authorization_reference,
        guest_timer_expectation().to_mapping(),
    )
    plan.validate()
    return plan


def validate_maintenance_window(plan: ShutdownPlan, maximum_vm_seconds: int) -> None:
    """Keep provider start tolerance and a local confirmation margin inside the ceiling."""
    plan.validate()
    require(
        type(maximum_vm_seconds) is int
        and maximum_vm_seconds > 0
        and plan.session_seconds
        + plan.provider_delay_seconds
        + MIN_TERMINATION_CONFIRMATION_MARGIN_SECONDS
        <= maximum_vm_seconds,
        "MAINTENANCE_WINDOW_MARGIN_REQUIRED",
    )


def validate_authorization(value: dict[str, Any], plan: ShutdownPlan, now: datetime) -> None:
    require(
        set(value)
        == {
            "schema",
            "plan_sha256",
            "approved_by",
            "reference",
            "expires_at",
            "revoked",
            "allow_set_scheduling",
            "allow_start",
            "allow_stop",
            "maximum_cost_usd",
        },
        "SHUTDOWN_AUTHORIZATION_INVALID",
    )
    require(now.tzinfo is not None and now.utcoffset() is not None, "UTC_REQUIRED")
    plan.validate(now)
    number(value["maximum_cost_usd"], positive=True)
    require(
        value["schema"] == APPROVAL_SCHEMA
        and value["plan_sha256"] == plan.sha256
        and value["reference"] == plan.authorization_reference
        and value["revoked"] is False
        and value["allow_set_scheduling"] is True
        and value["allow_start"] is True
        and value["allow_stop"] is True
        and now.astimezone(timezone.utc) < _utc(value["expires_at"])
        and _utc(value["expires_at"]) >= _utc(plan.termination_time_utc)
        and all(
            isinstance(value[key], str) and bool(value[key].strip())
            for key in ("approved_by", "reference")
        ),
        "SHUTDOWN_AUTHORIZATION_INVALID",
    )


class AdministrativeShutdownGuard:
    """Build commands only after offline evidence checks; never executes them."""

    def __init__(self, cloud: GCloud | None = None) -> None:
        self.cloud = cloud or GCloud()

    def application_command(
        self,
        value: dict[str, Any],
        plan: ShutdownPlan,
        authorization: dict[str, Any],
        now: datetime,
    ) -> list[str]:
        validate_authorization(authorization, plan, now)
        remaining = (_utc(plan.termination_time_utc) - now.astimezone(timezone.utc)).total_seconds()
        require(
            MIN_SESSION_SECONDS <= remaining <= MAX_PROVIDER_WINDOW_SECONDS,
            "PROVIDER_TERMINATION_WINDOW_INVALID",
        )
        evidence = scheduling_evidence(value)
        require(evidence.state == "TERMINATED", "INSTANCE_MUST_BE_TERMINATED")
        require(
            evidence.scheduling_sha256 == plan.previous_scheduling_sha256
            and evidence.baseline_sha256 == plan.baseline_scheduling_sha256,
            "SCHEDULING_CONCURRENT_CHANGE",
        )
        require(
            evidence.termination_time is None
            and evidence.termination_action is None
            and evidence.max_run_duration is None,
            "PREEXISTING_SCHEDULING_REVIEW_REQUIRED",
        )
        return self.cloud.scheduling_command(plan.termination_time_utc, "STOP")

    def verify_configured(
        self, value: dict[str, Any], plan: ShutdownPlan, *, running: bool = False
    ) -> SchedulingEvidence:
        plan.validate()
        evidence = scheduling_evidence(value)
        require(
            evidence.state == ("RUNNING" if running else "TERMINATED"),
            "SCHEDULING_STATE_MISMATCH",
        )
        require(
            evidence.baseline_sha256 == plan.baseline_scheduling_sha256
            and evidence.termination_time is not None
            and _utc(evidence.termination_time) == _utc(plan.termination_time_utc)
            and evidence.termination_action == "STOP"
            and evidence.max_run_duration is None,
            "SCHEDULING_PROTECTION_MISMATCH",
        )
        if running:
            require(
                evidence.termination_timestamp is not None,
                "TERMINATION_TIMESTAMP_NOT_OBSERVED",
            )
            try:
                observed_timestamp = instant_from_json(evidence.termination_timestamp).astimezone(
                    timezone.utc
                )
            except ContractError as error:
                raise ContractError("TERMINATION_TIMESTAMP_INVALID") from error
            require(
                observed_timestamp == _utc(plan.termination_time_utc),
                "TERMINATION_TIMESTAMP_MISMATCH",
            )
        return evidence

    def rollback_command(self, value: dict[str, Any], plan: ShutdownPlan) -> list[str]:
        require(identity(value) == "TERMINATED", "ROLLBACK_ACTIVE_INSTANCE_FORBIDDEN")
        self.verify_configured(value, plan)
        return self.cloud.clear_scheduling_command()

    def verify_rolled_back(self, value: dict[str, Any], plan: ShutdownPlan) -> None:
        evidence = scheduling_evidence(value)
        require(
            evidence.state == "TERMINATED"
            and evidence.scheduling_sha256 == plan.previous_scheduling_sha256,
            "ROLLBACK_NOT_CONFIRMED",
        )

    def recovery_command(
        self,
        value: dict[str, Any],
        plan: SchedulingRecoveryPlan,
        authorization: dict[str, Any],
        now: datetime,
    ) -> list[str]:
        validate_recovery_authorization(authorization, plan, now)
        evidence = scheduling_evidence(value)
        require(evidence.state == "TERMINATED", "RECOVERY_ACTIVE_INSTANCE_FORBIDDEN")
        require(
            evidence.scheduling_sha256 == plan.observed_scheduling_sha256
            and evidence.baseline_sha256 == plan.baseline_scheduling_sha256
            and evidence.termination_time is not None
            and _utc(evidence.termination_time) == _utc(plan.expired_termination_time_utc)
            and evidence.termination_action == "STOP"
            and evidence.max_run_duration is None,
            "RECOVERY_SCHEDULING_CONCURRENT_CHANGE",
        )
        return self.cloud.clear_scheduling_command()

    def verify_recovered(self, value: dict[str, Any], plan: SchedulingRecoveryPlan) -> None:
        evidence = scheduling_evidence(value)
        require(
            evidence.state == "TERMINATED"
            and evidence.scheduling_sha256 == plan.baseline_scheduling_sha256
            and evidence.baseline_sha256 == plan.baseline_scheduling_sha256
            and evidence.termination_time is None
            and evidence.termination_action is None
            and evidence.max_run_duration is None,
            "RECOVERY_NOT_CONFIRMED",
        )
