"""One C1-v3 session: up to three independent items of one phase, each sent at most once.

Composition over the F diagnostic session (ADR-052, item 2), which is imported and
never modified. Reused unchanged: S41 `supervised_run`, the C1 S42/S43 control through
F's `DiagnosticControl`, `session_evidence`, `cleanup_scheduling`,
`wait_operations_settled`, the S49 `LiveExecutor` with the exact preflight, the GCP
runtime check before every transport, F's `Registry` (claim before transport, never a
second claim) and F's `_send` (one transport, private retention, outcome by the
unchanged C1-v2 parser, that is, the P verdict). Variants are applied offline.

Only what binds F to its own authorization is reproduced here: the dossier gate (C1-v3
decision, E1 hash, C1-v3 software), the request rebuild (`decision.rebuild`), the S41
approval purpose, the logical reference row and the versioned entrypoint.
"""

from __future__ import annotations

import hashlib
import sys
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
from s49.executor import LiveExecutor
from s49.token_preflight import Preflight
from s51_a.corpus import reopen as reopen_corpus
from s51_b_c1 import runner as c1_runner
from s51_b_c1.authorization import validate_gcp_execution_authorization
from s51_b_c1.gcp_runtime import verify_gcp_runtime
from s51_b_c1_diagnostic.authorization import batch_binding
from s51_b_c1_diagnostic.registry import Registry
from s51_b_c1_diagnostic.session import (
    DiagnosticControl,
    DiagnosticInputs,
    DiagnosticWorkload,
    preclaim_abort,
    reopen_c1,
)
from s51_b_c1_operational import driver as c1

from aries.classification.contracts import instant_from_json
from aries.contracts import ContractError
from aries.extraction.workflow import file_hash
from aries.preprocessing.contracts import fingerprint

from . import binding
from . import decision as c1v3_decision
from . import scope as c1v3_scope

VERSIONED_LIVE_ENTRYPOINT = "s51_b_c1v3.driver"
DOSSIER_SCHEMA = "s51-c1v3-session-dossier-v1"
RECEIPT_SCHEMA = "s51-c1v3-supervisor-receipt-v1"
APPROVAL_PURPOSE = "S51_C1V3_SESSION"
COMPLETED = "C1V3_SESSION_COMPLETED"
PLAN_KEYS = {
    "mode",
    "campaign",
    "decision_sha256",
    "limits",
    "corpus_sha256",
    "authorization_sha256",
    "local_authorization_sha256",
    "rights_sha256",
    "token_preflight",
}
CAMPAIGN_KEYS = {"campaign_id", "phase", "slot", "session_ids"}
PATH_KEYS = {
    "authorization",
    "execution_authorization",
    "local_authorization",
    "rights",
    "corpus",
    "known_hosts",
    "batch",
    "ledger",
    "decision",
    "scope",
    "registry",
    "audit",
    "output",
    "cleanup",
}
__all__ = ["preclaim_abort"]


def require_versioned_live_entrypoint(name: str | None = None) -> None:
    """Spawned S49 workers re-import `__main__` from disk (S49 v5 lesson)."""
    if name is None:
        spec = getattr(sys.modules.get("__main__"), "__spec__", None)
        name = getattr(spec, "name", None)
    require(name == VERSIONED_LIVE_ENTRYPOINT, "VERSIONED_ENTRYPOINT_REQUIRED")


def _plan_shape(plan: dict[str, Any]) -> None:
    campaign = plan.get("campaign")
    require(
        set(plan) == PLAN_KEYS
        and plan["mode"] == "LIVE"
        and isinstance(campaign, dict)
        and set(campaign) == CAMPAIGN_KEYS
        and campaign["phase"] in c1v3_decision.PHASES
        and isinstance(campaign["campaign_id"], str)
        and bool(campaign["campaign_id"].strip())
        and isinstance(campaign["session_ids"], list)
        and 1 <= len(campaign["session_ids"]) <= c1.MAX_PACK_SLOTS
        and all(isinstance(s, str) and bool(s.strip()) for s in campaign["session_ids"])
        and len(set(campaign["session_ids"])) == len(campaign["session_ids"])
        and type(campaign["slot"]) is int
        and 1 <= campaign["slot"] <= len(campaign["session_ids"]),
        "C1V3_PLAN_INVALID",
    )


