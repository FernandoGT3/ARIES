"""Directed TEST_ONLY proofs for the additive S51-B C1 runner."""

from __future__ import annotations

import inspect
import json
import sys
from concurrent.futures import ThreadPoolExecutor
from copy import deepcopy
from datetime import datetime, timedelta, timezone
from hashlib import sha256
from pathlib import Path
from threading import Barrier
from typing import Any
from unittest.mock import patch

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "extensions"))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "experimental"))

from s37_gcp.config import InferenceError
from s39_p.storage import hashes, save, unseal
from s49.executor import SimulatedExecutor
from s51_a import corpus
from s51_b.adapter import (
    AUTHORIZATION_SCHEMA as C0_AUTHORIZATION_SCHEMA,
)
from s51_b.adapter import (
    OPERATIONS as C0_OPERATIONS,
)
from s51_b.adapter import (
    PURPOSE as C0_PURPOSE,
)
from s51_b.adapter import (
    document_scope as c0_document_scope,
)
from s51_b.adapter import (
    reopen_deterministic,
)
from s51_b_c1.authorization import (
    AUTHORIZATION_SCHEMA,
    EXECUTION_AUTHORIZATION_SCHEMA,
    EXECUTION_ENVIRONMENT,
    GCP_AUTHORIZATION_SCHEMA,
    GCP_EXECUTION_AUTHORIZATION_SCHEMA,
    GCP_EXECUTION_ENVIRONMENT,
    GCP_OPERATIONS,
    GCP_PURPOSE,
    GCP_RETENTION,
    GCP_RIGHTS_SCHEMA,
    GCP_RUNTIME_IDENTITY,
    GCP_TARGET,
    OPERATIONS,
    PURPOSE,
    document_scope,
    validate_c1_authorization,
    validate_c1_execution_authorization,
    validate_gcp_authorization,
    validate_gcp_execution_authorization,
    validate_gcp_rights_supplement,
)
from s51_b_c1.gcp_runtime import RUNTIME_SCHEMA as GCP_RUNTIME_SCHEMA
from s51_b_c1.gcp_runtime import (
    _verify_tunnel,
    validate_gcp_runtime_evidence,
    verify_gcp_runtime,
)
from s51_b_c1.ledger import BatchAttemptLedger
from s51_b_c1.resumability import reopen_resumable, run_test_only_increment
from s51_b_c1.runner import reopen_c1, run_c1
from s51_b_c1.runtime_gate import verify_local_runtime
from test_s51_a import request_data as request_data
from test_s51_a_v2 import approval_v2
from test_s51_a_v2 import v2 as v2

from aries.contracts import ContractError
from aries.preprocessing.contracts import fingerprint

CORPUS_ID = "a" * 64


class FixedPreflight:
    def __init__(self, prompt: int = 10, reserve: int = 10, failure: bool = False) -> None:
        self.prompt = prompt
        self.reserve = reserve
        self.failure = failure
        self.calls = 0

    def check(self, payload: dict[str, Any], consumed_tokens: int) -> dict[str, Any]:
        del payload, consumed_tokens
        self.calls += 1
        if self.failure:
            raise ContractError("SYNTHETIC_PREFLIGHT_FAILURE")
        return {
            "schema": "authored-exact-preflight-fixture-v1",
            "prompt_tokens": self.prompt,
            "output_reserve_tokens": self.reserve,
        }


def _ledger(path: Path, *, attempts: int = 69, tokens: int = 1000) -> BatchAttemptLedger:
    return BatchAttemptLedger(
        path,
        corpus_sha256=CORPUS_ID,
        max_attempts=attempts,
        max_total_tokens=tokens,
    )


def test_ledger_claim_and_budget_are_atomic_across_connections(tmp_path: Path) -> None:
    database = tmp_path / "attempts.db"
    ledgers = [_ledger(database, attempts=3, tokens=100) for _ in range(2)]
    barrier = Barrier(2)

    def duplicate(index: int) -> str:
        barrier.wait()
        try:
            ledgers[index].claim("doc-1", "A05", prompt_tokens=30, output_reserve_tokens=20)
            return "CLAIMED"
        except ContractError as error:
            return str(error)

    with ThreadPoolExecutor(max_workers=2) as pool:
        outcomes = list(pool.map(duplicate, range(2)))
    assert sorted(outcomes) == ["CLAIMED", "S51_ATTEMPT_ALREADY_CLAIMED"]
    assert ledgers[0].snapshot()["reserved_tokens"] == 50

    ledgers = [_ledger(database, attempts=3, tokens=100) for _ in range(2)]
    barrier = Barrier(2)

    def competing_budget(index: int) -> str:
        barrier.wait()
        try:
            ledgers[index].claim(
                f"doc-{index + 2}", "A05", prompt_tokens=15, output_reserve_tokens=15
            )
            return "CLAIMED"
        except ContractError as error:
            return str(error)

    with ThreadPoolExecutor(max_workers=2) as pool:
        outcomes = list(pool.map(competing_budget, range(2)))
    assert outcomes.count("CLAIMED") == 1
    assert outcomes.count("S51_BATCH_TOKEN_RESERVE_EXCEEDED") == 1
    snapshot = _ledger(database, attempts=3, tokens=100).snapshot()
    assert snapshot["attempt_count"] == 2
    assert snapshot["reserved_tokens"] == 80


def test_ledger_restart_preserves_claims_limits_and_uncertain_attempt(tmp_path: Path) -> None:
    database = tmp_path / "attempts.db"
    ledger = _ledger(database, attempts=2, tokens=100)
    ledger.claim("doc-1", "A06", prompt_tokens=20, output_reserve_tokens=20)
    ledger.mark_transport_started("doc-1", "A06")
    ledger.finish("doc-1", "A06", "OPERATIONAL_ERROR", actual_total_tokens=None)

    reopened = _ledger(database, attempts=2, tokens=100)
    attempt = reopened.get("doc-1", "A06")
    assert attempt is not None
    assert attempt["status"] == "OPERATIONAL_ERROR"
    assert reopened.snapshot()["reserved_tokens"] == 40
    with pytest.raises(ContractError, match="S51_ATTEMPT_ALREADY_CLAIMED"):
        reopened.claim("doc-1", "A06", prompt_tokens=20, output_reserve_tokens=20)
    reopened.claim("doc-2", "A05", prompt_tokens=20, output_reserve_tokens=20)
    with pytest.raises(ContractError, match="S51_BATCH_CALL_LIMIT"):
        reopened.claim("doc-3", "A05", prompt_tokens=1, output_reserve_tokens=1)
    with pytest.raises(ContractError, match="S51_LEDGER_CONFIGURATION_MISMATCH"):
        _ledger(database, attempts=3, tokens=100)


