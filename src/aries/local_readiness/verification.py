"""Reabertura sem executar modelo, seletor ou aquisição."""

from pathlib import Path
from typing import Any

from aries.candidate_provisioning.local import file_digest
from aries.initial_model.control import digest, read, require
from aries.initial_model.harmony import probe_response
from aries.initial_model.profile import artifact_identity
from aries.initial_model.semantics import resource_assessment
from aries.local_readiness.context import summarize
from aries.local_readiness.profiles import memory_budget, validate_profile


def verify_attempt(folder: Path) -> dict[str, Any]:
    plan, result = read(folder / "plan.json"), read(folder / "result.json")
    require(result["plan_sha256"] == digest(plan), "S30_PLAN_HASH")
    validate_profile(plan["configuration"])
    require(plan["descriptor_sha256"] == digest(plan["descriptor"]), "S30_DESCRIPTOR_HASH")
    require(
        plan["descriptor"]["configuration"] == plan["configuration"]
        and plan["descriptor"]["budget"] == plan["budget"]
        and plan["descriptor"]["real_pass_authorized"] is False,
        "S30_DESCRIPTOR_CONTRACT",
    )
    require(plan["artifact_identity"] == artifact_identity(), "S30_ARTIFACT_CHANGED")
    require(
        plan["artifact"]["sha256"] == artifact_identity()["sha256"]
        and plan["artifact"]["size_bytes"] == artifact_identity()["size_bytes"],
        "S30_ARTIFACT_EVIDENCE",
    )
    require(
        plan["runtime_sha256"] == artifact_identity()["runtime_tree_sha256"], "S30_RUNTIME_CHANGED"
    )
    for name, expected in plan["software"]["files"].items():
        relative = Path(name)
        require(
            relative.parts[0] in ("src", "config") and ".." not in relative.parts,
            "S30_SNAPSHOT_PATH",
        )
        require(
            file_digest(folder / "software-snapshot" / relative) == expected, "S30_SNAPSHOT_CHANGED"
        )
    require(
        result["raw_streams_persisted"] is False and result["reasoning_persisted"] is False,
        "S30_RAW_PERSISTENCE_FORBIDDEN",
    )
    expected_budget = memory_budget(
        plan["budget"]["host_available_before"], plan["budget"]["physical_memory"]
    )
    if plan["configuration"]["transport"] in (
        "s30-protected-harmony-v1",
        "s30-protected-harmony-v2",
    ):
        expected_budget["memory_high"] = expected_budget["memory_max"] * 9 // 10 // 4096 * 4096
    require(plan["budget"] == expected_budget, "S30_BUDGET_CHANGED")
    resource = result["resource_semantics"]
    values = {
        k: (-1 if v["measurement_status"] == "INVALID" else v["value"])
        for k, v in resource["metrics"].items()
        if v["measurement_status"] != "MISSING"
    }
    recomputed = resource_assessment(
        plan["configuration"],
        values,
        execution_status=resource["execution_status"],
        observed_limit_exceeded=result["cgroup"].get("oom_kill", 0) > 0
        or result["cgroup"].get("systemd_result") == "oom-kill"
        or result["error"] == "TIMEOUT",
    )
    require(recomputed == resource, "S30_RESOURCE_SEMANTICS_CHANGED")
    if result["status"] == "PASS":
        require(
            result["error"] is None
            and result["exit_code"] == 0
            and result["isolation_verified"] is True
            and resource["resource_gate"] == "PASS"
            and all(v == 0 for v in result["output_validation"].values()),
            "S30_FALSE_PASS",
        )
        probe_response(result["final"])
    return {
        "profile_id": plan["configuration"]["profile_id"],
        "plan_sha256": digest(plan),
        "software_sha256": digest(plan["software"]),
        "result_sha256": digest(result),
        "result": result,
    }


def verify_context(folder: Path, expected_rows: list[dict[str, Any]]) -> dict[str, Any]:
    plan, result = read(folder / "plan.json"), read(folder / "result.json")
    require(result["plan_sha256"] == digest(plan), "S30_CONTEXT_PLAN_HASH")
    require(len(expected_rows) == 120, "S30_CONTEXT_SOURCE_MEMBERSHIP")
    rows = [read(folder / f"item-{i:03}.json") for i in range(120)]
    require(result["rows_sha256"] == digest(rows), "S30_CONTEXT_ROWS_HASH")
    for row, expected in zip(rows, expected_rows, strict=True):
        require(
            all(row[k] == v for k, v in expected.items() if k != "prompt"), "S30_CONTEXT_LINEAGE"
        )
        obs = row["observation"]
        require(
            obs["status"] == "PASS"
            and obs["tokenization_only"] is True
            and obs["isolation_verified"] is True
            and obs["final"] is None
            and obs["token_count"] == row["input_tokens"],
            "S30_TOKENIZER_EVIDENCE",
        )
    require(
        plan["artifact"]["sha256"] == artifact_identity()["sha256"]
        and plan["artifact"]["size_bytes"] == artifact_identity()["size_bytes"]
        and plan["runtime_sha256"] == artifact_identity()["runtime_tree_sha256"],
        "S30_CONTEXT_ARTIFACT",
    )
    config = plan["configuration"]
    validate_profile(config)
    require(config["profile_id"] == "operational-32k", "S30_OPERATIONAL_CONTEXT_REQUIRED")
    aggregate = summarize(rows, config["context_tokens"], config["max_output_tokens"])
    require(all(result[k] == v for k, v in aggregate.items()), "S30_CONTEXT_AGGREGATE")
    return result


def verify_binding(folder: Path, anchor: Path, expected_evidence: dict[str, Any]) -> dict[str, Any]:
    body, external = read(folder / "binding.json"), read(anchor)
    require(external["binding_sha256"] == digest(body), "S30_BINDING_HASH")
    require(body["evidence"] == expected_evidence, "S30_BINDING_EVIDENCE_CHANGED")
    require(body["machine_pass_authorized"] is False, "S30_PASSES_NOT_AUTHORIZED")
    require(all(v is True for v in body["readiness"]["gates"].values()), "S30_FALSE_BINDING")
    return {
        "status": "BINDING_VERIFIED",
        "binding_sha256": digest(body),
        "machine_pass_authorized": False,
    }
