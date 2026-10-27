"""Prospective authorization, bounded comparison and private session receipts."""

import time
from collections.abc import Callable
from dataclasses import asdict
from datetime import datetime, timedelta, timezone
from pathlib import Path
from threading import Event
from typing import Any, Protocol

from s37_gcp.config import InferenceError
from s39_p import storage
from s39_p.methods import Method
from s39_p.workflow import execute, validate_row

from aries.classification.contracts import instant_from_json
from aries.contracts import ContractError
from aries.preprocessing import PreparedDocument
from aries.preprocessing.contracts import fingerprint

from . import SCHEMA, plan, supervision
from . import diagnostics as lifecycle_diagnostics
from .contracts import Approval, Limits, SessionControl, require
from .verification import logical, validate_llm

BASELINE = Method("RULE_BASELINE", "EXECUTE")
GATE_CODES = {
    "CANCELLED",
    "SESSION_DEADLINE",
    "AUTHORIZATION_CHANGED",
    "AUTHORIZATION_MISSING_INVALID_OR_REVOKED",
    "PLAN_CHANGED",
    "GRANT_CHANGED",
    "ADMISSION_CHANGED",
    "PROCESSING_RIGHT_REVOKED_OR_MISMATCH",
    "BUDGET_LIMIT",
    "TOKEN_LIMIT",
    "TOKEN_ESTIMATE_CHANGED",
    "PREFLIGHT_IDENTITY_OR_SECURITY_MISMATCH",
    "CALL_LIMIT",
    "INSUFFICIENT_TIME_FOR_ATTEMPT",
    "CANCELLATION_RESERVE_REQUIRED",
    "TOKEN_LIMIT_OR_UNKNOWN_USAGE",
    "SESSION_START_NOT_YET_AUTHORIZED",
    "DEADLINE_MISMATCH",
    "SESSION_RESERVE_INSUFFICIENT",
}


class Workload(Protocol):
    """Prospective task hook; lifecycle, guard and cleanup remain owned by S41.

    The legacy pilot does not accept this envelope. Implementations must reopen
    their own plan/grant/approval and supply an independent result verifier.
    """

    schema: str

    @property
    def calls(self) -> int: ...

    def reopen(self, source: Path) -> tuple[dict[str, Any], list[PreparedDocument]]: ...
    def approval(self, path: Path | None, sha: str, mode: str, now: datetime) -> Approval: ...
    def execute(
        self,
        source: Path,
        output: Path,
        guard: Callable[[], None],
        stop_at: datetime,
        key_file: Path | None,
    ) -> tuple[list[str], int, str, str | None]: ...


def gate_reason(error: BaseException) -> str:
    # Only controlled codes may enter receipts; arbitrary exception text may contain secrets.
    return (
        str(error)
        if isinstance(error, ContractError) and str(error) in GATE_CODES
        else "SESSION_FAILED"
    )


def approval(path: Path | None, plan_hash: str, mode: str, now: datetime) -> Approval:
    require(path is not None, "AUTHORIZATION_REQUIRED")
    assert path is not None
    try:
        record = Approval(**storage.unseal(path))
    except (TypeError, KeyError) as error:
        raise ContractError("INVALID_AUTHORIZATION") from error
    record.validate(plan_hash, mode, now)
    return record


