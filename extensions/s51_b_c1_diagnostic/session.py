"""One F diagnostic session: three sealed failed requests, each sent at most once.

Composition, not a new lifecycle. A session reuses, unchanged:

- S41 `supervised_run` (claim of the execution decision, guard, receipts, close);
- the C1 S42/S43 control (`DocumentControl`: scheduling, watchdog lease, SSH/IAP tunnel,
  observation, STOP) with only `load_plan` narrowed to the group's three documents;
- `session_evidence`, `cleanup_scheduling`, `wait_operations_settled` of the C1 driver;
- S49 `LiveExecutor` with the exact token preflight, and the C1 GCP runtime check
  before every transport;
- the C1-v2 producer's request builder and parser, through `authorization.rebuild`.

What differs from a C1 document session is only what F needs: the inputs are the
sealed failed requests (never a new request), the C1 batch and ledger are read only,
items are independent (an invalid response does not stop the session), a remote
observation failure stops the session BEFORE the next claim (no item is consumed
without transport being possible), and the raw response is retained privately.
"""

from __future__ import annotations

import hashlib
from dataclasses import asdict
from datetime import datetime
from pathlib import Path
from typing import Any, Callable

from s39_p import storage
from s41_p.contracts import Approval, Limits, require
from s41_p.workflow import run as supervised_run
from s42_p.cloud import utc
from s42_p.control import Config
from s43_p.rehearsal import validate_temporal_projection
from s43_p.safety import AdministrativeShutdownGuard, ShutdownPlan, validate_authorization
from s43_p.session_cleanup import validate_cleanup_authorization
from s49.executor import LiveExecutor, verify_generation
from s49.token_preflight import Preflight
from s51_a.corpus import reopen as reopen_corpus
from s51_b_c1 import runner as c1_runner
from s51_b_c1.authorization import _selected, validate_gcp_execution_authorization
from s51_b_c1.c1v2_protocol import parse as c1v2_parse
from s51_b_c1.gcp_resumability import reopen_gcp_live_resumable
from s51_b_c1.gcp_runtime import verify_gcp_runtime
from s51_b_c1.runner import AGENTS
from s51_b_c1_operational import driver as c1

from aries.classification.contracts import instant_from_json
from aries.contracts import ContractError
from aries.extraction.workflow import file_hash
from aries.preprocessing import PreparedDocument
from aries.preprocessing.contracts import fingerprint

from . import authorization as f_authorization
from .binding import implementation, require_versioned_live_entrypoint
from .registry import Registry

DOSSIER_SCHEMA = "s51-c1v2-f-diagnostic-dossier-v1"
RECEIPT_SCHEMA = "s51-c1v2-f-diagnostic-supervisor-receipt-v1"
APPROVAL_PURPOSE = "S51_C1V2_F_DIAGNOSTIC_SESSION"
PLAN_KEYS = {
    "mode",
    "campaign",
    "diagnostic_authorization_sha256",
    "limits",
    "corpus_sha256",
    "authorization_sha256",
    "local_authorization_sha256",
    "rights_sha256",
    "token_preflight",
}
CAMPAIGN_KEYS = {"campaign_id", "slot", "session_ids"}
PATH_KEYS = {
    "authorization",
    "execution_authorization",
    "local_authorization",
    "rights",
    "corpus",
    "known_hosts",
    "batch",
    "ledger",
    "diagnostic_authorization",
    "registry",
    "audit",
    "output",
    "cleanup",
}


def reopen_c1(batch: Path, ledger: Path, corpus: dict[str, Any]) -> dict[str, Any]:
    """Read-only canonical reopening of the sealed C1-v2 batch."""
    try:
        return reopen_gcp_live_resumable(batch, ledger, corpus)
    except (ContractError, OSError, ValueError):
        raise ContractError("F_C1_BATCH_REOPEN_REJECTED") from None


