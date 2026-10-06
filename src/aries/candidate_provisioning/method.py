"""Aceitação S27 antes do ranking; preserva os contratos e fixtures S26."""

from copy import deepcopy
from typing import Any

from aries.annotation.checkpoint import seal
from aries.machine_executor.contracts import checked_hash, equal, require
from aries.machine_executor.selection import PROCEDURE, RANKING, create_plan, verify_plan
from aries.machine_executor.verification import evaluate_runs
from aries.preprocessing.contracts import fingerprint


def acceptance_policy() -> dict[str, Any]:
    """Fresh value: callers cannot mutate the canonical boundary."""
    return {
        "version": "machine-minimum-acceptance-v2",
        "needs_review_metric": "prediction.needs_review != expected.needs_review",
        "raw_abstention_frequency_in_ranking": False,
        "maximum_counts": {
            "critical": 0,
            "malformed": 0,
            "failures": 0,
            "classification_errors": 0,
            "needs_review_mismatch_count": 0,
            "evidence_errors": 0,
            "rationale_errors": 0,
        },
        "scope": "FINITE_SYNTHETIC_ENGINEERING_CANARIES_NOT_POPULATION_ESTIMATES",
        "no_eligible_status": "NO_ELIGIBLE_WINNER",
        "gates_and_provenance": "S26_G1_G12_AND_COMPLETE_VALID_PROVENANCE_REQUIRED",
        "semantic_failure": "NO_RETRY_NO_THRESHOLD_RELAXATION",
    }


def procedure() -> dict[str, Any]:
    p = deepcopy(PROCEDURE)
    p.update(
        version="machine-model-selection-procedure-v2",
        ranking=["needs_review_mismatch_count" if k == "review_errors" else k for k in RANKING],
        exclusions="S26 exclusions plus minimum acceptance before ranking",
        minimum_acceptance=acceptance_policy(),
        predecessor="machine-model-selection-procedure-v1",
    )
    return p


def create_method_plan(specification: object) -> dict[str, Any]:
    """Method envelope only; does not attest provisioning or freeze a concrete plan."""
    return seal(
        {
            "schema_version": "machine-method-plan-v2",
            "s26_plan": create_plan(specification),
            "procedure": procedure(),
            "concrete_plan_status": "NOT_FROZEN",
        },
        "plan_sha256",
    )


def verify_method_plan(value: dict[str, Any], anchor: str) -> dict[str, Any]:
    require(
        set(value)
        == {"schema_version", "s26_plan", "procedure", "concrete_plan_status", "plan_sha256"}
    )
    checked_hash(value, "plan_sha256")
    require(value["plan_sha256"] == anchor, "S27_ANCHOR_MISMATCH")
    require(value["schema_version"] == "machine-method-plan-v2")
    require(value["concrete_plan_status"] == "NOT_FROZEN")
    require(equal(value["procedure"], procedure()), "S27_POLICY_CHANGED")
    verify_plan(value["s26_plan"], value["s26_plan"]["plan_sha256"])
    return value


def accepts(assessment: dict[str, Any]) -> bool:
    if assessment["status"] != "CANDIDATE_ELIGIBLE":
        return False
    metrics = assessment["metrics"]
    return all(
        metrics[key] <= limit for key, limit in acceptance_policy()["maximum_counts"].items()
    )


def projected_assessments(plan: dict[str, Any], runs: object) -> list[dict[str, Any]]:
    """Raw S26 validation remains authoritative, including lineage and leakage checks."""
    values = evaluate_runs(plan["s26_plan"], runs)
    for a in values:
        if a["metrics"] is not None:
            a["metrics"]["needs_review_mismatch_count"] = a["metrics"].pop("review_errors")
    return values


def select_method(plan: dict[str, Any], runs: object, anchor: str) -> dict[str, Any]:
    verify_method_plan(plan, anchor)
    assessed = projected_assessments(plan, runs)
    for a in assessed:
        if not accepts(a):
            a.update(status="CANDIDATE_INELIGIBLE", rank=None)
    eligible = sorted(
        (a for a in assessed if a["status"] == "CANDIDATE_ELIGIBLE"),
        key=lambda a: tuple(a["rank"]),
    )
    return seal(
        {
            "schema_version": "machine-method-result-v2",
            "plan_sha256": anchor,
            "assessments": assessed,
            "ordered_candidates": [a["candidate_id"] for a in eligible],
            "winner": eligible[0]["candidate_id"] if eligible else None,
            "status": "DECISION_RECORDED" if eligible else "NO_ELIGIBLE_WINNER",
            "real_pass_authorized": False,
        },
        "result_sha256",
    )


def verify_method_result(
    result: dict[str, Any], plan: dict[str, Any], runs: object, anchor: str
) -> None:
    """Reconstruct acceptance independently; never call selector or accepts()."""
    verify_method_plan(plan, anchor)
    checked_hash(result, "result_sha256")
    expected = projected_assessments(plan, runs)
    eligible = {}
    for a in expected:
        m = a["metrics"]
        # Independent zero-tolerance predicate, deliberately not the main evaluator.
        ok = (
            a["status"] == "CANDIDATE_ELIGIBLE"
            and m is not None
            and all(
                m[k] == 0
                for k in (
                    "critical",
                    "malformed",
                    "failures",
                    "classification_errors",
                    "needs_review_mismatch_count",
                    "evidence_errors",
                    "rationale_errors",
                )
            )
        )
        if ok:
            eligible[a["candidate_id"]] = tuple(a["rank"])
        else:
            a.update(status="CANDIDATE_INELIGIBLE", rank=None)
    require(equal(result["assessments"], expected), "S27_ACCEPTANCE_MISMATCH")
    order = result["ordered_candidates"]
    require(isinstance(order, list) and all(isinstance(x, str) for x in order))
    require(len(order) == len(set(order)) and set(order) == set(eligible))
    require(all(eligible[a] < eligible[b] for a, b in zip(order, order[1:])))
    require(
        result
        == {
            "schema_version": "machine-method-result-v2",
            "plan_sha256": anchor,
            "assessments": expected,
            "ordered_candidates": order,
            "winner": order[0] if order else None,
            "status": "DECISION_RECORDED" if order else "NO_ELIGIBLE_WINNER",
            "real_pass_authorized": False,
            "result_sha256": fingerprint({k: v for k, v in result.items() if k != "result_sha256"}),
        }
    )
