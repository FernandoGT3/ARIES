"""S16 SYNTHETIC / ENGINEERING ONLY; sem coleta, participantes ou labels científicos."""

import copy
import json
from dataclasses import replace
from datetime import date
from pathlib import Path
from xml.etree import ElementTree as ET

import pytest
from test_annotation import NOW, annotation
from test_pubmed import IDS, article_response
from test_scientific_calibration import PLAN as SAMPLING
from test_scientific_calibration import pool_data, select

from aries.__main__ import main
from aries.annotation.replacement import replace_candidates
from aries.annotation.selection import (
    candidate_from_snapshot,
    publication_interval,
    selection_metadata,
)
from aries.collection.pubmed import parse_records
from aries.collection.pubmed_http import HttpResponse, PubMedConfig, PubMedHttpClient
from aries.collection.rss_http import RSSHttpClient, RSSHttpConfig
from aries.contracts import ContractError
from aries.historical_acquisition import acquire, acquisition_plan, query_for, windows
from aries.historical_pool import (
    ContentPermission,
    HistoricalCandidatePool,
    coverage,
    govern,
    observed_fingerprint,
)
from aries.persistence.prepared_sqlite import SQLitePreparedDocumentRepository
from aries.persistence.sqlite import SQLiteDocumentRepository
from aries.preprocessing import Preprocessor
from aries.preprocessing.contracts import fingerprint

ROOT = Path(__file__).parents[1]
PLAN = json.loads((ROOT / "config/historical-acquisition-v1.json").read_text())
EMPTY_RSS = b'<rss version="2.0"><channel><title>SYNTHETIC ONLY</title></channel></rss>'


def fetch(ids):
    root = ET.fromstring(article_response(ids))
    for article in root.findall("PubmedArticle/MedlineCitation/Article"):
        for language in article.findall("Language"):
            article.remove(language)
        ET.SubElement(article, "Language").text = "eng"
        pubdate = article.find("Journal/JournalIssue/PubDate")
        for child in list(pubdate):
            pubdate.remove(child)
        ET.SubElement(pubdate, "Year").text = "2025"
        ET.SubElement(pubdate, "Month").text = "01"
    return ET.tostring(root)


class FakeSource:
    def __init__(self, ids=IDS, failure=None):
        self.ids, self.failure, self.calls = ids, failure, []

    def __call__(self, operation, params, timeout):
        self.calls.append((operation, params))
        if self.failure and (self.failure == "always" or len(self.calls) == 1):
            return HttpResponse(403 if self.failure == "always" else 503, b"")
        if operation == "esearch":
            ids = "".join(f"<Id>{key}</Id>" for key in self.ids)
            return HttpResponse(
                200,
                f"<eSearchResult><Count>{len(self.ids)}</Count><RetStart>0</RetStart><IdList>{ids}</IdList><QueryTranslation>SYNTHETIC ONLY</QueryTranslation></eSearchResult>".encode(),
            )
        return HttpResponse(200, fetch(params["id"].split(",")))


def clients(source=None, rss_payload=EMPTY_RSS):
    source = source or FakeSource()
    return PubMedHttpClient(
        PubMedConfig(email="private-contact@example.org"), transport=source, sleep=lambda _: None
    ), RSSHttpClient(
        RSSHttpConfig(), transport=lambda *_: HttpResponse(200, rss_payload), sleep=lambda _: None
    )


def permission(raw, **changes):
    data = dict(
        source_id=raw.source_id,
        external_id=raw.external_id,
        observed_sha256=observed_fingerprint(raw),
        internal_storage=True,
        internal_display=True,
        annotation_display=True,
        redistribution=False,
        license_id="synthetic-engineering-only",
        terms_reference="https://example.org/fixture",
        evidence="SYNTHETIC PERMISSION ONLY",
        checked_at=NOW,
        notes="PRIVATE_RIGHTS_NOTE",
        attribution=None,
    )
    data.update(changes)
    return ContentPermission(**data)


def acquire_test(tmp_path, *, source=None, permissions=(), plan=PLAN, payload=EMPTY_RSS):
    pubmed, rss = clients(source, payload)
    with (
        SQLiteDocumentRepository(tmp_path / "raw.sqlite3") as raw,
        SQLitePreparedDocumentRepository(tmp_path / "prepared.sqlite3") as prepared,
    ):
        result = acquire(
            plan,
            SAMPLING,
            pubmed,
            rss,
            raw,
            prepared,
            permissions=permissions,
            pool_version="synthetic-history-v1",
            provenance="synthetic",
            software_commit="a" * 40,
            software_tree_sha256="b" * 64,
            now=lambda: NOW,
        )
    assert pubmed.observer is None and rss.observer is None
    return result


