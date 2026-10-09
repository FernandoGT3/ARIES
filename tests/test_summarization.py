"""S33-P: fixtures sintéticas, sem consumo dos documentos reais pela suíte."""

import json
from dataclasses import replace

import pytest
from test_extraction import context as extraction_context
from test_extraction import extract, hashes

from aries.contracts import ContractError
from aries.extraction.workflow import run as extract_run
from aries.summarization.baseline import ExtractiveBaseline, sentences
from aries.summarization.contracts import SummarizationError, SummaryResult
from aries.summarization.workflow import run

context = extraction_context


def summarize(text, **kwargs):
    p, c, e = extract(text, **kwargs)
    return p, c, e, ExtractiveBaseline().summarize(p, c, e, authorized=True)


@pytest.mark.parametrize(
    "text",
    [
        'Évidence: Dr. Silva said "Resistance is possible. It is not confirmed."',
        "Authors said 'Resistance is possible. It is not confirmed.'",
        "No E. coli resistance was detected (preliminary finding; n=2.5).",
        "Patients' reports were not verified.",
        "It isn't confirmed.",
        "According to the team, “Resistance may occur. Nothing was confirmed.”",
    ],
)
def test_literal_qualifiers_unicode_abbreviations_quotes(text):
    p, c, e, r = summarize(text)
    assert r.summary == text
    assert len(r.evidence) == 1
    r.validate(p, c, e, authorized=True)


def test_offsets_tail_field_and_roundtrip():
    text = "  First complete sentence.\nSecond complete sentence! incomplete"
    parts = sentences(text)
    assert [e.text for e in parts] == ["First complete sentence.", "Second complete sentence!"]
    assert all(text[e.span.start : e.span.end] == e.text for e in parts)
    p, c, e, r = summarize(None, title="  Full title only  ")
    assert r.evidence[0].span.field == "normalized_title"
    assert r.summary == "Full title only"
    restored = SummaryResult.from_mapping(json.loads(json.dumps(r.to_mapping())))
    restored.validate(p, c, e, authorized=True)
    assert restored == r


def test_deterministic_ranking_duplicates_and_irrelevant_without_entities():
    p, c, e, r = summarize(
        "One sentence. One sentence. Second sentence. Third sentence. Antimicrobial resistance may occur."
    )
    assert r.summary == "One sentence.\n\nSecond sentence.\n\nAntimicrobial resistance may occur."
    assert ExtractiveBaseline().summarize(p, c, e, authorized=True) == r
    _, c, e, r = summarize("Nutrition was discussed. No conclusions were reached.")
    assert c.label == "irrelevant" and not e.mentions and not e.events
    assert r.status == "SUMMARIZED" and not r.lexical_mention_ids


@pytest.mark.parametrize(
    "text,title,language,status",
    [
        (None, None, "en", "TEXT_UNAVAILABLE"),
        ("Texto completo.", None, "pt", "UNSUPPORTED_LANGUAGE"),
        ("incomplete", None, "en", "NO_SUITABLE_SENTENCE"),
        ("X" * 1201 + ".", None, "en", "NO_SUITABLE_SENTENCE"),
        ('Unclosed "claim. More text.', None, "en", "NO_SUITABLE_SENTENCE"),
    ],
)
def test_explicit_absence_states(text, title, language, status):
    assert summarize(text, title=title, language=language)[3].status == status


def test_no_truncation_and_no_cross_field_entities():
    text = "X" * 1200 + ". Short complete sentence."
    _, _, _, r = summarize(text, title="Antimicrobial resistance")
    assert r.summary == "Short complete sentence."
    assert not r.lexical_mention_ids
    assert len(r.summary) <= 1200


