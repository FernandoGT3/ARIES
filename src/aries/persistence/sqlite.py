"""Adapter SQLite LOCAL/DEV. Regras e limites de replay: ADR-016."""

import json
import sqlite3
from contextlib import contextmanager
from dataclasses import asdict, replace
from datetime import datetime, timezone
from pathlib import Path
from typing import Iterator

from aries.contracts import ContractError, RawDocument
from aries.repository import (
    CorruptStorage,
    IdentityConflict,
    IncompatibleDatabase,
    PersistenceError,
    SaveOutcome,
    SaveResult,
    StorageBusy,
    VersionConflict,
)

SCHEMA_VERSION = 1
APPLICATION_ID = int.from_bytes(b"ARIE", "big")

_SCHEMA = (
    """CREATE TABLE documents (
        document_id TEXT PRIMARY KEY NOT NULL,
        source_id TEXT NOT NULL,
        external_id TEXT,
        UNIQUE(source_id, external_id)
    )""",
    """CREATE TABLE document_versions (
        revision INTEGER PRIMARY KEY AUTOINCREMENT,
        document_id TEXT NOT NULL REFERENCES documents(document_id),
        document_version TEXT NOT NULL,
        payload TEXT NOT NULL,
        content_sha256 TEXT,
        stored_at TEXT NOT NULL,
        UNIQUE(document_id, document_version)
    )""",
    """CREATE TABLE document_collections (
        document_id TEXT NOT NULL,
        document_version TEXT NOT NULL,
        collected_at TEXT NOT NULL,
        PRIMARY KEY(document_id, document_version, collected_at),
        FOREIGN KEY(document_id, document_version)
            REFERENCES document_versions(document_id, document_version)
    )""",
)
_SELECT = """SELECT v.document_id, v.document_version, v.payload, v.content_sha256,
    d.source_id, d.external_id
    FROM document_versions v JOIN documents d ON d.document_id = v.document_id"""


def _storage_error(error: sqlite3.Error) -> PersistenceError:
    code = getattr(error, "sqlite_errorcode", 0) or 0
    if code & 0xFF in (sqlite3.SQLITE_BUSY, sqlite3.SQLITE_LOCKED):
        return StorageBusy()
    return PersistenceError()


def _evidence(document: RawDocument) -> dict[str, object]:
    values = asdict(document)
    for key in ("document_id", "document_version", "collected_at"):
        del values[key]
    return values


def _payload(document: RawDocument) -> str:
    values = asdict(document)
    values["collected_at"] = document.collected_at.isoformat()
    return json.dumps(values, ensure_ascii=True, sort_keys=True)


def _decode(row: sqlite3.Row | None) -> RawDocument | None:
    if row is None:
        return None
    try:
        document = RawDocument.from_mapping(json.loads(row["payload"]))
        if (
            document.document_id != row["document_id"]
            or document.document_version != row["document_version"]
            or document.source_id != row["source_id"]
            or document.external_id != row["external_id"]
            or document.content_sha256 != row["content_sha256"]
        ):
            raise CorruptStorage()
        return document
    except (ContractError, ValueError, TypeError, RecursionError) as error:
        raise CorruptStorage() from error