def test_resumable_test_only_increments_preserve_order_and_completed_results(
    authored_corpus,
) -> None:
    frozen, now, root = authored_corpus
    output = root / "resumable"
    database = root / "resumable.db"
    authorization = _authorization(frozen, now)

    first = run_test_only_increment(
        frozen,
        authorization,
        output,
        database,
        FixedPreflight(),
        executor_factory=lambda agent: SimulatedExecutor(agent=agent),
        session_id="session-001",
        max_documents=2,
        clock=lambda: now,
    )
    assert first["status"] == "RESUMABLE"
    assert first["completed_documents"] == 2
    assert first["next_rank"] == 3
    first_hashes = [fingerprint(value) for value in first["checkpoints"]]

    second = run_test_only_increment(
        frozen,
        authorization,
        output,
        database,
        FixedPreflight(),
        executor_factory=lambda agent: SimulatedExecutor(agent=agent),
        session_id="session-002",
        max_documents=3,
        clock=lambda: now,
    )
    assert second["completed_documents"] == 5
    assert second["next_rank"] == 6
    assert [fingerprint(value) for value in second["checkpoints"][:2]] == first_hashes
    assert [row["result"]["rank"] for row in second["checkpoints"]] == [1, 2, 3, 4, 5]
    keys = [(row["candidate_id"], row["agent"]) for row in second["ledger"]["attempts"]]
    assert len(keys) == len(set(keys))
    assert all(session["retry"] == 0 for session in second["sessions"])
    assert all(session["live_execution_authorized"] is False for session in second["sessions"])
    assert any(
        observation["duration_seconds"] is not None
        for session in second["sessions"]
        for observation in session["performance_observations"]
    )


def test_resumable_interruption_after_claim_blocks_replay(authored_corpus) -> None:
    frozen, now, root = authored_corpus
    output = root / "interrupted"
    database = root / "interrupted.db"
    authorization = _authorization(frozen, now)

    class InterruptedExecutor:
        mode = "SIMULATED"

        def invoke(self, request, document):
            del request, document
            raise KeyboardInterrupt

    with pytest.raises(KeyboardInterrupt):
        run_test_only_increment(
            frozen,
            authorization,
            output,
            database,
            FixedPreflight(),
            executor_factory=lambda agent: InterruptedExecutor(),
            session_id="session-001",
            max_documents=1,
            clock=lambda: now,
        )
    with pytest.raises(ContractError, match="S51_C1_RESUME_ORPHANED_OR_MISSING_ATTEMPT"):
        run_test_only_increment(
            frozen,
            authorization,
            output,
            database,
            FixedPreflight(),
            executor_factory=lambda agent: SimulatedExecutor(agent=agent),
            session_id="session-002",
            max_documents=1,
            clock=lambda: now,
        )
    assert (
        BatchAttemptLedger(
            database,
            corpus_sha256=fingerprint(frozen),
            max_attempts=authorization["max_attempts_aggregated"],
            max_total_tokens=authorization["max_total_tokens"],
        ).snapshot()["attempts"][0]["status"]
        == "TRANSPORT_STARTED"
    )


def test_resumable_reopen_rejects_resealed_document_mismatch(authored_corpus) -> None:
    frozen, now, root = authored_corpus
    output = root / "tampered-resume"
    database = root / "tampered-resume.db"
    run_test_only_increment(
        frozen,
        _authorization(frozen, now),
        output,
        database,
        FixedPreflight(),
        executor_factory=lambda agent: SimulatedExecutor(agent=agent),
        session_id="session-001",
        max_documents=1,
        clock=lambda: now,
    )
    path = output / "checkpoints" / "0001.json"
    checkpoint = unseal(path)
    checkpoint["result"]["candidate_id"] = "different-document"
    checkpoint["result_sha256"] = fingerprint(checkpoint["result"])
    path.unlink()
    save(path, checkpoint)
    with pytest.raises(ContractError, match="S51_C1_CHECKPOINT_DOCUMENT_MISMATCH"):
        reopen_resumable(output, database, frozen)


def test_resumable_requires_session_receipt_before_next_increment(authored_corpus) -> None:
    frozen, now, root = authored_corpus
    output = root / "missing-session-receipt"
    database = root / "missing-session-receipt.db"
    authorization = _authorization(frozen, now)
    run_test_only_increment(
        frozen,
        authorization,
        output,
        database,
        FixedPreflight(),
        executor_factory=lambda agent: SimulatedExecutor(agent=agent),
        session_id="session-001",
        max_documents=1,
        clock=lambda: now,
    )
    (output / "sessions" / "session-001.json").unlink()
    with pytest.raises(ContractError, match="S51_C1_INCREMENT_RECEIPT_MISSING"):
        run_test_only_increment(
            frozen,
            authorization,
            output,
            database,
            FixedPreflight(),
            executor_factory=lambda agent: SimulatedExecutor(agent=agent),
            session_id="session-002",
            max_documents=1,
            clock=lambda: now,
        )


def test_resumable_interruption_after_claim_before_transport_blocks_replay(
    authored_corpus,
) -> None:
    frozen, now, root = authored_corpus
    output = root / "claimed-not-transported"
    database = root / "claimed-not-transported.db"
    authorization = _authorization(frozen, now)
    with (
        patch.object(BatchAttemptLedger, "mark_transport_started", side_effect=KeyboardInterrupt),
        pytest.raises(KeyboardInterrupt),
    ):
        run_test_only_increment(
            frozen,
            authorization,
            output,
            database,
            FixedPreflight(),
            executor_factory=lambda agent: SimulatedExecutor(agent=agent),
            session_id="session-001",
            max_documents=1,
            clock=lambda: now,
        )
    ledger = BatchAttemptLedger(
        database,
        corpus_sha256=fingerprint(frozen),
        max_attempts=authorization["max_attempts_aggregated"],
        max_total_tokens=authorization["max_total_tokens"],
    )
    assert ledger.snapshot()["attempts"][0]["status"] == "CLAIMED"
    with pytest.raises(ContractError, match="S51_C1_RESUME_ORPHANED_OR_MISSING_ATTEMPT"):
        run_test_only_increment(
            frozen,
            authorization,
            output,
            database,
            FixedPreflight(),
            executor_factory=lambda agent: SimulatedExecutor(agent=agent),
            session_id="session-002",
            max_documents=1,
            clock=lambda: now,
        )


def test_resumable_interruption_after_final_ledger_before_checkpoint_blocks_replay(
    authored_corpus,
) -> None:
    frozen, now, root = authored_corpus
    output = root / "finished-not-checkpointed"
    database = root / "finished-not-checkpointed.db"
    authorization = _authorization(frozen, now)
    from s51_b_c1 import resumability

    real_save = resumability.save

    def interrupted_save(path: Path, value: dict[str, Any]) -> None:
        if path.parent.name == "checkpoints":
            raise KeyboardInterrupt
        real_save(path, value)

    with (
        patch("s51_b_c1.resumability.save", side_effect=interrupted_save),
        pytest.raises(KeyboardInterrupt),
    ):
        run_test_only_increment(
            frozen,
            authorization,
            output,
            database,
            FixedPreflight(),
            executor_factory=lambda agent: SimulatedExecutor(agent=agent),
            session_id="session-001",
            max_documents=1,
            clock=lambda: now,
        )
    snapshot = BatchAttemptLedger(
        database,
        corpus_sha256=fingerprint(frozen),
        max_attempts=authorization["max_attempts_aggregated"],
        max_total_tokens=authorization["max_total_tokens"],
    ).snapshot()
    assert snapshot["attempts"]
    assert all(
        row["status"] in {"SUCCESS", "INVALID_RESPONSE", "OPERATIONAL_ERROR"}
        for row in snapshot["attempts"]
    )
    with pytest.raises(ContractError, match="S51_C1_RESUME_ORPHANED_OR_MISSING_ATTEMPT"):
        run_test_only_increment(
            frozen,
            authorization,
            output,
            database,
            FixedPreflight(),
            executor_factory=lambda agent: SimulatedExecutor(agent=agent),
            session_id="session-002",
            max_documents=1,
            clock=lambda: now,
        )


