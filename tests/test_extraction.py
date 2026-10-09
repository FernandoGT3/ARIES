"""S32-P: cenários sintéticos independentes da amostra real."""

import json
from dataclasses import replace
from hashlib import sha256

import pytest
from test_functional_classification import document, rights
from test_preprocessing import raw

from aries.classification import RuleBaselineClassifier
from aries.contracts import ContractError
from aries.extraction.contracts import ExtractionError, ExtractionResult
from aries.extraction.rules import RuleExtractor
from aries.extraction.workflow import run
from aries.functional_classification import admit, open_workspace, run_offline
from aries.persistence.sqlite import SQLiteDocumentRepository
from aries.preprocessing import Preprocessor


def extract(text, *, title=None, language="en"):
    prepared = Preprocessor().prepare(raw(original_text=text, title=title, language=language))
    classified = RuleBaselineClassifier().classify(prepared)
    return prepared, classified, RuleExtractor().extract(prepared, classified)


def test_categories_case_repeat_overlap_offsets_roundtrip():
    p, c, r = extract(
        "Évidence: ESCHERICHIA COLI and E. coli; antibiotic resistance, colistin, humans, livestock, wastewater in France on 2026-01-01."
    )
    assert len([m for m in r.mentions if m.category == "microorganism"]) == 2
    assert {m.category for m in r.mentions} == {
        "microorganism",
        "antimicrobial",
        "resistance",
        "one_health",
        "location",
        "date",
    }
    assert not any(m.text == "antibiotic" for m in r.mentions)
    assert len({m.mention_id for m in r.mentions}) == len(r.mentions)
    assert not r.events
    for m in r.mentions:
        assert getattr(p, m.evidence.field)[m.evidence.start : m.evidence.end] == m.text
    restored = ExtractionResult.from_mapping(json.loads(json.dumps(r.to_mapping())))
    restored.validate(p, c)
    assert restored == r


@pytest.mark.parametrize(
    "text",
    ["nothing recognized", "xSalmonella SalmonellaX", "blaKPC-2 mcr-10", "2026-02-30", "patients"],
)
def test_no_partial_match_or_invented_date(text):
    _, _, r = extract(text)
    assert r.state == "NO_SUPPORTED_EXTRACTION"


@pytest.mark.parametrize(
    "prefix,negative,uncertain",
    [
        ("An", "not_detected", "not_detected"),
        ("No", "explicit", "not_detected"),
        ("No evidence of an", "explicit", "not_detected"),
        ("Possible", "not_detected", "explicit"),
        ("Suspected", "not_detected", "explicit"),
    ],
)
def test_outbreak_grammar_qualifiers_and_attributes(prefix, negative, uncertain):
    _, _, r = extract(f"{prefix} outbreak of Salmonella in France on 2026-01-02.")
    assert len(r.events) == 1
    e = r.events[0]
    assert (e.negation, e.uncertainty) == (negative, uncertain)
    assert e.location_id and e.date_id
    assert e.state == "TEXTUAL_CANDIDATE_NOT_CONFIRMED"
    assert not any(m.category == "resistance" for m in r.mentions)


@pytest.mark.parametrize(
    "text",
    [
        "Outbreak",
        "Salmonella. An outbreak was discussed.",
        "An outbreak of Salmonella?",
        "An outbreak of Salmonella in France on 2026-02-30.",
        "There is no proof that an outbreak of Salmonella occurred.",
        "Possible mechanisms were studied. Salmonella was mentioned.",
    ],
)
def test_insufficient_event_support(text):
    assert not extract(text)[2].events


def test_resistance_and_surveillance_are_distinct():
    _, _, r = extract(
        "Antibiotic resistance was not detected in Escherichia coli in Brazil. Surveillance of antimicrobial resistance was conducted in France."
    )
    assert [e.event_type for e in r.events] == ["resistance_detection", "surveillance"]
    assert r.events[0].negation == "explicit"
    assert (
        extract("Antibiotic resistance was possibly detected.")[2].events[0].uncertainty
        == "explicit"
    )


def test_unknown_language_and_empty_text():
    assert extract("Salmonella", language="pt")[2].state == "NO_SUPPORTED_EXTRACTION"
    assert extract(None)[2].state == "NO_SUPPORTED_EXTRACTION"


