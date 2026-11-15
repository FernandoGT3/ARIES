"""S50-B private, transactional feedback over canonically reopened S50-A views."""

from __future__ import annotations

import hashlib
import hmac
import json
import os
import re
import secrets
import sqlite3
import stat
import time
import unicodedata
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterator

from demo.s50.presentation import Presentation

from aries.contracts import ContractError
from aries.preprocessing.contracts import fingerprint

SCHEMA = "s50-human-feedback-v1"
DECISIONS = ("PERTINENT", "NOT_PERTINENT", "INCONCLUSIVE", "INVESTIGATE", "CONTEST")
ROOT = Path(__file__).resolve().parents[2] / "data"
HEX = re.compile(r"[0-9a-f]{64}")
REQUEST = re.compile(r"[a-zA-Z0-9_-]{16,80}")
APPLICATION = int.from_bytes(b"ASFB", "big")
TABLE_SQL = (
    "CREATE TABLE events (seq INTEGER PRIMARY KEY, operator TEXT NOT NULL, "
    "request_id TEXT NOT NULL, payload TEXT NOT NULL, UNIQUE(operator, request_id))"
)


def trigger_sql(action: str) -> str:
    return (
        f"CREATE TRIGGER no_{action} BEFORE {action} ON events "
        "BEGIN SELECT RAISE(ABORT, 'S50B_APPEND_ONLY'); END"
    )


