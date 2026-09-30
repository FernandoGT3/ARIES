"""SYNTHETIC / ENGINEERING ONLY; nenhum humano anotou estes dados."""

import copy
import json
from dataclasses import replace
from datetime import datetime, timezone

import pytest
from test_classification_corpus import fixtures
from test_classification_evaluation import prediction

from aries.__main__ import main
from aries.annotation.contracts import (
    Adjudication,
    CandidateExample,
    CandidateManifest,
    HumanAnnotation,
)
from aries.annotation.workflow import (
    export_package,
    freeze_corpus,
    validate_adjudications,
    validate_annotations,
    validate_frozen_corpus,
    write_artifact,
)
from aries.classification.contracts import EvidenceSpan, Label
from aries.classification.corpus import Split
from aries.classification.evaluation import evaluate
from aries.contracts import ContractError
from aries.preprocessing.contracts import fingerprint

NOW = datetime(2026, 9, 30, 13, tzinfo=timezone.utc)


def candidate():
    corpus, documents = fixtures()
    examples = tuple(
        CandidateExample(
            example_id=row.example_id,
            prepared=row.prepared,
            source_id="synthetic-classification",
            language=documents[row.prepared.prepared_id].language,
            group_id=None,
            selection_reason="SYNTHETIC / ENGINEERING ONLY; hidden sampling note",
            governance_status="redistributable",
            governance_reference="synthetic-fixture-policy",
            attribution="SYNTHETIC / ENGINEERING ONLY; texto criado para testes ARIES",
        )
        for row in corpus.examples[:2]
    )
    return CandidateManifest(
        corpus_id="annotation-engineering",
        corpus_version="candidate-v1",
        provenance="synthetic",
        examples=examples,
    ), documents


def annotation(manifest, item, reviewer="reviewer-A", **changes):
    values = dict(
        annotation_id=f"{item.example_id}-{reviewer}",
        example_id=item.example_id,
        prepared=item.prepared,
        manifest_sha256=manifest.manifest_sha256,
        annotator_id=reviewer,
        annotation_round=1,
        status="submitted",
        decision="labeled",
        label=Label.RELEVANT,
        evidence=(EvidenceSpan(field="prepared_text", start=0, end=4),),
        rationale=None,
        created_at=NOW,
        provenance="synthetic",
    )
    values.update(changes)
    return HumanAnnotation(**values)


def round_data():
    manifest, documents = candidate()
    rows = [
        annotation(manifest, item, reviewer)
        for item in manifest.examples
        for reviewer in ("reviewer-A", "reviewer-B")
    ]
    decisions = [
        Adjudication(
            adjudication_id=f"decision-{item.example_id}",
            example_id=item.example_id,
            prepared=item.prepared,
            manifest_sha256=manifest.manifest_sha256,
            annotation_sha256=tuple(
                fingerprint(row.to_mapping()) for row in rows if row.example_id == item.example_id
            ),
            adjudicator_id="adjudicator-test",
            decision="labeled",
            label=Label.RELEVANT,
            evidence=rows[0].evidence,
            rationale="SYNTHETIC test decision",
            created_at=NOW,
            provenance="synthetic",
        )
        for item in manifest.examples
    ]
    return manifest, documents, rows, decisions


def test_candidate_roundtrip_and_fingerprint_exact_snapshot():
    manifest, documents = candidate()
    manifest.validate(documents)
    data = json.loads(json.dumps(manifest.to_mapping()))
    assert CandidateManifest.from_mapping(data) == manifest
    assert "prepared_text" not in json.dumps(data)
    changed = replace(manifest, examples=manifest.examples[:1])
    assert changed.manifest_sha256 != manifest.manifest_sha256
    data["examples"].pop()
    with pytest.raises(ContractError, match="fingerprint"):
        CandidateManifest.from_mapping(data)
    missing = dict(documents)
    del missing[manifest.examples[0].prepared.prepared_id]
    with pytest.raises(ContractError):
        manifest.validate(missing)
    altered = dict(documents)
    key = manifest.examples[0].prepared.prepared_id
    altered[key] = replace(altered[key], created_at=NOW)
    with pytest.raises(ContractError):
        manifest.validate(altered)