def _plan_shape(plan: dict[str, Any]) -> None:
    campaign = plan.get("campaign")
    require(
        set(plan) == PLAN_KEYS
        and plan["mode"] == "LIVE"
        and isinstance(campaign, dict)
        and set(campaign) == CAMPAIGN_KEYS
        and isinstance(campaign["campaign_id"], str)
        and bool(campaign["campaign_id"].strip())
        and isinstance(campaign["session_ids"], list)
        and 1 <= len(campaign["session_ids"]) <= c1.MAX_PACK_SLOTS
        and all(isinstance(s, str) and bool(s.strip()) for s in campaign["session_ids"])
        and len(set(campaign["session_ids"])) == len(campaign["session_ids"])
        and type(campaign["slot"]) is int
        and 1 <= campaign["slot"] <= len(campaign["session_ids"]),
        "F_PLAN_INVALID",
    )


class DiagnosticInputs(c1.Inputs):
    """Reopen one hash-bound F slot; this does not grant permission.

    A subclass of the C1 `Inputs` only so the C1 session helpers reused here
    (`DocumentControl`, `session_evidence`, `cleanup_scheduling`) read the same
    attributes; `refresh` is F's own and never touches the C1 batch admission.
    """

    def __init__(self, directory: Path, expected: str, preflight: Preflight) -> None:
        self.directory = storage.private(directory)
        self.expected = expected
        self.preflight = preflight
        self.corpus: dict[str, Any] = {}
        self.c1: dict[str, Any] = {}
        # The group is resolved once, from the registry, and kept for the session.
        self.group_index: int | None = None
        self.slot = True
        self.refresh()

    def refresh(self) -> None:
        d = storage.unseal(self.directory / "dossier.json")
        require(
            fingerprint(d) == self.expected and d.get("schema") == DOSSIER_SCHEMA,
            "F_DOSSIER_CHANGED",
        )
        require(
            isinstance(d.get("paths"), dict) and set(d["paths"]) == PATH_KEYS, "F_DOSSIER_INVALID"
        )
        self.dossier = d
        require(d["software"] == implementation(), "F_SOFTWARE_CHANGED")
        self.plan = storage.unseal(self.directory / "plan.json")
        require(fingerprint(self.plan) == d["plan_sha256"], "F_PLAN_CHANGED")
        _plan_shape(self.plan)
        if not self.corpus:
            self.corpus = reopen_corpus(self.path("corpus"))
        require(fingerprint(self.corpus) == self.plan["corpus_sha256"], "F_CORPUS_CHANGED")
        if not self.c1:
            self.c1 = reopen_c1(self.path("batch"), self.path("ledger"), self.corpus)
        self.authorization = storage.unseal(self.path("authorization"))
        self.execution = storage.unseal(self.path("execution_authorization"))
        local = storage.unseal(self.path("local_authorization"))
        rights = storage.unseal(self.path("rights"))
        for key, value in (
            ("authorization", self.authorization),
            ("local_authorization", local),
            ("rights", rights),
        ):
            require(fingerprint(value) == self.plan[key + "_sha256"], "F_PLAN_BINDING_MISMATCH")
        now = utc()
        validate_gcp_execution_authorization(
            self.corpus, local, rights, self.authorization, self.execution, now
        )
        self.diagnostic = storage.unseal(self.path("diagnostic_authorization"))
        require(
            fingerprint(self.diagnostic) == self.plan["diagnostic_authorization_sha256"],
            "F_PLAN_BINDING_MISMATCH",
        )
        self.items = f_authorization.validate(
            self.diagnostic, self.corpus, self.c1, self.authorization, now
        )
        self.registry = Registry(self.diagnostic)
        require(self.registry.root == self.path("registry"), "F_DOSSIER_BINDING_MISMATCH")
        self.limits = Limits(**self.plan["limits"])
        config = storage.unseal(self.directory / "config.json")
        require(fingerprint(config) == d["config_sha256"], "CONFIG_CHANGED")
        self.config = Config(**{**config, "prompt_tokens": tuple(config["prompt_tokens"])})
        self.config.validate()
        self.shutdown = ShutdownPlan(**storage.unseal(self.directory / "shutdown-plan.json"))
        self.shutdown.validate()
        self.finish = instant_from_json(d["hard_success_deadline_utc"])
        window = validate_temporal_projection(self.limits, self.shutdown, self.finish)
        campaign = self.plan["campaign"]
        require(
            self.config.plan_sha256 == fingerprint(self.plan)
            and Path(self.config.plan_directory) == self.directory
            and Path(self.config.authorization_path)
            == self.directory / "shutdown-authorization.json"
            and self.config.mode == "LIVE"
            and self.config.local_port == 8080
            and self.shutdown.sha256 == self.execution["shutdown_plan_sha256"]
            and self.config.firewall_sha256 == self.execution["firewall_sha256"]
            and d["session_id"] == self.execution["session_id"]
            and d["session_id"] == campaign["session_ids"][campaign["slot"] - 1]
            and self.limits.max_calls == self.execution["max_calls_per_session"] == 3
            and self.limits.max_total_tokens == self.execution["max_tokens_per_session"]
            and self.limits.attempt_seconds <= 185
            and self.limits.continue_invalid is False,
            "F_DOSSIER_BINDING_MISMATCH",
        )
        require(utc() < window.stop_at, "SESSION_DEADLINE")
        c1_runner._operational_preflight(self.preflight)
        require(
            self.preflight.specification
            == self.plan["token_preflight"]
            == self.diagnostic["token_preflight"],
            "F_TOKEN_PREFLIGHT_CHANGED",
        )
        validate_authorization(
            storage.unseal(self.directory / "shutdown-authorization.json"), self.shutdown, utc()
        )
        require(
            file_hash(self.path("known_hosts")) == self.execution["ssh_host_key_sha256"],
            "F_HOST_KEY_CHANGED",
        )
        require(
            hashlib.sha256(d["challenge"].encode()).hexdigest()
            == self.execution["challenge_sha256"],
            "F_CHALLENGE_CHANGED",
        )
        cleanup = storage.unseal(self.directory / c1.CLEANUP_AUTHORIZATION)
        require(
            fingerprint(cleanup) == d["cleanup_authorization_sha256"],
            "F_CLEANUP_AUTHORIZATION_CHANGED",
        )
        validate_cleanup_authorization(cleanup, self.shutdown, utc())
        self.cleanup_authorization = cleanup
        if self.group_index is None:
            self.group_index = self.registry.pending_group()
        require(self.group_index is not None, "F_NO_PENDING_GROUP")
        assert self.group_index is not None
        by_key = {item["key"]: item for item in self.items}
        self.group = [by_key[key] for key in self.diagnostic["groups"][self.group_index]]

    def documents(self) -> list[PreparedDocument]:
        selected = _selected(self.corpus)
        return [
            PreparedDocument.from_mapping(selected[item["rank"] - 1]["prepared"])
            for item in self.group
        ]

    def admit(self) -> None:
        """Before any mutation and again before the S41 claim: the sealed batch is
        unchanged, no item of the group was ever claimed, and every request still
        rebuilds to its authorized hash with its authorized exact token count."""
        current = reopen_c1(self.path("batch"), self.path("ledger"), self.corpus)
        require(
            f_authorization.batch_binding(current) == self.diagnostic["c1_batch"],
            "F_C1_BATCH_CHANGED",
        )
        require(
            not any(self.registry.claimed(item["key"]) for item in self.group),
            "F_GROUP_NOT_PENDING",
        )
        for item in self.group:
            _, _, payload, _ = f_authorization.rebuild(
                self.corpus, self.c1, item["rank"], item["stage"]
            )
            prompt, reserve = c1_runner._preflight_values(self.preflight.check(payload, 0))
            require(
                (prompt, reserve) == (item["prompt_tokens"], item["output_reserve_tokens"]),
                "F_TOKEN_COUNT_CHANGED",
            )

    def admission_gate(self) -> None:
        """S41 before_claim: time, approvals, the unchanged batch and a pending group."""
        self.window_gate()
        self.admit()


