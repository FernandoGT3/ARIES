"""Concrete, dry-run-by-default entrypoint for the S43-P no-generation rehearsal."""

from __future__ import annotations

import argparse
import json
from dataclasses import asdict, dataclass
from datetime import datetime
from pathlib import Path
from typing import Any, Callable, cast

from s39_p import storage
from s41_p.contracts import require
from s42_p.cloud import GCloud, utc
from s42_p.control import Config

from aries.classification.contracts import instant_from_json
from aries.contracts import ContractError
from aries.extraction.workflow import file_hash
from aries.preprocessing.contracts import fingerprint

from .rehearsal import (
    GovernedRehearsalControl,
    reopen_temporal_projection,
    run_no_generation_rehearsal,
)
from .safety import (
    AdministrativeShutdownGuard,
    SchedulingRecoveryPlan,
    ShutdownPlan,
    validate_maintenance_window,
    validate_recovery_authorization,
)

DOSSIER_SCHEMA = "s43-no-generation-rehearsal-dossier-v2"
LEGACY_DOSSIER_SCHEMA = "s43-no-generation-rehearsal-dossier-v1"
RESULT_SCHEMA = "s43-no-generation-rehearsal-result-v1"
COMMAND_SECONDS = 15.0
REQUIRED_SOFTWARE = {
    "extensions/s42_p/cloud.py",
    "extensions/s42_p/control.py",
    "extensions/s42_p/guest.py",
    "extensions/s42_p/watchdog.py",
    "extensions/s43_p/rehearsal.py",
    "extensions/s43_p/rehearsal_operational.py",
    "extensions/s43_p/safety.py",
    "experimental/s37_gcp/config.py",
    "experimental/s37_gcp/transport.py",
    "aries-gcp-endpoint/guest/systemd/aries-session-stop.service",
    "aries-gcp-endpoint/guest/systemd/aries-session-stop.timer",
}


@dataclass(frozen=True)
class RehearsalInputs:
    directory: Path
    execution_directory: Path
    dossier: dict[str, Any]
    dossier_sha256: str
    plan: ShutdownPlan
    recovery_plan: SchedulingRecoveryPlan
    config: Config
    shutdown_authorization: Path
    operations_approval: Path
    recovery_authorization: Path
    success_deadline: datetime
    incident_deadline: datetime
    maximum_vm_seconds: int
    maximum_cost_usd: float


def _mapping(value: Any, code: str) -> dict[str, Any]:
    require(isinstance(value, dict), code)
    return cast(dict[str, Any], value)


