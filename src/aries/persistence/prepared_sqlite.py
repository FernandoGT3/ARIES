"""Derivados SQLite LOCAL/DEV em arquivo separado; ADR-020, sem migração de raw."""

import json
import sqlite3
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator

from aries.contracts import ContractError
from aries.persistence.sqlite import _storage_error
from aries.preprocessing.contracts import PreparedDocument
from aries.preprocessing.repository import PreparationConflict, PreparedSaveResult
from aries.repository import CorruptStorage, IncompatibleDatabase, PersistenceError, SaveOutcome

APPLICATION_ID = int.from_bytes(b"ARIP", "big")
SCHEMA_VERSION = 1
_SCHEMA = """CREATE TABLE prepared_documents (
    prepared_id TEXT PRIMARY KEY NOT NULL,
    source_document_id TEXT NOT NULL,
    source_document_version TEXT NOT NULL,
    transformation_version TEXT NOT NULL,
    configuration_version TEXT NOT NULL,
    payload TEXT NOT NULL,
    output_sha256 TEXT NOT NULL,
    UNIQUE(source_document_id, source_document_version, transformation_version, configuration_version)
)"""


def _unique(pairs: list[tuple[str, object]]) -> dict[str, object]:
    result: dict[str, object] = {}
    for key, value in pairs:
        if key in result:
            raise CorruptStorage()
        result[key] = value
    return result


def _decode(row: sqlite3.Row | None) -> PreparedDocument | None:
    if row is None:
        return None
    try:
        document = PreparedDocument.from_mapping(
            json.loads(row["payload"], object_pairs_hook=_unique)
        )
        if any(
            row[name] != getattr(document, name)
            for name in (
                "prepared_id",
                "source_document_id",
                "source_document_version",
                "transformation_version",
                "configuration_version",
                "output_sha256",
            )
        ):
            raise CorruptStorage()
        return document
    except (ContractError, ValueError, TypeError, RecursionError) as error:
        raise CorruptStorage() from error


class SQLitePreparedDocumentRepository:
    """Save atômico por derivado; raw é vinculado pelo serviço, não por FK entre arquivos."""

    def __init__(self, path: str | Path, *, timeout: float = 5.0) -> None:
        try:
            self._connection = sqlite3.connect(path, timeout=timeout, isolation_level=None)
        except sqlite3.Error as error:
            raise _storage_error(error) from error
        self._connection.row_factory = sqlite3.Row
        try:
            self._connection.execute("PRAGMA foreign_keys = ON")
            with self._operation(write=True):
                version = self._connection.execute("PRAGMA user_version").fetchone()[0]
                application = self._connection.execute("PRAGMA application_id").fetchone()[0]
                tables = {
                    row[0]
                    for row in self._connection.execute(
                        "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'"
                    )
                }
                if version == application == 0 and not tables:
                    self._connection.execute(_SCHEMA)
                    self._connection.execute(f"PRAGMA user_version = {SCHEMA_VERSION}")
                    self._connection.execute(f"PRAGMA application_id = {APPLICATION_ID}")
                elif (
                    version != SCHEMA_VERSION
                    or application != APPLICATION_ID
                    or tables != {"prepared_documents"}
                ):
                    raise IncompatibleDatabase()
        except (sqlite3.Error, PersistenceError):
            self._connection.close()
            raise

    @contextmanager
    def _operation(self, *, write: bool = False) -> Iterator[None]:
        try:
            with self._connection:
                if write:
                    self._connection.execute("BEGIN IMMEDIATE")
                yield
        except sqlite3.Error as error:
            raise _storage_error(error) from error

    def get(self, prepared_id: str) -> PreparedDocument | None:
        with self._operation():
            return self._get(prepared_id)

    def _get(self, prepared_id: str) -> PreparedDocument | None:
        return _decode(
            self._connection.execute(
                "SELECT * FROM prepared_documents WHERE prepared_id = ?", (prepared_id,)
            ).fetchone()
        )

    def save(self, document: PreparedDocument) -> PreparedSaveResult:
        if not isinstance(document, PreparedDocument):
            raise ContractError("prepared: PreparedDocument obrigatório")
        with self._operation(write=True):
            previous = self._get(document.prepared_id)
            if previous is not None:
                old, new = previous.to_mapping(), document.to_mapping()
                del old["created_at"], new["created_at"]
                if old != new:
                    raise PreparationConflict()
                return PreparedSaveResult(previous, SaveOutcome.UNCHANGED)
            self._connection.execute(
                "INSERT INTO prepared_documents VALUES (?, ?, ?, ?, ?, ?, ?)",
                (
                    document.prepared_id,
                    document.source_document_id,
                    document.source_document_version,
                    document.transformation_version,
                    document.configuration_version,
                    json.dumps(document.to_mapping(), ensure_ascii=True, sort_keys=True),
                    document.output_sha256,
                ),
            )
            return PreparedSaveResult(document, SaveOutcome.CREATED)

    def close(self) -> None:
        try:
            self._connection.close()
        except sqlite3.Error as error:
            raise _storage_error(error) from error

    def __enter__(self) -> "SQLitePreparedDocumentRepository":
        return self

    def __exit__(self, *exc: object) -> None:
        self.close()
