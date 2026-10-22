"""Classifier-in-LangGraph integration with external boundaries replaced offline."""

from datetime import datetime, timezone

import pytest
from s37_gcp.config import Settings
from s37_gcp.synthetic import CASES, documents
from s37_gcp_v2.adapter import LlamaClassifier
from s39_p.methods import SyntheticTransport
from s42_m import graph as base_graph
from s44_m import graph

from aries.contracts import ContractError, RawDocument


def source(index: int) -> tuple[RawDocument, dict, object]:
    instant = datetime(2026, 10, 9, tzinfo=timezone.utc)
    raw = RawDocument(
        document_id=f"s37-synthetic-{index}",
        document_version="1",
        source_id="s37-synthetic-v1",
        source_name="SYNTHETIC ENGINEERING ONLY",
        original_url=f"https://example.invalid/s37/{index}",
        collected_at=instant,
        original_text=CASES[index - 1],
        title="Synthetic technical probe",
        language="en",
    )
    reference = {
        "selection_key": f"s37-synthetic-{index}",
        "document_id": raw.document_id,
        "document_version": raw.document_version,
        "admission_file": f"urn:aries:s37:{index}",
        "source": {
            "source_id": raw.source_id,
            "source_name": raw.source_name,
            "original_url": raw.original_url,
        },
    }
    return raw, reference, documents()[index - 1]


def classifier(scenario: str = "standard") -> LlamaClassifier:
    return LlamaClassifier(
        SyntheticTransport(scenario),
        Settings(),
        now=lambda: datetime(2026, 10, 22, tzinfo=timezone.utc),
    )


def run(index: int, scenario: str = "standard"):
    raw, reference, prepared = source(index)
    return graph.execute(raw, reference, classifier(scenario), prepared=prepared)


def test_existing_graph_and_v2_classifier_forward_relevant():
    result = run(1)
    execution = result["row"]["classification_execution"]
    stages = result["row"]["analysis"]["stages"]
    assert execution["provenance"] == "SIMULATED"
    assert execution["route"] == "FORWARD_RELEVANT"
    assert execution["retrieval_consumed"] is False
    assert execution["classifier"]["expected_model"] == "gpt-oss-20b"
    assert execution["classifier"]["observed_model"] is None
    assert all(
        stages[name]["status"] == "SUCCEEDED" for name in base_graph.ORDER if name != "retrieval"
    )
    assert result["trace"] == [*base_graph.ORDER, "technical_validation"]
    assert result["retrieval"]["result"]["consumed_by_classifier"] is False


def test_irrelevant_and_abstention_stop_downstream():
    irrelevant = run(2)
    abstained = run(3)
    for result, route in (
        (irrelevant, "STOP_IRRELEVANT"),
        (abstained, "STOP_ABSTAINED"),
    ):
        assert result["row"]["classification_execution"]["route"] == route
        stages = result["row"]["analysis"]["stages"]
        assert stages["classification"]["status"] == "SUCCEEDED"
        assert all(
            stages[name]["status"] == "SKIPPED"
            for name in ("extraction", "summarization", "prioritization")
        )


@pytest.mark.parametrize(
    "scenario,status,error",
    [
        ("invalid", "INVALID_RESPONSE", "RESPONSE_REJECTED"),
        ("timeout", "OPERATIONAL_ERROR", "READ_TIMEOUT"),
        ("unexpected", "OPERATIONAL_ERROR", "CLASSIFIER_FAILED"),
    ],
)
def test_invalid_timeout_and_operational_failure_are_not_labels(scenario, status, error):
    result = run(1, scenario)
    execution = result["row"]["classification_execution"]
    assert execution["status"] == status
    assert execution["error_code"] == error
    assert execution["route"] == "STOP_FAILURE"
    assert result["row"]["analysis"]["stages"]["classification"]["result"] is None
    assert result["trace"] == ["preparation", "retrieval", "classification", "technical_validation"]


def test_contract_and_provenance_are_revalidated_without_executor():
    result = run(1)
    raw, reference, _ = source(1)
    graph.validate(result, raw, reference)
    result["row"]["classification_execution"]["route"] = "STOP_IRRELEVANT"
    with pytest.raises(ContractError, match="CLASSIFICATION_ROUTE_MISMATCH"):
        graph.validate(result, raw, reference)
    with pytest.raises(ContractError, match="OFFLINE_PROVENANCE_REQUIRED"):
        graph.execute(raw, reference, classifier(), prepared=documents()[0], provenance="LIVE")


def test_tests_use_classifier_protocol_without_cloud_or_http(monkeypatch):
    monkeypatch.setattr(
        "socket.create_connection", lambda *args, **kwargs: pytest.fail("network attempted")
    )
    result = run(1)
    assert result["row"]["classification_execution"]["status"] == "SUCCEEDED"
    # The graph still compiles from S42; no alternate StateGraph exists in S44.
    assert set(base_graph.build().get_graph().nodes) == {
        "__start__",
        *base_graph.ORDER,
        "technical_validation",
        "__end__",
    }
