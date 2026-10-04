"""Verificação independente do builder/importer; diagnósticos estritamente agregados."""

import math
from typing import Any

from aries.annotation.checkpoint import IntegrationError
from aries.classification.contracts import EvidenceSpan, Label, instant_from_json, object_fields
from aries.preprocessing.contracts import fingerprint
from aries.provisional_labeling.contracts import PASSES, POLICY, PROMPT, PROMPT_VERSION, Source


def checked_hash(value: dict[str, Any], field: str) -> None:
    if value[field] != fingerprint({k: v for k, v in value.items() if k != field}):
        raise IntegrationError("S25_HASH_MISMATCH")


def verify_request(value: object, source: Source, pass_id: str) -> dict[str, Any]:
    source.validate()
    data = object_fields(
        value,
        {
            "schema_version",
            "machine_pass_id",
            "policy",
            "binding",
            "prompt_version",
            "prompt",
            "protocol_texts",
            "items",
            "request_sha256",
        },
    )
    checked_hash(data, "request_sha256")
    constants = {
        "schema_version": "provisional-machine-request-v1",
        "machine_pass_id": pass_id,
        "policy": POLICY,
        "binding": source.binding(pass_id),
        "prompt_version": PROMPT_VERSION,
        "prompt": PROMPT,
        "protocol_texts": source.protocol_texts,
    }
    if any(fingerprint(data[k]) != fingerprint(v) for k, v in constants.items()):
        raise IntegrationError("S25_REQUEST_BINDING_MISMATCH")
    original = source.packages[PASSES[pass_id]]["items"]
    if not isinstance(data["items"], list) or len(data["items"]) != 60:
        raise IntegrationError("S25_MEMBERSHIP_MISMATCH")
    for received, expected in zip(data["items"], original, strict=True):
        row = object_fields(received, {"input", "input_sha256"})
        if row["input_sha256"] != fingerprint(expected) or fingerprint(row["input"]) != fingerprint(
            expected
        ):
            raise IntegrationError("S25_INPUT_MISMATCH")
    return data


def required_text(value: object, limit: int) -> None:
    if not isinstance(value, str) or not value.strip() or len(value) > limit:
        raise IntegrationError("S25_TEXT_INVALID")


