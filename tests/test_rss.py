"""P2-02: RSS sintético, parsing, contratos e aplicação compartilhada, sem rede."""

import json
import sqlite3
from dataclasses import replace
from datetime import datetime, timedelta, timezone
from pathlib import Path
from xml.etree import ElementTree as ET

import pytest

from aries.__main__ import main
from aries.collection import CollectionError
from aries.collection.http_common import HttpResponse
from aries.collection.rss import FeedRequest, RSSCollector, RSSSource, parse_feed
from aries.collection.rss_http import MAX_RESPONSE_BYTES, RSSHttpClient, RSSHttpConfig
from aries.contracts import ContractError, ExecutionStatus, RawDocument
from aries.ingestion import ingest
from aries.persistence.sqlite import SQLiteDocumentRepository

BODY = (Path(__file__).parent / "fixtures/rss/news.xml").read_bytes()
WHEN = datetime(2026, 9, 29, tzinfo=timezone.utc)
SOURCE = RSSSource("synthetic_news", "https://example.org/feed.xml", "Fonte sintética")
REQUEST = FeedRequest(3)


def edit(change):
    root = ET.fromstring(BODY)
    change(root)
    return ET.tostring(root, encoding="utf-8")


def documents(body=BODY, source=SOURCE, request=REQUEST):
    return list(parse_feed(body, source, request, WHEN))


def collector(body=BODY, source=SOURCE, when=WHEN):
    return RSSCollector(
        source,
        RSSHttpClient(RSSHttpConfig(), transport=lambda url, timeout: HttpResponse(200, body)),
        now=lambda: when,
    )


def test_mapping_unicode_guid_metadata_and_provenance():
    doc = documents()[0]
    assert isinstance(doc, RawDocument) and doc.schema_version == "2"
    assert (doc.source_id, doc.source_name, doc.external_id) == (
        SOURCE.source_id,
        SOURCE.source_name,
        "900000001",
    )
    assert doc.original_url == "https://example.org/news/1"
    assert doc.title == "Teste RSS & Saúde Única"
    assert (
        doc.original_text
        == "OBJETIVO: Exemplo sintético — ação & ambiente.\nRESULTADOS: Não houve confirmação de transmissão."
    )
    assert doc.language == "pt-BR" and doc.collected_at == WHEN
    assert doc.published_at_raw == "Mon, 28 Sep 2026 10:00:00 -0300"
    meta = json.loads(doc.metadata_json)
    assert meta["transport"] == "rss" and meta["content_scope"] == "feed_summary"
    assert meta["identity_method"] == "guid"
    assert meta["provenance"] == {
        "feed_url": SOURCE.feed_url,
        "format": "rss-2.0",
        "parser_version": "rss-xml-v1",
    }
    assert meta["authors"] == ["Equipe fictícia"]
    assert meta["categories"][0] == {"domain": "https://example.org/topics", "value": "Saúde Única"}
    assert meta["publication_date_status"] == "valid"
    assert meta["updated_at_raw"] == "2026-09-28T14:00:00Z"


def test_missing_optionals_url_identity_and_permalink_fallback():
    second, third = documents()[1:]
    assert second.external_id == second.original_url == "https://example.org/news/2"
    assert second.original_text is second.content_sha256 is second.published_at_raw is None
    meta = json.loads(second.metadata_json)
    assert meta["identity_method"] == "item_url"
    assert meta["authors"] == meta["categories"] == []
    assert meta["content_scope"] == "metadata_only" and meta["publication_date_status"] == "missing"
    assert third.title is None
    assert third.external_id == third.original_url == "https://example.org/news/3"
    assert third.original_text == "<p>Descrição <b>sintética</b> & Unicode: ação.</p>"
    assert third.published_at_raw == "data não documentada"
    assert json.loads(third.metadata_json)["publication_date_status"] == "invalid"


