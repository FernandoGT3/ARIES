"""Finalization race (STOP operation still running) and exceptional reconciliation.

Same synthetic boundaries as the driver tests. The canonical finalizer, the reopen, the
ledger, the runner and S41/S42/S43 run the real code; only cloud/tunnel/watchdog/HTTP
are synthetic.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "extensions"))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "experimental"))

from s39_p import storage
from s51_b_c1.gcp_resumability import finalize_gcp_live_session
from s51_b_c1.runner import runner_implementation
from s51_b_c1_operational import driver, reconcile
from test_s51_a import request_data as request_data
from test_s51_a_v2 import v2 as v2
from test_s51_b_c1_gcp_resumability import authored_corpus as authored_corpus
from test_s51_b_c1_operational_driver import (
    _mutations,
    _next_dossier,
    _recover_scheduling,
    _reopen,
    _sealed_files,
)
from test_s51_b_c1_operational_driver import assembly as assembly

from aries.contracts import ContractError
from aries.extraction.workflow import file_hash
from aries.preprocessing.contracts import fingerprint

PENDING = [{"name": "operation-stop", "status": "RUNNING", "operationType": "stop"}]


class Readback:
    """The finalizer's administrative boundary over the shared fake, with pending ops."""

    def __init__(self, fake: Any, pending: int) -> None:
        self.fake, self.pending = fake, pending

    def describe(self, timeout: float) -> dict[str, Any]:
        return self.fake.describe(timeout)

    def firewall(self, timeout: float) -> dict[str, Any]:
        return self.fake.firewall(timeout)

    def operations(self, timeout: float) -> list[dict[str, Any]]:
        if self.pending:
            self.pending -= 1
            return list(PENDING)
        return []


def _session_dir(inputs: driver.Inputs) -> Path:
    return inputs.path("batch") / "sessions" / inputs.execution["session_id"]


@pytest.fixture
def partial(assembly, monkeypatch):
    """Reproduce rank 4: finalizer seals evidence, then its readback sees STOP running."""
    real_wait = driver.wait_operations_settled
    monkeypatch.setattr(driver, "wait_operations_settled", lambda cloud, deadline: None)
    monkeypatch.setattr("s51_b_c1.gcp_resumability.GCloud", lambda: Readback(assembly.fake, 10**6))
    result = driver.execute(assembly.inputs)
    assert result["status"] == "FINALIZATION_UNCONFIRMED" and result["shutdown"] == "TERMINATED"
    session = _session_dir(assembly.inputs)
    assert (session / "supervision-evidence.json").exists()
    assert not (session / "shutdown-readback.json").exists()
    state = _reopen(assembly.inputs)
    assert state["status"] == "AWAITING_SHUTDOWN_CONFIRMATION"
    # The operation is DONE now; the same canonical finalizer still refuses (exclusive write).
    monkeypatch.setattr("s51_b_c1.gcp_resumability.GCloud", lambda: assembly.fake)
    monkeypatch.setattr(driver, "wait_operations_settled", real_wait)
    with pytest.raises(ContractError):
        finalize_gcp_live_session(
            assembly.inputs.path("batch"),
            assembly.inputs.path("ledger"),
            assembly.inputs.corpus,
            assembly.inputs.execution["session_id"],
            assembly.inputs.path("audit"),
        )
    assert _reopen(assembly.inputs)["ledger"] == state["ledger"]
    return assembly


def _reconcile(assembly: Any, name: str = "reconciliation") -> dict[str, Any]:
    inputs = assembly.inputs
    return reconcile.reconcile(inputs.directory, inputs.expected, assembly.ctx.root / name)


# Prevention in the driver ------------------------------------------------------------


