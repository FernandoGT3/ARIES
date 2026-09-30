"""S15 SYNTHETIC / ENGINEERING ONLY. Não contém respostas nem métricas humanas."""

import copy
import json
from dataclasses import asdict, replace
from datetime import date
from pathlib import Path

import pytest
from test_annotation import NOW, annotation, candidate, round_data
from test_preprocessing import raw

from aries.__main__ import main
from aries.annotation.contracts import CandidateManifest, ConsensusAdjudication
from aries.annotation.review import agreement, close_round, protect_used_version
from aries.annotation.rights import RightsRecord
from aries.annotation.selection import (
    candidate_from_snapshot,
    publication_interval,
    select_calibration,
    selection_metadata,
)
from aries.annotation.workflow import (
    export_package,
    freeze_corpus,
    validate_adjudications,
    validate_annotations,
    validate_frozen_corpus,
)
from aries.classification.contracts import EvidenceSpan, Label, PreparedReference
from aries.contracts import ContractError
from aries.preprocessing import Preprocessor
from aries.preprocessing.contracts import fingerprint

PLAN = json.loads((Path(__file__).parents[1] / "config/calibration-selection-v1.json").read_text())


def rights(reference, **changes):
    values = dict(
        artifact_sha256=reference.snapshot_sha256,
        may_display_internal=True,
        may_store_internal=True,
        may_redistribute=True,
        license_id="synthetic-engineering-only",
        terms_reference="https://example.org/synthetic-policy",
        rights_evidence="ENGINEERING ONLY; invented fixture permission",
        rights_checked_at=NOW,
        rights_notes="Private curator note; never export",
    )
    values.update(changes)
    return RightsRecord(**values)


def pool_data():
    pool, documents, raws = [], {}, {}
    for source, cells in PLAN["quotas"].items():
        for stratum, count in cells.items():
            for index in range(count):
                key = f"synthetic-{source}-{stratum}-{index}"
                original = raw(
                    document_id=key,
                    source_id=source,
                    source_name="SYNTHETIC / ENGINEERING ONLY",
                    external_id=key,
                    original_url="https://example.org/" + key,
                    original_text=f"ENGINEERING ONLY unique text {key}. Na\u0303o µ μ ≥ 10² 🧬.",
                    title="ENGINEERING ONLY",
                    language="en",
                    published_at_raw="2026 Aug",
                )
                prepared = Preprocessor().prepare(original, created_at=NOW)
                item = candidate_from_snapshot(
                    original,
                    prepared,
                    rights(PreparedReference.of(prepared)),
                    sampling_stratum=stratum,
                    selection_reason="SYNTHETIC / ENGINEERING ONLY; no scientific labels",
                    attribution="ENGINEERING ONLY; fixture text",
                )
                pool.append(item)
                documents[prepared.prepared_id] = prepared
                raws[(original.document_id, original.document_version)] = original
    return pool, documents, raws


def select(pool, documents, raws, **changes):
    options = dict(created_at=NOW, provenance="synthetic", raw_documents=raws)
    options.update(changes)
    return select_calibration(pool, documents, PLAN, **options)


@pytest.mark.parametrize(
    "value,expected",
    [
        ("2025", (date(2025, 1, 1), date(2025, 12, 31))),
        ("2026 Aug", (date(2026, 8, 1), date(2026, 8, 31))),
        ("2026 Aug 31", (date(2026, 8, 31), date(2026, 8, 31))),
        ("2025-01-01", (date(2025, 1, 1), date(2025, 1, 1))),
        ("Mon, 31 Aug 2026 23:00:00 -0300", (date(2026, 8, 31), date(2026, 8, 31))),
        (None, None),
        ("2026-02-30", None),
        ("2026 Spring", None),
        ("date unknown", None),
    ],
)
def test_publication_preserves_precision_and_offset_day(value, expected):
    assert publication_interval(value) == expected