def test_empty_feed_success_and_no_fake_document(tmp_path):
    with SQLiteDocumentRepository(tmp_path / "db") as repo:
        result = ingest(collector(b'<rss version="2.0"><channel/></rss>'), REQUEST, repo)
    assert result.execution.status == ExecutionStatus.SUCCEEDED
    assert result.execution.processed_count == result.execution.created_count == 0
    assert result.documents == ()


def test_limit_is_local_and_fetch_only_feed_once():
    calls = []

    def transport(url, timeout):
        calls.append((url, timeout))
        return HttpResponse(200, BODY)

    client = RSSHttpClient(RSSHttpConfig(timeout=2.5), transport=transport)
    assert len(list(RSSCollector(SOURCE, client).collect(FeedRequest(1)))) == 1
    assert calls == [(SOURCE.feed_url, 2.5)]


@pytest.mark.parametrize(
    "payload,code",
    [
        (b"<broken", "INVALID_XML"),
        (b"\xff", "INVALID_XML"),
        (b'<rss version="2.0"/>', "INVALID_FEED"),
        (b'<rss version="2.0"><channel/><channel/></rss>', "INVALID_FEED"),
        (b'<rss version="0.91"><channel/></rss>', "UNSUPPORTED_FEED_FORMAT"),
        (b'<feed xmlns="http://www.w3.org/2005/Atom"/>', "UNSUPPORTED_FEED_FORMAT"),
        (b"<html/>", "UNSUPPORTED_FEED_FORMAT"),
        (b'<!DOCTYPE rss SYSTEM "file:///etc/passwd"><rss/>', "UNSAFE_XML"),
        (b'<!DOCTYPE rss [<!ENTITY x "expand">]><rss>&x;</rss>', "UNSAFE_XML"),
        ("<rss/>".encode("utf-16"), "INVALID_XML"),
        (b'<?xml version="1.0" encoding="ISO-8859-1"?><rss/>', "UNSUPPORTED_XML_ENCODING"),
        (b"x" * (MAX_RESPONSE_BYTES + 1), "RESPONSE_TOO_LARGE"),
        (
            b'<rss version="2.0"><channel>' + b"<a>" * 65 + b"</a>" * 65 + b"</channel></rss>",
            "XML_LIMIT_EXCEEDED",
        ),
        (
            b'<rss version="2.0"><channel>' + b"<a/>" * 20000 + b"</channel></rss>",
            "XML_LIMIT_EXCEEDED",
        ),
    ],
)
def test_bad_payload_fails_explicitly(payload, code):
    with pytest.raises(CollectionError, match=code):
        documents(payload)


@pytest.mark.parametrize(
    "content,code",
    [
        ("<title>Não é identidade</title>", "MISSING_ITEM_IDENTITY"),
        ('<guid isPermaLink="false">opaque</guid>', "MISSING_ITEM_URL"),
        ("<guid>opaque</guid><link>https://example.org/1</link>", "INVALID_GUID"),
        ("<link>file:///private</link>", "INVALID_ITEM_URL"),
        ("<link>https://user:secret@example.org/1</link>", "INVALID_ITEM_URL"),
        ('<guid isPermaLink="maybe">opaque</guid>', "INVALID_GUID"),
        ("<link>https://example.org/1</link><title>A</title><title>B</title>", "INVALID_RSS_FIELD"),
        (
            "<link>https://example.org/1</link><description><b>markup</b></description>",
            "INVALID_RSS_FIELD",
        ),
    ],
)
def test_item_failure_has_no_silent_fallback(content, code):
    with pytest.raises(CollectionError, match=code):
        documents(f'<rss version="2.0"><channel><item>{content}</item></channel></rss>'.encode())


def test_duplicate_guid_is_ambiguous_not_overwritten():
    body = edit(lambda root: root.find("channel").append(root.find("channel/item")))
    with pytest.raises(CollectionError, match="DUPLICATE_ITEM_IDENTITY"):
        documents(body, request=FeedRequest(4))


