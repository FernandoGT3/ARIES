"""P2-01, FR-001/010, NFR-001–007/009/010; fixtures inteiramente sintéticas."""

import contextlib
import io
import json
import socket
import sqlite3
from dataclasses import asdict, replace
from datetime import datetime, timedelta, timezone
from pathlib import Path
from xml.etree import ElementTree as ET

import pytest

from aries.__main__ import main
from aries.collection import CollectionError, CollectionRequest
from aries.collection.pubmed import PubMedCollector, parse_records, parse_search
from aries.collection.pubmed_http import HttpResponse, PubMedConfig, PubMedHttpClient
from aries.contracts import ContractError, ExecutionRecord, ExecutionStatus, RawDocument
from aries.ingestion import ingest
from aries.persistence.sqlite import SQLiteDocumentRepository
from aries.repository import SaveOutcome

FIXTURES = Path(__file__).parent / "fixtures" / "pubmed"
IDS = ("900000001", "900000002", "900000003")
WHEN = datetime(2026, 9, 28, tzinfo=timezone.utc)
QUERY = "synthetic-query"


def article_response(ids, *, title=None, abstract=None):
    root = ET.fromstring((FIXTURES / "articles.xml").read_bytes())
    result = ET.Element("PubmedArticleSet")
    for article in root:
        if article.findtext("MedlineCitation/PMID") in ids:
            if title is not None and article.findtext("MedlineCitation/PMID") == IDS[0]:
                article.find("MedlineCitation/Article/ArticleTitle").text = title
            if abstract is not None and article.findtext("MedlineCitation/PMID") == IDS[0]:
                article.find("MedlineCitation/Article/Abstract/AbstractText").text = abstract
            result.append(article)
    return ET.tostring(result, encoding="utf-8")


class FakeTransport:
    def __init__(self, *, title=None, abstract=None):
        self.calls = []
        self.title, self.abstract = title, abstract

    def __call__(self, operation, params, timeout):
        self.calls.append((operation, dict(params), timeout))
        if operation == "esearch":
            return HttpResponse(200, (FIXTURES / "search.xml").read_bytes())
        ids = params["id"].split(",")
        return HttpResponse(200, article_response(ids, title=self.title, abstract=self.abstract))


def collector(transport=None, *, when=WHEN):
    fake = transport if transport is not None else FakeTransport()
    client = PubMedHttpClient(
        PubMedConfig(email="contact@example.org"), transport=fake, sleep=lambda seconds: None
    )
    return PubMedCollector(client, now=lambda: when)


def test_search_ids_total_and_translation():
    search = parse_search((FIXTURES / "search.xml").read_bytes(), 3)
    assert search.ids == IDS
    assert search.total == 3
    assert search.query_translation == "synthetic query"


def test_batches_capture_one_search_then_multiple_fetches():
    fake = FakeTransport()
    documents = list(collector(fake).collect(CollectionRequest(QUERY, 3, 2)))
    assert [doc.external_id for doc in documents] == list(IDS)
    assert [call[0] for call in fake.calls] == ["esearch", "efetch", "efetch"]
    assert fake.calls[1][1]["id"] == ",".join(IDS[:2])
    assert fake.calls[2][1]["id"] == IDS[2]
    assert fake.calls[0][1]["term"] == QUERY
    assert all(call[1]["db"] == "pubmed" and call[1]["retmode"] == "xml" for call in fake.calls)


def test_structured_abstract_unicode_labels_and_canonical_mapping():
    document = list(collector().collect(CollectionRequest(QUERY, 3, 3)))[0]
    assert document.source_id == "pubmed"
    assert document.external_id == IDS[0]
    assert document.original_url == f"https://pubmed.ncbi.nlm.nih.gov/{IDS[0]}/"
    assert document.title == "Teste de AMR & Saúde Única"
    assert (
        document.original_text
        == "OBJETIVO: Exemplo sintético — ação & ambiente.\nRESULTADOS: Não houve confirmação de transmissão."
    )
    assert document.published_at_raw == "2026 Sep"
    assert document.collected_at == WHEN
    metadata = json.loads(document.metadata_json)
    assert metadata["content_scope"] == "abstract"
    assert metadata["abstract_sections"][0]["label"] == "OBJETIVO"
    assert metadata["provenance"]["parser_version"] == "pubmed-xml-v1"
    assert metadata["identifiers"][1]["value"] == "10.0000/synthetic"
    assert metadata["journal"] == "Revista Sintética"
    assert metadata["authors"][1]["CollectiveName"] == "Grupo Fictício"
    assert metadata["languages"] == ["por", "eng"]
    assert metadata["mesh_terms"][0]["descriptor"] == "Synthetic term"