def test_selection_reproducible_complete_blind_and_immutable():
    pool, documents, raws = pool_data()
    original = [item.to_mapping() for item in pool]
    manifest, diagnostic = select(pool, documents, raws)
    reverse, other = select(pool[::-1], documents, raws)
    assert manifest == reverse and diagnostic == other
    assert manifest is not None and len(manifest.examples) == 60
    assert manifest.provenance == "synthetic" and manifest.schema_version == "corpus-manifest-v2"
    assert [selection_metadata(row)["selection_order"] for row in manifest.examples] == list(
        range(1, 61)
    )
    assert [item.to_mapping() for item in pool] == original
    assert CandidateManifest.from_mapping(json.loads(json.dumps(manifest.to_mapping()))) == manifest
    assert all("label" not in item.to_mapping() for item in manifest.examples)
    packages = [
        export_package(manifest, documents, annotator_id=who, annotation_round=1)
        for who in ("reviewer-A", "reviewer-B")
    ]
    assert packages[0]["items"] == packages[1]["items"]
    content = json.dumps(packages[0])
    for key in (
        "sampling_stratum",
        "selection_order",
        "selection_reason",
        "rights_notes",
        "source_id",
        "reviewer-B",
        "prediction",
        "split",
        "query",
    ):
        assert key not in content
    assert "Não µ μ ≥ 10² 🧬" in documents[pool[0].prepared.prepared_id].prepared_text
    # Manifest fingerprint inclui instante da execução; membership e ordem continuam estáveis.
    later, _ = select(pool, documents, raws, created_at=NOW.replace(hour=14))
    assert later.examples == manifest.examples
    assert later.manifest_sha256 != manifest.manifest_sha256


def test_selection_deficits_groups_duplicates_and_raw_lineage():
    pool, documents, raws = pool_data()
    missing, diagnostic = select(pool[:-1], documents, raws)
    assert missing is None and diagnostic["status"] == "NOT_CREATED"
    assert diagnostic["deficits"] == {"ecdc_news/boundary": 1}
    grouped = [
        replace(item, group_id="known-related-group") if index < 2 else item
        for index, item in enumerate(pool)
    ]
    assert select(grouped, documents, raws)[0] is None
    with pytest.raises(ContractError, match="duplicado"):
        select(pool + [pool[0]], documents, raws)
    data = selection_metadata(pool[0])
    data["canonical_url"] = "https://example.org/forged"
    with pytest.raises(ContractError, match="raw exato"):
        select([replace(pool[0], selection_metadata=json.dumps(data)), *pool[1:]], documents, raws)
    with pytest.raises(ContractError, match="raw exato"):
        select(pool, documents, {})
    bad_plan = copy.deepcopy(PLAN)
    bad_plan["quotas"]["pubmed"]["boundary"] = 3.0
    with pytest.raises(ContractError):
        select_calibration(
            pool, documents, bad_plan, created_at=NOW, provenance="synthetic", raw_documents=raws
        )


@pytest.mark.parametrize(
    "changes,reason",
    [
        ({"published_at_raw": "2027 Mar"}, "PUBLICATION_OUT_OF_SCOPE_OR_UNKNOWN"),
        ({"published_at_raw": "2026"}, "PUBLICATION_OUT_OF_SCOPE_OR_UNKNOWN"),
        ({"published_at_raw": None}, "PUBLICATION_OUT_OF_SCOPE_OR_UNKNOWN"),
        ({"language": "pt"}, "LANGUAGE_OUT_OF_SCOPE"),
        ({"source_id": "other"}, "SOURCE_OUT_OF_SCOPE"),
    ],
)
def test_scope_exclusions_do_not_fill_unknown_dates(changes, reason):
    pool, documents, raws = pool_data()
    previous = next(iter(raws.values()))
    original = replace(previous, **changes)
    prepared = Preprocessor().prepare(original, created_at=NOW)
    item = candidate_from_snapshot(
        original,
        prepared,
        rights(PreparedReference.of(prepared)),
        sampling_stratum="amr_enriched",
        selection_reason="ENGINEERING ONLY",
        attribution="synthetic",
    )
    documents[prepared.prepared_id] = prepared
    raws[(original.document_id, original.document_version)] = original
    manifest, diagnostic = select([item, *pool[1:]], documents, raws)
    assert manifest is None and diagnostic["excluded"] == {reason: 1}


