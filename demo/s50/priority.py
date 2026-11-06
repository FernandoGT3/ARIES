"""Allowlisted explanation of persisted A09; never run a prioritizer."""

from typing import Any

from aries.contracts import ContractError
from aries.prioritization.contracts import PriorityAssessment
from aries.prioritization.policy import METHOD, VERSION


def explain(row: dict[str, Any], evidence: list[dict[str, Any]]) -> dict[str, Any]:
    priority = row.get("priority")
    if priority is not None and (
        not isinstance(priority, dict) or priority.get("alert_authorized") is not False
    ):
        raise ContractError("S50_A09_NOT_CONSULTATIVE")
    value = priority or {}
    score = value.get("score")
    state = value.get("state", "NOT_OBSERVED")
    if priority is None:
        agents = row.get("agents", {})
        if row.get("error") or any(a.get("error") for a in agents.values()):
            state = "PROCESSING_ERROR"
        elif row.get("status") in {"PREPARATION_FAILED", "GRAPH_INCOMPLETE"}:
            state = "INCOMPLETE"
    if score is not None and (
        type(score) is not int or score not in range(3) or state != "S34_COMPATIBLE"
    ):
        raise ContractError("S50_A09_SCORE_NOT_ELIGIBLE")
    redacted = row.get("content_redacted") is not False
    result: dict[str, Any] = {
        "score": score,
        "state": state,
        "alert_authorized": False,
        "explanation": {
            "schema": "s50-a09-explanation-v1",
            "eligibility": "NOT_ELIGIBLE" if state == "NEEDS_HUMAN_REVIEW" else "NOT_OBSERVED",
            "review_status": "REQUIRED" if state == "NEEDS_HUMAN_REVIEW" else "NOT_OBSERVED",
            "review_performed": "NOT_OBSERVED",
            "reference_status": "REDACTED" if redacted else "NOT_AVAILABLE",
            "references": [],
            "event_reviews": [],
        },
    }
    explanation = result["explanation"]
    if state == "NEEDS_HUMAN_REVIEW":
        result["reason"] = "EXTRACTION_POLICY_NOT_VALIDATED"
        result["requires_human_review"] = True
    assessment = value.get("assessment")
    if assessment is None:
        return result
    if state != "S34_COMPATIBLE" or not isinstance(assessment, dict):
        raise ContractError("S50_A09_ASSESSMENT_INVALID")
    # from_mapping verifies the sealed representation, without decide()/assess().
    restored = PriorityAssessment.from_mapping(assessment)
    if (restored.method, restored.version) != (METHOD, VERSION) or (
        restored.decision.review_priority != score
    ):
        raise ContractError("S50_A09_ASSESSMENT_INVALID")
    for name, expected in (
        ("classification", restored.classification_sha256),
        ("extraction", restored.extraction_sha256),
        ("summarization", restored.summary_sha256),
    ):
        agent = row.get("agents", {}).get(name, {})
        observed = agent.get("result_sha256") or (agent.get("result") or {}).get("result_sha256")
        if observed != expected:
            raise ContractError("S50_A09_UPSTREAM_MISMATCH")
    identity = row.get("identity", row)
    if any(
        identity.get(key) != assessment["prepared"].get(f"source_{key}")
        for key in ("document_id", "document_version")
    ):
        raise ContractError("S50_A09_IDENTITY_MISMATCH")
    explanation.update(
        eligibility="ELIGIBLE",
        review_status="REQUIRED" if score > 0 else "NOT_INDICATED",
    )
    if redacted:
        return result
    result.update(
        method=restored.method,
        version=restored.version,
        reason=restored.decision.reason_code,
        requires_human_review=score > 0,
        limitations=list(restored.limitations),
    )
    explanation["assessment_sha256"] = assessment["result_sha256"]
    references = []
    reviews = []
    expected_references = 0
    for kind, identifiers in (
        ("mention", restored.decision.mention_ids),
        ("event", tuple(r.event_id for r in restored.decision.event_reviews)),
    ):
        for identifier in identifiers:
            expected_references += 1
            matches = [
                e
                for e in evidence
                if e.get("stage") == "extraction" and e.get(f"{kind}_id") == identifier
            ]
            if len(matches) == 1:
                references.append(
                    {"kind": kind, "id": identifier, "evidence_id": matches[0]["evidence_id"]}
                )
    resolved_event_ids = {r["id"] for r in references if r["kind"] == "event"}
    for review in restored.decision.event_reviews:
        if review.event_id not in resolved_event_ids:
            continue
        reviews.append(
            {
                "event_id": review.event_id,
                "negation": review.negation,
                "uncertainty": review.uncertainty,
                "reason_code": review.reason_code,
            }
        )
    explanation.update(
        references=references,
        event_reviews=reviews,
        reference_status="AVAILABLE"
        if expected_references > 0 and len(references) == expected_references
        else "NOT_AVAILABLE",
    )
    return result
