"""Candidate run provenance: evidence and declared observations, never hidden reasoning."""

from copy import deepcopy
from hashlib import sha256
from typing import Any

from aries.classification.contracts import digest, instant_from_json, object_fields
from aries.machine_executor.contracts import equal, number, require, validate_hardware
from aries.preprocessing.contracts import fingerprint


def binding(plan: dict[str, Any], candidate: dict[str, Any]) -> dict[str, Any]:
    return {
        "plan_sha256": plan["plan_sha256"],
        "candidate_id": candidate["candidate_id"],
        "descriptor_sha256": candidate["descriptor"]["descriptor_sha256"],
        "configuration_sha256": fingerprint(candidate["configuration"]),
        "artifacts": deepcopy(plan["artifacts"]),
        "aries_commit": plan["aries_commit"],
        "executor_code_sha256": plan["executor_code_sha256"],
        "benchmark_sha256": plan["procedure"]["benchmark_sha256"],
    }


def verify_provenance(
    value: object,
    plan: dict[str, Any],
    candidate: dict[str, Any],
    case: dict[str, Any],
    seed: int | None,
    repeat: int,
    raw: str | None,
    parsed_sha256: str | None,
) -> dict[str, Any]:
    p = object_fields(
        value,
        {
            "schema_version",
            "binding",
            "input_sha256",
            "pass_id",
            "seed",
            "effective_parameters",
            "hardware",
            "hardware_sha256",
            "started_at",
            "finished_at",
            "wall_time_ms",
            "input_tokens",
            "output_tokens",
            "peak_ram_bytes",
            "peak_vram_bytes",
            "raw_response_sha256",
            "parsed_response_sha256",
            "status",
            "error_code",
            "network_used",
            "truncated",
            "human_data_seen",
            "isolation_evidence_sha256",
            "network_evidence_sha256",
            "attestation",
        },
    )
    require(p["schema_version"] == "machine-run-provenance-v1")
    require(equal(p["binding"], binding(plan, candidate)), "S26_PROVENANCE_BINDING_MISMATCH")
    require(p["input_sha256"] == fingerprint(case["input"]))
    require(p["pass_id"] == f"benchmark-{case['case_id']}-{seed}-{repeat}")
    require(type(p["seed"]) is type(seed) and p["seed"] == seed)
    config = dict(candidate["configuration"])
    config["seed"] = seed
    require(equal(p["effective_parameters"], config), "S26_EFFECTIVE_CONFIGURATION_MISMATCH")
    h = validate_hardware(p["hardware"])
    require(p["hardware_sha256"] == fingerprint(h))
    for k in ("host_id", "os", "architecture", "cpu", "gpus"):
        require(equal(h[k], plan["hardware"][k]), "S26_HARDWARE_MISMATCH")
    started, finished = instant_from_json(p["started_at"]), instant_from_json(p["finished_at"])
    require(started <= finished)
    number(p["wall_time_ms"])
    require(p["wall_time_ms"] > 0)
    require(
        abs((finished - started).total_seconds() * 1000 - p["wall_time_ms"]) <= 1,
        "S26_DURATION_MISMATCH",
    )
    for k in ("input_tokens", "output_tokens"):
        require(p[k] is None or (type(p[k]) is int and p[k] >= 0))
    for k in ("peak_ram_bytes", "peak_vram_bytes"):
        number(p[k], nullable=True)
    require(
        p["raw_response_sha256"] == (sha256(raw.encode()).hexdigest() if raw is not None else None)
    )
    require(p["parsed_response_sha256"] == parsed_sha256)
    require(p["status"] in ("SUCCEEDED", "ERROR", "NOT_EXECUTED"))
    require((p["status"] == "SUCCEEDED") == (raw is not None))
    require(
        p["error_code"] is None
        if p["status"] == "SUCCEEDED"
        else p["error_code"] in ("EXECUTOR_UNAVAILABLE", "TIMEOUT", "BACKEND_FAILURE", "BLOCKED")
    )
    for k in ("network_used", "truncated", "human_data_seen"):
        require(p[k] is False, "S26_CRITICAL_PRIVACY_OR_TRUNCATION")
    for k in ("isolation_evidence_sha256", "network_evidence_sha256"):
        digest(p[k])
    expected = (
        "SYNTHETIC_ENGINEERING_ONLY"
        if candidate["descriptor"]["synthetic_only"]
        else "EXECUTOR_DECLARED_NOT_ATTESTED"
    )
    require(p["attestation"] == expected)
    return p