def test_exact_body_duplicates_transitive_with_group_even_when_ineligible():
    pool, documents, raws = pool_data()
    originals = list(raws.values())
    # Item 0 bridges group relation to 1 and exact duplicate body to 2; itself ineligible.
    original = replace(originals[2], original_text=originals[0].original_text)
    prepared = Preprocessor().prepare(original, created_at=NOW)
    documents[prepared.prepared_id] = prepared
    raws[(original.document_id, original.document_version)] = original
    pool[2] = candidate_from_snapshot(
        original,
        prepared,
        rights(PreparedReference.of(prepared)),
        sampling_stratum="amr_enriched",
        selection_reason="ENGINEERING ONLY",
        attribution="synthetic",
    )
    pool[0] = replace(pool[0], group_id="bridge", governance_status="excluded")
    pool[1] = replace(pool[1], group_id="bridge")
    manifest, diagnostic = select(pool, documents, raws)
    assert manifest is None
    assert diagnostic["deficits"]["pubmed/amr_enriched"] == 2


@pytest.mark.parametrize("permission", [False, None])
def test_rights_unknown_or_denied_reference_only_and_selection_guard(permission):
    pool, documents, raws = pool_data()
    pool[0] = replace(pool[0], rights=replace(pool[0].rights, may_store_internal=permission))
    manifest, diagnostic = select(pool, documents, raws)
    assert manifest is None and diagnostic["excluded"] == {"INTERNAL_RIGHTS_UNCONFIRMED": 1}
    manifest = CandidateManifest(
        corpus_id="engineering", corpus_version="v1", provenance="synthetic", examples=(pool[0],)
    )
    package = export_package(manifest, documents, annotator_id="reviewer-A", annotation_round=1)
    assert package["items"][0]["display_mode"] == "reference_only"
    assert package["items"][0]["prepared_text"] is None
    with pytest.raises(ContractError, match="permissão"):
        validate_annotations(
            manifest,
            documents,
            [annotation(manifest, pool[0])],
            reviewers=["reviewer-A"],
            annotation_round=1,
        )


def test_internal_rights_are_not_redistribution_and_legacy_flags_not_permission():
    manifest, documents = candidate()
    item = manifest.examples[0]
    allowed = rights(item.prepared, may_redistribute=None)
    assert RightsRecord.from_mapping(json.loads(json.dumps(allowed.to_mapping()))) == allowed
    manifest = replace(manifest, examples=(replace(item, rights=allowed),))
    package = export_package(manifest, documents, annotator_id="reviewer-A", annotation_round=1)
    assert package["items"][0]["display_mode"] == "reference_only"
    assert "Private curator" not in json.dumps(package)
    validate_annotations(
        manifest,
        documents,
        [annotation(manifest, manifest.examples[0])],
        reviewers=["reviewer-A"],
        annotation_round=1,
    )
    # In-memory contract simulation only: declaring human never authorizes missing rights.
    legacy, documents = candidate()
    legacy = replace(legacy, provenance="human")
    assert all(
        row["display_mode"] == "reference_only"
        for row in export_package(legacy, documents, annotator_id="reviewer-A", annotation_round=1)[
            "items"
        ]
    )
    with pytest.raises(ContractError, match="atribuído"):
        export_package(legacy, documents, annotator_id="reviewer-C", annotation_round=1)
    for changes in (
        {"may_store_internal": "true"},
        {"rights_evidence": None},
        {"rights_checked_at": None},
    ):
        with pytest.raises(ContractError):
            replace(allowed, **changes)
    with pytest.raises(ContractError, match="outro artefato"):
        replace(item, rights=replace(allowed, artifact_sha256="0" * 64))


