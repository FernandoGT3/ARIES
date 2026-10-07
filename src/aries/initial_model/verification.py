"""Reabre o dossiê S29 bloqueado sem chamar builder, tokenizer ou inferência."""

from pathlib import Path
from typing import Any

from aries.candidate_provisioning.local import file_digest, runtime_files
from aries.initial_model.control import (
    BASELINE,
    DECISION,
    canonical,
    configuration,
    digest,
    read,
    require,
    validate_environment,
)
from aries.initial_model.profile import artifact_identity


def verify_readiness(directory: Path, runtime: Path) -> dict[str, Any]:
    r = read(directory / "readiness.json")
    host = read(directory / "host.json")
    require(
        set(r)
        == {
            "schema_version",
            "baseline",
            "model_selection",
            "oq_002",
            "s28_status",
            "s28_winner",
            "artifact_identity",
            "artifact_file_verified",
            "artifact_provisioned",
            "runtime_files",
            "system_files",
            "configuration",
            "configuration_state",
            "local_environment",
            "capacity",
            "execution_environment",
            "technical_preflight",
            "context_gate_60",
            "execution_binding",
            "machine_pass_A",
            "machine_pass_B",
            "real_provisional_labels",
            "s24",
            "ready_for_human_annotation",
        },
        "S29_READINESS_FIELDS",
    )
    expected = {
        "schema_version": "s29-model-readiness-v1",
        "baseline": BASELINE,
        "model_selection": DECISION,
        "oq_002": "RESOLVED_DECIDED",
        "s28_status": "NO_ELIGIBLE_WINNER",
        "s28_winner": None,
        "artifact_identity": artifact_identity(),
        "artifact_file_verified": False,
        "artifact_provisioned": False,
        "configuration": configuration(),
        "configuration_state": "PROSPECTIVE_NOT_EXECUTION_VALIDATED",
        "execution_environment": "PENDING_PRIVATE_VM_REFERENCE",
        "technical_preflight": "NOT_EXECUTED_CAPACITY_BLOCKED",
        "context_gate_60": "NOT_EXECUTED_ARTIFACT_NOT_PROVISIONED",
        "execution_binding": "NOT_CREATED",
        "machine_pass_A": "NOT_EXECUTED",
        "machine_pass_B": "NOT_EXECUTED",
        "real_provisional_labels": 0,
        "s24": "PENDING",
        "ready_for_human_annotation": "NO",
    }
    require(all(canonical(r[k]) == canonical(v) for k, v in expected.items()), "S29_STATE_CHANGED")
    env = r["local_environment"]
    validate_environment(env)
    require(
        env["kind"] == "LOCAL_HOST" and env["host_inventory_sha256"] == digest(host),
        "S29_ENVIRONMENT_IDENTITY",
    )
    available = host["memory_bytes"]["MemAvailable"]
    if host["cgroup_available_bytes"] is not None:
        available = min(available, host["cgroup_available_bytes"])
    floor = artifact_identity()["size_bytes"] + 8 * 1024**3
    require(available < floor, "S29_CAPACITY_NO_LONGER_BLOCKED")
    require(
        r["capacity"]
        == {
            "status": "BLOCKED_CAPACITY",
            "effective_available_bytes": available,
            "artifact_bytes": artifact_identity()["size_bytes"],
            "engineering_reserve_bytes": 8 * 1024**3,
            "required_floor_bytes": floor,
            "model_load_attempted": False,
            "technical_preflight": "NOT_EXECUTED",
            "vram_bytes": None,
        },
        "S29_CAPACITY_MISMATCH",
    )
    require(
        runtime_files(runtime) == r["runtime_files"]
        and digest(r["runtime_files"]) == r["artifact_identity"]["runtime_tree_sha256"],
        "S29_RUNTIME_CHANGED",
    )
    require(
        all(file_digest(Path(p)) == h for p, h in r["system_files"].items()), "S29_SYSTEM_CHANGED"
    )
    require(
        (directory / "readiness.json").read_bytes()
        == (directory / "readiness-replay.json").read_bytes(),
        "S29_BYTE_REPLAY_MISMATCH",
    )
    require(
        not (directory / r["artifact_identity"]["filename"]).exists(),
        "S29_PROVISIONING_STATE_CHANGED",
    )
    return {
        "status": "S29_PENDING_READINESS_VERIFIED",
        "model": "gpt-oss-20b",
        "execution_environment": "PENDING",
        "context_gate_60": "NOT_EXECUTED",
        "execution_binding": "NOT_CREATED",
        "real_provisional_labels": 0,
        "canonical_replay": "BYTE_IDENTICAL",
        "technical_preflight": "NOT_EXECUTED",
    }
