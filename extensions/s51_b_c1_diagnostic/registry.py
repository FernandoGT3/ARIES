"""Per-item exclusive claims, outcomes and retained raw responses of the F campaign.

One registry per diagnostic authorization (its `registry_directory`), shared by every
session and campaign that uses it. An item is consumed by the atomic creation of its
directory, before transport; it is never sent again, whatever happens after the claim
(an interrupted item stays UNCERTAIN). Every file is written once, exclusively, 0600,
under the operator's private `data/` root (git-ignored), as all S41-S51 artifacts.
"""

from __future__ import annotations

from datetime import datetime
from pathlib import Path
from typing import Any

from s39_p import storage
from s41_p.contracts import require
from s42_p.cloud import utc
from s49.executor import Generation

from aries.contracts import ContractError
from aries.extraction.workflow import file_hash

CLAIM_SCHEMA = "s51-c1v2-f-item-claim-v1"
TRANSPORT_SCHEMA = "s51-c1v2-f-item-transport-started-v1"
RESPONSE_SCHEMA = "s51-c1v2-f-raw-response-v1"
OUTCOME_SCHEMA = "s51-c1v2-f-item-outcome-v1"
SESSION_SCHEMA = "s51-c1v2-f-session-closure-v1"
OUTCOMES = {"SUCCEEDED", "INVALID_RESPONSE", "OPERATIONAL_ERROR"}


def _directory(path: Path) -> Path:
    """Shared campaign directory: created once (0700), never replaced or followed."""
    path = storage.private(path)
    path.mkdir(mode=0o700, exist_ok=True)
    require(path.is_dir() and not path.is_symlink(), "F_REGISTRY_INVALID")
    return path


class Registry:
    def __init__(self, authorization: dict[str, Any]) -> None:
        self.root = storage.private(Path(authorization["registry_directory"]))
        self.items = {item["key"]: item for item in authorization["items"]}
        self.groups: list[list[str]] = authorization["groups"]
        self.max_total_tokens: int = authorization["max_total_tokens"]

    def _item(self, key: str) -> Path:
        require(key in self.items, "F_ITEM_NOT_AUTHORIZED")
        return self.root / "items" / key

    def claimed(self, key: str) -> bool:
        return self._item(key).exists()

    def pending_group(self) -> int | None:
        """First group none of whose items was ever claimed (0-based), else None."""
        for index, group in enumerate(self.groups):
            if not any(self.claimed(key) for key in group):
                return index
        return None

    def reserved_tokens(self) -> int:
        total = 0
        for key in self.items:
            if self.claimed(key):
                claim = storage.unseal(self._item(key) / "claim.json")
                total += claim["prompt_tokens"] + claim["output_reserve_tokens"]
        return total

    def claim(
        self,
        key: str,
        *,
        session_id: str,
        request_sha256: str,
        prompt_tokens: int,
        output_reserve_tokens: int,
    ) -> None:
        """Consume the item before transport; a second claim always fails closed."""
        item = self.items.get(key)
        require(item is not None, "F_ITEM_NOT_AUTHORIZED")
        assert item is not None
        require(item["request_sha256"] == request_sha256, "F_REQUEST_NOT_AUTHORIZED")
        require(
            (prompt_tokens, output_reserve_tokens)
            == (item["prompt_tokens"], item["output_reserve_tokens"]),
            "F_TOKEN_COUNT_CHANGED",
        )
        require(not self.claimed(key), "F_ITEM_ALREADY_CLAIMED")
        require(
            self.reserved_tokens() + prompt_tokens + output_reserve_tokens <= self.max_total_tokens,
            "F_TOKEN_BUDGET_EXCEEDED",
        )
        _directory(self.root)
        _directory(self.root / "items")
        try:
            storage.create(self._item(key))
        except ContractError:
            raise ContractError("F_ITEM_ALREADY_CLAIMED") from None
        storage.save(
            self._item(key) / "claim.json",
            {
                "schema": CLAIM_SCHEMA,
                "key": key,
                "session_id": session_id,
                "request_sha256": request_sha256,
                "prompt_tokens": prompt_tokens,
                "output_reserve_tokens": output_reserve_tokens,
                "claimed_at": utc().isoformat(),
            },
        )

    def transport_started(self, key: str, session_id: str) -> None:
        storage.save(
            self._item(key) / "transport.json",
            {
                "schema": TRANSPORT_SCHEMA,
                "key": key,
                "session_id": session_id,
                "at": utc().isoformat(),
            },
        )

    def retain(self, key: str, generation: Generation) -> str:
        """The raw response (`final`) with its usage and duration; reasoning never exists
        here (S49 returns only `final`). Returns the file hash for the outcome."""
        path = self._item(key) / "response.json"
        storage.save(
            path,
            {
                "schema": RESPONSE_SCHEMA,
                "key": key,
                "request_sha256": generation.request_sha256,
                "provenance": generation.provenance,
                "endpoint_sent": generation.endpoint_sent,
                "final": generation.final,
                "usage": generation.usage,
                "duration_seconds": generation.duration_seconds,
            },
        )
        return file_hash(path)

    def finish(
        self,
        key: str,
        *,
        session_id: str,
        status: str,
        reason: str | None,
        usage: dict[str, Any] | None,
        response_sha256: str | None,
        started: datetime,
    ) -> None:
        require(status in OUTCOMES, "F_OUTCOME_INVALID")
        storage.save(
            self._item(key) / "outcome.json",
            {
                "schema": OUTCOME_SCHEMA,
                "key": key,
                "session_id": session_id,
                "status": status,
                "reason": reason,
                "usage": usage,
                "response_sha256": response_sha256,
                "started_at": started.isoformat(),
                "finished_at": utc().isoformat(),
                "retry": 0,
                "fallback": False,
            },
        )

    def state(self, key: str) -> str:
        """Where an interrupted item stopped; every state after NOT_CLAIMED is consumed.

        NOT_CLAIMED; CLAIMED (no transport mark); UNCERTAIN (transport marked, no
        response: it may or may not have reached the model); RESPONSE_RETAINED (raw
        response kept, outcome not written: the parser can be reapplied offline);
        or the recorded outcome.
        """
        path = self._item(key)
        if not path.exists():
            return "NOT_CLAIMED"
        if (path / "outcome.json").exists():
            return str(storage.unseal(path / "outcome.json")["status"])
        if (path / "response.json").exists():
            return "RESPONSE_RETAINED"
        return "UNCERTAIN" if (path / "transport.json").exists() else "CLAIMED"

    def close_session(self, session_id: str, value: dict[str, Any]) -> None:
        _directory(self.root)
        _directory(self.root / "sessions")
        storage.save(
            self.root / "sessions" / f"{session_id}.json",
            {"schema": SESSION_SCHEMA, "session_id": session_id, **value},
        )
