"""Document-session entrypoint through real S41, S42/S43 lifecycle and C1 persistence.

Only external cloud/process/tokenizer/transport boundaries are synthetic.
"""

from __future__ import annotations

import hashlib
import json
import multiprocessing
import sqlite3
import subprocess
import sys
import time
from dataclasses import asdict
from datetime import timedelta
from pathlib import Path
from types import SimpleNamespace
from typing import Any
from unittest.mock import Mock

import pytest

# CI runs with PYTHONPATH=src; do not depend on collection order for these paths.
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "extensions"))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "experimental"))

from s37_gcp.config import InferenceError
from s39_p import storage
from s41_p.contracts import Limits
from s42_p import cloud, control
from s42_p.watchdog import build_lease
from s43_p import safety
from s49.executor import Generation
from s51_b_c1.gcp_resumability import (
    finalize_gcp_live_session,
    reopen_gcp_live_resumable,
    run_gcp_live_increment,
)
from s51_b_c1.ledger import BatchAttemptLedger
from s51_b_c1.runner import runner_implementation
from s51_b_c1_operational import driver
from s51_b_c1_operational.driver import PinnedCloud as RealPinnedCloud
from s51_b_c1_operational.driver import session_evidence as real_session_evidence
from test_s43_p_rehearsal_operational import FakeCloud, instance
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
from test_s51_b_c1_gcp_resumability import AuthoredLiveExecutor
from test_s51_b_c1_gcp_resumability import authored_corpus as authored_corpus

from aries.contracts import ContractError
from aries.extraction.workflow import file_hash
from aries.preprocessing.contracts import fingerprint

RANK1_SESSION = "s51-c1-authored-gcp-session-v1"
FIRST_CONTINUATION = {
    "completed_documents": 0,
    "previous_checkpoint_sha256": None,
    "batch_manifest_sha256": None,
}


def _dossier(
    ctx: SimpleNamespace,
    name: str,
    *,
    now: Any,
    rank: int,
    continuation: dict[str, Any],
    session_id: str,
    audit: str = "audit",
    output: str = "output",
    batch: str = "batch",
    ledger: str = "ledger",
    plan_changes: dict[str, Any] | None = None,
) -> tuple[Path, str]:
    """One operational dossier per session; batch and ledger are shared by the campaign."""
    directory = ctx.root / f"{name}-plan"
    directory.mkdir()
    execution = _gcp_execution(ctx.frozen, ctx.authorization, ctx.rights, now)
    execution["session_id"] = session_id
    shutdown = safety.prepare_shutdown_plan(
        instance(),
        prepared_at_utc=(now - timedelta(seconds=2)).isoformat(),
        start_not_before_utc=(now - timedelta(seconds=1)).isoformat(),
        termination_time_utc=(now + timedelta(minutes=20)).isoformat(),
        shutdown_reserve_seconds=300,
        authorization_reference=f"TEST_ONLY_SHUTDOWN_{name.upper()}",
    )
    limits = Limits(
        3,
        1201,
        100,
        300,
        1.0,
        0.1,
        execution["max_tokens_per_session"],
        shutdown.termination_time_utc,
        False,
    )
    paths = {
        name_: str(ctx.grants / name_)
        for name_ in ("authorization", "local_authorization", "rights")
    }
    paths["execution_authorization"] = str(
        ctx.grants
        / ("execution_authorization" if rank == 1 and name == "rank1" else f"execution-{name}")
    )
    paths.update(
        batch=str(ctx.root / batch),
        ledger=str(ctx.root / ledger),
        audit=str(ctx.root / audit),
        output=str(ctx.root / output),
        corpus=str(ctx.root / "corpus"),
        known_hosts=str(ctx.known),
    )
    plan = {
        "mode": "LIVE",
        "rank": rank,
        "candidate_id": driver._selected(ctx.frozen)[rank - 1]["candidate"]["example_id"],
        "continuation": continuation,
        "limits": asdict(limits),
        "corpus_sha256": fingerprint(ctx.frozen),
        "authorization_sha256": fingerprint(ctx.authorization),
        "local_authorization_sha256": fingerprint(ctx.local),
        "rights_sha256": fingerprint(ctx.rights),
        "token_preflight": ctx.exact.specification,
        **(plan_changes or {}),
    }
    config = control.Config(
        str(directory),
        fingerprint(plan),
        str(directory / "shutdown-authorization.json"),
        "LIVE",
        cloud.RESOURCE,
        cloud.INSTANCE_ID,
        cloud.firewall_fingerprint(ctx.fake.firewall(1)),
        (100, 100, 100),
        0.2,
        "TEST_ONLY_COST",
        "TEST_ONLY_PERMISSIONS",
        "TEST_ONLY_GUEST",
        1,
        2,
        3,
        1024**3,
        str(ctx.root / "ssh"),
        str(ctx.root / "api-key"),
        control.software(),
    )
    finish = now + timedelta(minutes=24)
    # The human session decision binds the lease, and the lease binds this plan:
    # rank, candidate and the batch state the session expects.
    lease = build_lease(
        provenance="GCP_ADMINISTRATIVE",
        config_sha256=fingerprint(asdict(config)),
        plan_sha256=fingerprint(plan),
        stop_at=now + timedelta(minutes=20),
        finish_at=finish,
    )
    execution.update(
        shutdown_plan_sha256=shutdown.sha256,
        watchdog_lease_sha256=fingerprint(lease),
        firewall_sha256=config.firewall_sha256,
        ssh_host_key_sha256=file_hash(ctx.known),
        challenge_sha256=hashlib.sha256(b"x" * 32).hexdigest(),
    )
    storage.save(Path(paths["execution_authorization"]), execution)
    storage.save(directory / "plan.json", plan)
    storage.save(directory / "config.json", asdict(config))
    storage.save(directory / "shutdown-plan.json", asdict(shutdown))
    storage.save(
        directory / "shutdown-authorization.json",
        {
            "schema": safety.APPROVAL_SCHEMA,
            "plan_sha256": shutdown.sha256,
            "approved_by": "TEST_ONLY",
            "reference": shutdown.authorization_reference,
            "expires_at": (now + timedelta(hours=1)).isoformat(),
            "revoked": False,
            "allow_set_scheduling": True,
            "allow_start": True,
            "allow_stop": True,
            "maximum_cost_usd": 1.0,
        },
    )
    storage.save(
        directory / "operations-approval.json",
        {
            "config_sha256": fingerprint(asdict(config)),
            "approved_by": "TEST_ONLY",
            "reference": f"TEST_ONLY_OPS_{name.upper()}",
            "expires_at": (now + timedelta(hours=1)).isoformat(),
            "revoked": False,
            "allow_start_stop": True,
        },
    )
    dossier = {
        "schema": driver.SCHEMA,
        "software": driver.implementation(),
        "paths": paths,
        "session_id": execution["session_id"],
        "challenge": "x" * 32,
        "plan_sha256": fingerprint(plan),
        "config_sha256": fingerprint(asdict(config)),
        "hard_success_deadline_utc": finish.isoformat(),
    }
    storage.save(directory / "dossier.json", dossier)
    return directory, fingerprint(dossier)


