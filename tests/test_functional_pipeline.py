"""S35: integração real dos módulos com snapshots sintéticos e consultas offline."""

import json

import pytest
from test_extraction import context as context_fixture
from test_extraction import hashes

from aries.contracts import ContractError
from aries.extraction.contracts import ExtractionError
from aries.extraction.workflow import file_hash, read
from aries.extraction.workflow import run as extract
from aries.functional_pipeline import workflow
from aries.functional_pipeline.query import inspect, show
from aries.prioritization.workflow import run as prioritize
from aries.summarization.workflow import run as summarize

context = context_fixture


@pytest.fixture
def completed(context):
    w, h, rid, tmp = context
    e, s, p = (tmp / n for n in ("extraction", "summary", "priority"))
    extract(w, rid, h, e)
    summarize(w, rid, e, h, s)
    prioritize(w, rid, e, s, h, p)
    return w, h, rid, tmp, (e, s, p)


def test_execution_consolidation_replay_query_and_preservation(completed, monkeypatch):
    w, h, rid, tmp, previous = completed
    before = hashes(h)
    calls = []
    for cls, method in (
        (workflow.Preprocessor, "prepare"),
        (workflow.RuleBaselineClassifier, "classify"),
        (workflow.RuleExtractor, "extract"),
        (workflow.ExtractiveBaseline, "summarize"),
        (workflow.ConservativePrioritizer, "assess"),
    ):
        original = getattr(cls, method)

        def spy(self, *args, _original=original, _method=method, **kwargs):
            calls.append(_method)
            return _original(self, *args, **kwargs)

        monkeypatch.setattr(cls, method, spy)
    a = workflow.run(w, rid, h, tmp / "a")
    assert {name: calls.count(name) for name in set(calls)} == {
        "prepare": 3,
        "classify": 3,
        "extract": 3,
        "summarize": 3,
        "assess": 3,
    }
    b = workflow.run(w, rid, h, tmp / "b")
    assert a == b
    count = len(calls)
    c = workflow.run(w, rid, h, tmp / "c", previous=previous)
    assert len(calls) == count  # consolidação não executa componentes
    assert a["logical_sha256"] == c["logical_sha256"]
    assert a["mode"] != c["mode"]
    assert a["labels"] == {"irrelevant": 2, "relevant": 1}
    assert a["scores"] == {"0": 2, "1": 1, "2": 0}
    assert not a["alert_authorized"] and not a["error_count"]
    inspected = inspect(tmp / "a")
    assert len(inspected["items"]) == 3
    for item in inspected["items"]:
        detail = show(tmp / "a", item["document_id"])
        assert detail["source"]["original_url"]
        evidence = show(tmp / "a", item["document_id"], evidence_stage="classification")
        assert evidence["text"] and evidence["evidence"]["end"] > evidence["evidence"]["start"]
    inspect(tmp / "c")
    assert len(calls) == count  # consultas não executam componentes
    assert hashes(h) == before
    assert (
        read(tmp / "a/receipt.json")["execution_id"] != read(tmp / "b/receipt.json")["execution_id"]
    )
    assert (tmp / "a").stat().st_mode & 0o777 == 0o700
    assert (tmp / "a/results.json").stat().st_mode & 0o777 == 0o600


def test_existing_join_ignores_array_order(completed, monkeypatch):
    w, h, rid, tmp, previous = completed
    original = workflow.load_bundle

    def reversed_bundle(*args, **kwargs):
        rows, report, files = original(*args, **kwargs)
        return list(reversed(rows)), report, files

    monkeypatch.setattr(workflow, "load_bundle", reversed_bundle)
    result = workflow.run(w, rid, h, tmp / "joined", previous=previous)
    assert result["documents"] == 3
    inspect(tmp / "joined")


@pytest.mark.parametrize(
    "stage_name,cls,method,error",
    [
        ("preparation", workflow.Preprocessor, "prepare", ContractError),
        ("classification", workflow.RuleBaselineClassifier, "classify", ContractError),
        ("extraction", workflow.RuleExtractor, "extract", ExtractionError),
        ("summarization", workflow.ExtractiveBaseline, "summarize", ContractError),
        ("prioritization", workflow.ConservativePrioritizer, "assess", ContractError),
    ],
)
def test_stage_failure_is_not_negative_or_zero(
    context, monkeypatch, stage_name, cls, method, error
):
    w, h, rid, tmp = context

    def fail(*args, **kwargs):
        raise error()

    monkeypatch.setattr(cls, method, fail)
    result = workflow.run(w, rid, h, tmp / "failed")
    assert result["error_count"] == 3
    assert result["scores"] == {"0": 0, "1": 0, "2": 0}
    query = inspect(tmp / "failed")
    assert len(query["queue"]["processing_errors"]) == 3
    for row in read(tmp / "failed/results.json")["items"]:
        assert row["stages"][stage_name]["status"] == "FAILED"
        assert row["stages"][stage_name]["result"] is None


@pytest.mark.parametrize(
    "change", ["rights", "result", "duplicate", "lineage", "software", "symlink"]
)
def test_query_rejects_tampering(context, change):
    w, h, rid, tmp = context
    out = tmp / "result"
    workflow.run(w, rid, h, out)
    if change == "rights":
        path = next((w / "items").glob("*.json"))
        value = read(path)
        value["permission"]["internal_display"] = False
        path.write_text(json.dumps(value))
        # Mesmo atualizando o hash de entrada, o gate de direitos rejeita.
        receipt = read(out / "receipt.json")
        receipt["input_files"][str(path.resolve())] = file_hash(path)
        (out / "receipt.json").write_text(json.dumps(receipt))
    elif change == "software":
        path = out / "receipt.json"
        value = read(path)
        value["software"] = {}
        path.write_text(json.dumps(value))
    elif change == "symlink":
        target = tmp / "copy.json"
        (out / "results.json").rename(target)
        (out / "results.json").symlink_to(target)
    else:
        path = out / "results.json"
        value = read(path)
        if change == "duplicate":
            value["items"][1] = value["items"][0]
        elif change == "lineage":
            value["items"][0]["document_version"] = "wrong"
        else:
            value["items"][0]["stages"]["prioritization"]["result"]["alert_authorized"] = True
        path.write_text(json.dumps(value))
        receipt = read(out / "receipt.json")
        receipt["output_files"]["results.json"] = file_hash(path)
        (out / "receipt.json").write_text(json.dumps(receipt))
    with pytest.raises(ContractError):
        inspect(out)


def test_no_overwrite_or_output_inside_workspace(context):
    w, h, rid, tmp = context
    for output in (w / "new", w, tmp):
        with pytest.raises(ContractError):
            workflow.run(w, rid, h, output)


def test_evidence_bounds_and_unknown_document(context):
    w, h, rid, tmp = context
    out = tmp / "result"
    workflow.run(w, rid, h, out)
    doc = inspect(out)["items"][0]["document_id"]
    for identity, kwargs in (
        ("unknown", {}),
        (doc, {"evidence_stage": "events", "evidence_index": 999}),
        (doc, {"evidence_stage": "classification", "evidence_index": -1}),
    ):
        with pytest.raises(ContractError):
            show(out, identity, **kwargs)
