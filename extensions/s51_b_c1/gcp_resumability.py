"""Governed document-boundary continuity for separately supervised GCP LIVE sessions."""

from __future__ import annotations

from collections.abc import Callable
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, cast

from s39_p.storage import create, hashes, private, save, unseal
from s42_p.cloud import GCloud, firewall_fingerprint, identity
from s42_p.watchdog import validate_lease
from s49.executor import Executor

from aries.classification.contracts import instant_from_json
from aries.contracts import ContractError
from aries.preprocessing.contracts import fingerprint

from .authorization import (
    GCP_AUTHORIZATION_SCHEMA,
    _selected,
    validate_gcp_authorization,
    validate_gcp_execution_authorization,
)
from .c1v2_protocol import parse, request
from .gcp_runtime import validate_gcp_runtime_evidence, verify_gcp_runtime
from .ledger import FINAL_STATES, BatchAttemptLedger
from .resumability import (
    CHECKPOINT_SCHEMA,
    _attempts_for,
    _checkpoint_name,
    _session_id,
    _validate_document_checkpoint,
)
from .runner import (
    RequestBuilder,
    ResponseParser,
    TokenPreflight,
    _operational_preflight,
    _run_document,
    runner_implementation,
)

MANIFEST_SCHEMA = "s51-protocol-a-c1-gcp-resumable-manifest-v1"
INTENT_SCHEMA = "s51-protocol-a-c1-gcp-increment-intent-v1"
SCIENTIFIC_RECEIPT_SCHEMA = "s51-protocol-a-c1-gcp-scientific-receipt-v1"
READBACK_SCHEMA = "s51-protocol-a-c1-gcp-shutdown-readback-v1"
TERMINAL_RECEIPT_SCHEMA = "s51-protocol-a-c1-gcp-terminal-receipt-v1"
SUPERVISION_EVIDENCE_SCHEMA = "s51-protocol-a-c1-gcp-supervision-evidence-v1"


def _load_prerequisites(
    corpus: dict[str, Any],
    authorization: dict[str, Any],
    local_authorization_path: Path,
    gcp_rights_path: Path,
    now: datetime,
) -> tuple[dict[str, Any], dict[str, Any]]:
    if authorization.get("schema") != GCP_AUTHORIZATION_SCHEMA:
        raise ContractError("S51_C1_GCP_RESUMABILITY_REQUIRES_V2")
    local = unseal(private(local_authorization_path))
    rights = unseal(private(gcp_rights_path))
    validate_gcp_authorization(
        corpus,
        local,
        rights,
        authorization,
        now,
        require_executable_scope=True,
    )
    return local, rights


def _initialize(
    root: Path,
    corpus: dict[str, Any],
    authorization: dict[str, Any],
    local: dict[str, Any],
    rights: dict[str, Any],
    observed_at: datetime,
) -> None:
    if root.exists():
        return
    create(root)
    create(root / "checkpoints")
    create(root / "sessions")
    producer = runner_implementation()
    manifest = {
        "schema": MANIFEST_SCHEMA,
        "created_at_utc": observed_at.isoformat(),
        "corpus_sha256": fingerprint(corpus),
        "authorization_sha256": fingerprint(authorization),
        "local_authorization_sha256": fingerprint(local),
        "rights_supplement_sha256": fingerprint(rights),
        "document_order": [row["candidate"]["example_id"] for row in _selected(corpus)],
        "producer": producer,
        "producer_sha256": fingerprint(producer),
        "checkpoint_boundary": "COMPLETED_DOCUMENT",
        "documents_per_session": 1,
        "execution_environment": "GCP_PRIVATE_VM_ACADEMIC",
        "max_calls_per_session": authorization["max_calls_per_session"],
        "max_tokens_per_session": authorization["max_tokens_per_session"],
        "max_attempts_aggregated": authorization["max_attempts_aggregated"],
        "max_total_tokens": authorization["max_total_tokens"],
        "retry": 0,
        "fallback": False,
        "test_only": False,
    }
    save(root / "authorization.json", authorization)
    save(root / "local-authorization.json", local)
    save(root / "gcp-rights.json", rights)
    save(root / "manifest.json", manifest)