class SQLiteDocumentRepository:
    """Uma conexão por instância/thread, fechada explicitamente ou com `with`.

    O diretório pai deve existir. Nunca migra ou apaga bancos desconhecidos.
    Cada save é uma transação curta; não executa retries automaticamente.
    """

    def __init__(self, path: str | Path, *, timeout: float = 5.0) -> None:
        try:
            self._connection = sqlite3.connect(path, timeout=timeout, isolation_level=None)
        except sqlite3.Error as error:
            raise _storage_error(error) from error
        self._connection.row_factory = sqlite3.Row
        try:
            self._connection.execute("PRAGMA foreign_keys = ON")
            with self._operation(write=True):
                self._initialize()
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

    def _initialize(self) -> None:
        version = self._connection.execute("PRAGMA user_version").fetchone()[0]
        application = self._connection.execute("PRAGMA application_id").fetchone()[0]
        tables = {
            row[0]
            for row in self._connection.execute(
                "SELECT name FROM sqlite_master WHERE type = 'table' AND name NOT LIKE 'sqlite_%'"
            )
        }
        if version == 0 and application == 0 and not tables:
            for statement in _SCHEMA:
                self._connection.execute(statement)
            self._connection.execute(f"PRAGMA user_version = {SCHEMA_VERSION}")
            self._connection.execute(f"PRAGMA application_id = {APPLICATION_ID}")
        elif (
            version != SCHEMA_VERSION
            or application != APPLICATION_ID
            or tables != {"documents", "document_versions", "document_collections"}
        ):
            raise IncompatibleDatabase()

    def _get(self, document_id: str, document_version: str | None = None) -> RawDocument | None:
        query = _SELECT + " WHERE v.document_id = ?"
        parameters = [document_id]
        if document_version is not None:
            query += " AND v.document_version = ?"
            parameters.append(document_version)
        query += " ORDER BY v.revision DESC LIMIT 1"
        return _decode(self._connection.execute(query, parameters).fetchone())

    def get(self, document_id: str, document_version: str | None = None) -> RawDocument | None:
        with self._operation():
            return self._get(document_id, document_version)

    def get_by_external_identity(self, source_id: str, external_id: str) -> RawDocument | None:
        with self._operation():
            row = self._connection.execute(
                "SELECT document_id FROM documents WHERE source_id = ? AND external_id = ?",
                (source_id, external_id),
            ).fetchone()
            return self._get(row[0]) if row else None

    def collection_times(self, document_id: str, document_version: str) -> tuple[datetime, ...]:
        with self._operation():
            rows = self._connection.execute(
                """SELECT collected_at FROM document_collections
                   WHERE document_id = ? AND document_version = ? ORDER BY rowid""",
                (document_id, document_version),
            ).fetchall()
            try:
                times = tuple(datetime.fromisoformat(row[0]) for row in rows)
                if any(value.utcoffset() is None for value in times):
                    raise CorruptStorage()
                return times
            except ValueError as error:
                raise CorruptStorage() from error

    def save(self, document: RawDocument) -> SaveResult:
        if not isinstance(document, RawDocument):
            raise ContractError("document: RawDocument obrigatório")
        with self._operation(write=True):
            internal = self._connection.execute(
                "SELECT * FROM documents WHERE document_id = ?", (document.document_id,)
            ).fetchone()
            external = None
            if document.external_id is not None:
                external = self._connection.execute(
                    "SELECT * FROM documents WHERE source_id = ? AND external_id = ?",
                    (document.source_id, document.external_id),
                ).fetchone()
            if internal and (
                internal["source_id"] != document.source_id
                or internal["external_id"] != document.external_id
                or (external and external["document_id"] != internal["document_id"])
            ):
                raise IdentityConflict()
            identity = external if external is not None else internal
            is_new = identity is None
            document_id = document.document_id if is_new else identity["document_id"]
            canonical = replace(document, document_id=document_id)
            if is_new:
                self._connection.execute(
                    "INSERT INTO documents VALUES (?, ?, ?)",
                    (document_id, document.source_id, document.external_id),
                )
            existing = self._get(document_id, document.document_version)
            latest = self._get(document_id)
            if existing is not None:
                if _evidence(existing) != _evidence(canonical):
                    raise VersionConflict()
                saved, outcome = existing, SaveOutcome.UNCHANGED
            elif latest is not None and _evidence(latest) == _evidence(canonical):
                saved, outcome = latest, SaveOutcome.UNCHANGED
            else:
                saved = canonical
                outcome = SaveOutcome.CREATED if is_new else SaveOutcome.VERSION_CREATED
                self._connection.execute(
                    """INSERT INTO document_versions
                       (document_id, document_version, payload, content_sha256, stored_at)
                       VALUES (?, ?, ?, ?, ?)""",
                    (
                        saved.document_id,
                        saved.document_version,
                        _payload(saved),
                        saved.content_sha256,
                        datetime.now(timezone.utc).isoformat(),
                    ),
                )
            self._connection.execute(
                """INSERT INTO document_collections VALUES (?, ?, ?)
                   ON CONFLICT(document_id, document_version, collected_at) DO NOTHING""",
                (saved.document_id, saved.document_version, document.collected_at.isoformat()),
            )
            return SaveResult(document=saved, outcome=outcome)

    def close(self) -> None:
        try:
            self._connection.close()
        except sqlite3.Error as error:
            raise _storage_error(error) from error

    def __enter__(self) -> "SQLiteDocumentRepository":
        return self

    def __exit__(self, *exc: object) -> None:
        self.close()