def test_absent_abstract_is_not_replaced_by_title_and_dates_keep_precision():
    documents = list(collector().collect(CollectionRequest(QUERY, 3, 3)))
    absent, simple = documents[1:]
    assert absent.original_text is None
    assert absent.content_sha256 is None
    assert json.loads(absent.metadata_json)["content_scope"] == "title_only"
    assert absent.published_at_raw == "2025 Winter-2026 Spring"
    assert absent.language is None
    assert simple.title is None
    assert simple.original_text == "Resumo simples sintético."
    assert simple.published_at_raw == "2024"


def test_missing_all_optional_fields_and_publication_date():
    body = b"<PubmedArticleSet><PubmedArticle><MedlineCitation><PMID>1</PMID><Article/></MedlineCitation></PubmedArticle></PubmedArticleSet>"
    record = parse_records(body, ("1",))[0].to_document(WHEN)
    assert (
        record.original_text is record.title is record.language is record.published_at_raw is None
    )
    assert json.loads(record.metadata_json)["content_scope"] == "metadata_only"


def test_book_record_and_electronic_date_fallback():
    body = b"<PubmedArticleSet><PubmedBookArticle><BookDocument><PMID>1</PMID><ArticleTitle>Book chapter</ArticleTitle><Book><PubDate><Year>2024</Year></PubDate></Book><Abstract><AbstractText>Example</AbstractText></Abstract></BookDocument></PubmedBookArticle></PubmedArticleSet>"
    assert parse_records(body, ("1",))[0].published_at_raw == "2024"
    body = b'<PubmedArticleSet><PubmedArticle><MedlineCitation><PMID>1</PMID><Article><ArticleDate DateType="Electronic"><Year>2024</Year><Month>02</Month></ArticleDate></Article></MedlineCitation></PubmedArticle></PubmedArticleSet>'
    result = parse_records(body, ("1",))[0]
    assert result.published_at_raw == "2024 02"
    assert json.loads(result.metadata_json)["publication_date"]["attributes"] == {
        "DateType": "Electronic"
    }


def test_deterministic_hash_independent_of_generated_candidate_ids():
    first = list(collector().collect(CollectionRequest(QUERY, 3, 3)))[0]
    second = list(collector().collect(CollectionRequest(QUERY, 3, 3)))[0]
    assert first.document_id != second.document_id
    assert first.content_sha256 == second.content_sha256
    assert first.metadata_json == second.metadata_json


@pytest.mark.parametrize(
    "payload,code",
    [
        (b"<broken", "INVALID_XML"),
        (b"\xff", "INVALID_XML"),
        (b"<html/>", "INVALID_RESPONSE"),
        (b"<eSearchResult><ERROR>private detail</ERROR></eSearchResult>", "SOURCE_ERROR"),
        (
            b"<eSearchResult><ErrorList><FieldNotFound>x</FieldNotFound></ErrorList></eSearchResult>",
            "SOURCE_ERROR",
        ),
        (b"<eSearchResult><Count>x</Count></eSearchResult>", "INVALID_SEARCH_RESPONSE"),
        (
            b"<eSearchResult><Count>1</Count><RetStart>0</RetStart><IdList/></eSearchResult>",
            "PARTIAL_SEARCH_RESPONSE",
        ),
        (b'<!DOCTYPE x [<!ENTITY x "expansion">]><eSearchResult/>', "UNSAFE_XML"),
    ],
)
def test_invalid_search_is_failure_not_empty_success(payload, code):
    with pytest.raises(CollectionError) as error:
        parse_search(payload, 3)
    assert error.value.code == code
    assert "private" not in str(error.value)


@pytest.mark.parametrize("ids", [(), (IDS[0],), (IDS[0], IDS[1], "1")])
def test_missing_or_unexpected_records_reject_whole_batch(ids):
    with pytest.raises(CollectionError, match="PARTIAL_FETCH_RESPONSE"):
        parse_records(article_response(IDS), ids)


def test_duplicate_fetch_id_and_invalid_pmid():
    root = ET.fromstring(article_response((IDS[0],)))
    root.append(root[0])
    with pytest.raises(CollectionError, match="PARTIAL_FETCH_RESPONSE"):
        parse_records(ET.tostring(root), (IDS[0],))
    with pytest.raises(CollectionError, match="INVALID_PMID"):
        parse_records(article_response((IDS[0],)).replace(IDS[0].encode(), b"invalid"), (IDS[0],))


def test_zero_results_emits_successful_source_execution(tmp_path):
    calls = []

    def empty(operation, params, timeout):
        calls.append(operation)
        return HttpResponse(
            200,
            b"<eSearchResult><Count>0</Count><RetStart>0</RetStart><IdList/><WarningList><OutputMessage>No items found.</OutputMessage></WarningList></eSearchResult>",
        )

    with SQLiteDocumentRepository(tmp_path / "test.db") as repository:
        result = ingest(collector(empty), CollectionRequest(QUERY), repository)
    assert calls == ["esearch"]
    assert result.execution.status == ExecutionStatus.SUCCEEDED
    assert result.execution.scope == "source"
    assert result.execution.processed_count == result.execution.error_count == 0
    assert result.documents == ()