@pytest.fixture
def assembly(authored_corpus, monkeypatch):
    frozen, now, root = authored_corpus
    known = root / "known-hosts"
    known.write_text("TEST_ONLY_HOST_KEY")
    fake = FakeCloud(instance())
    local = _authorization(frozen, now)
    local["max_tokens_per_session"] = 60000
    local["max_total_tokens"] = 1575382
    rights = _gcp_rights(frozen)
    authorization = _gcp_authorization(frozen, local, rights, now)
    authorization["max_tokens_per_session"] = 60000
    exact = FixedPreflight()
    exact.specification = {"test_only": True}  # type: ignore[attr-defined]
    # S41 protects the authorization parent, so grants live apart from every output.
    grants = root / "grants"
    grants.mkdir()
    for name, value in (
        ("authorization", authorization),
        ("local_authorization", local),
        ("rights", rights),
    ):
        storage.save(grants / name, value)
    ctx = SimpleNamespace(
        frozen=frozen,
        root=root,
        fake=fake,
        local=local,
        rights=rights,
        authorization=authorization,
        known=known,
        exact=exact,
        grants=grants,
    )
    directory, dossier_sha256 = _dossier(
        ctx, "rank1", now=now, rank=1, continuation=FIRST_CONTINUATION, session_id=RANK1_SESSION
    )
    # No genuine external boundary may be reached, including accidentally omitted fakes.
    monkeypatch.setattr(
        cloud.Commands, "run", Mock(side_effect=AssertionError("REAL_CLOUD_FORBIDDEN"))
    )
    monkeypatch.setattr(
        cloud.Commands, "tunnel", Mock(side_effect=AssertionError("REAL_TUNNEL_FORBIDDEN"))
    )
    # Direct calls are not `python -m`; the gate itself is tested separately.
    monkeypatch.setattr(driver, "require_versioned_live_entrypoint", lambda: None)
    monkeypatch.setattr(driver, "TERMINAL_WAIT_SECONDS", 0.3)
    monkeypatch.setattr(driver, "PinnedCloud", lambda _: fake)
    monkeypatch.setattr(control, "validate_live_credentials", lambda _: "a" * 64)
    monkeypatch.setattr(control, "close_tunnel", lambda _: None)
    monkeypatch.setattr(control, "terminate", lambda _: None)
    monkeypatch.setattr(driver.DocumentControl, "health", lambda *args: None)

    def arm(self):
        self.validate_watchdog_lease_for_arm()
        storage.save(self.audit / "lease.json", self.lease)
        self.watchdog = Mock()
        self.watchdog.poll.return_value = None

    monkeypatch.setattr(driver.DocumentControl, "arm", arm)
    monkeypatch.setattr(driver, "_operational_preflight", lambda _: None)
    monkeypatch.setattr("s51_b_c1.gcp_resumability._operational_preflight", lambda _: None)
    monkeypatch.setattr("s51_b_c1.runner._operational_preflight", lambda _: None)
    runtimes: dict[str, dict[str, Any]] = {}

    def runtime_for(execution: dict[str, Any], *args: Any, **kwargs: Any) -> dict[str, Any]:
        # Synthetic guest evidence, stable per supervised session.
        return runtimes.setdefault(execution["session_id"], _gcp_runtime_evidence(execution))

    runtime = runtime_for(storage.unseal(grants / "execution_authorization"))
    monkeypatch.setattr("s51_b_c1.gcp_resumability.verify_gcp_runtime", runtime_for)
    monkeypatch.setattr("s51_b_c1.runner.verify_gcp_runtime", runtime_for)
    monkeypatch.setattr("s51_b_c1.gcp_resumability.GCloud", lambda: fake)
    monkeypatch.setattr(driver, "session_evidence", lambda i, c: c.audit / "synthetic-session.json")
    original_close = driver.DocumentControl.close

    def close(self, deadline):
        status = original_close(self, deadline)
        # Synthetic S42 watchdog: only a live watchdog acknowledges the confirmed STOP.
        alive = self.watchdog is not None and self.watchdog.poll() is None
        if (
            status == "TERMINATED"
            and alive
            and not (self.audit / "watchdog-terminal.json").exists()
        ):
            storage.save(
                self.audit / "watchdog-terminal.json",
                {
                    "schema": "s42-watchdog-terminal-v1",
                    "lease_sha256": fingerprint(self.lease),
                    "status": "COMPLETED",
                    "result": "ALREADY_CONFIRMED",
                    "code": None,
                },
            )
        return status

    monkeypatch.setattr(driver.DocumentControl, "close", close)
    executors: list[Any] = []

    class SyntheticExecutor:
        """Only the HTTP worker is synthetic; guard, counters and sharing are real."""

        mode = "LIVE"

        def __init__(self, key, guard, **kwargs):
            self.calls = 0
            self.guard = guard
            self.kwargs = kwargs
            self.agents: list[str] = []
            executors.append(self)

        def invoke(self, request: dict[str, Any], doc: Any) -> Generation:
            self.guard()
            self.calls += 1
            self.agents.append(request["agent"])
            return AuthoredLiveExecutor(request["agent"]).invoke(request, doc)

    monkeypatch.setattr(driver, "LiveExecutor", SyntheticExecutor)
    inputs = driver.Inputs(directory, dossier_sha256, exact)
    return SimpleNamespace(
        inputs=inputs, fake=fake, executors=executors, runtime=runtime, known=known, ctx=ctx
    )


def _reopen(inputs: driver.Inputs) -> dict[str, Any]:
    return reopen_gcp_live_resumable(inputs.path("batch"), inputs.path("ledger"), inputs.corpus)


def _stages(state: dict[str, Any]) -> dict[str, str]:
    stages = state["checkpoints"][0]["result"]["stages"]
    return {name: value["status"] for name, value in stages.items()}


def _replace(path: Path, **changes: Any) -> None:
    value = storage.unseal(path)
    path.unlink()
    storage.save(path, {**value, **changes})


def _mutations(fake: Any) -> list[list[str]]:
    return list(fake.commands.calls)


def test_complete_rank1_supervised_entrypoint(assembly):
    inputs, fake = assembly.inputs, assembly.fake
    result = driver.execute(inputs)
    assert result["status"] == "DOCUMENT_SESSION_COMPLETED"
    assert result["shutdown"] == "TERMINATED"
    assert result["finalized"] is True and result["batch_status"] == "RESUMABLE"
    # One logical executor shared by the three conditional agents and one budget.
    assert len(assembly.executors) == 1
    executor = assembly.executors[0]
    assert executor.agents == ["classification", "extraction", "summarization"]
    assert result["calls"] == 3
    assert executor.kwargs["max_calls"] == 3
    assert executor.kwargs["max_total_tokens"] == inputs.execution["max_tokens_per_session"]
    state = _reopen(inputs)
    assert state["completed_documents"] == 1 and state["next_rank"] == 2
    assert state["status"] == "RESUMABLE"
    assert _stages(state) == {"A05": "SUCCEEDED", "A06": "SUCCEEDED", "A08": "SUCCEEDED"}
    # The LIVE entrypoint runs the revised C1-v2 A05 protocol (no retrieval references).
    a05 = state["checkpoints"][0]["result"]["stages"]["A05"]
    assert a05["result"]["classifier_id"] == "s51-c1-v2-s37-direct-llama"
    assert a05["references"] == []
    assert state["manifest"]["producer"] == runner_implementation()
    assert [a["agent"] for a in state["ledger"]["attempts"]] == ["A05", "A06", "A08"]
    assert all(a["status"] == "SUCCESS" for a in state["ledger"]["attempts"])
    session = state["sessions"][0]
    assert session["ledger"]["status"] == "TERMINATED"
    assert session["ledger"]["session_id"] == inputs.execution["session_id"]
    session_dir = inputs.path("batch") / "sessions" / inputs.execution["session_id"]
    science = storage.unseal(session_dir / "scientific-receipt.json")
    terminal = storage.unseal(session_dir / "terminal-receipt.json")
    assert science["checkpoint_sha256"] == terminal["checkpoint_sha256"]
    assert terminal["status"] == "TERMINATED"
    # S41 receipt is complete and references the sealed checkpoint, after shutdown.
    receipt = storage.unseal(inputs.path("output") / "receipt.json")
    assert receipt["status"] == "COMPLETE" and receipt["shutdown"] == "TERMINATED"
    assert receipt["schema"] == driver.DocumentWorkload.schema
    reference = storage.unseal(inputs.path("output") / "scientific-reference.json")
    assert reference["result"]["result_sha256"] == science["checkpoint_sha256"]
    assert storage.unseal(inputs.path("output") / "entrypoint-result.json") == result
    assert fake.commands.calls.count(["start"]) == 1
    assert fake.commands.calls.count(["stop"]) == 1
    assert len([v for v in fake.commands.calls if "set-scheduling" in v]) == 1
    # The rank-1 dossier is consumed: no replay, no second scheduling or START.
    before = _mutations(fake)
    with pytest.raises(ContractError, match="C1_BATCH_ALREADY_EXISTS"):
        driver.execute(inputs)
    assert _mutations(fake) == before
    assert _reopen(inputs)["ledger"] == state["ledger"]


