"""TEST_ONLY document-boundary checkpoints for governed C1 batches."""

from __future__ import annotations

from collections.abc import Callable
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from s39_p.storage import create, private, save, unseal
from s49.executor import Executor

from aries.classification.contracts import instant_from_json
from aries.contracts import ContractError
from aries.preprocessing import PreparedDocument
from aries.preprocessing.contracts import fingerprint

from .authorization import _selected, validate_c1_authorization
from .ledger import FINAL_STATES, STAGES, BatchAttemptLedger
from .runner import (
    RequestBuilder,
    ResponseParser,
    TokenPreflight,
    _expected_ledger_status,
    _run_document,
    parse,
    request,
    runner_implementation,
)

MANIFEST_SCHEMA = "s51-protocol-a-c1-resumable-manifest-v1"
CHECKPOINT_SCHEMA = "s51-protocol-a-c1-document-checkpoint-v1"
SESSION_SCHEMA = "s51-protocol-a-c1-increment-receipt-v1"


def _session_id(value: str) -> str:
    if (
        not value
        or len(value) > 96
        or any(
            character not in "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789-_"
            for character in value
        )
    ):
        raise ContractError("S51_C1_SESSION_ID_INVALID")
    return value


def _checkpoint_name(rank: int) -> str:
    return f"{rank:04d}.json"


def _identity(source: dict[str, Any], rank: int) -> dict[str, Any]:
    document = PreparedDocument.from_mapping(source["prepared"])
    return {
        "rank": rank,
        "candidate_id": source["candidate"]["example_id"],
        "document_id": document.source_document_id,
        "document_version": document.source_document_version,
        "prepared_id": document.prepared_id,
        "prepared_sha256": document.output_sha256,
        "content_sha256": document.content_sha256,
    }


def _attempts_for(snapshot: dict[str, Any], candidate_id: str) -> list[dict[str, Any]]:
    return [row for row in snapshot["attempts"] if row["candidate_id"] == candidate_id]


def _validate_document_checkpoint(
    checkpoint: dict[str, Any],
    source: dict[str, Any],
    rank: int,
    *,
    corpus_sha256: str,
    authorization_sha256: str,
    previous_sha256: str | None,
) -> list[dict[str, Any]]:
    result = checkpoint.get("result")
    attempts = checkpoint.get("attempts")
    if (
        checkpoint.get("schema") != CHECKPOINT_SCHEMA
        or checkpoint.get("corpus_sha256") != corpus_sha256
        or checkpoint.get("authorization_sha256") != authorization_sha256
        or checkpoint.get("previous_checkpoint_sha256") != previous_sha256
        or not isinstance(result, dict)
        or not isinstance(attempts, list)
        or checkpoint.get("result_sha256") != fingerprint(result)
        or checkpoint.get("attempts_sha256") != fingerprint({"attempts": attempts})
    ):
        raise ContractError("S51_C1_CHECKPOINT_INTEGRITY")
    expected_identity = _identity(source, rank)
    if any(result.get(key) != value for key, value in expected_identity.items()):
        raise ContractError("S51_C1_CHECKPOINT_DOCUMENT_MISMATCH")
    stages = result.get("stages")
    if not isinstance(stages, dict) or set(stages) != set(STAGES):
        raise ContractError("S51_C1_CHECKPOINT_STAGE_SET_INVALID")
    by_agent: dict[str, dict[str, Any]] = {}
    for attempt in attempts:
        if (
            not isinstance(attempt, dict)
            or attempt.get("candidate_id") != expected_identity["candidate_id"]
            or attempt.get("agent") not in STAGES
            or attempt.get("status") not in FINAL_STATES
            or attempt["agent"] in by_agent
        ):
            raise ContractError("S51_C1_CHECKPOINT_ATTEMPT_INVALID")
        by_agent[attempt["agent"]] = attempt
    for stage in STAGES:
        stage_result = stages[stage]
        if not isinstance(stage_result, dict):
            raise ContractError("S51_C1_CHECKPOINT_STAGE_INVALID")
        expected_status = _expected_ledger_status(stage_result)
        if expected_status == "INVALID":
            raise ContractError("S51_C1_CHECKPOINT_STAGE_INVALID")
        attempt = by_agent.get(stage)
        if expected_status is None:
            if attempt is not None:
                raise ContractError("S51_C1_CHECKPOINT_UNEXPECTED_ATTEMPT")
            continue
        if attempt is None or attempt["status"] != expected_status:
            raise ContractError("S51_C1_CHECKPOINT_ATTEMPT_MISMATCH")
        evidence = stage_result.get("preflight")
        if (
            not isinstance(evidence, dict)
            or evidence.get("prompt_tokens") != attempt["prompt_tokens"]
            or evidence.get("output_reserve_tokens") != attempt["output_reserve_tokens"]
        ):
            raise ContractError("S51_C1_CHECKPOINT_BUDGET_MISMATCH")
        usage = stage_result.get("usage")
        actual = usage.get("total_tokens") if isinstance(usage, dict) else 0
        if expected_status == "SUCCESS" and actual != (attempt["actual_total_tokens"] or 0):
            raise ContractError("S51_C1_CHECKPOINT_USAGE_MISMATCH")
    return attempts