@pytest.mark.parametrize(
    "changes",
    [
        {"examples": ()},
        {"examples": []},
        {"corpus_version": ""},
        {"schema_version": "unknown"},
        {"label_guide_version": "relevance-guide-v99"},
        {"annotation_protocol_version": "unknown"},
        {"task_version": "unknown"},
        {"target_sample_size": 0},
        {"target_sample_size": True},
        {"target_sample_size": 100},
        {"provenance": "model"},
    ],
)
def test_candidate_invalid_contract(changes):
    manifest, _ = candidate()
    with pytest.raises(ContractError):
        replace(manifest, **changes)


def test_candidate_duplicate_ids_references_and_states_rejected():
    manifest, _ = candidate()
    for examples in (
        manifest.examples * 2,
        (
            manifest.examples[0],
            replace(manifest.examples[1], example_id=manifest.examples[0].example_id),
        ),
        (manifest.examples[0], replace(manifest.examples[0], example_id="new")),
    ):
        with pytest.raises(ContractError):
            replace(manifest, examples=examples)
    for changes in (
        {"annotation_status": "gold"},
        {"governance_status": []},
        {"prepared": "PMID"},
        {"governance_reference": None},
        {"attribution": None},
    ):
        with pytest.raises(ContractError):
            replace(manifest.examples[0], **changes)


@pytest.mark.parametrize(
    "status", ["redistribution_unknown", "allowed_internal", "restricted", "excluded"]
)
def test_governance_unknown_internal_restricted_never_exports_text(status):
    manifest, documents = candidate()
    manifest = replace(
        manifest,
        examples=tuple(replace(row, governance_status=status) for row in manifest.examples),
    )
    package = export_package(manifest, documents, annotator_id="reviewer-A", annotation_round=1)
    assert all(
        row["display_mode"] == "reference_only"
        and row["prepared_text"] is None
        and row["normalized_title"] is None
        and row["attribution"] is None
        for row in package["items"]
    )
    rows = [annotation(manifest, row) for row in manifest.examples]
    if status == "allowed_internal":
        validate_annotations(
            manifest, documents, rows, reviewers=["reviewer-A"], annotation_round=1
        )
    else:
        with pytest.raises(ContractError, match="permissão"):
            validate_annotations(
                manifest, documents, rows, reviewers=["reviewer-A"], annotation_round=1
            )


def test_blind_export_whitelist_and_independent_reviewers():
    manifest, documents = candidate()
    a = export_package(manifest, documents, annotator_id="reviewer-A", annotation_round=1)
    b = export_package(manifest, documents, annotator_id="reviewer-B", annotation_round=1)
    assert a["items"] == b["items"]
    assert a["annotator_id"] != b["annotator_id"]
    assert set(a["items"][0]) == {
        "example_id",
        "prepared",
        "language",
        "display_mode",
        "normalized_title",
        "prepared_text",
        "attribution",
        "governance_reference",
    }
    serialized = json.dumps(a)
    for forbidden in (
        "prediction",
        "score",
        "baseline",
        "selection_reason",
        "group_id",
        "split",
        "query",
        "reviewer-B",
    ):
        assert forbidden not in serialized
    assert (
        a["items"][0]["prepared_text"]
        == documents[manifest.examples[0].prepared.prepared_id].prepared_text
    )


@pytest.mark.parametrize(
    "changes",
    [
        {"annotator_id": "person@example.org"},
        {"annotator_id": "Full Name"},
        {"annotator_id": "12345678901"},
        {"annotation_round": True},
        {"annotation_round": 0},
        {"status": "gold"},
        {"decision": "model-suggested"},
        {"label": "relevant"},
        {"evidence": ()},
        {"evidence": []},
        {"decision": "needs_review"},
        {"created_at": None},
        {"annotation_protocol_version": "unknown"},
        {"label_guide_version": "unknown"},
        {"provenance": "llm"},
        {"rationale": "x" * 1001},
    ],
)
def test_individual_invalid_annotation(changes):
    manifest, _ = candidate()
    with pytest.raises(ContractError):
        annotation(manifest, manifest.examples[0], **changes)


def test_annotation_roundtrip_and_invalid_json_fields():
    manifest, _ = candidate()
    row = annotation(manifest, manifest.examples[0])
    data = json.loads(json.dumps(row.to_mapping()))
    assert HumanAnnotation.from_mapping(data) == row
    for changed in (
        {**data, "label": "maybe"},
        {**data, "suggested_label": "relevant"},
        {**data, "prepared": {}},
        {**data, "evidence": [{"field": "prepared_text", "start": -1, "end": 5}]},
    ):
        with pytest.raises(ContractError):
            HumanAnnotation.from_mapping(changed)