def _load_inputs(
    directory: Path, *, required_authorizations: frozenset[str] = frozenset()
) -> RehearsalInputs:
    directory = storage.private(directory)
    require(
        directory.is_dir() and directory.parent == (Path.cwd() / "data").resolve(),
        "REHEARSAL_DIRECTORY_INVALID",
    )
    dossier = _mapping(storage.unseal(directory / "dossier.json"), "REHEARSAL_DOSSIER_INVALID")
    schema = dossier.get("schema")
    require(
        schema in {DOSSIER_SCHEMA, LEGACY_DOSSIER_SCHEMA}
        and dossier.get("session_id") == directory.name,
        "REHEARSAL_DOSSIER_INVALID",
    )
    require(
        not required_authorizations or schema == DOSSIER_SCHEMA,
        "REHEARSAL_DOSSIER_VERSION_REQUIRED",
    )
    if schema == DOSSIER_SCHEMA:
        execution = _mapping(dossier.get("execution"), "REHEARSAL_DOSSIER_INVALID")
        require(set(execution) == {"directory"}, "REHEARSAL_DOSSIER_INVALID")
        execution_value = execution["directory"]
        require(
            isinstance(execution_value, str) and bool(execution_value.strip()),
            "REHEARSAL_DOSSIER_INVALID",
        )
        execution_directory = storage.private(Path(execution_value))
    else:
        # Read-only compatibility for historical v1 dossiers. New plans bind this
        # sibling path explicitly in the v2 dossier.
        execution_directory = directory.with_name(f"{directory.name}-execution")
    require(
        execution_directory.parent == directory.parent
        and execution_directory != directory
        and not execution_directory.is_relative_to(directory)
        and not execution_directory.exists(),
        "OUTPUT_MUST_BE_NEW_AND_INDEPENDENT",
    )
    plan = ShutdownPlan(**storage.unseal(directory / "shutdown-plan.json"))
    recovery_plan = SchedulingRecoveryPlan(**storage.unseal(directory / "recovery-plan.json"))
    config_value = _mapping(storage.unseal(directory / "config.json"), "REHEARSAL_CONFIG_INVALID")
    config_value = dict(config_value)
    config_value["prompt_tokens"] = tuple(config_value["prompt_tokens"])
    config = Config(**config_value)
    config.validate()
    require(
        dossier.get("shutdown_plan_sha256") == plan.sha256
        and dossier.get("recovery_plan_sha256") == recovery_plan.sha256
        and dossier.get("config_sha256") == fingerprint(asdict(config)),
        "REHEARSAL_ARTIFACT_HASH_MISMATCH",
    )
    require(
        config.mode == "LIVE"
        and config.local_port == 18080
        and Path(config.authorization_path).resolve()
        == (directory / "shutdown-authorization.json").resolve(),
        "REHEARSAL_CONFIG_INVALID",
    )
    bounds = _mapping(dossier.get("bounds"), "REHEARSAL_DOSSIER_INVALID")
    budget = _mapping(dossier.get("budget"), "REHEARSAL_DOSSIER_INVALID")
    http = _mapping(dossier.get("http"), "REHEARSAL_DOSSIER_INVALID")
    software_container = _mapping(dossier.get("software"), "REHEARSAL_DOSSIER_INVALID")
    software = _mapping(software_container.get("files"), "REHEARSAL_DOSSIER_INVALID")
    require(REQUIRED_SOFTWARE.issubset(software), "OPERATIONAL_SOFTWARE_INCOMPLETE")
    require(
        all(
            isinstance(path, str)
            and isinstance(expected, str)
            and file_hash(Path(path)) == expected
            for path, expected in software.items()
        ),
        "OPERATIONAL_SOFTWARE_CHANGED",
    )
    maximum_vm_seconds = bounds.get("maximum_vm_seconds")
    maximum_cost_usd = budget.get("maximum_cost_usd")
    require(type(maximum_vm_seconds) is int, "REHEARSAL_WINDOW_INVALID")
    require(
        isinstance(maximum_cost_usd, (int, float))
        and not isinstance(maximum_cost_usd, bool)
        and 0 < float(maximum_cost_usd) <= 1.0,
        "REHEARSAL_BUDGET_INVALID",
    )
    maximum_cost = float(cast(int | float, maximum_cost_usd))
    require(
        config.cost_bound_usd <= maximum_cost,
        "REHEARSAL_BUDGET_MISMATCH",
    )
    validate_maintenance_window(plan, cast(int, maximum_vm_seconds))
    success_deadline = instant_from_json(bounds["operational_ceiling_utc"])
    incident_deadline = instant_from_json(bounds["incident_deadline_utc"])
    require(
        success_deadline > instant_from_json(plan.termination_time_utc)
        and incident_deadline >= success_deadline,
        "REHEARSAL_DEADLINE_INVALID",
    )
    require(
        http
        == {
            "methods": ["GET"],
            "paths": ["/health", "/v1/models"],
            "maximum_generation_calls": 0,
        },
        "REHEARSAL_HTTP_SCOPE_INVALID",
    )
    reopen_temporal_projection(config, plan, success_deadline)
    paths = (
        directory / "shutdown-authorization.json",
        directory / "operations-approval.json",
        directory / "recovery-authorization.json",
    )
    selected = {
        "shutdown": paths[0],
        "operations": paths[1],
        "recovery": paths[2],
    }
    require(required_authorizations <= set(selected), "REHEARSAL_AUTHORIZATION_SCOPE_INVALID")
    require(
        all(selected[name].is_file() for name in required_authorizations),
        "REHEARSAL_AUTHORIZATION_MISSING",
    )
    if {"shutdown", "operations"} <= required_authorizations:
        recovery_result = _mapping(
            storage.unseal(directory / "recovery-result.json"),
            "RECOVERY_RESULT_REQUIRED",
        )
        require(
            recovery_result.get("status") == "RECOVERED"
            and recovery_result.get("recovery_plan_sha256") == recovery_plan.sha256,
            "RECOVERY_RESULT_REQUIRED",
        )
    return RehearsalInputs(
        directory,
        execution_directory,
        dossier,
        fingerprint(dossier),
        plan,
        recovery_plan,
        config,
        paths[0],
        paths[1],
        paths[2],
        success_deadline,
        incident_deadline,
        cast(int, maximum_vm_seconds),
        maximum_cost,
    )


