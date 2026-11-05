"""Exclusive executor for an independent expired-scheduling recovery package."""

from __future__ import annotations

import argparse
import json
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any, Callable, cast

from s39_p import storage
from s41_p.contracts import require
from s42_p.cloud import GCloud, firewall_fingerprint, identity, utc

from aries.contracts import ContractError
from aries.extraction.workflow import file_hash
from aries.preprocessing.contracts import fingerprint

from .safety import (
    AdministrativeShutdownGuard,
    SchedulingRecoveryPlan,
    scheduling_evidence,
    validate_recovery_authorization,
)

COMMAND_SECONDS = 15.0
RESULT_SCHEMA = "s43-exclusive-scheduling-recovery-result-v1"


@dataclass(frozen=True)
class RecoveryInputs:
    directory: Path
    execution_directory: Path
    plan: SchedulingRecoveryPlan
    authorization: dict[str, Any]
    authorization_sha256: str
    expected_firewall_sha256: str


def _mapping(value: Any, code: str) -> dict[str, Any]:
    require(isinstance(value, dict), code)
    return cast(dict[str, Any], value)


def _load_inputs(directory: Path, now: datetime) -> RecoveryInputs:
    """Reopen one independent review package without creating output."""
    directory = storage.private(directory)
    require(
        directory.is_dir() and directory.parent == (Path.cwd() / "data").resolve(),
        "RECOVERY_DIRECTORY_INVALID",
    )
    plan_path = directory / "recovery-plan.json"
    readback_path = directory / "readback.json"
    review_path = directory / "review.json"
    manifest_path = directory / "manifest.json"
    authorization_path = directory / "recovery-authorization.json"
    manifest = _mapping(storage.unseal(manifest_path), "RECOVERY_MANIFEST_INVALID")
    manifest_schema = manifest.get("schema")
    require(
        isinstance(manifest_schema, str)
        and manifest_schema.startswith("p0-b2-")
        and manifest_schema.endswith("-recovery-review-manifest-v1")
        and manifest.get("directory") == str(directory)
        and manifest.get("authorization_reference")
        == storage.unseal(plan_path).get("authorization_reference")
        and manifest.get("authorization_status") == "PENDING_HUMAN_REVIEW"
        and manifest.get("cloud_mutations") == 0,
        "RECOVERY_MANIFEST_INVALID",
    )
    files = _mapping(manifest.get("files"), "RECOVERY_MANIFEST_INVALID")
    for name, path in (
        ("recovery-plan.json", plan_path),
        ("readback.json", readback_path),
        ("review.json", review_path),
    ):
        entry = _mapping(files.get(name), "RECOVERY_MANIFEST_INVALID")
        require(
            entry.get("logical_sha256") == storage.read(path).get("sha256")
            and entry.get("physical_sha256") == file_hash(path),
            "RECOVERY_MANIFEST_MISMATCH",
        )
    plan = SchedulingRecoveryPlan(**storage.unseal(plan_path))
    plan.validate(now)
    authorization = storage.unseal(authorization_path)
    validate_recovery_authorization(authorization, plan, now)
    authorization_sha256 = storage.read(authorization_path).get("sha256")
    require(isinstance(authorization_sha256, str), "RECOVERY_AUTHORIZATION_INVALID")
    readback = _mapping(storage.unseal(readback_path), "RECOVERY_READBACK_INVALID")
    review = _mapping(storage.unseal(review_path), "RECOVERY_REVIEW_INVALID")
    require(
        readback.get("instance_id") == plan.instance_id
        and readback.get("observed_scheduling_sha256") == plan.observed_scheduling_sha256
        and readback.get("baseline_scheduling_sha256") == plan.baseline_scheduling_sha256
        and review.get("recovery_plan_sha256") == plan.sha256
        and review.get("authorization_reference") == plan.authorization_reference,
        "RECOVERY_PACKAGE_MISMATCH",
    )
    firewall_sha256 = readback.get("firewall_sha256")
    require(isinstance(firewall_sha256, str), "RECOVERY_FIREWALL_REQUIRED")
    firewall_sha256 = cast(str, firewall_sha256)
    execution = directory.with_name(f"{directory.name}-execution")
    require(
        execution.parent == directory.parent and execution != directory, "RECOVERY_OUTPUT_INVALID"
    )
    return RecoveryInputs(
        directory,
        execution,
        plan,
        authorization,
        authorization_sha256,
        firewall_sha256,
    )


