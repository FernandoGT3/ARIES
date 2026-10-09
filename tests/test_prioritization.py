"""S34-P: evidência, ausência, triagem e fila em amostras somente sintéticas."""

import json
from dataclasses import replace

import pytest
from test_extraction import context as extraction_context
from test_extraction import extract, hashes

from aries.classification import RuleBaselineClassifier
from aries.classification.contracts import Label
from aries.contracts import ContractError
from aries.extraction.rules import RuleExtractor
from aries.extraction.workflow import file_hash, read
from aries.extraction.workflow import run as extract_run
from aries.prioritization.__main__ import main
from aries.prioritization.baseline import ConservativePrioritizer
from aries.prioritization.contracts import PrioritizationError, PriorityAssessment
from aries.prioritization.workflow import inspect_run, queue_for, run
from aries.summarization.baseline import ExtractiveBaseline
from aries.summarization.workflow import run as summarize_run

context = extraction_context


def inputs(text, **kwargs):
    p, c, e = extract(text, **kwargs)
    s = ExtractiveBaseline().summarize(p, c, e, authorized=True)
    return p, c, e, s


def assess(text, **kwargs):
    return ConservativePrioritizer().assess(*inputs(text, **kwargs), authorized=True)


@pytest.mark.parametrize(
    "text,score",
    [
        ("No recognized words.", 0),
        ("Humans, animals and wastewater were studied.", 0),
        ("Colistin and ciprofloxacin were discussed.", 0),
        ("An outbreak of Salmonella in France.", 0),
        ("Possible outbreak of Salmonella in France.", 0),
        ("No evidence of an outbreak of Salmonella.", 0),
        ("Antimicrobial resistance is a concern.", 1),
        ("blaKPC was discussed.", 1),
        ("An outbreak of Salmonella in France. Antibiotic resistance was discussed.", 1),
        ("Antibiotic resistance was not detected.", 1),
        ("Antibiotic resistance was possibly detected.", 1),
        ("Antibiotic resistance was not possibly detected.", 1),
        ("If antibiotic resistance were detected, action might be needed.", 1),
        ("Surveillance of antimicrobial resistance was not conducted.", 1),
        ("Antibiotic resistance was detected.", 2),
        ("Carbapenem resistance was detected in Escherichia coli in Brazil on 2026-01-02.", 2),
        ("Surveillance of antimicrobial resistance was conducted in France.", 2),
    ],
)
def test_scores_with_literal_evidence_and_alert_always_false(text, score):
    p, c, e, s = inputs(text)
    result = ConservativePrioritizer().assess(p, c, e, s, authorized=True)
    assert result.decision.review_priority == score
    value = result.to_mapping()
    assert value["signal_candidate"] is (score > 0)
    assert value["requires_human_review"] is (score > 0)
    assert value["alert_authorized"] is False
    restored = PriorityAssessment.from_mapping(json.loads(json.dumps(value)))
    restored.validate(p, c, e, s, authorized=True)
    assert restored == result
    by_id = {m.mention_id: m for m in e.mentions}
    for mid in result.decision.mention_ids:
        m = by_id[mid]
        assert m.category == "resistance"
        assert getattr(p, m.evidence.field)[m.evidence.start : m.evidence.end] == m.text


def test_negative_and_uncertain_qualifiers_are_preserved():
    for text, attribute, code in (
        ("Antibiotic resistance was not detected.", "negation", "NEGATED_EVENT"),
        ("Antibiotic resistance was possibly detected.", "uncertainty", "UNCERTAIN_EVENT"),
    ):
        review = assess(text).decision.event_reviews[0]
        assert getattr(review, attribute) == "explicit"
        assert review.reason_code == code


def test_qualifier_flags_cannot_override_negative_literal_text():
    p, c, e, s = inputs("Antibiotic resistance was not detected.")
    altered = replace(e, events=(replace(e.events[0], negation="not_detected"),))
    # Hashes consistentes não podem promover esta cláusula negativa.
    s = replace(s, extraction_sha256=altered.to_mapping()["result_sha256"])
    result = ConservativePrioritizer().assess(p, c, altered, s, authorized=True)
    assert result.decision.review_priority == 1
    assert result.decision.event_reviews[0].reason_code == "NEGATED_EVENT"


def test_repetition_does_not_accumulate_priority():
    one = assess("Antimicrobial resistance.")
    repeated = assess(
        "Antimicrobial resistance. Antibiotic resistance. Antimicrobial resistance.",
        title="Antimicrobial resistance",
    )
    assert one.decision.review_priority == repeated.decision.review_priority == 1
    assert len(repeated.decision.mention_ids) > 1