def _increment(inputs: driver.Inputs, factory: Any) -> dict[str, Any]:
    return run_gcp_live_increment(
        inputs.corpus,
        inputs.authorization,
        inputs.path("batch"),
        inputs.path("ledger"),
        inputs.preflight,
        executor_factory=factory,
        execution_authorization_path=inputs.path("execution_authorization"),
        local_authorization_path=inputs.path("local_authorization"),
        gcp_rights_path=inputs.path("rights"),
        gcp_session_path=inputs.path("audit") / "synthetic-session.json",
    )


def test_next_rank_requires_a_new_session_authorization(assembly):
    inputs, fake = assembly.inputs, assembly.fake
    driver.execute(inputs)
    state = _reopen(inputs)
    assert state["status"] == "RESUMABLE" and state["next_rank"] == 2
    assert state["next_session_requires_new_authorization"] is True
    before = _mutations(fake)
    # The consumed rank-1 session decision cannot admit rank 2 (no replay, no reuse).
    factory = Mock(side_effect=AssertionError("EXECUTOR_FORBIDDEN"))
    with pytest.raises(ContractError):
        _increment(inputs, factory)
    assert factory.call_count == 0 and _mutations(fake) == before
    assert _reopen(inputs)["ledger"] == state["ledger"]


@pytest.mark.parametrize("failure", ["transport", "worker"])
def test_transport_failure_consumes_once_without_retry(assembly, monkeypatch, failure):
    inputs, fake = assembly.inputs, assembly.fake
    error = InferenceError("TRANSPORT_FAILED") if failure == "transport" else RuntimeError("X")
    invoke = Mock(side_effect=error)
    monkeypatch.setattr(driver.LiveExecutor, "invoke", invoke)
    result = driver.execute(inputs)
    # A consumed A05 attempt is a terminal document outcome, not a lifecycle failure.
    assert invoke.call_count == 1
    assert result["status"] == "DOCUMENT_SESSION_COMPLETED" and result["shutdown"] == "TERMINATED"
    state = _reopen(inputs)
    assert _stages(state) == {"A05": "OPERATIONAL_ERROR", "A06": "SKIPPED", "A08": "SKIPPED"}
    assert [(a["agent"], a["status"]) for a in state["ledger"]["attempts"]] == [
        ("A05", "OPERATIONAL_ERROR")
    ]
    assert fake.commands.calls.count(["start"]) == 1
    assert fake.commands.calls.count(["stop"]) == 1


def test_interrupted_attempt_stays_uncertain_and_blocks_next_rank(assembly, monkeypatch):
    inputs, fake = assembly.inputs, assembly.fake
    invoke = Mock(side_effect=KeyboardInterrupt("TEST_ONLY"))
    monkeypatch.setattr(driver.LiveExecutor, "invoke", invoke)
    result = driver.execute(inputs)
    assert invoke.call_count == 1
    assert result["shutdown"] == "TERMINATED" and fake.commands.calls.count(["stop"]) == 1
    assert result["status"] == "ABORTED" and result["reason"] == "INTERRUPTED"
    assert result["finalized"] is False
    assert result["batch_status"] == "BLOCKED_UNCERTAIN_ATTEMPT"
    state = _reopen(inputs)
    assert state["status"] == "BLOCKED_UNCERTAIN_ATTEMPT" and state["checkpoints"] == []
    assert state["ledger"]["attempts"][0]["status"] == "TRANSPORT_STARTED"
    assert not (
        inputs.path("batch") / "sessions" / inputs.execution["session_id"] / "terminal-receipt.json"
    ).exists()


def test_watchdog_loss_fails_closed_and_withholds_terminal_receipt(assembly, monkeypatch):
    inputs, fake = assembly.inputs, assembly.fake

    def lose_watchdog(_inputs, control_):
        control_.watchdog.poll.return_value = 1
        return control_.audit / "synthetic-session.json"

    monkeypatch.setattr(driver, "session_evidence", lose_watchdog)
    result = driver.execute(inputs)
    # S42 STOP is independent of the lost watchdog; terminal evidence is not inferred.
    assert result["shutdown"] == "TERMINATED" and fake.commands.calls.count(["stop"]) == 1
    assert result["status"] == "ABORTED" and result["finalized"] is False
    assert result["reason"] == "WATCHDOG_LOST"
    # The loss is caught by the observation before the increment: no session, no attempt.
    assert assembly.executors == []
    assert result["batch_status"] == "NOT_INITIALIZED" and not inputs.path("ledger").exists()


def test_unconfirmed_shutdown_blocks_finalization_and_next_document(assembly, monkeypatch):
    inputs, fake = assembly.inputs, assembly.fake
    monkeypatch.setattr(driver.DocumentControl, "close", lambda *args: "UNCONFIRMED")
    finalize = Mock(side_effect=AssertionError("FINALIZE_FORBIDDEN"))
    monkeypatch.setattr(driver, "finalize_gcp_live_session", finalize)
    result = driver.execute(inputs)
    assert result["status"] == "SHUTDOWN_UNCONFIRMED" and result["finalized"] is False
    assert finalize.call_count == 0
    state = _reopen(inputs)
    assert state["status"] == "AWAITING_SHUTDOWN_CONFIRMATION"
    assert state["completed_documents"] == 1
    with pytest.raises(ContractError, match="RESUME_NOT_ADMISSIBLE"):
        _increment(inputs, Mock(side_effect=AssertionError("EXECUTOR_FORBIDDEN")))
    assert fake.commands.calls.count(["start"]) == 1


def test_late_supervisor_abort_still_binds_confirmed_shutdown(assembly, monkeypatch):
    inputs = assembly.inputs
    original = driver.supervised_run

    def late(*args, **kwargs):
        receipt = original(*args, **kwargs)
        return {**receipt, "status": "ABORTED", "reason": "SESSION_DEADLINE_EXCEEDED"}

    monkeypatch.setattr(driver, "supervised_run", late)
    result = driver.execute(inputs)
    assert result["status"] == "ABORTED" and result["finalized"] is True
    assert _reopen(inputs)["status"] == "RESUMABLE"


def test_runtime_rejected_before_session_claim(assembly, monkeypatch):
    inputs, fake = assembly.inputs, assembly.fake
    monkeypatch.setattr(
        "s51_b_c1.gcp_resumability.verify_gcp_runtime",
        Mock(side_effect=ContractError("RUNTIME_REJECTED")),
    )
    result = driver.execute(inputs)
    assert result["status"] == "ABORTED" and result["shutdown"] == "TERMINATED"
    assert result["batch_status"] == "NOT_INITIALIZED"
    assert not inputs.path("ledger").exists() and assembly.executors[0].calls == 0
    assert fake.commands.calls.count(["stop"]) == 1


