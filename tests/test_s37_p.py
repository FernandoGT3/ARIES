"""Prospective selection: authored admitted documents, never network/GCP or study corpus."""

import json
import sqlite3
import sys
from dataclasses import replace
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import patch

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "extensions"))

from s37_p import query, selection, synthetic, workflow
from s37_p.__main__ import main
from s37_p.storage import read

from aries.classification.contracts import ClassificationError
from aries.contracts import ContractError
from aries.extraction.contracts import ExtractionError
from aries.extraction.workflow import file_hash
from aries.functional_classification import admit
from aries.persistence.sqlite import SQLiteDocumentRepository
from aries.preprocessing.contracts import fingerprint
from aries.prioritization.contracts import PrioritizationError
from aries.summarization.contracts import SummarizationError


@pytest.fixture
def admitted(tmp_path):
    workspace, history = synthetic.create(tmp_path / "inputs")
    return workspace, history, tmp_path


def make_plan(admitted, name="plan", parameters=None):
    workspace, history, tmp = admitted
    output = tmp / name
    selection.plan(workspace, history, output, parameters or selection.SelectionParameters())
    return output


def save(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False))


def test_real_components_without_s31_and_logical_replay(admitted):
    w, _, tmp = admitted
    before = {str(p): file_hash(p) for p in w.rglob("*") if p.is_file()}
    plan = make_plan(admitted)
    spies = []
    with (
        patch.object(
            workflow.Preprocessor,
            "prepare",
            autospec=True,
            side_effect=workflow.Preprocessor.prepare,
        ) as pre,
        patch.object(
            workflow.RuleBaselineClassifier,
            "classify",
            autospec=True,
            side_effect=workflow.RuleBaselineClassifier.classify,
        ) as cls,
        patch.object(
            workflow.RuleExtractor,
            "extract",
            autospec=True,
            side_effect=workflow.RuleExtractor.extract,
        ) as ext,
        patch.object(
            workflow.ExtractiveBaseline,
            "summarize",
            autospec=True,
            side_effect=workflow.ExtractiveBaseline.summarize,
        ) as summ,
        patch.object(
            workflow.ConservativePrioritizer,
            "assess",
            autospec=True,
            side_effect=workflow.ConservativePrioritizer.assess,
        ) as prior,
    ):
        first = workflow.run(plan, tmp / "first")
        spies = [pre.call_count, cls.call_count, ext.call_count, summ.call_count, prior.call_count]
    assert spies == [6] * 5
    second_plan = make_plan(admitted, "second-plan")
    second = workflow.run(second_plan, tmp / "second")
    assert first == second
    assert file_hash(tmp / "first/results.json") != file_hash(tmp / "second/results.json")
    assert not list((w / "runs").iterdir()) and not (w / "prepared.sqlite3").exists()
    assert before == {str(p): file_hash(p) for p in w.rglob("*") if p.is_file()}
    for out in (tmp / "first", tmp / "second"):
        assert out.stat().st_mode & 0o777 == 0o700
        assert all(p.stat().st_mode & 0o777 == 0o600 for p in out.iterdir())
    assert first["documents"] == 6 and first["error_count"] == 0
    assert first["labels"] == {"relevant": 2, "irrelevant": 1, "abstained": 3}
    assert first["summaries"]["TEXT_UNAVAILABLE"] == 1
    assert first["summaries"]["NO_SUITABLE_SENTENCE"] == 1
    assert first["summaries"]["UNSUPPORTED_LANGUAGE"] == 1
    assert first["extractions"]["NO_SUPPORTED_EXTRACTION"] >= 1
    assert first["alert_authorized"] is False
    assert sum(first["scores"].values()) == 6