def _reopen(
    root: Path, ledger_path: Path, corpus: dict[str, Any]
) -> tuple[dict[str, Any], dict[str, Any], list[dict[str, Any]], BatchAttemptLedger]:
    root = private(root)
    manifest = unseal(root / "manifest.json")
    authorization = unseal(root / "authorization.json")
    producer = runner_implementation()
    selected = _selected(corpus)
    order = [row["candidate"]["example_id"] for row in selected]
    if (
        manifest.get("schema") != MANIFEST_SCHEMA
        or manifest.get("test_only") is not True
        or manifest.get("corpus_sha256") != fingerprint(corpus)
        or manifest.get("authorization_sha256") != fingerprint(authorization)
        or manifest.get("document_order") != order
        or manifest.get("producer") != producer
        or manifest.get("producer_sha256") != fingerprint(producer)
    ):
        raise ContractError("S51_C1_RESUMABLE_MANIFEST_INVALID")
    validate_c1_authorization(corpus, authorization, instant_from_json(manifest["created_at_utc"]))
    ledger = BatchAttemptLedger(
        ledger_path,
        corpus_sha256=manifest["corpus_sha256"],
        max_attempts=authorization["max_attempts_aggregated"],
        max_total_tokens=authorization["max_total_tokens"],
    )
    checkpoint_dir = root / "checkpoints"
    names = sorted(path.name for path in checkpoint_dir.glob("*.json"))
    expected_names = [_checkpoint_name(rank) for rank in range(1, len(names) + 1)]
    if names != expected_names or len(names) > len(selected):
        raise ContractError("S51_C1_CHECKPOINT_ORDER_INVALID")
    checkpoints: list[dict[str, Any]] = []
    all_attempts: list[dict[str, Any]] = []
    previous: str | None = None
    for rank, (name, source) in enumerate(zip(names, selected, strict=False), 1):
        checkpoint = unseal(checkpoint_dir / name)
        all_attempts.extend(
            _validate_document_checkpoint(
                checkpoint,
                source,
                rank,
                corpus_sha256=manifest["corpus_sha256"],
                authorization_sha256=manifest["authorization_sha256"],
                previous_sha256=previous,
            )
        )
        previous = fingerprint(checkpoint)
        checkpoints.append(checkpoint)
    if ledger.snapshot()["attempts"] != all_attempts:
        raise ContractError("S51_C1_RESUME_ORPHANED_OR_MISSING_ATTEMPT")
    return manifest, authorization, checkpoints, ledger


def _session_receipts(root: Path, checkpoints: list[dict[str, Any]]) -> list[dict[str, Any]]:
    sessions = [unseal(path) for path in sorted((private(root) / "sessions").glob("*.json"))]
    by_session: dict[str, list[dict[str, Any]]] = {}
    for checkpoint in checkpoints:
        session_id = checkpoint.get("session_id")
        if not isinstance(session_id, str):
            raise ContractError("S51_C1_INCREMENT_RECEIPT_INVALID")
        by_session.setdefault(session_id, []).append(checkpoint)
    receipts: dict[str, dict[str, Any]] = {}
    for receipt in sessions:
        session_id = receipt.get("session_id")
        if (
            receipt.get("schema") != SESSION_SCHEMA
            or not isinstance(session_id, str)
            or session_id in receipts
            or receipt.get("test_only") is not True
            or receipt.get("live_execution_authorized") is not False
            or receipt.get("retry") != 0
            or receipt.get("fallback") is not False
        ):
            raise ContractError("S51_C1_INCREMENT_RECEIPT_INVALID")
        receipts[session_id] = receipt
    if set(receipts) != set(by_session):
        raise ContractError("S51_C1_INCREMENT_RECEIPT_MISSING")
    for session_id, values in by_session.items():
        receipt = receipts[session_id]
        ranks = [value["result"]["rank"] for value in values]
        if (
            receipt.get("documents_completed") != len(values)
            or receipt.get("first_rank") != min(ranks)
            or receipt.get("last_rank") != max(ranks)
            or receipt.get("checkpoint_sha256") != [fingerprint(value) for value in values]
        ):
            raise ContractError("S51_C1_INCREMENT_RECEIPT_MISMATCH")
    return sessions