def test_persist_replay_changed_text_and_metadata_preserve_identity_and_snapshots(tmp_path):
    path = tmp_path / "test.db"
    request = CollectionRequest(QUERY, 3, 1)
    with SQLiteDocumentRepository(path) as repository:
        first = ingest(collector(), request, repository)
        original = repository.get(first.documents[0].document_id)
        repeated = ingest(collector(when=WHEN + timedelta(seconds=1)), request, repository)
        changed = ingest(
            collector(FakeTransport(abstract="Changed evidence"), when=WHEN + timedelta(seconds=2)),
            request,
            repository,
        )
        metadata = ingest(
            collector(
                FakeTransport(abstract="Changed evidence", title="Corrected title"),
                when=WHEN + timedelta(seconds=3),
            ),
            request,
            repository,
        )
        assert first.execution.created_count == 3
        assert repeated.execution.duplicate_count == 3
        assert changed.updated_count == 1
        assert metadata.updated_count == 1
        assert len({r.documents[0].document_id for r in (first, repeated, changed, metadata)}) == 1
        assert original == repository.get(original.document_id, original.document_version)
        assert (
            len(repository.collection_times(original.document_id, original.document_version)) == 2
        )
        assert metadata.documents[0].content_sha256 == changed.documents[0].content_sha256
    with SQLiteDocumentRepository(path) as reopened:
        latest = reopened.get_by_external_identity("pubmed", IDS[0])
        assert latest.document_id == original.document_id
        assert latest.title.startswith("Corrected title")
    with sqlite3.connect(path) as db:
        assert db.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
        assert db.execute("PRAGMA foreign_key_check").fetchall() == []
        assert db.execute("SELECT count(*) FROM documents").fetchone()[0] == 3
        assert db.execute("SELECT count(*) FROM document_versions").fetchone()[0] == 5


def test_partial_run_keeps_previous_batch_and_marks_failure(tmp_path):
    fake = FakeTransport()

    def partial(operation, params, timeout):
        if operation == "efetch" and params["id"] == IDS[1]:
            return HttpResponse(200, b"<PubmedArticleSet/>")
        return fake(operation, params, timeout)

    with SQLiteDocumentRepository(tmp_path / "test.db") as repository:
        result = ingest(collector(partial), CollectionRequest(QUERY, 3, 1), repository)
        assert repository.get_by_external_identity("pubmed", IDS[0]) is not None
        assert repository.get_by_external_identity("pubmed", IDS[1]) is None
    assert result.execution.status == ExecutionStatus.FAILED_TERMINAL
    assert result.execution.error_code == "PARTIAL_FETCH_RESPONSE"
    assert result.execution.processed_count == 1
    assert result.execution.error_count == 1
    assert len(result.documents) == 1


def test_persistence_failure_is_reported_with_document_reference(tmp_path):
    with SQLiteDocumentRepository(tmp_path / "test.db") as repository:
        repository.close()
        result = ingest(collector(), CollectionRequest(QUERY, 3), repository)
    assert result.execution.error_code == "PERSISTENCE_ERROR"
    assert result.execution.status == ExecutionStatus.FAILED_TERMINAL
    assert json.loads(result.execution.metadata_json)["failed_external_id"] == IDS[0]
    assert result.execution.processed_count == 1
    assert result.execution.created_count == 0


def test_execution_v1_invariants_and_v2_source_scope():
    common = dict(
        execution_id="run",
        stage="ingest",
        component_version="1",
        configuration_version="1",
        started_at=WHEN,
        finished_at=WHEN,
        status=ExecutionStatus.SUCCEEDED,
    )
    with pytest.raises(ContractError):
        ExecutionRecord(**common, source_id="pubmed")
    with pytest.raises(ContractError):
        ExecutionRecord(**common, schema_version="2", source_id="pubmed")
    record = ExecutionRecord(
        **common, schema_version="2", scope="source", source_id="pubmed", metadata_json="{}"
    )
    with pytest.raises(ContractError):
        replace(record, document_id="fake", document_version="fake")
    assert record.processed_count is None


@pytest.mark.parametrize(
    "metadata", ["[]", "null", '{"x":NaN}', '{"x":Infinity}', '{"x":1,"x":2}', '{"x":"\\ud800"}']
)
def test_metadata_contract_rejects_invalid_or_ambiguous_json(metadata):
    document = list(collector().collect(CollectionRequest(QUERY, 3)))[0]
    with pytest.raises(ContractError):
        replace(document, metadata_json=metadata)