def test_queries_validate_evidence_without_analysis(admitted, monkeypatch, capsys):
    plan = make_plan(admitted)
    out = admitted[2] / "result"
    workflow.run(plan, out)

    def forbidden(*args, **kwargs):
        pytest.fail("Read-only query executed an analysis")

    for component, method in (
        (workflow.Preprocessor, "prepare"),
        (workflow.RuleBaselineClassifier, "classify"),
        (workflow.RuleExtractor, "extract"),
        (workflow.ExtractiveBaseline, "summarize"),
        (workflow.ConservativePrioritizer, "assess"),
    ):
        monkeypatch.setattr(component, method, forbidden)
    items = query.inspect(out)["items"]
    evidence_count = 0
    for item in items:
        row = query.show(out, item["selection_key"])
        for name, stage in (
            ("classification", "classification"),
            ("mentions", "extraction"),
            ("events", "extraction"),
            ("summarization", "summarization"),
        ):
            value = row["analysis"]["stages"][stage]["result"]
            for index in range(len(value[name if stage == "extraction" else "evidence"])):
                evidence = query.show(
                    out, item["selection_key"], evidence_stage=name, evidence_index=index
                )
                span = evidence["evidence"]
                assert (
                    evidence["text"] == row["prepared"][span["field"]][span["start"] : span["end"]]
                )
                evidence_count += 1
    assert evidence_count > 0
    for command in ("inspect", "queue"):
        assert main([command, str(out)]) == 0
    assert main(["show", str(out), items[0]["selection_key"]]) == 0
    capsys.readouterr()


def test_selection_filters_limits_versions_and_missing(admitted):
    w, h, _ = admitted
    raw = synthetic.document(1, synthetic.CASES[0][0])
    revised = replace(raw, document_version="authored-v2", original_text="Updated synthetic text.")
    assert admit(w, revised, *synthetic.rights(revised), set()) == "version_created"
    p = selection.SelectionParameters(2, (raw.document_id, "missing"), (raw.source_id,))
    m, _, _ = selection.discover(w, h, p)
    assert [r["document_version"] for r in m["selected"]] == ["authored-v1", "authored-v2"]
    assert m["decisions"][-1]["reason"] == "REQUESTED_DOCUMENT_MISSING"
    m2, _, _ = selection.discover(w, h, selection.SelectionParameters(1))
    assert len(m2["selected"]) == 1
    assert any(d["reason"] == "LIMIT_REACHED" for d in m2["decisions"])
    for p in (
        selection.SelectionParameters(0),
        selection.SelectionParameters(True),
        selection.SelectionParameters(1001),
        selection.SelectionParameters(2, ("x", "x")),
    ):
        with pytest.raises(ContractError):
            selection.discover(w, h, p)


@pytest.mark.parametrize("allowed", [False, None, "missing"])
def test_rights_and_revocation_fail_closed(admitted, allowed):
    w, h, tmp = admitted
    plan = make_plan(admitted)
    workflow.run(plan, tmp / "result")
    path = sorted((w / "items").glob("*.json"))[0]
    item = read(path)
    raw = next(
        r
        for r in selection.raw_documents(w / "raw.sqlite3")
        if r.document_id == item["document_id"]
    )
    if allowed == "missing":
        item.pop("permission")
    else:
        rights, permission = synthetic.rights(raw, allowed)
        item.update(rights=rights, permission=permission.to_mapping())
    save(path, item)
    m, _, _ = selection.discover(w, h, selection.SelectionParameters())
    assert len(m["selected"]) == 5
    assert any(d["reason"] in {"RIGHTS_NOT_GRANTED", "RIGHTS_MISSING"} for d in m["decisions"])
    with pytest.raises(ContractError):
        query.inspect(tmp / "result")
    with pytest.raises(ContractError):
        workflow.run(plan, tmp / "denied")
    assert not (tmp / "denied").exists()


