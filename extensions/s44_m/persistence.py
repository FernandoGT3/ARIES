"""Private immutable S44 attempts; reopening never reinvokes the classifier."""

from dataclasses import asdict
from pathlib import Path
from typing import Any

from s37_gcp_v2.adapter import LlamaClassifier
from s39_p.methods import SyntheticTransport
from s39_p.storage import create, private, save, software, unseal
from s42_m.graph import GraphState

from aries.classification.contracts import Classifier, PreparedReference
from aries.contracts import ContractError, RawDocument
from aries.extraction.workflow import file_hash
from aries.preprocessing import PreparedDocument
from aries.preprocessing.contracts import fingerprint, raw_fingerprint

from .graph import _classifier_identity, execute, validate


def review(state: dict[str, Any]) -> dict[str, Any]:
    """An engineering queue item, never HumanAnnotation or an adjudication."""
    row = state["row"]
    execution = row.get("classification_execution")
    classification = row["analysis"]["stages"]["classification"]["result"]
    reasons = sorted(state["errors"])
    route = execution["route"] if execution else "STOP_PREPARATION_FAILURE"
    pending = state["failed"] or route == "STOP_ABSTAINED"
    failures = [
        s["error_code"] for s in row["analysis"]["stages"].values() if s["status"] == "FAILED"
    ]
    return {
        "execution_id": state["execution_id"],
        "document_reference": state["reference"],
        "prepared_reference": row["analysis"]["stages"]["preparation"]["result"],
        "status": "PENDING" if pending else "NOT_REQUIRED",
        "kind": "TECHNICAL_FAILURE" if state["failed"] else "SEMANTIC_REVIEW" if pending else None,
        "route": route,
        "reason": execution["error_code"]
        if execution and execution["error_code"]
        else ";".join(failures)
        if failures
        else classification["reason_code"]
        if classification
        else "PREPARATION_FAILED",
        "failed_stages": reasons,
        "evidence": classification["evidence"] if classification else [],
        "classifier": execution["classifier"] if execution else None,
        "provenance": execution["provenance"] if execution else "SIMULATED",
        "human_decision": None,
        "scientific_validation": "NOT_PERFORMED",
    }


def reopen(
    directory: Path, raw: RawDocument, reference: dict[str, Any], expected_plan: str
) -> dict[str, Any]:
    plan = unseal(directory / "plan.json")
    if fingerprint(plan) != expected_plan:
        raise ContractError("ATTEMPT_PLAN_MISMATCH")
    result = unseal(directory / "result.json")
    if result["plan_sha256"] != expected_plan:
        raise ContractError("RESULT_PLAN_MISMATCH")
    state = result["state"]
    if state["reference"] != reference or state["execution_id"] != expected_plan:
        raise ContractError("ATTEMPT_IDENTITY_MISMATCH")
    if plan["raw_sha256"] != raw_fingerprint(raw) or plan["reference"] != reference:
        raise ContractError("ATTEMPT_SOURCE_MISMATCH")
    if state["row"]["classification_execution"]["provenance"] != plan["provenance"]:
        raise ContractError("ATTEMPT_PROVENANCE_MISMATCH")
    validate(state, raw, reference)
    document = PreparedDocument.from_mapping(state["row"]["prepared"])
    PreparedReference.from_mapping(plan["prepared"]).validate(document)
    if state["row"]["classification_execution"]["classifier"] != plan["classifier"]:
        raise ContractError("ATTEMPT_CLASSIFIER_MISMATCH")
    if result["review"] != review(state):
        raise ContractError("REVIEW_MISMATCH")
    return result


def persist(
    directory: Path,
    raw: RawDocument,
    reference: dict[str, Any],
    classifier: Classifier,
    *,
    prepared: PreparedDocument,
) -> dict[str, Any]:
    """Single local attempt. Existing incomplete directories require operator review.

    The caller supplies an offline classifier and authorized inputs. This function
    is not an authorization boundary for network transports or human use.
    """
    if (
        type(classifier) is not LlamaClassifier
        or type(classifier.transport) is not SyntheticTransport
    ):
        raise ContractError("SYNTHETIC_TRANSPORT_REQUIRED")
    if not prepared.matches_source(raw):
        raise ContractError("RAW_PREPARED_MISMATCH")
    files = software()
    root = Path(__file__).resolve().parents[2]
    for package in ("s42_m", "s44_m"):
        for path in (root / "extensions" / package).iterdir():
            if path.suffix in {".py", ".json"}:
                files[str(path.relative_to(root))] = file_hash(path)
    plan = {
        "schema": "s45-offline-attempt-v1",
        "raw_sha256": raw_fingerprint(raw),
        "reference": reference,
        "prepared": asdict(PreparedReference.of(prepared)),
        "classifier": _classifier_identity(classifier),
        "provenance": "SIMULATED",
        "scenario": classifier.transport.scenario,
        "software": files,
    }
    key = fingerprint(plan)
    directory = private(directory)
    if directory.exists():
        return reopen(directory, raw, reference, key)
    create(directory)
    save(directory / "plan.json", plan)
    # Exclusive plan precedes invocation; interruption cannot trigger an automatic retry.
    state: GraphState = execute(raw, reference, classifier, prepared=prepared, execution_id=key)
    payload = {k: v for k, v in state.items() if k != "raw"}
    save(
        directory / "result.json", {"plan_sha256": key, "state": payload, "review": review(payload)}
    )
    return reopen(directory, raw, reference, key)