def test_missing_duplicate_unexpected_wrong_reviewer_round_and_snapshot():
    manifest, documents, rows, _ = round_data()
    options = dict(reviewers=["reviewer-A", "reviewer-B"], annotation_round=1)
    for changed in (
        rows[:-1],
        rows + [rows[0]],
        [replace(rows[0], example_id="unexpected"), *rows[1:]],
        [replace(rows[0], annotator_id="unassigned"), *rows[1:]],
        [replace(rows[0], annotation_round=2), *rows[1:]],
        [replace(rows[0], manifest_sha256="0" * 64), *rows[1:]],
        [replace(rows[0], prepared=manifest.examples[1].prepared), *rows[1:]],
        [replace(rows[0], status="draft"), *rows[1:]],
        [
            replace(rows[0], evidence=(EvidenceSpan(field="prepared_text", start=0, end=99999),)),
            *rows[1:],
        ],
    ):
        with pytest.raises(ContractError):
            validate_annotations(manifest, documents, changed, **options)
    report = validate_annotations(manifest, documents, rows[:-1], **options, require_complete=False)
    assert "missing_annotation" in report.values()
    with pytest.raises(ContractError):
        validate_annotations(
            manifest, documents, [], reviewers=["reviewer-A", "reviewer-A"], annotation_round=1
        )


def test_disagreement_needs_review_and_no_automatic_gold():
    manifest, documents, rows, _ = round_data()
    options = dict(reviewers=["reviewer-A", "reviewer-B"], annotation_round=1)
    report = validate_annotations(manifest, documents, rows, **options)
    assert set(report.values()) == {"agreement"}
    rows[1] = replace(rows[1], label=Label.IRRELEVANT)
    report = validate_annotations(manifest, documents, rows, **options)
    assert report[rows[1].example_id] == "disagreement"
    rows[1] = replace(
        rows[1], decision="needs_review", label=None, evidence=(), rationale="scope uncertain"
    )
    report = validate_annotations(manifest, documents, rows, **options)
    assert report[rows[1].example_id] == "needs_review"
    assert all(isinstance(state, str) for state in report.values())  # Sem gold ou estatística.


def test_adjudication_preserves_both_originals_and_rejects_tampering():
    manifest, documents, rows, decisions = round_data()
    options = dict(reviewers=["reviewer-A", "reviewer-B"], annotation_round=1)
    originals = [row.to_mapping() for row in rows]
    validate_adjudications(manifest, documents, rows, decisions, **options)
    assert [row.to_mapping() for row in rows] == originals
    data = json.loads(json.dumps(decisions[0].to_mapping()))
    assert Adjudication.from_mapping(data) == decisions[0]
    for changed in (
        decisions[:-1],
        decisions + [decisions[0]],
        [replace(decisions[0], annotation_sha256=("0" * 64,)), decisions[1]],
        [replace(decisions[0], created_at=NOW.replace(year=2025)), decisions[1]],
    ):
        with pytest.raises(ContractError):
            validate_adjudications(manifest, documents, rows, changed, **options)
    with pytest.raises(ContractError, match="originais"):
        validate_adjudications(
            manifest,
            documents,
            [replace(rows[0], rationale="changed"), *rows[1:]],
            decisions,
            **options,
        )


def test_frozen_fingerprint_no_mutation_or_silent_overwrite(tmp_path):
    manifest, documents, rows, decisions = round_data()
    options = dict(
        reviewers=["reviewer-A", "reviewer-B"],
        annotation_round=1,
        corpus_version="frozen-engineering-v1",
        frozen_at=NOW,
    )
    frozen = freeze_corpus(manifest, documents, rows, decisions, **options)
    validate_frozen_corpus(json.loads(json.dumps(frozen)), documents)
    assert frozen["annotations"] == [row.to_mapping() for row in rows]
    assert frozen["manifest"]["provenance"] == "synthetic"
    assert "split" not in frozen and "gold" not in frozen
    damaged = copy.deepcopy(frozen)
    damaged["annotations"][0]["label"] = "irrelevant"
    with pytest.raises(ContractError):
        validate_frozen_corpus(damaged, documents)
    without_checksum = {k: v for k, v in damaged.items() if k != "corpus_sha256"}
    damaged["corpus_sha256"] = fingerprint(without_checksum)
    with pytest.raises(ContractError):
        validate_frozen_corpus(damaged, documents)  # Hash externo refeito não reescreve originais.
    path = tmp_path / "frozen.json"
    write_artifact(path, frozen)
    original_bytes = path.read_bytes()
    with pytest.raises(ContractError):
        write_artifact(path, damaged)
    assert path.read_bytes() == original_bytes
    with pytest.raises(ContractError):
        freeze_corpus(
            manifest,
            documents,
            rows,
            decisions,
            **{**options, "corpus_version": manifest.corpus_version},
        )
    unresolved = replace(decisions[0], decision="needs_review", label=None)
    with pytest.raises(ContractError):
        freeze_corpus(manifest, documents, rows, [unresolved, decisions[1]], **options)