def test_raw_presence_is_not_admission_and_history_exclusion(admitted):
    w, h, _ = admitted
    raw = synthetic.document(99, "No admission record exists for this authored text.")
    with SQLiteDocumentRepository(w / "raw.sqlite3") as repo:
        repo.save(raw)
    m, _, _ = selection.discover(w, h, selection.SelectionParameters())
    assert len(m["selected"]) == 6
    assert any(d["reason"] == "NOT_ADMITTED" for d in m["decisions"])
    with SQLiteDocumentRepository(h / "raw.sqlite3") as repo:
        repo.save(synthetic.document(1, synthetic.CASES[0][0]))
    m, _, _ = selection.discover(w, h, selection.SelectionParameters())
    assert len(m["selected"]) == 5
    assert any(d["reason"] == "HISTORICAL_OVERLAP" for d in m["decisions"])


@pytest.mark.parametrize("change", ["hash", "identity", "duplicate", "missing_raw", "symlink"])
def test_bad_admission_aborts_selection(admitted, change):
    w, h, tmp = admitted
    path = sorted((w / "items").glob("*.json"))[0]
    item = read(path)
    if change == "hash":
        item["observed_sha256"] = "0" * 64
        save(path, item)
    elif change == "identity":
        item["document_id"] = "wrong"
        save(path, item)
    elif change == "duplicate":
        save(w / "items/duplicate.json", item)
    elif change == "missing_raw":
        with sqlite3.connect(w / "raw.sqlite3") as db:
            db.execute("DELETE FROM document_versions WHERE document_id=?", (item["document_id"],))
    else:
        copy = tmp / "copy.json"
        path.rename(copy)
        path.symlink_to(copy)
    with pytest.raises(ContractError):
        selection.discover(w, h, selection.SelectionParameters())


@pytest.mark.parametrize(
    "name,component,method,error",
    [
        ("preparation", workflow.Preprocessor, "prepare", ContractError),
        ("classification", workflow.RuleBaselineClassifier, "classify", ClassificationError),
        ("extraction", workflow.RuleExtractor, "extract", ExtractionError),
        ("summarization", workflow.ExtractiveBaseline, "summarize", SummarizationError),
        ("prioritization", workflow.ConservativePrioritizer, "assess", PrioritizationError),
    ],
)
def test_expected_processing_failure_is_not_negative(
    admitted, monkeypatch, name, component, method, error
):
    plan = make_plan(admitted)

    def fail(*args, **kwargs):
        raise error()

    monkeypatch.setattr(component, method, fail)
    out = admitted[2] / "failure"
    report = workflow.run(plan, out)
    assert report["error_count"] == 6
    assert report["scores"] == {"0": 0, "1": 0, "2": 0}
    rows, metadata = query.reopen(out)
    assert not metadata["queue"]["review_items"]
    for row in rows:
        stages = row["analysis"]["stages"]
        assert stages[name]["result"] is None and stages[name]["status"] == "FAILED"
        for successor in workflow.STAGES[workflow.STAGES.index(name) + 1 :]:
            assert stages[successor]["status"] == "SKIPPED"
        if name in {"preparation", "classification"}:
            assert query.inspect(out)["items"][0]["label"] is None


def test_unexpected_exception_invalidates_batch(admitted, monkeypatch):
    plan = make_plan(admitted)

    def fail(*args, **kwargs):
        raise RuntimeError("Unexpected bug")

    monkeypatch.setattr(workflow.RuleExtractor, "extract", fail)
    out = admitted[2] / "failed"
    with pytest.raises(RuntimeError):
        workflow.run(plan, out)
    assert not (out / "receipt.json").exists()


