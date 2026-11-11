"""Offline proofs for document-boundary continuity across synthetic GCP sessions."""

from __future__ import annotations

import json
import sys
from dataclasses import asdict, replace
from datetime import datetime, timedelta
from pathlib import Path
from threading import Barrier
from typing import Any
from unittest.mock import patch

import pytest

# CI runs with PYTHONPATH=src; do not depend on collection order for these paths.
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "extensions"))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "experimental"))

from s39_p.storage import save, unseal
from s42_p.cloud import INSTANCE_ID, RESOURCE
from s49.executor import Generation, LiveExecutor, SimulatedExecutor
from s49.protocol import http_payload
from s49.protocol import request as s49_request
from s51_b_c1.c1v2_protocol import PROTOCOL as C1V2_PROTOCOL
from s51_b_c1.gcp_resumability import (
    finalize_gcp_live_session,
    reopen_gcp_live_resumable,
    run_gcp_live_increment,
)
from s51_b_c1.ledger import BatchAttemptLedger
from test_s51_a import request_data as request_data
from test_s51_a_v2 import v2 as v2
from test_s51_b_c1 import (
    FixedPreflight,
    _authorization,
    _gcp_authorization,
    _gcp_execution,
    _gcp_rights,
    _gcp_runtime_evidence,
)
from test_s51_b_c1 import authored_corpus as authored_corpus

from aries.contracts import ContractError
from aries.preprocessing.contracts import fingerprint


class AuthoredLiveExecutor:
    """Authored replies in the format each C1-v2 prompt teaches; no model."""

    mode = "LIVE"

    def __init__(self, agent: str) -> None:
        self.inner = SimulatedExecutor(agent=agent)

    def invoke(self, request: dict[str, Any], document: Any) -> Generation:
        if request.get("protocol") == C1V2_PROTOCOL:
            # The S43 lexical fixture decides the label; C1-v2 A05 answers directly.
            wrapped = self.inner.invoke(
                s49_request("classification", document, {"chunks": []}, {}), document
            )
            value = replace(
                wrapped,
                final=json.dumps(json.loads(wrapped.final)["result"]),
                request_sha256=fingerprint(http_payload(request, document)),
            )
        else:
            value = self.inner.invoke(request, document)
        return replace(
            value,
            provenance="LIVE",
            usage={"prompt_tokens": 10, "completion_tokens": 1, "total_tokens": 11},
            endpoint_sent=True,
        )


class TerminatedCloud:
    provenance = "GCP_ADMINISTRATIVE"

    def describe(self, timeout: int) -> dict[str, Any]:
        del timeout
        return {
            "id": INSTANCE_ID,
            "name": "aries-llm-dev",
            "status": "TERMINATED",
            "zone": "https://www.googleapis.com/compute/v1/projects/aries-llm/zones/us-central1-a",
            "selfLink": RESOURCE,
        }

    def operations(self, timeout: int) -> list[dict[str, Any]]:
        del timeout
        return []

    def firewall(self, timeout: int) -> list[dict[str, Any]]:
        del timeout
        return []


def _session_material(
    frozen: dict[str, Any],
    now: datetime,
    root: Path,
    index: int,
) -> tuple[dict[str, Any], dict[str, Any], dict[str, Any], dict[str, Path]]:
    local_path, rights_path = root / "local.json", root / "rights.json"
    local = unseal(local_path) if local_path.exists() else _authorization(frozen, now)
    rights = unseal(rights_path) if rights_path.exists() else _gcp_rights(frozen)
    authorization = _gcp_authorization(frozen, local, rights, now)
    execution = _gcp_execution(frozen, authorization, rights, now)
    execution["session_id"] = f"s51-c1-authored-gcp-session-{index:02d}"
    execution["reference"] = f"S51-C1-GCP-EXECUTION-AUTHORED-{index:02d}"
    execution["challenge_sha256"] = fingerprint({"session_index": index})
    lease = {
        "resource": RESOURCE,
        "instance_id": INSTANCE_ID,
        "provenance": "GCP_ADMINISTRATIVE",
        "config_sha256": "a" * 64,
        "plan_sha256": execution["shutdown_plan_sha256"],
        "stop_at": (now + timedelta(minutes=10)).isoformat(),
        "finish_at": (now + timedelta(minutes=15)).isoformat(),
    }
    execution["watchdog_lease_sha256"] = fingerprint(lease)
    runtime = _gcp_runtime_evidence(execution)
    paths = {
        "local": local_path,
        "rights": rights_path,
        "execution": root / f"execution-{index:02d}.json",
        "session": root / f"session-{index:02d}.json",
        "supervision": root / f"supervision-{index:02d}",
    }
    for path, value in (
        (paths["local"], local),
        (paths["rights"], rights),
        (paths["execution"], execution),
    ):
        if not path.exists():
            save(path, value)
    paths["supervision"].mkdir(exist_ok=True)
    artifacts = {
        "lease.json": lease,
        "start-intent.json": {"lease_sha256": fingerprint(lease), "at": now.isoformat()},
        "done.json": {"lease_sha256": fingerprint(lease), "confirmed_at": now.isoformat()},
        "watchdog-terminal.json": {
            "schema": "s42-watchdog-terminal-v1",
            "lease_sha256": fingerprint(lease),
            "status": "COMPLETED",
            "result": "ALREADY_CONFIRMED",
            "code": None,
        },
    }
    for name, value in artifacts.items():
        target = paths["supervision"] / name
        if not target.exists():
            save(target, value)
    return authorization, execution, runtime, paths