def test_unicode_and_malicious_notes_remain_inert(tmp_path):
    manifest, documents = candidate()
    item = manifest.examples[0]
    text = "<script>alert(1)</script> $(touch SHOULD_NOT_EXIST) resistência µ μ ≥ 10² 🧬"
    document = replace(documents[item.prepared.prepared_id], prepared_text=text)
    from aries.classification.contracts import PreparedReference

    item = replace(item, prepared=PreparedReference.of(document))
    manifest = replace(manifest, examples=(item,))
    documents[document.prepared_id] = document
    package = export_package(manifest, documents, annotator_id="reviewer-A", annotation_round=1)
    assert package["items"][0]["prepared_text"] == text
    start = text.index("🧬")
    row = annotation(
        manifest,
        item,
        evidence=(EvidenceSpan(field="prepared_text", start=start, end=start + 1),),
        rationale=text,
    )
    validate_annotations(manifest, documents, [row], reviewers=["reviewer-A"], annotation_round=1)
    write_artifact(tmp_path / "inert.json", row.to_mapping())
    assert json.loads((tmp_path / "inert.json").read_text())["rationale"] == text
    assert not (tmp_path / "SHOULD_NOT_EXIST").exists()


def test_cli_export_validate_import_and_no_partial_write(tmp_path, capsys):
    manifest, documents = candidate()
    mp, dp, ap, output = [
        tmp_path / name for name in ("manifest", "prepared", "annotations", "output")
    ]
    mp.write_text(json.dumps(manifest.to_mapping()))
    dp.write_text(json.dumps([row.to_mapping() for row in documents.values()]))
    common = ["--manifest", str(mp), "--prepared-documents", str(dp), "--round", "1"]
    assert (
        main(
            [
                "annotations",
                "export",
                *common,
                "--annotator-id",
                "reviewer-A",
                "--output",
                str(output),
            ]
        )
        == 0
    )
    assert json.loads(output.read_text())["schema_version"] == "blind-annotation-package-v1"
    ap.write_text(json.dumps([annotation(manifest, row).to_mapping() for row in manifest.examples]))
    args = [*common, "--annotations", str(ap), "--reviewer", "reviewer-A"]
    assert main(["annotations", "validate", *args]) == 0
    imported = tmp_path / "imported"
    assert main(["annotations", "import", *args, "--output", str(imported)]) == 0
    assert json.loads(imported.read_text()) == json.loads(ap.read_text())
    before = imported.read_bytes()
    assert main(["annotations", "import", *args, "--output", str(imported)]) == 1
    assert imported.read_bytes() == before
    ap.write_text("[]")
    missing = tmp_path / "must-not-exist"
    assert main(["annotations", "import", *args, "--output", str(missing)]) == 1
    assert not missing.exists()
    captured = capsys.readouterr()
    assert str(tmp_path) not in captured.err + captured.out
    assert "prepared_text" not in captured.err + captured.out


def test_split_version_additive_without_metric_changes():
    corpus, documents = fixtures()
    corpus = replace(
        corpus, examples=tuple(replace(row, split=Split.TEST) for row in corpus.examples[:2])
    )
    results = [
        prediction(row, documents[row.prepared.prepared_id], row.label) for row in corpus.examples
    ]
    before = evaluate(corpus, results, documents, split=Split.TEST)
    after = evaluate(
        corpus, results, documents, split=Split.TEST, split_version="engineering-split-v1"
    )
    assert after.pop("split_version") == "engineering-split-v1"
    assert before.pop("split_version") is None
    assert after == before and after["evaluation_version"] == "relevance-evaluation-v2"
    with pytest.raises(ContractError):
        evaluate(corpus, results, documents, split=Split.TEST, split_version="")