def test_runtime_change_before_downstream_transport_blocks(assembly, monkeypatch):
    inputs = assembly.inputs
    changed = {**assembly.runtime, "process_identity": "b" * 64}
    answers = iter([assembly.runtime, changed])
    monkeypatch.setattr("s51_b_c1.runner.verify_gcp_runtime", lambda *a, **k: next(answers))
    result = driver.execute(inputs)
    assert result["status"] == "ABORTED" and result["shutdown"] == "TERMINATED"
    assert assembly.executors[0].agents == ["classification"]
    state = _reopen(inputs)
    assert state["status"] == "BLOCKED_UNCERTAIN_ATTEMPT" and state["checkpoints"] == []
    assert result["finalized"] is False


@pytest.mark.parametrize(
    "change",
    ["revoked", "expired", "missing", "tokenizer", "host_key", "plan_binding", "dossier"],
)
def test_pre_mutation_gates_reject_without_cloud_or_intent(assembly, monkeypatch, change):
    inputs, fake = assembly.inputs, assembly.fake
    path = inputs.path("execution_authorization")
    if change == "revoked":
        _replace(path, revoked=True)
    elif change == "expired":
        _replace(path, expires_at=(driver.utc() - timedelta(seconds=1)).isoformat())
    elif change == "missing":
        path.unlink()
    elif change == "tokenizer":
        monkeypatch.setattr(inputs.preflight, "specification", {"test_only": False})
    elif change == "host_key":
        assembly.known.unlink()
        assembly.known.write_text("TEST_ONLY_OTHER_HOST_KEY")
    elif change == "plan_binding":
        _replace(inputs.path("rights"), changed=True)
    else:
        _replace(inputs.directory / "dossier.json", challenge="y" * 32)
    with pytest.raises(ContractError):
        driver.execute(inputs)
    assert fake.commands.calls == []
    assert not (inputs.directory / "execution-intent.json").exists()
    assert not inputs.path("ledger").exists()


def test_concurrent_invocation_cannot_claim_a_second_mutation(assembly):
    inputs, fake = assembly.inputs, assembly.fake
    storage.save(inputs.directory / "execution-intent.json", {"owner": "TEST_ONLY_OTHER"})
    with pytest.raises(ContractError):
        driver.execute(inputs)
    assert fake.commands.calls == []
    assert not inputs.path("audit").exists() and not inputs.path("ledger").exists()


def test_authorization_directory_cannot_contain_outputs(assembly, monkeypatch):
    inputs, fake = assembly.inputs, assembly.fake
    original = inputs.path
    monkeypatch.setattr(driver.Inputs, "window_gate", lambda self: None)
    monkeypatch.setattr(
        inputs,
        "path",
        lambda name: (
            original("output").parent / "execution.json"
            if name == "execution_authorization"
            else original(name)
        ),
    )
    with pytest.raises(ContractError, match="C1_OUTPUT_OVERLAP"):
        driver.execute(inputs)
    assert fake.commands.calls == []


def test_versioned_entrypoint_gate():
    with pytest.raises(ContractError, match="VERSIONED_ENTRYPOINT_REQUIRED"):
        driver.require_versioned_live_entrypoint()
    with pytest.raises(ContractError, match="VERSIONED_ENTRYPOINT_REQUIRED"):
        driver.require_versioned_live_entrypoint("tmp_wrapper")
    driver.require_versioned_live_entrypoint("s51_b_c1_operational.driver")


def test_entrypoint_gate_precedes_every_gate(assembly, monkeypatch):
    inputs, fake = assembly.inputs, assembly.fake
    monkeypatch.setattr(
        driver,
        "require_versioned_live_entrypoint",
        Mock(side_effect=ContractError("VERSIONED_ENTRYPOINT_REQUIRED")),
    )
    refresh = Mock(side_effect=AssertionError("GATES_FORBIDDEN"))
    monkeypatch.setattr(driver.Inputs, "refresh", refresh)
    with pytest.raises(ContractError, match="VERSIONED_ENTRYPOINT_REQUIRED"):
        driver.execute(inputs)
    assert refresh.call_count == 0 and fake.commands.calls == []


def _argv_bytes(argv: list[str]) -> bytes:
    """Exactly what /proc/<pid>/cmdline exposes once exec() has completed."""
    return b"".join(value.encode() + b"\0" for value in argv)


@pytest.fixture
def owned_session(assembly):
    """A real local child process stands in for the S42-owned gcloud tunnel."""
    inputs = assembly.inputs
    control_ = driver.DocumentControl(inputs)
    control_.validate_before_scheduling()
    control_.lease = control_.watchdog_lease(control_.stop_at, control_.finish_at)
    storage.create(control_.audit)
    control_.claimed = control_.active_seen = True
    control_.watchdog = Mock()
    control_.watchdog.poll.return_value = None
    control_.ssh_public_key_sha256 = inputs.execution["ssh_public_key_sha256"]
    command = RealPinnedCloud(inputs.path("known_hosts")).ssh(Path(inputs.config.ssh_key_path)) + [
        "--",
        "-N",
        "-o",
        "ExitOnForwardFailure=yes",
        "-L",
        "127.0.0.1:8080:127.0.0.1:8080",
    ]
    processes: list[subprocess.Popen[bytes]] = []

    def spawn(args: list[str]) -> subprocess.Popen[bytes]:
        argv = [sys.executable, "-c", "import time; time.sleep(60)", *args]
        process = subprocess.Popen(
            argv, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL
        )
        processes.append(process)
        # Popen may return before the kernel publishes the new argv; a real tunnel is
        # only read after SSH/HTTP readiness, so wait for the exact argv here too.
        published = _argv_bytes(argv)
        deadline = time.monotonic() + 5
        while Path(f"/proc/{process.pid}/cmdline").read_bytes() != published:
            assert time.monotonic() < deadline, "TEST_PROCESS_ARGV_NOT_PUBLISHED"
            time.sleep(0.01)
        return process

    control_.tunnel = spawn(command)
    # The execution decision pins the hash of the exact argv, derived before the
    # session (B5), never a value read from a process still executing exec().
    inputs.execution["tunnel_arguments_sha256"] = hashlib.sha256(
        _argv_bytes([sys.executable, "-c", "import time; time.sleep(60)", *command])
    ).hexdigest()
    try:
        yield inputs, control_, spawn, command
    finally:
        for process in processes:
            process.kill()
            process.wait(5)


def test_session_evidence_derives_from_supervised_tunnel(owned_session):
    inputs, control_, _, _ = owned_session
    path = real_session_evidence(inputs, control_)
    value = storage.unseal(path)
    assert value["tunnel_pid"] == control_.tunnel.pid
    assert value["watchdog_lease_sha256"] == inputs.execution["watchdog_lease_sha256"]
    assert value["ssh_host_key_sha256"] == file_hash(inputs.path("known_hosts"))
    with pytest.raises(ContractError):
        real_session_evidence(inputs, control_)  # Exclusive: never overwritten.


def test_session_evidence_rejects_foreign_or_lost_tunnel(owned_session):
    inputs, control_, spawn, command = owned_session
    owned = control_.tunnel
    # A process with other arguments (unpinned host key) is not the approved tunnel.
    control_.tunnel = spawn([value for value in command if "UserKnownHostsFile" not in value])
    with pytest.raises(ContractError, match="SESSION_EVIDENCE_INVALID"):
        real_session_evidence(inputs, control_)
    control_.tunnel = owned
    owned.kill()
    owned.wait(5)
    with pytest.raises(ContractError, match="C1_TUNNEL_LOST"):
        real_session_evidence(inputs, control_)
    control_.watchdog.poll.return_value = 1
    with pytest.raises(ContractError, match="WATCHDOG_LOST"):
        real_session_evidence(inputs, control_)
    assert not (control_.audit / "c1-session.json").exists()