def _science_receipt(
    session_dir: Path,
    checkpoint: dict[str, Any],
    execution: dict[str, Any],
    runtime: dict[str, Any],
) -> dict[str, Any]:
    receipt = unseal(session_dir / "scientific-receipt.json")
    if (
        receipt.get("schema") != SCIENTIFIC_RECEIPT_SCHEMA
        or receipt.get("session_id") != execution["session_id"]
        or receipt.get("checkpoint_sha256") != fingerprint(checkpoint)
        or receipt.get("execution_authorization_sha256") != fingerprint(execution)
        or receipt.get("runtime_evidence_sha256") != fingerprint(runtime)
        or receipt.get("scientific_status") != "CHECKPOINT_SEALED"
        or receipt.get("shutdown_status") != "PENDING_INDEPENDENT_CONFIRMATION"
        or receipt.get("retry") != 0
        or receipt.get("fallback") is not False
    ):
        raise ContractError("S51_C1_GCP_SCIENTIFIC_RECEIPT_INVALID")
    return cast(dict[str, Any], receipt)


def _terminal_receipt(
    session_dir: Path,
    execution: dict[str, Any],
    checkpoint: dict[str, Any],
) -> dict[str, Any]:
    readback = unseal(session_dir / "shutdown-readback.json")
    supervision = unseal(session_dir / "supervision-evidence.json")
    receipt = unseal(session_dir / "terminal-receipt.json")
    if (
        not _valid_readback(readback, execution)
        or not _valid_supervision_evidence(supervision, execution)
        or receipt.get("schema") != TERMINAL_RECEIPT_SCHEMA
        or receipt.get("session_id") != execution["session_id"]
        or receipt.get("checkpoint_sha256") != fingerprint(checkpoint)
        or receipt.get("execution_authorization_sha256") != fingerprint(execution)
        or receipt.get("shutdown_readback_sha256") != fingerprint(readback)
        or receipt.get("supervision_evidence_sha256") != fingerprint(supervision)
        or receipt.get("status") != "TERMINATED"
        or receipt.get("retry") != 0
        or receipt.get("fallback") is not False
    ):
        raise ContractError("S51_C1_GCP_TERMINAL_RECEIPT_INVALID")
    return cast(dict[str, Any], receipt)


def _valid_supervision_evidence(evidence: dict[str, Any], execution: dict[str, Any]) -> bool:
    lease_sha256 = execution["watchdog_lease_sha256"]
    lease = evidence.get("lease")
    claim = evidence.get("start_intent")
    done = evidence.get("done")
    terminal = evidence.get("watchdog_terminal")
    return bool(
        evidence.get("schema") == SUPERVISION_EVIDENCE_SCHEMA
        and evidence.get("session_id") == execution["session_id"]
        and evidence.get("execution_authorization_sha256") == fingerprint(execution)
        and isinstance(evidence.get("source_files"), dict)
        and set(evidence["source_files"])
        == {"lease.json", "start-intent.json", "done.json", "watchdog-terminal.json"}
        and isinstance(lease, dict)
        and fingerprint(lease) == lease_sha256
        and isinstance(claim, dict)
        and claim.get("lease_sha256") == lease_sha256
        and isinstance(done, dict)
        and done.get("lease_sha256") == lease_sha256
        and isinstance(terminal, dict)
        and terminal.get("schema") == "s42-watchdog-terminal-v1"
        and terminal.get("lease_sha256") == lease_sha256
        and terminal.get("status") == "COMPLETED"
        and terminal.get("result") in {"ALREADY_CONFIRMED", "TERMINATED"}
        and terminal.get("code") is None
    )


def _valid_readback(readback: dict[str, Any], execution: dict[str, Any]) -> bool:
    return bool(
        readback.get("schema") == READBACK_SCHEMA
        and readback.get("session_id") == execution["session_id"]
        and readback.get("state") == "TERMINATED"
        and readback.get("pending_operations") == 0
        and readback.get("firewall_sha256") == execution["firewall_sha256"]
        and readback.get("instance_id") == execution["private_destination"]["instance_id"]
        and readback.get("independent") is True
    )


