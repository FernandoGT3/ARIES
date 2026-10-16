"""Reabertura do recibo GCP v2, sem transporte, parser de geração ou classificação."""

import math
from dataclasses import asdict
from pathlib import Path
from typing import Any

from s37_gcp.config import MODEL_REVISION, Settings
from s37_gcp_v2.protocol import LOCATOR_VERSION, SYSTEM_PROMPT, request

from aries.classification.contracts import (
    ClassificationResult,
    PreparedReference,
    instant_from_json,
    object_fields,
)
from aries.contracts import ContractError
from aries.preprocessing import PreparedDocument
from aries.preprocessing.contracts import fingerprint

from .methods import Method, check_identity
from .storage import hashes, read, software

FILES = ("plan.json", "report.json", "attempt-1.json", "attempt-2.json", "attempt-3.json")


def checked_hash(value: dict[str, Any]) -> None:
    body = dict(value)
    if body.pop("sha256", None) != fingerprint(body):
        raise ContractError("HISTORICAL_HASH_MISMATCH")


def duration(value: object) -> None:
    if (
        isinstance(value, bool)
        or not isinstance(value, (int, float))
        or not math.isfinite(value)
        or value < 0
    ):
        raise ContractError("INVALID_DURATION")


def reopen(directory: Path, documents: list[PreparedDocument]) -> list[dict[str, Any]]:
    before = hashes(directory, FILES)
    plan, report = read(directory / "plan.json"), read(directory / "report.json")
    settings = Settings()
    descriptor = Method("LLM_EXPERIMENTAL", "HISTORICAL_REPLAY").descriptor()
    refs = [asdict(PreparedReference.of(p)) for p in documents]
    expected_code = {
        name.removeprefix("experimental/"): digest
        for name, digest in software().items()
        if name.startswith("experimental/")
    }
    if (
        plan.get("schema_version") != "s37-synthetic-run-v2"
        or plan.get("purpose") != "SYNTHETIC_ENGINEERING_ONLY"
        or plan.get("rights_basis") != "PROJECT_AUTHORED_SYNTHETIC_INPUTS_ONLY"
        or plan.get("inputs") != refs
        or len(documents) != 3
        or plan.get("software") != expected_code
        or plan.get("configuration") != asdict(settings)
        or plan.get("configuration_sha256") != descriptor["configuration_version"]
        or plan.get("adapter_version") != descriptor["classifier_version"]
        or plan.get("prompt_version") != descriptor["prompt_version"]
        or plan.get("parser_version") != descriptor["parser_version"]
        or plan.get("prompt_sha256") != fingerprint(SYSTEM_PROMPT)
        or plan.get("expected_model_sha256") != descriptor["expected_model_sha256"]
        or plan.get("expected_runtime_commit") != descriptor["expected_runtime_commit"]
        or plan.get("expected_model_revision") != MODEL_REVISION
        or plan.get("contract_version") != "ClassificationResult/1"
        or plan.get("locator_version") != LOCATOR_VERSION
        or plan.get("wire_evidence_fields") != ["field", "quote"]
        or plan.get("response_format") != {"type": "json_object"}
        or plan.get("reasoning_format") != "deepseek"
        or plan.get("reasoning_effort") != "low"
        or plan.get("stream") is not False
        or plan.get("max_generation_requests") != 3
        or plan.get("wire_request_sha256") != [fingerprint(request(p, settings)) for p in documents]
        or plan.get("generation_retries") != 0
    ):
        raise ContractError("HISTORICAL_PLAN_INCOMPATIBLE")
    checked_hash(report)
    object_fields(
        report,
        {
            "run_id",
            "started_at",
            "finished_at",
            "duration_seconds",
            "readiness_seconds",
            "readiness_error",
            "attempt_count",
            "valid_results",
            "operational_errors",
            "attempt_hashes",
            "plan_sha256",
            "scientific_evaluation",
            "vm_memory_bytes",
            "vm_cost_usd",
            "vm_final_state",
            "sha256",
        },
    )
    duration(report["duration_seconds"])
    if report["plan_sha256"] != fingerprint(plan) or (
        report["attempt_count"],
        report["valid_results"],
        report["operational_errors"],
        report["readiness_error"],
    ) != (3, 3, 0, None):
        raise ContractError("HISTORICAL_REPORT_INCOMPATIBLE")
    start, finish = (instant_from_json(report[n]) for n in ("started_at", "finished_at"))
    if finish < start:
        raise ContractError("HISTORICAL_TIME_MISMATCH")
    rows = []
    for i, document in enumerate(documents, 1):
        attempt = read(directory / f"attempt-{i}.json")
        object_fields(
            attempt,
            {
                "attempt_id",
                "input",
                "result",
                "error_code",
                "duration_seconds",
                "telemetry",
                "sha256",
            },
        )
        checked_hash(attempt)
        if (
            attempt["input"] != refs[i - 1]
            or attempt["error_code"] is not None
            or attempt["attempt_id"] != f"{report['run_id']}:{i}"
        ):
            raise ContractError("HISTORICAL_ATTEMPT_MISMATCH")
        result = ClassificationResult.from_mapping(attempt["result"])
        result.validate(document)
        check_identity(result, descriptor)
        if not start <= result.created_at <= finish:
            raise ContractError("HISTORICAL_TIME_MISMATCH")
        duration(attempt["duration_seconds"])
        telemetry = object_fields(
            attempt["telemetry"], {"connect_seconds", "response_seconds", "usage"}
        )
        duration(telemetry["connect_seconds"])
        duration(telemetry["response_seconds"])
        if telemetry["usage"] is not None:
            usage = object_fields(
                telemetry["usage"], {"prompt_tokens", "completion_tokens", "total_tokens"}
            )
            if (
                any(type(n) is not int or n < 0 or n > 1000000 for n in usage.values())
                or usage["total_tokens"] != usage["prompt_tokens"] + usage["completion_tokens"]
                or usage["completion_tokens"] > settings.max_tokens
            ):
                raise ContractError("HISTORICAL_USAGE_INVALID")
        rows.append(attempt)
    if (
        report["attempt_hashes"] != [r["sha256"] for r in rows]
        or hashes(directory, FILES) != before
    ):
        raise ContractError("HISTORICAL_MEMBERSHIP_OR_CHANGE")
    return rows
