"""Consultative routing; experimental extractions never receive S34 scores."""

from typing import Any

from aries.classification.contracts import ClassificationResult, Decision, Label
from aries.contracts import ContractError
from aries.extraction.contracts import ExtractionResult
from aries.preprocessing import PreparedDocument
from aries.prioritization.baseline import ConservativePrioritizer
from aries.prioritization.contracts import PriorityAssessment
from aries.summarization.contracts import SummaryResult


def route(
    document: PreparedDocument,
    classification: ClassificationResult,
    extraction: ExtractionResult | None,
    summary: SummaryResult | None,
    *,
    existing: PriorityAssessment | None = None,
) -> dict[str, Any]:
    classification.validate(document)
    value: dict[str, Any] = {
        "schema": "s47-priority-v1",
        "alert_authorized": False,
        "score": None,
        "assessment": None,
        "classification_sha256": classification.result_sha256,
        "extraction_sha256": None,
    }
    if classification.decision == Decision.ABSTAINED:
        return {**value, "state": "ABSTAINED"}
    if classification.label != Label.RELEVANT:
        return {**value, "state": "NOT_RELEVANT"}
    if extraction is None:
        return {**value, "state": "INCOMPLETE"}
    extraction.validate(document, classification)
    if summary is not None:
        summary.validate(document, classification, extraction, authorized=True)
    value["extraction_sha256"] = extraction.to_mapping()["result_sha256"]
    if (extraction.method, extraction.version) != ("rule-extractor", "limited-en-v1"):
        if existing is not None:
            raise ContractError("EXPERIMENTAL_SCORE_FORBIDDEN")
        return {
            **value,
            "state": "NEEDS_HUMAN_REVIEW",
            "reason": "EXTRACTION_POLICY_NOT_VALIDATED",
            "extraction": extraction.to_mapping(),
        }
    if summary is None:
        return {**value, "state": "INCOMPLETE"}
    assessment = existing or ConservativePrioritizer().assess(
        document, classification, extraction, summary, authorized=True
    )
    assessment.validate(document, classification, extraction, summary, authorized=True)
    return {
        **value,
        "state": "S34_COMPATIBLE",
        "score": assessment.decision.review_priority,
        "assessment": assessment.to_mapping(),
    }