def _run(
    frozen: dict[str, Any],
    now: datetime,
    root: Path,
    output: Path,
    database: Path,
    index: int,
) -> tuple[dict[str, Any], dict[str, Any], dict[str, Path]]:
    authorization, execution, runtime, paths = _session_material(frozen, now, root, index)
    with (
        patch("s51_b_c1.gcp_resumability._operational_preflight"),
        patch("s51_b_c1.runner._operational_preflight"),
        patch("s51_b_c1.gcp_resumability.verify_gcp_runtime", return_value=runtime),
        patch("s51_b_c1.runner.verify_gcp_runtime", return_value=runtime),
    ):
        result = run_gcp_live_increment(
            frozen,
            authorization,
            output,
            database,
            FixedPreflight(),
            executor_factory=AuthoredLiveExecutor,
            execution_authorization_path=paths["execution"],
            local_authorization_path=paths["local"],
            gcp_rights_path=paths["rights"],
            gcp_session_path=paths["session"],
            clock=lambda: now,
        )
    assert result["status"] == "AWAITING_SHUTDOWN_CONFIRMATION"
    return result, execution, paths


def _finalize(
    frozen: dict[str, Any],
    output: Path,
    database: Path,
    execution: dict[str, Any],
    paths: dict[str, Path],
    now: datetime,
) -> dict[str, Any]:
    with (
        patch("s51_b_c1.gcp_resumability.GCloud", return_value=TerminatedCloud()),
        patch(
            "s51_b_c1.gcp_resumability.firewall_fingerprint",
            return_value=execution["firewall_sha256"],
        ),
    ):
        return finalize_gcp_live_session(
            output,
            database,
            frozen,
            execution["session_id"],
            paths["supervision"],
            clock=lambda: now,
        )


def test_two_consecutive_live_sessions_preserve_contiguous_order(authored_corpus) -> None:
    frozen, now, root = authored_corpus
    output, database = root / "live-resume", root / "live-resume.db"
    first, execution, paths = _run(frozen, now, root, output, database, 1)
    assert first["next_rank"] == 2
    first = _finalize(frozen, output, database, execution, paths, now)
    assert first["status"] == "RESUMABLE"
    second, execution, paths = _run(frozen, now, root, output, database, 2)
    assert second["next_rank"] == 3
    second = _finalize(frozen, output, database, execution, paths, now)
    assert second["status"] == "RESUMABLE"
    assert [row["result"]["rank"] for row in second["checkpoints"]] == [1, 2]
    assert all(row["ledger"]["status"] == "TERMINATED" for row in second["sessions"])


def test_next_session_is_blocked_until_independent_shutdown(authored_corpus) -> None:
    frozen, now, root = authored_corpus
    output, database = root / "shutdown-pending", root / "shutdown-pending.db"
    _run(frozen, now, root, output, database, 1)
    with pytest.raises(ContractError, match="S51_C1_GCP_RESUME_NOT_ADMISSIBLE"):
        _run(frozen, now, root, output, database, 2)