def verify_pass(value: object, request: object, source: Source, pass_id: str) -> dict[str, Any]:
    inputs = verify_request(request, source, pass_id)
    data = object_fields(
        value,
        {
            "schema_version",
            "machine_pass_id",
            "request_sha256",
            "policy",
            "runtime",
            "execution_id",
            "isolation",
            "annotations",
            "pass_sha256",
        },
    )
    checked_hash(data, "pass_sha256")
    if (
        data["schema_version"] != "provisional-machine-pass-v1"
        or data["machine_pass_id"] != pass_id
        or data["request_sha256"] != inputs["request_sha256"]
        or fingerprint(data["policy"]) != fingerprint(POLICY)
        or data["isolation"] != "PROCESS_SEPARATION_DECLARED_NOT_ATTESTED"
    ):
        raise IntegrationError("S25_PASS_BINDING_MISMATCH")
    required_text(data["execution_id"], 200)
    runtime = object_fields(
        data["runtime"], {"provider", "model_id", "model_version", "runtime_id", "parameters"}
    )
    for key in ("provider", "model_id", "runtime_id"):
        required_text(runtime[key], 200)
    if runtime["model_version"] is not None:
        required_text(runtime["model_version"], 200)
    parameters = runtime["parameters"]
    if not isinstance(parameters, dict) or len(parameters) > 30:
        raise IntegrationError("S25_PARAMETERS_INVALID")
    for key, parameter in parameters.items():
        required_text(key, 100)
        if not (parameter is None or type(parameter) in {str, int, bool, float}):
            raise IntegrationError("S25_PARAMETERS_INVALID")
        if isinstance(parameter, float) and not math.isfinite(parameter):
            raise IntegrationError("S25_PARAMETERS_INVALID")
        if isinstance(parameter, str) and len(parameter) > 500:
            raise IntegrationError("S25_PARAMETERS_INVALID")
    rows = data["annotations"]
    if not isinstance(rows, list) or len(rows) != 60:
        raise IntegrationError("S25_MEMBERSHIP_MISMATCH")
    counts = {"relevant": 0, "irrelevant": 0, "needs_review": 0}
    for raw, expected in zip(rows, inputs["items"], strict=True):
        row = object_fields(
            raw,
            {
                "schema_version",
                "example_id",
                "machine_pass_id",
                "input_sha256",
                "label",
                "needs_review",
                "review_reason",
                "rationale",
                "evidence",
            },
        )
        if (
            row["schema_version"] != "provisional-machine-annotation-v1"
            or row["machine_pass_id"] != pass_id
            or row["example_id"] != expected["input"]["example_id"]
            or row["input_sha256"] != expected["input_sha256"]
        ):
            raise IntegrationError("S25_ANNOTATION_BINDING_MISMATCH")
        required_text(row["rationale"], 1000)
        if type(row["needs_review"]) is not bool:
            raise IntegrationError("S25_NEEDS_REVIEW_INVALID")
        if row["needs_review"]:
            if (
                row["label"] is not None
                or row["review_reason"] != "INSUFFICIENT_OR_AMBIGUOUS_EVIDENCE"
            ):
                raise IntegrationError("S25_NEEDS_REVIEW_INVALID")
            counts["needs_review"] += 1
        else:
            if (
                row["label"] not in (Label.RELEVANT.value, Label.IRRELEVANT.value)
                or row["review_reason"] is not None
            ):
                raise IntegrationError("S25_LABEL_INVALID")
            counts[row["label"]] += 1
        evidence = row["evidence"]
        if (
            not isinstance(evidence, list)
            or len(evidence) > 20
            or (not row["needs_review"] and not evidence)
        ):
            raise IntegrationError("S25_EVIDENCE_INVALID")
        for item in evidence:
            span = EvidenceSpan.from_mapping(item)
            text = expected["input"][span.field]
            if not isinstance(text, str) or span.end > len(text):
                raise IntegrationError("S25_EVIDENCE_INVALID")
    return {
        "status": "PROVISIONAL_PASS_VERIFIED",
        "machine_pass_id": pass_id,
        "count": 60,
        "counts": counts,
        "pass_sha256": data["pass_sha256"],
        "request_sha256": inputs["request_sha256"],
        "ground_truth": False,
        "isolation": data["isolation"],
        "human_annotation": "NOT PERFORMED",
    }


def compare(a: object, b: object, requests: dict[str, Any], source: Source) -> dict[str, Any]:
    reports = [verify_pass(v, requests[p], source, p) for p, v in zip(PASSES, (a, b), strict=True)]
    # Validated above; no scientific evaluator, agreement or uncertainty metric.
    assert isinstance(a, dict) and isinstance(b, dict)
    if a["execution_id"] == b["execution_id"]:
        raise IntegrationError("S25_DISTINCT_EXECUTIONS_REQUIRED")
    left = {r["example_id"]: r for r in a["annotations"]}
    same = different = unresolved = 0
    for row in b["annotations"]:
        other = left[row["example_id"]]
        if row["needs_review"] or other["needs_review"]:
            unresolved += 1
        elif row["label"] == other["label"]:
            same += 1
        else:
            different += 1
    return {
        "status": "MACHINE_STABILITY_DIAGNOSTIC_ONLY",
        "passes": reports,
        "same_label": same,
        "different_label": different,
        "any_needs_review": unresolved,
        "human_agreement": "NOT CALCULATED",
        "scientific_evaluation": "NOT PERFORMED",
    }


def verify_generation_receipt(value: object, batch: dict[str, Any]) -> dict[str, Any]:
    """Tempos declarados pelo executor, separados do manifesto e da importação."""
    data = object_fields(
        value,
        {
            "schema_version",
            "execution_id",
            "request_sha256",
            "pass_sha256",
            "started_at",
            "finished_at",
            "provenance",
            "receipt_sha256",
        },
    )
    checked_hash(data, "receipt_sha256")
    if (
        data["schema_version"] != "provisional-machine-generation-receipt-v1"
        or data["provenance"] != "EXECUTOR_DECLARED_NOT_ATTESTED"
        or any(data[k] != batch[k] for k in ("execution_id", "request_sha256", "pass_sha256"))
        or instant_from_json(data["finished_at"]) < instant_from_json(data["started_at"])
    ):
        raise IntegrationError("S25_GENERATION_RECEIPT_INVALID")
    return data
