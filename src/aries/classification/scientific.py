"""Gate deterministic evaluation reports without manufacturing scientific claims."""

from collections.abc import Mapping, Sequence
from typing import Any

from aries.classification.contracts import ClassificationResult
from aries.classification.corpus import Corpus, Split
from aries.classification.evaluation import evaluate
from aries.preprocessing import PreparedDocument


def evaluate_reference(
    corpus: Corpus,
    predictions: Sequence[ClassificationResult],
    documents: Mapping[str, PreparedDocument],
    *,
    split: Split | None = None,
    operational_errors: Mapping[str, str] | None = None,
    split_version: str | None = None,
) -> dict[str, Any]:
    """Validate the complete comparison, then expose an explicit evidence state."""
    report = evaluate(
        corpus,
        predictions,
        documents,
        split=split,
        operational_errors=operational_errors,
        split_version=split_version,
    )
    common = {
        "schema": "scientific-classification-evaluation-gate-v1",
        "evaluation_version": report["evaluation_version"],
        "corpus_id": report["corpus_id"],
        "corpus_version": report["corpus_version"],
        "corpus_sha256": report["corpus_sha256"],
        "example_count": report["example_count"],
        "resolved_reference_count": report["eligible_count"],
        "unresolved_reference_count": report["unresolved_gold_count"],
        "operational_error_count": report["overall_error_count"],
        "publication_claim_allowed": False,
    }
    if report["evaluation_status"] != "complete":
        return {
            **common,
            "status": "NOT_EVALUATED",
            "reason": "OPERATIONAL_ERRORS_PRESENT",
            "evaluation_report": None,
        }
    if report["eligible_count"] == 0:
        return {
            **common,
            "status": "NOT_EVALUATED",
            "reason": "NO_RESOLVED_REFERENCE",
            "evaluation_report": None,
        }
    if corpus.provenance == "synthetic":
        return {
            **common,
            "status": "ENGINEERING_ONLY",
            "reason": "SYNTHETIC_REFERENCE",
            "evaluation_report": report,
        }
    return {
        **common,
        "status": "REFERENCE_EVALUATED",
        "reason": "HUMAN_REFERENCE_REQUIRES_STUDY_GATES",
        "evaluation_report": report,
    }