def test_watchdog_terminal_partial_then_complete(assembly, monkeypatch):
    inputs = assembly.inputs
    path = inputs.path("audit")
    path.mkdir()
    (path / "watchdog-terminal.json").write_text('{"value":')

    def finish(_):
        (path / "watchdog-terminal.json").unlink()
        storage.save(
            path / "watchdog-terminal.json",
            {
                "schema": "s42-watchdog-terminal-v1",
                "lease_sha256": inputs.execution["watchdog_lease_sha256"],
                "status": "COMPLETED",
                "result": "ALREADY_CONFIRMED",
                "code": None,
            },
        )

    monkeypatch.setattr(driver.time, "sleep", finish)
    driver.wait_terminal(path, inputs.finish, inputs.execution["watchdog_lease_sha256"])


def test_watchdog_absent_or_wrong_lease_never_passes(assembly):
    inputs = assembly.inputs
    with pytest.raises(ContractError, match="UNAVAILABLE"):
        driver.wait_terminal(inputs.path("audit"), driver.utc(), "a" * 64)
    inputs.path("audit").mkdir()
    storage.save(inputs.path("audit") / "watchdog-terminal.json", {"lease_sha256": "wrong"})
    with pytest.raises(ContractError, match="REJECTED"):
        driver.wait_terminal(inputs.path("audit"), inputs.finish, "a" * 64)


def test_readiness_cli_is_dry_and_reports_sanitized_codes(assembly, monkeypatch, capsys):
    inputs, fake = assembly.inputs, assembly.fake
    monkeypatch.setattr(driver, "LlamaCppTokenCounter", lambda *a: None)
    monkeypatch.setattr(driver, "Preflight", lambda spec, counter: inputs.preflight)
    arguments = [str(inputs.directory), inputs.expected, "--tokenizer-runtime", "r", "--model", "m"]
    assert driver.main(arguments) == 0
    assert json.loads(capsys.readouterr().out)["status"] == "READINESS_PASS"
    assert driver.main([str(inputs.directory), "0" * 64, *arguments[2:]]) == 2
    assert json.loads(capsys.readouterr().out) == {"status": "FAIL", "code": "C1_DOSSIER_CHANGED"}
    assert fake.commands.calls == [] and not inputs.path("audit").exists()


def _import_worker(queue):
    from s51_b_c1_operational.driver import main

    queue.put(callable(main))


def test_entrypoint_spawn_import_is_inert():
    ctx = multiprocessing.get_context("spawn")
    queue = ctx.Queue()
    process = ctx.Process(target=_import_worker, args=(queue,))
    process.start()
    process.join(10)
    assert process.exitcode == 0
    assert queue.get(timeout=1) is True


def test_mid_session_gate_failure_is_not_reported_as_complete(assembly, monkeypatch):
    inputs, fake = assembly.inputs, assembly.fake
    original = driver.LiveExecutor.invoke

    def invoke(self, request, doc):
        if self.calls == 1:
            _replace(inputs.path("execution_authorization"), revoked=True)
        return original(self, request, doc)

    monkeypatch.setattr(driver.LiveExecutor, "invoke", invoke)
    result = driver.execute(inputs)
    # A06 is consumed without transmission (runner contract), never retried, and the
    # lifecycle reports the gate instead of a completed session.
    assert assembly.executors[0].calls == 1
    assert result["status"] == "ABORTED" and result["reason"] is not None
    assert result["reason"].isupper() and result["shutdown"] == "TERMINATED"
    assert result["finalized"] is True and result["batch_status"] == "RESUMABLE"
    state = _reopen(inputs)
    assert _stages(state) == {"A05": "SUCCEEDED", "A06": "OPERATIONAL_ERROR", "A08": "SKIPPED"}
    receipt = storage.unseal(inputs.path("output") / "receipt.json")
    assert receipt["status"] == "ABORTED" and receipt["reason"] == result["reason"]
    reference = storage.unseal(inputs.path("output") / "scientific-reference.json")
    assert reference["state"] == "OPERATIONAL_ERROR"
    assert reference["error_code"] == result["reason"]
    assert fake.commands.calls.count(["start"]) == 1


def test_supervisor_admission_failure_after_scheduling_never_starts(assembly, monkeypatch):
    inputs, fake = assembly.inputs, assembly.fake
    original = driver.Inputs.window_gate
    calls = {"n": 0}

    def window_gate(self):
        calls["n"] += 1
        if calls["n"] == 3:  # S41 before_claim, after the protected scheduling.
            raise ContractError("SESSION_START_NOT_YET_AUTHORIZED")
        original(self)

    monkeypatch.setattr(driver.Inputs, "window_gate", window_gate)
    with pytest.raises(ContractError, match="SESSION_START_NOT_YET_AUTHORIZED"):
        driver.execute(inputs)
    assert len([v for v in fake.commands.calls if "set-scheduling" in v]) == 1
    assert fake.commands.calls.count(["start"]) == 0
    assert not inputs.path("output").exists() and not inputs.path("ledger").exists()


def test_driver_is_bound_per_session_not_in_scientific_producer():
    producer = runner_implementation()
    assert not any("s51_b_c1_operational" in name for name in producer)
    bound = driver.implementation()
    assert set(producer) <= set(bound)
    for name in (
        "extensions/s51_b_c1_operational/driver.py",
        "experimental/s37_gcp/transport.py",
        "experimental/s37_gcp/config.py",
        "extensions/s41_p/workflow.py",
        "extensions/s42_p/control.py",
        "extensions/s43_p/rehearsal.py",
    ):
        assert name in bound


def test_crash_after_scientific_receipt_is_reconciled_without_replay(assembly, monkeypatch):
    inputs = assembly.inputs
    original = BatchAttemptLedger.mark_live_session_checkpointed
    crashes = {"n": 0}

    def crash_once(self, session_id):
        if crashes["n"] == 0:
            crashes["n"] += 1
            raise ContractError("TEST_ONLY_CRASH_BEFORE_LEDGER_TRANSITION")
        return original(self, session_id)

    monkeypatch.setattr(BatchAttemptLedger, "mark_live_session_checkpointed", crash_once)
    result = driver.execute(inputs)
    # The workload failed after sealing evidence; shutdown is confirmed, so only the
    # ledger transition is reconciled from sealed evidence. Nothing is re-executed.
    assert result["status"] == "ABORTED" and result["shutdown"] == "TERMINATED"
    assert result["finalized"] is True and result["batch_status"] == "RESUMABLE"
    assert assembly.executors[0].calls == 3
    state = _reopen(inputs)
    assert len(state["ledger"]["attempts"]) == 3
    assert state["sessions"][0]["ledger"]["status"] == "TERMINATED"


def test_p2_late_watchdog_terminal_is_reconciled_by_existing_finalizer(assembly, monkeypatch):
    """P2: a normal session whose terminal arrives late is not permanently blocked."""
    inputs, fake = assembly.inputs, assembly.fake
    monkeypatch.setattr(
        driver,
        "wait_terminal",
        Mock(side_effect=ContractError("C1_WATCHDOG_TERMINAL_UNAVAILABLE")),
    )
    result = driver.execute(inputs)
    assert result["status"] == "FINALIZATION_UNCONFIRMED" and result["shutdown"] == "TERMINATED"
    assert _reopen(inputs)["status"] == "AWAITING_SHUTDOWN_CONFIRMATION"
    mutations, calls = _mutations(fake), assembly.executors[0].calls
    # Read-only reconciliation once the sealed S42 evidence is complete: no executor,
    # no cloud mutation, idempotent on repetition.
    state = finalize_gcp_live_session(
        inputs.path("batch"),
        inputs.path("ledger"),
        inputs.corpus,
        inputs.execution["session_id"],
        inputs.path("audit"),
    )
    assert state["status"] == "RESUMABLE" and state["next_rank"] == 2
    assert state["sessions"][0]["ledger"]["status"] == "TERMINATED"
    assert _mutations(fake) == mutations and assembly.executors[0].calls == calls
    again = finalize_gcp_live_session(
        inputs.path("batch"),
        inputs.path("ledger"),
        inputs.corpus,
        inputs.execution["session_id"],
        inputs.path("audit"),
    )
    assert again["ledger"] == state["ledger"]