def audit_recovery(directory: Path, *, now: Callable[[], datetime] = utc) -> dict[str, Any]:
    """Validate one package without cloud access, claims, consumption or output."""
    inputs = _load_inputs(directory, now())
    require(not inputs.execution_directory.exists(), "RECOVERY_ALREADY_CLAIMED")
    return {
        "schema": "s43-exclusive-scheduling-recovery-audit-v1",
        "status": "READY_FOR_SEPARATE_EXECUTION_DECISION",
        "recovery_plan_sha256": inputs.plan.sha256,
        "authorization_sha256": inputs.authorization_sha256,
        "execution_directory": str(inputs.execution_directory),
        "cloud_operations": 0,
        "mutations": 0,
    }


def _capture(boundary: GCloud, inputs: RecoveryInputs) -> tuple[dict[str, Any], dict[str, Any]]:
    operations = boundary.operations(COMMAND_SECONDS)
    require(not operations, "CONCURRENT_OPERATION")
    instance = boundary.describe(COMMAND_SECONDS)
    require(identity(instance) == "TERMINATED", "RECOVERY_ACTIVE_INSTANCE_FORBIDDEN")
    observed_firewall = firewall_fingerprint(boundary.firewall(COMMAND_SECONDS))
    require(observed_firewall == inputs.expected_firewall_sha256, "FIREWALL_CHANGED")
    evidence = scheduling_evidence(instance)
    value = {
        "schema": "s43-exclusive-scheduling-recovery-readback-v1",
        "instance_id": inputs.plan.instance_id,
        "status": "TERMINATED",
        "pending_operations": 0,
        "scheduling_sha256": evidence.scheduling_sha256,
        "baseline_scheduling_sha256": evidence.baseline_sha256,
        "termination_time": evidence.termination_time,
        "termination_action": evidence.termination_action,
        "max_run_duration": evidence.max_run_duration,
        "firewall_sha256": observed_firewall,
    }
    return instance, value


def _manifest(directory: Path, names: tuple[str, ...]) -> dict[str, Any]:
    files = {
        name: {
            "logical_sha256": storage.read(directory / name)["sha256"],
            "physical_sha256": file_hash(directory / name),
        }
        for name in names
    }
    return {"schema": "s43-exclusive-scheduling-recovery-manifest-v1", "files": files}