def test_resumable_rejects_partial_checkpoint_file(authored_corpus) -> None:
    frozen, now, root = authored_corpus
    output = root / "partial-checkpoint"
    database = root / "partial-checkpoint.db"
    run_test_only_increment(
        frozen,
        _authorization(frozen, now),
        output,
        database,
        FixedPreflight(),
        executor_factory=lambda agent: SimulatedExecutor(agent=agent),
        session_id="session-001",
        max_documents=1,
        clock=lambda: now,
    )
    (output / "checkpoints" / "0002.json").write_bytes(b'{"value":')
    with pytest.raises(InferenceError, match="INVALID_JSON"):
        reopen_resumable(output, database, frozen)


def test_resumable_concurrent_sessions_admit_only_one_next_document(authored_corpus) -> None:
    frozen, now, root = authored_corpus
    output = root / "concurrent-resume"
    database = root / "concurrent-resume.db"
    authorization = _authorization(frozen, now)
    run_test_only_increment(
        frozen,
        authorization,
        output,
        database,
        FixedPreflight(),
        executor_factory=lambda agent: SimulatedExecutor(agent=agent),
        session_id="session-001",
        max_documents=1,
        clock=lambda: now,
    )
    barrier = Barrier(2)

    class FirstCallBarrierPreflight(FixedPreflight):
        def check(self, payload: dict[str, Any], consumed_tokens: int) -> dict[str, Any]:
            if self.calls == 0:
                barrier.wait()
            return super().check(payload, consumed_tokens)

    def compete(index: int) -> str:
        try:
            run_test_only_increment(
                frozen,
                authorization,
                output,
                database,
                FirstCallBarrierPreflight(),
                executor_factory=lambda agent: SimulatedExecutor(agent=agent),
                session_id=f"session-00{index + 2}",
                max_documents=1,
                clock=lambda: now,
            )
            return "COMPLETED"
        except ContractError as error:
            return str(error)

    with ThreadPoolExecutor(max_workers=2) as pool:
        outcomes = list(pool.map(compete, range(2)))
    assert outcomes.count("COMPLETED") == 1
    assert any(
        value
        in {
            "S51_ATTEMPT_ALREADY_CLAIMED",
            "S51_C1_RESUME_ORPHANED_OR_MISSING_ATTEMPT",
            "S51_C1_INCREMENT_RECEIPT_MISSING",
        }
        for value in outcomes
        if value != "COMPLETED"
    )
    reopened = reopen_resumable(output, database, frozen)
    assert reopened["completed_documents"] == 2
    assert reopened["next_rank"] == 3


@pytest.fixture
def authored_corpus(
    v2: dict[str, Any], tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> tuple[dict[str, Any], datetime, Path]:
    monkeypatch.chdir(tmp_path)
    (tmp_path / "data").mkdir(exist_ok=True)
    now = datetime.now(timezone.utc)
    for row in v2["candidates"]:
        row["valid_until"] = (now + timedelta(days=2)).isoformat()
    directory = tmp_path / "data" / "corpus"
    frozen = corpus.freeze(v2, approval_v2(v2), directory)
    return frozen, now, tmp_path / "data"


def _authorization(frozen: dict[str, Any], now: datetime) -> dict[str, Any]:
    return {
        "schema": AUTHORIZATION_SCHEMA,
        "kind": "HUMAN_DECISION",
        "approved_by": "Authored Fixture Operator",
        "reference": "S51-C1-AUTHORED-TEST-V1",
        "received_at": now.isoformat(),
        "expires_at": (now + timedelta(hours=1)).isoformat(),
        "revoked": False,
        "purpose": PURPOSE,
        "corpus_sha256": fingerprint(frozen),
        "request_sha256": fingerprint(frozen["request"]),
        "report_sha256": fingerprint(frozen["report"]),
        "operations": OPERATIONS,
        "allow_process_local_deterministic": False,
        "allow_store_private_results": True,
        "allow_process_local_llm": True,
        "external_destinations": [],
        "document_scope": document_scope(frozen),
        "provenance": "Authored test-only decision",
        "model_identity": "b" * 64,
        "runtime_identity": "c" * 64,
        "max_calls_per_session": 3,
        "max_tokens_per_session": 100,
        "max_total_tokens": 2000,
        "max_attempts_aggregated": 69,
    }


def _c0_authorization(frozen: dict[str, Any], now: datetime) -> dict[str, Any]:
    return {
        "schema": C0_AUTHORIZATION_SCHEMA,
        "kind": "HUMAN_DECISION",
        "approved_by": "Authored Fixture Operator",
        "reference": "S51-C0-AUTHORED-TEST-V1",
        "received_at": now.isoformat(),
        "expires_at": (now + timedelta(hours=1)).isoformat(),
        "revoked": False,
        "purpose": C0_PURPOSE,
        "corpus_sha256": fingerprint(frozen),
        "request_sha256": fingerprint(frozen["request"]),
        "report_sha256": fingerprint(frozen["report"]),
        "operations": C0_OPERATIONS,
        "allow_process_local_deterministic": True,
        "allow_store_private_results": True,
        "allow_process_local_llm": False,
        "external_destinations": [],
        "document_scope": c0_document_scope(frozen),
        "provenance": "Authored C0 test decision",
    }


def _execution_authorization(
    frozen: dict[str, Any], authorization: dict[str, Any], now: datetime
) -> dict[str, Any]:
    return {
        "schema": EXECUTION_AUTHORIZATION_SCHEMA,
        "kind": "HUMAN_DECISION",
        "approved_by": "Authored Fixture Operator",
        "reference": "S51-C1-EXECUTION-AUTHORED-TEST-V1",
        "received_at": now.isoformat(),
        "expires_at": (now + timedelta(minutes=30)).isoformat(),
        "revoked": False,
        "provenance": "Authored test-only execution decision",
        "authorization_sha256": fingerprint(authorization),
        "corpus_sha256": fingerprint(frozen),
        "request_sha256": fingerprint(frozen["request"]),
        "report_sha256": fingerprint(frozen["report"]),
        "document_scope": document_scope(frozen),
        "operations": OPERATIONS,
        "allow_process_local_llm": True,
        "allow_store_private_results": True,
        "environment": EXECUTION_ENVIRONMENT,
        "external_destinations": [],
        "runtime_port": 8080,
        "runtime_identity": authorization["runtime_identity"],
        "runtime_arguments_sha256": "d" * 64,
        "model_identity": authorization["model_identity"],
        "max_calls_per_session": authorization["max_calls_per_session"],
        "max_tokens_per_session": authorization["max_tokens_per_session"],
        "max_total_tokens": authorization["max_total_tokens"],
        "max_attempts_aggregated": authorization["max_attempts_aggregated"],
    }


def _runtime_evidence(execution_authorization: dict[str, Any]) -> dict[str, Any]:
    value = {
        "schema": "s51-protocol-a-c1-runtime-evidence-v1",
        "verified": True,
        "loopback": True,
        "port": execution_authorization["runtime_port"],
        "pid": 999,
        "process_start_ticks": "12345",
        "arguments_sha256": "d" * 64,
        "runtime_identity": execution_authorization["runtime_identity"],
        "model_identity": execution_authorization["model_identity"],
    }
    value["process_identity"] = fingerprint(
        {
            "pid": value["pid"],
            "process_start_ticks": value["process_start_ticks"],
            "arguments_sha256": value["arguments_sha256"],
            "runtime_identity": value["runtime_identity"],
            "model_identity": value["model_identity"],
            "port": value["port"],
        }
    )
    return value


def test_authorization_limits_fail_closed(authored_corpus) -> None:
    frozen, now, _ = authored_corpus
    authorization = _authorization(frozen, now)
    authorization["max_calls_per_session"] = 4
    with pytest.raises(ContractError, match="S51_C1_AUTHORIZATION_LIMITS_INVALID"):
        validate_c1_authorization(frozen, authorization, now)


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("expires_at", "2020-01-01T00:00:00+00:00"),
        ("revoked", True),
        ("corpus_sha256", "0" * 64),
    ],
)
def test_execution_authorization_rejects_expired_revoked_and_incompatible(
    authored_corpus, field: str, value: Any
) -> None:
    frozen, now, _ = authored_corpus
    authorization = _authorization(frozen, now)
    execution = _execution_authorization(frozen, authorization, now)
    execution[field] = value
    with pytest.raises(ContractError, match="S51_C1_EXECUTION_NOT_AUTHORIZED"):
        validate_c1_execution_authorization(frozen, authorization, execution, now)