def run_test_only_increment(
    corpus: dict[str, Any],
    authorization: dict[str, Any],
    root: Path,
    ledger_path: Path,
    preflight: TokenPreflight,
    *,
    executor_factory: Callable[[str], Executor],
    session_id: str,
    max_documents: int,
    request_builder: RequestBuilder = request,
    response_parser: ResponseParser = parse,
    clock: Callable[[], datetime] = lambda: datetime.now(timezone.utc),
) -> dict[str, Any]:
    """Run the next contiguous TEST_ONLY documents and seal each before advancing."""
    session_id = _session_id(session_id)
    if type(max_documents) is not int or not 1 <= max_documents <= 23:
        raise ContractError("S51_C1_INCREMENT_SIZE_INVALID")
    observed_at = clock()
    validate_c1_authorization(corpus, authorization, observed_at)
    root = private(root)
    selected = _selected(corpus)
    if not root.exists():
        create(root)
        create(root / "checkpoints")
        create(root / "sessions")
        producer = runner_implementation()
        manifest = {
            "schema": MANIFEST_SCHEMA,
            "created_at_utc": observed_at.isoformat(),
            "corpus_sha256": fingerprint(corpus),
            "authorization_sha256": fingerprint(authorization),
            "document_order": [row["candidate"]["example_id"] for row in selected],
            "producer": producer,
            "producer_sha256": fingerprint(producer),
            "checkpoint_boundary": "COMPLETED_DOCUMENT",
            "retry": 0,
            "fallback": False,
            "test_only": True,
            "live_execution_authorized": False,
        }
        save(root / "authorization.json", authorization)
        save(root / "manifest.json", manifest)
    manifest, stored_authorization, checkpoints, ledger = _reopen(root, ledger_path, corpus)
    if stored_authorization != authorization:
        raise ContractError("S51_C1_RESUMABLE_AUTHORIZATION_CHANGED")
    if checkpoints:
        _session_receipts(root, checkpoints)
    session_path = root / "sessions" / f"{session_id}.json"
    if session_path.exists():
        raise ContractError("S51_C1_INCREMENT_ALREADY_EXISTS")
    start = len(checkpoints)
    stop = min(start + max_documents, len(selected))
    written: list[dict[str, Any]] = []
    observations: list[dict[str, Any]] = []
    previous = fingerprint(checkpoints[-1]) if checkpoints else None
    for rank in range(start + 1, stop + 1):
        source = selected[rank - 1]
        row = _run_document(
            source,
            rank=rank,
            observed_at=observed_at,
            ledger=ledger,
            authorization=authorization,
            preflight=preflight,
            executor_factory=executor_factory,
            expected_mode="SIMULATED",
            execution_authorization=None,
            initial_runtime_evidence=None,
            execution_environment="LOCAL_PRIVATE_ACADEMIC",
            gcp_session_path=None,
            request_builder=request_builder,
            response_parser=response_parser,
            performance_observer=observations.append,
        )
        attempts = _attempts_for(ledger.snapshot(), row["candidate_id"])
        if any(attempt["status"] not in FINAL_STATES for attempt in attempts):
            raise ContractError("S51_C1_DOCUMENT_NOT_TERMINAL")
        checkpoint = {
            "schema": CHECKPOINT_SCHEMA,
            "observed_at_utc": observed_at.isoformat(),
            "session_id": session_id,
            "corpus_sha256": manifest["corpus_sha256"],
            "authorization_sha256": manifest["authorization_sha256"],
            "previous_checkpoint_sha256": previous,
            "result": row,
            "result_sha256": fingerprint(row),
            "attempts": attempts,
            "attempts_sha256": fingerprint({"attempts": attempts}),
            "retry": 0,
            "fallback": False,
        }
        save(root / "checkpoints" / _checkpoint_name(rank), checkpoint)
        previous = fingerprint(checkpoint)
        written.append(checkpoint)
    _, _, reopened, ledger = _reopen(root, ledger_path, corpus)
    receipt = {
        "schema": SESSION_SCHEMA,
        "session_id": session_id,
        "observed_at_utc": observed_at.isoformat(),
        "corpus_sha256": manifest["corpus_sha256"],
        "authorization_sha256": manifest["authorization_sha256"],
        "first_rank": start + 1 if written else None,
        "last_rank": start + len(written) if written else None,
        "documents_completed": len(written),
        "checkpoint_sha256": [fingerprint(value) for value in written],
        "performance_observations": observations,
        "ledger_sha256": fingerprint(ledger.snapshot()),
        "next_rank": len(reopened) + 1 if len(reopened) < len(selected) else None,
        "batch_complete": len(reopened) == len(selected),
        "retry": 0,
        "fallback": False,
        "test_only": True,
        "live_execution_authorized": False,
    }
    save(session_path, receipt)
    return reopen_resumable(root, ledger_path, corpus)


def reopen_resumable(root: Path, ledger_path: Path, corpus: dict[str, Any]) -> dict[str, Any]:
    """Reopen checkpoints without invoking an executor or changing the ledger."""
    manifest, authorization, checkpoints, ledger = _reopen(root, ledger_path, corpus)
    sessions = _session_receipts(root, checkpoints)
    return {
        "manifest": manifest,
        "authorization": authorization,
        "checkpoints": checkpoints,
        "sessions": sessions,
        "ledger": ledger.snapshot(),
        "completed_documents": len(checkpoints),
        "next_rank": len(checkpoints) + 1
        if len(checkpoints) < len(manifest["document_order"])
        else None,
        "status": "COMPLETE"
        if len(checkpoints) == len(manifest["document_order"])
        else "RESUMABLE",
        "test_only": True,
        "live_execution_authorized": False,
    }
