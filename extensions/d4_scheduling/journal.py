"""Diário de agendamento da D4-S: SQLite de acréscimo no diretório de estado.

Registra, por slot, ``STARTED``, ``COMPLETED``, ``FAILED``, ``INTERRUPTED``,
``ABANDONED``, ``MISSED`` e ``SKIPPED_*``, com origem do disparo e próximo slot previsto.
Nenhum texto documental: só identidades, contagens, estados e códigos de erro.
Gatilhos recusam atualização e remoção.
"""

from __future__ import annotations

import json
import sqlite3
from collections.abc import Iterator, Mapping
from contextlib import contextmanager
from pathlib import Path
from typing import Any

from aries.contracts import ContractError

EVENTS = (
    "STARTED",
    "COMPLETED",
    "FAILED",
    "INTERRUPTED",
    "ABANDONED",
    "MISSED",
    "SKIPPED_SLOT_DONE",
    "SKIPPED_STATE_LOCKED",
    "SKIPPED_CLOCK_REGRESSION",
)
TERMINAL = ("COMPLETED", "FAILED", "INTERRUPTED", "ABANDONED")
COLUMNS = (
    "seq",
    "slot",
    "event",
    "execution_id",
    "origin",
    "invocation_id",
    "kind",
    "at",
    "output",
    "next_slot",
    "profile_sha256",
    "detail",
)


class ScheduleJournal:
    def __init__(self, path: Path) -> None:
        self.path = path
        with self._connect() as db:
            db.execute(
                """
                CREATE TABLE IF NOT EXISTS events (
                    seq INTEGER PRIMARY KEY AUTOINCREMENT,
                    slot TEXT NOT NULL,
                    event TEXT NOT NULL,
                    execution_id TEXT,
                    origin TEXT NOT NULL,
                    invocation_id TEXT,
                    kind TEXT,
                    at TEXT NOT NULL,
                    output TEXT,
                    next_slot TEXT,
                    profile_sha256 TEXT NOT NULL,
                    detail TEXT NOT NULL
                )
                """
            )
            for action in ("UPDATE", "DELETE"):
                db.execute(
                    f"""
                    CREATE TRIGGER IF NOT EXISTS events_no_{action.lower()}
                    BEFORE {action} ON events
                    BEGIN SELECT RAISE(ABORT, 'D4S_JOURNAL_APPEND_ONLY'); END
                    """
                )

    @contextmanager
    def _connect(self) -> Iterator[sqlite3.Connection]:
        db = sqlite3.connect(self.path, isolation_level=None, timeout=30)
        try:
            db.execute("BEGIN IMMEDIATE")
            try:
                yield db
            except BaseException:
                db.execute("ROLLBACK")
                raise
            db.execute("COMMIT")
        finally:
            db.close()

    def append(self, **values: Any) -> None:
        if values.get("event") not in EVENTS:
            raise ContractError("D4S_JOURNAL_EVENT")
        detail = values.pop("detail", {})
        if not isinstance(detail, Mapping):
            raise ContractError("D4S_JOURNAL_DETAIL")
        row = {name: values.get(name) for name in COLUMNS if name not in {"seq", "detail"}}
        row["detail"] = json.dumps(detail, sort_keys=True, ensure_ascii=False)
        names = ", ".join(row)
        marks = ", ".join("?" for _ in row)
        with self._connect() as db:
            db.execute(f"INSERT INTO events ({names}) VALUES ({marks})", tuple(row.values()))

    def events(self) -> list[dict[str, Any]]:
        with self._connect() as db:
            rows = db.execute(f"SELECT {', '.join(COLUMNS)} FROM events ORDER BY seq").fetchall()
        result = []
        for row in rows:
            entry = dict(zip(COLUMNS, row, strict=True))
            entry["detail"] = json.loads(entry["detail"])
            result.append(entry)
        return result
