"""Independent S49 session receipt verification; no operational control calls."""

from dataclasses import asdict
from pathlib import Path
from typing import Any

from s39_p import storage
from s41_p.contracts import Limits, Observation, number, require
from s41_p.verification import RECEIPT_FIELDS, logical

from aries.classification.contracts import instant_from_json
from aries.contracts import ContractError
from aries.preprocessing.contracts import fingerprint

from .session import GraphApproval, GraphWorkload
from .session import reopen as reopen_plan
from .workflow import reopen


def agents(result: dict[str, Any]) -> dict[str, Any]:
    """Expose validated per-node states without claiming absent calls occurred."""
    return {
        name: {
            "status": step["status"],
            "error": step["error"],
            "response_provenance": result["provenance"]
            if step["attempt"] and step["attempt"]["response"] is not None
            else "NOT_OBSERVED",
        }
        for name, step in result["state"]["row"]["experimental"].items()
    }


def bundle_summary(directory: Path) -> dict[str, Any]:
    result = reopen(directory)
    return {
        "graph_status": result["processing_status"],
        "provenance": result["provenance"],
        "agents": agents(result),
        "operational_shutdown_verified": False,
        "shutdown_evidence": "SUPERVISOR_RECEIPT_REQUIRED",
    }


def inspect(directory: Path) -> dict[str, Any]:
    try:
        original_hash = storage.hashes(directory, ("receipt.json",))
    except FileNotFoundError:
        raise ContractError("SESSION_RECEIPT_UNAVAILABLE") from None
    receipt = storage.unseal(directory / "receipt.json")
    require(
        set(receipt) == RECEIPT_FIELDS and receipt["schema"] == GraphWorkload.schema,
        "S49_RECEIPT_SCHEMA",
    )
    plan, _ = reopen_plan(Path(receipt["plan_directory"]))
    require(
        receipt["plan_sha256"] == fingerprint(plan)
        and receipt["mode"] == plan["mode"]
        and receipt["scientific_evaluation"] == "NOT_PERFORMED",
        "SESSION_LINEAGE",
    )
    approved = GraphApproval(**storage.unseal(Path(receipt["authorization_path"])))
    approved.validate(fingerprint(plan), plan["mode"], instant_from_json(receipt["started_at"]))
    require(receipt["approval"] == asdict(approved), "APPROVAL_MISMATCH")
    if (directory / "lifecycle.json").exists():
        from s41_p.diagnostics import verify as verify_lifecycle

        verify_lifecycle(directory, receipt)
    diagnostics = directory / "diagnostics"
    if receipt["mode"] == "LIVE" and receipt["attempt_files"]:
        require(diagnostics.exists(), "DIAGNOSTICS_REQUIRED")
    if diagnostics.exists():
        from .diagnostics import verify

        verify(diagnostics, receipt["plan_sha256"])
    names = tuple(receipt["attempt_files"])
    require(names in ((), ("graph-reference.json",)), "SESSION_FILES")
    require(receipt["attempt_files"] == storage.hashes(directory, names), "SESSION_FILE_HASH")
    rows = [storage.unseal(directory / n) for n in names]
    require(receipt["logical_sha256"] == logical(receipt, rows), "SESSION_LOGICAL_HASH")
    require(type(receipt["calls"]) is int and 0 <= receipt["calls"] <= 3, "SESSION_CALL_LIMIT")
    limits = Limits(**plan["limits"])
    start, finish = (instant_from_json(receipt[k]) for k in ("started_at", "finished_at"))
    require(start <= finish, "SESSION_TIME_ORDER")
    number(receipt["duration_seconds"])
    require(
        receipt["shutdown"] in {"TERMINATED", "NOT_OPENED", "UNCONFIRMED"}
        and (receipt["status"] == "SHUTDOWN_UNCONFIRMED") == (receipt["shutdown"] == "UNCONFIRMED")
        and (
            (receipt["mode"] == "LIVE" and receipt["simulation_scenario"] is None)
            or (receipt["mode"] == "SIMULATED" and receipt["simulation_scenario"] == "standard")
        ),
        "SESSION_STATUS_PROVENANCE_MISMATCH",
    )
    require(bool(receipt["observations"]), "SESSION_OBSERVATIONS_REQUIRED")
    if receipt["shutdown"] == "NOT_OPENED":
        require(
            receipt["status"] == "ABORTED" and receipt["calls"] == 0 and not rows,
            "SESSION_NOT_OPENED_MISMATCH",
        )
    for observation in receipt["observations"]:
        Observation(**observation).validate(receipt["mode"], 3, limits)
    node_states: dict[str, Any] = {}
    if rows:
        result = reopen(directory / "graph")
        binding = storage.unseal(directory / "graph" / "plan.json")["session"]
        require(
            binding["plan_sha256"] == fingerprint(plan)
            and binding["source"] == receipt["plan_directory"]
            and binding["authorization"] == receipt["authorization_path"]
            and binding["lifecycle_owner"] == "s41_p.workflow.run"
            and binding["shutdown"] == "PENDING"
            and result["provenance"] == receipt["mode"]
            and rows[0]["result"]["result_sha256"] == fingerprint(result),
            "GRAPH_SESSION_MISMATCH",
        )
        attempts = sum(
            s["attempt"] is not None for s in result["state"]["row"]["experimental"].values()
        )
        require(receipt["calls"] <= attempts <= 3, "SESSION_ATTEMPT_COUNT")
        node_states = agents(result)
        if receipt["status"] == "COMPLETE":
            require(receipt["calls"] == attempts, "SESSION_CALL_COUNT_MISMATCH")
    if receipt["status"] == "COMPLETE":
        require(
            bool(rows)
            and result["processing_status"] == "COMPLETE"
            and receipt["reason"] is None
            and receipt["shutdown"] == "TERMINATED"
            and instant_from_json(receipt["finished_at"]) <= instant_from_json(limits.deadline_utc)
            and 0 <= receipt["duration_seconds"] <= limits.session_seconds,
            "SESSION_COMPLETION_NOT_PROVEN",
        )
    else:
        require(
            receipt["status"] in {"ABORTED", "SHUTDOWN_UNCONFIRMED"}
            and receipt["reason"] is not None,
            "SESSION_FAILURE_STATE",
        )
    require(storage.hashes(directory, ("receipt.json",)) == original_hash, "RECEIPT_CHANGED")
    return {
        "schema": receipt["schema"],
        "plan_sha256": fingerprint(plan),
        "status": receipt["status"],
        "shutdown": receipt["shutdown"],
        "calls": receipt["calls"],
        "provenance": receipt["mode"],
        "agents": node_states,
        "agent_evidence": "VALIDATED_GRAPH" if rows else "UNAVAILABLE_PARTIAL_SESSION",
        "lifecycle_evidence": "VERIFIED"
        if (directory / "lifecycle.json").exists()
        else "NOT_RECORDED",
        "operational_shutdown_verified": receipt["mode"] == "LIVE"
        and receipt["shutdown"] == "TERMINATED",
        "scientific_evaluation": "NOT_PERFORMED",
    }
