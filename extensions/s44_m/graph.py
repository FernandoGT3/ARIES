"""Inject a contractual Classifier into the existing S42 StateGraph.

This module never opens a cloud session or network connection.  LIVE remains an
S41/S42/S43 control-plane responsibility. S47 adds explicit RULE_BASELINE execution
without changing the historical SIMULATED/HISTORICAL_REPLAY defaults.
"""

from collections.abc import Callable, Mapping
from copy import deepcopy
from dataclasses import asdict
from time import perf_counter
from typing import Any

from langsmith import tracing_context
from s37_gcp.config import MODEL_SHA256, RUNTIME_COMMIT
from s37_p.workflow import context as admission_context
from s37_p.workflow import failed_preparation
from s42_m.graph import GraphState, build, initial
from s42_m.retrieval import Retriever
from s42_m.retrieval import validate as validate_retrieval

from aries.classification import RuleBaselineClassifier
from aries.classification.contracts import (
    ClassificationError,
    ClassificationResult,
    Classifier,
    Decision,
    Label,
    PreparedReference,
)
from aries.contracts import ContractError, RawDocument
from aries.extraction.contracts import ExtractionResult
from aries.extraction.rules import RuleExtractor
from aries.functional_pipeline.contracts import FunctionalAnalysisResult, stage
from aries.preprocessing import PreparedDocument
from aries.prioritization.baseline import ConservativePrioritizer
from aries.prioritization.contracts import PriorityAssessment
from aries.summarization.baseline import ExtractiveBaseline
from aries.summarization.contracts import SummaryResult

from . import SCHEMA

PROVENANCE = {"SIMULATED", "HISTORICAL_REPLAY", "RULE_BASELINE"}
ROUTES = {"FORWARD_RELEVANT", "STOP_IRRELEVANT", "STOP_ABSTAINED", "STOP_FAILURE"}
INVALID_RESPONSE_CODES = {
    "INVALID_JSON",
    "INVALID_RESPONSE_ENVELOPE",
    "INCOMPLETE_COMPLETION",
    "EMPTY_COMPLETION",
    "INVALID_USAGE",
    "OUTPUT_TOKEN_LIMIT_EXCEEDED",
    "INVALID_CLASSIFICATION_CONTRACT",
    "INVALID_EVIDENCE_SCHEMA",
    "EVIDENCE_NOT_FOUND",
    "EVIDENCE_AMBIGUOUS",
}


def _preparation(document: PreparedDocument) -> Any:
    def apply(state: GraphState) -> dict[str, Any]:
        clock = perf_counter()
        if not document.matches_source(state["raw"]):
            raise ContractError("RAW_PREPARED_MISMATCH")
        result = FunctionalAnalysisResult.of(admission_context(state["reference"]), document)
        result.stages["preparation"] = stage(asdict(PreparedReference.of(document)))
        row = {**state["row"], "prepared": document.to_mapping(), "analysis": result.to_mapping()}
        return {
            "row": row,
            "trace": ["preparation"],
            "durations": {"preparation": perf_counter() - clock},
        }

    return apply


def _classifier_identity(classifier: Classifier) -> dict[str, Any]:
    settings = getattr(classifier, "settings", None)
    is_llama = getattr(classifier, "classifier_id", None) == "s37-gcp-llama"
    return {
        "classifier_id": classifier.classifier_id,
        "classifier_version": classifier.version,
        "configuration_version": classifier.configuration_version,
        "task_version": classifier.task_version,
        "label_guide_version": classifier.label_guide_version,
        "expected_model": getattr(settings, "model", None) if is_llama else None,
        "expected_model_sha256": MODEL_SHA256 if is_llama else None,
        "expected_runtime_commit": RUNTIME_COMMIT if is_llama else None,
        "observed_model": None,
        "observed_runtime_commit": None,
    }


def _execution(
    classifier: Classifier,
    provenance: str,
    *,
    status: str,
    route: str,
    result: ClassificationResult | None = None,
    error_code: str | None = None,
) -> dict[str, Any]:
    telemetry = deepcopy(getattr(classifier, "last_telemetry", None))
    return {
        "schema": SCHEMA,
        "provenance": provenance,
        "status": status,
        "route": route,
        "error_code": error_code,
        "classifier": _classifier_identity(classifier),
        "result_sha256": result.result_sha256 if result is not None else None,
        "transport_telemetry": telemetry,
        "retrieval_consumed": False,
        "scientific_validation": "NOT_PERFORMED",
    }


