"""Governed local baseline execution and exclusive, read-only reopening."""

from dataclasses import asdict
from datetime import datetime, timezone
from importlib.metadata import version
from pathlib import Path
from typing import Any

from s37_gcp.config import InferenceError
from s39_p.storage import create, hashes, private, save, software, unseal
from s42_m.graph import GraphState
from s44_m.graph import execute
from s44_m.graph import validate as validate_graph

from aries.annotation.rights import RightsRecord
from aries.classification import RuleBaselineClassifier
from aries.classification.contracts import ClassificationResult
from aries.contracts import ContractError, RawDocument
from aries.extraction.contracts import ExtractionResult
from aries.extraction.workflow import file_hash
from aries.functional_pipeline.contracts import stage
from aries.preprocessing import PreparedDocument
from aries.preprocessing.contracts import fingerprint, raw_fingerprint
from aries.prioritization.contracts import PriorityAssessment
from aries.summarization.contracts import SummaryResult

from . import SCHEMA
from .normalization import normalize
from .normalization import validate as validate_normalization
from .priority import route

FILES = ("plan.json", "result.json")


def implementation() -> dict[str, Any]:
    root = Path(__file__).resolve().parents[2]
    found = software()
    for package in ("s42_m", "s44_m", "s47"):
        for path in sorted((root / "extensions" / package).glob("*.py")):
            found[str(path.relative_to(root))] = file_hash(path)
    return {
        "files": found,
        "dependencies": {
            name: version(name) for name in ("langgraph", "langchain-core", "faiss-cpu")
        },
    }


def admission(
    raw: RawDocument, rights: RightsRecord, *, authorization: str, valid_until: datetime
) -> dict[str, Any]:
    payload = asdict(raw)
    payload["collected_at"] = raw.collected_at.isoformat()
    value = {
        "raw": payload,
        "rights": rights.to_mapping(),
        "authorization": authorization,
        "purpose": "S47_OFFLINE_LOCAL",
        "valid_until": valid_until.isoformat(),
    }
    validate_admission(value)
    return value


def validate_admission(
    value: dict[str, Any], *, require_active: bool = True, revoked: bool = False
) -> RawDocument:
    try:
        if set(value) != {"raw", "rights", "authorization", "purpose", "valid_until"}:
            raise ContractError("ADMISSION_FIELDS")
        raw = RawDocument(
            **{**value["raw"], "collected_at": datetime.fromisoformat(value["raw"]["collected_at"])}
        )
        rights = RightsRecord.from_mapping(value["rights"])
        until = datetime.fromisoformat(value["valid_until"])
        if (
            not rights.internal_allowed
            or rights.artifact_sha256 != raw_fingerprint(raw)
            or value["purpose"] != "S47_OFFLINE_LOCAL"
            or not isinstance(value["authorization"], str)
            or not value["authorization"].strip()
            or until.tzinfo is None
            or (require_active and (revoked or until <= datetime.now(timezone.utc)))
        ):
            raise ContractError("ADMISSION_NOT_AUTHORIZED")
        return raw
    except ContractError:
        raise
    except (KeyError, TypeError, ValueError) as error:
        raise ContractError("INVALID_ADMISSION") from error


def reference(value: dict[str, Any], *, require_active: bool = True) -> dict[str, Any]:
    raw = validate_admission(value, require_active=require_active)
    return {
        "selection_key": fingerprint([raw.document_id, raw.document_version, raw_fingerprint(raw)]),
        "document_id": raw.document_id,
        "document_version": raw.document_version,
        "source": {
            "source_id": raw.source_id,
            "source_name": raw.source_name,
            "original_url": raw.original_url,
        },
        "admission_file": "plan.json#admission",
        "admission_sha256": fingerprint(value),
    }


def normalization_node(state: GraphState) -> dict[str, Any]:
    steps = state["row"]["analysis"]["stages"]
    result = stage(None)
    if steps["extraction"]["status"] == "SUCCEEDED":
        try:
            result = stage(
                normalize(
                    PreparedDocument.from_mapping(state["row"]["prepared"]),
                    ClassificationResult.from_mapping(steps["classification"]["result"]),
                    ExtractionResult.from_mapping(steps["extraction"]["result"]),
                )
            )
        except Exception:
            result = stage(None, "NORMALIZATION_FAILED_OR_INVALID")
    return {"normalization": result, "trace": [*state["trace"], "normalization"]}


def processing_status(state: dict[str, Any]) -> str:
    if state["failed"]:
        return "FAILED"
    if state.get("normalization", {}).get("status") == "FAILED":
        return "PARTIAL"
    return "COMPLETE"