def test_checkpoint_without_scientific_receipt_is_rejected(authored_corpus) -> None:
    frozen, now, root = authored_corpus
    output, database = root / "receipt-missing", root / "receipt-missing.db"
    result, _, _ = _run(frozen, now, root, output, database, 1)
    session_id = result["sessions"][0]["ledger"]["session_id"]
    (output / "sessions" / session_id / "scientific-receipt.json").unlink()
    with pytest.raises(Exception):
        reopen_gcp_live_resumable(output, database, frozen)


def test_transport_uncertainty_consumes_attempt_and_blocks_resume(authored_corpus) -> None:
    frozen, now, root = authored_corpus
    output, database = root / "transport-uncertain", root / "transport-uncertain.db"
    authorization, _, runtime, paths = _session_material(frozen, now, root, 1)

    class InterruptedLiveExecutor:
        mode = "LIVE"

        def invoke(self, request: dict[str, Any], document: Any) -> Generation:
            del request, document
            raise KeyboardInterrupt

    with (
        patch("s51_b_c1.gcp_resumability._operational_preflight"),
        patch("s51_b_c1.runner._operational_preflight"),
        patch("s51_b_c1.gcp_resumability.verify_gcp_runtime", return_value=runtime),
        patch("s51_b_c1.runner.verify_gcp_runtime", return_value=runtime),
        pytest.raises(KeyboardInterrupt),
    ):
        run_gcp_live_increment(
            frozen,
            authorization,
            output,
            database,
            FixedPreflight(),
            executor_factory=lambda agent: InterruptedLiveExecutor(),
            execution_authorization_path=paths["execution"],
            local_authorization_path=paths["local"],
            gcp_rights_path=paths["rights"],
            gcp_session_path=paths["session"],
            clock=lambda: now,
        )
    reopened = reopen_gcp_live_resumable(output, database, frozen)
    assert reopened["status"] == "BLOCKED_UNCERTAIN_ATTEMPT"
    assert reopened["ledger"]["attempts"][0]["status"] == "TRANSPORT_STARTED"


def test_runtime_or_lease_divergence_fails_closed(authored_corpus) -> None:
    frozen, now, root = authored_corpus
    output, database = root / "identity-divergence", root / "identity-divergence.db"
    authorization, _, runtime, paths = _session_material(frozen, now, root, 1)
    with (
        patch("s51_b_c1.gcp_resumability._operational_preflight"),
        patch(
            "s51_b_c1.gcp_resumability.verify_gcp_runtime",
            side_effect=ContractError("S51_C1_GCP_RUNTIME_EVIDENCE_INVALID"),
        ),
        pytest.raises(ContractError, match="S51_C1_GCP_RUNTIME_EVIDENCE_INVALID"),
    ):
        run_gcp_live_increment(
            frozen,
            authorization,
            output,
            database,
            FixedPreflight(),
            executor_factory=AuthoredLiveExecutor,
            execution_authorization_path=paths["execution"],
            local_authorization_path=paths["local"],
            gcp_rights_path=paths["rights"],
            gcp_session_path=paths["session"],
            clock=lambda: now,
        )
    assert not output.exists()
    assert not database.exists()

    result, execution, paths = _run(frozen, now, root, output, database, 1)
    assert result["status"] == "AWAITING_SHUTDOWN_CONFIRMATION"
    lease = unseal(paths["supervision"] / "lease.json")
    lease["config_sha256"] = "f" * 64
    (paths["supervision"] / "lease.json").unlink()
    save(paths["supervision"] / "lease.json", lease)
    with pytest.raises(ContractError, match="WATCHDOG_LEASE_MISMATCH"):
        _finalize(frozen, output, database, execution, paths, now)


def test_authorization_change_and_partially_consumed_budget_are_enforced(authored_corpus) -> None:
    frozen, now, root = authored_corpus
    output, database = root / "authorization-change", root / "authorization-change.db"
    result, execution, paths = _run(frozen, now, root, output, database, 1)
    _finalize(frozen, output, database, execution, paths, now)
    authorization, _, runtime, changed = _session_material(frozen, now, root, 2)
    authorization["reference"] = "DIFFERENT-SCOPE-AUTHORIZATION"
    with (
        patch("s51_b_c1.gcp_resumability._operational_preflight"),
        patch("s51_b_c1.gcp_resumability.verify_gcp_runtime", return_value=runtime),
        pytest.raises(ContractError),
    ):
        run_gcp_live_increment(
            frozen,
            authorization,
            output,
            database,
            FixedPreflight(),
            executor_factory=AuthoredLiveExecutor,
            execution_authorization_path=changed["execution"],
            local_authorization_path=changed["local"],
            gcp_rights_path=changed["rights"],
            gcp_session_path=changed["session"],
            clock=lambda: now,
        )
    assert result["ledger"]["reserved_tokens"] > 0