def test_closed_round_required_agreement_denominators_kappa_and_no_scientific_gate():
    manifest, documents, rows, _ = round_data()
    for changed in (rows[:-1], [replace(rows[0], status="draft"), *rows[1:]]):
        with pytest.raises(ContractError):
            close_round(manifest, documents, changed, annotation_round=1, closed_at=NOW)
    with pytest.raises(ContractError):
        agreement(manifest, documents, rows, closure={})
    closure = close_round(manifest, documents, rows, annotation_round=1, closed_at=NOW)
    report = agreement(manifest, documents, rows, closure=closure)
    assert report["raw_agreement"] == {"numerator": 2, "denominator": 2, "value": 1.0}
    assert report["cohens_kappa"] is None  # Pe=1; jamais inventar kappa=1.
    changed = [
        replace(row, label=Label.IRRELEVANT) if index >= 2 else row
        for index, row in enumerate(rows)
    ]
    with pytest.raises(ContractError):
        agreement(manifest, documents, changed, closure=closure)
    closure = close_round(manifest, documents, changed, annotation_round=1, closed_at=NOW)
    report = agreement(manifest, documents, changed, closure=closure)
    assert report["cohens_kappa"] == 1.0 and report["thresholds_met"]
    assert report["calibration_gate"] == "NOT_APPLICABLE_ENGINEERING"
    changed[0] = replace(
        changed[0],
        decision="needs_review",
        label=None,
        evidence=(),
        rationale="Ambiguous engineering fixture",
    )
    closure = close_round(manifest, documents, changed, annotation_round=1, closed_at=NOW)
    report = agreement(manifest, documents, changed, closure=closure)
    assert report["raw_agreement"]["value"] == 0.5
    assert report["unresolved_pair_count"] == 1 and report["kappa_pair_denominator"] == 1
    assert report["cohens_kappa"] is None


def test_consensus_preserves_originals_and_unresolved_cannot_freeze():
    manifest, documents, rows, decisions = round_data()
    rows[1] = replace(rows[1], label=Label.IRRELEVANT)
    originals = [row.to_mapping() for row in rows]
    decisions[0] = replace(
        decisions[0], annotation_sha256=tuple(fingerprint(row.to_mapping()) for row in rows[:2])
    )
    consensus = [
        ConsensusAdjudication(
            adjudication=replace(row, adjudicator_id="reviewer-A"),
            participant_ids=("reviewer-A", "reviewer-B"),
            status="consensus_adjudicated" if index == 0 else "agreed",
        )
        for index, row in enumerate(decisions)
    ]
    assert (
        ConsensusAdjudication.from_mapping(json.loads(json.dumps(consensus[0].to_mapping())))
        == consensus[0]
    )
    options = dict(reviewers=["reviewer-A", "reviewer-B"], annotation_round=1)
    validate_adjudications(manifest, documents, rows, consensus, **options)
    with pytest.raises(ContractError, match="acordo"):
        validate_adjudications(
            manifest,
            documents,
            rows,
            [replace(consensus[0], status="agreed"), consensus[1]],
            **options,
        )
    frozen = freeze_corpus(
        manifest,
        documents,
        rows,
        consensus,
        **options,
        corpus_version="engineering-consensus-v1",
        frozen_at=NOW,
    )
    validate_frozen_corpus(json.loads(json.dumps(frozen)), documents)
    assert frozen["annotations"] == originals
    unresolved = replace(
        consensus[0],
        adjudication=replace(consensus[0].adjudication, decision="needs_review", label=None),
        status="needs_expert_adjudication",
    )
    validate_adjudications(manifest, documents, rows, [unresolved, consensus[1]], **options)
    with pytest.raises(ContractError, match="não resolvida"):
        freeze_corpus(
            manifest,
            documents,
            rows,
            [unresolved, consensus[1]],
            **options,
            corpus_version="engineering-consensus-v1",
            frozen_at=NOW,
        )
    with pytest.raises(ContractError):
        replace(consensus[0], participant_ids=("reviewer-A", "third-party"))