def test_plan_audit_queries_windows_no_geography_and_no_labels():
    plan = acquisition_plan(PLAN)
    assert len(windows(plan)) == 20
    assert windows(plan)[0] == ("2025-01-01", "2025-01-31")
    assert windows(plan)[-1] == ("2026-08-01", "2026-08-31")
    random = query_for(plan, "random_source", *windows(plan)[0])
    assert random == "english[Language] AND 2025/01/01:2025/01/31[Date - Publication]"
    assert "blaKPC" in query_for(plan, "amr_enriched", *windows(plan)[0])
    assert "NOT" not in query_for(plan, "hard_negative", *windows(plan)[0])
    assert PLAN["pubmed"]["request_budget"] <= 100


@pytest.mark.parametrize(
    "path,value",
    [
        ("strategy_version", "v999"),
        ("language", "pt"),
        ("publication_start", "2024-01-01"),
        ("seed", ""),
    ],
)
def test_invalid_plan_contract(path, value):
    plan = {**PLAN, path: value}
    with pytest.raises(ContractError):
        acquisition_plan(plan)


@pytest.mark.parametrize(
    "field,value",
    [
        ("frame_limit", True),
        ("records_per_cell", 0),
        ("fetch_batch_size", 101),
        ("request_budget", 101),
        ("sort", "relevance"),
    ],
)
def test_limits_and_sort_are_explicit(field, value):
    plan = copy.deepcopy(PLAN)
    plan["pubmed"][field] = value
    with pytest.raises(ContractError):
        acquisition_plan(plan)


@pytest.mark.parametrize(
    "literal,expected",
    [
        ("2025 01", (date(2025, 1, 1), date(2025, 1, 31))),
        ("2026 08 31", (date(2026, 8, 31), date(2026, 8, 31))),
        ("2026 13", None),
        ("2026 02 30", None),
    ],
)
def test_numeric_pubmed_dates_same_conservative_precision(literal, expected):
    assert publication_interval(literal) == expected


def test_acquisition_receipts_projection_coverage_replay_and_roundtrip(tmp_path):
    result = acquire_test(tmp_path)
    receipt = result.acquisition
    assert receipt["technical_errors"] == 0 and receipt["pubmed_http_requests"] == 81
    assert len(receipt["executions"]) == 82  # 80 frames, um fetch e um RSS.
    assert receipt["duplicate_acquisition_hits"] == 237
    assert receipt["observed_id_occurrences"] == 240
    report = coverage(result.pool, result.raws, result.prepared, receipt)
    assert report["acquired_unique"] == 3 and report["eligible"] == 0
    assert report["by_source"] == {"pubmed": 3}
    assert report["by_publication_period"] == {"2025-01": 3}
    assert report["reference_only"] == 3 and report["stored_text_available"] == 0
    assert report["exclusion_reasons"] == {
        "INTERNAL_STORAGE_UNCONFIRMED": 3,
        "ANNOTATION_DISPLAY_UNCONFIRMED": 3,
    }
    for raw in result.raws.values():
        assert raw.original_text is None and raw.title is None
        metadata = json.loads(raw.metadata_json)
        assert metadata["content_scope"] == "reference_only"
        assert "abstract_sections" not in metadata and "authors" not in metadata
    serialized = json.dumps(result.pool.to_mapping())
    assert (
        "prediction" not in serialized
        and '"label"' not in serialized
        and '"split"' not in serialized
    )
    assert "private-contact" not in json.dumps(receipt)
    assert HistoricalCandidatePool.from_mapping(json.loads(serialized)) == result.pool
    again = acquire_test(tmp_path)
    assert set(again.raws) == set(result.raws) and again.prepared == result.prepared
    assert [entry.candidate for entry in again.pool.entries] == [
        entry.candidate for entry in result.pool.entries
    ]
    assert again.pool.pool_sha256 != result.pool.pool_sha256  # IDs das novas execuções auditáveis.
    selected, diagnostic = select(
        [row.candidate for row in result.pool.entries], result.prepared, result.raws
    )
    assert selected is None and diagnostic["status"] == "NOT_CREATED"