def run(
    source: Path,
    output: Path,
    *,
    expected_plan_sha256: str,
    authorization: Path | None = None,
    control: SessionControl | None = None,
    enable_live: bool = False,
    key_file: Path | None = None,
    cancel: Event | None = None,
    scenario: str = "standard",
    workload: Workload | None = None,
    before_claim: Callable[[], None] | None = None,
    diagnostics: bool = False,
) -> dict[str, Any]:
    reopen_plan = workload.reopen if workload is not None else plan.reopen
    reopen_approval = workload.approval if workload is not None else approval
    value, docs = reopen_plan(source)
    plan_hash = fingerprint(value)
    require(plan_hash == expected_plan_sha256, "EXPECTED_PLAN_HASH_MISMATCH")
    mode = value["mode"]
    require(mode != "LIVE" or enable_live is True, "LIVE_DISABLED_BY_DEFAULT")
    require(mode != "LIVE" or scenario == "standard", "LIVE_SCENARIO_FORBIDDEN")
    require(scenario in {"standard", "invalid", "timeout", "unexpected", "hang"}, "BAD_SCENARIO")
    approved = reopen_approval(authorization, plan_hash, mode, datetime.now(timezone.utc))
    require(control is not None and control.mode == mode, "CONTROL_PORT_REQUIRED")
    assert control is not None and authorization is not None
    if mode == "LIVE":
        require(key_file is not None, "PRIVATE_KEY_REQUIRED")
    limits = Limits(**value["limits"])
    require(datetime.now(timezone.utc) < instant_from_json(limits.deadline_utc), "DEADLINE")
    if cancel is not None:
        require(not cancel.is_set(), "CANCELLED")
    if before_claim is not None:
        before_claim()
    initial = control.preflight()
    try:
        initial.validate(mode, len(docs), limits)
        require(
            approved == reopen_approval(authorization, plan_hash, mode, datetime.now(timezone.utc)),
            "AUTHORIZATION_CHANGED",
        )
        require(reopen_plan(source)[0] == value, "PLAN_CHANGED")
        if before_claim is not None:
            before_claim()  # Recheck time/approval immediately before exclusive writes.
        output = storage.create(
            output,
            (source, authorization.parent)
            if workload is not None
            else (
                source,
                Path(value["admission"]),
                Path(value["grant_path"]).parent,
                authorization.parent,
            ),
        )
        # Exclusive claim makes repeated invocations with this same approval fail closed.
        storage.save(
            authorization.parent / f"used-{fingerprint(asdict(approved))}.json",
            {"plan_sha256": plan_hash, "output": str(output)},
        )
    except BaseException:
        if before_claim is not None:
            # Opt-in admission can reject after arming its own preflight watchdog.
            control.close(limits.deadline_utc)
        raise
    start, tick = datetime.now(timezone.utc), time.monotonic()
    deadline = min(
        instant_from_json(limits.deadline_utc), start + timedelta(seconds=limits.session_seconds)
    )
    stop_at = deadline - timedelta(seconds=limits.shutdown_reserve_seconds)
    rows: list[str] = []
    observations = [asdict(initial)]
    opened, status, reason, shutdown = False, "ABORTED", None, "NOT_OPENED"
    calls = 0
    last_observation = tick
    stage = "pre_open"
    first_failure = None
    shutdown_failure = None

    def guard() -> None:
        nonlocal last_observation
        require(cancel is None or not cancel.is_set(), "CANCELLED")
        require(
            datetime.now(timezone.utc) < stop_at
            and time.monotonic() - tick < limits.session_seconds - limits.shutdown_reserve_seconds,
            "SESSION_DEADLINE",
        )
        require(
            reopen_approval(authorization, plan_hash, mode, datetime.now(timezone.utc)) == approved,
            "AUTHORIZATION_CHANGED",
        )
        require(reopen_plan(source)[0] == value, "PLAN_CHANGED")
        if opened and time.monotonic() - last_observation >= 1:
            observed = control.observe()
            observed.validate(mode, len(docs), limits)
            require(observed.prompt_tokens == initial.prompt_tokens, "TOKEN_ESTIMATE_CHANGED")
            if asdict(observed) != observations[-1]:
                observations.append(asdict(observed))
            last_observation = time.monotonic()

    try:
        for index, doc in enumerate(docs if workload is None else []):
            guard()
            row = execute(doc, BASELINE)
            validate_row(row, doc, BASELINE, None)
            name = f"baseline-{index}.json"
            storage.save(output / name, row)
            rows.append(name)
        guard()
        opened = True  # Even partial open failure must request cleanup.
        stage = "control_open"
        control.open(stop_at.isoformat())
        stage = "workload"
        if workload is not None:
            rows, calls, status, reason = workload.execute(source, output, guard, stop_at, key_file)
        else:
            for index, doc in enumerate(docs):
                guard()
                current = control.observe()
                current.validate(mode, len(docs), limits)
                require(current.prompt_tokens == initial.prompt_tokens, "TOKEN_ESTIMATE_CHANGED")
                observations.append(asdict(current))
                require(calls < limits.max_calls, "CALL_LIMIT")
                require(
                    (stop_at - datetime.now(timezone.utc)).total_seconds() > limits.attempt_seconds,
                    "INSUFFICIENT_TIME_FOR_ATTEMPT",
                )
                # Include worker cancellation overhead in the absolute attempt budget.
                require(limits.shutdown_reserve_seconds >= 2, "CANCELLATION_RESERVE_REQUIRED")
                began, timer = datetime.now(timezone.utc), time.monotonic()
                calls += 1
                try:
                    row = supervision.attempt(
                        doc,
                        mode=mode,
                        key_file=key_file,
                        scenario=scenario,
                        timeout=limits.attempt_seconds,
                        guard=guard,
                    )
                except (ContractError, InferenceError) as error:
                    code = (
                        error.code if isinstance(error, InferenceError) else "SUPERVISION_BLOCKED"
                    )
                    row = {
                        "state": "OPERATIONAL_ERROR",
                        "error_code": code,
                        "result": None,
                        "final_content": None,
                        "telemetry": None,
                    }
                    reason = gate_reason(error) if isinstance(error, ContractError) else code
                row.update(
                    input=value["inputs"][index],
                    method=value["methods"][1],
                    started_at=began.isoformat(),
                    finished_at=datetime.now(timezone.utc).isoformat(),
                    duration_seconds=time.monotonic() - timer,
                )
                name = f"llm-{index}.json"
                storage.save(output / name, row)
                rows.append(name)
                validate_llm(row, doc, value["methods"][1])
                if mode == "LIVE" and row["state"] in {"SUCCEEDED", "INVALID_RESPONSE"}:
                    usage = (row["telemetry"] or {}).get("usage")
                    require(
                        isinstance(usage, dict)
                        and type(usage.get("prompt_tokens")) is int
                        and type(usage.get("completion_tokens")) is int
                        and 0 <= usage["prompt_tokens"] <= initial.prompt_tokens[index]
                        and 0 <= usage["completion_tokens"] <= 1024,
                        "TOKEN_LIMIT_OR_UNKNOWN_USAGE",
                    )
                if reason is not None or row["state"] not in {"SUCCEEDED", "INVALID_RESPONSE"}:
                    reason = reason or row["error_code"]
                    break
                if row["state"] == "INVALID_RESPONSE" and not limits.continue_invalid:
                    reason = "INVALID_RESPONSE_STOP_POLICY"
                    break
            else:
                guard()
                status = "COMPLETE"
    except BaseException as error:
        first_failure = {"stage": stage, **lifecycle_diagnostics.failure(error)}
        reason = (
            "INTERRUPTED"
            if isinstance(error, (KeyboardInterrupt, SystemExit))
            else gate_reason(error)
        )
    finally:
        original_reason = reason
        if workload is not None:
            calls = workload.calls
        if opened or before_claim is not None:
            try:
                shutdown = control.close(deadline.isoformat())
                never_started = (
                    shutdown == "NOT_OPENED"
                    and calls == 0
                    and status == "ABORTED"
                    and reason is not None
                )
                if shutdown != "TERMINATED" and not never_started:
                    shutdown = "UNCONFIRMED"
            except BaseException as error:
                shutdown_failure = lifecycle_diagnostics.failure(error)
                shutdown = "UNCONFIRMED"
        if (opened or before_claim is not None) and shutdown == "UNCONFIRMED":
            status, reason = "SHUTDOWN_UNCONFIRMED", "SHUTDOWN_UNCONFIRMED"
        elif (
            datetime.now(timezone.utc) > deadline
            or time.monotonic() - tick > limits.session_seconds
        ):
            status, reason = "ABORTED", "SESSION_DEADLINE_EXCEEDED"
        elif reason is not None:
            status = "ABORTED"
    receipt = {
        "schema": workload.schema if workload is not None else SCHEMA,
        "plan_directory": str(storage.private(source)),
        "plan_sha256": plan_hash,
        "authorization_path": str(storage.private(authorization)),
        "approval": asdict(approved),
        "mode": mode,
        "simulation_scenario": scenario if mode == "SIMULATED" else None,
        "status": status,
        "reason": reason,
        "shutdown": shutdown,
        "started_at": start.isoformat(),
        "finished_at": datetime.now(timezone.utc).isoformat(),
        "duration_seconds": time.monotonic() - tick,
        "calls": calls,
        "attempt_files": storage.hashes(output, tuple(rows)),
        "observations": observations,
        "scientific_evaluation": "NOT_PERFORMED",
    }
    receipt["logical_sha256"] = logical(receipt, [storage.unseal(output / n) for n in rows])
    storage.save(output / "receipt.json", receipt)
    if diagnostics:
        storage.save(
            output / "lifecycle.json",
            {
                "schema": "s41-lifecycle-evidence-v1",
                "plan_sha256": plan_hash,
                "receipt_sha256": fingerprint(receipt),
                "first_failure": first_failure,
                "controller": lifecycle_diagnostics.controller_evidence(control),
                "reason_before_shutdown": original_reason,
                "shutdown_failure": shutdown_failure,
                "shutdown": shutdown,
                "open_entered": opened,
            },
        )
    return receipt
