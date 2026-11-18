"""Livro de análises da D4: acréscimo apenas, chave (documento, versão, configuração).

É a memória durável que impede reprocessar entre ciclos e entre execuções
independentes. Nenhuma operação de atualização ou remoção é exposta.
"""

from __future__ import annotations

import sqlite3
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import Any

from aries.contracts import ContractError

COLUMNS = (
    "document_id",
    "document_version",
    "configuration_sha256",
    "run_id",
    "cycle_id",
    "selection_key",
    "row_sha256",
    "outcome",
    "recorded_at",
)


class AnalysisLedger:
    def __init__(self, path: Path) -> None:
        self.path = path
        with self._connect() as db:
            db.execute(
                """
                CREATE TABLE IF NOT EXISTS analyses (
                    document_id TEXT NOT NULL,
                    document_version TEXT NOT NULL,
                    configuration_sha256 TEXT NOT NULL,
                    run_id TEXT NOT NULL,
                    cycle_id TEXT NOT NULL,
                    selection_key TEXT NOT NULL,
                    row_sha256 TEXT NOT NULL,
                    outcome TEXT NOT NULL,
                    recorded_at TEXT NOT NULL,
                    PRIMARY KEY (document_id, document_version, configuration_sha256)
                )
                """
            )
            db.execute(
                """
                CREATE TRIGGER IF NOT EXISTS analyses_no_update BEFORE UPDATE ON analyses
                BEGIN SELECT RAISE(ABORT, 'D4_LEDGER_APPEND_ONLY'); END
                """
            )
            db.execute(
                """
                CREATE TRIGGER IF NOT EXISTS analyses_no_delete BEFORE DELETE ON analyses
                BEGIN SELECT RAISE(ABORT, 'D4_LEDGER_APPEND_ONLY'); END
                """
            )

    @contextmanager
    def _connect(self) -> Iterator[sqlite3.Connection]:
        db = sqlite3.connect(self.path, timeout=5.0, isolation_level=None)
        try:
            db.execute("BEGIN IMMEDIATE")
            yield db
            db.execute("COMMIT")
        except BaseException:
            db.execute("ROLLBACK")
            raise
        finally:
            db.close()

    def contains(self, document_id: str, version: str, configuration: str) -> bool:
        with self._connect() as db:
            row = db.execute(
                "SELECT 1 FROM analyses WHERE document_id=? AND document_version=? "
                "AND configuration_sha256=?",
                (document_id, version, configuration),
            ).fetchone()
        return row is not None

    def record(self, entries: list[dict[str, Any]]) -> None:
        """Grava todas as entradas de um ciclo concluído numa única transação."""
        try:
            with self._connect() as db:
                db.executemany(
                    f"INSERT INTO analyses ({', '.join(COLUMNS)}) "
                    f"VALUES ({', '.join('?' for _ in COLUMNS)})",
                    [tuple(entry[c] for c in COLUMNS) for entry in entries],
                )
        except sqlite3.IntegrityError as error:
            raise ContractError("D4_LEDGER_DUPLICATE_ANALYSIS") from error

    def entries(self) -> list[dict[str, Any]]:
        with self._connect() as db:
            rows = db.execute(
                f"SELECT {', '.join(COLUMNS)} FROM analyses ORDER BY run_id, cycle_id, document_id"
            ).fetchall()
        return [dict(zip(COLUMNS, row, strict=True)) for row in rows]