def test_rights_denied_returns_no_text_or_lexical_ids():
    p, c, e = extract("Antibiotic resistance was not detected.")
    r = ExtractiveBaseline().summarize(p, c, e, authorized=False)
    assert r.status == "TEXT_NOT_AUTHORIZED"
    assert not r.summary and not r.lexical_mention_ids and not r.candidate_event_ids
    with pytest.raises(ContractError):
        summarize("Full sentence.")[3].validate(*summarize("Full sentence.")[:3], authorized=False)


def test_tampered_hash_reference_text_and_relations_rejected():
    p, c, e, r = summarize("Antibiotic resistance was not detected.")
    for bad in (
        replace(r, classification_sha256="0" * 64),
        replace(r, extraction_sha256="0" * 64),
        replace(r, lexical_mention_ids=("invented",)),
        replace(r, evidence=(replace(r.evidence[0], text="Confirmed."),)),
    ):
        with pytest.raises(ContractError):
            bad.validate(p, c, e, authorized=True)
    value = r.to_mapping()
    value["summary"] = "invented"
    with pytest.raises(ContractError):
        SummaryResult.from_mapping(value)
    p2, c2, e2, _ = summarize("Different sentence.")
    with pytest.raises(ContractError):
        r.validate(p2, c2, e2, authorized=True)


def test_integration_replay_preserves_inputs_and_never_reruns(context, monkeypatch):
    w, h, rid, tmp = context
    ext = tmp / "extraction"
    extract_run(w, rid, h, ext)
    before = hashes(h)
    previous = hashes(ext)

    def forbidden(*args, **kwargs):
        raise AssertionError("upstream stage rerun")

    monkeypatch.setattr("aries.extraction.rules.RuleExtractor.extract", forbidden)
    monkeypatch.setattr("aries.classification.RuleBaselineClassifier.classify", forbidden)
    monkeypatch.setattr("aries.preprocessing.Preprocessor.prepare", forbidden)
    first = run(w, rid, ext, h, tmp / "first")
    second = run(w, rid, ext, h, tmp / "second")
    assert first == second and first["states"] == {"SUMMARIZED": 3}
    assert (tmp / "first/results.json").read_bytes() == (tmp / "second/results.json").read_bytes()
    assert hashes(h) == before and hashes(ext) == previous
    for invalid in (tmp / "first", w / "nested", ext / "nested"):
        with pytest.raises(ContractError):
            run(w, rid, ext, h, invalid)


@pytest.mark.parametrize("failure", ["hash", "context", "rights", "receipt", "reference"])
def test_invalid_history_aborts_before_output(context, failure):
    w, h, rid, tmp = context
    ext = tmp / "extraction"
    extract_run(w, rid, h, ext)
    path = ext / "results.json"
    if failure == "rights":
        path = next((w / "items").glob("*.json"))
        data = json.loads(path.read_text())
        data["permission"]["internal_display"] = False
    elif failure == "receipt":
        path = ext / "receipt.json"
        data = json.loads(path.read_text())
        data["classification_run"] = "wrong"
    else:
        data = json.loads(path.read_text())
        if failure == "hash":
            data["items"][0]["extraction"]["result_sha256"] = "0" * 64
        elif failure == "context":
            data["items"][0]["context"]["source"]["original_url"] = "https://invalid.example/"
        else:
            data["items"][0]["extraction"]["prepared"]["snapshot_sha256"] = "0" * 64
    path.write_text(json.dumps(data))
    with pytest.raises(ContractError):
        run(w, rid, ext, h, tmp / "out")
    assert not (tmp / "out").exists()


def test_operational_failure_is_not_absence(context):
    class Broken(ExtractiveBaseline):
        def summarize(self, *args, **kwargs):
            raise SummarizationError()

    w, h, rid, tmp = context
    ext = tmp / "extraction"
    extract_run(w, rid, h, ext)
    report = run(w, rid, ext, h, tmp / "broken", summarizer=Broken())
    assert report["states"] == {"PROCESSING_ERROR": 3} and report["validated_results"] == 0
    assert all(
        r["summarization"] is None
        for r in json.loads((tmp / "broken/results.json").read_text())["items"]
    )