def test_c0_authorization_cannot_admit_c1_execution(authored_corpus) -> None:
    frozen, now, _ = authored_corpus
    authorization = _authorization(frozen, now)
    with pytest.raises(ContractError):
        validate_c1_execution_authorization(
            frozen, authorization, _c0_authorization(frozen, now), now
        )


def test_non_test_mode_requires_separate_gate_before_factory(authored_corpus) -> None:
    frozen, now, root = authored_corpus
    invoked = False

    def factory(agent: str):
        nonlocal invoked
        invoked = True
        return SimulatedExecutor(agent=agent)

    with pytest.raises(ContractError, match="S51_C1_EXECUTION_DECISION_REQUIRED"):
        run_c1(
            frozen,
            _authorization(frozen, now),
            root / "blocked",
            root / "blocked.db",
            FixedPreflight(),
            executor_factory=factory,
            test_only=False,
            clock=lambda: now,
        )
    assert invoked is False
    assert not (root / "blocked").exists()
    assert not (root / "blocked.db").exists()


def test_legacy_synthetic_execution_evidence_cannot_bypass_gate(authored_corpus) -> None:
    frozen, now, root = authored_corpus
    authorization = _authorization(frozen, now)
    legacy = {
        "schema": "s51-protocol-a-c1-execution-evidence-v1",
        "authorized": True,
        "authorization_sha256": fingerprint(authorization),
        "corpus_sha256": fingerprint(frozen),
        "runtime_identity": authorization["runtime_identity"],
        "model_identity": authorization["model_identity"],
        "loopback": True,
    }
    path = root / "legacy-execution-evidence.json"
    save(path, legacy)
    with pytest.raises(ContractError):
        run_c1(
            frozen,
            authorization,
            root / "legacy-blocked",
            root / "legacy-blocked.db",
            FixedPreflight(),
            executor_factory=lambda agent: SimulatedExecutor(agent=agent),
            test_only=False,
            execution_authorization_path=path,
            clock=lambda: now,
        )
    assert not (root / "legacy-blocked").exists()
    assert not (root / "legacy-blocked.db").exists()


def test_trusted_runtime_is_rechecked_before_factory_claim_and_transport(authored_corpus) -> None:
    frozen, now, root = authored_corpus
    authorization = _authorization(frozen, now)
    execution = _execution_authorization(frozen, authorization, now)
    path = root / "execution-authorization.json"
    save(path, execution)
    evidence = _runtime_evidence(execution)
    factory_calls = 0

    def factory(agent: str):
        nonlocal factory_calls
        del agent
        factory_calls += 1
        raise AssertionError("factory called before trusted runtime recheck")

    with (
        patch("s51_b_c1.runner._operational_preflight"),
        patch(
            "s51_b_c1.runner.verify_local_runtime",
            side_effect=[evidence, ContractError("RUNTIME_NOT_VERIFIED")],
        ) as verifier,
        pytest.raises(ContractError, match="RUNTIME_NOT_VERIFIED"),
    ):
        run_c1(
            frozen,
            authorization,
            root / "runtime-recheck-blocked",
            root / "runtime-recheck-blocked.db",
            FixedPreflight(),
            executor_factory=factory,
            test_only=False,
            execution_authorization_path=path,
            clock=lambda: now,
        )
    assert verifier.call_count == 2
    assert factory_calls == 0
    ledger = BatchAttemptLedger(
        root / "runtime-recheck-blocked.db",
        corpus_sha256=fingerprint(frozen),
        max_attempts=authorization["max_attempts_aggregated"],
        max_total_tokens=authorization["max_total_tokens"],
    )
    assert ledger.snapshot()["attempt_count"] == 0


def test_preflight_failure_creates_no_attempt_or_executor_call(authored_corpus) -> None:
    frozen, now, root = authored_corpus
    calls = 0

    def factory(agent: str):
        nonlocal calls
        calls += 1
        return SimulatedExecutor(agent=agent)

    reopened = run_c1(
        frozen,
        _authorization(frozen, now),
        root / "preflight-failure",
        root / "preflight-failure.db",
        FixedPreflight(failure=True),
        executor_factory=factory,
        clock=lambda: now,
    )
    assert calls == 0
    assert reopened["ledger"]["attempt_count"] == 0
    assert all(
        row["stages"]["A05"]["status"] == "PREFLIGHT_FAILED" for row in reopened["results"]["rows"]
    )


@pytest.fixture
def c1_package(authored_corpus):
    frozen, now, root = authored_corpus
    output = root / "c1-result"
    database = root / "c1-attempts.db"
    reopened = run_c1(
        frozen,
        _authorization(frozen, now),
        output,
        database,
        FixedPreflight(),
        executor_factory=lambda agent: SimulatedExecutor(agent=agent),
        clock=lambda: now,
    )
    return frozen, output, database, reopened


def test_injected_executor_package_reopens_without_reexecution(c1_package) -> None:
    frozen, output, database, first = c1_package
    with patch.object(SimulatedExecutor, "invoke", side_effect=AssertionError("reexecuted")):
        reopened = reopen_c1(output, database, frozen)
    assert reopened == first
    assert reopened["results"]["test_only"] is True
    assert reopened["results"]["executor_mode"] == "SIMULATED"
    assert reopened["results"]["retry"] == 0
    assert reopened["results"]["fallback"] is False


