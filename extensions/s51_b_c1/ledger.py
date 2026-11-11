"""Ledger SQLite durável para tentativas e reservas de tokens S51-B C1."""

from __future__ import annotations

import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from s37_p.storage import safe

from aries.contracts import ContractError

STAGES = ("A05", "A06", "A08")
FINAL_STATES = {"SUCCESS", "INVALID_RESPONSE", "OPERATIONAL_ERROR"}


def _instant() -> str:
    return datetime.now(timezone.utc).isoformat()


class BatchAttemptLedger:
    """Reserve attempt identity and worst-case tokens in one SQLite transaction."""

    def __init__(
        self,
        db_path: Path,
        *,
        corpus_sha256: str,
        max_attempts: int,
        max_total_tokens: int,
    ) -> None:
        self.db_path = safe(db_path)
        self.corpus_sha256 = corpus_sha256
        self.max_attempts = max_attempts
        self.max_total_tokens = max_total_tokens
        if (
            len(corpus_sha256) != 64
            or any(value not in "0123456789abcdef" for value in corpus_sha256)
            or type(max_attempts) is not int
            or not 1 <= max_attempts <= 69
            or type(max_total_tokens) is not int
            or max_total_tokens <= 0
        ):
            raise ContractError("S51_LEDGER_CONFIGURATION_INVALID")
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._initialize()

    def _connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(self.db_path, timeout=10, isolation_level=None)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys = ON")
        return connection

    def _initialize(self) -> None:
        with self._connect() as connection:
            connection.execute("BEGIN IMMEDIATE")
            try:
                connection.execute(
                    """
                    CREATE TABLE IF NOT EXISTS configuration (
                        corpus_sha256 TEXT PRIMARY KEY,
                        max_attempts INTEGER NOT NULL,
                        max_total_tokens INTEGER NOT NULL
                    )
                    """
                )
                connection.execute(
                    """
                    CREATE TABLE IF NOT EXISTS attempts (
                        corpus_sha256 TEXT NOT NULL,
                        candidate_id TEXT NOT NULL,
                        agent TEXT NOT NULL,
                        status TEXT NOT NULL,
                        prompt_tokens INTEGER NOT NULL,
                        output_reserve_tokens INTEGER NOT NULL,
                        actual_total_tokens INTEGER,
                        transport_started INTEGER NOT NULL DEFAULT 0,
                        claimed_at TEXT NOT NULL,
                        transport_started_at TEXT,
                        completed_at TEXT,
                        PRIMARY KEY (corpus_sha256, candidate_id, agent),
                        FOREIGN KEY (corpus_sha256)
                            REFERENCES configuration(corpus_sha256)
                    )
                    """
                )
                connection.execute(
                    """
                    CREATE TABLE IF NOT EXISTS live_sessions (
                        corpus_sha256 TEXT NOT NULL,
                        session_id TEXT NOT NULL,
                        document_rank INTEGER NOT NULL,
                        candidate_id TEXT NOT NULL,
                        execution_authorization_sha256 TEXT NOT NULL,
                        status TEXT NOT NULL,
                        claimed_at TEXT NOT NULL,
                        checkpointed_at TEXT,
                        terminated_at TEXT,
                        PRIMARY KEY (corpus_sha256, session_id),
                        UNIQUE (corpus_sha256, document_rank),
                        FOREIGN KEY (corpus_sha256)
                            REFERENCES configuration(corpus_sha256)
                    )
                    """
                )
                connection.execute(
                    """
                    INSERT OR IGNORE INTO configuration
                        (corpus_sha256, max_attempts, max_total_tokens)
                    VALUES (?, ?, ?)
                    """,
                    (self.corpus_sha256, self.max_attempts, self.max_total_tokens),
                )
                row = connection.execute(
                    """
                    SELECT max_attempts, max_total_tokens
                    FROM configuration WHERE corpus_sha256 = ?
                    """,
                    (self.corpus_sha256,),
                ).fetchone()
                if row is None or (row["max_attempts"], row["max_total_tokens"]) != (
                    self.max_attempts,
                    self.max_total_tokens,
                ):
                    raise ContractError("S51_LEDGER_CONFIGURATION_MISMATCH")
                connection.commit()
            except BaseException:
                connection.rollback()
                raise

    def claim(
        self,
        candidate_id: str,
        agent: str,
        *,
        prompt_tokens: int,
        output_reserve_tokens: int,
    ) -> dict[str, Any]:
        """Atomically reserve one attempt and its conservative token budget."""
        if (
            not isinstance(candidate_id, str)
            or not candidate_id
            or agent not in STAGES
            or type(prompt_tokens) is not int
            or prompt_tokens < 0
            or type(output_reserve_tokens) is not int
            or output_reserve_tokens <= 0
        ):
            raise ContractError("S51_ATTEMPT_IDENTITY_INVALID")
        requested = prompt_tokens + output_reserve_tokens
        with self._connect() as connection:
            connection.execute("BEGIN IMMEDIATE")
            try:
                existing = connection.execute(
                    """
                    SELECT 1 FROM attempts
                    WHERE corpus_sha256 = ? AND candidate_id = ? AND agent = ?
                    """,
                    (self.corpus_sha256, candidate_id, agent),
                ).fetchone()
                if existing is not None:
                    raise ContractError("S51_ATTEMPT_ALREADY_CLAIMED")
                totals = connection.execute(
                    """
                    SELECT COUNT(*) AS calls,
                           COALESCE(SUM(prompt_tokens + output_reserve_tokens), 0)
                               AS reserved_tokens
                    FROM attempts WHERE corpus_sha256 = ?
                    """,
                    (self.corpus_sha256,),
                ).fetchone()
                assert totals is not None
                if totals["calls"] >= self.max_attempts:
                    raise ContractError("S51_BATCH_CALL_LIMIT")
                if totals["reserved_tokens"] + requested > self.max_total_tokens:
                    raise ContractError("S51_BATCH_TOKEN_RESERVE_EXCEEDED")
                connection.execute(
                    """
                    INSERT INTO attempts (
                        corpus_sha256, candidate_id, agent, status,
                        prompt_tokens, output_reserve_tokens, claimed_at
                    ) VALUES (?, ?, ?, 'CLAIMED', ?, ?, ?)
                    """,
                    (
                        self.corpus_sha256,
                        candidate_id,
                        agent,
                        prompt_tokens,
                        output_reserve_tokens,
                        _instant(),
                    ),
                )
                ordinal = totals["calls"] + 1
                aggregate = totals["reserved_tokens"] + requested
                connection.commit()
            except BaseException:
                connection.rollback()
                raise
        return {
            "schema": "s51-protocol-a-c1-attempt-claim-v2",
            "corpus_sha256": self.corpus_sha256,
            "candidate_id": candidate_id,
            "agent": agent,
            "ordinal": ordinal,
            "maximum": self.max_attempts,
            "prompt_tokens": prompt_tokens,
            "output_reserve_tokens": output_reserve_tokens,
            "aggregate_reserved_tokens": aggregate,
            "aggregate_token_limit": self.max_total_tokens,
            "retry": 0,
        }

    def mark_transport_started(self, candidate_id: str, agent: str) -> None:
        """Durably mark the one-way boundary immediately before executor.invoke."""
        with self._connect() as connection:
            connection.execute("BEGIN IMMEDIATE")
            try:
                cursor = connection.execute(
                    """
                    UPDATE attempts
                    SET status = 'TRANSPORT_STARTED', transport_started = 1,
                        transport_started_at = ?
                    WHERE corpus_sha256 = ? AND candidate_id = ? AND agent = ?
                        AND status = 'CLAIMED'
                    """,
                    (_instant(), self.corpus_sha256, candidate_id, agent),
                )
                if cursor.rowcount != 1:
                    raise ContractError("S51_ATTEMPT_TRANSITION_INVALID")
                connection.commit()
            except BaseException:
                connection.rollback()
                raise

    def finish(
        self,
        candidate_id: str,
        agent: str,
        status: str,
        *,
        actual_total_tokens: int | None,
    ) -> None:
        """Finalize a transported attempt without releasing its reservation."""
        if status not in FINAL_STATES or (
            actual_total_tokens is not None
            and (type(actual_total_tokens) is not int or actual_total_tokens < 0)
        ):
            raise ContractError("S51_ATTEMPT_STATUS_INVALID")
        with self._connect() as connection:
            connection.execute("BEGIN IMMEDIATE")
            try:
                row = connection.execute(
                    """
                    SELECT prompt_tokens, output_reserve_tokens FROM attempts
                    WHERE corpus_sha256 = ? AND candidate_id = ? AND agent = ?
                        AND status = 'TRANSPORT_STARTED' AND transport_started = 1
                    """,
                    (self.corpus_sha256, candidate_id, agent),
                ).fetchone()
                if row is None:
                    raise ContractError("S51_ATTEMPT_UPDATE_INVALID")
                if actual_total_tokens is not None and actual_total_tokens > (
                    row["prompt_tokens"] + row["output_reserve_tokens"]
                ):
                    raise ContractError("S51_ACTUAL_TOKEN_LIMIT_EXCEEDED")
                connection.execute(
                    """
                    UPDATE attempts SET status = ?, actual_total_tokens = ?,
                        completed_at = ?
                    WHERE corpus_sha256 = ? AND candidate_id = ? AND agent = ?
                    """,
                    (
                        status,
                        actual_total_tokens,
                        _instant(),
                        self.corpus_sha256,
                        candidate_id,
                        agent,
                    ),
                )
                connection.commit()
            except BaseException:
                connection.rollback()
                raise

    def get(self, candidate_id: str, agent: str) -> dict[str, Any] | None:
        with self._connect() as connection:
            row = connection.execute(
                """
                SELECT * FROM attempts
                WHERE corpus_sha256 = ? AND candidate_id = ? AND agent = ?
                """,
                (self.corpus_sha256, candidate_id, agent),
            ).fetchone()
        return dict(row) if row is not None else None

    def claim_live_session(
        self,
        session_id: str,
        document_rank: int,
        candidate_id: str,
        execution_authorization_sha256: str,
    ) -> dict[str, Any]:
        """Claim one document session only when every earlier session is terminated."""
        if (
            not isinstance(session_id, str)
            or not session_id
            or type(document_rank) is not int
            or not 1 <= document_rank <= 23
            or not isinstance(candidate_id, str)
            or not candidate_id
            or len(execution_authorization_sha256) != 64
            or any(value not in "0123456789abcdef" for value in execution_authorization_sha256)
        ):
            raise ContractError("S51_C1_LIVE_SESSION_IDENTITY_INVALID")
        with self._connect() as connection:
            connection.execute("BEGIN IMMEDIATE")
            try:
                active = connection.execute(
                    """
                    SELECT 1 FROM live_sessions
                    WHERE corpus_sha256 = ? AND status != 'TERMINATED'
                    """,
                    (self.corpus_sha256,),
                ).fetchone()
                if active is not None:
                    raise ContractError("S51_C1_LIVE_SESSION_ALREADY_ACTIVE")
                completed = connection.execute(
                    """
                    SELECT COUNT(*) AS count FROM live_sessions
                    WHERE corpus_sha256 = ? AND status = 'TERMINATED'
                    """,
                    (self.corpus_sha256,),
                ).fetchone()
                assert completed is not None
                if document_rank != completed["count"] + 1:
                    raise ContractError("S51_C1_LIVE_SESSION_ORDER_INVALID")
                connection.execute(
                    """
                    INSERT INTO live_sessions (
                        corpus_sha256, session_id, document_rank, candidate_id,
                        execution_authorization_sha256, status, claimed_at
                    ) VALUES (?, ?, ?, ?, ?, 'OPEN', ?)
                    """,
                    (
                        self.corpus_sha256,
                        session_id,
                        document_rank,
                        candidate_id,
                        execution_authorization_sha256,
                        _instant(),
                    ),
                )
                connection.commit()
            except sqlite3.IntegrityError:
                connection.rollback()
                raise ContractError("S51_C1_LIVE_SESSION_ALREADY_CLAIMED") from None
            except BaseException:
                connection.rollback()
                raise
        return self.live_session(session_id) or {}

    def mark_live_session_checkpointed(self, session_id: str) -> None:
        self._transition_live_session(session_id, "OPEN", "CHECKPOINTED", "checkpointed_at")

    def mark_live_session_terminated(self, session_id: str) -> None:
        self._transition_live_session(session_id, "CHECKPOINTED", "TERMINATED", "terminated_at")

    def _transition_live_session(
        self, session_id: str, expected: str, target: str, timestamp_column: str
    ) -> None:
        if timestamp_column not in {"checkpointed_at", "terminated_at"}:
            raise ContractError("S51_C1_LIVE_SESSION_TRANSITION_INVALID")
        with self._connect() as connection:
            connection.execute("BEGIN IMMEDIATE")
            try:
                cursor = connection.execute(
                    f"""
                    UPDATE live_sessions SET status = ?, {timestamp_column} = ?
                    WHERE corpus_sha256 = ? AND session_id = ? AND status = ?
                    """,
                    (target, _instant(), self.corpus_sha256, session_id, expected),
                )
                if cursor.rowcount != 1:
                    raise ContractError("S51_C1_LIVE_SESSION_TRANSITION_INVALID")
                connection.commit()
            except BaseException:
                connection.rollback()
                raise

    def live_session(self, session_id: str) -> dict[str, Any] | None:
        with self._connect() as connection:
            row = connection.execute(
                """
                SELECT session_id, document_rank, candidate_id,
                       execution_authorization_sha256, status, claimed_at,
                       checkpointed_at, terminated_at
                FROM live_sessions
                WHERE corpus_sha256 = ? AND session_id = ?
                """,
                (self.corpus_sha256, session_id),
            ).fetchone()
        return dict(row) if row is not None else None

    def live_sessions(self) -> list[dict[str, Any]]:
        with self._connect() as connection:
            rows = connection.execute(
                """
                SELECT session_id, document_rank, candidate_id,
                       execution_authorization_sha256, status, claimed_at,
                       checkpointed_at, terminated_at
                FROM live_sessions WHERE corpus_sha256 = ?
                ORDER BY document_rank
                """,
                (self.corpus_sha256,),
            ).fetchall()
        return [dict(row) for row in rows]

    def snapshot(self) -> dict[str, Any]:
        with self._connect() as connection:
            rows = connection.execute(
                """
                SELECT candidate_id, agent, status, prompt_tokens,
                       output_reserve_tokens, actual_total_tokens,
                       transport_started, claimed_at, transport_started_at,
                       completed_at
                FROM attempts WHERE corpus_sha256 = ?
                ORDER BY rowid
                """,
                (self.corpus_sha256,),
            ).fetchall()
        attempts = [dict(row) for row in rows]
        return {
            "schema": "s51-protocol-a-c1-ledger-snapshot-v1",
            "corpus_sha256": self.corpus_sha256,
            "max_attempts": self.max_attempts,
            "max_total_tokens": self.max_total_tokens,
            "attempts": attempts,
            "attempt_count": len(attempts),
            "reserved_tokens": sum(
                row["prompt_tokens"] + row["output_reserve_tokens"] for row in attempts
            ),
            "actual_tokens": sum(row["actual_total_tokens"] or 0 for row in attempts),
        }