def execute_recovery(
    directory: Path,
    *,
    enable_mutation: bool = False,
    cloud: GCloud | None = None,
    now: Callable[[], datetime] = utc,
) -> dict[str, Any]:
    """Claim once, clear at most once, and decide uncertain results by readback."""
    require(enable_mutation is True, "RECOVERY_MUTATION_DISABLED_BY_DEFAULT")
    inputs = _load_inputs(directory, now())
    boundary = cloud or GCloud()
    first_instance, first_readback = _capture(boundary, inputs)
    evidence = scheduling_evidence(first_instance)
    clean = (
        evidence.scheduling_sha256 == inputs.plan.baseline_scheduling_sha256
        and evidence.baseline_sha256 == inputs.plan.baseline_scheduling_sha256
        and evidence.termination_time is None
        and evidence.termination_action is None
        and evidence.max_run_duration is None
    )
    if not clean:
        require(
            evidence.scheduling_sha256 == inputs.plan.observed_scheduling_sha256,
            "RECOVERY_SCHEDULING_CONCURRENT_CHANGE",
        )
    # mkdir is the durable, atomic, single-winner claim. An interrupted claimant
    # deliberately blocks re-entry so a command with an uncertain result is never repeated.
    output = storage.create(inputs.execution_directory, protected=(inputs.directory,))
    claim = {
        "schema": "s43-exclusive-scheduling-recovery-claim-v1",
        "recovery_plan_sha256": inputs.plan.sha256,
        "authorization_sha256": inputs.authorization_sha256,
        "claimed_at_utc": now().isoformat(),
        "maximum_mutations": 1,
    }
    storage.save(output / "claim.json", claim)
    storage.save(output / "pre-readback.json", first_readback)
    if clean:
        result = {
            "schema": RESULT_SCHEMA,
            "status": "NO_OP_CLEAN_BASELINE",
            "recovery_plan_sha256": inputs.plan.sha256,
            "authorization_sha256": inputs.authorization_sha256,
            "mutations": 0,
            "authorization_consumed": False,
            "completed_at_utc": now().isoformat(),
        }
        storage.save(output / "result.json", result)
        storage.save(
            output / "manifest.json",
            _manifest(output, ("claim.json", "pre-readback.json", "result.json")),
        )
        return result

    # Recheck after winning the local claim. No command is built or run unless
    # the exact residual scheduling and zero concurrent operations still hold.
    current_instance, current_readback = _capture(boundary, inputs)
    guard = AdministrativeShutdownGuard(boundary)
    command = guard.recovery_command(current_instance, inputs.plan, inputs.authorization, now())
    intent = {
        "schema": "s43-exclusive-scheduling-recovery-intent-v1",
        "recovery_plan_sha256": inputs.plan.sha256,
        "authorization_sha256": inputs.authorization_sha256,
        "command_sha256": fingerprint({"command": command}),
        "mutation": "CLEAR_EXPIRED_SCHEDULING",
    }
    consumption = {
        "schema": "s43-exclusive-scheduling-recovery-consumption-v1",
        "recovery_plan_sha256": inputs.plan.sha256,
        "authorization_sha256": inputs.authorization_sha256,
        "status": "CONSUMED_BEFORE_MUTATION",
        "consumed_at_utc": now().isoformat(),
        "maximum_mutations": 1,
    }
    storage.save(output / "confirmed-readback.json", current_readback)
    storage.save(output / "intent.json", intent)
    storage.save(output / "consumption.json", consumption)
    client_result = "ACCEPTED"
    try:
        boundary.commands.run(command, COMMAND_SECONDS)
    except ContractError:
        client_result = "UNCERTAIN"
    try:
        post_instance, post_readback = _capture(boundary, inputs)
    except ContractError as error:
        diagnostic = str(error)
        if not diagnostic.isupper() or any(character.isspace() for character in diagnostic):
            diagnostic = "RECOVERY_POST_READBACK_FAILED"
        result = {
            "schema": RESULT_SCHEMA,
            "status": "RECOVERY_UNCONFIRMED",
            "recovery_plan_sha256": inputs.plan.sha256,
            "authorization_sha256": inputs.authorization_sha256,
            "client_result": client_result,
            "diagnostic": diagnostic,
            "mutations": 1,
            "authorization_consumed": True,
            "completed_at_utc": now().isoformat(),
        }
        storage.save(output / "result.json", result)
        unavailable_names = (
            "claim.json",
            "pre-readback.json",
            "confirmed-readback.json",
            "intent.json",
            "consumption.json",
            "result.json",
        )
        storage.save(output / "manifest.json", _manifest(output, unavailable_names))
        return result
    recovered = True
    try:
        guard.verify_recovered(post_instance, inputs.plan)
    except ContractError:
        recovered = False
    result = {
        "schema": RESULT_SCHEMA,
        "status": "RECOVERED" if recovered else "RECOVERY_UNCONFIRMED",
        "recovery_plan_sha256": inputs.plan.sha256,
        "authorization_sha256": inputs.authorization_sha256,
        "client_result": client_result,
        "mutations": 1,
        "authorization_consumed": True,
        "completed_at_utc": now().isoformat(),
    }
    storage.save(output / "post-readback.json", post_readback)
    storage.save(output / "result.json", result)
    names = (
        "claim.json",
        "pre-readback.json",
        "confirmed-readback.json",
        "intent.json",
        "consumption.json",
        "post-readback.json",
        "result.json",
    )
    storage.save(output / "manifest.json", _manifest(output, names))
    return result


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="Exclusive expired-scheduling recovery")
    parser.add_argument("review_directory", type=Path)
    parser.add_argument("--execute-recovery", action="store_true")
    arguments = parser.parse_args(argv)
    try:
        result = (
            execute_recovery(arguments.review_directory, enable_mutation=True)
            if arguments.execute_recovery
            else audit_recovery(arguments.review_directory)
        )
        print(json.dumps(result, sort_keys=True))
    except Exception as error:
        code = str(error)
        if not code.isupper() or any(character.isspace() for character in code):
            code = "RECOVERY_EXECUTOR_FAILED"
        print(json.dumps({"status": "FAILED", "code": code}, sort_keys=True))
        raise SystemExit(1) from None


if __name__ == "__main__":
    main()