def test_irrelevant_label_and_summary_omission_do_not_suppress_signal():
    p, c, e, s = inputs("Antibiotic resistance was detected. Nutrition was discussed.")
    c = replace(c, label=Label.IRRELEVANT)
    e = RuleExtractor().extract(p, c)
    s = ExtractiveBaseline().summarize(p, c, e, authorized=True)
    s = replace(s, evidence=(s.evidence[-1],), lexical_mention_ids=(), candidate_event_ids=())
    result = ConservativePrioritizer().assess(p, c, e, s, authorized=True)
    assert result.decision.review_priority == 2
    assert not s.lexical_mention_ids and result.decision.mention_ids


@pytest.mark.parametrize("text,language", [(None, "en"), ("Resistência antimicrobiana.", "pt")])
def test_absence_is_limited_support_not_scientific_negative(text, language):
    result = assess(text, language=language)
    assert result.decision.review_priority == 0
    assert result.decision.reason_code == "NO_SUPPORTED_RESISTANCE_MENTION"
    assert "LEXICAL_ABSENCE_NOT_AMR_ABSENCE" in result.limitations


def test_invalid_rights_contract_hash_and_decision_rejected():
    p, c, e, s = inputs("Antibiotic resistance was detected.")
    engine = ConservativePrioritizer()
    with pytest.raises(ContractError):
        engine.assess(p, c, e, s, authorized=False)
    result = engine.assess(p, c, e, s, authorized=True)
    for bad in (
        replace(result, classification_sha256="0" * 64),
        replace(result, extraction_sha256="0" * 64),
        replace(result, summary_sha256="0" * 64),
        replace(result, decision=replace(result.decision, review_priority=0)),
        replace(result, decision=replace(result.decision, mention_ids=("invented",))),
    ):
        with pytest.raises(ContractError):
            bad.validate(p, c, e, s, authorized=True)
    for key, value in (
        ("alert_authorized", True),
        ("signal_candidate", False),
        ("result_sha256", "0" * 64),
    ):
        mapping = result.to_mapping()
        mapping[key] = value
        with pytest.raises(ContractError):
            PriorityAssessment.from_mapping(mapping)
    with pytest.raises(ContractError):
        replace(result, decision=replace(result.decision, review_priority=True))
    with pytest.raises(ContractError):
        result.validate(*inputs("Another document."), authorized=True)


@pytest.fixture
def pipeline(context):
    w, h, rid, tmp = context
    ext = tmp / "extraction"
    summ = tmp / "summary"
    extract_run(w, rid, h, ext)
    summarize_run(w, rid, ext, h, summ)
    return w, rid, ext, summ, h, tmp


def test_replay_preserves_inputs_and_never_executes_previous_stages(pipeline, monkeypatch):
    w, rid, ext, summ, h, tmp = pipeline
    before = {**hashes(h), **hashes(ext), **hashes(summ)}

    def forbidden(*args, **kwargs):
        raise AssertionError("upstream rerun")

    for name in (
        "aries.extraction.rules.RuleExtractor.extract",
        "aries.summarization.baseline.ExtractiveBaseline.summarize",
        "aries.preprocessing.Preprocessor.prepare",
        "aries.classification.RuleBaselineClassifier.classify",
    ):
        monkeypatch.setattr(name, forbidden)
    first = run(w, rid, ext, summ, h, tmp / "first")
    second = run(w.resolve(), rid, ext.resolve(), summ.resolve(), h.resolve(), tmp / "second")
    assert first == second
    assert first["scores"] == {"0": 2, "1": 1, "2": 0}
    assert first["signal_candidates"] == first["future_review_count"] == 1
    assert first["error_count"] == 0
    for name in ("results.json", "queue.json", "summary.json"):
        assert (tmp / "first" / name).read_bytes() == (tmp / "second" / name).read_bytes()
    assert before == {**hashes(h), **hashes(ext), **hashes(summ)}
    inspection = inspect_run(tmp / "first")
    assert inspection["summary"] == first
    rows = read(tmp / "first/results.json")["items"]
    assert [r["prepared_id"] for r in rows] == sorted(r["prepared_id"] for r in rows)
    for path in (tmp / "first", w / "nested", ext / "nested", summ / "nested"):
        with pytest.raises(ContractError):
            run(w, rid, ext, summ, h, path)
    (tmp / "link").symlink_to(summ, target_is_directory=True)
    with pytest.raises(ContractError):
        run(w, rid, ext, tmp / "link", h, tmp / "blocked")


