"""Classifier-in-LangGraph integration with external boundaries replaced offline."""

import sys
from datetime import datetime, timezone
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "extensions"))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "experimental"))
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


@pytest.mark.parametrize(
    "component,method,stage_name",
    [
        ("RuleExtractor", "extract", "extraction"),
        ("ExtractiveBaseline", "summarize", "summarization"),
        ("ConservativePrioritizer", "assess", "prioritization"),
    ],
)
def test_downstream_failure_is_auditable(monkeypatch, component, method, stage_name):
    def fail(*args, **kwargs):
        raise RuntimeError("private text must not be logged")

    monkeypatch.setattr(getattr(graph, component), method, fail)
    value = run(1)
    assert value["failed"]
    assert value["row"]["analysis"]["stages"][stage_name]["status"] == "FAILED"
    raw, ref, _ = source(1)
    graph.validate(value, raw, ref)
    assert "private text" not in repr(value["errors"])


def test_preparation_failure_is_auditable(monkeypatch):
    def fail(*args, **kwargs):
        raise RuntimeError("preparation unavailable")

    raw, ref, _ = source(1)
    monkeypatch.setattr(base_graph.Preprocessor, "prepare", fail)
    value = graph.execute(raw, ref, classifier())
    assert value["failed"]
    assert value["trace"] == ["preparation", "technical_validation"]
    graph.validate(value, raw, ref)


def test_failure_state_tampering_rejected():
    value = run(1, "invalid")
    value["row"]["classification_execution"]["status"] = "SUCCEEDED"
    raw, ref, _ = source(1)
    with pytest.raises(ContractError, match="INVALID_FAILURE_STATE"):
        graph.validate(value, raw, ref)


@pytest.mark.parametrize(
    "index,scenario,pending",
    [
        (1, "standard", False),
        (2, "standard", False),
        (3, "standard", True),
        (1, "invalid", True),
        (1, "timeout", True),
    ],
)
def test_persistence_reopens_without_reinvocation(tmp_path, monkeypatch, index, scenario, pending):
    from s44_m.persistence import persist

    monkeypatch.chdir(tmp_path)
    (tmp_path / "data").mkdir()
    raw, ref, prepared = source(index)
    instance = classifier(scenario)
    folder = tmp_path / "data" / "attempt"
    value = persist(folder, raw, ref, instance, prepared=prepared)
    assert value["review"]["status"] == ("PENDING" if pending else "NOT_REQUIRED")
    assert value["review"]["human_decision"] is None
    monkeypatch.setattr(instance, "classify", lambda *a: pytest.fail("reinvoked"))
    assert persist(folder, raw, ref, instance, prepared=prepared) == value
    changed = {**ref, "selection_key": "different"}
    with pytest.raises(ContractError, match="ATTEMPT_PLAN_MISMATCH"):
        persist(folder, raw, changed, instance, prepared=prepared)
    (folder / "result.json").unlink()
    with pytest.raises(ContractError):
        persist(folder, raw, ref, instance, prepared=prepared)


def test_persistence_rejects_different_scenario_and_rehashed_review(tmp_path, monkeypatch):
    import json

    from s39_p.storage import seal, unseal
    from s44_m.persistence import persist, reopen

    monkeypatch.chdir(tmp_path)
    (tmp_path / "data").mkdir()
    raw, ref, prepared = source(1)
    folder = tmp_path / "data" / "attempt"
    value = persist(folder, raw, ref, classifier(), prepared=prepared)
    with pytest.raises(ContractError, match="ATTEMPT_PLAN_MISMATCH"):
        persist(folder, raw, ref, classifier("invalid"), prepared=prepared)
    altered = unseal(folder / "result.json")
    altered["review"]["human_decision"] = "approved"
    (folder / "result.json").write_text(json.dumps(seal(altered)))
    with pytest.raises(ContractError, match="REVIEW_MISMATCH"):
        reopen(folder, raw, ref, value["plan_sha256"])


@pytest.mark.parametrize(
    "stage_name,component,method",
    [
        ("extraction", "RuleExtractor", "extract"),
        ("summarization", "ExtractiveBaseline", "summarize"),
        ("prioritization", "ConservativePrioritizer", "assess"),
    ],
)
def test_missing_downstream_result_preserves_valid_predecessors(
    monkeypatch, stage_name, component, method
):
    monkeypatch.setattr(getattr(graph, component), method, lambda *a, **k: None)
    value = run(1)
    stages = value["row"]["analysis"]["stages"]
    names = ["extraction", "summarization", "prioritization"]
    index = names.index(stage_name)
    assert all(stages[n]["status"] == "SUCCEEDED" for n in names[:index])
    assert stages[stage_name]["status"] == "FAILED"
    assert all(stages[n]["status"] == "SKIPPED" for n in names[index + 1 :])
    assert stages["classification"]["result"]["label"] == "relevant"
    raw, ref, _ = source(1)
    graph.validate(value, raw, ref)


@pytest.mark.parametrize("field,value", [("provenance", "HISTORICAL_REPLAY")])
def test_persistence_rejects_resealed_provenance(tmp_path, monkeypatch, field, value):
    import json

    from s39_p.storage import seal, unseal
    from s44_m.persistence import persist, reopen, review

    monkeypatch.chdir(tmp_path)
    (tmp_path / "data").mkdir()
    raw, ref, prepared = source(1)
    folder = tmp_path / "data" / "attempt"
    saved = persist(folder, raw, ref, classifier(), prepared=prepared)
    altered = unseal(folder / "result.json")
    altered["state"]["row"]["classification_execution"][field] = value
    altered["review"] = review(altered["state"])
    (folder / "result.json").write_text(json.dumps(seal(altered)))
    with pytest.raises(ContractError, match="ATTEMPT_PROVENANCE_MISMATCH"):
        reopen(folder, raw, ref, saved["plan_sha256"])


def test_concurrent_attempt_has_only_one_executor(tmp_path, monkeypatch):
    from concurrent.futures import ThreadPoolExecutor
    from threading import Event

    from s44_m import persistence

    monkeypatch.chdir(tmp_path)
    (tmp_path / "data").mkdir()
    raw, ref, prepared = source(1)
    folder = tmp_path / "data" / "attempt"
    entered, release = Event(), Event()
    original = persistence.execute
    calls = []

    def controlled(*args, **kwargs):
        calls.append(1)
        entered.set()
        assert release.wait(10)
        return original(*args, **kwargs)

    monkeypatch.setattr(persistence, "execute", controlled)
    with ThreadPoolExecutor(max_workers=1) as pool:
        future = pool.submit(persistence.persist, folder, raw, ref, classifier(), prepared=prepared)
        try:
            assert entered.wait(10)
            with pytest.raises(ContractError):
                persistence.persist(folder, raw, ref, classifier(), prepared=prepared)
        finally:
            release.set()
        result = future.result(timeout=10)
    assert len(calls) == 1
    monkeypatch.setattr(persistence, "execute", lambda *a, **k: pytest.fail("graph reinvoked"))
    assert persistence.persist(folder, raw, ref, classifier(), prepared=prepared) == result
    assert folder.stat().st_mode & 0o777 == 0o700
    assert all(p.stat().st_mode & 0o777 == 0o600 for p in folder.iterdir())


def test_persistence_rejects_non_synthetic_transport(tmp_path):
    from s44_m.persistence import persist

    raw, ref, prepared = source(1)
    instance = classifier()
    instance.transport = object()
    with pytest.raises(ContractError, match="SYNTHETIC_TRANSPORT_REQUIRED"):
        persist(tmp_path / "attempt", raw, ref, instance, prepared=prepared)