def test_no_language_inference_and_partial_date_not_completed():
    def change(root):
        channel = root.find("channel")
        channel.remove(channel.find("language"))
        channel.find("item/pubDate").text = "2026"

    doc = documents(edit(change))[0]
    assert doc.language is None and doc.published_at_raw == "2026"
    assert json.loads(doc.metadata_json)["publication_date_status"] == "invalid"


def test_explicit_item_language_overrides_feed_language():
    def change(root):
        ET.SubElement(
            root.find("channel/item"), "{http://purl.org/dc/elements/1.1/}language"
        ).text = "en"

    doc = documents(edit(change))[0]
    assert doc.language == "en"
    assert json.loads(doc.metadata_json)["feed_language"] == "pt-BR"


def test_partial_failure_keeps_first_saved_item_and_execution(tmp_path):
    def change(root):
        node = root.findall("channel/item")[1]
        node.remove(node.find("link"))

    with SQLiteDocumentRepository(tmp_path / "db") as repo:
        result = ingest(collector(edit(change)), REQUEST, repo)
        assert repo.get_by_external_identity(SOURCE.source_id, "900000001") is not None
    assert result.execution.status == ExecutionStatus.FAILED_TERMINAL
    assert result.execution.processed_count == result.execution.created_count == 1
    assert result.execution.error_count == 1
    assert result.execution.error_code == "MISSING_ITEM_IDENTITY"
    assert json.loads(result.execution.metadata_json) == {
        "max_records": 3,
        "failed_external_id": None,
    }


def test_rss_replay_text_and_metadata_versions_preserve_history(tmp_path):
    path = tmp_path / "db"
    bodies = [
        BODY,
        BODY,
        edit(lambda r: setattr(r.find("channel/item/description"), "text", "Texto alterado")),
        edit(lambda r: setattr(r.find("channel/item/title"), "text", "Título corrigido")),
    ]
    with SQLiteDocumentRepository(path) as repo:
        results = [
            ingest(collector(body, when=WHEN + timedelta(seconds=i)), REQUEST, repo)
            for i, body in enumerate(bodies)
        ]
        first = results[0].documents[0]
        assert results[0].execution.created_count == 3
        assert results[1].execution.duplicate_count == 3
        assert results[2].updated_count == results[3].updated_count == 1
        assert len({r.documents[0].document_id for r in results}) == 1
        assert len(repo.collection_times(first.document_id, first.document_version)) == 2
        assert (
            repo.get(first.document_id, first.document_version).original_text
            == documents()[0].original_text
        )
        assert repo.get(first.document_id).title == "Título corrigido"
    with sqlite3.connect(path) as db:
        assert db.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
        assert not db.execute("PRAGMA foreign_key_check").fetchall()
        assert db.execute("SELECT count(*) FROM document_versions").fetchone()[0] == 5


def test_volatile_feed_build_date_does_not_change_document_evidence():
    body = edit(lambda r: setattr(r.find("channel/lastBuildDate"), "text", "new build"))
    assert documents()[0].metadata_json == documents(body)[0].metadata_json


@pytest.mark.parametrize("source_id", ["rss", "pubmed", "", "two words", "../path"])
def test_source_id_requires_own_stable_identity(source_id):
    with pytest.raises(ContractError):
        replace(SOURCE, source_id=source_id)


@pytest.mark.parametrize("limit", [0, 1001, True, 1.5])
def test_feed_request_bounds(limit):
    with pytest.raises(ContractError):
        FeedRequest(limit)