@pytest.mark.parametrize(
    "change", ["lineage", "duplicate", "score", "software", "manifest", "failure"]
)
def test_reopen_rejects_tampering_even_with_updated_file_hash(admitted, change):
    plan = make_plan(admitted)
    out = admitted[2] / "result"
    workflow.run(plan, out)
    receipt = read(out / "receipt.json")
    name = "results.json"
    value = read(out / name)
    if change == "lineage":
        value["items"][0]["prepared"]["source_document_version"] = "wrong"
    elif change == "duplicate":
        value["items"][1] = value["items"][0]
    elif change == "score":
        value["items"][0]["analysis"]["stages"]["prioritization"]["result"]["alert_authorized"] = (
            True
        )
    elif change == "manifest":
        name = "manifest.json"
        value = read(out / name)
        value["selected"].reverse()
    elif change == "failure":
        name, value = "failures.json", [{"reason": "fabricated"}]
    else:
        receipt["software"] = {}
    save(out / name, value)
    receipt["output_files"][name] = file_hash(out / name)
    save(out / "receipt.json", receipt)
    with pytest.raises(ContractError):
        query.inspect(out)


def test_unsafe_output_and_traversal_never_run_components(admitted, monkeypatch):
    w, _, tmp = admitted
    plan = make_plan(admitted)
    alias = tmp / "alias"
    alias.symlink_to(tmp, target_is_directory=True)

    def forbidden(*args, **kwargs):
        pytest.fail("Output validation must precede processing")

    monkeypatch.setattr(workflow.Preprocessor, "prepare", forbidden)
    for path in (tmp, w / "out", alias / "out", tmp / "x/../out"):
        with pytest.raises(ContractError):
            workflow.run(plan, path)


def test_empty_plan_and_cli(admitted, capsys):
    w, h, tmp = admitted
    out = tmp / "empty"
    assert (
        main(
            [
                "plan",
                "--workspace",
                str(w),
                "--history",
                str(h),
                "--output",
                str(out),
                "--source-id",
                "nonexistent",
            ]
        )
        == 0
    )
    assert read(out / "manifest.json")["selected"] == []
    assert main(["run", "--plan", str(out), "--output", str(tmp / "denied")]) == 2
    assert not (tmp / "denied").exists()
    capsys.readouterr()


def test_logical_hash_retains_semantics_and_reference_edges(admitted):
    out = admitted[2] / "result"
    workflow.run(make_plan(admitted), out)
    rows, metadata = query.reopen(out)
    value = workflow.logical_value(rows, metadata["queue"])
    original = fingerprint(value)
    value["items"][0]["analysis"]["stages"]["classification"]["result"]["reason_code"] = "changed"
    assert fingerprint(value) != original


def test_selection_ignores_classification_run_content(admitted):
    w, h, _ = admitted
    before = selection.discover(w, h, selection.SelectionParameters())[0]
    # Deliberadamente não é um ClassificationRun válido: não deve ser consumido.
    (w / "runs/unrelated.json").write_text('{"label":"irrelevant","score":999}')
    assert selection.discover(w, h, selection.SelectionParameters())[0] == before


def test_plan_rejects_changed_inventory(admitted):
    w, _, tmp = admitted
    plan = make_plan(admitted)
    raw = synthetic.document(77, "Another authored synthetic document.")
    admit(w, raw, *synthetic.rights(raw), set())
    with pytest.raises(ContractError, match="CHANGED"):
        workflow.run(plan, tmp / "out")
    assert not (tmp / "out").exists()


def test_corrupt_raw_payload_aborts_before_analysis(admitted):
    w, h, _ = admitted
    with sqlite3.connect(w / "raw.sqlite3") as db:
        db.execute("UPDATE document_versions SET content_sha256=?", ("0" * 64,))
    with pytest.raises(ContractError, match="INTEGRITY"):
        selection.discover(w, h, selection.SelectionParameters())


def test_only_failed_document_stops_and_invalid_contract_aborts_batch(admitted, monkeypatch):
    plan = make_plan(admitted)
    original = workflow.RuleBaselineClassifier.classify

    def one_failure(self, document):
        if document.source_document_id.endswith("001"):
            raise ClassificationError()
        return original(self, document)

    monkeypatch.setattr(workflow.RuleBaselineClassifier, "classify", one_failure)
    report = workflow.run(plan, admitted[2] / "one-failure")
    assert report["error_count"] == 1 and sum(report["scores"].values()) == 5
    assert len(query.inspect(admitted[2] / "one-failure")["items"]) == 6

    def invalid(self, document):
        return replace(original(self, document), classifier_id="unauthorized-method")

    monkeypatch.setattr(workflow.RuleBaselineClassifier, "classify", invalid)
    with pytest.raises(ContractError):
        workflow.run(plan, admitted[2] / "invalid")
    assert not (admitted[2] / "invalid/receipt.json").exists()