def test_concurrent_live_sessions_admit_only_one_session_claim(authored_corpus) -> None:
    frozen, now, root = authored_corpus
    database = root / "session-claim.db"
    ledger = BatchAttemptLedger(
        database,
        corpus_sha256=fingerprint(frozen),
        max_attempts=69,
        max_total_tokens=1_575_382,
    )
    barrier = Barrier(2)

    def compete(index: int) -> str:
        barrier.wait()
        try:
            ledger.claim_live_session(f"session-{index}", 1, "candidate-1", f"{index + 1}" * 64)
            return "CLAIMED"
        except ContractError as error:
            return str(error)

    from concurrent.futures import ThreadPoolExecutor

    with ThreadPoolExecutor(max_workers=2) as pool:
        outcomes = list(pool.map(compete, range(2)))
    assert outcomes.count("CLAIMED") == 1
    assert len(ledger.live_sessions()) == 1


def test_shutdown_error_after_checkpoint_does_not_replay_document(authored_corpus) -> None:
    frozen, now, root = authored_corpus
    output, database = root / "shutdown-error", root / "shutdown-error.db"
    result, execution, paths = _run(frozen, now, root, output, database, 1)
    with (
        patch("s51_b_c1.gcp_resumability.GCloud", return_value=TerminatedCloud()),
        patch("s51_b_c1.gcp_resumability.firewall_fingerprint", return_value="0" * 64),
        pytest.raises(ContractError, match="S51_C1_GCP_SHUTDOWN_UNCONFIRMED"),
    ):
        finalize_gcp_live_session(
            output,
            database,
            frozen,
            execution["session_id"],
            paths["supervision"],
            clock=lambda: now,
        )
    reopened = reopen_gcp_live_resumable(output, database, frozen)
    assert reopened["status"] == "AWAITING_SHUTDOWN_CONFIRMATION"
    assert reopened["completed_documents"] == 1
    assert result["ledger"]["attempt_count"] == reopened["ledger"]["attempt_count"]


def test_complete_terminal_receipt_can_reconcile_only_ledger_finalization(
    authored_corpus,
) -> None:
    frozen, now, root = authored_corpus
    output, database = root / "terminal-ledger-gap", root / "terminal-ledger-gap.db"
    _, execution, paths = _run(frozen, now, root, output, database, 1)
    with (
        patch("s51_b_c1.gcp_resumability.GCloud", return_value=TerminatedCloud()),
        patch(
            "s51_b_c1.gcp_resumability.firewall_fingerprint",
            return_value=execution["firewall_sha256"],
        ),
        patch.object(
            BatchAttemptLedger, "mark_live_session_terminated", side_effect=KeyboardInterrupt
        ),
        pytest.raises(KeyboardInterrupt),
    ):
        finalize_gcp_live_session(
            output,
            database,
            frozen,
            execution["session_id"],
            paths["supervision"],
            clock=lambda: now,
        )
    reopened = reopen_gcp_live_resumable(output, database, frozen)
    assert reopened["status"] == "FINALIZATION_EVIDENCE_PENDING_LEDGER"
    reopened = finalize_gcp_live_session(
        output,
        database,
        frozen,
        execution["session_id"],
        paths["supervision"],
        clock=lambda: now,
    )
    assert reopened["status"] == "RESUMABLE"


def test_scientific_receipt_can_reconcile_only_ledger_checkpoint_transition(
    authored_corpus,
) -> None:
    frozen, now, root = authored_corpus
    output, database = root / "scientific-ledger-gap", root / "scientific-ledger-gap.db"
    authorization, execution, runtime, paths = _session_material(frozen, now, root, 1)
    with (
        patch("s51_b_c1.gcp_resumability._operational_preflight"),
        patch("s51_b_c1.runner._operational_preflight"),
        patch("s51_b_c1.gcp_resumability.verify_gcp_runtime", return_value=runtime),
        patch("s51_b_c1.runner.verify_gcp_runtime", return_value=runtime),
        patch.object(
            BatchAttemptLedger, "mark_live_session_checkpointed", side_effect=KeyboardInterrupt
        ),
        pytest.raises(KeyboardInterrupt),
    ):
        run_gcp_live_increment(
            frozen,
            authorization,
            output,
            database,
            FixedPreflight(),
            executor_factory=AuthoredLiveExecutor,
            execution_authorization_path=paths["execution"],
            local_authorization_path=paths["local"],
            gcp_rights_path=paths["rights"],
            gcp_session_path=paths["session"],
            clock=lambda: now,
        )
    reopened = reopen_gcp_live_resumable(output, database, frozen)
    assert reopened["status"] == "SCIENTIFIC_EVIDENCE_PENDING_LEDGER"
    attempts_before = reopened["ledger"]["attempt_count"]
    reopened = _finalize(frozen, output, database, execution, paths, now)
    assert reopened["status"] == "RESUMABLE"
    assert reopened["ledger"]["attempt_count"] == attempts_before