def test_p2_shutdown_unconfirmed_by_s42_stays_blocked_even_if_watchdog_stops(assembly, monkeypatch):
    """P2: without S42's own done.json the session stays blocked for human review."""
    inputs = assembly.inputs
    monkeypatch.setattr(driver.DocumentControl, "close", lambda *args: "UNCONFIRMED")
    result = driver.execute(inputs)
    assert result["status"] == "SHUTDOWN_UNCONFIRMED"
    audit = inputs.path("audit")
    assert not (audit / "done.json").exists()
    storage.save(
        audit / "watchdog-terminal.json",
        {
            "schema": "s42-watchdog-terminal-v1",
            "lease_sha256": inputs.execution["watchdog_lease_sha256"],
            "status": "COMPLETED",
            "result": "TERMINATED",
            "code": None,
        },
    )
    with pytest.raises(ContractError):
        finalize_gcp_live_session(
            inputs.path("batch"),
            inputs.path("ledger"),
            inputs.corpus,
            inputs.execution["session_id"],
            audit,
        )
    state = _reopen(inputs)
    assert state["status"] == "AWAITING_SHUTDOWN_CONFIRMATION"
    assert state["sessions"][0]["ledger"]["status"] == "CHECKPOINTED"


def test_session_evidence_rejects_hash_of_unpublished_argv(owned_session):
    """Regression for CI run 43027044867: a hash captured during exec() is empty."""
    inputs, control_, _, _ = owned_session
    inputs.execution["tunnel_arguments_sha256"] = hashlib.sha256(b"").hexdigest()
    with pytest.raises(ContractError, match="S51_C1_GCP_SESSION_EVIDENCE_INVALID"):
        real_session_evidence(inputs, control_)
    assert not (control_.audit / "c1-session.json").exists()


# --- Continuity: the same entrypoint admits the next rank of the existing batch. ---

RANK2_SESSION = "s51-c1-authored-gcp-session-rank2"


def _continuation(state: dict[str, Any]) -> dict[str, Any]:
    return {
        "completed_documents": state["completed_documents"],
        "previous_checkpoint_sha256": fingerprint(state["checkpoints"][-1]),
        "batch_manifest_sha256": fingerprint(state["manifest"]),
    }


def _recover_scheduling(fake: Any) -> None:
    """Synthetic stand-in for an authorized Recovery A: clean scheduling, still TERMINATED."""
    assert fake.value["status"] == "TERMINATED"
    fake.value = instance()


def _next_dossier(
    assembly: Any,
    name: str = "rank2",
    *,
    session_id: str = RANK2_SESSION,
    rank: int | None = None,
    continuation: dict[str, Any] | None = None,
    **changes: Any,
) -> driver.Inputs:
    state = _reopen(assembly.inputs)
    changes.setdefault("audit", f"{name}-audit")
    changes.setdefault("output", f"{name}-output")
    directory, sha = _dossier(
        assembly.ctx,
        name,
        now=driver.utc(),
        rank=state["next_rank"] if rank is None else rank,
        continuation=_continuation(state) if continuation is None else continuation,
        session_id=session_id,
        **changes,
    )
    return driver.Inputs(directory, sha, assembly.ctx.exact)


def _sealed_files(root: Path) -> dict[str, str]:
    return {
        str(path.relative_to(root)): file_hash(path)
        for path in sorted(root.rglob("*"))
        if path.is_file()
    }


def test_two_consecutive_document_sessions_share_batch_and_ledger(assembly):
    first, fake = assembly.inputs, assembly.fake
    one = driver.execute(first)
    assert one["status"] == "DOCUMENT_SESSION_COMPLETED" and one["rank"] == 1
    assert one["batch_status"] == "RESUMABLE" and one["next_rank"] == 2
    state1 = _reopen(first)
    sealed1 = _sealed_files(first.path("batch"))
    attempts1 = state1["ledger"]["attempts"]
    _recover_scheduling(fake)
    second = _next_dossier(assembly)
    # Same batch and ledger; new dossier, session, audit and output.
    assert second.path("batch") == first.path("batch")
    assert second.path("ledger") == first.path("ledger")
    assert second.directory != first.directory
    assert second.path("audit") != first.path("audit")
    assert second.path("output") != first.path("output")
    assert second.execution["session_id"] != first.execution["session_id"]
    two = driver.execute(second)
    assert two["status"] == "DOCUMENT_SESSION_COMPLETED" and two["shutdown"] == "TERMINATED"
    assert two["rank"] == 2 and two["session_id"] == RANK2_SESSION
    assert two["candidate_id"] == driver._selected(first.corpus)[1]["candidate"]["example_id"]
    assert two["finalized"] is True and two["next_rank"] == 3
    state2 = _reopen(second)
    assert state2["status"] == "RESUMABLE" and state2["completed_documents"] == 2
    # Rank 1 evidence is preserved byte for byte; only rank-2 files were added.
    after = _sealed_files(first.path("batch"))
    assert {name: after[name] for name in sealed1} == sealed1
    added = set(after) - set(sealed1)
    new_checkpoints = {name for name in added if name.startswith("checkpoints/")}
    assert len(new_checkpoints) == 1
    assert all(name.startswith(f"sessions/{RANK2_SESSION}/") for name in added - new_checkpoints)
    assert state2["checkpoints"][0] == state1["checkpoints"][0]
    # Chained checkpoint for the planned candidate; no attempt of rank 1 repeated.
    checkpoint2 = state2["checkpoints"][1]
    assert checkpoint2["previous_checkpoint_sha256"] == fingerprint(state1["checkpoints"][0])
    assert checkpoint2["session_id"] == RANK2_SESSION
    assert state2["ledger"]["attempts"][: len(attempts1)] == attempts1
    new_attempts = state2["ledger"]["attempts"][len(attempts1) :]
    assert new_attempts and {a["candidate_id"] for a in new_attempts} == {two["candidate_id"]}
    assert [s["ledger"]["session_id"] for s in state2["sessions"]] == [RANK1_SESSION, RANK2_SESSION]
    assert all(s["ledger"]["status"] == "TERMINATED" for s in state2["sessions"])
    reference = storage.unseal(second.path("output") / "scientific-reference.json")
    assert reference["input"]["rank"] == 2
    assert reference["result"]["result_sha256"] == fingerprint(checkpoint2)
    assert state2["manifest"] == state1["manifest"]
    # Exactly one protected scheduling, START and STOP per session.
    assert fake.commands.calls.count(["start"]) == 2
    assert fake.commands.calls.count(["stop"]) == 2
    assert len([v for v in fake.commands.calls if "set-scheduling" in v]) == 2
    # The rank-2 dossier is consumed as well.
    before = _mutations(fake)
    with pytest.raises(ContractError, match="C1_BATCH_ADMISSION_MISMATCH"):
        driver.execute(second)
    assert _mutations(fake) == before