def _refresh_receipt(output: Path, database: Path) -> None:
    receipt = unseal(output / "receipt.json")
    receipt["files"] = hashes(
        output, ("authorization.json", "plan.json", "ledger.json", "results.json")
    )
    from aries.extraction.workflow import file_hash

    receipt["ledger_database_sha256"] = file_hash(database)
    (output / "receipt.json").unlink()
    save(output / "receipt.json", receipt)


def test_reopen_rejects_file_hash_identity_and_claim_tampering(c1_package, tmp_path: Path) -> None:
    frozen, output, database, _ = c1_package

    raw = json.loads((output / "results.json").read_text())
    raw["value"]["corpus_sha256"] = "0" * 64
    (output / "results.json").write_text(json.dumps(raw))
    with pytest.raises(ContractError, match="ARTIFACT_HASH_MISMATCH"):
        reopen_c1(output, database, frozen)

    # Restore a clean copy by executing the fixture package once more is forbidden;
    # instead copy the immutable files prepared by pytest before the next mutation.
    # The original sealed result is reconstructed from the returned mapping.
    result = deepcopy(c1_package[3]["results"])
    (output / "results.json").unlink()
    save(output / "results.json", result)
    _refresh_receipt(output, database)

    result = unseal(output / "results.json")
    result["rows"][0]["document_id"] = "different-document"
    (output / "results.json").unlink()
    save(output / "results.json", result)
    _refresh_receipt(output, database)
    with pytest.raises(ContractError, match="S51_C1_RESULT_BINDING_INVALID"):
        reopen_c1(output, database, frozen)

    result = deepcopy(c1_package[3]["results"])
    (output / "results.json").unlink()
    save(output / "results.json", result)
    _refresh_receipt(output, database)
    first_attempt = next(
        value
        for row in result["rows"]
        for value in row["stages"].values()
        if value["status"] == "SUCCEEDED"
    )
    first_attempt["request_sha256"] = "0" * 64
    (output / "results.json").unlink()
    save(output / "results.json", result)
    _refresh_receipt(output, database)
    with pytest.raises(ContractError, match="S51_C1_REQUEST_HASH_MISMATCH"):
        reopen_c1(output, database, frozen)

    result = deepcopy(c1_package[3]["results"])
    (output / "results.json").unlink()
    save(output / "results.json", result)
    _refresh_receipt(output, database)
    first_claimed = next(
        (row, stage)
        for row in result["rows"]
        for stage, value in row["stages"].items()
        if value["status"] == "SUCCEEDED"
    )
    row, stage = first_claimed
    result["rows"][result["rows"].index(row)]["stages"][stage] = {
        "status": "SKIPPED",
        "reason": "tampered",
        "request_sha256": None,
        "preflight": None,
        "usage": None,
        "result": None,
        "references": None,
        "runtime_evidence_sha256": None,
    }
    (output / "results.json").unlink()
    save(output / "results.json", result)
    _refresh_receipt(output, database)
    with pytest.raises(ContractError, match="S51_C1_UNEXPECTED_CLAIM"):
        reopen_c1(output, database, frozen)


def test_runtime_gate_uses_verified_hashes_not_executable_name() -> None:
    listener = (
        "State Recv-Q Send-Q Local Address:Port Peer Address:Port Process\n"
        'LISTEN 0 128 127.0.0.1:8080 0.0.0.0:* users:(("custom",pid=999,fd=3))'
    )
    runtime, model = "d" * 64, "e" * 64
    raw_arguments = b"custom\x00--model\x00/m.gguf\x00"
    with (
        patch("pathlib.Path.resolve", side_effect=[Path("/opt/runtime"), Path("/m.gguf")]),
        patch("pathlib.Path.read_bytes", return_value=raw_arguments),
        patch("pathlib.Path.read_text", return_value=" ".join(["0"] * 22)),
        patch("pathlib.Path.is_file", return_value=True),
        patch("s51_b_c1.runtime_gate.file_hash", side_effect=[runtime, model]),
    ):
        evidence = verify_local_runtime(
            port=8080,
            expected_runtime_identity=runtime,
            expected_arguments_sha256=sha256(raw_arguments).hexdigest(),
            expected_model_identity=model,
            listener=lambda command: listener,
        )
    assert evidence["verified"] is True
    assert evidence["runtime_identity"] == runtime
    assert evidence["model_identity"] == model


def test_runtime_gate_rejects_non_loopback_and_identity_mismatch() -> None:
    external = 'State\nLISTEN 0 128 0.0.0.0:8080 0.0.0.0:* users:(("custom",pid=999,fd=3))'
    with pytest.raises(ContractError, match="RUNTIME_NOT_LOOPBACK"):
        verify_local_runtime(
            port=8080,
            expected_runtime_identity="d" * 64,
            expected_arguments_sha256="f" * 64,
            expected_model_identity="e" * 64,
            listener=lambda command: external,
        )
    loopback = (
        "State Recv-Q Send-Q Local Address:Port Peer Address:Port Process\n"
        'LISTEN 0 128 127.0.0.1:8080 0.0.0.0:* users:(("custom",pid=999,fd=3))'
    )
    raw_arguments = b"custom\x00--model\x00/m.gguf\x00"
    with (
        patch("pathlib.Path.resolve", side_effect=[Path("/opt/runtime"), Path("/m.gguf")]),
        patch("pathlib.Path.read_bytes", return_value=raw_arguments),
        patch("pathlib.Path.read_text", return_value=" ".join(["0"] * 22)),
        patch("pathlib.Path.is_file", return_value=True),
        patch("s51_b_c1.runtime_gate.file_hash", side_effect=["0" * 64, "e" * 64]),
        pytest.raises(ContractError, match="RUNTIME_IDENTITY_MISMATCH"),
    ):
        verify_local_runtime(
            port=8080,
            expected_runtime_identity="d" * 64,
            expected_arguments_sha256=sha256(raw_arguments).hexdigest(),
            expected_model_identity="e" * 64,
            listener=lambda command: loopback,
        )


def test_runtime_gate_rejects_remote_or_proxy_arguments() -> None:
    loopback = (
        "State Recv-Q Send-Q Local Address:Port Peer Address:Port Process\n"
        'LISTEN 0 128 127.0.0.1:8080 0.0.0.0:* users:(("custom",pid=999,fd=3))'
    )
    raw_arguments = b"custom\x00--model\x00/m.gguf\x00--rpc\x00remote.example:5000\x00"
    with (
        patch("pathlib.Path.resolve", side_effect=[Path("/opt/runtime")]),
        patch("pathlib.Path.read_bytes", return_value=raw_arguments),
        patch("pathlib.Path.read_text", return_value=" ".join(["0"] * 22)),
        pytest.raises(ContractError, match="RUNTIME_REMOTE_ARGUMENT_FORBIDDEN"),
    ):
        verify_local_runtime(
            port=8080,
            expected_runtime_identity="d" * 64,
            expected_arguments_sha256=sha256(raw_arguments).hexdigest(),
            expected_model_identity="e" * 64,
            listener=lambda command: loopback,
        )