def test_simulated_executor_cannot_promote_live_increment(authored_corpus) -> None:
    frozen, now, root = authored_corpus
    output, database = root / "simulated-rejected", root / "simulated-rejected.db"
    authorization, _, runtime, paths = _session_material(frozen, now, root, 1)
    with (
        patch("s51_b_c1.gcp_resumability._operational_preflight"),
        patch("s51_b_c1.runner._operational_preflight"),
        patch("s51_b_c1.gcp_resumability.verify_gcp_runtime", return_value=runtime),
        patch("s51_b_c1.runner.verify_gcp_runtime", return_value=runtime),
        pytest.raises(ContractError, match="S51_C1_EXECUTOR_MODE_MISMATCH"),
    ):
        run_gcp_live_increment(
            frozen,
            authorization,
            output,
            database,
            FixedPreflight(),
            executor_factory=lambda agent: SimulatedExecutor(agent=agent),
            execution_authorization_path=paths["execution"],
            local_authorization_path=paths["local"],
            gcp_rights_path=paths["rights"],
            gcp_session_path=paths["session"],
            clock=lambda: now,
        )
    reopened = reopen_gcp_live_resumable(output, database, frozen)
    assert reopened["status"] == "BLOCKED_UNCERTAIN_SESSION"


def test_tampered_scientific_receipt_is_rejected_without_executor(authored_corpus) -> None:
    frozen, now, root = authored_corpus
    output, database = root / "tampered-receipt", root / "tampered-receipt.db"
    result, _, _ = _run(frozen, now, root, output, database, 1)
    session_id = result["sessions"][0]["ledger"]["session_id"]
    path = output / "sessions" / session_id / "scientific-receipt.json"
    receipt = unseal(path)
    receipt["checkpoint_sha256"] = "0" * 64
    path.unlink()
    save(path, receipt)
    with pytest.raises(ContractError, match="S51_C1_GCP_SCIENTIFIC_RECEIPT_INVALID"):
        reopen_gcp_live_resumable(output, database, frozen)


def test_expired_session_authorization_is_rejected_before_claim(authored_corpus) -> None:
    frozen, now, root = authored_corpus
    output, database = root / "expired-authorization", root / "expired-authorization.db"
    authorization, _, runtime, paths = _session_material(frozen, now, root, 1)
    execution = unseal(paths["execution"])
    execution["expires_at"] = (now - timedelta(seconds=1)).isoformat()
    paths["execution"].unlink()
    save(paths["execution"], execution)
    with (
        patch("s51_b_c1.gcp_resumability._operational_preflight"),
        patch("s51_b_c1.gcp_resumability.verify_gcp_runtime", return_value=runtime),
        pytest.raises(ContractError, match="S51_C1_GCP_EXECUTION_NOT_AUTHORIZED"),
    ):
        run_gcp_live_increment(
            frozen,
            authorization,
            output,
            database,
            FixedPreflight(),
            executor_factory=AuthoredLiveExecutor,
            execution_authorization_path=paths["execution"],
            local_authorization_path=paths["local"],
            gcp_rights_path=paths["rights"],
            gcp_session_path=paths["session"],
            clock=lambda: now,
        )
    assert not output.exists()
    assert not database.exists()


def test_tampered_checkpoint_is_rejected_without_reexecution(authored_corpus) -> None:
    frozen, now, root = authored_corpus
    output, database = root / "tampered-checkpoint", root / "tampered-checkpoint.db"
    _run(frozen, now, root, output, database, 1)
    path = output / "checkpoints" / "0001.json"
    checkpoint = unseal(path)
    checkpoint["result"]["candidate_id"] = "different-candidate"
    path.unlink()
    save(path, checkpoint)
    with pytest.raises(ContractError, match="S51_C1_CHECKPOINT_INTEGRITY"):
        reopen_gcp_live_resumable(output, database, frozen)