def test_storage_annotation_display_and_redistribution_are_independent(tmp_path):
    originals = [row.to_document(NOW) for row in parse_records(fetch(IDS), IDS)]
    grants = tuple(
        permission(raw, annotation_display=index != 1) for index, raw in enumerate(originals)
    )
    result = acquire_test(tmp_path, permissions=grants)
    report = coverage(result.pool, result.raws, result.prepared, result.acquisition)
    assert report["eligible"] == 2 and report["reference_only"] == 0
    assert report["annotation_rights_confirmed"] == 2
    from aries.annotation.contracts import CandidateManifest
    from aries.annotation.workflow import export_package

    manifest = CandidateManifest(
        corpus_id="engineering",
        corpus_version="v1",
        provenance="synthetic",
        examples=tuple(row.candidate for row in result.pool.entries),
    )
    package = export_package(
        manifest, result.prepared, annotator_id="reviewer-A", annotation_round=1
    )
    assert all(row["display_mode"] == "reference_only" for row in package["items"])
    assert "PRIVATE_RIGHTS_NOTE" not in json.dumps(package)
    assert (
        ContentPermission.from_mapping(json.loads(json.dumps(grants[0].to_mapping()))) == grants[0]
    )
    with pytest.raises(ContractError):
        govern(originals[0], replace(grants[0], observed_sha256="0" * 64))
    with pytest.raises(ContractError):
        replace(grants[0], annotation_display="true")
    with pytest.raises(ContractError):
        replace(grants[0], checked_at=None)


def test_partial_failed_batch_preserves_earlier_records(tmp_path):
    source = FakeSource()
    plan = copy.deepcopy(PLAN)
    plan["pubmed"]["fetch_batch_size"] = 1

    def transport(op, params, timeout):
        if op == "efetch" and params["id"] == IDS[1]:
            return HttpResponse(200, b"corrupt xml")
        return source(op, params, timeout)

    result = acquire_test(tmp_path, source=transport, plan=plan)
    assert result.acquisition["status"] == "PARTIAL"
    assert result.acquisition["technical_errors"] == 1
    assert len(result.pool.entries) == 2
    assert {entry.candidate.prepared.source_document_id for entry in result.pool.entries} == {
        raw.document_id for raw in result.raws.values()
    }


def test_retry_budget_zero_results_and_blocked_source_do_not_hide_failure(tmp_path):
    retry = acquire_test(tmp_path, source=FakeSource(failure="once"))
    assert retry.acquisition["pubmed_http_requests"] == 82
    assert [row["attempt"] for row in retry.acquisition["executions"][0]["attempts"]] == [1, 2]
    zero = acquire_test(tmp_path, source=FakeSource(ids=()))
    assert not zero.pool.entries and zero.acquisition["technical_errors"] == 0
    assert coverage(zero.pool, zero.raws, zero.prepared, zero.acquisition)["acquired_unique"] == 0
    blocked = acquire_test(tmp_path, source=FakeSource(failure="always"))
    assert blocked.acquisition["pubmed_http_requests"] == 1
    assert blocked.acquisition["technical_errors"] == 1
    assert blocked.acquisition["executions"][0]["error_code"] == "HTTP_403"
    small = copy.deepcopy(PLAN)
    small["pubmed"]["request_budget"] = 1
    limited = acquire_test(tmp_path, plan=small)
    assert limited.acquisition["pubmed_http_requests"] == 1
    assert limited.acquisition["status"] == "PARTIAL"


def test_pool_tampering_or_extra_prediction_is_rejected(tmp_path):
    result = acquire_test(tmp_path)
    mapping = json.loads(json.dumps(result.pool.to_mapping()))
    mapping["entries"][0]["exclusion_reasons"] = []
    with pytest.raises(ContractError, match="fingerprint"):
        HistoricalCandidatePool.from_mapping(mapping)
    modified = replace(
        result.pool,
        entries=(replace(result.pool.entries[0], exclusion_reasons=()), *result.pool.entries[1:]),
    )
    with pytest.raises(ContractError, match="elegibilidade"):
        modified.validate(result.raws, result.prepared, result.acquisition)
    invalid = {**result.pool.to_mapping(), "prediction": "relevant"}
    with pytest.raises(ContractError):
        HistoricalCandidatePool.from_mapping(invalid)
    with pytest.raises(ContractError):
        result.pool.validate({}, result.prepared, result.acquisition)
    with pytest.raises(ContractError):
        result.pool.validate(result.raws, result.prepared, {})