def test_historical_c0_package_remains_reopenable() -> None:
    root = Path(__file__).resolve().parents[1]
    package = root / "data/s51-protocol-a-deterministic-baseline-20261107-v1"
    if not package.is_dir():
        pytest.skip("private historical C0 package unavailable")
    reopened = reopen_deterministic(package)
    assert reopened["results"]["summary"]["documents"] == 23
    assert reopened["results"]["summary"]["retry"] == 0


def test_live_rejects_generic_token_preflight_before_runtime_or_claim(
    authored_corpus: tuple[dict[str, Any], datetime, Path],
) -> None:
    frozen, now, root = authored_corpus
    authorization = _authorization(frozen, now)
    execution = _execution_authorization(frozen, authorization, now)
    path = root / "execution-decision.json"
    save(path, execution)
    counter = FixedPreflight(prompt=1, reserve=1)
    with (
        patch(
            "s51_b_c1.runner.verify_local_runtime", return_value=_runtime_evidence(execution)
        ) as runtime,
        pytest.raises(ContractError, match="S51_C1_TRUSTED_TOKEN_PREFLIGHT_REQUIRED"),
    ):
        run_c1(
            frozen,
            authorization,
            root / "forged-counter",
            root / "forged-counter.db",
            counter,
            executor_factory=lambda agent: (_ for _ in ()).throw(AssertionError("factory reached")),
            test_only=False,
            execution_authorization_path=path,
            clock=lambda: now,
        )
    assert counter.calls == 0
    runtime.assert_not_called()
    assert not (root / "forged-counter").exists()
    assert not (root / "forged-counter.db").exists()


def test_live_rejects_fictitious_exact_counter_even_with_valid_identity() -> None:
    from s49.generative_tokens import COUNTER_SCHEMA, TEMPLATE_MODE, TOKENIZER_BINARY_SHA256
    from s49.token_preflight import Preflight, contract
    from s51_b_c1.runner import _operational_preflight

    from aries.initial_model.profile import artifact_identity

    artifact = artifact_identity()

    class Counter:
        exact = True
        identity = {
            "schema": COUNTER_SCHEMA,
            "model": artifact["model"],
            "model_sha256": artifact["sha256"],
            "model_size_bytes": artifact["size_bytes"],
            "runtime_commit": artifact["runtime_commit"],
            "runtime_version": artifact["runtime_version"],
            "runtime_tree_sha256": artifact["runtime_tree_sha256"],
            "tokenizer_binary_sha256": TOKENIZER_BINARY_SHA256,
            "template_sha256": artifact["template_sha256"],
            "template_mode": TEMPLATE_MODE,
            "reasoning_effort": "low",
            "context_tokens": 32768,
            "max_output_tokens": 1024,
        }

        def count(self, payload: dict[str, Any]) -> int:
            raise AssertionError("fictitious counter must never be used")

    preflight = Preflight(contract(Counter.identity, exact=True), Counter())
    with pytest.raises(ContractError, match="S49_EXACT_TOKENIZER_RUNTIME_PENDING"):
        _operational_preflight(preflight)


def _gcp_rights(frozen: dict[str, Any]) -> dict[str, Any]:
    return {
        "schema": GCP_RIGHTS_SCHEMA,
        "observed_at_utc": datetime.now(timezone.utc).isoformat(),
        "status": "GCP_RIGHTS_COVERAGE_COMPLETE",
        "corpus_sha256": fingerprint(frozen),
        "documents": [
            {
                "candidate_id": row["candidate_id"],
                "document_id": row["document_id"],
                "document_version": row["document_version"],
                "prepared_sha256": row["prepared_sha256"],
                "content_sha256": row["content_sha256"],
                "status": "COVERED_FOR_PRIVATE_GCP",
                "basis": "Authored open-license fixture for private academic processing",
                "conditions": ["No public endpoint", "No training", "No payload logs"],
                "valid_until": row["valid_until"],
            }
            for row in document_scope(frozen)
        ],
        "conditions": ["SSH/IAP only", "Private results only"],
        "evidence": ["authored-test-only-rights-evidence"],
    }


def _gcp_authorization(
    frozen: dict[str, Any],
    local: dict[str, Any],
    rights: dict[str, Any],
    now: datetime,
    *,
    draft: bool = False,
) -> dict[str, Any]:
    return {
        "schema": GCP_AUTHORIZATION_SCHEMA,
        "status": "DRAFT_NON_EXECUTABLE" if draft else "APPROVED_FOR_EXECUTION_SCOPE",
        "kind": "HUMAN_DECISION",
        "approved_by": "Authored Fixture Operator",
        "reference": "S51-C1-GCP-AUTHORED-TEST-V2",
        "received_at": now.isoformat(),
        "expires_at": (now + timedelta(hours=1)).isoformat(),
        "revoked": False,
        "purpose": GCP_PURPOSE,
        "environment": GCP_EXECUTION_ENVIRONMENT,
        "corpus_sha256": fingerprint(frozen),
        "request_sha256": fingerprint(frozen["request"]),
        "report_sha256": fingerprint(frozen["report"]),
        "operations": GCP_OPERATIONS,
        "execution_authorized": not draft,
        "private_destination": GCP_TARGET,
        "external_destinations": [],
        "document_scope": document_scope(frozen),
        "provenance": "Authored synthetic GCP scope",
        "local_authorization_sha256": fingerprint(local),
        "rights_supplement_sha256": fingerprint(rights),
        "model_identity": local["model_identity"],
        "runtime_identity": GCP_RUNTIME_IDENTITY,
        "retention": GCP_RETENTION,
        "max_calls_per_session": local["max_calls_per_session"],
        "max_tokens_per_session": local["max_tokens_per_session"],
        "max_total_tokens": local["max_total_tokens"],
        "max_attempts_aggregated": local["max_attempts_aggregated"],
    }


def _gcp_execution(
    frozen: dict[str, Any],
    authorization: dict[str, Any],
    rights: dict[str, Any],
    now: datetime,
) -> dict[str, Any]:
    return {
        "schema": GCP_EXECUTION_AUTHORIZATION_SCHEMA,
        "kind": "HUMAN_DECISION",
        "approved_by": "Authored Fixture Operator",
        "reference": "S51-C1-GCP-EXECUTION-AUTHORED-TEST-V2",
        "received_at": now.isoformat(),
        "expires_at": (now + timedelta(minutes=30)).isoformat(),
        "revoked": False,
        "provenance": "Authored synthetic execution decision",
        "authorization_sha256": fingerprint(authorization),
        "rights_supplement_sha256": fingerprint(rights),
        "corpus_sha256": fingerprint(frozen),
        "request_sha256": fingerprint(frozen["request"]),
        "report_sha256": fingerprint(frozen["report"]),
        "document_scope": document_scope(frozen),
        "operations": GCP_OPERATIONS,
        "environment": GCP_EXECUTION_ENVIRONMENT,
        "private_destination": GCP_TARGET,
        "external_destinations": [],
        "retention": GCP_RETENTION,
        "session_id": "s51-c1-authored-gcp-session-v1",
        "challenge_sha256": "1" * 64,
        "ssh_public_key_sha256": "2" * 64,
        "ssh_host_key_sha256": "3" * 64,
        "tunnel_arguments_sha256": "4" * 64,
        "runtime_identity": authorization["runtime_identity"],
        "runtime_arguments_sha256": "5" * 64,
        "model_identity": authorization["model_identity"],
        "firewall_sha256": "6" * 64,
        "shutdown_plan_sha256": "7" * 64,
        "watchdog_lease_sha256": "8" * 64,
        "max_calls_per_session": authorization["max_calls_per_session"],
        "max_tokens_per_session": authorization["max_tokens_per_session"],
        "max_total_tokens": authorization["max_total_tokens"],
        "max_attempts_aggregated": authorization["max_attempts_aggregated"],
        "execution_once": True,
    }


