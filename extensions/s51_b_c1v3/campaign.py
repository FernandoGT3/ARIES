"""C1-v3 campaign: one human decision for the sessions of one phase (ADR-050 mirror).

From ONE clean administrative readback, `assemble_campaign` writes one concrete slot
dossier per pending group of a C1-v3 phase decision (A06, A08 or A08_ISO), plus an
optional reserve slot, each with its own S43 shutdown plan and authorization,
scheduling-cleanup authorization, S42 config and operations approval, watchdog lease,
challenge and `HUMAN_DECISION` execution decision (the unchanged C1 GCP v2 schema), and
the campaign manifest listing every slot by hash. It then reopens the whole campaign as
the driver would (dry run). It reuses the C1 pack's environment, window, budget and
parameter validation; it never contacts the cloud and never runs a session. Usage,
from the repository root with `PYTHONPATH=src:extensions:experimental`:

    python -m s51_b_c1v3.campaign <environment.json> --readback <describe.json> \
        --decision <json> [--a06-decision <json>] --scope <json> --campaign-id <id> \
        --t0 <UTC> \
        --spacing-minutes 12 --stop-minutes 45 --termination-minutes 50 \
        --finish-minutes 54 --incident-minutes 59 --budget-usd 1.00 --margin-usd 0.25 \
        --cost-bound-usd 0.25 --repeat-preclaim-abort 1 --approved-by "<name>" \
        --provenance "<text>" --label REAL|TEST_ONLY \
        --tokenizer-runtime <dir> --model <gguf>

`run_campaign` runs the slots through `session.execute_slot`, three items at most per
session. A slot continues the campaign only after `C1V3_SESSION_COMPLETED` with its own
scheduling cleared; an abort before the first item claim may be repeated once per group
if approved; anything else stops the campaign for review. Claimed items are never sent
again. Blocked (input limit) and budget-cut A08 pairs are never part of a group.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import secrets
import time
from dataclasses import asdict
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Callable

from s39_p import storage
from s41_p.contracts import Limits, require
from s42_p.cloud import INSTANCE_ID, RESOURCE, utc
from s42_p.control import Config, software
from s42_p.watchdog import build_lease
from s43_p import safety, session_cleanup
from s49.token_preflight import Preflight
from s51_a.corpus import reopen as reopen_corpus
from s51_b_c1.authorization import (
    GCP_EXECUTION_AUTHORIZATION_SCHEMA,
    GCP_EXECUTION_ENVIRONMENT,
    GCP_OPERATIONS,
    GCP_RETENTION,
    GCP_TARGET,
    document_scope,
    validate_gcp_execution_authorization,
)
from s51_b_c1_diagnostic.registry import Registry
from s51_b_c1_diagnostic.session import reopen_c1
from s51_b_c1_operational import assembly
from s51_b_c1_operational import driver as c1
from s51_b_c1_operational.assembly import Budget, Environment, Window

from aries.classification.contracts import instant_from_json
from aries.contracts import ContractError
from aries.extraction.workflow import file_hash
from aries.preprocessing.contracts import fingerprint

from . import binding
from . import decision as c1v3_decision
from . import scope as c1v3_scope
from .session import (
    COMPLETED,
    DOSSIER_SCHEMA,
    C1v3Inputs,
    execute_slot,
    pending_selection,
    preclaim_abort,
    require_versioned_live_entrypoint,
)

CAMPAIGN_SCHEMA = "s51-c1v3-campaign-v1"
CAMPAIGN_RESULT_SCHEMA = "s51-c1v3-campaign-result-v1"
CAMPAIGN_KEYS = {
    "schema",
    "kind",
    "campaign_id",
    "approved_by",
    "reference",
    "provenance",
    "received_at",
    "expires_at",
    "revoked",
    "phase",
    "decision_sha256",
    "repeat_preclaim_abort",
    "slots",
}
SLOT_KEYS = {"dossier_directory", "dossier_sha256", "session_id", "start_not_before_utc"}


def assemble_campaign(
    environment: Environment,
    *,
    readback: dict[str, Any],
    decision: Path,
    a06_decision: Path | None,
    scope: Path,
    campaign_id: str,
    approved_by: str,
    provenance: str,
    label: str,
    t0: datetime,
    spacing: timedelta,
    window: Window,
    budget: Budget,
    repeat_preclaim_abort: int,
    now: datetime | None = None,
    preflight: Preflight,
) -> dict[str, Any]:
    """Write the slots and the campaign, then reopen it exactly as the driver (dry run)."""
    now = now or datetime.now(timezone.utc)
    corpus = reopen_corpus(storage.private(Path(environment.corpus)))
    authorization = storage.unseal(storage.private(Path(environment.authorization)))
    local = storage.unseal(storage.private(Path(environment.local_authorization)))
    rights = storage.unseal(storage.private(Path(environment.rights)))
    batch = storage.private(Path(environment.batch))
    ledger = storage.private(Path(environment.ledger))
    diagnostic_path = storage.private(decision)
    diagnostic = storage.unseal(diagnostic_path)
    a06_path = storage.private(a06_decision) if a06_decision is not None else None
    a06 = storage.unseal(a06_path) if a06_path is not None else None
    scope_path = storage.private(scope)
    scope_value = storage.unseal(scope_path)
    c1v3_decision.validate(
        diagnostic,
        corpus,
        reopen_c1(batch, ledger, corpus),
        authorization,
        now,
        preflight,
        scope=scope_value,
        a06_decision=a06,
    )
    token_preflight = diagnostic["token_preflight"]
    phase = diagnostic["phase"]
    registry = Registry(diagnostic)
    # Groups that still have never-claimed items (a partially claimed group continues
    # with those items only; see session.pending_selection).
    pending = [
        index
        for index, group in enumerate(diagnostic["groups"])
        if any(not registry.claimed(key) for key in group)
    ]
    require(bool(pending), "C1V3_NO_PENDING_GROUP")
    slots = len(pending) + repeat_preclaim_abort
    # Same checks as a C1 pack over a "range" of the pending groups.
    assembly._validate_parameters(
        window,
        budget,
        slots=slots,
        first=1,
        last=len(pending),
        spacing=spacing,
        repeat=repeat_preclaim_abort,
        t0=t0,
        now=now,
        labels=(campaign_id, approved_by, provenance, label),
    )
    known_hosts = storage.private(Path(environment.known_hosts))
    decisions = storage.private(Path(environment.decisions))
    base = storage.private(Path(f"{environment.output_prefix}-{campaign_id}"))
    suffix = label.lower().replace("_", "-")
    tag_phase = phase.lower().replace("_", "")
    session_ids = [
        f"s51-c1v3-{tag_phase}-{campaign_id}-slot{k:02d}-{suffix}" for k in range(1, slots + 1)
    ]
    max_tokens = authorization["max_tokens_per_session"]
    max_calls = authorization["max_calls_per_session"]
    slot_tokens = max_tokens // max_calls - 1024
    require(max_calls == 3 and 0 < slot_tokens <= 32768 - 1024, "PACK_PARAMETERS_INVALID")
    last_finish = t0 + (slots - 1) * spacing + timedelta(minutes=window.finish)
    require(
        last_finish <= instant_from_json(diagnostic["expires_at"]),
        "C1V3_CAMPAIGN_OUTLIVES_DECISION",
    )
    for k in range(1, slots + 1):
        require(not Path(f"{base}-slot{k:02d}").exists(), "OUTPUT_MUST_BE_NEW_AND_INDEPENDENT")
    require(not base.exists(), "OUTPUT_MUST_BE_NEW_AND_INDEPENDENT")
    # Phase 1 builds and validates every artifact in memory; phase 2 writes.
    staged: list[tuple[Path, Path, dict[str, dict[str, Any]], dict[str, Any]]] = []
    entries: list[dict[str, Any]] = []
    summaries: list[dict[str, Any]] = []
    finish = t0
    for k, session_id in enumerate(session_ids, 1):
        start = t0 + (k - 1) * spacing
        termination = start + timedelta(minutes=window.termination)
        finish = start + timedelta(minutes=window.finish)
        incident = start + timedelta(minutes=window.incident)
        tag = f"{phase}-{campaign_id.upper()}-SLOT{k:02d}-{label}"
        shutdown = safety.prepare_shutdown_plan(
            readback,
            prepared_at_utc=now.isoformat(),
            start_not_before_utc=start.isoformat(),
            termination_time_utc=termination.isoformat(),
            shutdown_reserve_seconds=(window.termination - window.stop) * 60,
            authorization_reference=f"S51-C1V3-S43-SHUTDOWN-{tag}",
        )
        limits = Limits(
            max_calls,
            shutdown.session_seconds,
            assembly.ATTEMPT_SECONDS,
            shutdown.shutdown_reserve_seconds,
            budget.budget_usd,
            budget.margin_usd,
            max_tokens,
            shutdown.termination_time_utc,
            False,
        )
        plan = {
            "mode": "LIVE",
            "campaign": {
                "campaign_id": campaign_id,
                "phase": phase,
                "slot": k,
                "session_ids": session_ids,
            },
            "decision_sha256": fingerprint(diagnostic),
            "limits": asdict(limits),
            "corpus_sha256": fingerprint(corpus),
            "authorization_sha256": fingerprint(authorization),
            "local_authorization_sha256": fingerprint(local),
            "rights_sha256": fingerprint(rights),
            "token_preflight": token_preflight,
        }
        directory = storage.private(Path(f"{base}-slot{k:02d}"))
        config = Config(
            str(directory),
            fingerprint(plan),
            str(directory / "shutdown-authorization.json"),
            "LIVE",
            RESOURCE,
            INSTANCE_ID,
            environment.firewall_sha256,
            (slot_tokens, slot_tokens, slot_tokens),
            budget.cost_bound_usd,
            environment.cost_evidence,
            environment.permissions_evidence,
            environment.guest_history_evidence,
            assembly.COMMAND_SECONDS,
            assembly.BOOT_SECONDS,
            assembly.PROBE_SECONDS,
            environment.minimum_available_bytes,
            environment.ssh_key,
            str(storage.private(Path(environment.api_key))),
            software(),
            8080,
        )
        config.validate()
        lease = build_lease(
            provenance="GCP_ADMINISTRATIVE",
            config_sha256=fingerprint(asdict(config)),
            plan_sha256=config.plan_sha256,
            stop_at=termination,
            finish_at=finish,
        )
        challenge = secrets.token_hex(32)
        execution = {
            "schema": GCP_EXECUTION_AUTHORIZATION_SCHEMA,
            "kind": "HUMAN_DECISION",
            "approved_by": approved_by,
            "reference": f"S51-C1V3-SESSION-{tag}",
            "received_at": now.isoformat(),
            "expires_at": finish.isoformat(),
            "revoked": False,
            "provenance": provenance,
            "authorization_sha256": fingerprint(authorization),
            "rights_supplement_sha256": fingerprint(rights),
            "corpus_sha256": fingerprint(corpus),
            "request_sha256": fingerprint(corpus["request"]),
            "report_sha256": fingerprint(corpus["report"]),
            "document_scope": document_scope(corpus),
            "operations": GCP_OPERATIONS,
            "environment": GCP_EXECUTION_ENVIRONMENT,
            "private_destination": GCP_TARGET,
            "external_destinations": [],
            "retention": GCP_RETENTION,
            "session_id": session_id,
            "challenge_sha256": hashlib.sha256(challenge.encode()).hexdigest(),
            "ssh_public_key_sha256": environment.ssh_public_key_sha256,
            "ssh_host_key_sha256": file_hash(known_hosts),
            "tunnel_arguments_sha256": environment.tunnel_arguments_sha256,
            "runtime_identity": authorization["runtime_identity"],
            "runtime_arguments_sha256": environment.runtime_arguments_sha256,
            "model_identity": authorization["model_identity"],
            "firewall_sha256": environment.firewall_sha256,
            "shutdown_plan_sha256": shutdown.sha256,
            "watchdog_lease_sha256": fingerprint(lease),
            "max_calls_per_session": max_calls,
            "max_tokens_per_session": max_tokens,
            "max_total_tokens": authorization["max_total_tokens"],
            "max_attempts_aggregated": authorization["max_attempts_aggregated"],
            "execution_once": True,
        }
        validate_gcp_execution_authorization(corpus, local, rights, authorization, execution, now)
        execution_path = (
            decisions
            / f"execution-authorization-c1v3-{tag_phase}-{campaign_id}-slot{k:02d}-{suffix}.json"
        )
        require(not execution_path.exists(), "OUTPUT_MUST_BE_NEW_AND_INDEPENDENT")
        cleanup = {
            "schema": session_cleanup.APPROVAL_SCHEMA,
            "shutdown_plan_sha256": shutdown.sha256,
            "approved_by": approved_by,
            "reference": f"S51-C1V3-S43-CLEANUP-{tag}",
            "expires_at": termination.isoformat(),
            "revoked": False,
            "allow_clear_own_scheduling_after_terminated": True,
            "maximum_mutations": 1,
        }
        files: dict[str, dict[str, Any]] = {
            "plan.json": plan,
            "config.json": asdict(config),
            "shutdown-plan.json": asdict(shutdown),
            "shutdown-authorization.json": {
                "schema": safety.APPROVAL_SCHEMA,
                "plan_sha256": shutdown.sha256,
                "approved_by": approved_by,
                "reference": shutdown.authorization_reference,
                "expires_at": incident.isoformat(),
                "revoked": False,
                "allow_set_scheduling": True,
                "allow_start": True,
                "allow_stop": True,
                "maximum_cost_usd": budget.budget_usd,
            },
            c1.CLEANUP_AUTHORIZATION: cleanup,
            "operations-approval.json": {
                "config_sha256": fingerprint(asdict(config)),
                "approved_by": approved_by,
                "reference": f"S51-C1V3-S42-OPERATIONS-{tag}",
                "expires_at": incident.isoformat(),
                "revoked": False,
                "allow_start_stop": True,
            },
        }
        paths = {
            "authorization": str(storage.private(Path(environment.authorization))),
            "execution_authorization": str(execution_path),
            "local_authorization": str(storage.private(Path(environment.local_authorization))),
            "rights": str(storage.private(Path(environment.rights))),
            "corpus": str(storage.private(Path(environment.corpus))),
            "known_hosts": str(known_hosts),
            "batch": str(batch),
            "ledger": str(ledger),
            "decision": str(diagnostic_path),
            "scope": str(scope_path),
            "registry": str(registry.root),
            "audit": str(Path(f"{directory}-audit")),
            "output": str(Path(f"{directory}-output")),
            "cleanup": str(Path(f"{directory}-cleanup")),
        }
        dossier = {
            "schema": DOSSIER_SCHEMA,
            "software": binding.implementation(),
            "a06_decision": None if a06_path is None else str(a06_path),
            "paths": paths,
            "session_id": session_id,
            "challenge": challenge,
            "plan_sha256": fingerprint(plan),
            "config_sha256": fingerprint(asdict(config)),
            "hard_success_deadline_utc": finish.isoformat(),
            "cleanup_authorization_sha256": fingerprint(cleanup),
        }
        files["dossier.json"] = dossier
        staged.append((directory, execution_path, files, execution))
        entries.append(
            {
                "dossier_directory": str(directory),
                "dossier_sha256": fingerprint(dossier),
                "session_id": session_id,
                "start_not_before_utc": start.isoformat(),
            }
        )
        summaries.append(
            {
                "slot": k,
                "session_id": session_id,
                "start": start.isoformat(),
                "planned_stop": shutdown.planned_stop_utc,
                "termination": shutdown.termination_time_utc,
                "finish": finish.isoformat(),
                "shutdown_plan_sha256": shutdown.sha256,
                "watchdog_lease_sha256": fingerprint(lease),
            }
        )
    # Every assembled slot, reserve included, is charged to the scope before writing.
    c1v3_scope.ScopeLedger(scope_value).reserve_slots(campaign_id, phase, slots, now)
    for directory, execution_path, files, execution in staged:
        storage.save(execution_path, execution)
        storage.create(directory)
        for name, value in files.items():
            storage.save(directory / name, value)
    campaign_dir = storage.create(base)
    campaign = {
        "schema": CAMPAIGN_SCHEMA,
        "kind": "HUMAN_DECISION",
        "campaign_id": campaign_id,
        "approved_by": approved_by,
        "reference": f"S51-C1V3-CAMPAIGN-{phase}-{campaign_id.upper()}-{label}",
        "provenance": provenance,
        "received_at": now.isoformat(),
        "expires_at": finish.isoformat(),
        "revoked": False,
        "phase": phase,
        "decision_sha256": fingerprint(diagnostic),
        "repeat_preclaim_abort": repeat_preclaim_abort,
        "slots": entries,
    }
    storage.save(campaign_dir / "campaign.json", campaign)
    summary: dict[str, Any] = {
        "campaign_directory": str(campaign_dir),
        "campaign_sha256": fingerprint(campaign),
        "label": label,
        "phase": phase,
        "pending_groups": pending,
        "slots": summaries,
    }
    summary["readiness"] = campaign_readiness(campaign_dir, fingerprint(campaign), preflight)
    return summary


def reopen_campaign(directory: Path, expected: str, now: datetime) -> dict[str, Any]:
    """One human decision approving a list of concrete, hash-bound session slots."""
    value = storage.unseal(storage.private(directory) / "campaign.json")
    require(fingerprint(value) == expected, "C1V3_CAMPAIGN_CHANGED")
    require(set(value) == CAMPAIGN_KEYS, "C1V3_CAMPAIGN_INVALID")
    slots = value["slots"]
    require(
        value["schema"] == CAMPAIGN_SCHEMA
        and value["kind"] == "HUMAN_DECISION"
        and all(
            isinstance(value[key], str) and bool(value[key].strip())
            for key in ("campaign_id", "approved_by", "reference", "provenance")
        )
        and value["revoked"] is False
        and instant_from_json(value["received_at"]) <= now < instant_from_json(value["expires_at"])
        and type(value["repeat_preclaim_abort"]) is int
        and 0 <= value["repeat_preclaim_abort"] <= 1
        and isinstance(slots, list)
        and 1 <= len(slots) <= c1.MAX_PACK_SLOTS
        and all(isinstance(slot, dict) and set(slot) == SLOT_KEYS for slot in slots),
        "C1V3_CAMPAIGN_INVALID",
    )
    starts = [instant_from_json(slot["start_not_before_utc"]) for slot in slots]
    require(
        all(earlier < later for earlier, later in zip(starts, starts[1:]))
        and len({slot["session_id"] for slot in slots}) == len(slots)
        and len({slot["dossier_directory"] for slot in slots}) == len(slots),
        "C1V3_CAMPAIGN_INVALID",
    )
    return value


def campaign_slot(campaign: dict[str, Any], index: int, preflight: Preflight) -> C1v3Inputs:
    """Reopen one slot dossier and require it to be exactly the slot the campaign lists."""
    entry = campaign["slots"][index - 1]
    inputs = C1v3Inputs(Path(entry["dossier_directory"]), entry["dossier_sha256"], preflight)
    bound = inputs.plan["campaign"]
    require(
        bound["campaign_id"] == campaign["campaign_id"]
        and bound["slot"] == index
        and bound["phase"] == campaign["phase"]
        and bound["session_ids"] == [slot["session_id"] for slot in campaign["slots"]]
        and inputs.plan["decision_sha256"] == campaign["decision_sha256"]
        and inputs.execution["session_id"] == entry["session_id"]
        and instant_from_json(inputs.shutdown.start_not_before_utc)
        == instant_from_json(entry["start_not_before_utc"]),
        "C1V3_CAMPAIGN_SLOT_MISMATCH",
    )
    return inputs


def validate_campaign(directory: Path, expected: str, preflight: Preflight) -> list[C1v3Inputs]:
    """Every slot is reopened before any mutation; outputs are new and pairwise disjoint."""
    campaign = reopen_campaign(directory, expected, utc())
    slots = [campaign_slot(campaign, k, preflight) for k in range(1, len(campaign["slots"]) + 1)]
    first = slots[0]
    owned = [
        path
        for slot in slots
        for path in (slot.directory, slot.path("audit"), slot.path("output"), slot.path("cleanup"))
    ]
    require(
        all(
            all(slot.path(name) == first.path(name) for name in ("batch", "ledger", "registry"))
            for slot in slots
        )
        and all(
            a != b and not a.is_relative_to(b) and not b.is_relative_to(a)
            for i, a in enumerate(owned)
            for b in owned[i + 1 :]
        )
        and not any(
            slot.path(name).exists() for slot in slots for name in ("audit", "output", "cleanup")
        ),
        "C1V3_CAMPAIGN_OUTPUT_OVERLAP",
    )
    return slots


def item_states(registry: Registry) -> dict[str, str]:
    return {key: registry.state(key) for key in registry.items}


def campaign_readiness(directory: Path, expected: str, preflight: Preflight) -> dict[str, Any]:
    slots = validate_campaign(directory, expected, preflight)
    campaign = reopen_campaign(directory, expected, utc())
    first = slots[0]
    first.admit()
    return {
        "status": "C1V3_CAMPAIGN_READINESS_PASS",
        "campaign_id": campaign["campaign_id"],
        "phase": campaign["phase"],
        "blocked": [b["key"] for b in first.diagnostic["blocked"]],
        "not_evaluated": [n["key"] for n in first.diagnostic["not_evaluated"]],
        "ineligible_variants": first.diagnostic["ineligible_variants"],
        "slots": len(slots),
        "next_group": [item["key"] for item in first.group],
        "items": item_states(first.registry),
        "generation_authorized_by_this_command": False,
    }


def run_campaign(
    directory: Path,
    expected: str,
    preflight: Preflight,
    *,
    sleep: Callable[[float], None] = time.sleep,
) -> dict[str, Any]:
    """Run the approved slots in order, one session of three items each."""
    require_versioned_live_entrypoint()
    directory = storage.private(directory)
    slots = validate_campaign(directory, expected, preflight)
    campaign = reopen_campaign(directory, expected, utc())
    registry = slots[0].registry
    groups = slots[0].diagnostic["groups"]
    output = storage.create(directory.with_name(f"{directory.name}-result"), (directory,))
    outcomes: list[dict[str, Any]] = []
    repeats: dict[int, int] = {}
    stop = "CAMPAIGN_SLOTS_EXHAUSTED"
    for index, entry in enumerate(campaign["slots"], 1):
        try:
            if pending_selection(registry, groups) is None:
                stop = "CAMPAIGN_ITEMS_EXHAUSTED"
                break
            c1.wait_until(instant_from_json(entry["start_not_before_utc"]), sleep)
            reopen_campaign(directory, expected, utc())  # revocation or expiry stops it
            result = execute_slot(campaign_slot(campaign, index, preflight))
        except Exception as error:
            outcome = {
                "slot": index,
                "session_id": entry["session_id"],
                "status": "SLOT_NOT_COMPLETED",
                "code": c1.failure_code(error, "C1V3_CAMPAIGN_SLOT_FAILED"),
            }
            outcomes.append(outcome)
            storage.save(output / f"slot-{index:02d}.json", outcome)
            stop = "SLOT_REJECTED"
            break
        outcome = {"slot": index, **result}
        outcomes.append(outcome)
        storage.save(output / f"slot-{index:02d}.json", outcome)
        cleared = result["scheduling_cleanup"]["status"] == "CLEARED"
        if result["status"] == COMPLETED and cleared:
            continue
        group = result["group_index"]
        if (
            preclaim_abort(result)
            and cleared
            and repeats.get(group, 0) < campaign["repeat_preclaim_abort"]
        ):
            repeats[group] = repeats.get(group, 0) + 1
            continue
        stop = "SLOT_REQUIRES_REVIEW"
        break
    else:
        if pending_selection(registry, groups) is None:
            stop = "CAMPAIGN_ITEMS_EXHAUSTED"
    states = item_states(registry)
    summary = {
        "schema": CAMPAIGN_RESULT_SCHEMA,
        "status": (
            "C1V3_CAMPAIGN_COMPLETED"
            if stop == "CAMPAIGN_ITEMS_EXHAUSTED"
            and all(state in {"SUCCEEDED", "INVALID_RESPONSE"} for state in states.values())
            else "C1V3_CAMPAIGN_STOPPED"
        ),
        "stop_reason": stop,
        "campaign_id": campaign["campaign_id"],
        "phase": campaign["phase"],
        "campaign_sha256": expected,
        "slots_used": len(outcomes),
        "sessions_completed": sum(1 for item in outcomes if item.get("status") == COMPLETED),
        "repeats": {str(group): count for group, count in sorted(repeats.items())},
        "items": states,
        "results_scope": c1v3_decision.RESULTS_SCOPE,
        "finished_at": utc().isoformat(),
    }
    storage.save(output / "campaign-result.json", summary)
    return summary


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="C1-v3 campaign assembler (no cloud)")
    parser.add_argument("environment", type=Path)
    parser.add_argument("--readback", type=Path, required=True)
    parser.add_argument("--decision", type=Path, required=True)
    parser.add_argument("--a06-decision", type=Path, default=None)
    parser.add_argument("--scope", type=Path, required=True)
    parser.add_argument("--campaign-id", required=True)
    parser.add_argument("--t0", required=True)
    parser.add_argument("--spacing-minutes", type=int, required=True)
    for name in ("stop", "termination", "finish", "incident"):
        parser.add_argument(f"--{name}-minutes", type=int, required=True)
    for name in ("budget", "margin", "cost-bound"):
        parser.add_argument(f"--{name}-usd", type=float, required=True)
    parser.add_argument("--repeat-preclaim-abort", type=int, choices=(0, 1), required=True)
    parser.add_argument("--approved-by", required=True)
    parser.add_argument("--provenance", required=True)
    parser.add_argument("--label", choices=sorted(assembly.LABELS), required=True)
    parser.add_argument("--tokenizer-runtime", type=Path, required=True)
    parser.add_argument("--model", type=Path, required=True)
    a = parser.parse_args(argv)
    from s49.generative_tokens import LlamaCppTokenCounter
    from s49.token_preflight import contract

    try:
        counter = LlamaCppTokenCounter(a.tokenizer_runtime, a.model)
        summary = assemble_campaign(
            assembly.load_environment(a.environment),
            readback=json.loads(a.readback.read_text(encoding="utf-8")),
            decision=a.decision,
            a06_decision=a.a06_decision,
            scope=a.scope,
            campaign_id=a.campaign_id,
            approved_by=a.approved_by,
            provenance=a.provenance,
            label=a.label,
            t0=instant_from_json(a.t0),
            spacing=timedelta(minutes=a.spacing_minutes),
            window=Window(
                a.stop_minutes, a.termination_minutes, a.finish_minutes, a.incident_minutes
            ),
            budget=Budget(a.budget_usd, a.margin_usd, a.cost_bound_usd),
            repeat_preclaim_abort=a.repeat_preclaim_abort,
            preflight=Preflight(contract(counter.identity, exact=True), counter),
        )
    except (ContractError, OSError, ValueError, KeyError) as error:
        code = c1.failure_code(error, "C1V3_ASSEMBLY_FAILED")
        print(json.dumps({"status": "FAIL", "code": code}))
        return 2
    print(json.dumps(summary, indent=1, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
