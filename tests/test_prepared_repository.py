"""ADR-020: replay, histórico, falhas atômicas e armazenamento separado."""

import json
import sqlite3
from dataclasses import replace
from datetime import timedelta

import pytest
from test_preprocessing import raw

from aries.contracts import ContractError
from aries.persistence.prepared_sqlite import SQLitePreparedDocumentRepository
from aries.persistence.sqlite import SQLiteDocumentRepository
from aries.preprocessing import Preprocessor
from aries.preprocessing.repository import PreparationConflict, PreparedDocumentRepository
from aries.repository import (
    CorruptStorage,
    IncompatibleDatabase,
    PersistenceError,
    SaveOutcome,
    StorageBusy,
)


def test_roundtrip_replay_and_versions_without_overwrite(tmp_path):
    path = tmp_path / "prepared.db"
    first = Preprocessor().prepare(raw())
    with SQLitePreparedDocumentRepository(path) as adapter:
        repo: PreparedDocumentRepository = adapter
        assert repo.get(first.prepared_id) is None
        assert repo.save(first).outcome == SaveOutcome.CREATED
        later = replace(first, created_at=first.created_at + timedelta(seconds=1))
        saved = repo.save(later)
        assert saved.outcome == SaveOutcome.UNCHANGED and saved.document == first
        alternatives = [
            Preprocessor().prepare(raw(document_version="v2", original_text="Alterado")),
            replace(first, transformation_version="preprocessing-v2-test"),
            replace(first, configuration_version="config-v2-test"),
            replace(first, source_document_id="other-identity"),
        ]
        for other in alternatives:
            assert repo.save(other).outcome == SaveOutcome.CREATED
        assert repo.get(first.prepared_id) == first
    with SQLitePreparedDocumentRepository(path) as repo:
        assert repo.get(first.prepared_id) == first
        assert all(repo.get(other.prepared_id) == other for other in alternatives)
    with sqlite3.connect(path) as db:
        assert db.execute("SELECT count(*) FROM prepared_documents").fetchone()[0] == 5
        assert db.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
        assert db.execute("PRAGMA foreign_key_check").fetchall() == []


@pytest.mark.parametrize(
    "changes",
    [
        {"prepared_text": "changed"},
        {"input_sha256": "0" * 64},
        {"operations": ("unexpected",)},
        {"runtime_version": "changed-runtime"},
    ],
)
def test_conflicting_same_key_rolls_back_and_preserves_original(tmp_path, changes):
    first = Preprocessor().prepare(raw())
    with SQLitePreparedDocumentRepository(tmp_path / "prepared") as repo:
        repo.save(first)
        with pytest.raises(PreparationConflict):
            repo.save(replace(first, **changes))
        assert repo.get(first.prepared_id) == first
        assert repo.save(first).outcome == SaveOutcome.UNCHANGED


def test_storage_formats_not_interchangeable_and_raw_remains_identical(tmp_path):
    raw_path, derived_path = tmp_path / "raw", tmp_path / "prepared"
    with SQLiteDocumentRepository(raw_path) as repo:
        original = repo.save(raw()).document
    before = raw_path.read_bytes()
    with pytest.raises(IncompatibleDatabase):
        SQLitePreparedDocumentRepository(raw_path)
    assert raw_path.read_bytes() == before
    with SQLiteDocumentRepository(raw_path) as repo:
        assert repo.get(original.document_id, original.document_version) == original
    with SQLitePreparedDocumentRepository(derived_path):
        pass
    with pytest.raises(IncompatibleDatabase):
        SQLiteDocumentRepository(derived_path)


@pytest.mark.parametrize(
    "mutation",
    [
        "UPDATE prepared_documents SET output_sha256='broken'",
        "UPDATE prepared_documents SET payload='{}'",
        "UPDATE prepared_documents SET payload='not json'",
        "UPDATE prepared_documents SET source_document_version='changed'",
    ],
)
def test_corrupt_storage_is_explicit(tmp_path, mutation):
    path = tmp_path / "prepared"
    first = Preprocessor().prepare(raw())
    with SQLitePreparedDocumentRepository(path) as repo:
        repo.save(first)
    with sqlite3.connect(path) as db:
        db.execute(mutation)
    with SQLitePreparedDocumentRepository(path) as repo:
        with pytest.raises(CorruptStorage):
            repo.get(first.prepared_id)


def test_duplicate_json_keys_not_silently_overwritten(tmp_path):
    path = tmp_path / "prepared"
    first = Preprocessor().prepare(raw())
    with SQLitePreparedDocumentRepository(path) as repo:
        repo.save(first)
    payload = json.dumps(first.to_mapping())[:-1] + ',"language": "changed"}'
    with sqlite3.connect(path) as db:
        db.execute("UPDATE prepared_documents SET payload=?", (payload,))
    with SQLitePreparedDocumentRepository(path) as repo:
        with pytest.raises(CorruptStorage):
            repo.get(first.prepared_id)


def test_locked_write_retryable_and_no_partial_insert(tmp_path):
    path = tmp_path / "prepared"
    document = Preprocessor().prepare(raw())
    with (
        SQLitePreparedDocumentRepository(path, timeout=0.01) as repo,
        sqlite3.connect(path) as locker,
    ):
        locker.execute("BEGIN IMMEDIATE")
        with pytest.raises(StorageBusy):
            repo.save(document)
        locker.rollback()
        assert repo.get(document.prepared_id) is None
        assert repo.save(document).outcome == SaveOutcome.CREATED


def test_invalid_save_and_missing_parent_fail_safely(tmp_path):
    with pytest.raises(PersistenceError, match="^PERSISTENCE_ERROR$"):
        SQLitePreparedDocumentRepository(tmp_path / "missing" / "private-name.db")
    with SQLitePreparedDocumentRepository(tmp_path / "prepared") as repo:
        with pytest.raises(ContractError):
            repo.save(raw())
