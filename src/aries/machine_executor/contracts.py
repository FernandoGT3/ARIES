"""Contratos próprios S26; não alteram Label, HumanAnnotation ou schemas S25."""

import json
import math
import re
from typing import Any

from aries.classification.contracts import digest, object_fields
from aries.contracts import ContractError
from aries.preprocessing.contracts import fingerprint

PARAMETERS = (
    "temperature",
    "top_p",
    "top_k",
    "seed",
    "max_output_tokens",
    "context_tokens",
    "reasoning",
    "stop",
    "grammar",
    "batch",
    "quantization",
    "precision",
    "device",
    "threads",
    "gpu_layers",
)
LOCAL_POLICY = {
    "access_mode": "LOCAL_SELF_HOSTED",
    "local_only": True,
    "network_during_inference": "DENIED",
    "remote_content_transmission": "DENIED",
    "cloud_fallback": "DENIED",
    "human_visibility": "DENIED",
    "usage": "DEVELOPMENT_ONLY",
    "ground_truth": False,
}
GATES = {
    "G1": "local_execution",
    "G2": "no_remote_content",
    "G3": "no_cloud_fallback",
    "G4": "academic_internal_license",
    "G5": "pinned_artifact_runtime",
    "G6": "context_without_truncation",
    "G7": "validatable_structured_output",
    "G8": "effective_parameters",
    "G9": "isolated_stateless",
    "G10": "network_blocked_after_provisioning",
    "G11": "no_human_leakage",
    "G12": "complete_provenance",
}


class ExecutorError(ContractError):
    """Código constante; nunca incorpora conteúdo ou erro bruto de backend."""


def require(condition: bool, code: str = "S26_INVALID_CONTRACT") -> None:
    if not condition:
        raise ExecutorError(code)


def text(value: object) -> None:
    require(isinstance(value, str) and bool(value.strip()) and len(value) <= 500)


def number(value: object, *, nullable: bool = False) -> None:
    require(
        (nullable and value is None)
        or (
            isinstance(value, (int, float))
            and not isinstance(value, bool)
            and math.isfinite(value)
            and value >= 0
        )
    )


def json_value(value: object) -> None:
    try:
        encoded = json.dumps(value, allow_nan=False)
    except (ValueError, TypeError, RecursionError) as error:
        raise ExecutorError("S26_INVALID_JSON_VALUE") from error
    require(len(encoded) <= 32000)


def equal(left: object, right: object) -> bool:
    return fingerprint(left) == fingerprint(right)


def checked_hash(data: dict[str, Any], field: str) -> None:
    digest(data[field])
    require(
        data[field] == fingerprint({k: v for k, v in data.items() if k != field}),
        "S26_HASH_MISMATCH",
    )


def validate_descriptor(value: object) -> dict[str, Any]:
    d = object_fields(
        value,
        {
            "schema_version",
            "backend",
            "model",
            "tokenizer",
            "license",
            "policy",
            "endpoint_class",
            "context_window",
            "structured_output_support",
            "capabilities",
            "provenance_capabilities",
            "runtime_requirements",
            "synthetic_only",
            "descriptor_sha256",
        },
    )
    checked_hash(d, "descriptor_sha256")
    require(d["schema_version"] == "machine-executor-descriptor-v1")
    require(equal(d["policy"], LOCAL_POLICY), "S26_LOCAL_POLICY_REQUIRED")
    require(
        d["endpoint_class"] in ("IN_PROCESS", "LOCAL_PROCESS", "LOOPBACK", "PRIVATE_SELF_HOSTED")
    )
    backend = object_fields(d["backend"], {"kind", "name", "version", "artifact_sha256"})
    for k in ("kind", "name", "version"):
        text(backend[k])
    digest(backend["artifact_sha256"])
    model = object_fields(
        d["model"], {"family", "name", "revision", "artifact", "sha256", "size_bytes"}
    )
    for k in ("name", "revision", "artifact"):
        text(model[k])
    if model["family"] is not None:
        text(model["family"])
    digest(model["sha256"])
    require(type(model["size_bytes"]) is int and model["size_bytes"] >= 0)
    tokenizer = object_fields(d["tokenizer"], {"status", "name", "revision", "sha256"})
    require(tokenizer["status"] in ("IDENTIFIED", "NOT_APPLICABLE"))
    if tokenizer["status"] == "IDENTIFIED":
        text(tokenizer["name"])
        text(tokenizer["revision"])
        digest(tokenizer["sha256"])
    else:
        require(all(tokenizer[k] is None for k in ("name", "revision", "sha256")))
    license_ = object_fields(d["license"], {"identifier", "reference", "evidence_sha256"})
    for k in ("identifier", "reference"):
        text(license_[k])
    digest(license_["evidence_sha256"])
    require(type(d["context_window"]) is int and d["context_window"] > 0)
    require(d["structured_output_support"] in ("NATIVE", "VALIDATED_JSON", "NONE"))
    capabilities = object_fields(
        d["capabilities"], set(PARAMETERS) | {"backend_options", "model_options"}
    )
    require(all(v in ("SUPPORTED", "UNSUPPORTED", "NOT_APPLICABLE") for v in capabilities.values()))
    require(type(d["synthetic_only"]) is bool)
    provenance = object_fields(
        d["provenance_capabilities"],
        {"effective_parameters", "isolation", "network_evidence", "runtime_identity"},
    )
    require(all(type(v) is bool for v in provenance.values()))
    requirements = object_fields(
        d["runtime_requirements"], {"ram_bytes", "vram_bytes", "disk_bytes", "notes"}
    )
    for k in ("ram_bytes", "vram_bytes", "disk_bytes"):
        number(requirements[k], nullable=True)
    text(requirements["notes"])
    return d


