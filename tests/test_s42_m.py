"""Real offline graph/FAISS integration; no historical data or remote services."""

import json
import sys
from copy import deepcopy
from dataclasses import replace
from pathlib import Path
from unittest.mock import patch

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "extensions"))

from s37_p import selection, synthetic
from s37_p.storage import read
from s37_p.workflow import execute as isolated
from s37_p.workflow import logical_value
from s42_m import graph, retrieval, workflow
from s42_m.__main__ import UnavailableContext, main

from aries.contracts import ContractError
from aries.extraction.workflow import file_hash
from aries.preprocessing import Preprocessor
from aries.preprocessing.contracts import fingerprint


@pytest.fixture
def planned(tmp_path, monkeypatch):
    monkeypatch.setattr(workflow, "PRIVATE_ROOT", tmp_path)
    workspace, history = synthetic.create(tmp_path / "inputs")
    directory = tmp_path / "plan"
    selection.plan(workspace, history, directory, selection.SelectionParameters())
    return directory, tmp_path


def state(planned, index=0):
    manifest, documents = workflow.admitted(planned[0])
    ref = manifest["selected"][index]
    return graph.initial(documents[ref["selection_key"]], ref, "authored-test", "test-config")


def test_real_graph_faiss_replay_and_readonly(planned, monkeypatch):
    plan, root = planned
    monkeypatch.setenv("LANGSMITH_TRACING", "true")
    before = {str(p): file_hash(p) for p in (root / "inputs").rglob("*") if p.is_file()}
    with patch.object(retrieval.faiss, "IndexFlatIP", wraps=retrieval.faiss.IndexFlatIP) as index:
        first = workflow.run(plan, root / "first")
        assert index.call_count == 6
    second = workflow.run(plan, root / "second")
    assert first == second
    assert first["labels"] == {"relevant": 2, "irrelevant": 1, "abstained": 3}
    assert first["scores"] == {"0": 4, "1": 2, "2": 0}
    assert first["alert_authorized"] is False
    with (
        patch.object(graph, "execute", side_effect=AssertionError("no analysis")),
        patch.object(retrieval.Retriever, "retrieve", side_effect=AssertionError("no retrieval")),
    ):
        result = workflow.reopen(root / "first")
    assert all(i["trace"] == [*graph.ORDER, "technical_validation"] for i in result["items"])
    assert all(i["retrieval"]["result"]["consumed_by_classifier"] is False for i in result["items"])
    assert before == {str(p): file_hash(p) for p in (root / "inputs").rglob("*") if p.is_file()}
    assert (root / "first").stat().st_mode & 0o777 == 0o700
    assert all(p.stat().st_mode & 0o777 == 0o600 for p in (root / "first").iterdir())


def test_isolated_domain_equivalence(planned):
    for index in range(6):
        original = state(planned, index)
        integrated = graph.execute(original)
        row, _ = isolated(original["raw"], original["reference"])
        assert logical_value([row], {}) == logical_value([integrated["row"]], {})
    edges = graph.build().get_graph().edges
    assert any(e.conditional and e.target == "technical_validation" for e in edges)


@pytest.mark.parametrize(
    "component,method,name",
    [
        (graph.Preprocessor, "prepare", "preparation"),
        (graph.RuleBaselineClassifier, "classify", "classification"),
        (graph.RuleExtractor, "extract", "extraction"),
        (graph.ExtractiveBaseline, "summarize", "summarization"),
        (graph.ConservativePrioritizer, "assess", "prioritization"),
    ],
)
def test_conditional_failure_and_skips(planned, component, method, name):
    with patch.object(component, method, side_effect=RuntimeError("private text must not leak")):
        result = graph.execute(state(planned))
    assert result["trace"] == list(graph.ORDER[: graph.ORDER.index(name) + 1]) + [
        "technical_validation"
    ]
    assert result["errors"] == {name: "RuntimeError"}
    assert result["row"]["analysis"]["stages"][name]["status"] == "FAILED"
    assert "private text" not in json.dumps(result["row"])
    for later in graph.ORDER[graph.ORDER.index(name) + 1 :]:
        if later != "retrieval":
            assert result["row"]["analysis"]["stages"][later]["status"] == "SKIPPED"