def test_terminal_reopen_is_independent_of_external_supervision_directory(
    authored_corpus,
) -> None:
    frozen, now, root = authored_corpus
    output, database = root / "sealed-supervision", root / "sealed-supervision.db"
    _, execution, paths = _run(frozen, now, root, output, database, 1)
    finalized = _finalize(frozen, output, database, execution, paths, now)
    assert finalized["status"] == "RESUMABLE"
    for path in paths["supervision"].iterdir():
        path.unlink()
    paths["supervision"].rmdir()
    reopened = reopen_gcp_live_resumable(output, database, frozen)
    assert reopened["status"] == "RESUMABLE"
    session_id = reopened["sessions"][0]["ledger"]["session_id"]
    evidence_path = output / "sessions" / session_id / "supervision-evidence.json"
    evidence = unseal(evidence_path)
    evidence["done"]["lease_sha256"] = "0" * 64
    evidence_path.unlink()
    save(evidence_path, evidence)
    with pytest.raises(ContractError, match="S51_C1_GCP_TERMINAL_RECEIPT_INVALID"):
        reopen_gcp_live_resumable(output, database, frozen)


def test_all_23_synthetic_documents_close_and_reopen_without_execution(authored_corpus) -> None:
    frozen, now, root = authored_corpus
    output, database = root / "complete-live-resume", root / "complete-live-resume.db"
    for index in range(1, 24):
        _, execution, paths = _run(frozen, now, root, output, database, index)
        state = _finalize(frozen, output, database, execution, paths, now)
    assert state["status"] == "COMPLETE"
    assert state["completed_documents"] == 23
    reopened = reopen_gcp_live_resumable(output, database, frozen)
    assert reopened["status"] == "COMPLETE"
    assert reopened["completed_documents"] == 23


def test_runtime_recheck_blocks_before_factory_and_agent_claim(authored_corpus) -> None:
    """Per-transport runtime recheck precedes factory, agent claim and transport."""
    frozen, now, root = authored_corpus
    output, database = root / "runtime-recheck", root / "runtime-recheck.db"
    authorization, _, runtime, paths = _session_material(frozen, now, root, 1)
    factory_calls = 0

    def factory(agent: str) -> Any:
        nonlocal factory_calls
        del agent
        factory_calls += 1
        raise AssertionError("factory reached")

    with (
        patch("s51_b_c1.gcp_resumability._operational_preflight"),
        patch("s51_b_c1.runner._operational_preflight"),
        patch("s51_b_c1.gcp_resumability.verify_gcp_runtime", return_value=runtime),
        patch(
            "s51_b_c1.runner.verify_gcp_runtime",
            side_effect=ContractError("S51_C1_GCP_RUNTIME_CHANGED_BEFORE_TRANSPORT"),
        ) as recheck,
        pytest.raises(ContractError, match="S51_C1_GCP_RUNTIME_CHANGED_BEFORE_TRANSPORT"),
    ):
        run_gcp_live_increment(
            frozen,
            authorization,
            output,
            database,
            FixedPreflight(),
            executor_factory=factory,
            execution_authorization_path=paths["execution"],
            local_authorization_path=paths["local"],
            gcp_rights_path=paths["rights"],
            gcp_session_path=paths["session"],
            clock=lambda: now,
        )
    assert recheck.call_count == 1 and factory_calls == 0
    state = reopen_gcp_live_resumable(output, database, frozen)
    # The session claim exists without any agent claim: blocked, nothing consumed.
    assert state["status"] == "BLOCKED_UNCERTAIN_SESSION"
    assert state["ledger"]["attempt_count"] == 0