def _gcp_runtime_evidence(execution: dict[str, Any]) -> dict[str, Any]:
    value = {
        "schema": GCP_RUNTIME_SCHEMA,
        "verified": True,
        "session_id": execution["session_id"],
        "challenge_sha256": execution["challenge_sha256"],
        "target": GCP_TARGET,
        "instance_state": "RUNNING",
        "firewall_sha256": execution["firewall_sha256"],
        "ssh_public_key_sha256": execution["ssh_public_key_sha256"],
        "ssh_host_key_sha256": execution["ssh_host_key_sha256"],
        "tunnel_arguments_sha256": execution["tunnel_arguments_sha256"],
        "guest_observed_at_utc": datetime.now(timezone.utc).isoformat(),
        "pid": 999,
        "process_start_ticks": "12345",
        "arguments_sha256": execution["runtime_arguments_sha256"],
        "runtime_identity": execution["runtime_identity"],
        "model_identity": execution["model_identity"],
        "model_witness": [1, 2, 3],
        "binary_witness": [4, 5, 6],
        "listener_host": "127.0.0.1",
        "listener_port": 8080,
        "model_alias": "gpt-oss-20b",
        "health_verified": True,
    }
    value["process_identity"] = fingerprint(
        {
            key: value[key]
            for key in (
                "session_id",
                "pid",
                "process_start_ticks",
                "arguments_sha256",
                "runtime_identity",
                "model_identity",
                "model_witness",
                "binary_witness",
            )
        }
    )
    return value


def test_gcp_profile_runs_complete_test_only_and_reopens(authored_corpus) -> None:
    frozen, now, root = authored_corpus
    local = _authorization(frozen, now)
    rights = _gcp_rights(frozen)
    authorization = _gcp_authorization(frozen, local, rights, now)
    local_path, rights_path = root / "local.json", root / "rights.json"
    save(local_path, local)
    save(rights_path, rights)
    reopened = run_c1(
        frozen,
        authorization,
        root / "gcp-test-only",
        root / "gcp-test-only.db",
        FixedPreflight(),
        executor_factory=lambda agent: SimulatedExecutor(agent=agent),
        local_authorization_path=local_path,
        gcp_rights_path=rights_path,
        clock=lambda: now,
    )
    assert reopened["plan"]["execution_environment"] == GCP_EXECUTION_ENVIRONMENT
    assert reopened["results"]["test_only"] is True
    assert reopened["results"]["retry"] == 0
    assert reopened["results"]["fallback"] is False


@pytest.mark.parametrize("field", ["project", "zone", "instance", "instance_id"])
def test_gcp_authorization_rejects_target_identity_changes(authored_corpus, field: str) -> None:
    frozen, now, _ = authored_corpus
    local, rights = _authorization(frozen, now), _gcp_rights(frozen)
    authorization = _gcp_authorization(frozen, local, rights, now)
    authorization["private_destination"] = dict(GCP_TARGET)
    authorization["private_destination"][field] = "unexpected"
    with pytest.raises(ContractError, match="S51_C1_GCP_PROCESSING_NOT_AUTHORIZED"):
        validate_gcp_authorization(
            frozen, local, rights, authorization, now, require_executable_scope=True
        )


@pytest.mark.parametrize(
    ("mutation", "value"),
    [("remote_host", "public.example"), ("channel", "PUBLIC_HTTPS")],
)
def test_gcp_authorization_rejects_public_or_arbitrary_destination(
    authored_corpus, mutation: str, value: str
) -> None:
    frozen, now, _ = authored_corpus
    local, rights = _authorization(frozen, now), _gcp_rights(frozen)
    authorization = _gcp_authorization(frozen, local, rights, now)
    authorization["private_destination"] = dict(GCP_TARGET)
    authorization["private_destination"][mutation] = value
    with pytest.raises(ContractError, match="S51_C1_GCP_PROCESSING_NOT_AUTHORIZED"):
        validate_gcp_authorization(
            frozen, local, rights, authorization, now, require_executable_scope=True
        )


def test_gcp_draft_and_local_v1_cannot_authorize_gcp_execution(authored_corpus) -> None:
    frozen, now, root = authored_corpus
    local, rights = _authorization(frozen, now), _gcp_rights(frozen)
    draft = _gcp_authorization(frozen, local, rights, now, draft=True)
    validate_gcp_authorization(frozen, local, rights, draft, now, require_executable_scope=False)
    local_path, rights_path = root / "local-draft.json", root / "rights-draft.json"
    save(local_path, local)
    save(rights_path, rights)
    with pytest.raises(ContractError, match="S51_C1_GCP_PROCESSING_NOT_AUTHORIZED"):
        run_c1(
            frozen,
            draft,
            root / "draft-output",
            root / "draft.db",
            FixedPreflight(),
            executor_factory=lambda agent: SimulatedExecutor(agent=agent),
            local_authorization_path=local_path,
            gcp_rights_path=rights_path,
            clock=lambda: now,
        )
    assert not (root / "draft-output").exists()
    assert not (root / "draft.db").exists()
    with pytest.raises(ContractError):
        validate_gcp_execution_authorization(frozen, local, rights, draft, local, now)


def test_gcp_rights_are_identity_complete_and_fail_closed(authored_corpus) -> None:
    frozen, now, _ = authored_corpus
    rights = _gcp_rights(frozen)
    validate_gcp_rights_supplement(frozen, rights, now)
    rights["documents"][0]["status"] = "NOT_VERIFIED_FOR_PRIVATE_GCP"
    with pytest.raises(ContractError, match="S51_C1_GCP_RIGHTS_INCOMPLETE"):
        validate_gcp_rights_supplement(frozen, rights, now)


@pytest.mark.parametrize(
    "field",
    ["runtime_identity", "model_identity", "arguments_sha256", "process_start_ticks"],
)
def test_gcp_runtime_evidence_rejects_process_or_artifact_change(
    authored_corpus, field: str
) -> None:
    frozen, now, _ = authored_corpus
    local, rights = _authorization(frozen, now), _gcp_rights(frozen)
    authorization = _gcp_authorization(frozen, local, rights, now)
    execution = _gcp_execution(frozen, authorization, rights, now)
    evidence = _gcp_runtime_evidence(execution)
    validate_gcp_runtime_evidence(evidence, execution)
    evidence[field] = "0" * 64 if field != "process_start_ticks" else "99999"
    with pytest.raises(ContractError, match="S51_C1_GCP_RUNTIME_EVIDENCE_INVALID"):
        validate_gcp_runtime_evidence(evidence, execution)