def execute(
    raw: RawDocument,
    reference: dict[str, Any],
    classifier: Classifier,
    *,
    prepared: PreparedDocument | None = None,
    retriever: Retriever | None = None,
    provenance: str = "SIMULATED",
    execution_id: str = "s44-offline",
    after_extraction: Callable[[GraphState], dict[str, Any]] | None = None,
) -> GraphState:
    """Run one document through the existing graph with an injected classifier."""
    if provenance not in PROVENANCE:
        raise ContractError("OFFLINE_PROVENANCE_REQUIRED")
    if provenance == "RULE_BASELINE" and type(classifier) is not RuleBaselineClassifier:
        raise ContractError("EXACT_BASELINE_REQUIRED")
    search = retriever or Retriever()

    def classification(state: GraphState) -> dict[str, Any]:
        clock = perf_counter()
        row = deepcopy(state["row"])
        errors = dict(state["errors"])
        document = PreparedDocument.from_mapping(row["prepared"])
        failed = False
        try:
            result = classifier.classify(document)
            if not isinstance(result, ClassificationResult):
                raise ContractError("CLASSIFIER_RESULT_REQUIRED")
            result.validate(document)
            if (
                result.classifier_id != classifier.classifier_id
                or result.classifier_version != classifier.version
                or result.configuration_version != classifier.configuration_version
                or result.task_version != classifier.task_version
                or result.label_guide_version != classifier.label_guide_version
            ):
                raise ContractError("CLASSIFIER_IDENTITY_MISMATCH")
            row["analysis"]["stages"]["classification"] = stage(result.to_mapping())
            if result.decision == Decision.ABSTAINED:
                route, status = "STOP_ABSTAINED", "ABSTAINED"
            elif result.label == Label.RELEVANT:
                route, status = "FORWARD_RELEVANT", "SUCCEEDED"
            else:
                route, status = "STOP_IRRELEVANT", "SUCCEEDED"
            row["classification_execution"] = _execution(
                classifier, provenance, status=status, route=route, result=result
            )
        except ContractError as error:
            errors["classification"] = type(error).__name__
            row["analysis"]["stages"]["classification"] = stage(
                None, "CLASSIFICATION_FAILED_OR_INVALID"
            )
            row["classification_execution"] = _execution(
                classifier,
                provenance,
                status="INVALID_RESPONSE",
                route="STOP_FAILURE",
                error_code="RESPONSE_REJECTED",
            )
            failed = True
        except ClassificationError as error:
            errors["classification"] = type(error).__name__
            row["analysis"]["stages"]["classification"] = stage(
                None, "CLASSIFICATION_FAILED_OR_INVALID"
            )
            invalid = error.code in INVALID_RESPONSE_CODES
            row["classification_execution"] = _execution(
                classifier,
                provenance,
                status="INVALID_RESPONSE" if invalid else "OPERATIONAL_ERROR",
                route="STOP_FAILURE",
                error_code="RESPONSE_REJECTED" if invalid else error.code,
            )
            failed = True
        except Exception as error:
            errors["classification"] = type(error).__name__
            row["analysis"]["stages"]["classification"] = stage(
                None, "CLASSIFICATION_FAILED_OR_INVALID"
            )
            row["classification_execution"] = _execution(
                classifier,
                provenance,
                status="OPERATIONAL_ERROR",
                route="STOP_FAILURE",
                error_code="CLASSIFIER_FAILED",
            )
            failed = True
        return {
            "row": row,
            "errors": errors,
            "failed": failed,
            "trace": [*state["trace"], "classification"],
            "durations": {**state["durations"], "classification": perf_counter() - clock},
        }

    def downstream(name: str) -> Any:
        def apply(state: GraphState) -> dict[str, Any]:
            clock = perf_counter()
            row = deepcopy(state["row"])
            errors = dict(state["errors"])
            failed = False
            if row["classification_execution"]["route"] != "FORWARD_RELEVANT":
                return {
                    "row": row,
                    "errors": errors,
                    "failed": False,
                    "trace": [*state["trace"], name],
                    "durations": {**state["durations"], name: perf_counter() - clock},
                }
            document = PreparedDocument.from_mapping(row["prepared"])
            steps = row["analysis"]["stages"]
            classification_result = ClassificationResult.from_mapping(
                steps["classification"]["result"]
            )
            try:
                if name == "extraction":
                    result: Any = RuleExtractor().extract(document, classification_result)
                    result.validate(document, classification_result)
                elif name == "summarization":
                    extraction = ExtractionResult.from_mapping(steps["extraction"]["result"])
                    result = ExtractiveBaseline().summarize(
                        document, classification_result, extraction, authorized=True
                    )
                    result.validate(document, classification_result, extraction, authorized=True)
                else:
                    extraction = ExtractionResult.from_mapping(steps["extraction"]["result"])
                    summary = SummaryResult.from_mapping(steps["summarization"]["result"])
                    result = ConservativePrioritizer().assess(
                        document, classification_result, extraction, summary, authorized=True
                    )
                    result.validate(
                        document, classification_result, extraction, summary, authorized=True
                    )
                steps[name] = stage(result.to_mapping())
            except Exception as error:
                errors[name] = type(error).__name__
                steps[name] = stage(None, name.upper() + "_FAILED_OR_INVALID")
                failed = True
            return {
                "row": row,
                "errors": errors,
                "failed": failed,
                "trace": [*state["trace"], name],
                "durations": {**state["durations"], name: perf_counter() - clock},
            }

        return apply

    def technical(state: GraphState) -> dict[str, Any]:
        validate(state, raw, reference, allow_normalization=after_extraction is not None)
        return {"trace": [*state["trace"], "technical_validation"]}

    overrides = {
        "classification": classification,
        "extraction": downstream("extraction"),
        "summarization": downstream("summarization"),
        "prioritization": downstream("prioritization"),
        "technical_validation": technical,
    }
    if prepared is not None:
        overrides["preparation"] = _preparation(prepared)
    with tracing_context(enabled=False):
        value: GraphState = build(
            search, overrides=overrides, after_extraction=after_extraction
        ).invoke(initial(raw, reference, execution_id, SCHEMA), config={"recursion_limit": 16})
    return value