def pending_selection(registry: Registry, groups: list[list[str]]) -> tuple[int, list[str]] | None:
    """The first decision group that still has never-claimed items, and only those items.

    Groups and their order come from the decision and never change. A claimed item, in any
    state, is never selected again (zero retry), and a group whose items are all claimed is
    never reopened. A group interrupted after some claims therefore continues with its
    never-claimed items only (E1 section 14), in decision order: deterministic and auditable.
    """
    for index, group in enumerate(groups):
        keys = [key for key in group if not registry.claimed(key)]
        if keys:
            return index, keys
    return None


class C1v3Inputs(DiagnosticInputs):
    """Reopen one hash-bound C1-v3 slot; this does not grant permission."""

    def refresh(self) -> None:
        d = storage.unseal(self.directory / "dossier.json")
        require(
            fingerprint(d) == self.expected and d.get("schema") == DOSSIER_SCHEMA,
            "C1V3_DOSSIER_CHANGED",
        )
        require(
            isinstance(d.get("paths"), dict) and set(d["paths"]) == PATH_KEYS,
            "C1V3_DOSSIER_INVALID",
        )
        self.dossier = d
        require(d["software"] == binding.implementation(), "C1V3_SOFTWARE_CHANGED")
        binding.verify_preregistration()
        self.plan = storage.unseal(self.directory / "plan.json")
        require(fingerprint(self.plan) == d["plan_sha256"], "C1V3_PLAN_CHANGED")
        _plan_shape(self.plan)
        if not self.corpus:
            self.corpus = reopen_corpus(self.path("corpus"))
        require(fingerprint(self.corpus) == self.plan["corpus_sha256"], "C1V3_CORPUS_CHANGED")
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
            require(fingerprint(value) == self.plan[key + "_sha256"], "C1V3_PLAN_BINDING_MISMATCH")
        now = utc()
        validate_gcp_execution_authorization(
            self.corpus, local, rights, self.authorization, self.execution, now
        )
        self.diagnostic = storage.unseal(self.path("decision"))
        require(
            fingerprint(self.diagnostic) == self.plan["decision_sha256"]
            and self.diagnostic["phase"] == self.plan["campaign"]["phase"],
            "C1V3_PLAN_BINDING_MISMATCH",
        )
        self.a06 = None
        if self.diagnostic["phase"] == "A08":
            require(isinstance(d.get("a06_decision"), str), "C1V3_DOSSIER_INVALID")
            self.a06 = storage.unseal(storage.private(Path(d["a06_decision"])))
        self.scope = storage.unseal(self.path("scope"))
        require(fingerprint(self.scope) == self.diagnostic["scope_sha256"], "C1V3_SCOPE_CHANGED")
        c1v3_scope.validate(self.scope, self.corpus, self.authorization, now)
        self.scope_ledger = c1v3_scope.ScopeLedger(self.scope)
        if not getattr(self, "items", None):
            # Derivation reparses the A06 responses for A08: validated once per session;
            # `admit` rebuilds every request of the group before each mutation and claim.
            self.items = c1v3_decision.validate(
                self.diagnostic,
                self.corpus,
                self.c1,
                self.authorization,
                now,
                self.preflight,
                scope=self.scope,
                a06_decision=self.a06,
            )
        self.registry = Registry(self.diagnostic)
        require(self.registry.root == self.path("registry"), "C1V3_DOSSIER_BINDING_MISMATCH")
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
            "C1V3_DOSSIER_BINDING_MISMATCH",
        )
        require(utc() < window.stop_at, "SESSION_DEADLINE")
        c1_runner._operational_preflight(self.preflight)
        require(
            self.preflight.specification
            == self.plan["token_preflight"]
            == self.diagnostic["token_preflight"],
            "C1V3_TOKEN_PREFLIGHT_CHANGED",
        )
        validate_authorization(
            storage.unseal(self.directory / "shutdown-authorization.json"), self.shutdown, utc()
        )
        require(
            file_hash(self.path("known_hosts")) == self.execution["ssh_host_key_sha256"],
            "C1V3_HOST_KEY_CHANGED",
        )
        require(
            hashlib.sha256(d["challenge"].encode()).hexdigest()
            == self.execution["challenge_sha256"],
            "C1V3_CHALLENGE_CHANGED",
        )
        cleanup = storage.unseal(self.directory / c1.CLEANUP_AUTHORIZATION)
        require(
            fingerprint(cleanup) == d["cleanup_authorization_sha256"],
            "C1V3_CLEANUP_AUTHORIZATION_CHANGED",
        )
        validate_cleanup_authorization(cleanup, self.shutdown, utc())
        self.cleanup_authorization = cleanup
        if self.group_index is None:
            selection = pending_selection(self.registry, self.diagnostic["groups"])
            require(selection is not None, "C1V3_NO_PENDING_GROUP")
            assert selection is not None
            self.group_index, self.group_keys = selection
        by_key = {item["key"]: item for item in self.items}
        self.group = [by_key[key] for key in self.group_keys]

    def rebuild(self, item: dict[str, Any]) -> tuple[Any, ...]:
        return c1v3_decision.rebuild(self.diagnostic, self.corpus, self.c1, item, self.a06)

    def admit(self) -> None:
        """Before any mutation and again before the S41 claim: sealed batch unchanged,
        selected items never claimed, every request rebuilt to its hash and exact token
        count."""
        current = reopen_c1(self.path("batch"), self.path("ledger"), self.corpus)
        require(batch_binding(current) == self.diagnostic["c1_batch"], "C1V3_C1_BATCH_CHANGED")
        require(
            not any(self.registry.claimed(item["key"]) for item in self.group),
            "C1V3_GROUP_NOT_PENDING",
        )
        for item in self.group:
            _, _, payload, _ = self.rebuild(item)
            prompt, reserve = c1_runner._preflight_values(self.preflight.check(payload, 0))
            require(
                (prompt, reserve) == (item["prompt_tokens"], item["output_reserve_tokens"]),
                "C1V3_TOKEN_COUNT_CHANGED",
            )