def test_cli_private_artifacts_inspection_sampling_failure_and_corruption(
    tmp_path, monkeypatch, capsys
):
    pubmed, rss = clients()
    monkeypatch.setattr("aries.historical_cli.PubMedHttpClient", lambda config: pubmed)
    monkeypatch.setattr("aries.historical_cli.RSSHttpClient", lambda config: rss)
    monkeypatch.setenv("NCBI_EMAIL", "private-contact@example.org")
    directory = tmp_path / "run"
    args = [
        "historical",
        "acquire",
        "--strategy",
        str(ROOT / "config/historical-acquisition-v1.json"),
        "--sampling-plan",
        str(ROOT / "config/calibration-selection-v1.json"),
        "--database",
        str(tmp_path / "raw.sqlite3"),
        "--prepared-database",
        str(tmp_path / "prepared.sqlite3"),
        "--output-directory",
        str(directory),
        "--pool-version",
        "synthetic-v1",
        "--provenance",
        "synthetic",
        "--allow-network",
    ]
    assert main(args) == 0
    before = (directory / "pool.json").read_bytes()
    assert main(args) == 1 and (directory / "pool.json").read_bytes() == before
    assert main(["historical", "inspect", "--directory", str(directory)]) == 0
    assert directory.stat().st_mode & 0o777 == 0o700
    assert (directory / "pool.json").stat().st_mode & 0o777 == 0o600
    selection = tmp_path / "selection"
    assert (
        main(
            [
                "historical",
                "select",
                "--directory",
                str(directory),
                "--plan",
                str(ROOT / "config/calibration-selection-v1.json"),
                "--output-directory",
                str(selection),
            ]
        )
        == 1
    )
    assert (selection / "selection.json").exists() and not (selection / "reviewer-A.json").exists()
    (directory / "pool.json").write_text("{}")
    assert main(["historical", "inspect", "--directory", str(directory)]) == 1
    captured = capsys.readouterr()
    for forbidden in (
        str(tmp_path),
        "private-contact",
        "PRIVATE_RIGHTS_NOTE",
        "abstract_sections",
        "prepared_text",
    ):
        assert forbidden not in captured.out + captured.err


def replacement_data():
    pool, documents, raws = pool_data()
    manifest, _ = select(pool, documents, raws)
    first = manifest.examples[0]
    raw = raws[(first.prepared.source_document_id, first.prepared.source_document_version)]
    replacement_raw = replace(
        raw,
        document_id="replacement-fixture",
        external_id="replacement-external",
        original_text="SYNTHETIC / ENGINEERING ONLY replacement text",
    )
    prepared = Preprocessor().prepare(replacement_raw, created_at=NOW)
    from test_scientific_calibration import rights

    from aries.classification.contracts import PreparedReference

    extra = candidate_from_snapshot(
        replacement_raw,
        prepared,
        rights(PreparedReference.of(prepared)),
        sampling_stratum=selection_metadata(first)["sampling_stratum"],
        selection_reason="ENGINEERING ONLY",
        attribution="SYNTHETIC",
    )
    documents[prepared.prepared_id] = prepared
    raws[(replacement_raw.document_id, replacement_raw.document_version)] = replacement_raw
    return manifest, [*pool, extra], documents, raws


def test_replacement_same_cell_preserves_others_order_and_history():
    manifest, pool, documents, raws = replacement_data()
    first = manifest.examples[0]
    options = dict(
        exclusions={first.example_id: "INSUFFICIENT_RIGHTS"},
        annotations=(),
        created_at=NOW,
        corpus_version="replacement-engineering-v2",
    )
    changed, receipt = replace_candidates(manifest, pool, documents, raws, SAMPLING, **options)
    reverse, same_receipt = replace_candidates(
        manifest, pool[::-1], documents, raws, SAMPLING, **options
    )
    assert changed == reverse and receipt == same_receipt
    assert changed.examples[1:] == manifest.examples[1:]
    assert changed.examples[0].source_id == first.source_id
    assert (
        selection_metadata(changed.examples[0])["sampling_stratum"]
        == selection_metadata(first)["sampling_stratum"]
    )
    assert receipt["changes"][0]["original_candidate"] == first.example_id
    assert receipt["changes"][0]["replacement_candidate"] != first.example_id
    assert changed.manifest_sha256 != manifest.manifest_sha256
    assert receipt["selection_plan_sha256"] == fingerprint(SAMPLING)