def test_driver_waits_for_the_stop_operation_before_the_canonical_finalizer(assembly, monkeypatch):
    monkeypatch.setattr(driver, "OPERATIONS_POLL_SECONDS", 0.01)
    fake = assembly.fake
    readback = Readback(fake, 0)
    original_change = fake.change

    def change(action: str, timeout: float) -> dict[str, Any]:
        reply = original_change(action, timeout)
        if action == "stop":
            readback.pending = 3  # TERMINATED is visible while STOP is still RUNNING
        return reply

    monkeypatch.setattr(fake, "change", change)
    monkeypatch.setattr(fake, "operations", readback.operations)
    result = driver.execute(assembly.inputs)
    assert result["status"] == "DOCUMENT_SESSION_COMPLETED" and result["finalized"] is True
    assert readback.pending == 0
    readback_file = storage.unseal(_session_dir(assembly.inputs) / "shutdown-readback.json")
    assert readback_file["pending_operations"] == 0


def test_operation_pending_until_timeout_writes_nothing_and_stays_finalizable(
    assembly, monkeypatch
):
    monkeypatch.setattr(driver, "OPERATIONS_SETTLE_SECONDS", 0.2)
    monkeypatch.setattr(driver, "OPERATIONS_POLL_SECONDS", 0.05)
    fake = assembly.fake
    readback = Readback(fake, 0)
    original_change = fake.change

    def change(action: str, timeout: float) -> dict[str, Any]:
        reply = original_change(action, timeout)
        if action == "stop":
            readback.pending = 10**6
        return reply

    monkeypatch.setattr(fake, "change", change)
    monkeypatch.setattr(fake, "operations", readback.operations)
    result = driver.execute(assembly.inputs)
    assert result["status"] == "FINALIZATION_UNCONFIRMED"
    session = _session_dir(assembly.inputs)
    # Fail closed before the finalizer: no evidence sealed, so it can run later as is.
    assert not (session / "supervision-evidence.json").exists()
    readback.pending = 0
    state = finalize_gcp_live_session(
        assembly.inputs.path("batch"),
        assembly.inputs.path("ledger"),
        assembly.inputs.corpus,
        assembly.inputs.execution["session_id"],
        assembly.inputs.path("audit"),
    )
    assert state["status"] == "RESUMABLE" and state["next_rank"] == 2


# Exceptional reconciliation ----------------------------------------------------------


def test_reconciliation_completes_the_canonical_finalization(partial):
    inputs, fake = partial.inputs, partial.fake
    session = _session_dir(inputs)
    evidence_before = file_hash(session / "supervision-evidence.json")
    sealed_before = _sealed_files(inputs.path("batch"))
    checkpoints_before = [c for c in _reopen(inputs)["checkpoints"]]
    mutations = _mutations(fake)
    outcome = _reconcile(partial)
    assert outcome["status"] == "RECONCILED", outcome
    assert outcome["batch_status"] == "RESUMABLE" and outcome["next_rank"] == 2
    assert outcome["added_files"] == ["shutdown-readback.json", "terminal-receipt.json"]
    # Historical evidence untouched; the receipt binds exactly that evidence.
    assert file_hash(session / "supervision-evidence.json") == evidence_before
    receipt = storage.unseal(session / "terminal-receipt.json")
    assert receipt["supervision_evidence_sha256"] == fingerprint(
        storage.unseal(session / "supervision-evidence.json")
    )
    after = _sealed_files(inputs.path("batch"))
    assert {k: after[k] for k in sealed_before} == sealed_before
    state = _reopen(inputs)  # canonical reopen, no relaxed invariant
    assert state["checkpoints"] == checkpoints_before
    assert state["sessions"][-1]["ledger"]["status"] == "TERMINATED"
    assert state["manifest"]["producer"] == runner_implementation()
    assert _mutations(fake) == mutations  # no START, STOP or scheduling
    claim = storage.unseal(partial.ctx.root / "reconciliation" / "claim.json")
    assert claim["mutations_gcp"] == 0 and claim["executor_calls"] == 0
    assert claim["historical_evidence"]["supervision_evidence_sha256"] == evidence_before
    # The batch continues: the next rank runs normally.
    _recover_scheduling(fake)
    assert driver.execute(_next_dossier(partial))["status"] == "DOCUMENT_SESSION_COMPLETED"