def _reopen(
    root: Path,
    ledger_path: Path,
    corpus: dict[str, Any],
) -> dict[str, Any]:
    root = private(root)
    manifest = unseal(root / "manifest.json")
    authorization = unseal(root / "authorization.json")
    local = unseal(root / "local-authorization.json")
    rights = unseal(root / "gcp-rights.json")
    producer = runner_implementation()
    selected = _selected(corpus)
    order = [row["candidate"]["example_id"] for row in selected]
    created = instant_from_json(manifest.get("created_at_utc"))
    validate_gcp_authorization(
        corpus, local, rights, authorization, created, require_executable_scope=True
    )
    if (
        manifest.get("schema") != MANIFEST_SCHEMA
        or manifest.get("corpus_sha256") != fingerprint(corpus)
        or manifest.get("authorization_sha256") != fingerprint(authorization)
        or manifest.get("local_authorization_sha256") != fingerprint(local)
        or manifest.get("rights_supplement_sha256") != fingerprint(rights)
        or manifest.get("document_order") != order
        or manifest.get("producer") != producer
        or manifest.get("producer_sha256") != fingerprint(producer)
        or manifest.get("documents_per_session") != 1
        or manifest.get("execution_environment") != "GCP_PRIVATE_VM_ACADEMIC"
        or manifest.get("retry") != 0
        or manifest.get("fallback") is not False
        or manifest.get("test_only") is not False
    ):
        raise ContractError("S51_C1_GCP_RESUMABLE_MANIFEST_INVALID")
    ledger = BatchAttemptLedger(
        ledger_path,
        corpus_sha256=manifest["corpus_sha256"],
        max_attempts=manifest["max_attempts_aggregated"],
        max_total_tokens=manifest["max_total_tokens"],
    )
    session_rows = ledger.live_sessions()
    session_directories = {path.name for path in (root / "sessions").iterdir() if path.is_dir()}
    claimed_sessions = {row["session_id"] for row in session_rows}
    missing_sessions = claimed_sessions - session_directories
    if session_directories - claimed_sessions or (
        missing_sessions
        and not (
            len(missing_sessions) == 1
            and session_rows
            and session_rows[-1]["session_id"] in missing_sessions
            and session_rows[-1]["status"] == "OPEN"
        )
    ):
        raise ContractError("S51_C1_GCP_SESSION_MEMBERSHIP_INVALID")
    names = sorted(path.name for path in (root / "checkpoints").glob("*.json"))
    if names != [_checkpoint_name(rank) for rank in range(1, len(names) + 1)]:
        raise ContractError("S51_C1_CHECKPOINT_ORDER_INVALID")
    if len(session_rows) > len(selected) or len(names) > len(session_rows):
        raise ContractError("S51_C1_GCP_SESSION_MEMBERSHIP_INVALID")
    checkpoints: list[dict[str, Any]] = []
    all_attempts: list[dict[str, Any]] = []
    sessions: list[dict[str, Any]] = []
    terminal_pending_ledger = False
    scientific_pending_ledger = False
    previous: str | None = None
    for rank, row in enumerate(session_rows, 1):
        source = selected[rank - 1]
        if row["document_rank"] != rank or row["candidate_id"] != source["candidate"]["example_id"]:
            raise ContractError("S51_C1_GCP_SESSION_ORDER_INVALID")
        session_dir = root / "sessions" / row["session_id"]
        if row["session_id"] in missing_sessions:
            sessions.append({"ledger": row, "intent": None, "execution": None})
            continue
        intent = unseal(session_dir / "intent.json")
        execution = unseal(session_dir / "execution-authorization.json")
        runtime = unseal(session_dir / "runtime-evidence.json")
        validate_gcp_execution_authorization(
            corpus,
            local,
            rights,
            authorization,
            execution,
            instant_from_json(intent["created_at_utc"]),
        )
        validate_gcp_runtime_evidence(runtime, execution)
        if (
            intent.get("schema") != INTENT_SCHEMA
            or intent.get("session_id") != row["session_id"]
            or intent.get("rank") != rank
            or intent.get("candidate_id") != row["candidate_id"]
            or intent.get("execution_authorization_sha256") != fingerprint(execution)
            or intent.get("runtime_evidence_sha256") != fingerprint(runtime)
            or row["execution_authorization_sha256"] != fingerprint(execution)
            or intent.get("retry") != 0
            or intent.get("fallback") is not False
        ):
            raise ContractError("S51_C1_GCP_INCREMENT_INTENT_INVALID")
        checkpoint: dict[str, Any] | None = None
        if rank <= len(names):
            checkpoint = unseal(root / "checkpoints" / names[rank - 1])
            attempts = _validate_document_checkpoint(
                checkpoint,
                source,
                rank,
                corpus_sha256=manifest["corpus_sha256"],
                authorization_sha256=manifest["authorization_sha256"],
                previous_sha256=previous,
            )
            if (
                checkpoint.get("schema") != CHECKPOINT_SCHEMA
                or checkpoint.get("session_id") != row["session_id"]
                or checkpoint.get("execution_authorization_sha256") != fingerprint(execution)
                or checkpoint.get("runtime_evidence_sha256") != fingerprint(runtime)
                or checkpoint.get("executor_mode") != "LIVE"
            ):
                raise ContractError("S51_C1_GCP_CHECKPOINT_INVALID")
            _science_receipt(session_dir, checkpoint, execution, runtime)
            previous = fingerprint(checkpoint)
            checkpoints.append(checkpoint)
            all_attempts.extend(attempts)
        if row["status"] == "OPEN":
            if checkpoint is not None:
                scientific_pending_ledger = True
        elif row["status"] == "CHECKPOINTED":
            if checkpoint is None:
                raise ContractError("S51_C1_GCP_CHECKPOINT_STATE_MISMATCH")
            if (session_dir / "terminal-receipt.json").exists():
                _terminal_receipt(session_dir, execution, checkpoint)
                terminal_pending_ledger = True
        elif row["status"] == "TERMINATED":
            if checkpoint is None:
                raise ContractError("S51_C1_GCP_CHECKPOINT_STATE_MISMATCH")
            _terminal_receipt(session_dir, execution, checkpoint)
        else:
            raise ContractError("S51_C1_GCP_SESSION_STATE_INVALID")
        sessions.append({"ledger": row, "intent": intent, "execution": execution})
    ledger_attempts = ledger.snapshot()["attempts"]
    if ledger_attempts != all_attempts:
        if session_rows and session_rows[-1]["status"] == "OPEN":
            status = "BLOCKED_UNCERTAIN_ATTEMPT"
        else:
            raise ContractError("S51_C1_RESUME_ORPHANED_OR_MISSING_ATTEMPT")
    elif session_rows and session_rows[-1]["status"] == "OPEN":
        status = (
            "SCIENTIFIC_EVIDENCE_PENDING_LEDGER"
            if scientific_pending_ledger
            else "BLOCKED_UNCERTAIN_SESSION"
        )
    elif session_rows and session_rows[-1]["status"] == "CHECKPOINTED":
        status = (
            "FINALIZATION_EVIDENCE_PENDING_LEDGER"
            if terminal_pending_ledger
            else "AWAITING_SHUTDOWN_CONFIRMATION"
        )
    elif len(checkpoints) == len(selected):
        status = "COMPLETE"
    else:
        status = "RESUMABLE"
    return {
        "manifest": manifest,
        "authorization": authorization,
        "checkpoints": checkpoints,
        "sessions": sessions,
        "ledger": ledger.snapshot(),
        "completed_documents": len(checkpoints),
        "next_rank": len(checkpoints) + 1 if len(checkpoints) < len(selected) else None,
        "status": status,
        "live_execution_authorized": False,
        "next_session_requires_new_authorization": status != "COMPLETE",
        "retry": 0,
        "fallback": False,
    }