class C1v3Control(DiagnosticControl):
    def load_plan(self) -> tuple[dict[str, Any], list[Any]]:
        self.diagnostic.refresh()
        documents = list(self.diagnostic.documents())
        # S42 describes three call slots; a shorter group repeats its last document,
        # as the C1 control repeats one document for A05/A06/A08.
        return self.diagnostic.plan, documents + documents[-1:] * (3 - len(documents))


class C1v3Workload(DiagnosticWorkload):
    schema = RECEIPT_SCHEMA
    inputs: C1v3Inputs

    def approval(self, path: Path | None, sha: str, mode: str, now: datetime) -> Approval:
        value = super().approval(path, sha, mode, now)
        return Approval(
            value.reference,
            value.approved_by,
            value.plan_sha256,
            value.mode,
            APPROVAL_PURPOSE,
            value.expires_at,
            value.revoked,
        )

    def execute(
        self,
        source: Path,
        output: Path,
        guard: Callable[[], None],
        stop_at: datetime,
        key_file: Path | None,
    ) -> tuple[list[str], int, str, str | None]:
        """F's loop with the C1-v3 rebuild: preflight, runtime check, claim, one send."""
        del source
        guard()
        inputs, control = self.inputs, self.control
        require(key_file == Path(inputs.config.api_key_path), "C1V3_KEY_CHANGED")
        assert key_file is not None
        inputs.admit()
        session_id = inputs.execution["session_id"]
        session_path = c1.session_evidence(inputs, control)
        try:
            control.observe()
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
                    rebuilt = inputs.rebuild(item)
                    payload = rebuilt[2]
                    c1_runner._operational_preflight(inputs.preflight)
                    prompt, reserve = c1_runner._preflight_values(
                        inputs.preflight.check(payload, reserved)
                    )
                    require(
                        (prompt, reserve) == (item["prompt_tokens"], item["output_reserve_tokens"])
                        and position < inputs.execution["max_calls_per_session"]
                        and reserved + prompt + reserve
                        <= inputs.execution["max_tokens_per_session"],
                        "C1V3_SESSION_RESERVE_EXCEEDED",
                    )
                    if position:
                        # A remote failure stops the session before this claim: the
                        # item stays unsent and unconsumed.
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
                        "C1V3_RUNTIME_CHANGED_BEFORE_TRANSPORT",
                    )
                    # Aggregate scope first (exclusive, never released), then the claim.
                    inputs.scope_ledger.charge(
                        inputs.diagnostic["phase"],
                        key,
                        request_sha256=fingerprint(payload),
                        prompt_tokens=prompt,
                        output_reserve_tokens=reserve,
                        session_id=session_id,
                        at=utc(),
                    )
                    inputs.registry.claim(
                        key,
                        session_id=session_id,
                        request_sha256=fingerprint(payload),
                        prompt_tokens=prompt,
                        output_reserve_tokens=reserve,
                    )
                except Exception as error:
                    stop = c1.failure_code(error, "C1V3_PRECLAIM_FAILED")
                    break
                reserved += prompt + reserve
                inputs.registry.transport_started(key, session_id)
                outcome = self._send(executor, item, session_id, rebuilt, observed_at)
                outcomes.append(outcome)
                if outcome["status"] == "OPERATIONAL_ERROR":
                    stop = gate_failures[0] if gate_failures else "C1V3_OPERATIONAL_ERROR"
                    break
        finally:
            control.attempt_window = False
            control.deferred_failure = None
        return self._reference(output, outcomes, stop)

    def _reference(
        self, output: Path, outcomes: list[dict[str, Any]], stop: str | None
    ) -> tuple[list[str], int, str, str | None]:
        """S41 logical row: item states only, never content."""
        group = [item["key"] for item in self.inputs.group]
        complete = stop is None and [o["key"] for o in outcomes] == group
        summary = {"group": group, "outcomes": outcomes}
        campaign = self.inputs.plan["campaign"]
        storage.save(
            output / "c1v3-reference.json",
            {
                "input": {
                    "campaign_id": campaign["campaign_id"],
                    "phase": campaign["phase"],
                    "slot": campaign["slot"],
                    "group": group,
                },
                "method": {"name": "s51-c1v3", "mode": "LIVE"},
                "state": "SUCCEEDED" if complete else "OPERATIONAL_ERROR",
                "error_code": stop,
                "result": {"result_sha256": fingerprint(summary)},
                "summary": summary,
                "results_scope": c1v3_decision.RESULTS_SCOPE,
            },
        )
        return (
            ["c1v3-reference.json"],
            self.calls,
            "COMPLETE" if complete else "ABORTED",
            stop,
        )