class DiagnosticControl(c1.DocumentControl):
    """The C1 S42/S43 session control; only the supervised inputs differ."""

    def __init__(self, inputs: DiagnosticInputs) -> None:
        super().__init__(inputs)
        self.diagnostic = inputs

    def load_plan(self) -> tuple[dict[str, Any], list[Any]]:
        self.diagnostic.refresh()
        # S42 supervises exactly three inputs: here, three distinct sealed requests.
        return self.diagnostic.plan, list(self.diagnostic.documents())


class DiagnosticWorkload:
    schema = RECEIPT_SCHEMA

    def __init__(self, inputs: DiagnosticInputs, control: DiagnosticControl) -> None:
        self.inputs, self.control = inputs, control
        self.executor: LiveExecutor | None = None

    @property
    def calls(self) -> int:
        return self.executor.calls if self.executor is not None else 0

    def reopen(self, source: Path) -> tuple[dict[str, Any], list[PreparedDocument]]:
        require(source == self.inputs.directory, "F_SOURCE_CHANGED")
        return self.control.load_plan()

    def approval(self, path: Path | None, sha: str, mode: str, now: datetime) -> Approval:
        del now
        self.inputs.refresh()
        require(
            path == self.inputs.path("execution_authorization")
            and sha == fingerprint(self.inputs.plan)
            and mode == "LIVE",
            "F_APPROVAL_BINDING_MISMATCH",
        )
        a = self.inputs.execution
        return Approval(
            a["reference"],
            a["approved_by"],
            sha,
            mode,
            APPROVAL_PURPOSE,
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
        inputs, control = self.inputs, self.control
        require(key_file == Path(inputs.config.api_key_path), "F_KEY_CHANGED")
        assert key_file is not None
        inputs.admit()
        session_id = inputs.execution["session_id"]
        session_path = c1.session_evidence(inputs, control)
        try:
            control.observe()
            # Full guest probe once, before the first claim, as the C1 increment does.
            runtime = verify_gcp_runtime(inputs.execution, session_path)
        except Exception as error:
            return self._reference(output, [], c1.failure_code(error, "SESSION_FAILED"))
        gate_failures: list[str] = []

        def checked_guard() -> None:
            try:
                guard()
                control.guard_alive()
                control.observe()
                require(
                    (stop_at - utc()).total_seconds() > inputs.limits.attempt_seconds,
                    "INSUFFICIENT_TIME_FOR_ATTEMPT",
                )
            except Exception as error:
                gate_failures.append(c1.failure_code(error, "SESSION_FAILED"))
                raise

        executor = LiveExecutor(
            key_file,
            checked_guard,
            timeout=inputs.limits.attempt_seconds,
            max_calls=3,
            max_total_tokens=inputs.limits.max_total_tokens,
            token_preflight=inputs.preflight,
        )
        self.executor = executor
        observed_at = utc()
        outcomes: list[dict[str, Any]] = []
        stop: str | None = None
        reserved = 0
        control.attempt_window = True
        try:
            for position, item in enumerate(inputs.group):
                key = item["key"]
                try:
                    stage_request, document, payload, upstream = f_authorization.rebuild(
                        inputs.corpus, inputs.c1, item["rank"], item["stage"]
                    )
                    c1_runner._operational_preflight(inputs.preflight)
                    prompt, reserve = c1_runner._preflight_values(
                        inputs.preflight.check(payload, reserved)
                    )
                    require(
                        position < inputs.execution["max_calls_per_session"]
                        and reserved + prompt + reserve
                        <= inputs.execution["max_tokens_per_session"],
                        "F_SESSION_RESERVE_EXCEEDED",
                    )
                    if position:
                        # Unlike C1, F has no checkpoint to complete: a remote failure
                        # stops the session before this claim, so the item stays unsent
                        # and unconsumed.
                        control.observe_before_claim()
                        if control.deferred_failure is not None:
                            raise ContractError(control.deferred_failure)
                    current = verify_gcp_runtime(
                        inputs.execution,
                        session_path,
                        expected_process_identity=runtime["process_identity"],
                    )
                    require(
                        current["process_identity"] == runtime["process_identity"],
                        "F_RUNTIME_CHANGED_BEFORE_TRANSPORT",
                    )
                    inputs.registry.claim(
                        key,
                        session_id=session_id,
                        request_sha256=fingerprint(payload),
                        prompt_tokens=prompt,
                        output_reserve_tokens=reserve,
                    )
                except Exception as error:
                    stop = c1.failure_code(error, "F_PRECLAIM_FAILED")
                    break
                reserved += prompt + reserve
                inputs.registry.transport_started(key, session_id)
                outcome = self._send(
                    executor,
                    item,
                    session_id,
                    (stage_request, document, payload, upstream),
                    observed_at,
                )
                outcomes.append(outcome)
                if outcome["status"] == "OPERATIONAL_ERROR":
                    stop = gate_failures[0] if gate_failures else "F_OPERATIONAL_ERROR"
                    break
        finally:
            control.attempt_window = False
            control.deferred_failure = None
        return self._reference(output, outcomes, stop)

    def _send(
        self,
        executor: LiveExecutor,
        item: dict[str, Any],
        session_id: str,
        rebuilt: tuple[dict[str, Any], PreparedDocument, dict[str, Any], dict[str, Any]],
        observed_at: datetime,
    ) -> dict[str, Any]:
        """One transport; never repeated. The outcome follows the C1 runner exactly."""
        stage_request, document, payload, upstream = rebuilt
        key, registry, started = item["key"], self.inputs.registry, utc()
        try:
            generation = executor.invoke(stage_request, document)
        except Exception as error:
            registry.finish(
                key,
                session_id=session_id,
                status="OPERATIONAL_ERROR",
                reason=type(error).__name__,
                usage=None,
                response_sha256=None,
                started=started,
            )
            return {"key": key, "status": "OPERATIONAL_ERROR"}
        try:
            generation = verify_generation(asdict(generation), payload, "LIVE")
        except ContractError as error:
            registry.finish(
                key,
                session_id=session_id,
                status="INVALID_RESPONSE",
                reason=str(error),
                usage=None,
                response_sha256=None,
                started=started,
            )
            return {"key": key, "status": "INVALID_RESPONSE"}
        response = registry.retain(key, generation)
        status, reason = "SUCCEEDED", None
        try:
            c1v2_parse(
                AGENTS[item["stage"]],
                generation.final,
                document,
                {"chunks": []},
                upstream,
                observed_at,
            )
        except ContractError as error:
            status, reason = "INVALID_RESPONSE", str(error)
        registry.finish(
            key,
            session_id=session_id,
            status=status,
            reason=reason,
            usage=generation.usage,
            response_sha256=response,
            started=started,
        )
        return {"key": key, "status": status}

    def _reference(
        self, output: Path, outcomes: list[dict[str, Any]], stop: str | None
    ) -> tuple[list[str], int, str, str | None]:
        """S41 logical row: item states only, never content."""
        group = [item["key"] for item in self.inputs.group]
        complete = stop is None and [o["key"] for o in outcomes] == group
        summary = {"group": group, "outcomes": outcomes}
        storage.save(
            output / "diagnostic-reference.json",
            {
                "input": {
                    "campaign_id": self.inputs.plan["campaign"]["campaign_id"],
                    "slot": self.inputs.plan["campaign"]["slot"],
                    "group": group,
                },
                "method": {"name": "s51-c1v2-f-diagnostic", "mode": "LIVE"},
                "state": "SUCCEEDED" if complete else "OPERATIONAL_ERROR",
                "error_code": stop,
                "result": {"result_sha256": fingerprint(summary)},
                "summary": summary,
                "results_scope": f_authorization.RESULTS_SCOPE,
            },
        )
        return (
            ["diagnostic-reference.json"],
            self.calls,
            "COMPLETE" if complete else "ABORTED",
            stop,
        )


def execute_slot(inputs: DiagnosticInputs) -> dict[str, Any]:
    """One F session. S41 owns open/close even when the workload raises."""
    require_versioned_live_entrypoint()
    inputs.window_gate()
    inputs.admit()
    for name in ("audit", "output", "cleanup"):
        require(not inputs.path(name).exists(), "F_SESSION_OUTPUT_ALREADY_EXISTS")
    targets = [inputs.path(name) for name in ("registry", "audit", "output", "cleanup")]
    protected = [
        inputs.directory,
        inputs.path("corpus"),
        inputs.path("batch"),
        inputs.path("ledger"),
        inputs.path("execution_authorization").parent,
        inputs.path("diagnostic_authorization").parent,
    ]
    require(
        all(
            a != b and not a.is_relative_to(b) and not b.is_relative_to(a)
            for i, a in enumerate(targets)
            for b in targets[i + 1 :] + protected
        ),
        "F_OUTPUT_OVERLAP",
    )
    control = DiagnosticControl(inputs)
    control.gates()
    current = control.validate_before_scheduling()
    control.confirm_watchdog_lease_before_scheduling()
    require(
        control.validated_watchdog_lease_sha256 == inputs.execution["watchdog_lease_sha256"],
        "F_LEASE_CHANGED",
    )
    require(not control.cloud.operations(15), "CONCURRENT_OPERATION")
    safety = AdministrativeShutdownGuard(control.cloud)
    approval = storage.unseal(inputs.directory / "shutdown-authorization.json")
    command = safety.application_command(current, inputs.shutdown, approval, utc())
    inputs.admission_gate()
    group = [item["key"] for item in inputs.group]
    storage.save(
        inputs.directory / "execution-intent.json",
        {
            "dossier_sha256": inputs.expected,
            "group": group,
            "session_id": inputs.execution["session_id"],
            "at": utc().isoformat(),
        },
    )
    try:
        control.cloud.commands.run(command, 15)
    except ContractError:
        pass  # Uncertain: verified below instead of repeating the mutation.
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
        workload=DiagnosticWorkload(inputs, control),
    )
    states = {key: inputs.registry.state(key) for key in group}
    terminal: dict[str, Any] = {
        "status": result["status"],
        "reason": result["reason"],
        "group_index": inputs.group_index,
        "group": group,
        "items": states,
        "session_id": inputs.execution["session_id"],
        "shutdown": result["shutdown"],
        "calls": result["calls"],
        "supervisor_receipt": str(inputs.path("output") / "receipt.json"),
    }
    if result["shutdown"] == "TERMINATED":
        try:
            c1.wait_operations_settled(control.cloud, inputs.finish)
            settled = True
        except ContractError:
            settled = False
        terminal["operations_settled"] = settled
        if result["status"] == "COMPLETE" and settled:
            terminal["status"] = "DIAGNOSTIC_SESSION_COMPLETED"
    terminal["scheduling_cleanup"] = c1.cleanup_scheduling(inputs, control, result["shutdown"])
    # Bound in the registry: F4 admits an item only from a session closed TERMINATED.
    inputs.registry.close_session(inputs.execution["session_id"], terminal)
    storage.save(inputs.path("output") / "entrypoint-result.json", terminal)
    return terminal


def preclaim_abort(result: dict[str, Any]) -> bool:
    """Stopped before its first item claim: nothing sent or consumed, group still pending."""
    return (
        result.get("status") == "ABORTED"
        and result.get("calls") == 0
        and result.get("shutdown") == "TERMINATED"
        and all(state == "NOT_CLAIMED" for state in result.get("items", {}).values())
        and bool(result.get("items"))
    )