def priority_projection(state: dict[str, Any]) -> dict[str, Any]:
    steps = state["row"]["analysis"]["stages"]
    if steps["classification"]["status"] != "SUCCEEDED":
        return {
            "schema": "s47-priority-v1",
            "state": "UPSTREAM_FAILED",
            "score": None,
            "alert_authorized": False,
        }
    extraction = steps["extraction"]["result"]
    summary = steps["summarization"]["result"]
    priority = steps["prioritization"]["result"]
    # Never execute the prioritizer during projection/reopening.
    if extraction is not None and summary is not None and priority is None:
        return {
            "schema": "s47-priority-v1",
            "state": "PRIORITIZATION_FAILED",
            "score": None,
            "alert_authorized": False,
        }
    return route(
        PreparedDocument.from_mapping(state["row"]["prepared"]),
        ClassificationResult.from_mapping(steps["classification"]["result"]),
        ExtractionResult.from_mapping(extraction) if extraction else None,
        SummaryResult.from_mapping(summary) if summary else None,
        existing=PriorityAssessment.from_mapping(priority) if priority else None,
    )


def run(value: dict[str, Any], output: Path, *, normalization: bool = True) -> dict[str, Any]:
    if type(normalization) is not bool:
        raise ContractError("BOOLEAN_NORMALIZATION_REQUIRED")
    raw = validate_admission(value)
    plan = {
        "schema": SCHEMA,
        "admission": value,
        "normalization": normalization,
        "method": "RULE_BASELINE",
        "software": implementation(),
    }
    output = private(output)
    if output.exists():
        result = reopen(output)
        if fingerprint(unseal(output / "plan.json")) != fingerprint(plan):
            raise ContractError("EXECUTION_PLAN_CONFLICT")
        return result
    try:
        create(output)
    except FileExistsError as error:
        # Concurrent run won the exclusive mkdir after our exists() check.
        raise ContractError("OUTPUT_MUST_BE_NEW_AND_INDEPENDENT") from error
    save(output / "plan.json", plan)
    state = execute(
        raw,
        reference(value),
        RuleBaselineClassifier(),
        provenance="RULE_BASELINE",
        execution_id=fingerprint(plan),
        after_extraction=normalization_node if normalization else None,
    )
    stored = {k: v for k, v in state.items() if k != "raw"}
    result = {
        "schema": SCHEMA,
        "processing_status": processing_status(stored),
        "plan_sha256": fingerprint(plan),
        "state": stored,
        "priority": priority_projection(stored),
        "retrieval_consumed": False,
        "scientific_evaluation": "NOT_PERFORMED",
    }
    save(output / "result.json", result)
    save(
        output / "receipt.json",
        {"schema": SCHEMA, "files": hashes(output, FILES), "complete": True},
    )
    return reopen(output)


def reopen(output: Path, *, revoked: bool = False) -> dict[str, Any]:
    """No graph, agent, preparation or retrieval calls; incomplete runs fail closed."""
    try:
        return _reopen(output, revoked=revoked)
    except ContractError:
        raise
    except (KeyError, TypeError, ValueError, InferenceError) as error:
        # InferenceError: strict JSON parser on a partial/in-progress artifact
        # (e.g. receipt.json still being written by a concurrent run).
        raise ContractError("INVALID_S47_ARTIFACT") from error


def _reopen(output: Path, *, revoked: bool = False) -> dict[str, Any]:
    output = private(output)
    receipt = unseal(output / "receipt.json")
    if receipt != {"schema": SCHEMA, "files": hashes(output, FILES), "complete": True}:
        raise ContractError("RECEIPT_MISMATCH")
    plan, result = (unseal(output / n) for n in FILES)
    if (
        set(plan) != {"schema", "admission", "normalization", "method", "software"}
        or type(plan["normalization"]) is not bool
        or set(result)
        != {
            "schema",
            "processing_status",
            "plan_sha256",
            "state",
            "priority",
            "retrieval_consumed",
            "scientific_evaluation",
        }
        or plan["schema"] != SCHEMA
        or plan["method"] != "RULE_BASELINE"
        or plan["software"] != implementation()
        or result["schema"] != SCHEMA
        or result["plan_sha256"] != fingerprint(plan)
        or result["retrieval_consumed"] is not False
        or result["scientific_evaluation"] != "NOT_PERFORMED"
    ):
        raise ContractError("EXECUTION_IDENTITY_MISMATCH")
    raw = validate_admission(plan["admission"], revoked=revoked)
    _validate_stored(plan, result, raw)
    return result


