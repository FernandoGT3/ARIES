"""Versioned assembler for a C1 session pack (`s51-c1-session-pack-v1`).

From ONE clean administrative readback it writes N concrete slot dossiers
(`s51-c1-document-operational-dossier-v3`), each with its own S43 shutdown plan and
authorization, scheduling-cleanup authorization, S42 config and operations approval,
watchdog lease, challenge and `HUMAN_DECISION` execution decision, plus the pack
manifest listing every slot by hash. A human approves the pack as a whole by running
this assembler with their own name and provenance after reviewing its parameters.

Environment values (paths, hashes, evidence texts) come from a private JSON file;
human fields and the window and budget come from arguments; nothing operational is
defaulted. It composes existing contracts only, never contacts the cloud and never
runs a session. Usage, from the repository root with
`PYTHONPATH=src:extensions:experimental`:

    python -m s51_b_c1_operational.assembly <environment.json> --readback <describe.json> \
        --pack-id <id> --first-rank 3 --last-rank 5 --slots 4 --t0 <UTC> \
        --spacing-minutes 12 --stop-minutes 45 --termination-minutes 50 \
        --finish-minutes 54 --incident-minutes 59 --budget-usd 1.00 --margin-usd 0.25 \
        --cost-bound-usd 0.25 --repeat-preclaim-abort 1 --approved-by "<name>" \
        --provenance "<text>" --label REAL|TEST_ONLY \
        --tokenizer-runtime <dir> --model <gguf>
"""

from __future__ import annotations

import argparse
import hashlib
import json
import secrets
from dataclasses import asdict, dataclass, fields
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

from s39_p import storage
from s41_p.contracts import Limits, require
from s42_p.cloud import INSTANCE_ID, RESOURCE
from s42_p.control import Config, software
from s42_p.watchdog import MAX_CONFIRMATION_SECONDS, build_lease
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
from s51_b_c1.gcp_resumability import reopen_gcp_live_resumable

from aries.classification.contracts import instant_from_json
from aries.contracts import ContractError
from aries.extraction.workflow import file_hash
from aries.preprocessing.contracts import fingerprint

from . import driver

# Guest timer `OnBootSec=55min`: the GCE STOP must come first, with margin.
MAX_TERMINATION_MINUTES = 50
LABELS = {"REAL", "TEST_ONLY"}
# S42 timeouts written by this assembler, and the attempt ceiling of the S49 executor.
COMMAND_SECONDS, BOOT_SECONDS, PROBE_SECONDS, ATTEMPT_SECONDS = 15, 300, 180, 185
# Same worst case the driver requires before a slot may start (`Inputs.reserve_seconds`).
SLOT_RESERVE_SECONDS = (
    BOOT_SECONDS
    + PROBE_SECONDS
    + driver.C1_RUNTIME_VERIFY_SECONDS
    + 3 * (driver.C1_STAGE_PROBE_SECONDS + driver.S42_STAGE_OBSERVATION_SECONDS + ATTEMPT_SECONDS)
    + driver.PERSISTENCE_MARGIN_SECONDS
)


@dataclass(frozen=True)
class Environment:
    """Private operator values; read from JSON, never defaulted."""

    corpus: str
    authorization: str
    local_authorization: str
    rights: str
    decisions: str
    known_hosts: str
    api_key: str
    ssh_key: str
    batch: str
    ledger: str
    output_prefix: str
    firewall_sha256: str
    runtime_arguments_sha256: str
    ssh_public_key_sha256: str
    tunnel_arguments_sha256: str
    cost_evidence: str
    permissions_evidence: str
    guest_history_evidence: str
    minimum_available_bytes: int


@dataclass(frozen=True)
class Window:
    """Minutes from each slot's start; a human decision for the whole pack."""

    stop: int
    termination: int
    finish: int
    incident: int


@dataclass(frozen=True)
class Budget:
    budget_usd: float
    margin_usd: float
    cost_bound_usd: float


def load_environment(path: Path) -> Environment:
    value = json.loads(storage.private(path).read_text(encoding="utf-8"))
    names = {item.name for item in fields(Environment)}
    require(isinstance(value, dict) and set(value) == names, "PACK_ENVIRONMENT_INVALID")
    environment = Environment(**value)
    require(
        all(
            isinstance(getattr(environment, name), str) and bool(getattr(environment, name).strip())
            for name in names - {"minimum_available_bytes"}
        )
        and type(environment.minimum_available_bytes) is int
        and environment.minimum_available_bytes > 0,
        "PACK_ENVIRONMENT_INVALID",
    )
    return environment


