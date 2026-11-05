"""Hash-bound proof that a prior expired scheduling recovery completed."""

from __future__ import annotations

from pathlib import Path
from typing import Any, cast

from s39_p import storage
from s41_p.contracts import require
from s42_p.cloud import INSTANCE_ID, RESOURCE
from s43_p.safety import SchedulingRecoveryPlan

from aries.classification.contracts import digest, instant_from_json
from aries.contracts import ContractError
from aries.extraction.workflow import file_hash
from aries.preprocessing.contracts import fingerprint

SCHEMA = "s49-prior-recovery-evidence-v1"
FILES = (
    "recovery-authorization.json",
    "recovery-result.json",
    "pre-readback.json",
    "post-readback.json",
)
FIELDS = {
    "schema",
    "execution_directory",
    "recovery_plan_path",
    "recovery_plan_file_sha256",
    "manifest_sha256",
    "recovery_plan_sha256",
    "authorization_sha256",
    "recovery_result_sha256",
    "pre_readback_sha256",
    "post_readback_sha256",
    "resource",
    "instance_id",
    "baseline_scheduling_sha256",
    "firewall_sha256",
}
READBACK_FIELDS = {
    "status",
    "instance_id",
    "scheduling_sha256",
    "baseline_scheduling_sha256",
    "termination_time",
    "termination_action",
    "max_run_duration",
    "pending_operation_count",
    "firewall_sha256",
}
RESULT_FIELDS = {
    "schema",
    "status",
    "recovery_plan_sha256",
    "authorization_sha256",
    "pre_readback_sha256",
    "post_readback_sha256",
    "baseline_scheduling_sha256",
    "firewall_sha256",
    "client_result",
    "mutations",
    "generation_calls",
    "start_requests",
    "completed_at_utc",
}


def _mapping(value: Any, code: str = "RECOVERY_EVIDENCE_INVALID") -> dict[str, Any]:
    require(isinstance(value, dict), code)
    return cast(dict[str, Any], value)


def _sealed(path: Path) -> dict[str, Any]:
    require(path.is_file() and not path.is_symlink(), "RECOVERY_EVIDENCE_MISSING")
    return _mapping(storage.unseal(path))


def _manifest_file(manifest: dict[str, Any], directory: Path, name: str) -> dict[str, Any]:
    files = _mapping(manifest.get("files"))
    entry = _mapping(files.get(name))
    require(set(entry) == {"logical_sha256", "physical_sha256"}, "RECOVERY_EVIDENCE_INVALID")
    digest(entry["logical_sha256"])
    digest(entry["physical_sha256"])
    try:
        physical = file_hash(directory / name)
    except OSError as error:
        raise ContractError("RECOVERY_EVIDENCE_MISSING") from error
    require(physical == entry["physical_sha256"], "RECOVERY_EVIDENCE_MISMATCH")
    return entry