def test_contract_rejects_tampering_and_other_snapshot():
    p, c, r = extract("Salmonella")
    bad = replace(r, mentions=(replace(r.mentions[0], text="invented"),))
    with pytest.raises(ContractError):
        bad.validate(p, c)
    value = r.to_mapping()
    value["version"] = "altered"
    with pytest.raises(ContractError):
        ExtractionResult.from_mapping(value)
    p2, c2, _ = extract("France")
    with pytest.raises(ContractError):
        r.validate(p2, c2)


@pytest.fixture
def context(tmp_path):
    history = tmp_path / "history"
    history.mkdir()
    with SQLiteDocumentRepository(history / "raw.sqlite3") as repo:
        repo.save(document(999, "Historical content"))
    workspace = history / "functional"
    open_workspace(workspace, create=True)
    for i, text in enumerate(
        ("Salmonella in France.", "Unknown content.", "Antimicrobial resistance in humans.")
    ):
        doc = replace(document(i, text), title="Synthetic", language="en")
        admit(workspace, doc, *rights(doc), set())
    report = run_offline(workspace, history)
    return workspace, history, report["run_id"], tmp_path


def hashes(root):
    return {str(p): sha256(p.read_bytes()).hexdigest() for p in root.rglob("*") if p.is_file()}


def test_integration_all_labels_rights_replay_and_preservation(context):
    w, h, rid, tmp = context
    before = hashes(h)
    first = run(w, rid, h, tmp / "first")
    second = run(w, rid, h, tmp / "second")
    assert first == second
    assert first["documents"] == 3
    assert first["states"] == {"SUPPORTED_EXTRACTION": 2, "NO_SUPPORTED_EXTRACTION": 1}
    assert first["valid_results_percent"] == 100
    assert hashes(h) == before
    assert (tmp / "first/results.json").read_bytes() == (tmp / "second/results.json").read_bytes()
    with pytest.raises(ContractError):
        run(w, rid, h, tmp / "first")


@pytest.mark.parametrize(
    "failure", ["permission", "history", "source", "classification", "rights_path"]
)
def test_invalid_input_fails_before_output(context, failure):
    w, h, rid, tmp = context
    if failure == "permission":
        p = next((w / "items").glob("*.json"))
        data = json.loads(p.read_text())
        data["permission"]["internal_storage"] = None
        p.write_text(json.dumps(data))
    elif failure == "history":
        with (
            SQLiteDocumentRepository(w / "raw.sqlite3") as source,
            SQLiteDocumentRepository(h / "raw.sqlite3") as target,
        ):
            target.save(
                source.get_by_external_identity(
                    "ecdc_news", "https://www.ecdc.europa.eu/en/news-events/synthetic-0"
                )
            )
    else:
        p = w / "runs" / rid / "results.json"
        data = json.loads(p.read_text())
        if failure == "source":
            data["items"][0]["source"]["original_url"] = "https://invalid.example/"
        elif failure == "classification":
            data["items"][0]["classification"]["result"]["result_sha256"] = "0" * 64
        else:
            data["items"][0]["rights_reference"] = "../workspace.json"
        p.write_text(json.dumps(data))
    with pytest.raises(ContractError):
        run(w, rid, h, tmp / "out")
    assert not (tmp / "out").exists()


def test_processing_error_is_not_empty_extraction(context):
    class Broken(RuleExtractor):
        def extract(self, document, classification):
            raise ExtractionError()

    w, h, rid, tmp = context
    report = run(w, rid, h, tmp / "broken", extractor=Broken())
    assert report["states"] == {"PROCESSING_ERROR": 3}
    assert report["validated_results"] == 0


def test_output_symlink_and_nested_workspace_refused(context):
    w, h, rid, tmp = context
    (tmp / "link").symlink_to(w, target_is_directory=True)
    for output in (tmp / "link" / "new", w / "new"):
        with pytest.raises(ContractError):
            run(w, rid, h, output)


def test_invalid_serialization_does_not_publish_partial_result(context):
    class InvalidSerialization(ExtractionResult):
        def to_mapping(self):
            return {**super().to_mapping(), "result_sha256": "0" * 64}

    class InvalidAdapter(RuleExtractor):
        def extract(self, document, classification):
            r = super().extract(document, classification)
            return InvalidSerialization(
                r.prepared, r.classification_sha256, r.method, r.version, r.mentions, r.events
            )

    w, h, rid, tmp = context
    report = run(w, rid, h, tmp / "invalid", extractor=InvalidAdapter())
    assert report["error_count"] == 3
    rows = json.loads((tmp / "invalid/results.json").read_text())["items"]
    assert all(r["extraction"] is None and r["state"] == "PROCESSING_ERROR" for r in rows)
