"""A09 presentation tests: S34 fixtures are not admissible batch executions."""

import json
from copy import deepcopy

import pytest
from demo.s50.presentation import _evidence
from demo.s50.priority import explain
from test_prioritization import inputs

from aries.contracts import ContractError
from aries.prioritization.baseline import ConservativePrioritizer


def persisted(tmp_path, text):
    document, classification, extraction, summary = inputs(text)
    assessment = (
        ConservativePrioritizer()
        .assess(document, classification, extraction, summary, authorized=True)
        .to_mapping()
    )
    row = {
        "content_redacted": False,
        "identity": {
            "document_id": document.source_document_id,
            "document_version": document.source_document_version,
        },
        "priority": {
            "state": "S34_COMPATIBLE",
            "score": assessment["decision"]["review_priority"],
            "assessment": assessment,
            "alert_authorized": False,
        },
        "agents": {
            name: {"result": result.to_mapping()}
            for name, result in (
                ("classification", classification),
                ("extraction", extraction),
                ("summarization", summary),
            )
        },
    }
    path = tmp_path / "authored-priority.json"
    path.write_text(json.dumps(row))
    row = json.loads(path.read_text())
    evidence = _evidence("extraction", row["agents"]["extraction"]["result"])
    for i, e in enumerate(evidence):
        e["evidence_id"] = f"{i:064x}"
    return row, evidence


@pytest.mark.parametrize(
    "text,score,reason",
    [
        ("No recognized words.", 0, "NO_SUPPORTED_RESISTANCE_MENTION"),
        ("Antimicrobial resistance is a concern.", 1, "RESISTANCE_MENTION_ONLY"),
        ("Antibiotic resistance was detected.", 2, "SUPPORTED_AFFIRMATIVE_AMR_EVENT"),
        ("Antibiotic resistance was not detected.", 1, "NEGATED_EVENT"),
        ("Antibiotic resistance was possibly detected.", 1, "UNCERTAIN_EVENT"),
    ],
)
def test_persisted_decision_explained_without_reprioritization(
    tmp_path, monkeypatch, text, score, reason
):
    row, evidence = persisted(tmp_path, text)

    def forbidden(*args, **kwargs):
        pytest.fail("Recalculated A09 during presentation")

    monkeypatch.setattr(ConservativePrioritizer, "assess", forbidden)
    monkeypatch.setattr("aries.prioritization.contracts.decide", forbidden)
    value = explain(row, evidence)
    assert value["score"] == score
    assert value["alert_authorized"] is False
    assert value["explanation"]["eligibility"] == "ELIGIBLE"
    assert value["requires_human_review"] is (score > 0)
    assert value["explanation"]["review_performed"] == "NOT_OBSERVED"
    assert reason in json.dumps(value)
    for ref in value["explanation"]["references"]:
        assert ref["evidence_id"] in {e["evidence_id"] for e in evidence}
    assert "prepared_text" not in json.dumps(value)


@pytest.mark.parametrize(
    "state", ["NEEDS_HUMAN_REVIEW", "ABSTAINED", "NOT_RELEVANT", "INCOMPLETE", "PROCESSING_ERROR"]
)
def test_distinct_unscored_states(state):
    value = explain({"priority": {"state": state, "score": None, "alert_authorized": False}}, [])
    assert value["state"] == state
    assert value["score"] is None
    assert value["alert_authorized"] is False
    assert value["explanation"]["references"] == []
    if state == "NEEDS_HUMAN_REVIEW":
        assert value["reason"] == "EXTRACTION_POLICY_NOT_VALIDATED"
        assert value["explanation"]["review_status"] == "REQUIRED"


def test_redacted_missing_references_and_closed_projection(tmp_path):
    row, evidence = persisted(tmp_path, "Antibiotic resistance was not detected.")
    row["priority"]["private_field"] = "DO_NOT_EXPOSE"
    missing = explain(row, [])
    assert missing["explanation"]["reference_status"] == "NOT_AVAILABLE"
    assert all("evidence_id" not in r for r in missing["explanation"]["references"])
    row["content_redacted"] = True
    view = explain(row, evidence)
    assert view["explanation"]["reference_status"] == "REDACTED"
    assert view["explanation"]["references"] == []
    assert view["explanation"]["event_reviews"] == []
    assert all(key not in view for key in ("method", "version", "reason", "limitations"))
    assert "DO_NOT_EXPOSE" not in json.dumps(view)


@pytest.mark.parametrize(
    "corruption", ["hash", "identity", "upstream", "upstream_missing", "alert", "score"]
)
def test_rejects_incompatible_assessment(tmp_path, corruption):
    row, evidence = persisted(tmp_path, "Antibiotic resistance was detected.")
    row = deepcopy(row)
    if corruption == "hash":
        row["priority"]["assessment"]["result_sha256"] = "0" * 64
    elif corruption == "identity":
        row["identity"]["document_id"] = "wrong"
    elif corruption == "upstream":
        row["agents"]["extraction"]["result"]["result_sha256"] = "0" * 64
    elif corruption == "upstream_missing":
        row["agents"]["extraction"]["result"].pop("result_sha256")
    elif corruption == "alert":
        row["priority"]["alert_authorized"] = True
    else:
        row["priority"]["score"] = 1
    with pytest.raises(ContractError):
        explain(row, evidence)


def test_missing_priority_does_not_invent_score_or_review():
    for row, state in (
        ({}, "NOT_OBSERVED"),
        ({"status": "PREPARATION_FAILED"}, "INCOMPLETE"),
        ({"error": "EXECUTOR_FAILED"}, "PROCESSING_ERROR"),
    ):
        view = explain(row, [])
        assert view["state"] == state
        assert view["score"] is None
        assert view["explanation"]["review_status"] == "NOT_OBSERVED"
