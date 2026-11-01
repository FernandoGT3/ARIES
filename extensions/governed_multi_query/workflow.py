"""A separate authorization boundary, never a bypass of the TEST_ONLY runner."""

from copy import deepcopy
from dataclasses import asdict
from pathlib import Path
from typing import Any

from multi_query.retrieval import MultiQuery
from multi_query.segmentation import Policy, Segmenter
from multi_query.workflow import implementation as inherited
from prospective_batch.admission import Approval, boundary
from prospective_batch.workflow import validate_plan as validate_base
from s39_p.storage import create, hashes, private, save, unseal
from s48.embedding import Encoder
from s48.governance import verify_snapshot
from s48.graph import execute, validate_state
from s48.workflow import status
from s49.executor import SimulatedExecutor
from s49.graph import GraphPorts
from s49.workflow import logical_state

from aries.classification.contracts import object_fields
from aries.contracts import ContractError
from aries.extraction.workflow import file_hash
from aries.preprocessing.contracts import fingerprint

from . import SCHEMA
from .input_policy import (
    AgentBudgetPolicy,
    InputPolicy,
    SummarySimulationPolicy,
    policy_from_mapping,
    summary_policy_from_mapping,
)
from .manifest import (
    EXECUTION_SCHEMA,
    source_directories,
    validate_execution_base,
)

RESULT_SCHEMA = "p0-governed-multi-query-result-v2"


def implementation() -> dict[str, Any]:
    value = inherited()
    root = Path(__file__).resolve().parents[2]
    for path in sorted(Path(__file__).parent.glob("*.py")):
        value["files"][str(path.relative_to(root))] = file_hash(path)
    return value


@boundary
def plan(
    base: dict[str, Any],
    policy: Policy = Policy(),
    *,
    input_policy: InputPolicy | None = None,
    summary_simulation_policy: SummarySimulationPolicy | None = None,
) -> dict[str, Any]:
    if base.get("schema") == EXECUTION_SCHEMA and input_policy is None:
        input_policy = AgentBudgetPolicy()
    if base.get("schema") == EXECUTION_SCHEMA and summary_simulation_policy is None:
        summary_simulation_policy = SummarySimulationPolicy()
    value = deepcopy(
        {"schema": SCHEMA, "base": base, "policy": asdict(policy), "software": implementation()}
    )
    if input_policy is not None:
        value["input_policy"] = asdict(input_policy)
    if summary_simulation_policy is not None:
        value["summary_simulation_policy"] = asdict(summary_simulation_policy)
    validate(value)
    return value


@boundary
def validate(value: dict[str, Any]) -> None:
    fields = {"schema", "base", "policy", "software"}
    if "input_policy" in value:
        fields.add("input_policy")
        policy_from_mapping(value["input_policy"])
    if "summary_simulation_policy" in value:
        fields.add("summary_simulation_policy")
        summary_policy_from_mapping(value["summary_simulation_policy"])
    object_fields(value, fields)
    if value["schema"] != SCHEMA or value["software"] != implementation():
        raise ContractError("GOVERNED_MULTI_QUERY_IDENTITY")
    Policy(**value["policy"])
    # Reopens actual PREPARE and INDEX decisions and exact receipt lineage.
    if value["base"].get("schema") == EXECUTION_SCHEMA:
        validate_execution_base(value["base"])
        if (
            value["policy"] != value["base"]["policies"]["multi_query"]
            or value.get("input_policy") != value["base"]["policies"]["agent_budget"]
            or value.get("summary_simulation_policy")
            != value["base"]["policies"]["simulated_summary"]
        ):
            raise ContractError("COMPOSED_EXECUTION_POLICY_MISMATCH")
    else:
        validate_base(value["base"])
    if any(
        r["candidate"]["permissions"]["TRANSMIT"] is not False
        for r in value["base"]["records"] + value["base"]["context"]
    ):
        raise ContractError("EXTERNAL_TRANSMISSION_MUST_BE_DISABLED")


def origins(value: dict[str, Any]) -> set[str]:
    return {r["candidate"]["origin"] for r in value["base"]["records"] + value["base"]["context"]}


def execution_id(value: dict[str, Any], position: int) -> str:
    return fingerprint({"plan_sha256": fingerprint(value), "position": position})