def _assert_rejected_without_mutation(
    assembly: Any, inputs: driver.Inputs, match: str, before: list[list[str]]
) -> None:
    ledger = _reopen(assembly.inputs)["ledger"]
    with pytest.raises(ContractError, match=match):
        driver.execute(inputs)
    assert _mutations(assembly.fake) == before
    assert not (inputs.directory / "execution-intent.json").exists()
    assert not inputs.path("audit").exists() and not inputs.path("output").exists()
    assert _reopen(assembly.inputs)["ledger"] == ledger


@pytest.fixture
def after_rank1(assembly):
    driver.execute(assembly.inputs)
    _recover_scheduling(assembly.fake)
    return assembly


def test_rank2_rejects_repeated_rank1_before_mutation(after_rank1):
    inputs = _next_dossier(after_rank1, rank=1, continuation=FIRST_CONTINUATION)
    before = _mutations(after_rank1.fake)
    _assert_rejected_without_mutation(after_rank1, inputs, "C1_BATCH_ALREADY_EXISTS", before)


def test_rank2_rejects_out_of_order_rank_before_mutation(after_rank1):
    state = _reopen(after_rank1.inputs)
    skipped = {**_continuation(state), "completed_documents": 2}
    inputs = _next_dossier(after_rank1, rank=3, continuation=skipped)
    before = _mutations(after_rank1.fake)
    _assert_rejected_without_mutation(after_rank1, inputs, "C1_BATCH_ADMISSION_MISMATCH", before)


def test_rank2_rejects_incompatible_candidate(after_rank1):
    other = driver._selected(after_rank1.inputs.corpus)[2]["candidate"]["example_id"]
    with pytest.raises(ContractError, match="C1_PLAN_RANK_INVALID"):
        _next_dossier(after_rank1, plan_changes={"candidate_id": other})


@pytest.mark.parametrize("change", ["checkpoint", "previous", "manifest"])
def test_rank2_rejects_tampered_or_divergent_batch(after_rank1, change):
    if change == "checkpoint":
        inputs = _next_dossier(after_rank1)
        path = sorted((inputs.path("batch") / "checkpoints").glob("*.json"))[0]
        _replace(path, retry=1)
        match = "C1_BATCH_REOPEN_REJECTED"
    else:
        state = _reopen(after_rank1.inputs)
        key = "previous_checkpoint_sha256" if change == "previous" else "batch_manifest_sha256"
        inputs = _next_dossier(after_rank1, continuation={**_continuation(state), key: "a" * 64})
        match = "C1_BATCH_ADMISSION_MISMATCH"
    before = _mutations(after_rank1.fake)
    with pytest.raises(ContractError, match=match):
        driver.execute(inputs)
    assert _mutations(after_rank1.fake) == before
    assert not (inputs.directory / "execution-intent.json").exists()


def test_rank2_rejects_divergent_producer(after_rank1, monkeypatch):
    inputs = _next_dossier(after_rank1)
    changed = {**runner_implementation(), "extensions/s51_b_c1/runner.py": "0" * 64}
    monkeypatch.setattr("s51_b_c1.gcp_resumability.runner_implementation", lambda: changed)
    before = _mutations(after_rank1.fake)
    with pytest.raises(ContractError, match="C1_BATCH_REOPEN_REJECTED"):
        driver.execute(inputs)
    assert _mutations(after_rank1.fake) == before


def test_rank2_rejects_previous_session_without_terminal_shutdown(assembly, monkeypatch):
    with monkeypatch.context() as patch:
        patch.setattr(driver.DocumentControl, "close", lambda *args: "UNCONFIRMED")
        assert driver.execute(assembly.inputs)["status"] == "SHUTDOWN_UNCONFIRMED"
    state = _reopen(assembly.inputs)
    assert state["status"] == "AWAITING_SHUTDOWN_CONFIRMATION"
    assembly.fake.value["status"] = "TERMINATED"
    _recover_scheduling(assembly.fake)
    inputs = _next_dossier(assembly, rank=2, continuation=_continuation(state))
    before = _mutations(assembly.fake)
    _assert_rejected_without_mutation(assembly, inputs, "C1_BATCH_ADMISSION_MISMATCH", before)


@pytest.mark.parametrize("change", ["expired", "foreign", "reused_session"])
def test_rank2_rejects_expired_or_foreign_authorization(after_rank1, change):
    if change == "reused_session":
        # A decision naming the consumed rank-1 session cannot admit rank 2.
        inputs = _next_dossier(after_rank1, session_id=RANK1_SESSION)
        match = "C1_BATCH_ADMISSION_MISMATCH"
    else:
        inputs = _next_dossier(after_rank1)
        path = inputs.path("execution_authorization")
        if change == "expired":
            _replace(path, expires_at=(driver.utc() - timedelta(seconds=1)).isoformat())
            match = "S51_C1_GCP_EXECUTION_NOT_AUTHORIZED"
        else:
            _replace(path, session_id="s51-c1-authored-gcp-session-other")
            match = "C1_DOSSIER_BINDING_MISMATCH"
    before = _mutations(after_rank1.fake)
    _assert_rejected_without_mutation(after_rank1, inputs, match, before)


def test_rank2_rejects_overlapping_or_reused_outputs(after_rank1):
    reused = _next_dossier(after_rank1, "reuse", output="output")
    before = _mutations(after_rank1.fake)
    with pytest.raises(ContractError, match="C1_SESSION_OUTPUT_ALREADY_EXISTS"):
        driver.execute(reused)
    nested = _next_dossier(after_rank1, "nested", audit="batch/rank2-audit")
    with pytest.raises(ContractError, match="C1_OUTPUT_OVERLAP"):
        driver.execute(nested)
    assert _mutations(after_rank1.fake) == before


def test_rank2_without_recovery_a_is_rejected_before_scheduling(assembly):
    driver.execute(assembly.inputs)
    # The residual rank-1 scheduling is still configured on the TERMINATED VM.
    assert "terminationTime" in assembly.fake.value["scheduling"]
    inputs = _next_dossier(assembly)
    before = _mutations(assembly.fake)
    with pytest.raises(ContractError):
        driver.execute(inputs)
    assert _mutations(assembly.fake) == before
    assert not (inputs.directory / "execution-intent.json").exists()
    assert _reopen(assembly.inputs)["next_rank"] == 2


def test_concurrent_rank2_sessions_admit_only_one(after_rank1, monkeypatch):
    first = _next_dossier(after_rank1, "rank2a")
    others = [
        _next_dossier(after_rank1, name, session_id=f"{RANK2_SESSION}-{name}")
        for name in ("rank2b", "rank2c")
    ]
    seen: dict[str, str] = {}

    def attempt(stage: str, other: driver.Inputs) -> None:
        mutations = _mutations(after_rank1.fake)
        with pytest.raises(ContractError) as error:
            driver.execute(other)
        seen[stage] = str(error.value)
        assert _mutations(after_rank1.fake) == mutations
        assert not (other.directory / "execution-intent.json").exists()

    class Probe(list):
        def append(self, value):
            super().append(value)
            if value == ["start"] and "start" not in seen:
                attempt("start", others[0])  # VM state moved: S43 rejects first.

    after_rank1.fake.commands.calls = Probe(after_rank1.fake.commands.calls)
    original = driver.LiveExecutor.invoke

    def invoke(self, request, doc):
        if "transport" not in seen:
            attempt("transport", others[1])  # Ledger session OPEN: S51 admission rejects.
        return original(self, request, doc)

    monkeypatch.setattr(driver.LiveExecutor, "invoke", invoke)
    result = driver.execute(first)
    assert result["status"] == "DOCUMENT_SESSION_COMPLETED" and result["rank"] == 2
    assert seen == {
        "start": "SCHEDULING_CONCURRENT_CHANGE",
        "transport": "C1_BATCH_ADMISSION_MISMATCH",
    }
    state = _reopen(first)
    assert [s["ledger"]["session_id"] for s in state["sessions"]] == [
        RANK1_SESSION,
        RANK2_SESSION,
    ]
    # The same rank-2 dossier cannot run twice either.
    with pytest.raises(ContractError):
        driver.execute(first)