def test_gcp_runtime_evidence_rejects_out_of_window_or_invalid_witness(
    authored_corpus,
) -> None:
    frozen, now, _ = authored_corpus
    local, rights = _authorization(frozen, now), _gcp_rights(frozen)
    authorization = _gcp_authorization(frozen, local, rights, now)
    execution = _gcp_execution(frozen, authorization, rights, now)
    evidence = _gcp_runtime_evidence(execution)

    evidence["guest_observed_at_utc"] = execution["expires_at"]
    with pytest.raises(ContractError, match="S51_C1_GCP_RUNTIME_EVIDENCE_INVALID"):
        validate_gcp_runtime_evidence(evidence, execution)

    evidence = _gcp_runtime_evidence(execution)
    evidence["model_witness"] = [1, 0, 3]
    with pytest.raises(ContractError, match="S51_C1_GCP_RUNTIME_EVIDENCE_INVALID"):
        validate_gcp_runtime_evidence(evidence, execution)


def test_gcp_tunnel_is_bound_to_iap_keys_host_and_loopback_forward() -> None:
    session = {
        "tunnel_pid": 321,
        "tunnel_start_ticks": "12345",
        "ssh_key_path": "/private/id_ed25519",
        "known_hosts_path": "/private/known_hosts",
        "local_port": 18080,
    }
    args = [
        "gcloud",
        "compute",
        "ssh",
        "aries-llm-dev",
        "--project=aries-llm",
        "--zone=us-central1-a",
        "--tunnel-through-iap",
        "--strict-host-key-checking=yes",
        "--ssh-key-file=/private/id_ed25519",
        "--ssh-flag=-oUserKnownHostsFile=/private/known_hosts",
        "-N",
        "-L",
        "127.0.0.1:18080:127.0.0.1:8080",
    ]
    raw = b"\0".join(value.encode() for value in args) + b"\0"
    session["tunnel_arguments_sha256"] = sha256(raw).hexdigest()
    process_stat = " ".join(["field"] * 21 + ["12345"])
    with (
        patch("pathlib.Path.read_text", return_value=process_stat),
        patch("pathlib.Path.read_bytes", return_value=raw),
    ):
        _verify_tunnel(session)

    unbound = [value for value in args if "UserKnownHostsFile" not in value]
    raw = b"\0".join(value.encode() for value in unbound) + b"\0"
    session["tunnel_arguments_sha256"] = sha256(raw).hexdigest()
    with (
        patch("pathlib.Path.read_text", return_value=process_stat),
        patch("pathlib.Path.read_bytes", return_value=raw),
        pytest.raises(ContractError, match="S51_C1_GCP_TUNNEL_INVALID"),
    ):
        _verify_tunnel(session)


def test_gcp_verifier_accepts_no_evidence_callback_and_rejects_fabricated_session(
    authored_corpus,
) -> None:
    frozen, now, root = authored_corpus
    local, rights = _authorization(frozen, now), _gcp_rights(frozen)
    authorization = _gcp_authorization(frozen, local, rights, now)
    execution = _gcp_execution(frozen, authorization, rights, now)
    assert "listener" not in inspect.signature(verify_gcp_runtime).parameters
    assert "evidence" not in inspect.signature(verify_gcp_runtime).parameters
    session = root / "fabricated-session.json"
    save(session, {"schema": "caller-produced-runtime-evidence"})
    with (
        patch("s51_b_c1.gcp_runtime.GCloud", side_effect=AssertionError("cloud reached")),
        pytest.raises(ContractError),
    ):
        verify_gcp_runtime(execution, session, clock=lambda: now)


def test_gcp_live_blocks_before_factory_claim_or_transport_without_execution_decision(
    authored_corpus,
) -> None:
    frozen, now, root = authored_corpus
    local, rights = _authorization(frozen, now), _gcp_rights(frozen)
    authorization = _gcp_authorization(frozen, local, rights, now)
    local_path, rights_path = root / "local-live.json", root / "rights-live.json"
    save(local_path, local)
    save(rights_path, rights)
    factory_calls = 0

    def factory(agent: str):
        nonlocal factory_calls
        del agent
        factory_calls += 1
        raise AssertionError("factory reached")

    with pytest.raises(ContractError, match="S51_C1_EXECUTION_DECISION_REQUIRED"):
        run_c1(
            frozen,
            authorization,
            root / "gcp-live-blocked",
            root / "gcp-live-blocked.db",
            FixedPreflight(),
            executor_factory=factory,
            test_only=False,
            local_authorization_path=local_path,
            gcp_rights_path=rights_path,
            clock=lambda: now,
        )
    assert factory_calls == 0
    assert not (root / "gcp-live-blocked").exists()
    assert not (root / "gcp-live-blocked.db").exists()


def test_gcp_runtime_is_rechecked_before_factory_claim_and_transport(authored_corpus) -> None:
    frozen, now, root = authored_corpus
    local, rights = _authorization(frozen, now), _gcp_rights(frozen)
    authorization = _gcp_authorization(frozen, local, rights, now)
    execution = _gcp_execution(frozen, authorization, rights, now)
    evidence = _gcp_runtime_evidence(execution)
    local_path, rights_path = root / "local-recheck.json", root / "rights-recheck.json"
    execution_path = root / "execution-recheck.json"
    save(local_path, local)
    save(rights_path, rights)
    save(execution_path, execution)
    factory_calls = 0

    def factory(agent: str):
        nonlocal factory_calls
        del agent
        factory_calls += 1
        raise AssertionError("factory reached")

    with (
        patch("s51_b_c1.runner._operational_preflight"),
        patch(
            "s51_b_c1.runner.verify_gcp_runtime",
            side_effect=[evidence, ContractError("S51_C1_GCP_RUNTIME_CHANGED_BEFORE_TRANSPORT")],
        ) as verifier,
        pytest.raises(ContractError, match="S51_C1_GCP_RUNTIME_CHANGED_BEFORE_TRANSPORT"),
    ):
        run_c1(
            frozen,
            authorization,
            root / "gcp-runtime-recheck",
            root / "gcp-runtime-recheck.db",
            FixedPreflight(),
            executor_factory=factory,
            test_only=False,
            execution_authorization_path=execution_path,
            local_authorization_path=local_path,
            gcp_rights_path=rights_path,
            gcp_session_path=root / "session-recheck.json",
            clock=lambda: now,
        )
    assert verifier.call_count == 2
    assert factory_calls == 0
    ledger = BatchAttemptLedger(
        root / "gcp-runtime-recheck.db",
        corpus_sha256=fingerprint(frozen),
        max_attempts=authorization["max_attempts_aggregated"],
        max_total_tokens=authorization["max_total_tokens"],
    )
    assert ledger.snapshot()["attempt_count"] == 0