def issued_continuation(
    first: int, batch: Path, ledger: Path, corpus: dict[str, Any]
) -> dict[str, Any]:
    """Read-only: the batch state at issue, which every slot of the pack binds."""
    if first == 1:
        require(not batch.exists() and not ledger.exists(), "C1_BATCH_ALREADY_EXISTS")
        return {
            "completed_documents": 0,
            "previous_checkpoint_sha256": None,
            "batch_manifest_sha256": None,
        }
    require(batch.is_dir() and ledger.is_file(), "C1_BATCH_NOT_FOUND")
    state = reopen_gcp_live_resumable(batch, ledger, corpus)
    sessions = [session["ledger"] for session in state["sessions"]]
    require(
        state["status"] == "RESUMABLE"
        and state["next_rank"] == first
        and state["completed_documents"] == len(state["checkpoints"]) == len(sessions)
        and all(session["status"] == "TERMINATED" for session in sessions),
        "C1_BATCH_NOT_AT_FIRST_RANK",
    )
    return {
        "completed_documents": first - 1,
        "previous_checkpoint_sha256": fingerprint(state["checkpoints"][-1]),
        "batch_manifest_sha256": fingerprint(state["manifest"]),
    }


def _validate_parameters(
    window: Window,
    budget: Budget,
    *,
    slots: int,
    first: int,
    last: int,
    spacing: timedelta,
    repeat: int,
    t0: datetime,
    now: datetime,
    labels: tuple[str, str, str, str],
) -> None:
    pack_id, approved_by, provenance, label = labels
    require(
        all(isinstance(value, str) and bool(value.strip()) for value in labels)
        and label in LABELS
        and all(c.isalnum() or c == "-" for c in pack_id)
        and 1 <= first <= last
        and last - first + 1 <= slots <= driver.MAX_PACK_SLOTS
        and repeat in {0, 1}
        and spacing > timedelta(0)
        and t0 >= now
        and 0 < window.stop < window.termination <= MAX_TERMINATION_MINUTES
        and window.termination < window.finish <= window.incident
        and (window.finish - window.termination) * 60 <= MAX_CONFIRMATION_SECONDS
        and 0 < budget.margin_usd < budget.budget_usd
        and 0 < budget.cost_bound_usd
        and budget.cost_bound_usd + budget.margin_usd <= budget.budget_usd,
        "PACK_PARAMETERS_INVALID",
    )
    require(window.stop * 60 >= SLOT_RESERVE_SECONDS, "PACK_WINDOW_TOO_SHORT")
    assert approved_by and provenance