def test_metadata_roundtrip_and_v1_database_compatibility(tmp_path):
    v1_payload = json.loads((FIXTURES.parent / "raw_document.json").read_text())
    v1 = RawDocument.from_mapping(v1_payload)
    with SQLiteDocumentRepository(tmp_path / "test.db") as repository:
        repository.save(v1)
        # Simula o payload exato do writer P1, anterior ao campo aditivo.
        with sqlite3.connect(tmp_path / "test.db") as db:
            db.execute("UPDATE document_versions SET payload = ?", (json.dumps(v1_payload),))
        assert repository.get(v1.document_id) == v1
        assert repository.save(v1).outcome == SaveOutcome.UNCHANGED
        document = list(collector().collect(CollectionRequest(QUERY, 3)))[0]
        saved = repository.save(document).document
        values = asdict(saved)
        values["collected_at"] = saved.collected_at.isoformat()
        assert RawDocument.from_mapping(values) == saved
        assert repository.get(saved.document_id) == saved


def test_cli_fake_ingestion_and_replay_are_explicit(monkeypatch, tmp_path):
    import aries.pubmed_cli as cli

    fake = FakeTransport()
    monkeypatch.setenv("NCBI_EMAIL", "contact@example.org")
    monkeypatch.setenv("NCBI_API_KEY", "synthetic-key")
    monkeypatch.setattr(
        cli,
        "PubMedHttpClient",
        lambda config, observer: PubMedHttpClient(
            config, transport=fake, observer=observer, sleep=lambda seconds: None
        ),
    )
    command = [
        "ingest",
        "pubmed",
        "--query",
        QUERY,
        "--database",
        str(tmp_path / "test.db"),
        "--max-records",
        "3",
        "--batch-size",
        "2",
    ]
    for count in (0, 3):
        stdout, stderr = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
            assert main(command) == 0
        output = json.loads(stdout.getvalue())
        assert output["duplicate_count"] == count
        assert output["search"]["selected_ids"] == list(IDS)
        assert output["source_id"] == "pubmed"
        assert "synthetic-key" not in stdout.getvalue() + stderr.getvalue()
        assert "contact@example.org" not in stdout.getvalue() + stderr.getvalue()
        assert "original_text" not in output
        events = [json.loads(line) for line in stderr.getvalue().splitlines()]
        assert all(e["execution_id"] == output["execution_id"] for e in events)


def test_cli_missing_contact_does_not_create_database(monkeypatch, tmp_path):
    monkeypatch.delenv("NCBI_EMAIL", raising=False)
    path = tmp_path / "test.db"
    with pytest.raises(SystemExit) as error:
        main(["ingest", "pubmed", "--query", QUERY, "--database", str(path)])
    assert error.value.code == 2
    assert not path.exists()


def test_standard_suite_blocks_accidental_network():
    with pytest.raises(AssertionError, match="Rede proibida"):
        socket.create_connection(("eutils.ncbi.nlm.nih.gov", 443))


def test_immediate_collector_error_is_finalized(tmp_path):
    class FailingCollector:
        source_id = "test"
        component = "test.collector"
        version = "1"

        def collect(self, request):
            raise CollectionError("HTTP_TIMEOUT", retryable=True)

    with SQLiteDocumentRepository(tmp_path / "test.db") as repository:
        result = ingest(FailingCollector(), CollectionRequest(QUERY), repository)
    assert result.execution.status == ExecutionStatus.FAILED_RETRYABLE
    assert result.execution.processed_count == 0
    assert result.execution.error_code == "HTTP_TIMEOUT"


def test_cli_http_failure_and_bad_database_are_sanitized(monkeypatch, tmp_path):
    import aries.pubmed_cli as cli

    monkeypatch.setenv("NCBI_EMAIL", "contact@example.org")
    calls = []

    def transport(*args):
        calls.append(args)
        return HttpResponse(403, b"private error")

    monkeypatch.setattr(
        cli,
        "PubMedHttpClient",
        lambda config, observer: PubMedHttpClient(config, transport=transport, observer=observer),
    )
    for database, code in (
        (tmp_path / "test.db", "HTTP_403"),
        (tmp_path / "missing" / "test.db", "PERSISTENCE_ERROR"),
    ):
        stdout, stderr = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
            assert main(["ingest", "pubmed", "--query", QUERY, "--database", str(database)]) == 1
        output = json.loads(stderr.getvalue().splitlines()[-1])
        assert output["error_code"] == code
        assert output["error_count"] == 1
        assert "private error" not in stderr.getvalue()
        assert str(tmp_path) not in stderr.getvalue()
        assert not stdout.getvalue()
    assert len(calls) == 1