@pytest.mark.parametrize(
    "case",
    [
        "gate_before_send",
        "interrupt_before_send",
        "gate_during_transport",
        "interrupt_during_transport",
        "interrupt_after_response",
    ],
)
def test_p1_transport_boundary_with_real_live_executor(authored_corpus, case: str) -> None:
    """P1: the real S49 executor ordering against the ledger; only the worker is synthetic.

    The ledger marks TRANSPORT_STARTED before invoke(); HTTP can begin only after the
    S41 worker starts. Any failure after the mark consumes the attempt (never retried),
    and an interruption leaves it uncertain, even when nothing was sent.
    """
    frozen, now, root = authored_corpus
    output, database = root / f"p1-{case}", root / f"p1-{case}.db"
    authorization, _, runtime, paths = _session_material(frozen, now, root, 1)
    events: list[str] = []

    def guard() -> None:
        events.append("executor_guard")
        if case == "gate_before_send":
            raise ContractError("SESSION_DEADLINE")
        if case == "interrupt_before_send":
            raise KeyboardInterrupt

    def worker_boundary(document: Any, **kwargs: Any) -> dict[str, Any]:
        del document
        kwargs["guard"]()
        events.append("worker_started")  # first instant at which HTTP may begin
        if case == "gate_during_transport":
            raise ContractError("SESSION_DEADLINE")
        if case == "interrupt_during_transport":
            raise KeyboardInterrupt
        payload = kwargs["worker_arguments"][0]
        generation = Generation(
            "{}",
            "LIVE",
            fingerprint(payload),
            0.1,
            {"prompt_tokens": 10, "completion_tokens": 1, "total_tokens": 11},
            True,
        )
        return {"error": None, "generation": asdict(generation)}

    executor = LiveExecutor(
        root / "api-key",
        guard,
        timeout=185,
        max_calls=3,
        # The real 98.304 per-session cap; the synthetic authorization uses a tiny one.
        max_total_tokens=98304,
        token_preflight=FixedPreflight(),  # type: ignore[arg-type]
    )
    with (
        patch("s51_b_c1.gcp_resumability._operational_preflight"),
        patch("s51_b_c1.runner._operational_preflight"),
        patch("s51_b_c1.gcp_resumability.verify_gcp_runtime", return_value=runtime),
        patch("s51_b_c1.runner.verify_gcp_runtime", return_value=runtime),
        patch("s49.executor.attempt", side_effect=worker_boundary),
        patch(
            "s51_b_c1.runner.verify_generation",
            side_effect=KeyboardInterrupt if case == "interrupt_after_response" else None,
        ),
    ):
        interrupted = case.startswith("interrupt")
        try:
            run_gcp_live_increment(
                frozen,
                authorization,
                output,
                database,
                FixedPreflight(),
                executor_factory=lambda agent: executor,
                execution_authorization_path=paths["execution"],
                local_authorization_path=paths["local"],
                gcp_rights_path=paths["rights"],
                gcp_session_path=paths["session"],
                clock=lambda: now,
            )
        except KeyboardInterrupt:
            assert interrupted
        else:
            assert not interrupted
    state = reopen_gcp_live_resumable(output, database, frozen)
    attempts = state["ledger"]["attempts"]
    # Exactly one claimed A05 attempt in every case: no retry, no downstream agent.
    assert [(a["agent"], a["transport_started"]) for a in attempts] == [("A05", 1)]
    sent = "worker_started" in events
    assert executor.calls == (1 if sent else 0)
    assert sent is case.endswith(("during_transport", "after_response"))
    if interrupted:
        assert attempts[0]["status"] == "TRANSPORT_STARTED"
        assert state["status"] == "BLOCKED_UNCERTAIN_ATTEMPT"
        with (
            patch("s51_b_c1.gcp_resumability._operational_preflight"),
            patch("s51_b_c1.gcp_resumability.verify_gcp_runtime", return_value=runtime),
            pytest.raises(ContractError, match="RESUME_NOT_ADMISSIBLE"),
        ):
            run_gcp_live_increment(
                frozen,
                authorization,
                output,
                database,
                FixedPreflight(),
                executor_factory=lambda agent: executor,
                execution_authorization_path=paths["execution"],
                local_authorization_path=paths["local"],
                gcp_rights_path=paths["rights"],
                gcp_session_path=paths["session"],
                clock=lambda: now,
            )
    else:
        # A gate failure consumes the attempt as OPERATIONAL_ERROR, sent or not.
        assert attempts[0]["status"] == "OPERATIONAL_ERROR"
        assert state["status"] == "AWAITING_SHUTDOWN_CONFIRMATION"
        stages = state["checkpoints"][0]["result"]["stages"]
        assert [stages[name]["status"] for name in ("A05", "A06", "A08")] == [
            "OPERATIONAL_ERROR",
            "SKIPPED",
            "SKIPPED",
        ]