def run_gcp_live_increment(
    corpus: dict[str, Any],
    authorization: dict[str, Any],
    root: Path,
    ledger_path: Path,
    preflight: TokenPreflight,
    *,
    executor_factory: Callable[[str], Executor],
    execution_authorization_path: Path,
    local_authorization_path: Path,
    gcp_rights_path: Path,
    gcp_session_path: Path,
    request_builder: RequestBuilder = request,
    response_parser: ResponseParser = parse,
    clock: Callable[[], datetime] = lambda: datetime.now(timezone.utc),
) -> dict[str, Any]:
    """Execute exactly the next document inside an already supervised GCP session."""
    observed_at = clock()
    local, rights = _load_prerequisites(
        corpus, authorization, local_authorization_path, gcp_rights_path, observed_at
    )
    execution = unseal(private(execution_authorization_path))
    validate_gcp_execution_authorization(
        corpus, local, rights, authorization, execution, observed_at
    )
    _operational_preflight(preflight)
    runtime = verify_gcp_runtime(execution, gcp_session_path, clock=clock)
    root = private(root)
    _initialize(root, corpus, authorization, local, rights, observed_at)
    state = _reopen(root, ledger_path, corpus)
    if state["status"] not in {"RESUMABLE"}:
        raise ContractError("S51_C1_GCP_RESUME_NOT_ADMISSIBLE")
    rank = state["next_rank"]
    assert isinstance(rank, int)
    source = _selected(corpus)[rank - 1]
    candidate_id = source["candidate"]["example_id"]
    session_id = _session_id(execution["session_id"])
    ledger = BatchAttemptLedger(
        ledger_path,
        corpus_sha256=authorization["corpus_sha256"],
        max_attempts=authorization["max_attempts_aggregated"],
        max_total_tokens=authorization["max_total_tokens"],
    )
    ledger.claim_live_session(session_id, rank, candidate_id, fingerprint(execution))
    session_dir = root / "sessions" / session_id
    create(session_dir)
    save(session_dir / "execution-authorization.json", execution)
    save(session_dir / "runtime-evidence.json", runtime)
    intent = {
        "schema": INTENT_SCHEMA,
        "created_at_utc": observed_at.isoformat(),
        "session_id": session_id,
        "rank": rank,
        "candidate_id": candidate_id,
        "corpus_sha256": fingerprint(corpus),
        "authorization_sha256": fingerprint(authorization),
        "execution_authorization_sha256": fingerprint(execution),
        "runtime_evidence_sha256": fingerprint(runtime),
        "shutdown_plan_sha256": execution["shutdown_plan_sha256"],
        "watchdog_lease_sha256": execution["watchdog_lease_sha256"],
        "documents": 1,
        "retry": 0,
        "fallback": False,
    }
    save(session_dir / "intent.json", intent)
    observations: list[dict[str, Any]] = []
    result = _run_document(
        source,
        rank=rank,
        observed_at=observed_at,
        ledger=ledger,
        authorization=authorization,
        preflight=preflight,
        executor_factory=executor_factory,
        expected_mode="LIVE",
        execution_authorization=execution,
        initial_runtime_evidence=runtime,
        execution_environment="GCP_PRIVATE_VM_ACADEMIC",
        gcp_session_path=gcp_session_path,
        request_builder=request_builder,
        response_parser=response_parser,
        performance_observer=observations.append,
    )
    attempts = _attempts_for(ledger.snapshot(), candidate_id)
    if not attempts or any(attempt["status"] not in FINAL_STATES for attempt in attempts):
        raise ContractError("S51_C1_DOCUMENT_NOT_TERMINAL")
    previous = fingerprint(state["checkpoints"][-1]) if state["checkpoints"] else None
    checkpoint = {
        "schema": CHECKPOINT_SCHEMA,
        "observed_at_utc": observed_at.isoformat(),
        "session_id": session_id,
        "corpus_sha256": fingerprint(corpus),
        "authorization_sha256": fingerprint(authorization),
        "execution_authorization_sha256": fingerprint(execution),
        "runtime_evidence_sha256": fingerprint(runtime),
        "executor_mode": "LIVE",
        "previous_checkpoint_sha256": previous,
        "result": result,
        "result_sha256": fingerprint(result),
        "attempts": attempts,
        "attempts_sha256": fingerprint({"attempts": attempts}),
        "retry": 0,
        "fallback": False,
    }
    save(root / "checkpoints" / _checkpoint_name(rank), checkpoint)
    scientific = {
        "schema": SCIENTIFIC_RECEIPT_SCHEMA,
        "session_id": session_id,
        "rank": rank,
        "candidate_id": candidate_id,
        "checkpoint_sha256": fingerprint(checkpoint),
        "execution_authorization_sha256": fingerprint(execution),
        "runtime_evidence_sha256": fingerprint(runtime),
        "performance_observations": observations,
        "scientific_status": "CHECKPOINT_SEALED",
        "shutdown_status": "PENDING_INDEPENDENT_CONFIRMATION",
        "retry": 0,
        "fallback": False,
    }
    save(session_dir / "scientific-receipt.json", scientific)
    ledger.mark_live_session_checkpointed(session_id)
    return _reopen(root, ledger_path, corpus)