def test_cli_rss_and_replay_with_fake_transport(monkeypatch, tmp_path, capsys):
    import aries.rss_cli as cli

    calls = []

    def transport(url, timeout):
        calls.append(url)
        return HttpResponse(200, BODY)

    monkeypatch.setattr(
        cli,
        "RSSHttpClient",
        lambda config, observer: RSSHttpClient(config, transport=transport, observer=observer),
    )
    command = [
        "ingest",
        "rss",
        "--source-id",
        SOURCE.source_id,
        "--feed-url",
        SOURCE.feed_url,
        "--database",
        str(tmp_path / "db"),
        "--max-records",
        "3",
    ]
    for duplicates in (0, 3):
        assert main(command) == 0
        output = capsys.readouterr()
        result = json.loads(output.out)
        assert result["duplicate_count"] == duplicates
        assert result["source_id"] == SOURCE.source_id
        assert result["created_count"] == 3 - duplicates
        events = [json.loads(line) for line in output.err.splitlines()]
        assert all(e["execution_id"] == result["execution_id"] for e in events)
        assert "original_text" not in result and "query" not in json.loads(result["metadata_json"])
        assert str(tmp_path) not in output.out + output.err
    assert calls == [SOURCE.feed_url] * 2


def test_cli_invalid_configuration_before_database(tmp_path):
    path = tmp_path / "db"
    with pytest.raises(SystemExit) as error:
        main(
            [
                "ingest",
                "rss",
                "--source-id",
                "rss",
                "--feed-url",
                SOURCE.feed_url,
                "--database",
                str(path),
            ]
        )
    assert error.value.code == 2 and not path.exists()


def test_cli_rss_http_and_database_errors(monkeypatch, tmp_path, capsys):
    import aries.rss_cli as cli

    monkeypatch.setattr(
        cli,
        "RSSHttpClient",
        lambda config, observer: RSSHttpClient(
            config, transport=lambda *args: HttpResponse(403, b"private"), observer=observer
        ),
    )
    for path, code in [
        (tmp_path / "db", "HTTP_403"),
        (tmp_path / "missing/db", "PERSISTENCE_ERROR"),
    ]:
        assert (
            main(
                [
                    "ingest",
                    "rss",
                    "--source-id",
                    SOURCE.source_id,
                    "--feed-url",
                    SOURCE.feed_url,
                    "--database",
                    str(path),
                ]
            )
            == 1
        )
        output = capsys.readouterr()
        assert not output.out
        assert json.loads(output.err.splitlines()[-1])["error_code"] == code
        assert "private" not in output.err


def test_metadata_only_change_creates_snapshot_with_same_hash(tmp_path):
    body = edit(lambda root: setattr(root.find("channel/item/title"), "text", "Título novo"))
    with SQLiteDocumentRepository(tmp_path / "db") as repo:
        first = ingest(collector(), REQUEST, repo)
        updated = ingest(collector(body, when=WHEN + timedelta(seconds=1)), REQUEST, repo)
        assert updated.updated_count == 1
        before, after = first.documents[0], updated.documents[0]
        assert before.content_sha256 == after.content_sha256
        assert before.document_id == after.document_id
        assert before.document_version != after.document_version
        assert repo.get(before.document_id, before.document_version).title == documents()[0].title


def test_retryable_http_failure_finalizes_execution_with_zero_documents(tmp_path):
    client = RSSHttpClient(
        RSSHttpConfig(max_attempts=1), transport=lambda *args: HttpResponse(503, b"")
    )
    with SQLiteDocumentRepository(tmp_path / "db") as repo:
        result = ingest(RSSCollector(SOURCE, client), REQUEST, repo)
    assert result.execution.status == ExecutionStatus.FAILED_RETRYABLE
    assert result.execution.error_count == 1
    assert result.execution.processed_count == result.execution.created_count == 0
    assert result.documents == ()


def test_xml_encoding_declaration_with_spaces_is_checked():
    with pytest.raises(CollectionError, match="UNSUPPORTED_XML_ENCODING"):
        documents(
            b"<?xml version='1.0' encoding = 'ISO-8859-1'?><rss version='2.0'><channel/></rss>"
        )


def test_standard_suite_blocks_rss_dns():
    import socket

    with pytest.raises(AssertionError, match="Rede proibida"):
        socket.getaddrinfo("example.org", 443)