def validate_configuration(value: object, descriptor: object) -> dict[str, Any]:
    d = validate_descriptor(descriptor)
    c = object_fields(value, set(PARAMETERS) | {"backend_options", "model_options"})
    json_value(c)
    for k, support in d["capabilities"].items():
        if support != "SUPPORTED":
            require(c[k] is None, "S26_UNSUPPORTED_PARAMETER")
        else:
            require(c[k] is not None, "S26_EFFECTIVE_PARAMETER_REQUIRED")
    for k in ("temperature", "top_p"):
        if c[k] is not None:
            number(c[k])
    if c["top_p"] is not None:
        require(c["top_p"] <= 1)
    for k in (
        "top_k",
        "seed",
        "max_output_tokens",
        "context_tokens",
        "batch",
        "threads",
        "gpu_layers",
    ):
        if c[k] is not None:
            require(type(c[k]) is int and c[k] >= 0)
    for k in ("max_output_tokens", "context_tokens", "batch", "threads"):
        if c[k] is not None:
            require(c[k] > 0)
    if c["context_tokens"] is not None:
        require(c["context_tokens"] <= d["context_window"])
    for k in ("reasoning", "grammar", "quantization", "precision", "device"):
        if c[k] is not None:
            text(c[k])
    if c["stop"] is not None:
        require(isinstance(c["stop"], list) and len(c["stop"]) <= 32)
        for stop in c["stop"]:
            text(stop)
    for k in ("backend_options", "model_options"):
        if c[k] is not None:
            require(isinstance(c[k], dict))
    return c


def validate_hardware(value: object) -> dict[str, Any]:
    h = object_fields(
        value,
        {
            "host_id",
            "os",
            "architecture",
            "cpu",
            "ram_available_bytes",
            "gpus",
            "vram_bytes",
            "disk_available_bytes",
        },
    )
    for k in ("host_id", "os", "architecture", "cpu"):
        text(h[k])
    for k in ("ram_available_bytes", "vram_bytes", "disk_available_bytes"):
        number(h[k], nullable=True)
    require(h["gpus"] is None or isinstance(h["gpus"], list))
    if h["gpus"] is not None:
        for gpu in h["gpus"]:
            text(gpu)
    return h


def validate_candidate(value: object) -> dict[str, Any]:
    c = object_fields(value, {"candidate_id", "origin", "descriptor", "configuration", "gates"})
    text(c["origin"])
    d = validate_descriptor(c["descriptor"])
    config = validate_configuration(c["configuration"], d)
    require(
        c["candidate_id"] == fingerprint({"descriptor": d, "configuration": config}),
        "S26_CANDIDATE_IDENTITY_MISMATCH",
    )
    gates = object_fields(c["gates"], set(GATES))
    for gate in gates.values():
        record = object_fields(gate, {"status", "evidence_sha256", "reason"})
        require(record["status"] in ("PASS", "FAIL", "UNKNOWN"))
        text(record["reason"])
        if record["status"] == "PASS" or record["evidence_sha256"] is not None:
            digest(record["evidence_sha256"])
    return c


def gate_failures(candidate: object) -> list[str]:
    c = validate_candidate(candidate)
    failed = {g for g, v in c["gates"].items() if v["status"] != "PASS"}
    d = c["descriptor"]
    if d["structured_output_support"] == "NONE":
        failed.add("G7")
    for capability, gate in (
        ("effective_parameters", "G8"),
        ("isolation", "G9"),
        ("network_evidence", "G10"),
        ("runtime_identity", "G12"),
    ):
        if not d["provenance_capabilities"][capability]:
            failed.add(gate)
    return sorted(failed, key=lambda key: int(key[1:]))


def code_revision(value: object) -> None:
    require(isinstance(value, str) and re.fullmatch(r"[0-9a-f]{40}", value) is not None)
