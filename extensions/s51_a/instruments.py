"""Interfaces de revisão; não calculam métricas nem fabricam referência humana."""

from typing import Any

from aries.classification.contracts import digest, object_fields
from aries.contracts import ContractError

STATES = {"SUCCEEDED", "ABSTAINED", "INVALID_RESPONSE", "OPERATIONAL_ERROR", "SKIPPED"}


def reference_gate(
    reference: str, states: list[str], *, benchmark: dict[str, Any] | None = None
) -> dict[str, Any]:
    """Gate anterior ao evaluator existente; PASS não substitui sua validação de Corpus."""
    if reference not in {
        "CONTROLLED_FIXTURE",
        "UNLABELED_REAL",
        "ACADEMIC_OBSERVATION",
        "BENCHMARK",
    }:
        raise ContractError("S51_REFERENCE_KIND_INVALID")
    if not states or any(s not in STATES for s in states):
        raise ContractError("S51_OUTCOME_STATE_INVALID")
    status = "NOT_EVALUATED"
    reasons = []
    if reference in {"UNLABELED_REAL", "ACADEMIC_OBSERVATION"}:
        reasons.append("INDEPENDENT_COMPATIBLE_REFERENCE_MISSING")
    elif reference == "BENCHMARK":
        if benchmark is None:
            reasons.append("BENCHMARK_ELIGIBILITY_MISSING")
        else:
            object_fields(
                benchmark,
                {
                    "task",
                    "evidence_sha256",
                    "rights_verified",
                    "independent_reference",
                    "mapping_validated",
                    "status",
                },
            )
            digest(benchmark["evidence_sha256"])
            if (
                benchmark["task"] != "A05"
                or benchmark["status"] != "APPROVED_FOR_S51_METRICS"
                or any(
                    benchmark[k] is not True
                    for k in ("rights_verified", "independent_reference", "mapping_validated")
                )
            ):
                reasons.append("BENCHMARK_INCOMPATIBLE")
    if any(s in {"INVALID_RESPONSE", "OPERATIONAL_ERROR", "SKIPPED"} for s in states):
        reasons.append("COMPARISON_INCOMPLETE")
    if not reasons:
        status = (
            "ENGINEERING_ONLY"
            if reference == "CONTROLLED_FIXTURE"
            else "ELIGIBLE_FOR_CANONICAL_EVALUATOR"
        )
    return {
        "schema": "s51-reference-gate-v1",
        "status": status,
        "blockers": reasons,
        "observed_states": states,
        "metrics": None,
        "publication_claim_allowed": False,
        "alert_authorized": False,
    }


def paired_rag(conditions: list[dict[str, Any]]) -> None:
    """Valida desenho pareado somente; não cria índice, busca, grafo ou chamadas."""
    fields = {
        "condition",
        "documents_sha256",
        "model_sha256",
        "configuration_sha256",
        "limits_sha256",
        "reference_sha256",
        "index_sha256",
        "isolation_report_sha256",
    }
    if len(conditions) != 3:
        raise ContractError("S51_THREE_PAIRED_CONDITIONS_REQUIRED")
    for condition in conditions:
        object_fields(condition, fields)
        for key in fields - {"condition", "index_sha256"}:
            digest(condition[key])
        if condition["condition"] == "NO_CONTEXT":
            if condition["index_sha256"] is not None:
                raise ContractError("S51_NO_CONTEXT_HAS_INDEX")
        else:
            digest(condition["index_sha256"])
    if {c["condition"] for c in conditions} != {"NO_CONTEXT", "LEXICAL", "SEMANTIC"}:
        raise ContractError("S51_RAG_CONDITION_MISMATCH")
    for key in (
        "documents_sha256",
        "model_sha256",
        "configuration_sha256",
        "limits_sha256",
        "reference_sha256",
    ):
        if len({c[key] for c in conditions}) != 1:
            raise ContractError("S51_UNPAIRED_COMPARISON")