def test_unicode_qualifiers_spans_and_logical_edges(admitted):
    w, _, tmp = admitted
    raw = synthetic.document(
        88,
        "αβ. Possible outbreak of Salmonella in France. "
        "Antibiotic resistance was not detected in Escherichia coli in Brazil.",
    )
    admit(w, raw, *synthetic.rights(raw), set())
    plan = make_plan(admitted, parameters=selection.SelectionParameters(1, (raw.document_id,)))
    workflow.run(plan, tmp / "out")
    rows, meta = query.reopen(tmp / "out")
    row = rows[0]
    events = row["analysis"]["stages"]["extraction"]["result"]["events"]
    assert any(e["uncertainty"] == "explicit" for e in events)
    assert any(e["negation"] == "explicit" for e in events)
    for index, event in enumerate(events):
        span = query.show(
            tmp / "out", row["selection_key"], evidence_stage="events", evidence_index=index
        )
        assert (
            span["text"]
            == row["prepared"][event["evidence"]["field"]][
                event["evidence"]["start"] : event["evidence"]["end"]
            ]
        )
    logical = workflow.logical_value(rows, meta["queue"])
    canonical_events = logical["items"][0]["analysis"]["stages"]["extraction"]["result"]["events"]
    assert all(mid.startswith("node:") for e in canonical_events for mid in e["mention_ids"])


@pytest.mark.parametrize("artifact", ["plan.json", "manifest.json", "results.json"])
def test_symlink_artifacts_are_not_read(admitted, artifact):
    plan = make_plan(admitted)
    out = admitted[2] / "out"
    workflow.run(plan, out)
    path = (plan if artifact == "plan.json" else out) / artifact
    copy = admitted[2] / "copy"
    path.rename(copy)
    path.symlink_to(copy)
    with pytest.raises(ContractError, match="UNSAFE"):
        query.inspect(out)


def test_replay_multiple_events_and_score_two_with_distinct_timestamps(admitted, monkeypatch):
    w, _, tmp = admitted
    raw = synthetic.document(
        90,
        "Antibiotic resistance was detected in Escherichia coli. "
        "Surveillance of antimicrobial resistance was conducted in France.",
    )
    admit(w, raw, *synthetic.rights(raw), set())
    plan = make_plan(admitted, parameters=selection.SelectionParameters(1, (raw.document_id,)))
    original = workflow.Preprocessor.prepare
    hashes, orders = set(), set()
    for day in range(1, 5):

        def prepare(self, raw, day=day):
            return original(self, raw, created_at=datetime(2026, 10, day, tzinfo=timezone.utc))

        monkeypatch.setattr(workflow.Preprocessor, "prepare", prepare)
        out = tmp / f"timestamp-{day}"
        report = workflow.run(plan, out)
        rows, _ = query.reopen(out)
        priority = rows[0]["analysis"]["stages"]["prioritization"]["result"]
        assert report["scores"] == {"0": 0, "1": 0, "2": 1}
        assert priority["alert_authorized"] is False
        events = rows[0]["analysis"]["stages"]["extraction"]["result"]["events"]
        indices = {event["event_id"]: i for i, event in enumerate(events)}
        orders.add(tuple(indices[e["event_id"]] for e in priority["decision"]["event_reviews"]))
        hashes.add(report["logical_sha256"])
    assert len(orders) > 1  # comprova a ordenação física dependente dos hashes S34
    assert len(hashes) == 1
