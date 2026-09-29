"""FR-010; NFR-001/002/003/005/010; P1-01; AO-02/AO-03/AO-05."""

import json
import sqlite3
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from datetime import timedelta
from pathlib import Path
from threading import Barrier

from aries.contracts import RawDocument
from aries.persistence.sqlite import APPLICATION_ID, SCHEMA_VERSION, SQLiteDocumentRepository
from aries.repository import (
    CorruptStorage,
    DocumentRepository,
    IdentityConflict,
    IncompatibleDatabase,
    PersistenceError,
    SaveOutcome,
    StorageBusy,
    VersionConflict,
)

FIXTURE = Path(__file__).parent / "fixtures" / "raw_document.json"


class RepositoryTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.path = Path(temporary.name) / "aries.sqlite3"
        self.adapter = SQLiteDocumentRepository(self.path, timeout=0)
        self.addCleanup(self.adapter.close)
        self.repository: DocumentRepository = self.adapter
        self.document = replace(
            RawDocument.from_mapping(json.loads(FIXTURE.read_text(encoding="utf-8"))),
            external_id="synthetic-record-001",
        )

    def counts(self):
        with sqlite3.connect(self.path) as connection:
            return tuple(
                connection.execute(f"SELECT count(*) FROM {table}").fetchone()[0]
                for table in ("documents", "document_versions", "document_collections")
            )

    def test_clean_database_schema_and_missing_reads(self):
        self.assertTrue(self.path.is_file())
        self.assertEqual(self.counts(), (0, 0, 0))
        self.assertIsNone(self.repository.get("missing"))
        self.assertIsNone(self.repository.get_by_external_identity("missing", "missing"))
        self.assertEqual(self.repository.collection_times("missing", "missing"), ())
        with sqlite3.connect(self.path) as connection:
            self.assertEqual(
                connection.execute("PRAGMA user_version").fetchone()[0], SCHEMA_VERSION
            )
            self.assertEqual(
                connection.execute("PRAGMA application_id").fetchone()[0], APPLICATION_ID
            )
            self.assertEqual(connection.execute("PRAGMA integrity_check").fetchone()[0], "ok")

    def test_roundtrip_all_fields_hash_and_timestamp_representation(self):
        result = self.repository.save(self.document)
        self.assertEqual(result.outcome, SaveOutcome.CREATED)
        self.assertEqual(result.document, self.document)
        saved = self.repository.get(self.document.document_id)
        self.assertEqual(saved, self.document)
        self.assertEqual(saved.collected_at.isoformat(), self.document.collected_at.isoformat())
        self.assertEqual(saved.content_sha256, self.document.content_sha256)
        self.assertEqual(
            self.repository.get_by_external_identity(
                self.document.source_id, self.document.external_id
            ),
            self.document,
        )
        with sqlite3.connect(self.path) as connection:
            stored_hash, stored_at = connection.execute(
                "SELECT content_sha256, stored_at FROM document_versions"
            ).fetchone()
        self.assertEqual(stored_hash, self.document.content_sha256)
        self.assertTrue(stored_at.endswith("+00:00"))

    def test_reopen_keeps_evidence(self):
        self.repository.save(self.document)
        self.adapter.close()
        with SQLiteDocumentRepository(self.path) as reopened:
            self.assertEqual(reopened.get(self.document.document_id), self.document)
            self.assertEqual(
                reopened.collection_times(
                    self.document.document_id, self.document.document_version
                ),
                (self.document.collected_at,),
            )

    def test_exact_replay_is_idempotent(self):
        self.repository.save(self.document)
        for _ in range(3):
            result = self.repository.save(self.document)
            self.assertEqual(result.outcome, SaveOutcome.UNCHANGED)
        self.assertEqual(self.counts(), (1, 1, 1))

    def test_external_identity_reuses_internal_id_not_incoming_alias(self):
        self.repository.save(self.document)
        duplicate = replace(
            self.document, document_id="another-generated-id", document_version="new-token"
        )
        result = self.repository.save(duplicate)
        self.assertEqual(result.document.document_id, self.document.document_id)
        self.assertEqual(result.document.document_version, self.document.document_version)
        self.assertEqual(result.outcome, SaveOutcome.UNCHANGED)
        self.assertIsNone(self.repository.get(duplicate.document_id))
        self.assertEqual(self.counts(), (1, 1, 1))

    def test_recollection_preserves_both_times_without_new_snapshot(self):
        self.repository.save(self.document)
        later = replace(self.document, collected_at=self.document.collected_at + timedelta(days=1))
        self.assertEqual(self.repository.save(later).outcome, SaveOutcome.UNCHANGED)
        self.repository.save(later)
        self.assertEqual(
            self.repository.get(later.document_id).collected_at, self.document.collected_at
        )
        self.assertEqual(
            self.repository.collection_times(later.document_id, later.document_version),
            (self.document.collected_at, later.collected_at),
        )
        self.assertEqual(self.counts(), (1, 1, 2))

    def test_modified_content_requires_new_version_and_keeps_old_evidence(self):
        self.repository.save(self.document)
        changed = replace(self.document, original_text="Outra evidência sintética.")
        with self.assertRaises(VersionConflict):
            self.repository.save(changed)
        self.assertEqual(self.counts(), (1, 1, 1))
        changed = replace(changed, document_version="fixture-v2")
        result = self.repository.save(changed)
        self.assertEqual(result.outcome, SaveOutcome.VERSION_CREATED)
        self.assertEqual(result.document.document_id, self.document.document_id)
        self.assertNotEqual(result.document.content_sha256, self.document.content_sha256)
        self.assertEqual(self.repository.get(changed.document_id), changed)
        self.assertEqual(
            self.repository.get(changed.document_id, self.document.document_version), self.document
        )
        self.assertEqual(self.counts(), (1, 2, 2))

    def test_metadata_change_is_not_hidden_by_identical_hash(self):
        self.repository.save(self.document)
        changed = replace(self.document, title="Título corrigido")
        self.assertEqual(changed.content_sha256, self.document.content_sha256)
        with self.assertRaises(VersionConflict):
            self.repository.save(changed)
        self.repository.save(replace(changed, document_version="metadata-v2"))
        self.assertEqual(self.repository.get(changed.document_id).title, "Título corrigido")
        self.assertEqual(self.counts(), (1, 2, 2))

    def test_old_version_replay_does_not_replace_latest(self):
        self.repository.save(self.document)
        newer = replace(self.document, document_version="v2", title="Correção")
        self.repository.save(newer)
        self.assertEqual(self.repository.save(self.document).outcome, SaveOutcome.UNCHANGED)
        self.assertEqual(self.repository.get(self.document.document_id), newer)

    def test_same_hash_and_external_id_in_different_sources_remain_distinct(self):
        self.repository.save(self.document)
        other = replace(self.document, document_id="other-source-id", source_id="synthetic-rss")
        self.assertEqual(self.repository.save(other).outcome, SaveOutcome.CREATED)
        self.assertEqual(self.counts(), (2, 2, 2))
        self.assertEqual(
            self.repository.get_by_external_identity(other.source_id, other.external_id), other
        )

    def test_same_source_and_hash_with_different_external_ids_remain_distinct(self):
        self.repository.save(self.document)
        other = replace(self.document, document_id="another-id", external_id="another-external-id")
        self.repository.save(other)
        self.assertEqual(self.counts(), (2, 2, 2))

    def test_without_external_id_only_internal_identity_supports_replay(self):
        original = replace(self.document, external_id=None)
        self.repository.save(original)
        self.assertEqual(self.repository.save(original).outcome, SaveOutcome.UNCHANGED)
        self.repository.save(replace(original, document_id="separate-id"))
        self.assertEqual(self.counts(), (2, 2, 2))

    def test_unknown_empty_and_partial_dates_roundtrip(self):
        for index, text in enumerate((None, "", "   ")):
            document = replace(
                self.document,
                document_id=f"unknown-{index}",
                external_id=None,
                original_text=text,
                published_at_raw=None,
                language=None,
                title=None,
            )
            self.repository.save(document)
            self.assertEqual(self.repository.get(document.document_id), document)
        self.assertIsNone(self.repository.get("unknown-0").content_sha256)
        self.assertIsNotNone(self.repository.get("unknown-1").content_sha256)

    def test_internal_identity_cannot_be_rebound(self):
        self.repository.save(self.document)
        for changes in (
            {"external_id": "different"},
            {"external_id": None},
            {"source_id": "other"},
        ):
            with self.subTest(changes=changes), self.assertRaises(IdentityConflict):
                self.repository.save(replace(self.document, **changes))
        self.assertEqual(self.repository.get(self.document.document_id), self.document)

    def test_conflicting_internal_and_external_id_do_not_merge_documents(self):
        self.repository.save(self.document)
        other = replace(self.document, document_id="other-id", external_id="other-external")
        self.repository.save(other)
        with self.assertRaises(IdentityConflict):
            self.repository.save(replace(self.document, document_id=other.document_id))
        self.assertEqual(self.counts(), (2, 2, 2))

    def test_separate_connections_observe_idempotence(self):
        with SQLiteDocumentRepository(self.path) as second:
            self.repository.save(self.document)
            result = second.save(replace(self.document, document_id="new-id"))
        self.assertEqual(result.document.document_id, self.document.document_id)
        self.assertEqual(result.outcome, SaveOutcome.UNCHANGED)
        self.assertEqual(self.counts(), (1, 1, 1))

    def test_concurrent_external_identity_saves_converge(self):
        ready = Barrier(2, timeout=10)

        def save_candidate(index):
            with SQLiteDocumentRepository(self.path) as repository:
                ready.wait()
                return repository.save(replace(self.document, document_id=f"candidate-{index}"))

        with ThreadPoolExecutor(max_workers=2) as executor:
            results = list(executor.map(save_candidate, (1, 2)))
        self.assertEqual(
            {result.outcome for result in results}, {SaveOutcome.CREATED, SaveOutcome.UNCHANGED}
        )
        self.assertEqual(len({result.document.document_id for result in results}), 1)
        self.assertEqual(self.counts(), (1, 1, 1))

    def test_database_lock_is_retryable_and_does_not_partially_write(self):
        with sqlite3.connect(self.path) as lock:
            lock.execute("BEGIN EXCLUSIVE")
            with self.assertRaises(StorageBusy) as caught:
                self.repository.save(self.document)
            self.assertTrue(caught.exception.retryable)
        self.assertEqual(self.counts(), (0, 0, 0))
        self.assertEqual(self.repository.save(self.document).outcome, SaveOutcome.CREATED)

    def test_failed_write_rolls_back_identity_and_snapshot(self):
        with sqlite3.connect(self.path) as connection:
            connection.execute("""CREATE TRIGGER reject_collection BEFORE INSERT ON document_collections
                                  BEGIN SELECT RAISE(ABORT, 'simulated'); END""")
        with self.assertRaises(PersistenceError):
            self.repository.save(self.document)
        self.assertEqual(self.counts(), (0, 0, 0))

    def test_corrupt_hash_is_not_returned_as_valid_evidence(self):
        self.repository.save(self.document)
        with sqlite3.connect(self.path) as connection:
            connection.execute("UPDATE document_versions SET content_sha256 = 'incorrect'")
        with self.assertRaises(CorruptStorage):
            self.repository.get(self.document.document_id)

    def test_unrelated_or_future_database_is_preserved_and_rejected(self):
        for filename, statement in (
            ("unrelated.db", "CREATE TABLE unrelated (id INTEGER)"),
            ("future.db", "PRAGMA user_version = 999"),
        ):
            with self.subTest(filename=filename):
                path = self.path.parent / filename
                with sqlite3.connect(path) as connection:
                    connection.execute(statement)
                before = path.read_bytes()
                with self.assertRaises(IncompatibleDatabase):
                    SQLiteDocumentRepository(path)
                self.assertEqual(path.read_bytes(), before)

    def test_unavailable_path_and_closed_connection_fail_explicitly(self):
        with self.assertRaises(PersistenceError) as caught:
            SQLiteDocumentRepository(self.path.parent / "absent" / "private.db")
        self.assertNotIn("private", str(caught.exception))
        self.adapter.close()
        with self.assertRaises(PersistenceError):
            self.repository.get("any-id")

    def test_sql_like_identifiers_are_stored_as_data(self):
        document = replace(self.document, document_id="'; DROP TABLE documents; --")
        self.repository.save(document)
        self.assertEqual(self.repository.get(document.document_id), document)
        self.assertEqual(self.counts(), (1, 1, 1))


if __name__ == "__main__":
    unittest.main()
