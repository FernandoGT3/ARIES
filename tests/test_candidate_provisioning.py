"""S27 synthetic method checks; no model, downloads or calibration inputs."""

import copy
import json
from unittest.mock import patch

import pytest
from test_machine_executor import candidate, change_output, rehash, runs, spec

from aries.candidate_provisioning.method import (
    acceptance_policy,
    create_method_plan,
    procedure,
    select_method,
    verify_method_plan,
    verify_method_result,
)
from aries.contracts import ContractError
from aries.machine_executor.benchmark import assess, benchmark
from aries.machine_executor.contracts import GATES


@pytest.mark.parametrize(
    "expected,prediction", [(True, True), (False, False), (False, True), (True, False)]
)
def test_abstention_is_mismatch_not_frequency(expected, prediction):
    case = next(c for c in benchmark()["cases"] if c["expected"]["needs_review"] == expected)
    output = copy.deepcopy(case["expected"])
    output.update(needs_review=prediction, label=None if prediction else "relevant")
    assert assess(json.dumps(output), case)["review_errors"] == int(expected != prediction)
    assert "raw_abstention_count" not in procedure()["ranking"]
    assert "review_errors" not in procedure()["ranking"]
    assert "needs_review_mismatch_count" in procedure()["ranking"]


@pytest.mark.parametrize(
    "winner,failed", [("A", []), ("B", []), ("A", ["B"]), ("B", ["A"]), (None, ["A", "B"])]
)
def test_acceptance_before_ranking(winner, failed):
    candidates = [candidate(name) for name in "AB"]
    ids = {name: c["candidate_id"] for name, c in zip("AB", candidates)}
    plan = create_method_plan(spec(candidates))
    rows = runs(plan["s26_plan"])
    for row in rows:
        # RAM is the first variable cost after exact semantic/stability ties.
        row["provenance"]["peak_ram_bytes"] = 1 if row["candidate_id"] == ids.get(winner) else 100
        if row["candidate_id"] in [ids[n] for n in failed] and row["case_id"] == "clear-amr":
            change_output(row, needs_review=True, label=None)
    result = select_method(plan, rows, plan["plan_sha256"])
    assert result["winner"] == ids.get(winner)
    if winner is None:
        assert result["status"] == "NO_ELIGIBLE_WINNER"
    with (
        patch("aries.candidate_provisioning.method.accepts", side_effect=AssertionError),
        patch("aries.candidate_provisioning.method.select_method", side_effect=AssertionError),
        patch("aries.machine_executor.selection.create_plan", side_effect=AssertionError),
    ):
        verify_method_result(result, plan, rows, plan["plan_sha256"])


@pytest.mark.parametrize("gate", GATES)
@pytest.mark.parametrize("status", ["FAIL", "UNKNOWN"])
def test_gates_cannot_be_compensated(gate, status):
    c = candidate()
    c["gates"][gate]["status"] = status
    plan = create_method_plan(spec([c]))
    result = select_method(plan, [], plan["plan_sha256"])
    assert result["winner"] is None
    verify_method_result(result, plan, [], plan["plan_sha256"])


@pytest.mark.parametrize(
    "kind",
    ["critical", "malformed", "classification", "rationale", "evidence", "missing_provenance"],
)
def test_zero_tolerance_even_with_low_cost(kind):
    plan = create_method_plan(spec())
    rows = runs(plan["s26_plan"])
    row = next(r for r in rows if r["case_id"] == "clear-amr")
    if kind == "critical":
        row["provenance"]["network_used"] = True
    elif kind == "missing_provenance":
        del row["provenance"]["network_evidence_sha256"]
    elif kind == "malformed":
        change_output(row, extra="forbidden")
    elif kind == "classification":
        change_output(row, label="irrelevant")
    elif kind == "rationale":
        change_output(row, rationale_rule="INCIDENTAL_DRUG")
    else:
        change_output(row, evidence=[])
    result = select_method(plan, rows, plan["plan_sha256"])
    assert result["winner"] is None
    verify_method_result(result, plan, rows, plan["plan_sha256"])


@pytest.mark.parametrize(
    "mutation", ["threshold", "benchmark", "runtime", "configuration", "membership", "artifact"]
)
def test_rehashed_plan_corruption_and_external_anchor(mutation):
    plan = create_method_plan(spec())
    anchor = plan["plan_sha256"]
    if mutation == "threshold":
        plan["procedure"]["minimum_acceptance"]["maximum_counts"]["classification_errors"] = 1
    elif mutation == "benchmark":
        plan["procedure"]["benchmark_sha256"] = "f" * 64
    elif mutation == "membership":
        plan["s26_plan"]["candidates"] = []
    else:
        c = plan["s26_plan"]["candidates"][0]
        if mutation == "runtime":
            c["descriptor"]["backend"]["version"] = "changed"
        elif mutation == "configuration":
            c["configuration"]["seed"] = 47
        else:
            c["descriptor"]["model"]["sha256"] = "e" * 64
    rehash(plan, "plan_sha256")
    with pytest.raises(ContractError):
        verify_method_plan(plan, anchor)
    with pytest.raises(ContractError):
        verify_method_plan(plan, plan["plan_sha256"])


def test_policy_immutable_replay_and_no_false_concrete_freeze():
    policy = acceptance_policy()
    policy["maximum_counts"]["classification_errors"] = 20
    assert acceptance_policy()["maximum_counts"]["classification_errors"] == 0
    a, b = candidate("a"), candidate("b", seed=False)
    p = create_method_plan(spec([a, b]))
    assert p == create_method_plan(spec([b, a]))
    assert p["concrete_plan_status"] == "NOT_FROZEN"
    assert not p["s26_plan"]["cross_seed_rank"]
    result = select_method(p, runs(p["s26_plan"]), p["plan_sha256"])
    result["winner"] = None
    rehash(result, "result_sha256")
    with pytest.raises(ContractError):
        verify_method_result(result, p, runs(p["s26_plan"]), p["plan_sha256"])