def prepare_rehearsal(directory: Path) -> dict[str, Any]:
    inputs = _load_inputs(directory)
    return {
        "schema": "s43-no-generation-rehearsal-preparation-v1",
        "status": "READY_FOR_HASH_BOUND_AUTHORIZATION",
        "session_id": inputs.directory.name,
        "dossier_sha256": inputs.dossier_sha256,
        "recovery_plan_sha256": inputs.recovery_plan.sha256,
        "shutdown_plan_sha256": inputs.plan.sha256,
        "config_sha256": fingerprint(asdict(inputs.config)),
        "execution_directory": str(inputs.execution_directory),
        "cloud_operations": 0,
        "generation_calls": 0,
    }


def execute_recovery(
    directory: Path,
    *,
    enable_live: bool = False,
    cloud: GCloud | None = None,
    now: Callable[[], datetime] = utc,
) -> dict[str, Any]:
    require(enable_live is True, "LIVE_RECOVERY_DISABLED_BY_DEFAULT")
    inputs = _load_inputs(directory, required_authorizations=frozenset({"recovery"}))
    boundary = cloud or GCloud()
    require(not boundary.operations(COMMAND_SECONDS), "CONCURRENT_OPERATION")
    authorization = storage.unseal(inputs.recovery_authorization)
    validate_recovery_authorization(authorization, inputs.recovery_plan, now())
    guard = AdministrativeShutdownGuard(boundary)
    command = guard.recovery_command(
        boundary.describe(COMMAND_SECONDS), inputs.recovery_plan, authorization, now()
    )
    try:
        boundary.commands.run(command, COMMAND_SECONDS)
    except ContractError:
        # An uncertain client result may follow an accepted mutation. Readback is authoritative.
        pass
    guard.verify_recovered(boundary.describe(COMMAND_SECONDS), inputs.recovery_plan)
    result = {
        "schema": "s43-expired-scheduling-recovery-result-v1",
        "status": "RECOVERED",
        "recovery_plan_sha256": inputs.recovery_plan.sha256,
        "generation_calls": 0,
        "completed_at": now().isoformat(),
    }
    storage.save(inputs.directory / "recovery-result.json", result)
    return result


def execute_rehearsal(
    directory: Path,
    *,
    enable_live: bool = False,
    cloud: GCloud | None = None,
    control_factory: type[GovernedRehearsalControl] | None = None,
) -> dict[str, Any]:
    require(enable_live is True, "LIVE_REHEARSAL_DISABLED_BY_DEFAULT")
    inputs = _load_inputs(directory, required_authorizations=frozenset({"shutdown", "operations"}))
    boundary = cloud or GCloud()
    factory = control_factory or GovernedRehearsalControl
    require(not boundary.operations(COMMAND_SECONDS), "CONCURRENT_OPERATION")
    guard = AdministrativeShutdownGuard(boundary)
    control = factory(
        inputs.config,
        inputs.operations_approval,
        inputs.execution_directory,
        shutdown_plan=inputs.plan,
        shutdown_authorization=inputs.shutdown_authorization,
        success_deadline=inputs.success_deadline,
        enable_mutations=True,
        cloud=boundary,
    )
    current = control.validate_before_scheduling()
    control.confirm_watchdog_lease_before_scheduling()
    authorization = storage.unseal(inputs.shutdown_authorization)
    command = guard.application_command(current, inputs.plan, authorization, utc())
    try:
        boundary.commands.run(command, COMMAND_SECONDS)
    except ContractError:
        # Never repeat a scheduling mutation blindly; only the independent readback decides.
        pass
    guard.verify_configured(boundary.describe(COMMAND_SECONDS), inputs.plan)
    result = run_no_generation_rehearsal(control)
    require(result.get("schema") == RESULT_SCHEMA, "REHEARSAL_RESULT_INVALID")
    storage.save(inputs.execution_directory / "rehearsal-result.json", result)
    return result


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="Governed S43-P no-generation rehearsal")
    parser.add_argument("session_directory", type=Path)
    action = parser.add_mutually_exclusive_group()
    action.add_argument("--recover-expired-scheduling", action="store_true")
    action.add_argument("--execute-live", action="store_true")
    arguments = parser.parse_args(argv)
    try:
        if arguments.recover_expired_scheduling:
            result = execute_recovery(arguments.session_directory, enable_live=True)
        elif arguments.execute_live:
            result = execute_rehearsal(arguments.session_directory, enable_live=True)
        else:
            result = prepare_rehearsal(arguments.session_directory)
        print(json.dumps(result, sort_keys=True))
    except Exception as error:
        code = str(error)
        if not code.isupper() or any(character.isspace() for character in code):
            code = "REHEARSAL_FAILED"
        print(json.dumps({"status": "FAILED", "code": code}, sort_keys=True))
        raise SystemExit(1) from None


if __name__ == "__main__":
    main()
