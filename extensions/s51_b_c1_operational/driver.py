"""Import-safe C1 document-session composition over the existing S41/S42/S43 lifecycle.

One invocation executes exactly the next document of the existing C1 batch: rank 1
initializes it; later ranks reopen it read-only and must match the plan before any
mutation. Selection, attempts, checkpoints and finalization stay in S51.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
import time
from datetime import datetime
from pathlib import Path
from typing import Any, Callable, Sequence

from s37_gcp.config import InferenceError
from s39_p import storage
from s41_p.contracts import Approval, Limits, Observation, require
from s41_p.workflow import run as supervised_run
from s42_p.cloud import GCloud, utc
from s42_p.control import Config
from s43_p.rehearsal import GovernedRehearsalControl, validate_temporal_projection
from s43_p.safety import AdministrativeShutdownGuard, ShutdownPlan, validate_authorization
from s49.executor import LiveExecutor
from s49.generative_tokens import LlamaCppTokenCounter
from s49.token_preflight import Preflight
from s51_a.corpus import reopen as reopen_corpus
from s51_b_c1.authorization import (
    GCP_RETENTION,
    GCP_TARGET,
    _selected,
    validate_gcp_execution_authorization,
)
from s51_b_c1.gcp_resumability import (
    finalize_gcp_live_session,
    reopen_gcp_live_resumable,
    run_gcp_live_increment,
)
from s51_b_c1.gcp_runtime import SESSION_SCHEMA, _validate_session, _verify_tunnel
from s51_b_c1.runner import AGENTS, _operational_preflight, runner_implementation

from aries.classification.contracts import instant_from_json
from aries.contracts import ContractError
from aries.extraction.workflow import file_hash
from aries.preprocessing import PreparedDocument
from aries.preprocessing.contracts import fingerprint

SCHEMA = "s51-c1-document-operational-dossier-v2"
PLAN_KEYS = {
    "mode",
    "rank",
    "candidate_id",
    "continuation",
    "limits",
    "corpus_sha256",
    "authorization_sha256",
    "local_authorization_sha256",
    "rights_sha256",
    "token_preflight",
}
VERSIONED_LIVE_ENTRYPOINT = "s51_b_c1_operational.driver"
TERMINAL_WAIT_SECONDS = 10.0
# Batch states in which a sealed checkpoint still waits for the S42/S43 shutdown binding.
SHUTDOWN_BINDING_STATES = {
    "AWAITING_SHUTDOWN_CONFIRMATION",
    "SCIENTIFIC_EVIDENCE_PENDING_LEDGER",
    "FINALIZATION_EVIDENCE_PENDING_LEDGER",
}


def require_versioned_live_entrypoint(name: str | None = None) -> None:
    """Same S49 lesson: an ephemeral wrapper is re-imported by spawn workers."""
    if name is None:
        spec = getattr(sys.modules.get("__main__"), "__spec__", None)
        name = getattr(spec, "name", None)
    require(name == VERSIONED_LIVE_ENTRYPOINT, "VERSIONED_ENTRYPOINT_REQUIRED")


def implementation() -> dict[str, str]:
    """Bind the producer, the S37 transport/core (as S47-S49 do) and the lifecycle.

    Rechecked at every gate: spawned S49 workers re-import these files from disk.
    """
    root = Path(__file__).resolve().parents[2]
    result = storage.software()
    result.update(runner_implementation())
    for package in ("s41_p", "s42_p", "s43_p", "s51_b_c1_operational"):
        for path in sorted((root / "extensions" / package).glob("*.py")):
            result[str(path.relative_to(root))] = file_hash(path)
    return result


def failure_code(error: BaseException, default: str) -> str:
    """Same sanitization as S43: fixed upper-case codes only, never raw text."""
    code = str(error)
    if not code.isupper() or any(character.isspace() for character in code):
        return default
    return code


def plan_rank(plan: dict[str, Any], corpus: dict[str, Any]) -> int:
    """Static plan binding: one rank of the frozen order and the batch state it expects."""
    selected = _selected(corpus)
    rank = plan.get("rank")
    continuation = plan.get("continuation")
    require(
        set(plan) == PLAN_KEYS
        and type(rank) is int
        and 1 <= rank <= len(selected)
        and plan["candidate_id"] == selected[rank - 1]["candidate"]["example_id"]
        and isinstance(continuation, dict)
        and set(continuation)
        == {"completed_documents", "previous_checkpoint_sha256", "batch_manifest_sha256"}
        and continuation["completed_documents"] == rank - 1,
        "C1_PLAN_RANK_INVALID",
    )
    assert isinstance(rank, int) and isinstance(continuation, dict)
    hashes = (continuation["previous_checkpoint_sha256"], continuation["batch_manifest_sha256"])
    if rank == 1:
        require(hashes == (None, None), "C1_PLAN_RANK_INVALID")
    else:
        require(
            all(
                isinstance(value, str)
                and len(value) == 64
                and all(c in "0123456789abcdef" for c in value)
                for value in hashes
            ),
            "C1_PLAN_RANK_INVALID",
        )
    return rank


def admit_batch(inputs: Inputs) -> list[str]:
    """Read-only admission of the planned rank; never creates or repairs the batch.

    Returns the fingerprints of the sealed checkpoint prefix this session preserves.
    """
    rank, continuation = inputs.rank, inputs.plan["continuation"]
    batch, ledger = inputs.path("batch"), inputs.path("ledger")
    if rank == 1:
        require(not batch.exists() and not ledger.exists(), "C1_BATCH_ALREADY_EXISTS")
        return []
    require(batch.exists() and ledger.exists(), "C1_BATCH_NOT_FOUND")
    try:
        state = reopen_gcp_live_resumable(batch, ledger, inputs.corpus)
    except (ContractError, InferenceError, OSError, ValueError):
        raise ContractError("C1_BATCH_REOPEN_REJECTED") from None
    prefix = [fingerprint(checkpoint) for checkpoint in state["checkpoints"]]
    sessions = [session["ledger"] for session in state["sessions"]]
    require(
        state["status"] == "RESUMABLE"
        and state["next_rank"] == rank
        and state["completed_documents"] == len(prefix) == len(sessions) == rank - 1
        and all(session["status"] == "TERMINATED" for session in sessions)
        and inputs.execution["session_id"] not in {s["session_id"] for s in sessions}
        and prefix[-1] == continuation["previous_checkpoint_sha256"]
        and fingerprint(state["manifest"]) == continuation["batch_manifest_sha256"],
        "C1_BATCH_ADMISSION_MISMATCH",
    )
    return prefix


class Inputs:
    """Reopen one hash-bound private assembly; this does not grant permission."""

    def __init__(self, directory: Path, expected: str, preflight: Preflight) -> None:
        self.directory = storage.private(directory)
        self.expected = expected
        self.preflight = preflight
        # The frozen corpus is fully inspected once; the session transmits this
        # in-memory copy, and later gates keep its hash bound to the plan.
        self.corpus: dict[str, Any] = {}
        self.refresh()

    def path(self, name: str) -> Path:
        return storage.private(Path(self.dossier["paths"][name]))

    def refresh(self) -> None:
        d = storage.unseal(self.directory / "dossier.json")
        require(fingerprint(d) == self.expected and d.get("schema") == SCHEMA, "C1_DOSSIER_CHANGED")
        self.dossier = d
        require(d["software"] == implementation(), "C1_SOFTWARE_CHANGED")
        self.plan = storage.unseal(self.directory / "plan.json")
        require(fingerprint(self.plan) == d["plan_sha256"], "C1_PLAN_CHANGED")
        if not self.corpus:
            self.corpus = reopen_corpus(self.path("corpus"))
        require(fingerprint(self.corpus) == self.plan["corpus_sha256"], "C1_CORPUS_CHANGED")
        self.rank = plan_rank(self.plan, self.corpus)
        self.authorization = storage.unseal(self.path("authorization"))
        self.execution = storage.unseal(self.path("execution_authorization"))
        local = storage.unseal(self.path("local_authorization"))
        rights = storage.unseal(self.path("rights"))
        for key, value in (
            ("authorization", self.authorization),
            ("local_authorization", local),
            ("rights", rights),
        ):
            require(fingerprint(value) == self.plan[key + "_sha256"], "C1_PLAN_BINDING_MISMATCH")
        validate_gcp_execution_authorization(
            self.corpus, local, rights, self.authorization, self.execution, utc()
        )
        self.limits = Limits(**self.plan["limits"])
        config = storage.unseal(self.directory / "config.json")
        require(fingerprint(config) == d["config_sha256"], "CONFIG_CHANGED")
        self.config = Config(**{**config, "prompt_tokens": tuple(config["prompt_tokens"])})
        self.config.validate()
        self.shutdown = ShutdownPlan(**storage.unseal(self.directory / "shutdown-plan.json"))
        self.shutdown.validate()
        self.finish = instant_from_json(d["hard_success_deadline_utc"])
        window = validate_temporal_projection(self.limits, self.shutdown, self.finish)
        require(
            self.config.plan_sha256 == fingerprint(self.plan)
            and Path(self.config.plan_directory) == self.directory
            and Path(self.config.authorization_path)
            == self.directory / "shutdown-authorization.json"
            and self.config.mode == self.plan["mode"] == "LIVE"
            and self.config.local_port == 8080
            and self.shutdown.sha256 == self.execution["shutdown_plan_sha256"]
            and self.config.firewall_sha256 == self.execution["firewall_sha256"]
            and d["session_id"] == self.execution["session_id"]
            and self.limits.max_calls == self.execution["max_calls_per_session"] == 3
            and self.limits.max_total_tokens == self.execution["max_tokens_per_session"]
            and self.limits.attempt_seconds <= 185
            and self.limits.continue_invalid is False,
            "C1_DOSSIER_BINDING_MISMATCH",
        )
        require(utc() < window.stop_at, "SESSION_DEADLINE")
        _operational_preflight(self.preflight)
        require(
            self.preflight.specification == self.plan["token_preflight"],
            "C1_TOKEN_PREFLIGHT_CHANGED",
        )
        validate_authorization(
            storage.unseal(self.directory / "shutdown-authorization.json"), self.shutdown, utc()
        )
        require(
            file_hash(self.path("known_hosts")) == self.execution["ssh_host_key_sha256"],
            "C1_HOST_KEY_CHANGED",
        )
        require(
            hashlib.sha256(d["challenge"].encode()).hexdigest()
            == self.execution["challenge_sha256"],
            "C1_CHALLENGE_CHANGED",
        )

    def admission_gate(self) -> None:
        """S41 before_claim: time, approvals and the unchanged batch state."""
        self.window_gate()
        admit_batch(self)

    def window_gate(self) -> None:
        self.refresh()
        require(
            utc() >= instant_from_json(self.shutdown.start_not_before_utc),
            "SESSION_START_NOT_YET_AUTHORIZED",
        )
        require(
            (instant_from_json(self.shutdown.planned_stop_utc) - utc()).total_seconds()
            >= self.config.boot_seconds + self.limits.attempt_seconds,
            "SESSION_RESERVE_INSUFFICIENT",
        )


class PinnedCloud(GCloud):
    """Only add the approved host-key file to the existing SSH command builder."""

    def __init__(self, known_hosts: Path) -> None:
        super().__init__()
        self.known_hosts = known_hosts

    def ssh(self, key: Path) -> list[str]:
        return super().ssh(key) + [f"--ssh-flag=-oUserKnownHostsFile={self.known_hosts}"]


class DocumentControl(GovernedRehearsalControl):
    """S43 control for one document session.

    Inside the S51 increment (`attempt_window`), the attempt boundary is the ledger
    TRANSPORT_STARTED mark, which precedes the executor guard. There, observation is
    local only (approvals, plan, watchdog, tunnel, deadline): the remote administrative
    observation (GCE, scheduling, firewall, guest probe, health) runs before each claim,
    so an administrative timeout cannot consume an attempt that never reached the model.
    """

    attempt_window = False
    deferred_failure: str | None = None

    def __init__(self, inputs: Inputs) -> None:
        self.inputs = inputs
        super().__init__(
            inputs.config,
            inputs.directory / "operations-approval.json",
            inputs.path("audit"),
            shutdown_plan=inputs.shutdown,
            shutdown_authorization=inputs.directory / "shutdown-authorization.json",
            success_deadline=inputs.finish,
            enable_mutations=True,
            cloud=PinnedCloud(inputs.path("known_hosts")),
        )

    def load_plan(self) -> tuple[dict[str, Any], list[Any]]:
        self.inputs.refresh()
        source = _selected(self.inputs.corpus)[self.inputs.rank - 1]
        doc = PreparedDocument.from_mapping(source["prepared"])
        # S42's three slots describe A05/A06/A08 on ONE document, not three inputs.
        return self.inputs.plan, [doc, doc, doc]

    def plan_authorization_gate(self) -> None:
        self.inputs.refresh()
        self.shutdown_authorization_gate()

    def observe(self) -> Observation:
        if not self.attempt_window:
            return super().observe()
        self.gates()
        self.guard_alive()
        self.remaining(1)
        require(self.claimed and not self.confirmed, "SESSION_NOT_OPEN")
        require(self.tunnel is not None and self.tunnel.poll() is None, "TUNNEL_LOST")
        if self.deferred_failure is not None:
            raise ContractError(self.deferred_failure)
        require(self.last_observation is not None, "OBSERVATION_REQUIRED")
        assert self.last_observation is not None
        return self.last_observation

    def observe_before_claim(self) -> None:
        """Remote observation before a downstream claim; a failure blocks that POST.

        Raising here, inside the increment, would leave a claimed session without a
        checkpoint (BLOCKED for the whole batch), so the failure is deferred to the
        in-attempt guard, which consumes only that stage, as before.
        """
        self.deferred_failure = None
        try:
            super().observe()
        except Exception as error:
            self.deferred_failure = failure_code(error, "SESSION_FAILED")


def session_evidence(inputs: Inputs, control: DocumentControl) -> Path:
    """Capture only the tunnel actually owned by the live S42 controller."""
    control.guard_alive()
    require(
        control.claimed and control.active_seen and control.tunnel is not None,
        "C1_SESSION_NOT_OPEN",
    )
    assert control.tunnel is not None
    require(control.tunnel.poll() is None, "C1_TUNNEL_LOST")
    pid = control.tunnel.pid
    raw = Path(f"/proc/{pid}/cmdline").read_bytes()
    value = {
        "schema": SESSION_SCHEMA,
        "session_id": inputs.execution["session_id"],
        "created_at": utc().isoformat(),
        "expires_at": min(
            instant_from_json(inputs.execution["expires_at"]),
            instant_from_json(inputs.shutdown.planned_stop_utc),
        ).isoformat(),
        "challenge": inputs.dossier["challenge"],
        "challenge_sha256": inputs.execution["challenge_sha256"],
        "target": GCP_TARGET,
        "ssh_key_path": inputs.config.ssh_key_path,
        "ssh_public_key_sha256": control.ssh_public_key_sha256,
        "known_hosts_path": str(inputs.path("known_hosts")),
        "ssh_host_key_sha256": inputs.execution["ssh_host_key_sha256"],
        "api_key_path": inputs.config.api_key_path,
        "local_host": "127.0.0.1",
        "local_port": 8080,
        "remote_host": "127.0.0.1",
        "remote_port": 8080,
        "tunnel_pid": pid,
        "tunnel_start_ticks": Path(f"/proc/{pid}/stat").read_text().split()[21],
        "tunnel_arguments_sha256": hashlib.sha256(raw).hexdigest(),
        "supervisor_state": "SESSION_OPEN",
        "watchdog_state": "ARMED",
        "shutdown_guard": "INDEPENDENT",
        "shutdown_plan_sha256": inputs.shutdown.sha256,
        "watchdog_lease_sha256": fingerprint(control.lease),
        "retention": GCP_RETENTION,
    }
    _validate_session(value, inputs.execution, utc())
    _verify_tunnel(value)
    path = control.audit / "c1-session.json"
    storage.save(path, value)
    return path


class DocumentWorkload:
    schema = "s51-c1-document-supervisor-receipt-v1"

    def __init__(self, inputs: Inputs, control: DocumentControl) -> None:
        self.inputs, self.control = inputs, control
        self.executor: LiveExecutor | None = None

    @property
    def calls(self) -> int:
        return self.executor.calls if self.executor is not None else 0

    def reopen(self, source: Path) -> tuple[dict[str, Any], list[PreparedDocument]]:
        require(source == self.inputs.directory, "C1_SOURCE_CHANGED")
        return self.control.load_plan()

    def approval(self, path: Path | None, sha: str, mode: str, now: datetime) -> Approval:
        del now
        self.inputs.refresh()
        require(
            path == self.inputs.path("execution_authorization")
            and sha == fingerprint(self.inputs.plan)
            and mode == "LIVE",
            "C1_APPROVAL_BINDING_MISMATCH",
        )
        a = self.inputs.execution
        return Approval(
            a["reference"],
            a["approved_by"],
            sha,
            mode,
            "S51_PROTOCOL_A_C1_DOCUMENT",
            a["expires_at"],
            a["revoked"],
        )

    def execute(
        self,
        source: Path,
        output: Path,
        guard: Callable[[], None],
        stop_at: datetime,
        key_file: Path | None,
    ) -> tuple[list[str], int, str, str | None]:
        del source
        guard()
        require(key_file == Path(self.inputs.config.api_key_path), "C1_KEY_CHANGED")
        assert key_file is not None
        # The batch may not have moved since admission; the increment then selects
        # exactly the planned rank, and the sealed prefix must survive unchanged.
        prefix = admit_batch(self.inputs)
        session_path = session_evidence(self.inputs, self.control)
        # A05 decides the whole document: its remote administrative observation runs here,
        # before the increment claims the session, so a failure leaves rank and batch as
        # they were (S41 ABORTED with the sanitized code, no attempt consumed).
        try:
            self.control.observe()
        except Exception as error:
            return [], 0, "ABORTED", failure_code(error, "SESSION_FAILED")

        gate_failures: list[str] = []

        def checked_guard() -> None:
            try:
                guard()
                self.control.guard_alive()
                self.control.observe()
                require(
                    (stop_at - utc()).total_seconds() > self.inputs.limits.attempt_seconds,
                    "INSUFFICIENT_TIME_FOR_ATTEMPT",
                )
            except Exception as error:
                # The runner records this as a consumed OPERATIONAL_ERROR attempt (its
                # TRANSPORT_STARTED mark precedes invoke); S41 must not report COMPLETE.
                gate_failures.append(failure_code(error, "SESSION_FAILED"))
                raise

        # One logical executor shares the S49 call/token caps across A05/A06/A08.
        executor = LiveExecutor(
            key_file,
            checked_guard,
            timeout=self.inputs.limits.attempt_seconds,
            max_calls=3,
            max_total_tokens=self.inputs.limits.max_total_tokens,
            token_preflight=self.inputs.preflight,
        )
        self.executor = executor

        def factory(agent: str) -> LiveExecutor:
            # The runner calls the factory before each claim; downstream stages refresh
            # the remote observation here, never between TRANSPORT_STARTED and the POST.
            if agent != AGENTS["A05"]:
                self.control.observe_before_claim()
            return executor

        self.control.attempt_window = True
        try:
            state = run_gcp_live_increment(
                self.inputs.corpus,
                self.inputs.authorization,
                self.inputs.path("batch"),
                self.inputs.path("ledger"),
                self.inputs.preflight,
                executor_factory=factory,
                execution_authorization_path=self.inputs.path("execution_authorization"),
                local_authorization_path=self.inputs.path("local_authorization"),
                gcp_rights_path=self.inputs.path("rights"),
                gcp_session_path=session_path,
            )
        finally:
            self.control.attempt_window = False
            self.control.deferred_failure = None
        rank = self.inputs.rank
        require(
            state["completed_documents"] == rank
            and [fingerprint(c) for c in state["checkpoints"][: rank - 1]] == prefix
            and state["checkpoints"][rank - 1]["session_id"] == self.inputs.execution["session_id"],
            "C1_INCREMENT_RANK_MISMATCH",
        )
        gate = gate_failures[0] if gate_failures else None
        # S41's logical receipt references the sealed checkpoint, as S49 does for its
        # graph envelope; per-agent outcomes stay authoritative in the S51 ledger.
        storage.save(
            output / "scientific-reference.json",
            {
                "input": {"rank": rank, "candidate_id": self.inputs.plan["candidate_id"]},
                "method": {"name": "s51-protocol-a-c1", "mode": "LIVE"},
                "state": "SUCCEEDED" if gate is None else "OPERATIONAL_ERROR",
                "error_code": gate,
                "result": {"result_sha256": fingerprint(state["checkpoints"][rank - 1])},
                "batch_status": state["status"],
            },
        )
        status = "COMPLETE" if gate is None else "ABORTED"
        return ["scientific-reference.json"], self.calls, status, gate


def wait_terminal(audit: Path, deadline: datetime, lease_sha256: str) -> None:
    """Bounded read-only wait; never issue STOP or infer success from silence."""
    end = time.monotonic() + min(
        TERMINAL_WAIT_SECONDS, max(0.0, (deadline - utc()).total_seconds())
    )
    while True:
        try:
            value = storage.unseal(audit / "watchdog-terminal.json")
        except (ContractError, InferenceError, ValueError, OSError):
            # The watchdog writes exclusively but not atomically: partial JSON is pending.
            if time.monotonic() >= end:
                raise ContractError("C1_WATCHDOG_TERMINAL_UNAVAILABLE") from None
            time.sleep(min(0.05, max(0.0, end - time.monotonic())))
            continue
        require(
            value.get("lease_sha256") == lease_sha256
            and value.get("schema") == "s42-watchdog-terminal-v1"
            and value.get("status") == "COMPLETED"
            and value.get("code") is None
            and value.get("result") in {"ALREADY_CONFIRMED", "TERMINATED"},
            "C1_WATCHDOG_TERMINAL_REJECTED",
        )
        return


def bind_shutdown(inputs: Inputs, control: DocumentControl) -> dict[str, Any]:
    """After a confirmed S42 shutdown only; the S51 ledger decides admissibility."""
    batch, ledger = inputs.path("batch"), inputs.path("ledger")
    session_id = inputs.execution["session_id"]
    if not (batch.exists() and ledger.exists()):
        return {"batch_status": "NOT_INITIALIZED", "finalized": False, "next_rank": None}
    try:
        state = reopen_gcp_live_resumable(batch, ledger, inputs.corpus)
        if state["status"] in SHUTDOWN_BINDING_STATES:
            wait_terminal(control.audit, inputs.finish, inputs.execution["watchdog_lease_sha256"])
            state = finalize_gcp_live_session(
                batch, ledger, inputs.corpus, session_id, control.audit
            )
    except (ContractError, InferenceError, OSError, ValueError):
        return {"batch_status": "FINALIZATION_UNCONFIRMED", "finalized": False, "next_rank": None}
    rank = inputs.rank
    # Only the current session is bound; earlier sessions were terminated at admission.
    finalized = (
        state["completed_documents"] == rank
        and len(state["sessions"]) == rank
        and state["sessions"][-1]["ledger"]["session_id"] == session_id
        and state["sessions"][-1]["ledger"]["status"] == "TERMINATED"
    )
    return {
        "batch_status": state["status"],
        "finalized": finalized,
        "next_rank": state["next_rank"],
    }


def execute(inputs: Inputs) -> dict[str, Any]:
    """One document session. S41 owns open/close even when the workload raises."""
    require_versioned_live_entrypoint()
    inputs.window_gate()
    admit_batch(inputs)
    # Batch and ledger are shared by the campaign; audit and output belong to one session.
    for name in ("audit", "output"):
        require(not inputs.path(name).exists(), "C1_SESSION_OUTPUT_ALREADY_EXISTS")
    targets = [inputs.path(name) for name in ("batch", "ledger", "audit", "output")]
    # S41 protects the approval parent and writes its used-* claim there.
    protected = [
        inputs.directory,
        inputs.path("corpus"),
        inputs.path("execution_authorization").parent,
    ]
    require(
        all(
            a != b and not a.is_relative_to(b) and not b.is_relative_to(a)
            for i, a in enumerate(targets)
            for b in targets[i + 1 :] + protected
        ),
        "C1_OUTPUT_OVERLAP",
    )
    control = DocumentControl(inputs)
    control.gates()
    current = control.validate_before_scheduling()
    control.confirm_watchdog_lease_before_scheduling()
    require(
        control.validated_watchdog_lease_sha256 == inputs.execution["watchdog_lease_sha256"],
        "C1_LEASE_CHANGED",
    )
    require(not control.cloud.operations(15), "CONCURRENT_OPERATION")
    safety = AdministrativeShutdownGuard(control.cloud)
    approval = storage.unseal(inputs.directory / "shutdown-authorization.json")
    command = safety.application_command(current, inputs.shutdown, approval, utc())
    inputs.admission_gate()
    storage.save(
        inputs.directory / "execution-intent.json",
        {
            "dossier_sha256": inputs.expected,
            "rank": inputs.rank,
            "candidate_id": inputs.plan["candidate_id"],
            "session_id": inputs.execution["session_id"],
            "at": utc().isoformat(),
        },
    )
    # A command error is uncertain, so verify instead of repeating the mutation.
    try:
        control.cloud.commands.run(command, 15)
    except ContractError:
        pass
    safety.verify_configured(control.cloud.describe(15), inputs.shutdown)
    result = supervised_run(
        inputs.directory,
        inputs.path("output"),
        expected_plan_sha256=inputs.config.plan_sha256,
        authorization=inputs.path("execution_authorization"),
        control=control,
        enable_live=True,
        key_file=Path(inputs.config.api_key_path),
        before_claim=inputs.admission_gate,
        diagnostics=True,
        workload=DocumentWorkload(inputs, control),
    )
    terminal: dict[str, Any] = {
        "status": result["status"],
        "reason": result["reason"],
        "rank": inputs.rank,
        "candidate_id": inputs.plan["candidate_id"],
        "session_id": inputs.execution["session_id"],
        "shutdown": result["shutdown"],
        "calls": result["calls"],
        "supervisor_receipt": str(inputs.path("output") / "receipt.json"),
        "batch_directory": str(inputs.path("batch")),
        "batch_status": None,
        "finalized": False,
        "next_rank": None,
    }
    # A sealed checkpoint is bound to a confirmed shutdown even if S41 later marked the
    # lifecycle ABORTED (for example a late STOP); unconfirmed shutdown never finalizes.
    if result["shutdown"] == "TERMINATED":
        terminal.update(bind_shutdown(inputs, control))
        if terminal["batch_status"] == "FINALIZATION_UNCONFIRMED":
            terminal["status"] = "FINALIZATION_UNCONFIRMED"
        elif terminal["finalized"] and result["status"] == "COMPLETE":
            terminal["status"] = "DOCUMENT_SESSION_COMPLETED"
    storage.save(inputs.path("output") / "entrypoint-result.json", terminal)
    return terminal


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("directory", type=Path)
    parser.add_argument("dossier_sha256")
    parser.add_argument("--tokenizer-runtime", type=Path, required=True)
    parser.add_argument("--model", type=Path, required=True)
    parser.add_argument("--execute-live", action="store_true")
    args = parser.parse_args(argv)
    try:
        plan = storage.unseal(args.directory / "plan.json")
        exact = Preflight(
            plan["token_preflight"], LlamaCppTokenCounter(args.tokenizer_runtime, args.model)
        )
        inputs = Inputs(args.directory, args.dossier_sha256, exact)
        result = (
            execute(inputs)
            if args.execute_live
            else {
                "status": "READINESS_PASS",
                "rank": inputs.rank,
                "candidate_id": inputs.plan["candidate_id"],
                "completed_documents": len(admit_batch(inputs)),
                "generation_authorized_by_this_command": False,
            }
        )
    except Exception as error:
        code = failure_code(error, "C1_OPERATIONAL_GATE_FAILED")
        print(json.dumps({"status": "FAIL", "code": code}, sort_keys=True))
        return 2
    print(json.dumps(result, sort_keys=True))
    return 0 if result["status"] in {"READINESS_PASS", "DOCUMENT_SESSION_COMPLETED"} else 2


if __name__ == "__main__":
    raise SystemExit(main())