def _validate_stored(
    plan: dict[str, Any],
    result: dict[str, Any],
    raw: RawDocument,
    *,
    require_active: bool = True,
) -> None:
    state = result["state"]
    if result["processing_status"] != processing_status(state):
        raise ContractError("PROCESSING_STATUS_MISMATCH")
    ref = reference(plan["admission"], require_active=require_active)
    if state["reference"] != ref or state["execution_id"] != fingerprint(plan):
        raise ContractError("STATE_IDENTITY_MISMATCH")
    validate_graph(state, raw, ref, allow_normalization=plan["normalization"])
    execution = state["row"].get("classification_execution")
    if execution and execution["provenance"] != "RULE_BASELINE":
        raise ContractError("PROVENANCE_MISMATCH")
    trace = state["trace"]
    if plan["normalization"] and "summarization" in trace:
        if (
            trace.count("normalization") != 1
            or trace.index("normalization") != trace.index("extraction") + 1
        ):
            raise ContractError("NORMALIZATION_TRACE_MISMATCH")
        normalized = state["normalization"]
        extraction = state["row"]["analysis"]["stages"]["extraction"]["result"]
        if extraction:
            if normalized != stage(None, "NORMALIZATION_FAILED_OR_INVALID"):
                if normalized["status"] != "SUCCEEDED" or normalized["error_code"] is not None:
                    raise ContractError("NORMALIZATION_MISSING")
                validate_normalization(
                    normalized["result"], ExtractionResult.from_mapping(extraction)
                )
        elif normalized != stage(None):
            raise ContractError("UNEXPECTED_NORMALIZATION")
    elif not plan["normalization"] and ("normalization" in state or "normalization" in trace):
        raise ContractError("UNEXPECTED_NORMALIZATION")
    if fingerprint(result["priority"]) != fingerprint(priority_projection(state)):
        raise ContractError("PRIORITY_PROJECTION_MISMATCH")


def audit(output: Path, *, revoked: bool = False) -> dict[str, Any]:
    """Return content-free historical integrity even after access expiry/revocation.

    This validates immutable envelopes and lineage. Full contract revalidation is
    reported only when the recorded software is current; it never grants display.
    """
    try:
        output = private(output)
        receipt = unseal(output / "receipt.json")
        observed = hashes(output, FILES)
        if receipt != {"schema": SCHEMA, "files": observed, "complete": True}:
            raise ContractError("RECEIPT_MISMATCH")
        plan, result = (unseal(output / name) for name in FILES)
        if (
            set(plan) != {"schema", "admission", "normalization", "method", "software"}
            or set(result)
            != {
                "schema",
                "processing_status",
                "plan_sha256",
                "state",
                "priority",
                "retrieval_consumed",
                "scientific_evaluation",
            }
            or plan["schema"] != SCHEMA
            or type(plan["normalization"]) is not bool
            or plan["method"] != "RULE_BASELINE"
            or result["schema"] != SCHEMA
            or result["plan_sha256"] != fingerprint(plan)
            or result["retrieval_consumed"] is not False
            or result["scientific_evaluation"] != "NOT_PERFORMED"
        ):
            raise ContractError("EXECUTION_IDENTITY_MISMATCH")
        raw = validate_admission(plan["admission"], require_active=False)
        expected_reference = reference(plan["admission"], require_active=False)
        state = result["state"]
        if (
            state["reference"] != expected_reference
            or state["execution_id"] != fingerprint(plan)
            or result["processing_status"] != processing_status(state)
        ):
            raise ContractError("STATE_IDENTITY_MISMATCH")
        execution = state["row"].get("classification_execution")
        if execution is not None and execution["provenance"] != "RULE_BASELINE":
            raise ContractError("PROVENANCE_MISMATCH")
        until = datetime.fromisoformat(plan["admission"]["valid_until"])
        access_status = (
            "REVOKED" if revoked else "EXPIRED" if until <= datetime.now(timezone.utc) else "ACTIVE"
        )
        current = plan["software"] == implementation()
        if current:
            _validate_stored(plan, result, raw, require_active=False)
        return {
            "schema": "s47-historical-audit-v1",
            "bundle_schema": SCHEMA,
            "plan_sha256": fingerprint(plan),
            "result_sha256": fingerprint(result),
            "files": observed,
            "processing_status": result["processing_status"],
            "route": execution["route"] if execution is not None else "PREPARATION_FAILED",
            "provenance": execution["provenance"] if execution is not None else "RULE_BASELINE",
            "access_status": access_status,
            "content_available": False,
            "software_current": current,
            "contract_revalidation": "VERIFIED" if current else "ORIGINAL_SOFTWARE_REQUIRED",
            "artifact_sha256": raw_fingerprint(raw),
            "scientific_evaluation": result["scientific_evaluation"],
        }
    except ContractError:
        raise
    except (KeyError, TypeError, ValueError) as error:
        raise ContractError("INVALID_S47_ARTIFACT") from error
