"""No-generation rehearsal composition over S42-P; no automatic entry point."""

from __future__ import annotations

import time
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from s37_gcp.config import InferenceError, Settings
from s37_gcp.transport import HttpTransport
from s39_p import storage
from s41_p import plan as s41_plan
from s41_p.contracts import Limits, Observation, require
from s42_p.cloud import utc
from s42_p.control import Config, GcpSessionControl

from aries.classification.contracts import instant_from_json
from aries.contracts import ContractError
from aries.preprocessing.contracts import fingerprint

from .safety import (
    AdministrativeShutdownGuard,
    ShutdownPlan,
    termination_timestamp_present,
    validate_authorization,
)


@dataclass(frozen=True)
class RehearsalWindow:
    """Single temporal projection shared by S41/S42 and the S43 guard."""

    stop_at: datetime
    termination_at: datetime
    finish_at: datetime


def validate_temporal_projection(
    limits: Limits, shutdown_plan: ShutdownPlan, success_deadline: datetime
) -> RehearsalWindow:
    """Bind S41 limits to the absolute S43 window without changing S41 LIVE."""
    start = instant_from_json(shutdown_plan.start_not_before_utc)
    stop = instant_from_json(shutdown_plan.planned_stop_utc)
    termination = instant_from_json(shutdown_plan.termination_time_utc)
    finish = success_deadline
    s41_deadline = instant_from_json(limits.deadline_utc)
    active_seconds = (termination - start).total_seconds()
    shutdown_reserve = (termination - stop).total_seconds()
    require(
        start < stop < termination < finish
        and s41_deadline == termination
        and limits.session_seconds == active_seconds
        and limits.shutdown_reserve_seconds == shutdown_reserve,
        "S41_S43_TEMPORAL_PROJECTION_MISMATCH",
    )
    return RehearsalWindow(stop, termination, finish)


def reopen_temporal_projection(
    config: Config, shutdown_plan: ShutdownPlan, success_deadline: datetime
) -> RehearsalWindow:
    """Reopen the exact S41 plan and validate its projection before cloud mutation."""
    value, documents = s41_plan.reopen(Path(config.plan_directory))
    require(
        len(documents) == 3
        and value.get("mode") == config.mode
        and fingerprint(value) == config.plan_sha256,
        "PLAN_MISMATCH",
    )
    return validate_temporal_projection(Limits(**value["limits"]), shutdown_plan, success_deadline)


