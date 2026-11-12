"""Normal clearing of a session's own, still-valid scheduling after a confirmed STOP.

Recovery A (`recovery_operational`) remains the only path for an *expired* scheduling
of a consumed plan, decided after the fact. This module covers the other case: the
scheduling that this session applied, cleared before its `terminationTime` under an
authorization issued together with the S43 shutdown authorization. It reuses
`AdministrativeShutdownGuard.rollback_command()`/`verify_rolled_back()` and never
touches a RUNNING, STOPPING or unknown instance.

Sequence: authorization and supervision evidence → independent readback → atomic
claim (`mkdir`) → confirmed readback, intent and consumption → one command, never
repeated → independent post-readback decides `CLEARED` or `UNCONFIRMED`.
"""

from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable

from s39_p import storage
from s41_p.contracts import require
from s42_p.cloud import GCloud, firewall_fingerprint, identity, utc

from aries.classification.contracts import instant_from_json
from aries.contracts import ContractError
from aries.extraction.workflow import file_hash
from aries.preprocessing.contracts import fingerprint

from .safety import AdministrativeShutdownGuard, ShutdownPlan, scheduling_evidence

APPROVAL_SCHEMA = "s43-own-scheduling-cleanup-approval-v1"
READBACK_SCHEMA = "s43-own-scheduling-cleanup-readback-v1"
RESULT_SCHEMA = "s43-own-scheduling-cleanup-result-v1"
COMMAND_SECONDS = 15.0
APPROVAL_KEYS = {
    "schema",
    "shutdown_plan_sha256",
    "approved_by",
    "reference",
    "expires_at",
    "revoked",
    "allow_clear_own_scheduling_after_terminated",
    "maximum_mutations",
}
TERMINAL_RESULTS = {"ALREADY_CONFIRMED", "TERMINATED"}


def _code(error: BaseException, default: str) -> str:
    code = str(error)
    if not code.isupper() or any(character.isspace() for character in code):
        return default
    return code


def validate_cleanup_authorization(
    value: dict[str, Any], plan: ShutdownPlan, now: datetime
) -> None:
    """Admit the clear only for this plan and only while its scheduling is still valid.

    After `terminationTime` the scheduling is expired: that is Recovery A, never this path.
    """
    require(
        isinstance(value, dict) and set(value) == APPROVAL_KEYS, "CLEANUP_AUTHORIZATION_INVALID"
    )
    require(now.tzinfo is not None and now.utcoffset() is not None, "UTC_REQUIRED")
    current = now.astimezone(timezone.utc)
    termination = instant_from_json(plan.termination_time_utc)
    require(current < termination, "CLEANUP_WINDOW_EXPIRED_USE_RECOVERY_A")
    plan.validate(current)
    expires = instant_from_json(value["expires_at"])
    require(
        value["schema"] == APPROVAL_SCHEMA
        and value["shutdown_plan_sha256"] == plan.sha256
        and value["revoked"] is False
        and value["allow_clear_own_scheduling_after_terminated"] is True
        and value["maximum_mutations"] == 1
        and all(
            isinstance(value[key], str) and bool(value[key].strip())
            for key in ("approved_by", "reference")
        )
        and current < expires <= termination,
        "CLEANUP_AUTHORIZATION_INVALID",
    )


def validate_supervision(supervision: Path, lease_sha256: str) -> None:
    """The session's own S42 shutdown confirmation and completed watchdog, same lease."""
    try:
        done = storage.unseal(supervision / "done.json")
        terminal = storage.unseal(supervision / "watchdog-terminal.json")
    except (ContractError, OSError, ValueError):
        raise ContractError("CLEANUP_SHUTDOWN_EVIDENCE_MISSING") from None
    require(
        done.get("lease_sha256") == lease_sha256
        and terminal.get("schema") == "s42-watchdog-terminal-v1"
        and terminal.get("lease_sha256") == lease_sha256
        and terminal.get("status") == "COMPLETED"
        and terminal.get("code") is None
        and terminal.get("result") in TERMINAL_RESULTS,
        "CLEANUP_SHUTDOWN_EVIDENCE_INVALID",
    )


def _capture(cloud: GCloud, firewall_sha256: str) -> tuple[dict[str, Any], dict[str, Any]]:
    require(not cloud.operations(COMMAND_SECONDS), "CONCURRENT_OPERATION")
    instance = cloud.describe(COMMAND_SECONDS)
    require(identity(instance) == "TERMINATED", "CLEANUP_ACTIVE_INSTANCE_FORBIDDEN")
    observed = firewall_fingerprint(cloud.firewall(COMMAND_SECONDS))
    require(observed == firewall_sha256, "FIREWALL_CHANGED")
    evidence = scheduling_evidence(instance)
    return instance, {
        "schema": READBACK_SCHEMA,
        "observed_at_utc": utc().isoformat(),
        "status": "TERMINATED",
        "pending_operations": 0,
        "scheduling_sha256": evidence.scheduling_sha256,
        "baseline_scheduling_sha256": evidence.baseline_sha256,
        "termination_time": evidence.termination_time,
        "termination_action": evidence.termination_action,
        "max_run_duration": evidence.max_run_duration,
        "firewall_sha256": observed,
    }