def test_replacement_cannot_follow_label_or_human_use_and_cannot_relax_quota():
    manifest, pool, documents, raws = replacement_data()
    first = manifest.examples[0]
    options = dict(
        exclusions={first.example_id: "CORRUPT_ARTIFACT"},
        annotations=(),
        created_at=NOW,
        corpus_version="replacement-v2",
    )
    missing, receipt = replace_candidates(manifest, pool[:-1], documents, raws, SAMPLING, **options)
    assert missing is None and receipt["status"] == "NOT_CREATED"
    with pytest.raises(ContractError):
        replace_candidates(
            manifest,
            pool,
            documents,
            raws,
            SAMPLING,
            **{**options, "exclusions": {first.example_id: "irrelevant"}},
        )
    # Discriminator simulado em memória: nenhuma resposta humana real é criada/exportada.
    human = replace(annotation(manifest, first), provenance="human", status="draft")
    with pytest.raises(ContractError, match="uso humano"):
        replace_candidates(
            manifest, pool, documents, raws, SAMPLING, **{**options, "annotations": (human,)}
        )
    # Reposição do mesmo grupo de um remanescente não é elegível.
    pool[-1] = replace(pool[-1], group_id="known-family")
    other = manifest.examples[1]
    pool = [
        replace(row, group_id="known-family") if row.prepared == other.prepared else row
        for row in pool
    ]
    assert replace_candidates(manifest, pool, documents, raws, SAMPLING, **options)[0] is None


def test_historical_cli_selects_sixty_synthetic_candidates_with_blind_packages(
    tmp_path, monkeypatch, capsys
):
    from aries.historical_pool import PoolEntry, make_candidate
    from aries.preprocessing.contracts import raw_fingerprint

    candidates, documents, raws = pool_data()
    receipt = {
        "schema_version": "historical-acquisition-receipt-v1",
        "executions": [{"execution_id": "synthetic-run"}],
    }
    entries = []
    for candidate in candidates:
        ref = candidate.prepared
        raw = raws[(ref.source_document_id, ref.source_document_version)]
        grant = permission(raw, redistribution=True, attribution="SYNTHETIC ONLY")
        stratum = selection_metadata(candidate)["sampling_stratum"]
        entries.append(
            PoolEntry(
                candidate=make_candidate(
                    raw,
                    documents[ref.prepared_id],
                    observed_sha256=observed_fingerprint(raw),
                    permission=grant,
                    stratum=stratum,
                ),
                observed_sha256=observed_fingerprint(raw),
                raw_sha256=raw_fingerprint(raw),
                source_text_available=True,
                origins=(
                    {
                        "execution_id": "synthetic-run",
                        "sampling_stratum": stratum,
                        "partition": "2026-08",
                    },
                ),
                permission=grant,
                exclusion_reasons=(),
            )
        )
    pool = HistoricalCandidatePool(
        pool_version="synthetic-selection-test",
        provenance="synthetic",
        created_at=NOW,
        strategy_sha256=fingerprint(PLAN),
        software_commit=None,
        software_tree_sha256="a" * 64,
        acquisition_sha256=fingerprint(receipt),
        entries=tuple(entries),
    )
    pool.validate(raws, documents, receipt)
    monkeypatch.setattr(
        "aries.historical_cli.load_pool", lambda _: (pool, raws, documents, receipt)
    )
    output = tmp_path / "selection"
    assert (
        main(
            [
                "historical",
                "select",
                "--directory",
                str(tmp_path),
                "--plan",
                str(ROOT / "config/calibration-selection-v1.json"),
                "--output-directory",
                str(output),
            ]
        )
        == 0
    )
    a, b = [json.loads((output / f"reviewer-{who}.json").read_text()) for who in ("A", "B")]
    assert a["items"] == b["items"] and len(a["items"]) == 60
    package = json.dumps(a)
    for hidden in ("sampling_stratum", "PRIVATE_RIGHTS_NOTE", "prediction", "selection_reason"):
        assert hidden not in package
    selected = json.loads((output / "candidate-manifest.json").read_text())
    assert selected["provenance"] == "synthetic"
    assert json.loads((output / "selection.json").read_text())["effective_count"] == 60
    assert (output / "reviewer-A.json").stat().st_mode & 0o777 == 0o600
    assert "PRIVATE_RIGHTS_NOTE" not in capsys.readouterr().out
