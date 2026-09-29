"""Critério central de P2-02: collectors reais → mesma aplicação/instância/schema.

A fixture RSS reutiliza deliberadamente PMID e texto sintéticos de PubMed para
provar ausência de fusão por ID externo ou fingerprint entre origens diferentes.
"""

import json
import sqlite3
from datetime import timedelta

from test_pubmed import QUERY
from test_pubmed import collector as pubmed_collector
from test_rss import BODY, REQUEST, SOURCE, WHEN, edit
from test_rss import collector as rss_collector

from aries.collection import CollectionRequest
from aries.contracts import ExecutionStatus
from aries.ingestion import ingest
from aries.persistence.sqlite import SQLiteDocumentRepository
from aries.repository import DocumentRepository


def test_pubmed_and_rss_same_application_repository_database_and_history(tmp_path):
    path = tmp_path / "multisource.sqlite3"
    with SQLiteDocumentRepository(path) as adapter:
        repository: DocumentRepository = adapter
        pubmed_request = CollectionRequest(QUERY, 3, 2)
        pm_first = ingest(pubmed_collector(when=WHEN), pubmed_request, repository)
        rss_first = ingest(rss_collector(), REQUEST, repository)
        assert pm_first.execution.created_count == rss_first.execution.created_count == 3
        pubmed = repository.get_by_external_identity("pubmed", "900000001")
        rss = repository.get_by_external_identity(SOURCE.source_id, "900000001")
        assert pubmed.document_id != rss.document_id
        assert pubmed.content_sha256 == rss.content_sha256
        assert json.loads(pubmed.metadata_json)["provenance"]["format"] == "pubmed-xml"
        assert json.loads(rss.metadata_json)["provenance"]["format"] == "rss-2.0"
        later = WHEN + timedelta(seconds=1)
        pm_replay = ingest(pubmed_collector(when=later), pubmed_request, repository)
        rss_replay = ingest(rss_collector(when=later), REQUEST, repository)
        for initial, replay in ((pm_first, pm_replay), (rss_first, rss_replay)):
            assert replay.execution.status == ExecutionStatus.SUCCEEDED
            assert replay.execution.created_count == replay.updated_count == 0
            assert replay.execution.duplicate_count == 3
            assert [(r.document_id, r.document_version) for r in initial.documents] == [
                (r.document_id, r.document_version) for r in replay.documents
            ]
        for doc in (pubmed, rss):
            assert repository.collection_times(doc.document_id, doc.document_version) == (
                WHEN,
                later,
            )
        changed_body = edit(
            lambda root: setattr(root.find("channel/item/description"), "text", "Revisão sintética")
        )
        changed = ingest(
            rss_collector(changed_body, when=later + timedelta(seconds=1)), REQUEST, repository
        )
        assert changed.updated_count == 1 and changed.execution.created_count == 0
        assert changed.documents[0].document_id == rss.document_id
        assert changed.documents[0].document_version != rss.document_version
        assert repository.get(rss.document_id, rss.document_version) == rss
        assert repository.get(pubmed.document_id) == pubmed
    with SQLiteDocumentRepository(path) as reopened:
        assert reopened.get(rss.document_id).original_text == "Revisão sintética"
        assert reopened.get(pubmed.document_id) == pubmed
    with sqlite3.connect(path) as db:
        assert db.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
        assert db.execute("PRAGMA foreign_key_check").fetchall() == []
        assert db.execute("PRAGMA user_version").fetchone()[0] == 1
        assert set(db.execute("SELECT source_id, count(*) FROM documents GROUP BY source_id")) == {
            ("pubmed", 3),
            (SOURCE.source_id, 3),
        }
        assert db.execute("SELECT count(*) FROM document_versions").fetchone()[0] == 7
        assert db.execute("SELECT count(*) FROM document_collections").fetchone()[0] == 15


def test_two_feeds_same_external_id_and_content_are_separate(tmp_path):
    from dataclasses import replace

    with SQLiteDocumentRepository(tmp_path / "db") as repository:
        results = [
            ingest(
                rss_collector(BODY, source=replace(SOURCE, source_id=source)), REQUEST, repository
            )
            for source in ("official_a", "official_b")
        ]
        assert all(r.execution.created_count == 3 for r in results)
        assert results[0].documents[0].content_sha256 == results[1].documents[0].content_sha256
        assert results[0].documents[0].external_id == results[1].documents[0].external_id
        assert results[0].documents[0].document_id != results[1].documents[0].document_id