def test_readiness_reports_the_admitted_rank_without_mutation(after_rank1, monkeypatch, capsys):
    inputs = _next_dossier(after_rank1)
    monkeypatch.setattr(driver, "LlamaCppTokenCounter", lambda *a: None)
    monkeypatch.setattr(driver, "Preflight", lambda spec, counter: inputs.preflight)
    before = _mutations(after_rank1.fake)
    arguments = [str(inputs.directory), inputs.expected, "--tokenizer-runtime", "r", "--model", "m"]
    assert driver.main(arguments) == 0
    report = json.loads(capsys.readouterr().out)
    assert report["status"] == "READINESS_PASS"
    assert report["rank"] == 2 and report["completed_documents"] == 1
    assert _mutations(after_rank1.fake) == before and not inputs.path("audit").exists()


# Attempt boundary: the ledger TRANSPORT_STARTED mark precedes the executor guard, so no
# remote administrative call may run between that mark and the HTTP POST.


def _transport_started(inputs: driver.Inputs) -> int:
    path = inputs.path("ledger")
    if not path.exists():
        return 0
    with sqlite3.connect(f"file:{path}?mode=ro", uri=True) as connection:
        row = connection.execute(
            "SELECT count(*) FROM attempts WHERE status = 'TRANSPORT_STARTED'"
        ).fetchone()
    return int(row[0])


def _record_remote_observations(monkeypatch: pytest.MonkeyPatch, inputs: driver.Inputs) -> list:
    calls: list[tuple[bool, int]] = []
    original = control.GcpSessionControl.observe

    def observe(self):
        calls.append((self.attempt_window, _transport_started(inputs)))
        return original(self)

    monkeypatch.setattr(control.GcpSessionControl, "observe", observe)
    return calls


def test_remote_observation_never_runs_between_transport_start_and_post(assembly, monkeypatch):
    inputs = assembly.inputs
    calls = _record_remote_observations(monkeypatch, inputs)
    result = driver.execute(inputs)
    assert result["status"] == "DOCUMENT_SESSION_COMPLETED"
    assert _stages(_reopen(inputs)) == {"A05": "SUCCEEDED", "A06": "SUCCEEDED", "A08": "SUCCEEDED"}
    # Remote observation still precedes every POST (A05 before the increment, A06/A08
    # before their claims), but never while an attempt is TRANSPORT_STARTED.
    assert all(started == 0 for _, started in calls)
    assert sum(1 for window, _ in calls if window) >= 2


@pytest.mark.parametrize("rank", [1, 2])
def test_administrative_timeout_before_a05_claim_consumes_nothing(assembly, monkeypatch, rank):
    if rank == 2:
        driver.execute(assembly.inputs)
        _recover_scheduling(assembly.fake)
        inputs = _next_dossier(assembly)
    else:
        inputs = assembly.inputs
    before = _reopen(inputs)["ledger"] if rank == 2 else None
    failing = {"on": False}
    original_observe = control.GcpSessionControl.observe

    def observe(self):
        if failing["on"] and not self.attempt_window:
            raise ContractError("CLOUD_COMMAND_UNAVAILABLE_OR_TIMEOUT")
        return original_observe(self)

    def evidence(_inputs, control_):
        failing["on"] = True  # Only the observation that precedes the increment fails.
        return control_.audit / "synthetic-session.json"

    monkeypatch.setattr(control.GcpSessionControl, "observe", observe)
    monkeypatch.setattr(driver, "session_evidence", evidence)
    executors = len(assembly.executors)
    result = driver.execute(inputs)
    assert result["status"] == "ABORTED"
    assert result["reason"] == "CLOUD_COMMAND_UNAVAILABLE_OR_TIMEOUT"
    assert result["shutdown"] == "TERMINATED" and result["calls"] == 0
    assert len(assembly.executors) == executors  # No executor, no claim, no POST.
    if rank == 1:
        assert result["batch_status"] == "NOT_INITIALIZED"
        assert not inputs.path("ledger").exists()
    else:
        state = _reopen(inputs)
        assert state["status"] == "RESUMABLE" and state["next_rank"] == 2
        assert state["ledger"] == before
        assert [s["ledger"]["session_id"] for s in state["sessions"]] == [RANK1_SESSION]


def test_downstream_administrative_failure_consumes_only_that_stage(assembly, monkeypatch):
    inputs, fake = assembly.inputs, assembly.fake
    original = driver.DocumentControl.observe_before_claim

    def observe_before_claim(self):
        original(self)
        self.deferred_failure = "CLOUD_COMMAND_UNAVAILABLE_OR_TIMEOUT"

    monkeypatch.setattr(driver.DocumentControl, "observe_before_claim", observe_before_claim)
    result = driver.execute(inputs)
    # Raising before the A06 claim would leave a claimed session without a checkpoint
    # (BLOCKED batch); the deferred failure blocks only the A06 POST, as before.
    assert assembly.executors[0].calls == 1
    assert result["status"] == "ABORTED"
    assert result["reason"] == "CLOUD_COMMAND_UNAVAILABLE_OR_TIMEOUT"
    assert result["shutdown"] == "TERMINATED" and result["finalized"] is True
    state = _reopen(inputs)
    assert state["status"] == "RESUMABLE" and state["next_rank"] == 2
    assert _stages(state) == {"A05": "SUCCEEDED", "A06": "OPERATIONAL_ERROR", "A08": "SKIPPED"}
    assert [(a["agent"], a["status"]) for a in state["ledger"]["attempts"]] == [
        ("A05", "SUCCESS"),
        ("A06", "OPERATIONAL_ERROR"),
    ]
    assert fake.commands.calls.count(["start"]) == 1


@pytest.mark.parametrize("loss", ["tunnel", "watchdog", "revoked"])
def test_local_loss_inside_attempt_window_blocks_the_post(assembly, monkeypatch, loss):
    inputs, fake = assembly.inputs, assembly.fake
    original = driver.DocumentControl.observe_before_claim

    def observe_before_claim(self):
        original(self)  # Remote observation succeeds before the A06 claim ...
        if loss == "tunnel":  # ... and a local condition is lost before the POST.
            self.tunnel = Mock(poll=Mock(return_value=255))
        elif loss == "watchdog":
            self.watchdog.poll.return_value = 1
        else:
            _replace(inputs.path("execution_authorization"), revoked=True)

    monkeypatch.setattr(driver.DocumentControl, "observe_before_claim", observe_before_claim)
    result = driver.execute(inputs)
    # No HTTP after the loss, no retry; the stage is consumed conservatively.
    assert assembly.executors[0].calls == 1
    assert assembly.executors[0].agents == ["classification"]
    assert result["status"] in {"ABORTED", "FINALIZATION_UNCONFIRMED"}
    assert result["shutdown"] == "TERMINATED" and fake.commands.calls.count(["stop"]) == 1
    expected = {"tunnel": "TUNNEL_LOST", "watchdog": "WATCHDOG_LOST"}.get(loss)
    if expected is not None:
        assert result["reason"] == expected
    stages = {
        a["agent"]: a["status"]
        for a in BatchAttemptLedger(
            inputs.path("ledger"),
            corpus_sha256=inputs.authorization["corpus_sha256"],
            max_attempts=inputs.authorization["max_attempts_aggregated"],
            max_total_tokens=inputs.authorization["max_total_tokens"],
        ).snapshot()["attempts"]
    }
    assert stages == {"A05": "SUCCESS", "A06": "OPERATIONAL_ERROR"}