def validate(value: dict[str, Any]) -> dict[str, str]:
    """Reopen a completed Recovery A without reusing its consumed approval."""
    require(set(value) == FIELDS and value.get("schema") == SCHEMA, "RECOVERY_EVIDENCE_INVALID")
    for key in FIELDS - {
        "schema",
        "execution_directory",
        "recovery_plan_path",
        "resource",
        "instance_id",
    }:
        digest(value[key])
    require(
        value["resource"] == RESOURCE and value["instance_id"] == INSTANCE_ID,
        "RECOVERY_EVIDENCE_IDENTITY_MISMATCH",
    )

    directory = storage.private(Path(value["execution_directory"]))
    plan_path = storage.private(Path(value["recovery_plan_path"]))
    require(directory.is_dir() and not directory.is_symlink(), "RECOVERY_EVIDENCE_MISSING")
    require(plan_path.is_file() and not plan_path.is_symlink(), "RECOVERY_EVIDENCE_MISSING")
    require(
        file_hash(plan_path) == value["recovery_plan_file_sha256"], "RECOVERY_EVIDENCE_MISMATCH"
    )

    plan_value = _sealed(plan_path)
    try:
        plan = SchedulingRecoveryPlan(**plan_value)
    except (KeyError, TypeError) as error:
        raise ContractError("RECOVERY_EVIDENCE_INVALID") from error
    plan.validate()
    require(
        plan.sha256 == value["recovery_plan_sha256"]
        and plan.resource == value["resource"]
        and plan.instance_id == value["instance_id"]
        and plan.baseline_scheduling_sha256 == value["baseline_scheduling_sha256"],
        "RECOVERY_EVIDENCE_MISMATCH",
    )

    manifest = _sealed(directory / "manifest.json")
    require(
        set(manifest) == {"schema", "files"}
        and isinstance(manifest["schema"], str)
        and bool(manifest["schema"].strip()),
        "RECOVERY_EVIDENCE_INVALID",
    )
    require(fingerprint(manifest) == value["manifest_sha256"], "RECOVERY_EVIDENCE_MISMATCH")
    entries = {name: _manifest_file(manifest, directory, name) for name in FILES}
    artifacts = {name: _sealed(directory / name) for name in FILES}
    expected = {
        "recovery-authorization.json": value["authorization_sha256"],
        "recovery-result.json": value["recovery_result_sha256"],
        "pre-readback.json": value["pre_readback_sha256"],
        "post-readback.json": value["post_readback_sha256"],
    }
    require(
        all(
            fingerprint(artifacts[name]) == expected[name] == entries[name]["logical_sha256"]
            for name in FILES
        ),
        "RECOVERY_EVIDENCE_MISMATCH",
    )

    authorization = artifacts["recovery-authorization.json"]
    result = artifacts["recovery-result.json"]
    before = artifacts["pre-readback.json"]
    after = artifacts["post-readback.json"]
    require(
        set(authorization)
        == {
            "schema",
            "recovery_plan_sha256",
            "approved_by",
            "reference",
            "expires_at",
            "revoked",
            "allow_clear_expired_scheduling",
        }
        and authorization["schema"] == "s43-expired-scheduling-recovery-approval-v1"
        and authorization["recovery_plan_sha256"] == plan.sha256
        and authorization["reference"] == plan.authorization_reference
        and authorization["revoked"] is False
        and authorization["allow_clear_expired_scheduling"] is True
        and isinstance(authorization["approved_by"], str)
        and bool(authorization["approved_by"].strip()),
        "RECOVERY_EVIDENCE_AUTHORIZATION_MISMATCH",
    )
    require(set(result) == RESULT_FIELDS, "RECOVERY_EVIDENCE_INVALID")
    completed = instant_from_json(result["completed_at_utc"])
    require(
        isinstance(result["schema"], str)
        and bool(result["schema"].strip())
        and result["status"] == "RECOVERED"
        and result["recovery_plan_sha256"] == plan.sha256
        and result["authorization_sha256"] == fingerprint(authorization)
        and result["pre_readback_sha256"] == fingerprint(before)
        and result["post_readback_sha256"] == fingerprint(after)
        and result["baseline_scheduling_sha256"] == value["baseline_scheduling_sha256"]
        and result["firewall_sha256"] == value["firewall_sha256"]
        and result["client_result"] == "ACCEPTED"
        and result["mutations"] == 1
        and result["generation_calls"] == 0
        and result["start_requests"] == 0
        and completed >= instant_from_json(plan.prepared_at_utc)
        and completed <= instant_from_json(authorization["expires_at"]),
        "RECOVERY_EVIDENCE_RESULT_MISMATCH",
    )
    require(
        set(before) == READBACK_FIELDS and set(after) == READBACK_FIELDS,
        "RECOVERY_EVIDENCE_INVALID",
    )
    require(
        before["status"] == "TERMINATED"
        and before["instance_id"] == value["instance_id"]
        and before["scheduling_sha256"] == plan.observed_scheduling_sha256
        and before["baseline_scheduling_sha256"] == value["baseline_scheduling_sha256"]
        and instant_from_json(before["termination_time"])
        == instant_from_json(plan.expired_termination_time_utc)
        and before["termination_action"] == "STOP"
        and before["max_run_duration"] is None
        and before["pending_operation_count"] == 0
        and before["firewall_sha256"] == value["firewall_sha256"],
        "RECOVERY_EVIDENCE_PRE_READBACK_MISMATCH",
    )
    require(
        after["status"] == "TERMINATED"
        and after["instance_id"] == value["instance_id"]
        and after["scheduling_sha256"] == value["baseline_scheduling_sha256"]
        and after["baseline_scheduling_sha256"] == value["baseline_scheduling_sha256"]
        and after["termination_time"] is None
        and after["termination_action"] is None
        and after["max_run_duration"] is None
        and after["pending_operation_count"] == 0
        and after["firewall_sha256"] == value["firewall_sha256"],
        "RECOVERY_EVIDENCE_POST_READBACK_MISMATCH",
    )
    return {
        "manifest": fingerprint(manifest),
        "plan": plan.sha256,
        "authorization": fingerprint(authorization),
        "result": fingerprint(result),
        "post_readback": fingerprint(after),
    }


def bind(execution_directory: Path, recovery_plan_path: Path) -> dict[str, Any]:
    """Build the prospective dossier binding from an immutable Recovery A bundle."""
    directory = storage.private(execution_directory)
    plan_path = storage.private(recovery_plan_path)
    plan_value = _sealed(plan_path)
    try:
        plan = SchedulingRecoveryPlan(**plan_value)
    except (KeyError, TypeError) as error:
        raise ContractError("RECOVERY_EVIDENCE_INVALID") from error
    plan.validate()
    manifest = _sealed(directory / "manifest.json")
    authorization = _sealed(directory / "recovery-authorization.json")
    result = _sealed(directory / "recovery-result.json")
    before = _sealed(directory / "pre-readback.json")
    after = _sealed(directory / "post-readback.json")
    value = {
        "schema": SCHEMA,
        "execution_directory": str(directory),
        "recovery_plan_path": str(plan_path),
        "recovery_plan_file_sha256": file_hash(plan_path),
        "manifest_sha256": fingerprint(manifest),
        "recovery_plan_sha256": plan.sha256,
        "authorization_sha256": fingerprint(authorization),
        "recovery_result_sha256": fingerprint(result),
        "pre_readback_sha256": fingerprint(before),
        "post_readback_sha256": fingerprint(after),
        "resource": plan.resource,
        "instance_id": plan.instance_id,
        "baseline_scheduling_sha256": result.get("baseline_scheduling_sha256"),
        "firewall_sha256": result.get("firewall_sha256"),
    }
    validate(value)
    return value