def test_divergent_preexisting_evidence_is_refused_without_writes(partial):
    inputs = partial.inputs
    session = _session_dir(inputs)
    path = session / "supervision-evidence.json"
    value = storage.unseal(path)
    path.unlink()
    value["source_files"] = {**value["source_files"], "done.json": "0" * 64}
    storage.save(path, value)
    ledger = _reopen(inputs)["ledger"]
    outcome = _reconcile(partial)
    assert outcome["status"] == "NOT_RECONCILED"
    assert outcome["code"] == "C1_RECONCILIATION_EVIDENCE_DIVERGENT"
    assert outcome["session_files_unchanged"] is True
    assert not (session / "shutdown-readback.json").exists()
    assert _reopen(inputs)["ledger"] == ledger
    assert _reopen(inputs)["status"] == "AWAITING_SHUTDOWN_CONFIRMATION"


def test_inconsistent_shutdown_evidence_keeps_the_ledger_blocked(partial):
    inputs = partial.inputs
    terminal = inputs.path("audit") / "watchdog-terminal.json"
    value = storage.unseal(terminal)
    terminal.unlink()
    storage.save(terminal, {**value, "status": "FAILED"})
    outcome = _reconcile(partial)
    assert outcome["status"] == "NOT_RECONCILED"
    assert outcome["batch_status"] == "AWAITING_SHUTDOWN_CONFIRMATION"
    assert not (_session_dir(inputs) / "terminal-receipt.json").exists()


def test_failure_during_reconciliation_writes_nothing_and_can_be_retried(partial, monkeypatch):
    monkeypatch.setattr(reconcile, "SETTLE_SECONDS", 0.2)
    monkeypatch.setattr(driver, "OPERATIONS_POLL_SECONDS", 0.05)
    monkeypatch.setattr("s51_b_c1.gcp_resumability.GCloud", lambda: Readback(partial.fake, 10**6))
    outcome = _reconcile(partial, "attempt-1")
    assert outcome["status"] == "NOT_RECONCILED" and outcome["code"] == "C1_OPERATIONS_NOT_SETTLED"
    assert outcome["session_files_unchanged"] is True
    assert outcome["batch_status"] == "AWAITING_SHUTDOWN_CONFIRMATION"
    monkeypatch.setattr("s51_b_c1.gcp_resumability.GCloud", lambda: partial.fake)
    assert _reconcile(partial, "attempt-2")["status"] == "RECONCILED"


def test_second_reconciliation_and_existing_receipt_are_not_applicable(partial):
    assert _reconcile(partial)["status"] == "RECONCILED"
    ledger = _reopen(partial.inputs)["ledger"]
    with pytest.raises(ContractError, match="C1_RECONCILIATION_NOT_APPLICABLE"):
        _reconcile(partial, "again")
    assert not (partial.ctx.root / "again").exists()
    assert _reopen(partial.inputs)["ledger"] == ledger


def test_reconciliation_needs_the_partial_state(assembly):
    # A clean, never-finalized-yet batch does not exist here: nothing to reconcile.
    with pytest.raises(Exception):
        _reconcile(assembly)
    assert not (assembly.ctx.root / "reconciliation").exists()


def test_dry_run_cli_reports_applicability_without_writes(partial, capsys):
    inputs = partial.inputs
    before = _sealed_files(inputs.path("batch"))
    code = reconcile.main([str(inputs.directory), inputs.expected, str(partial.ctx.root / "dry")])
    report = json.loads(capsys.readouterr().out)
    assert code == 0 and report["status"] == "RECONCILIATION_APPLICABLE" and report["writes"] == 0
    assert report["readback"]["state"] == "TERMINATED"
    assert _sealed_files(inputs.path("batch")) == before
    assert not (partial.ctx.root / "dry").exists()


def test_reconciler_stays_outside_the_scientific_producer():
    assert "extensions/s51_b_c1_operational/reconcile.py" not in runner_implementation()
    assert "extensions/s51_b_c1_operational/reconcile.py" in driver.implementation()