@pytest.mark.parametrize(
    "field,version",
    [
        ("label_guide_version", "relevance-guide-v1"),
        ("annotation_protocol_version", "relevance-annotation-v1"),
    ],
)
def test_first_human_use_including_draft_and_uncertainty_freezes_semantics(field, version):
    manifest, _ = candidate()
    synthetic = annotation(
        manifest,
        manifest.examples[0],
        status="draft",
        decision="needs_review",
        label=None,
        evidence=(),
        rationale="ENGINEERING ONLY",
    )
    args = dict(
        field=field,
        previous_version=version,
        proposed_version=version,
        previous_semantic_sha256="0" * 64,
        proposed_semantic_sha256="1" * 64,
    )
    protect_used_version([synthetic], **args)
    # Simulated discriminator only, never persisted/exported as a real human answer.
    simulated = replace(synthetic, provenance="human")
    with pytest.raises(ContractError, match="nova versão"):
        protect_used_version([simulated], **args)
    protect_used_version([simulated], **{**args, "proposed_version": version + ".next"})
    protect_used_version([simulated], **{**args, "proposed_semantic_sha256": "0" * 64})


@pytest.mark.parametrize(
    "text,label",
    [
        ("blaKPC detected in urban wastewater", Label.RELEVANT),
        (
            "Generic One Health education without an AMR or antimicrobial use connection.",
            Label.IRRELEVANT,
        ),
        ("Resistance to mechanical stress in a bridge.", Label.IRRELEVANT),
        ("AMR was measured.", None),
    ],
)
def test_s15_boundary_contract_examples_are_not_model_predictions(text, label):
    manifest, documents = candidate()
    item = manifest.examples[0]
    document = replace(documents[item.prepared.prepared_id], prepared_text=text)
    item = replace(item, prepared=PreparedReference.of(document))
    manifest = replace(manifest, examples=(item,))
    documents[document.prepared_id] = document
    row = annotation(
        manifest,
        item,
        label=label,
        decision="labeled" if label is not None else "needs_review",
        evidence=(EvidenceSpan(field="prepared_text", start=0, end=len(text)),) if label else (),
        rationale="S15 engineered expected boundary; not scientific annotation",
    )
    validate_annotations(manifest, documents, [row], reviewers=["reviewer-A"], annotation_round=1)
    assert (row.label is None) == (row.decision == "needs_review")


def test_select_cli_success_replay_and_deficit_no_payload_logs(tmp_path, capsys):
    pool, documents, raws = pool_data()
    serialized_raw = [
        {**asdict(row), "collected_at": row.collected_at.isoformat()} for row in raws.values()
    ]
    inputs = {
        "pool": [row.to_mapping() for row in pool],
        "raw": serialized_raw,
        "prepared": [row.to_mapping() for row in documents.values()],
        "plan": PLAN,
    }
    for name, data in inputs.items():
        (tmp_path / name).write_text(json.dumps(data))
    output = tmp_path / "candidate"
    args = [
        "annotations",
        "select",
        "--pool",
        str(tmp_path / "pool"),
        "--raw-documents",
        str(tmp_path / "raw"),
        "--prepared-documents",
        str(tmp_path / "prepared"),
        "--plan",
        str(tmp_path / "plan"),
        "--provenance",
        "synthetic",
        "--output",
        str(output),
    ]
    assert main(args) == 0
    first = output.read_bytes()
    assert main(args) == 1 and output.read_bytes() == first
    assert output.stat().st_mode & 0o777 == 0o600
    (tmp_path / "pool").write_text("[]")
    args[-1] = str(tmp_path / "must-not-exist")
    assert main(args) == 1 and not (tmp_path / "must-not-exist").exists()
    captured = capsys.readouterr()
    for hidden in (
        str(tmp_path),
        "Private curator",
        "prepared_text",
        "original_text",
        "rights_evidence",
    ):
        assert hidden not in captured.out + captured.err