def test_queue_priority_and_stable_tie_break_ignore_input_order():
    results = []
    for i, text in enumerate(
        (
            "Antimicrobial resistance.",
            "Antibiotic resistance was detected.",
            "Antibiotic resistance.",
            "Unknown text.",
        )
    ):
        p = replace(inputs(text)[0], source_document_id=f"synthetic-{i}")
        c = RuleBaselineClassifier().classify(p)
        e = RuleExtractor().extract(p, c)
        s = ExtractiveBaseline().summarize(p, c, e, authorized=True)
        results.append(ConservativePrioritizer().assess(p, c, e, s, authorized=True))
    rows = [
        {
            "prepared_id": r.prepared.prepared_id,
            "state": r.state,
            "error_code": None,
            "assessment": r.to_mapping(),
        }
        for r in results
    ]
    queue = queue_for(rows)
    assert queue == queue_for(list(reversed(rows)))
    assert [r["review_priority"] for r in queue["review_items"]] == [2, 1, 1]
    assert [r["prepared_id"] for r in queue["review_items"][1:]] == sorted(
        r.prepared.prepared_id for r in (results[0], results[2])
    )
    with pytest.raises(ContractError):
        queue_for(rows + rows[:1])


@pytest.mark.parametrize(
    "failure",
    ["rights", "summary_hash", "extraction_hash", "receipt", "context", "duplicate", "software"],
)
def test_invalid_upstream_aborts_before_any_output(pipeline, failure):
    w, rid, ext, summ, h, tmp = pipeline
    path = summ / "results.json"
    if failure == "rights":
        path = next((w / "items").glob("*.json"))
        data = read(path)
        data["permission"]["internal_storage"] = False
    elif failure in {"receipt", "software"}:
        path = summ / "receipt.json"
        data = read(path)
        if failure == "receipt":
            data["input_files"] = {}
        else:
            data["software"] = {}
    else:
        if failure == "extraction_hash":
            path = ext / "results.json"
        data = read(path)
        if failure == "summary_hash":
            data["items"][0]["summarization"]["result_sha256"] = "0" * 64
        elif failure == "extraction_hash":
            data["items"][0]["extraction"]["result_sha256"] = "0" * 64
        elif failure == "context":
            data["items"][0]["context"]["source"]["source_name"] = "different"
        else:
            data["items"][1] = data["items"][0]
    path.write_text(json.dumps(data))
    with pytest.raises(ContractError):
        run(w, rid, ext, summ, h, tmp / "out")
    assert not (tmp / "out").exists()


def test_operational_failure_is_not_zero_and_invalid_adapter_has_no_partial_result(pipeline):
    class Broken(ConservativePrioritizer):
        def assess(self, *args, **kwargs):
            raise PrioritizationError()

    class Invalid(ConservativePrioritizer):
        def assess(self, *args, **kwargs):
            result = super().assess(*args, **kwargs)
            return replace(result, summary_sha256="0" * 64)

    w, rid, ext, summ, h, tmp = pipeline
    for name, adapter in (("broken", Broken()), ("invalid", Invalid())):
        report = run(w, rid, ext, summ, h, tmp / name, prioritizer=adapter)
        assert report["error_count"] == 3 and report["scores"] == {"0": 0, "1": 0, "2": 0}
        values = inspect_run(tmp / name)
        assert not values["queue"]["review_items"]
        assert len(values["queue"]["processing_errors"]) == 3
        assert all(r["assessment"] is None for r in read(tmp / name / "results.json")["items"])


@pytest.mark.parametrize("artifact", ["queue.json", "summary.json"])
def test_inspection_detects_tampered_queue(pipeline, artifact):
    w, rid, ext, summ, h, tmp = pipeline
    run(w, rid, ext, summ, h, tmp / "out")
    path = tmp / "out" / artifact
    data = read(path)
    data["alert_authorized"] = True
    path.write_text(json.dumps(data))
    # Mesmo se recibo for recalculado, a fila precisa corresponder aos assessments.
    receipt = read(tmp / "out/receipt.json")
    receipt["output_files"][artifact] = file_hash(path)
    (tmp / "out/receipt.json").write_text(json.dumps(receipt))
    with pytest.raises(ContractError):
        inspect_run(tmp / "out")


def test_cli_help_error_and_inspection(pipeline, monkeypatch, capsys):
    monkeypatch.setattr("sys.argv", ["aries.prioritization", "--help"])
    with pytest.raises(SystemExit) as error:
        main()
    assert error.value.code == 0
    capsys.readouterr()
    w, rid, ext, summ, h, tmp = pipeline
    run(w, rid, ext, summ, h, tmp / "out")
    monkeypatch.setattr("sys.argv", ["aries.prioritization", "inspect", str(tmp / "out")])
    assert main() == 0
    assert json.loads(capsys.readouterr().out)["summary"]["documents"] == 3
    monkeypatch.setattr("sys.argv", ["aries.prioritization", "inspect", str(tmp / "missing")])
    assert main() == 1
    assert json.loads(capsys.readouterr().out)["state"] == "PROCESSING_ERROR"