def _finish(output: Path, result: dict[str, Any], names: tuple[str, ...]) -> dict[str, Any]:
    storage.save(output / "result.json", result)
    files = {
        name: {
            "logical_sha256": storage.read(output / name)["sha256"],
            "physical_sha256": file_hash(output / name),
        }
        for name in (*names, "result.json")
    }
    storage.save(
        output / "manifest.json",
        {"schema": "s43-own-scheduling-cleanup-manifest-v1", "files": files},
    )
    return result


def clear_own_scheduling(
    cloud: GCloud,
    plan: ShutdownPlan,
    authorization: dict[str, Any],
    *,
    supervision: Path,
    lease_sha256: str,
    firewall_sha256: str,
    output: Path,
    protected: tuple[Path, ...] = (),
    now: Callable[[], datetime] = utc,
) -> dict[str, Any]:
    """At most one mutation. Gate failures raise before any claim or output exists;
    after the claim every outcome is recorded and returned, never repeated."""
    validate_cleanup_authorization(authorization, plan, now())
    validate_supervision(supervision, lease_sha256)
    guard = AdministrativeShutdownGuard(cloud)
    first_instance, first_readback = _capture(cloud, firewall_sha256)
    # TERMINATED and exactly this plan's protection, or nothing is built.
    guard.rollback_command(first_instance, plan)
    authorization_sha256 = fingerprint(authorization)
    output = storage.create(output, protected)
    storage.save(
        output / "claim.json",
        {
            "schema": "s43-own-scheduling-cleanup-claim-v1",
            "shutdown_plan_sha256": plan.sha256,
            "authorization_sha256": authorization_sha256,
            "lease_sha256": lease_sha256,
            "claimed_at_utc": now().isoformat(),
            "maximum_mutations": 1,
        },
    )
    storage.save(output / "pre-readback.json", first_readback)
    base = {
        "schema": RESULT_SCHEMA,
        "shutdown_plan_sha256": plan.sha256,
        "authorization_sha256": authorization_sha256,
    }
    try:
        # Recheck after winning the claim; the window may have closed meanwhile.
        validate_cleanup_authorization(authorization, plan, now())
        current_instance, current_readback = _capture(cloud, firewall_sha256)
        command = guard.rollback_command(current_instance, plan)
    except ContractError as error:
        return _finish(
            output,
            {
                **base,
                "status": "NOT_ADMISSIBLE_AFTER_CLAIM",
                "code": _code(error, "CLEANUP_RECHECK_FAILED"),
                "mutations": 0,
                "authorization_consumed": True,
                "completed_at_utc": now().isoformat(),
            },
            ("claim.json", "pre-readback.json"),
        )
    storage.save(output / "confirmed-readback.json", current_readback)
    storage.save(
        output / "intent.json",
        {
            "schema": "s43-own-scheduling-cleanup-intent-v1",
            "shutdown_plan_sha256": plan.sha256,
            "authorization_sha256": authorization_sha256,
            "command_sha256": fingerprint({"command": command}),
            "mutation": "CLEAR_OWN_SCHEDULING_AFTER_TERMINATED",
        },
    )
    storage.save(
        output / "consumption.json",
        {
            "schema": "s43-own-scheduling-cleanup-consumption-v1",
            "shutdown_plan_sha256": plan.sha256,
            "authorization_sha256": authorization_sha256,
            "status": "CONSUMED_BEFORE_MUTATION",
            "consumed_at_utc": now().isoformat(),
            "maximum_mutations": 1,
        },
    )
    names: tuple[str, ...] = (
        "claim.json",
        "pre-readback.json",
        "confirmed-readback.json",
        "intent.json",
        "consumption.json",
    )
    client_result = "ACCEPTED"
    try:
        cloud.commands.run(command, COMMAND_SECONDS)
    except ContractError:
        # An uncertain reply is decided by readback, never by repeating the command.
        client_result = "UNCERTAIN"
    try:
        post_instance, post_readback = _capture(cloud, firewall_sha256)
    except ContractError as error:
        return _finish(
            output,
            {
                **base,
                "status": "UNCONFIRMED",
                "client_result": client_result,
                "code": _code(error, "CLEANUP_POST_READBACK_FAILED"),
                "mutations": 1,
                "authorization_consumed": True,
                "completed_at_utc": now().isoformat(),
            },
            names,
        )
    storage.save(output / "post-readback.json", post_readback)
    try:
        guard.verify_rolled_back(post_instance, plan)
        status, code = "CLEARED", None
    except ContractError as error:
        status, code = "UNCONFIRMED", _code(error, "ROLLBACK_NOT_CONFIRMED")
    return _finish(
        output,
        {
            **base,
            "status": status,
            "client_result": client_result,
            "code": code,
            "mutations": 1,
            "authorization_consumed": True,
            "completed_at_utc": now().isoformat(),
        },
        (*names, "post-readback.json"),
    )