def test_rag_failure_not_false_context_or_negative(planned):
    plan, root = planned
    report = workflow.run(plan, root / "failed-rag", retriever=UnavailableContext())
    assert report["retrieval_failures"] == 6 and report["error_count"] == 0
    result = workflow.reopen(root / "failed-rag")
    assert all(i["retrieval"]["result"] is None for i in result["items"])
    assert report["labels"]["relevant"] == 2


def test_retrieval_literal_proof_identity_and_empty():
    raw = synthetic.document(1, "Antibiotic resistance was not detected.")
    prepared = Preprocessor().prepare(raw)
    result = retrieval.Retriever().retrieve(prepared)
    assert result["hits"]
    retrieval.validate(result, prepared)
    for changed in (
        replace(prepared, source_document_version="different"),
        replace(prepared, prepared_text="different"),
    ):
        with pytest.raises(ContractError):
            retrieval.validate(result, changed)
    broken = deepcopy(result)
    broken["hits"][0]["text"] = "Invented evidence"
    with pytest.raises(ContractError):
        retrieval.validate(broken, prepared)
    empty = Preprocessor().prepare(synthetic.document(2, "zzzzunknown"))
    assert retrieval.Retriever().retrieve(empty)["hits"] == []


def test_interruption_requires_new_output(planned):
    plan, root = planned
    with patch.object(graph.Preprocessor, "prepare", side_effect=KeyboardInterrupt):
        with pytest.raises(KeyboardInterrupt):
            workflow.run(plan, root / "interrupted")
    assert (root / "interrupted/interrupted.json").exists()
    assert not (root / "interrupted/results.json").exists()
    with pytest.raises(ContractError):
        workflow.reopen(root / "interrupted")
    with pytest.raises(ContractError):
        workflow.run(plan, root / "interrupted")
    assert workflow.run(plan, root / "recovery")["documents"] == 6


@pytest.mark.parametrize(
    "mutation", ["hash", "trace", "identity", "context", "states", "count", "duration"]
)
def test_tampered_bundle_rejected_even_resealed(planned, mutation):
    plan, root = planned
    workflow.run(plan, root / "result")
    path = root / "result/results.json"
    envelope = read(path)
    item = envelope["value"]["items"][0]
    if mutation == "trace":
        item["trace"].reverse()
    elif mutation == "identity":
        item["row"]["selection_key"] = "wrong"
    elif mutation == "context":
        item["retrieval"]["result"]["hits"] = []
    elif mutation == "states":
        item["retrieval"] = {"status": "SKIPPED", "result": None, "error_code": None}
    elif mutation == "count":
        envelope["value"]["items"].pop()
    elif mutation == "duration":
        item["durations"]["preparation"] = -1
    if mutation != "hash":
        envelope["sha256"] = fingerprint(envelope["value"])
    else:
        envelope["sha256"] = "0" * 64
    path.write_text(json.dumps(envelope))
    with pytest.raises(ContractError):
        workflow.reopen(root / "result")


def test_cli_and_private_boundary(planned, capsys):
    _, root = planned
    assert main(["demo", str(root / "demo")]) == 0
    assert "controlled_failure" in capsys.readouterr().out
    assert main(["inspect", str(root / "demo/normal")]) == 0
    assert main(["inspect", str(root.parent / "outside")]) == 2


def test_authored_allowlist_rejects_changed_raw(planned):
    manifest, documents, _ = selection.reopen_plan(planned[0])
    key = next(iter(documents))
    documents[key] = replace(documents[key], original_text="changed unauthorized input")
    with patch.object(workflow, "reopen_plan", return_value=(manifest, documents, {})):
        with pytest.raises(ContractError, match="ONLY_EXACT_AUTHORED"):
            workflow.admitted(planned[0])
