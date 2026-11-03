"""Private prospective graph envelope and independent read-only contract replay."""

from collections.abc import Callable
from copy import deepcopy
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, cast

from s37_gcp.config import InferenceError
from s39_p.storage import create, hashes, private, save, unseal
from s43_m.workflow import logical
from s48.embedding import Encoder
from s48.governance import verify_snapshot
from s48.graph import config, execute, validate_state
from s48.retrieval import SemanticRetriever, verify_index
from s48.workflow import implementation as previous_implementation
from s48.workflow import status

from aries.contracts import ContractError
from aries.extraction.workflow import file_hash
from aries.preprocessing.contracts import fingerprint

from . import SCHEMA
from .checkpoints import Checkpoints
from .executor import Executor, SimulatedExecutor
from .graph import GraphPorts
from .protocol import configuration
from .retrieval_strategy import online as online_strategy
from .retrieval_strategy import replay as replay_strategy

FILES = ("plan.json", "index.json", "result.json")


def implementation() -> dict[str, Any]:
    value = previous_implementation()
    root = Path(__file__).resolve().parents[2]
    for package in ("s41_p", "s42_p", "s43_p", "s49"):
        for path in sorted((root / "extensions" / package).glob("*.py")):
            value["files"][str(path.relative_to(root))] = file_hash(path)
    return value


def logical_state(state: dict[str, Any]) -> str:
    value = deepcopy(state)
    for step in value["row"]["experimental"].values():
        attempt = step.get("attempt")
        if attempt and attempt.get("access"):
            attempt["access"]["generation"]["duration_seconds"] = 0
    return logical([value])


def run(
    snapshot: dict[str, Any],
    index: dict[str, Any],
    encoder: Encoder,
    output: Path,
    *,
    settings: dict[str, Any] | None = None,
    executor: Executor | None = None,
    session: dict[str, Any] | None = None,
    gate: Callable[[], None] | None = None,
    retrieval_strategy: dict[str, Any] | None = None,
) -> dict[str, Any]:
    settings = deepcopy(config() if settings is None else settings)
    doc = verify_snapshot(snapshot)
    verify_index(index)
    if encoder.identity != index["model"]:
        raise ContractError("MODEL_IDENTITY_MISMATCH")
    # LIVE is only supplied by the S41 workload with its actual session binding.
    if settings["mode"] == "LIVE" and (session is None or executor is None):
        raise ContractError("SUPERVISED_SESSION_REQUIRED")
    if settings["mode"] == "LIVE":
        from .session import approve
        from .session import reopen as reopen_session

        assert session is not None
        approved_plan, _ = reopen_session(Path(session["source"]))
        approve(
            Path(session["authorization"]),
            fingerprint(approved_plan),
            "LIVE",
            datetime.now(timezone.utc),
        )
        if (
            session["plan_sha256"] != fingerprint(approved_plan)
            or fingerprint(approved_plan["snapshot"]) != fingerprint(snapshot)
            or approved_plan["index"] != index
            or approved_plan["config"] != settings
            or gate is None
            or approved_plan.get("retrieval_strategy") != retrieval_strategy
        ):
            raise ContractError("SUPERVISED_PLAN_MISMATCH")
    executor = executor or SimulatedExecutor(settings["failure"], settings["failure_agent"])
    ports = GraphPorts(doc, settings["mode"], executor, gate)
    ports.validate_config(settings)
    plan = {
        "schema": SCHEMA,
        "snapshot": snapshot,
        "index_sha256": index["index_sha256"],
        "config": settings,
        "software": implementation(),
        "session": session,
        "generation": configuration(),
    }
    if retrieval_strategy is not None:
        plan["retrieval_strategy"] = retrieval_strategy
    output = private(output)
    if output.exists():
        value = reopen(output)
        if fingerprint(unseal(output / "plan.json")) != fingerprint(plan):
            raise ContractError("PLAN_CONFLICT")
        return cast(dict[str, Any], value)
    create(output)
    journal = getattr(executor, "diagnostics", None)
    persist = journal.save_artifact if journal is not None else save
    persist(output / "plan.json", plan)
    persist(output / "index.json", index)
    ports.checkpoints = Checkpoints(output, plan)
    strategy = (
        online_strategy(retrieval_strategy, index, encoder)
        if retrieval_strategy is not None
        else None
    )
    state = execute(
        snapshot,
        index,
        SemanticRetriever(index, encoder),
        settings,
        fingerprint(plan),
        ports=ports,
        strategy=strategy,
    )
    stored = {k: v for k, v in state.items() if k != "raw"}
    value = {
        "schema": SCHEMA,
        "plan_sha256": fingerprint(plan),
        "state": stored,
        "logical_sha256": logical_state(stored),
        "processing_status": status(stored),
        "provenance": settings["mode"],
        "scientific_evaluation": "NOT_PERFORMED",
    }
    persist(output / "result.json", value)
    persist(output / "receipt.json", {"schema": SCHEMA, "files": hashes(output, FILES)})
    return reopen(output)


def reopen(output: Path, *, revoked: bool = False) -> dict[str, Any]:
    """No execution, embedding, graph construction, preparation or filesystem writes."""
    try:
        output = private(output)
        if unseal(output / "receipt.json") != {"schema": SCHEMA, "files": hashes(output, FILES)}:
            raise ContractError("RECEIPT_MISMATCH")
        plan, index, value = (unseal(output / n) for n in FILES)
        required = {
            "schema",
            "snapshot",
            "index_sha256",
            "config",
            "software",
            "session",
            "generation",
        }
        if (
            not set(plan) - required <= {"retrieval_strategy"}
            or not required <= set(plan)
            or set(value)
            != {
                "schema",
                "plan_sha256",
                "state",
                "logical_sha256",
                "processing_status",
                "provenance",
                "scientific_evaluation",
            }
            or plan["schema"] != SCHEMA
            or value["schema"] != SCHEMA
            or plan["software"] != implementation()
            or plan["generation"] != configuration()
            or value["plan_sha256"] != fingerprint(plan)
            or plan["index_sha256"] != index["index_sha256"]
            or value["provenance"] != plan["config"]["mode"]
            or value["scientific_evaluation"] != "NOT_PERFORMED"
        ):
            raise ContractError("BUNDLE_LINEAGE_MISMATCH")
        doc = verify_snapshot(plan["snapshot"], revoked=revoked)
        verify_index(index, revoked=revoked)
        strategy = (
            replay_strategy(plan["retrieval_strategy"], index)
            if "retrieval_strategy" in plan
            else None
        )
        validate_state(
            value["state"],
            plan["snapshot"],
            index,
            plan["config"],
            fingerprint(plan),
            ports=GraphPorts(doc, value["provenance"]),
            strategy=strategy,
        )
        if logical_state(value["state"]) != value["logical_sha256"] or value[
            "processing_status"
        ] != status(value["state"]):
            raise ContractError("RESULT_MISMATCH")
        return value
    except ContractError:
        raise
    except (InferenceError, KeyError, TypeError, ValueError, OSError) as error:
        raise ContractError("INVALID_S49_BUNDLE") from error