def item_result(
    value: dict[str, Any], position: int, state: dict[str, Any] | None
) -> dict[str, Any]:
    record = value["base"]["records"][position]
    result = {
        "position": position,
        "origin": record["candidate"]["origin"],
        "snapshot_sha256": fingerprint(record["snapshot"]),
        "state": state,
        "status": status(state) if state is not None else record["status"],
        "logical_sha256": logical_state(state) if state is not None else None,
        "provenance": "SIMULATED" if state is not None else "NOT_EXECUTED",
    }
    if "input_policy" in value:
        policy = policy_from_mapping(value["input_policy"])
        doc = verify_snapshot(record["snapshot"]) if state is not None else None
        result["input_budgets"] = {
            name: policy.budget(step["attempt"]["request"], doc)
            if doc is not None and step["attempt"] is not None
            else {"code": "NOT_ATTEMPTED"}
            for name, step in (state["row"]["experimental"].items() if state else [])
        }
    return result


def _expanded_result(value: dict[str, Any], rows: list[dict[str, Any]]) -> dict[str, Any]:
    """Preserve the in-memory API while persisted v2 results reference full records."""
    return {
        "schema": SCHEMA,
        "plan_sha256": fingerprint(value),
        "documents": rows,
        "provenance": "SIMULATED",
        "real_generation_calls": 0,
        "scientific_evaluation": "NOT_PERFORMED",
        "access": "PRIVATE_INTERNAL_ONLY",
    }


def _record_reference(output: Path, position: int, row: dict[str, Any]) -> dict[str, Any]:
    state = row["state"]
    steps = state["row"]["experimental"] if state is not None else {}
    return {
        "position": position,
        "record_file": f"record-{position}.json",
        "record_file_sha256": file_hash(output / f"record-{position}.json"),
        "record_sha256": fingerprint(row),
        "origin": row["origin"],
        "snapshot_sha256": row["snapshot_sha256"],
        "status": row["status"],
        "route": state["row"]["route"] if state is not None else None,
        "provenance": row["provenance"],
        "retrieval_status": state["retrieval"]["status"] if state is not None else None,
        "agent_statuses": {name: step["status"] for name, step in steps.items()},
        "input_budget_codes": {
            name: budget["code"] for name, budget in row.get("input_budgets", {}).items()
        },
    }


def _compact_result(
    value: dict[str, Any], rows: list[dict[str, Any]], output: Path
) -> dict[str, Any]:
    return {
        "schema": RESULT_SCHEMA,
        "plan_sha256": fingerprint(value),
        "records": [_record_reference(output, position, row) for position, row in enumerate(rows)],
        "provenance": "SIMULATED",
        "real_generation_calls": 0,
        "scientific_evaluation": "NOT_PERFORMED",
        "access": "PRIVATE_INTERNAL_ONLY",
    }


def ports_for(
    value: dict[str, Any], snapshot: dict[str, Any], settings: dict[str, Any], *, executing: bool
) -> GraphPorts:
    doc = verify_snapshot(snapshot)
    if "input_policy" not in value:
        executor = (
            SimulatedExecutor(settings["failure"], settings["failure_agent"]) if executing else None
        )
        return GraphPorts(doc, "SIMULATED", executor)
    policy = policy_from_mapping(value["input_policy"])
    summary_policy = (
        summary_policy_from_mapping(value["summary_simulation_policy"])
        if "summary_simulation_policy" in value
        else None
    )
    builder = policy.payload
    limits = policy.message_limits()
    executor = (
        SimulatedExecutor(
            settings["failure"],
            settings["failure_agent"],
            payload_builder=builder,
            message_limits=limits,
            summary_simulation=summary_policy.select if summary_policy is not None else None,
        )
        if executing
        else None
    )
    return GraphPorts(doc, "SIMULATED", executor, payload_builder=builder, message_limits=limits)