def execute_slot(inputs: C1v3Inputs) -> dict[str, Any]:
    """One C1-v3 session. S41 owns open/close even when the workload raises."""
    require_versioned_live_entrypoint()
    inputs.window_gate()
    inputs.admit()
    for name in ("audit", "output", "cleanup"):
        require(not inputs.path(name).exists(), "C1V3_SESSION_OUTPUT_ALREADY_EXISTS")
    targets = [inputs.path(name) for name in ("registry", "audit", "output", "cleanup")]
    protected = [
        inputs.directory,
        inputs.path("corpus"),
        inputs.path("batch"),
        inputs.path("ledger"),
        inputs.path("execution_authorization").parent,
        inputs.path("decision").parent,
    ]
    require(
        all(
            a != b and not a.is_relative_to(b) and not b.is_relative_to(a)
            for i, a in enumerate(targets)
            for b in targets[i + 1 :] + protected
        ),
        "C1V3_OUTPUT_OVERLAP",
    )
    control = C1v3Control(inputs)
    control.gates()
    current = control.validate_before_scheduling()
    control.confirm_watchdog_lease_before_scheduling()
    require(
        control.validated_watchdog_lease_sha256 == inputs.execution["watchdog_lease_sha256"],
        "C1V3_LEASE_CHANGED",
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
        workload=C1v3Workload(inputs, control),
    )
    states = {key: inputs.registry.state(key) for key in group}
    terminal: dict[str, Any] = {
        "status": result["status"],
        "reason": result["reason"],
        "phase": inputs.diagnostic["phase"],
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
            terminal["status"] = COMPLETED
    terminal["scheduling_cleanup"] = c1.cleanup_scheduling(inputs, control, result["shutdown"])
    inputs.registry.close_session(inputs.execution["session_id"], terminal)
    storage.save(inputs.path("output") / "entrypoint-result.json", terminal)
    return terminal


def open_inputs(directory: Path, expected: str, preflight: Preflight) -> C1v3Inputs:
    return C1v3Inputs(directory, expected, preflight)
