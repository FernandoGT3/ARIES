"""No-generation rehearsal composition over S42-P; no automatic entry point."""

from __future__ import annotations

from datetime import timezone
from pathlib import Path
from typing import Any

from s39_p import storage
from s41_p.contracts import Observation, require
from s42_p.cloud import utc
from s42_p.control import GcpSessionControl

from aries.classification.contracts import instant_from_json

from .safety import AdministrativeShutdownGuard, ShutdownPlan, validate_authorization


class GovernedRehearsalControl(GcpSessionControl):
    """Adds S43 shutdown gates without changing the historical S42 implementation."""

    def __init__(
        self,
        *args: Any,
        shutdown_plan: ShutdownPlan,
        shutdown_authorization: Path,
        **kwargs: Any,
    ) -> None:
        super().__init__(*args, **kwargs)
        self.shutdown_plan = shutdown_plan
        self.shutdown_authorization = shutdown_authorization
        require(
            Path(self.config.authorization_path).resolve() == shutdown_authorization.resolve(),
            "REHEARSAL_AUTHORIZATION_PATH_MISMATCH",
        )
        self.shutdown_guard = AdministrativeShutdownGuard(self.cloud)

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
        result = super().preflight()
        require(
            self.finish_at <= instant_from_json(self.shutdown_plan.termination_time_utc)
            and self.stop_at <= instant_from_json(self.shutdown_plan.planned_stop_utc),
            "SHUTDOWN_PLAN_DOES_NOT_COVER_SESSION",
        )
        return result

    def start_gate(self, value: dict[str, Any]) -> None:
        self.shutdown_authorization_gate()
        require(
            utc() >= instant_from_json(self.shutdown_plan.start_not_before_utc),
            "SESSION_START_NOT_YET_AUTHORIZED",
        )
        self.shutdown_guard.verify_configured(value, self.shutdown_plan)

    def observation_gate(self, value: dict[str, Any]) -> None:
        self.shutdown_guard.verify_configured(value, self.shutdown_plan, running=True)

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


def run_no_generation_rehearsal(control: GovernedRehearsalControl) -> dict[str, Any]:
    """Exercise preflight/open/observe/close only; this module imports no classifier."""
    initial = control.preflight()
    observed: Observation | None = None
    try:
        control.open(control.shutdown_plan.planned_stop_utc)
        observed = control.observe()
    finally:
        shutdown = control.close(control.shutdown_plan.termination_time_utc)
    require(observed is not None, "REHEARSAL_OBSERVATION_MISSING")
    require(shutdown == "TERMINATED", "REHEARSAL_SHUTDOWN_UNCONFIRMED")
    return {
        "schema": "s43-no-generation-rehearsal-result-v1",
        "status": "READY_NO_GENERATION",
        "shutdown": shutdown,
        "plan_sha256": control.shutdown_plan.sha256,
        "preflight_evidence": initial.evidence_reference,
        "observation_evidence": observed.evidence_reference,
        "completed_at": utc().astimezone(timezone.utc).isoformat(),
        "generation_calls": 0,
    }