@boundary
def run(
    value: dict[str, Any], approval: Approval, encoder: Encoder, tokenizer: Path, output: Path
) -> dict[str, Any]:
    value = deepcopy(value)
    validate(value)
    decision = approval.check(value, "EXECUTE_SIMULATED", origins(value))
    segmenter = Segmenter(tokenizer)
    base = value["base"]
    if encoder.identity != base["index"]["model"]:
        raise ContractError("MODEL_IDENTITY_MISMATCH")
    output = private(output)
    if output.exists():
        result = reopen(output, tokenizer)
        if unseal(output / "plan.json") != value:
            raise ContractError("EXECUTION_PLAN_CONFLICT")
        return result
    if base.get("schema") == EXECUTION_SCHEMA:
        protected = (*source_directories(base), approval.path.parent)
    else:
        context_dir = Path(base["context_receipt"]["directory"])
        protected = (
            Path(base["preparation"]["directory"]),
            context_dir,
            Path(unseal(context_dir / "plan.json")["preparation"]["directory"]),
            approval.path.parent,
        )
    create(output, protected)
    save(output / "plan.json", value)
    save(output / "approval.json", decision)
    rows = []
    for position, record in enumerate(base["records"]):
        approval.check(value, "EXECUTE_SIMULATED", origins(value))
        validate(value)
        state = None
        if record["status"] == "PREPARED":
            snapshot, settings = record["snapshot"], record["candidate"]["settings"]
            strategy = MultiQuery.online_local(
                segmenter, Policy(**value["policy"]), base["index"], encoder
            )
            ports = ports_for(value, snapshot, settings, executing=True)
            assert strategy.search is not None
            observed = execute(
                snapshot,
                base["index"],
                strategy.search,
                settings,
                execution_id(value, position),
                ports=ports,
                strategy=strategy,
            )
            state = {k: v for k, v in observed.items() if k != "raw"}
        row = item_result(value, position, state)
        save(output / f"record-{position}.json", row)
        rows.append(row)
    approval.check(value, "EXECUTE_SIMULATED", origins(value))
    result = _expanded_result(value, rows)
    save(output / "result.json", _compact_result(value, rows, output))
    names = ("plan.json", "approval.json", "result.json", *(f"record-{i}.json" for i in range(6)))
    save(output / "receipt.json", {"schema": SCHEMA, "files": hashes(output, names)})
    return reopen(output, tokenizer)


@boundary
def reopen(output: Path, tokenizer: Path, *, revoked: bool = False) -> dict[str, Any]:
    if revoked:
        raise ContractError("RIGHTS_REVOKED")
    output = private(output)
    names = ("plan.json", "approval.json", "result.json", *(f"record-{i}.json" for i in range(6)))
    if (
        any(p.is_symlink() for p in output.rglob("*"))
        or {p.name for p in output.iterdir()} != set(names) | {"receipt.json"}
        or unseal(output / "receipt.json") != {"schema": SCHEMA, "files": hashes(output, names)}
    ):
        raise ContractError("GOVERNED_RECEIPT_MISMATCH")
    value, result = unseal(output / "plan.json"), unseal(output / "result.json")
    validate(value)
    decision = unseal(output / "approval.json")
    Approval(output / "approval.json", fingerprint(decision)).check(
        value, "EXECUTE_SIMULATED", origins(value), active=False
    )
    strategy = MultiQuery(Segmenter(tokenizer), Policy(**value["policy"]))
    rows = []
    for position, record in enumerate(value["base"]["records"]):
        row = unseal(output / f"record-{position}.json")
        state = row["state"]
        if record["status"] == "PREPARED":
            snapshot = record["snapshot"]
            validate_state(
                state,
                snapshot,
                value["base"]["index"],
                record["candidate"]["settings"],
                execution_id(value, position),
                ports=ports_for(value, snapshot, record["candidate"]["settings"], executing=False),
                strategy=strategy,
            )
        elif state is not None:
            raise ContractError("UNPREPARED_RECORD_EXECUTED")
        if row != item_result(value, position, state):
            raise ContractError("GOVERNED_RESULT_MISMATCH")
        rows.append(row)
    expected = _expanded_result(value, rows)
    compact = _compact_result(value, rows, output)
    # A short historical v1 result may still be reopened. New writes are always
    # compact v2; neither representation can override the validated record files.
    if result not in (compact, expected) or type(result["real_generation_calls"]) is not int:
        raise ContractError("GOVERNED_RESULT_MISMATCH")
    return expected