class GovernedRehearsalControl(GcpSessionControl):
    """Adds S43 shutdown gates without changing the historical S42 implementation."""

    def __init__(
        self,
        *args: Any,
        shutdown_plan: ShutdownPlan,
        shutdown_authorization: Path,
        success_deadline: datetime,
        **kwargs: Any,
    ) -> None:
        super().__init__(*args, **kwargs)
        self.shutdown_plan = shutdown_plan
        self.shutdown_authorization = shutdown_authorization
        self.success_deadline = success_deadline
        require(
            Path(self.config.authorization_path).resolve() == shutdown_authorization.resolve(),
            "REHEARSAL_AUTHORIZATION_PATH_MISMATCH",
        )
        self.shutdown_guard = AdministrativeShutdownGuard(self.cloud)
        self.loading_503_observed = False
        self.http_ready_verified = False
        self.model_discovery_verified = False

    def session_window(self, limits: Limits) -> tuple[datetime, datetime]:
        window = validate_temporal_projection(limits, self.shutdown_plan, self.success_deadline)
        return window.stop_at, window.finish_at

    def watchdog_window(self, stop_at: datetime, finish_at: datetime) -> tuple[datetime, datetime]:
        """Keep normal STOP early while the guard waits for the GCE fallback."""
        del stop_at, finish_at
        return (
            instant_from_json(self.shutdown_plan.termination_time_utc),
            self.success_deadline,
        )

    def validate_before_scheduling(self) -> dict[str, Any]:
        """Validate the entire deterministic preflight without writes or mutations."""
        self.shutdown_authorization_gate()
        _, current, self.stop_at, self.finish_at, lease = self._preflight_checks()
        self.validated_watchdog_lease_sha256 = fingerprint(lease)
        return current

    def shutdown_authorization_gate(self) -> None:
        value = storage.unseal(self.shutdown_authorization)
        require(isinstance(value, dict), "SHUTDOWN_AUTHORIZATION_INVALID")
        validate_authorization(value, self.shutdown_plan, utc())

    def plan_authorization_gate(self) -> None:
        """Use the no-generation S43 grant, never an S41 LIVE inference grant."""
        self.shutdown_authorization_gate()

    def preflight(self) -> Observation:
        self.shutdown_authorization_gate()
        self.shutdown_guard.verify_configured(
            self.cloud.describe(self.config.command_seconds), self.shutdown_plan
        )
        return super().preflight()

    def start_gate(self, value: dict[str, Any]) -> None:
        self.shutdown_authorization_gate()
        require(
            utc() >= instant_from_json(self.shutdown_plan.start_not_before_utc),
            "SESSION_START_NOT_YET_AUTHORIZED",
        )
        self.shutdown_guard.verify_configured(value, self.shutdown_plan)

    def observation_gate(self, value: dict[str, Any]) -> None:
        self.shutdown_guard.verify_configured(value, self.shutdown_plan, running=True)

    def running_gate(self, value: dict[str, Any]) -> bool:
        """Require the GCE-derived timestamp before any SSH/IAP attempt."""
        self.shutdown_authorization_gate()
        observation = getattr(self, "_termination_observation", 0) + 1
        self._termination_observation = observation
        try:
            self.shutdown_guard.verify_configured(value, self.shutdown_plan, running=True)
        except ContractError as error:
            code = str(error)
            present = termination_timestamp_present(value)
            if code in {
                "TERMINATION_TIMESTAMP_NOT_OBSERVED",
                "TERMINATION_TIMESTAMP_INVALID",
                "TERMINATION_TIMESTAMP_MISMATCH",
            }:
                self.record(
                    "termination-readiness",
                    {
                        "state": "RUNNING",
                        "identity_validated": True,
                        "field_path": "resourceStatus.scheduling.terminationTimestamp",
                        "present": present,
                        "validation": "PENDING" if not present else "REJECTED",
                        "code": code,
                        "observation": observation,
                        "deadline_seconds": max(
                            0,
                            int(
                                min(
                                    (self.stop_at - utc()).total_seconds(),
                                    self.monotonic_end - time.monotonic(),
                                )
                            ),
                        ),
                    },
                )
            if code == "TERMINATION_TIMESTAMP_NOT_OBSERVED":
                return False
            raise
        self.record(
            "termination-readiness",
            {
                "state": "RUNNING",
                "identity_validated": True,
                "field_path": "resourceStatus.scheduling.terminationTimestamp",
                "present": True,
                "validation": "VERIFIED",
                "code": "VERIFIED",
                "observation": observation,
                "deadline_seconds": max(
                    0,
                    int(
                        min(
                            (self.stop_at - utc()).total_seconds(),
                            self.monotonic_end - time.monotonic(),
                        )
                    ),
                ),
            },
        )
        return True

    def probe(self, full: bool) -> dict[str, Any]:
        expectation = self.shutdown_plan.guest_timer
        command = self.guest_probe_command(full, expectation)
        result = self.cloud.commands.run(
            self.cloud.ssh(Path(self.config.ssh_key_path)) + ["--command=" + command],
            self.remaining(self.config.probe_seconds if full else self.config.command_seconds),
        )
        require(
            result.get("guest_timer") is True
            and result.get("guest_timer_contract_version") == expectation["contract_version"]
            and result.get("guest_timer_on_boot_seconds") == expectation["on_boot_seconds"]
            and result.get("guest_timer_sha256") == expectation["timer_sha256"]
            and result.get("guest_service_sha256") == expectation["service_sha256"]
            and type(result.get("guest_timer_deadline_monotonic_usec")) is int
            and result["guest_timer_deadline_monotonic_usec"] > 0,
            "GUEST_TIMER_ATTESTATION_MISMATCH",
        )
        return result

    def health(self, deadline: float | None = None) -> None:
        """Verify only the two approved GET endpoints and retain sanitized evidence."""
        seconds = self.remaining(6)
        if deadline is not None:
            seconds = min(seconds, deadline - time.monotonic())
        require(seconds >= 2, "HEALTH_DEADLINE")
        timeout = min(1, seconds / 4)
        settings = Settings(
            endpoint=f"http://127.0.0.1:{self.config.local_port}",
            connect_timeout=timeout,
            read_timeout=timeout,
        )
        transport = HttpTransport(settings, Path(self.config.api_key_path))
        try:
            health = transport.request("GET", "/health").payload
        except InferenceError as error:
            if error.code == "MODEL_LOADING":
                if not self.loading_503_observed:
                    self.record(
                        "http-readiness",
                        {"endpoint": "/health", "status": 503, "result": "MODEL_LOADING"},
                    )
                self.loading_503_observed = True
            raise
        require(health == {"status": "ok"}, "MODEL_NOT_READY")
        models = transport.request("GET", "/v1/models").payload
        require(
            isinstance(models, dict)
            and isinstance(models.get("data"), list)
            and len(models["data"]) == 1
            and isinstance(models["data"][0], dict)
            and models["data"][0].get("id") == settings.model,
            "MODEL_IDENTITY_MISMATCH",
        )
        if not self.http_ready_verified:
            self.record(
                "http-readiness",
                {
                    "endpoint": "/health,/v1/models",
                    "status": 200,
                    "result": "READY_AND_MODEL_VERIFIED",
                    "loading_503": ("OBSERVED" if self.loading_503_observed else "NOT_OBSERVED"),
                    "authentication": "BEARER_ACCEPTED",
                    "model": settings.model,
                },
            )
        self.http_ready_verified = True
        self.model_discovery_verified = True


def run_no_generation_rehearsal(control: GovernedRehearsalControl) -> dict[str, Any]:
    """Exercise preflight/open/observe/close only; this module imports no classifier."""
    initial = control.preflight()
    observed: Observation | None = None
    try:
        control.open(control.shutdown_plan.planned_stop_utc)
        observed = control.observe()
    finally:
        shutdown = control.close(control.success_deadline.isoformat())
    require(observed is not None, "REHEARSAL_OBSERVATION_MISSING")
    require(shutdown == "TERMINATED", "REHEARSAL_SHUTDOWN_UNCONFIRMED")
    require(
        getattr(control, "http_ready_verified", True)
        and getattr(control, "model_discovery_verified", True),
        "REHEARSAL_HTTP_NOT_VERIFIED",
    )
    return {
        "schema": "s43-no-generation-rehearsal-result-v1",
        "status": "READY_NO_GENERATION",
        "shutdown": shutdown,
        "plan_sha256": control.shutdown_plan.sha256,
        "preflight_evidence": initial.evidence_reference,
        "observation_evidence": observed.evidence_reference,
        "completed_at": utc().astimezone(timezone.utc).isoformat(),
        "generation_calls": 0,
        "loading_503": (
            "OBSERVED" if getattr(control, "loading_503_observed", False) else "NOT_OBSERVED"
        ),
        "http_ready": "VERIFIED",
        "bearer_authentication": "VERIFIED",
        "model_discovery": "VERIFIED",
    }