def finalize_gcp_live_session(
    root: Path,
    ledger_path: Path,
    corpus: dict[str, Any],
    session_id: str,
    supervision_directory: Path,
    *,
    clock: Callable[[], datetime] = lambda: datetime.now(timezone.utc),
) -> dict[str, Any]:
    """Bind an independently confirmed S42 shutdown to one sealed scientific checkpoint."""
    session_id = _session_id(session_id)
    root = private(root)
    state = _reopen(root, ledger_path, corpus)
    ledger = BatchAttemptLedger(
        ledger_path,
        corpus_sha256=state["manifest"]["corpus_sha256"],
        max_attempts=state["manifest"]["max_attempts_aggregated"],
        max_total_tokens=state["manifest"]["max_total_tokens"],
    )
    row = ledger.live_session(session_id)
    if row is None:
        raise ContractError("S51_C1_GCP_SESSION_NOT_FOUND")
    if row["status"] == "TERMINATED":
        return state
    if row["status"] == "OPEN" and state["status"] == "SCIENTIFIC_EVIDENCE_PENDING_LEDGER":
        ledger.mark_live_session_checkpointed(session_id)
        state = _reopen(root, ledger_path, corpus)
        row = ledger.live_session(session_id)
        assert row is not None
    if (
        row["status"] == "CHECKPOINTED"
        and state["status"] == "FINALIZATION_EVIDENCE_PENDING_LEDGER"
    ):
        ledger.mark_live_session_terminated(session_id)
        return _reopen(root, ledger_path, corpus)
    if row["status"] != "CHECKPOINTED" or state["status"] != "AWAITING_SHUTDOWN_CONFIRMATION":
        raise ContractError("S51_C1_GCP_SHUTDOWN_NOT_ADMISSIBLE")
    session_dir = root / "sessions" / session_id
    execution = unseal(session_dir / "execution-authorization.json")
    checkpoint = state["checkpoints"][row["document_rank"] - 1]
    supervision = private(supervision_directory)
    lease = unseal(supervision / "lease.json")
    validate_lease(lease, execution["watchdog_lease_sha256"], require_real_cloud=True)
    claim = unseal(supervision / "start-intent.json")
    done = unseal(supervision / "done.json")
    terminal = unseal(supervision / "watchdog-terminal.json")
    if (
        claim.get("lease_sha256") != execution["watchdog_lease_sha256"]
        or done.get("lease_sha256") != execution["watchdog_lease_sha256"]
        or terminal.get("schema") != "s42-watchdog-terminal-v1"
        or terminal.get("lease_sha256") != execution["watchdog_lease_sha256"]
        or terminal.get("status") != "COMPLETED"
        or terminal.get("result") not in {"ALREADY_CONFIRMED", "TERMINATED"}
        or terminal.get("code") is not None
    ):
        raise ContractError("S51_C1_GCP_SHUTDOWN_EVIDENCE_INVALID")
    supervision_evidence = {
        "schema": SUPERVISION_EVIDENCE_SCHEMA,
        "session_id": session_id,
        "execution_authorization_sha256": fingerprint(execution),
        "source_files": hashes(
            supervision,
            ("lease.json", "start-intent.json", "done.json", "watchdog-terminal.json"),
        ),
        "lease": lease,
        "start_intent": claim,
        "done": done,
        "watchdog_terminal": terminal,
    }
    if not _valid_supervision_evidence(supervision_evidence, execution):
        raise ContractError("S51_C1_GCP_SHUTDOWN_EVIDENCE_INVALID")
    save(session_dir / "supervision-evidence.json", supervision_evidence)
    readback_path = session_dir / "shutdown-readback.json"
    if readback_path.exists():
        readback = unseal(readback_path)
        if not _valid_readback(readback, execution):
            raise ContractError("S51_C1_GCP_SHUTDOWN_UNCONFIRMED")
    else:
        cloud = GCloud()
        instance = cloud.describe(30)
        operations = cloud.operations(30)
        firewall = firewall_fingerprint(cloud.firewall(30))
        if (
            identity(instance) != "TERMINATED"
            or operations
            or firewall != execution["firewall_sha256"]
        ):
            raise ContractError("S51_C1_GCP_SHUTDOWN_UNCONFIRMED")
        readback = {
            "schema": READBACK_SCHEMA,
            "observed_at_utc": clock().isoformat(),
            "session_id": session_id,
            "state": "TERMINATED",
            "pending_operations": 0,
            "firewall_sha256": firewall,
            "instance_id": execution["private_destination"]["instance_id"],
            "independent": True,
        }
        save(readback_path, readback)
    terminal_receipt = {
        "schema": TERMINAL_RECEIPT_SCHEMA,
        "session_id": session_id,
        "checkpoint_sha256": fingerprint(checkpoint),
        "execution_authorization_sha256": fingerprint(execution),
        "shutdown_readback_sha256": fingerprint(readback),
        "supervision_evidence_sha256": fingerprint(supervision_evidence),
        "status": "TERMINATED",
        "retry": 0,
        "fallback": False,
    }
    save(session_dir / "terminal-receipt.json", terminal_receipt)
    ledger.mark_live_session_terminated(session_id)
    return _reopen(root, ledger_path, corpus)


def reopen_gcp_live_resumable(
    root: Path, ledger_path: Path, corpus: dict[str, Any]
) -> dict[str, Any]:
    """Reopen scientific and operational continuity without cloud or executor calls."""
    return _reopen(root, ledger_path, corpus)