def assemble_pack(
    environment: Environment,
    *,
    readback: dict[str, Any],
    token_preflight: dict[str, Any],
    pack_id: str,
    approved_by: str,
    provenance: str,
    label: str,
    first_rank: int,
    last_rank: int,
    slots: int,
    t0: datetime,
    spacing: timedelta,
    window: Window,
    budget: Budget,
    repeat_preclaim_abort: int,
    now: datetime | None = None,
    preflight: Preflight | None = None,
) -> dict[str, Any]:
    """Write the slots and the pack; with `preflight`, reopen it exactly as the driver."""
    now = now or datetime.now(timezone.utc)
    _validate_parameters(
        window,
        budget,
        slots=slots,
        first=first_rank,
        last=last_rank,
        spacing=spacing,
        repeat=repeat_preclaim_abort,
        t0=t0,
        now=now,
        labels=(pack_id, approved_by, provenance, label),
    )
    corpus = reopen_corpus(storage.private(Path(environment.corpus)))
    require(last_rank <= len(driver._selected(corpus)), "PACK_PARAMETERS_INVALID")
    authorization = storage.unseal(storage.private(Path(environment.authorization)))
    local = storage.unseal(storage.private(Path(environment.local_authorization)))
    rights = storage.unseal(storage.private(Path(environment.rights)))
    batch = storage.private(Path(environment.batch))
    ledger = storage.private(Path(environment.ledger))
    known_hosts = storage.private(Path(environment.known_hosts))
    decisions = storage.private(Path(environment.decisions))
    continuation = issued_continuation(first_rank, batch, ledger, corpus)
    base = storage.private(Path(f"{environment.output_prefix}-{pack_id}"))
    suffix = label.lower().replace("_", "-")
    session_ids = [f"s51-c1-{pack_id}-slot{k:02d}-{suffix}" for k in range(1, slots + 1)]
    max_tokens = authorization["max_tokens_per_session"]
    max_calls = authorization["max_calls_per_session"]
    slot_tokens = max_tokens // max_calls - 1024
    require(max_calls == 3 and 0 < slot_tokens <= 32768 - 1024, "PACK_PARAMETERS_INVALID")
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
        tag = f"{pack_id.upper()}-SLOT{k:02d}-{label}"
        shutdown = safety.prepare_shutdown_plan(
            readback,
            prepared_at_utc=now.isoformat(),
            start_not_before_utc=start.isoformat(),
            termination_time_utc=termination.isoformat(),
            shutdown_reserve_seconds=(window.termination - window.stop) * 60,
            authorization_reference=f"S51-C1-PACK-S43-SHUTDOWN-{tag}",
        )
        limits = Limits(
            max_calls,
            shutdown.session_seconds,
            ATTEMPT_SECONDS,
            shutdown.shutdown_reserve_seconds,
            budget.budget_usd,
            budget.margin_usd,
            max_tokens,
            shutdown.termination_time_utc,
            False,
        )
        plan = {
            "mode": "LIVE",
            "rank_range": {"first": first_rank, "last": last_rank},
            "pack": {"pack_id": pack_id, "slot": k, "session_ids": session_ids},
            "continuation": continuation,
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
            COMMAND_SECONDS,
            BOOT_SECONDS,
            PROBE_SECONDS,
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
            "reference": f"S51-C1-PACK-SESSION-{tag}",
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
        execution_path = decisions / f"execution-authorization-{pack_id}-slot{k:02d}-{suffix}.json"
        require(not execution_path.exists(), "OUTPUT_MUST_BE_NEW_AND_INDEPENDENT")
        cleanup = {
            "schema": session_cleanup.APPROVAL_SCHEMA,
            "shutdown_plan_sha256": shutdown.sha256,
            "approved_by": approved_by,
            "reference": f"S51-C1-PACK-S43-CLEANUP-{tag}",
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
            driver.CLEANUP_AUTHORIZATION: cleanup,
            "operations-approval.json": {
                "config_sha256": fingerprint(asdict(config)),
                "approved_by": approved_by,
                "reference": f"S51-C1-PACK-S42-OPERATIONS-{tag}",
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
            "audit": str(Path(f"{directory}-audit")),
            "output": str(Path(f"{directory}-output")),
            "cleanup": str(Path(f"{directory}-cleanup")),
        }
        dossier = {
            "schema": driver.SLOT_SCHEMA,
            "software": driver.implementation(),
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
    for directory, execution_path, files, execution in staged:
        storage.save(execution_path, execution)
        storage.create(directory)
        for name, value in files.items():
            storage.save(directory / name, value)
    pack_dir = storage.create(base)
    pack = {
        "schema": driver.PACK_SCHEMA,
        "kind": "HUMAN_DECISION",
        "pack_id": pack_id,
        "approved_by": approved_by,
        "reference": f"S51-C1-PACK-{pack_id.upper()}-{label}",
        "provenance": provenance,
        "received_at": now.isoformat(),
        "expires_at": finish.isoformat(),
        "revoked": False,
        "rank_range": {"first": first_rank, "last": last_rank},
        "repeat_preclaim_abort": repeat_preclaim_abort,
        "slots": entries,
    }
    storage.save(pack_dir / "pack.json", pack)
    summary = {
        "pack_directory": str(pack_dir),
        "pack_sha256": fingerprint(pack),
        "label": label,
        "rank_range": pack["rank_range"],
        "continuation": continuation,
        "slots": summaries,
    }
    if preflight is not None:
        summary["readiness"] = driver.pack_readiness(pack_dir, fingerprint(pack), preflight)
    return summary


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="C1 session-pack assembler (no cloud access)")
    parser.add_argument("environment", type=Path)
    parser.add_argument("--readback", type=Path, required=True)
    parser.add_argument("--pack-id", required=True)
    parser.add_argument("--first-rank", type=int, required=True)
    parser.add_argument("--last-rank", type=int, required=True)
    parser.add_argument("--slots", type=int, required=True)
    parser.add_argument("--t0", required=True)
    parser.add_argument("--spacing-minutes", type=int, required=True)
    for name in ("stop", "termination", "finish", "incident"):
        parser.add_argument(f"--{name}-minutes", type=int, required=True)
    for name in ("budget", "margin", "cost-bound"):
        parser.add_argument(f"--{name}-usd", type=float, required=True)
    parser.add_argument("--repeat-preclaim-abort", type=int, choices=(0, 1), required=True)
    parser.add_argument("--approved-by", required=True)
    parser.add_argument("--provenance", required=True)
    parser.add_argument("--label", choices=sorted(LABELS), required=True)
    parser.add_argument("--tokenizer-runtime", type=Path, required=True)
    parser.add_argument("--model", type=Path, required=True)
    a = parser.parse_args(argv)
    from s49.generative_tokens import LlamaCppTokenCounter
    from s49.token_preflight import contract

    try:
        counter = LlamaCppTokenCounter(a.tokenizer_runtime, a.model)
        specification = contract(counter.identity, exact=True)
        summary = assemble_pack(
            load_environment(a.environment),
            readback=json.loads(a.readback.read_text(encoding="utf-8")),
            token_preflight=specification,
            pack_id=a.pack_id,
            approved_by=a.approved_by,
            provenance=a.provenance,
            label=a.label,
            first_rank=a.first_rank,
            last_rank=a.last_rank,
            slots=a.slots,
            t0=instant_from_json(a.t0),
            spacing=timedelta(minutes=a.spacing_minutes),
            window=Window(
                a.stop_minutes, a.termination_minutes, a.finish_minutes, a.incident_minutes
            ),
            budget=Budget(a.budget_usd, a.margin_usd, a.cost_bound_usd),
            repeat_preclaim_abort=a.repeat_preclaim_abort,
            preflight=Preflight(specification, counter),
        )
    except (ContractError, OSError, ValueError, KeyError) as error:
        print(
            json.dumps(
                {"status": "FAIL", "code": driver.failure_code(error, "PACK_ASSEMBLY_FAILED")}
            )
        )
        return 2
    print(json.dumps(summary, indent=1, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