def unique_object(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    value: dict[str, Any] = {}
    for key, item in pairs:
        require(key not in value, "S50B_DUPLICATE_FIELD")
        value[key] = item
    return value


def is_hex(value: Any) -> bool:
    return isinstance(value, str) and HEX.fullmatch(value) is not None


def target(binding: dict[str, Any]) -> str:
    """Keep history across feedback/presentation software upgrades, not source revisions."""
    return fingerprint(
        {
            k: binding[k]
            for k in (
                "source",
                "query_identity",
                "identity",
                "batch",
                "bundle_sha256",
                "result_sha256",
                "result_file_sha256",
                "receipt_sha256",
            )
        }
    )


def request_hash(event: dict[str, Any]) -> str:
    return fingerprint(
        {
            k: event[k]
            for k in (
                "request_id",
                "decision",
                "rationale",
                "evidence_ids",
                "supersedes",
                "binding",
            )
        }
    )


def require(condition: bool, code: str) -> None:
    if not condition:
        raise ContractError(code)


def software() -> str:
    return fingerprint(
        {
            p.name: hashlib.sha256(p.read_bytes()).hexdigest()
            for p in sorted(Path(__file__).parent.glob("*.py"))
        }
    )


def private(path: Path, *, directory: bool = False) -> Path:
    """Existing private files only; no symlink components or traversal."""
    absolute = path.absolute()
    require(".." not in path.parts and absolute == path.resolve(), "S50B_PATH")
    require(absolute.is_relative_to(ROOT.resolve()), "S50B_PATH")
    require(all(not p.is_symlink() for p in (absolute, *absolute.parents)), "S50B_PATH")
    info = absolute.stat()
    require(info.st_uid == os.getuid(), "S50B_OWNER")
    require(stat.S_IMODE(info.st_mode) == (0o700 if directory else 0o600), "S50B_MODE")
    require(stat.S_ISDIR(info.st_mode) if directory else stat.S_ISREG(info.st_mode), "S50B_PATH")
    require(directory or info.st_nlink == 1, "S50B_PATH")
    return absolute


class Auth:
    """High entropy bearer tokens, hashes only in a separate private configuration."""

    def __init__(self, path: Path) -> None:
        self.path = private(path)

    def authenticate(self, bearer: str) -> str:
        require(private(self.path).stat().st_size <= 65_536, "S50B_AUTH_CONFIG")
        config = json.loads(private(self.path).read_text(), object_pairs_hook=unique_object)
        require(
            set(config) == {"schema", "operators"} and config["schema"] == "s50-local-auth-v1",
            "S50B_AUTH_CONFIG",
        )
        require(
            isinstance(config["operators"], dict) and bool(config["operators"]), "S50B_AUTH_CONFIG"
        )
        require(
            bearer.startswith("Bearer ")
            and re.fullmatch(r"[A-Za-z0-9_-]{43,128}", bearer[7:]) is not None,
            "S50B_UNAUTHENTICATED",
        )
        digest = hashlib.sha256(bearer[7:].encode()).hexdigest()
        matches: list[str] = []
        for operator, expected in config["operators"].items():
            require(
                isinstance(operator, str)
                and re.fullmatch(r"[A-Za-z0-9_.-]{1,80}", operator) is not None
                and isinstance(expected, str)
                and HEX.fullmatch(expected) is not None,
                "S50B_AUTH_CONFIG",
            )
            if hmac.compare_digest(expected, digest):
                matches.append(operator)
        require(len(matches) == 1, "S50B_UNAUTHENTICATED")
        return matches[0]


def validate_event(event: dict[str, Any], previous: str | None, sequence: int) -> None:
    fields = {
        "schema",
        "sequence",
        "previous",
        "operator",
        "request_id",
        "request_sha256",
        "binding",
        "decision",
        "rationale",
        "evidence_ids",
        "supersedes",
        "created_at",
        "provenance",
        "alert_authorized",
        "scientific_evaluation",
        "event_sha256",
    }
    require(set(event) == fields and event["schema"] == SCHEMA, "S50B_EVENT_SCHEMA")
    require(event["sequence"] == sequence and event["previous"] == previous, "S50B_CHAIN")
    require(
        type(event["sequence"]) is int
        and (event["previous"] is None or is_hex(event["previous"]))
        and (event["supersedes"] is None or is_hex(event["supersedes"]))
        and is_hex(event["request_sha256"]),
        "S50B_EVENT_SCHEMA",
    )
    require(
        event["event_sha256"]
        == fingerprint({k: v for k, v in event.items() if k != "event_sha256"}),
        "S50B_HASH",
    )
    require(
        event["decision"] in DECISIONS
        and event["alert_authorized"] is False
        and event["scientific_evaluation"] == "NOT_PERFORMED"
        and event["provenance"] in {"TEST_ONLY", "HUMAN_FEEDBACK"},
        "S50B_EVENT_SCHEMA",
    )
    require(
        isinstance(event["rationale"], str)
        and 1 <= len(event["rationale"]) <= 2000
        and bool(event["rationale"].strip())
        and not any(unicodedata.category(c).startswith("C") for c in event["rationale"]),
        "S50B_RATIONALE",
    )
    require(
        isinstance(event["operator"], str)
        and re.fullmatch(r"[A-Za-z0-9_.-]{1,80}", event["operator"]) is not None
        and isinstance(event["request_id"], str)
        and REQUEST.fullmatch(event["request_id"]) is not None,
        "S50B_EVENT_SCHEMA",
    )
    instant = datetime.fromisoformat(event["created_at"])
    require(
        instant.tzinfo is not None and instant.utcoffset() == timezone.utc.utcoffset(instant),
        "S50B_TIME",
    )
    binding = event["binding"]
    require(
        set(binding)
        == {
            "source",
            "query_identity",
            "identity",
            "batch",
            "bundle_sha256",
            "result_sha256",
            "result_file_sha256",
            "agent_result_sha256",
            "view_sha256",
            "receipt_sha256",
            "presentation_sha256",
            "feedback_software",
            "feedback_contract",
            "evidence_ids",
        },
        "S50B_BINDING",
    )
    require(
        all(
            is_hex(binding[k])
            for k in (
                "query_identity",
                "view_sha256",
                "receipt_sha256",
                "bundle_sha256",
                "result_sha256",
                "result_file_sha256",
                "presentation_sha256",
                "feedback_software",
            )
        ),
        "S50B_BINDING",
    )
    require(
        isinstance(event["evidence_ids"], list)
        and all(is_hex(e) for e in event["evidence_ids"])
        and len(set(event["evidence_ids"])) == len(event["evidence_ids"])
        and set(event["evidence_ids"]) <= set(binding["evidence_ids"]),
        "S50B_EVIDENCE",
    )
    require(
        binding["source"] in {"FUNCTIONAL_BATCH", "PROSPECTIVE_BATCH"}
        and isinstance(binding["identity"], dict)
        and all(
            isinstance(binding["identity"].get(k), str) and binding["identity"][k]
            for k in ("document_id", "document_version")
        )
        and set(binding["batch"]) == {"batch_id", "plan_sha256"}
        and isinstance(binding["batch"]["batch_id"], str)
        and bool(binding["batch"]["batch_id"])
        and is_hex(binding["batch"]["plan_sha256"])
        and binding["feedback_contract"] == SCHEMA
        and set(binding["agent_result_sha256"]) == {"classification", "extraction", "summarization"}
        and all(value is None or is_hex(value) for value in binding["agent_result_sha256"].values())
        and isinstance(binding["evidence_ids"], list)
        and all(is_hex(e) for e in binding["evidence_ids"]),
        "S50B_BINDING",
    )
    require(event["request_sha256"] == request_hash(event), "S50B_REQUEST_HASH")


class Store:
    """SQLite atomic transactions, immutable events, canonical hash chain.

    Reuses the repository's BEGIN IMMEDIATE/unique-key SQLite pattern. Its document
    repositories cannot store feedback without changing their historical schemas.
    """

    def __init__(self, directory: Path) -> None:
        self.directory = private(directory, directory=True)
        require(self.directory != ROOT.resolve(), "S50B_STORE_DIRECTORY")
        self.path = self.directory / "feedback.sqlite3"
        created = False
        if not self.path.exists():
            try:
                fd = os.open(self.path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
                os.close(fd)
                created = True
            except FileExistsError:
                pass
        with self.connect() as db:
            db.execute("BEGIN IMMEDIATE")
            version = db.execute("PRAGMA user_version").fetchone()[0]
            application = db.execute("PRAGMA application_id").fetchone()[0]
            tables = db.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()
            if version or application or tables:
                self.verify(db)
                return
            require(created, "S50B_DATABASE_INCOMPLETE")
            db.execute(TABLE_SQL)
            for action in ("UPDATE", "DELETE"):
                db.execute(trigger_sql(action))
            db.execute("PRAGMA user_version=1")
            db.execute(f"PRAGMA application_id={APPLICATION}")

    @contextmanager
    def connect(self, *, readonly: bool = False) -> Iterator[sqlite3.Connection]:
        private(self.directory, directory=True)
        path = private(self.path)
        for suffix in ("-journal", "-wal", "-shm"):
            side = Path(str(path) + suffix)
            try:
                if side.exists() or side.is_symlink():
                    private(side)
            except FileNotFoundError:
                # Arquivo transitório apagado por outra transação entre a verificação
                # e o stat: está ausente. Quando existe, todas as regras valem.
                continue
        db = sqlite3.connect(
            path.as_uri() + ("?mode=ro" if readonly else "?mode=rw"), uri=True, timeout=5
        )
        try:
            db.execute("PRAGMA synchronous=FULL")
            with db:
                yield db
        finally:
            db.close()

    @staticmethod
    def verify(db: sqlite3.Connection) -> list[dict[str, Any]]:
        require(
            db.execute("PRAGMA user_version").fetchone()[0] == 1
            and db.execute("PRAGMA application_id").fetchone()[0] == APPLICATION,
            "S50B_DATABASE_SCHEMA",
        )
        require(
            {r[0] for r in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
            == {"events"},
            "S50B_DATABASE_SCHEMA",
        )
        objects = {
            (kind, name): sql
            for kind, name, sql in db.execute(
                "SELECT type, name, sql FROM sqlite_master WHERE name NOT LIKE 'sqlite_%'"
            )
        }
        require(
            objects
            == {
                ("table", "events"): TABLE_SQL,
                ("trigger", "no_UPDATE"): trigger_sql("UPDATE"),
                ("trigger", "no_DELETE"): trigger_sql("DELETE"),
            },
            "S50B_DATABASE_SCHEMA",
        )
        events: list[dict[str, Any]] = []
        heads: dict[str, str] = {}
        for seq, operator, request_id, raw in db.execute("SELECT * FROM events ORDER BY seq"):
            event = json.loads(raw, object_pairs_hook=unique_object)
            validate_event(event, events[-1]["event_sha256"] if events else None, len(events) + 1)
            require(
                (seq, operator, request_id)
                == (event["sequence"], event["operator"], event["request_id"]),
                "S50B_INDEX",
            )
            key = target(event["binding"])
            require(event["supersedes"] == heads.get(key), "S50B_REVISION_CHAIN")
            heads[key] = event["event_sha256"]
            events.append(event)
        return events

    def reopen(self) -> list[dict[str, Any]]:
        with self.connect(readonly=True) as db:
            return self.verify(db)

    @classmethod
    def read(cls, directory: Path) -> list[dict[str, Any]]:
        """Independent read-only verifier: never creates a database or schema."""
        store = cls.__new__(cls)
        store.directory = private(directory, directory=True)
        store.path = store.directory / "feedback.sqlite3"
        return store.reopen()

    def append(self, event: dict[str, Any]) -> dict[str, Any]:
        with self.connect() as db:
            db.execute("BEGIN IMMEDIATE")
            events = self.verify(db)
            for old in events:
                if (old["operator"], old["request_id"]) == (event["operator"], event["request_id"]):
                    require(old["request_sha256"] == event["request_sha256"], "S50B_IDEMPOTENCY")
                    return old
            related = [e for e in events if target(e["binding"]) == target(event["binding"])]
            require(
                event["supersedes"] == (related[-1]["event_sha256"] if related else None),
                "S50B_REVISION_CONFLICT",
            )
            event = {
                **event,
                "sequence": len(events) + 1,
                "previous": events[-1]["event_sha256"] if events else None,
            }
            event["event_sha256"] = fingerprint(event)
            validate_event(event, event["previous"], len(events) + 1)
            db.execute(
                "INSERT INTO events VALUES (?, ?, ?, ?)",
                (event["sequence"], event["operator"], event["request_id"], json.dumps(event)),
            )
        return event


class Feedback:
    def __init__(
        self,
        sources: dict[str, Presentation],
        store: Store,
        auth: Auth | None,
        *,
        test_only: bool = False,
    ) -> None:
        self.sources, self.store, self.auth = sources, store, auth
        self.test_only = test_only
        self.secret = secrets.token_bytes(32)
        for presentation in sources.values():
            require(
                not store.directory.is_relative_to(presentation.output)
                and not presentation.output.is_relative_to(store.directory),
                "S50B_STORE_OVERLAP",
            )
            if auth is not None:
                require(
                    not auth.path.is_relative_to(presentation.output)
                    and not auth.path.is_relative_to(store.directory),
                    "S50B_AUTH_SEPARATE",
                )

    def actor(self, bearer: str) -> str:
        require(self.auth is not None, "S50B_DISABLED")
        assert self.auth is not None
        return self.auth.authenticate(bearer)

    def binding(self, source: str, query: str) -> dict[str, Any]:
        require(source in self.sources, "S50B_SOURCE")
        presentation = self.sources[source]
        receipt = presentation.output / "receipt.json"
        before = hashlib.sha256(receipt.read_bytes()).hexdigest()
        view = presentation.document(query)
        require(before == hashlib.sha256(receipt.read_bytes()).hexdigest(), "S50B_STALE")
        # Reopen produced the view above. These private helpers select the same raw
        # row used by S50-A, without accepting lineage fields from the browser.
        origin = presentation._reopen()
        matches = [row for key, row in presentation._rows(origin) if key == query]
        require(len(matches) == 1, "S50B_SOURCE_BINDING")
        row = matches[0]
        bundle_sha256 = row.get("bundle_sha256")
        result_path = presentation.output / "result.json"
        require(
            is_hex(bundle_sha256) and result_path.is_file() and not result_path.is_symlink(),
            "S50B_SOURCE_BINDING",
        )
        result_file_sha256 = hashlib.sha256(result_path.read_bytes()).hexdigest()
        result_sha256 = fingerprint(origin)
        agent_result_sha256 = {
            name: row.get("agents", {}).get(name, {}).get("result_sha256")
            for name in ("classification", "extraction", "summarization")
        }
        require(
            all(value is None or is_hex(value) for value in agent_result_sha256.values()),
            "S50B_SOURCE_BINDING",
        )
        require(
            before == hashlib.sha256(receipt.read_bytes()).hexdigest()
            and result_file_sha256 == hashlib.sha256(result_path.read_bytes()).hexdigest()
            and result_sha256 == fingerprint(presentation._reopen()),
            "S50B_STALE",
        )
        doc = view["document"]
        require(
            doc["validity"]["content_redacted"] is False
            and doc["validity"]["contract_validated"] is True
            and doc["validity"]["alert_authorized"] is False,
            "S50B_DISPLAY_DENIED",
        )
        return {
            "source": source,
            "query_identity": query,
            "identity": doc["identity"],
            "batch": view["batch"],
            "bundle_sha256": bundle_sha256,
            "result_sha256": result_sha256,
            "result_file_sha256": result_file_sha256,
            "agent_result_sha256": agent_result_sha256,
            "view_sha256": fingerprint(view),
            "receipt_sha256": before,
            "presentation_sha256": view["presentation_sha256"],
            "feedback_software": software(),
            "feedback_contract": SCHEMA,
            "evidence_ids": [e["evidence_id"] for e in doc["evidence"]],
        }

    def context(self, bearer: str, source: str, query: str) -> dict[str, Any]:
        actor = self.actor(bearer)
        binding = self.binding(source, query)
        ticket = {"operator": actor, "binding": binding, "expires": int(time.time()) + 600}
        signature = hmac.new(self.secret, fingerprint(ticket).encode(), "sha256").hexdigest()
        history = [e for e in self.store.reopen() if target(e["binding"]) == target(binding)]
        require(
            all(set(e["binding"]["evidence_ids"]) <= set(binding["evidence_ids"]) for e in history),
            "S50B_HISTORY_RIGHTS_CHANGED",
        )
        view = self.sources[source].document(query)
        require(fingerprint(view) == binding["view_sha256"], "S50B_STALE")
        return {
            "operator": actor,
            "ticket": ticket,
            "signature": signature,
            "history": history,
            "decisions": DECISIONS,
            "alert_authorized": False,
            "view": view,
        }

    def submit(self, bearer: str, payload: dict[str, Any]) -> dict[str, Any]:
        actor = self.actor(bearer)
        require(
            set(payload)
            == {
                "ticket",
                "signature",
                "request_id",
                "decision",
                "rationale",
                "evidence_ids",
                "supersedes",
            },
            "S50B_REQUEST_SCHEMA",
        )
        ticket = payload["ticket"]
        require(
            isinstance(ticket, dict) and set(ticket) == {"operator", "binding", "expires"},
            "S50B_TICKET",
        )
        expected = hmac.new(self.secret, fingerprint(ticket).encode(), "sha256").hexdigest()
        require(
            isinstance(payload["signature"], str)
            and hmac.compare_digest(expected, payload["signature"])
            and ticket["operator"] == actor
            and type(ticket["expires"]) is int
            and ticket["expires"] > time.time(),
            "S50B_TICKET",
        )
        binding = ticket["binding"]
        require(binding == self.binding(binding["source"], binding["query_identity"]), "S50B_STALE")
        event = {
            k: payload[k]
            for k in ("request_id", "decision", "rationale", "evidence_ids", "supersedes")
        }
        event.update(
            schema=SCHEMA,
            operator=actor,
            binding=binding,
            request_sha256=fingerprint({**event, "binding": binding}),
            created_at=datetime.now(timezone.utc).isoformat(),
            provenance="TEST_ONLY" if self.test_only else "HUMAN_FEEDBACK",
            alert_authorized=False,
            scientific_evaluation="NOT_PERFORMED",
        )
        return self.store.append(event)