def validate(
    state: Mapping[str, Any],
    raw: RawDocument,
    reference: dict[str, Any],
    *,
    allow_normalization: bool = False,
) -> None:
    """Reparse contracts and routes without calling a graph, classifier or retriever."""
    if allow_normalization:
        state = {**state, "trace": [s for s in state["trace"] if s != "normalization"]}
    elif "normalization" in state["trace"] or "normalization" in state:
        raise ContractError("NORMALIZATION_NOT_ENABLED")
    row = state["row"]
    if row["prepared"] is None:
        expected_row = initial(raw, reference, state["execution_id"], SCHEMA)["row"]
        expected_row["analysis"] = failed_preparation(reference)
        expected_row["analysis"]["stages"]["preparation"] = stage(
            None, "PREPARATION_FAILED_OR_INVALID"
        )
        if (
            row != expected_row
            or state["failed"] is not True
            or set(state["errors"]) != {"preparation"}
        ):
            raise ContractError("INVALID_PREPARATION_FAILURE")
        if state["trace"] not in (["preparation"], ["preparation", "technical_validation"]):
            raise ContractError("INVALID_FAILURE_TRACE")
        return
    if set(row) != {"selection_key", "prepared", "analysis", "classification_execution"}:
        raise ContractError("INVALID_ROW_FIELDS")
    if row["selection_key"] != reference["selection_key"]:
        raise ContractError("ROW_IDENTITY_MISMATCH")
    document = PreparedDocument.from_mapping(row["prepared"])
    if not document.matches_source(raw):
        raise ContractError("RAW_PREPARED_MISMATCH")
    analysis = FunctionalAnalysisResult.from_mapping(row["analysis"])
    expected = FunctionalAnalysisResult.of(admission_context(reference), document)
    if {k: v for k, v in analysis.to_mapping().items() if k != "stages"} != {
        k: v for k, v in expected.to_mapping().items() if k != "stages"
    }:
        raise ContractError("ANALYSIS_IDENTITY_MISMATCH")
    PreparedReference.from_mapping(analysis.stages["preparation"]["result"]).validate(document)
    if state["retrieval"]["status"] == "SUCCEEDED":
        validate_retrieval(state["retrieval"]["result"], document)
    execution = row["classification_execution"]
    if (
        set(execution)
        != {
            "schema",
            "provenance",
            "status",
            "route",
            "error_code",
            "classifier",
            "result_sha256",
            "transport_telemetry",
            "retrieval_consumed",
            "scientific_validation",
        }
        or execution["schema"] != SCHEMA
        or execution["provenance"] not in PROVENANCE
        or execution["route"] not in ROUTES
        or execution["retrieval_consumed"] is not False
        or execution["scientific_validation"] != "NOT_PERFORMED"
    ):
        raise ContractError("INVALID_CLASSIFICATION_EXECUTION")
    stages = analysis.stages
    if execution["route"] == "STOP_FAILURE":
        if (
            execution["status"] not in {"INVALID_RESPONSE", "OPERATIONAL_ERROR"}
            or not isinstance(execution["error_code"], str)
            or not execution["error_code"]
            or execution["result_sha256"] is not None
            or state["failed"] is not True
            or "classification" not in state["errors"]
        ):
            raise ContractError("INVALID_FAILURE_STATE")
        if stages["classification"] != stage(None, "CLASSIFICATION_FAILED_OR_INVALID"):
            raise ContractError("INVALID_CLASSIFICATION_FAILURE")
        if any(
            stages[name] != stage(None)
            for name in ("extraction", "summarization", "prioritization")
        ):
            raise ContractError("DEPENDENT_STAGE_EXECUTED")
        return
    result = ClassificationResult.from_mapping(stages["classification"]["result"])
    result.validate(document)
    identity = execution["classifier"]
    if execution["provenance"] == "RULE_BASELINE" and identity != _classifier_identity(
        RuleBaselineClassifier()
    ):
        raise ContractError("EXACT_BASELINE_REQUIRED")
    if (
        result.result_sha256 != execution["result_sha256"]
        or result.classifier_id != identity["classifier_id"]
        or result.classifier_version != identity["classifier_version"]
        or result.configuration_version != identity["configuration_version"]
        or result.task_version != identity["task_version"]
        or result.label_guide_version != identity["label_guide_version"]
    ):
        raise ContractError("CLASSIFIER_IDENTITY_MISMATCH")
    expected_route = (
        "STOP_ABSTAINED"
        if result.decision == Decision.ABSTAINED
        else "FORWARD_RELEVANT"
        if result.label == Label.RELEVANT
        else "STOP_IRRELEVANT"
    )
    if (
        execution["status"]
        != ("ABSTAINED" if result.decision == Decision.ABSTAINED else "SUCCEEDED")
        or execution["error_code"] is not None
    ):
        raise ContractError("INVALID_SUCCESS_STATE")
    if execution["route"] != expected_route:
        raise ContractError("CLASSIFICATION_ROUTE_MISMATCH")
    if expected_route != "FORWARD_RELEVANT":
        if state["failed"] is not False:
            raise ContractError("INVALID_SUCCESS_STATE")
        if any(
            stages[name] != stage(None)
            for name in ("extraction", "summarization", "prioritization")
        ):
            raise ContractError("STOPPED_DOCUMENT_ADVANCED")
        return
    downstream_names = ("extraction", "summarization", "prioritization")
    failures = [name for name in downstream_names if stages[name]["status"] == "FAILED"]
    if failures:
        if len(failures) != 1 or state["failed"] is not True:
            raise ContractError("INVALID_DOWNSTREAM_FAILURE")
        name = failures[0]
        index = downstream_names.index(name)
        if (
            stages[name] != stage(None, name.upper() + "_FAILED_OR_INVALID")
            or name not in state["errors"]
        ):
            raise ContractError("INVALID_DOWNSTREAM_FAILURE")
        if any(stages[n] != stage(None) for n in downstream_names[index + 1 :]):
            raise ContractError("DEPENDENT_STAGE_EXECUTED")
        if index >= 1:
            extraction = ExtractionResult.from_mapping(stages["extraction"]["result"])
            extraction.validate(document, result)
        if index >= 2:
            summary = SummaryResult.from_mapping(stages["summarization"]["result"])
            summary.validate(document, result, extraction, authorized=True)
        expected_trace = [
            "preparation",
            "retrieval",
            "classification",
            *downstream_names[: index + 1],
        ]
        if state["trace"] not in (expected_trace, [*expected_trace, "technical_validation"]):
            raise ContractError("INVALID_FAILURE_TRACE")
        return
    if state["failed"] is not False:
        raise ContractError("INVALID_SUCCESS_STATE")
    extraction = ExtractionResult.from_mapping(stages["extraction"]["result"])
    extraction.validate(document, result)
    summary = SummaryResult.from_mapping(stages["summarization"]["result"])
    summary.validate(document, result, extraction, authorized=True)
    PriorityAssessment.from_mapping(stages["prioritization"]["result"]).validate(
        document, result, extraction, summary, authorized=True
    )
