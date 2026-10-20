"""S43 nodes injected into the S42 StateGraph topology, not a second orchestrator."""

from collections.abc import Mapping
from copy import deepcopy
from dataclasses import asdict
from datetime import datetime, timezone
from time import perf_counter
from typing import Any

from langsmith import tracing_context
from s37_p.workflow import context as admission_context
from s42_m.graph import GraphState, build, initial
from s42_m.retrieval import Retriever

from aries.classification.contracts import PreparedReference
from aries.contracts import ContractError, RawDocument
from aries.functional_pipeline.contracts import FunctionalAnalysisResult, stage
from aries.preprocessing import PreparedDocument
from aries.preprocessing.contracts import fingerprint

from .agents import AGENTS, Executor, SyntheticExecutor, parse, request
from .context import ContextOptions, construct, verify


def vacant(status: str = "SKIPPED", error: str | None = None) -> dict[str, Any]:
    return {"status": status, "error": error, "result": None, "attempt": None}


def preparation(document: PreparedDocument) -> Any:
    def apply(state: GraphState) -> dict[str, Any]:
        clock = perf_counter()
        if not document.matches_source(state["raw"]):
            raise ContractError("RAW_PREPARED_MISMATCH")
        result = FunctionalAnalysisResult.of(admission_context(state["reference"]), document)
        result.stages["preparation"] = stage(asdict(PreparedReference.of(document)))
        row = {**state["row"], "prepared": document.to_mapping(), "analysis": result.to_mapping()}
        return {
            "row": row,
            "trace": ["preparation"],
            "durations": {"preparation": perf_counter() - clock},
        }

    return apply


def execute(
    raw: RawDocument,
    reference: dict[str, Any],
    config: dict[str, Any],
    executor: Executor | None = None,
    retriever: Retriever | None = None,
    prepared: PreparedDocument | None = None,
) -> GraphState:
    options = ContextOptions(**config["context"])
    transport = (
        executor
        if executor is not None
        else SyntheticExecutor(config["failure"], config["failure_agent"])
    )
    search = retriever or Retriever()

    def contextual(state: GraphState) -> dict[str, Any]:
        clock = perf_counter()
        row = deepcopy(state["row"])
        row["experimental"] = {name: vacant() for name in (*AGENTS, "prioritization")}
        if state["failed"]:
            raise ContractError("PREPARATION_FAILED")
        try:
            document = PreparedDocument.from_mapping(row["prepared"])
            recovered = search.retrieve(document) if options.enabled else None
            value = construct(document, recovered, options)
            retrieval = {"status": "SUCCEEDED", "result": value, "error_code": None}
            errors = state["errors"]
            failed = False
        except Exception as error:
            retrieval = {"status": "FAILED", "result": None, "error_code": "CONTEXT_FAILED"}
            errors = {**state["errors"], "retrieval": type(error).__name__}
            failed = True
        return {
            "row": row,
            "retrieval": retrieval,
            "errors": errors,
            "failed": failed,
            "trace": [*state["trace"], "retrieval"],
            "durations": {**state["durations"], "retrieval": perf_counter() - clock},
        }

    def node(name: str) -> Any:
        def apply(state: GraphState) -> dict[str, Any]:
            clock = perf_counter()
            row = deepcopy(state["row"])
            result = vacant()
            errors = dict(state["errors"])
            attempt: dict[str, Any] | None = None
            failed = False
            if config["mode"] in {"LOCAL_MODEL", "HISTORICAL_REPLAY", "BLOCKED", "NOT_EXECUTED"}:
                result = vacant(
                    "NOT_EXECUTED" if config["mode"] == "NOT_EXECUTED" else "BLOCKED",
                    "NO_AUTHORIZED_EXECUTOR",
                )
                failed = True
            elif name == "prioritization":
                result = vacant("BLOCKED", "EXTRACTION_METHOD_NOT_SUPPORTED_BY_S34")
                failed = True
            else:
                prepared = PreparedDocument.from_mapping(row["prepared"])
                context = state["retrieval"]["result"]
                upstream = {
                    k: row["experimental"][k]["result"] for k in AGENTS[: AGENTS.index(name)]
                }
                try:
                    verify(context, prepared, options)
                    payload = request(name, prepared, context, upstream)
                    instant = datetime.now(timezone.utc)
                    attempt = {
                        "mode": "SIMULATED",
                        "request": payload,
                        "response": None,
                        "created_at": instant.isoformat(),
                        "model_observed": None,
                        "runtime_observed": None,
                        "tokens": None,
                        "context_references": [],
                    }
                    wire = transport.invoke(payload)
                    attempt["response"] = wire
                    parsed, refs = parse(
                        name, wire, prepared, context, upstream, instant, fingerprint(config)
                    )
                    attempt["context_references"] = refs
                    result = {
                        "status": "SUCCEEDED",
                        "error": None,
                        "result": parsed,
                        "attempt": attempt,
                    }
                except TimeoutError:
                    result = {**vacant("OPERATIONAL_ERROR", "EXECUTOR_TIMEOUT"), "attempt": attempt}
                    failed = True
                except Exception as error:
                    kind = (
                        "INVALID_RESPONSE"
                        if attempt is not None and attempt["response"] is not None
                        else "OPERATIONAL_ERROR"
                    )
                    result = {
                        **vacant(
                            kind,
                            "RESPONSE_REJECTED"
                            if kind == "INVALID_RESPONSE"
                            else "EXECUTOR_FAILED",
                        ),
                        "attempt": attempt,
                    }
                    errors[name] = type(error).__name__
                    failed = True
            row["experimental"][name] = result
            return {
                "row": row,
                "failed": failed,
                "errors": errors,
                "trace": [*state["trace"], name],
                "durations": {**state["durations"], name: perf_counter() - clock},
            }

        return apply

    def technical(state: GraphState) -> dict[str, Any]:
        validate(state, raw, reference, config)
        return {"trace": [*state["trace"], "technical_validation"]}

    overrides = {name: node(name) for name in (*AGENTS, "prioritization")}
    overrides.update(retrieval=contextual, technical_validation=technical)
    if prepared is not None:
        overrides["preparation"] = preparation(prepared)
    with tracing_context(enabled=False):
        value: GraphState = build(overrides=overrides).invoke(
            initial(raw, reference, "prospective", fingerprint(config)),
            config={"recursion_limit": 16},
        )
    return value


def validate(
    state: Mapping[str, Any], raw: RawDocument, reference: dict[str, Any], config: dict[str, Any]
) -> None:
    """Reparse persisted final content; never call an executor, graph or retriever."""
    row = state["row"]
    if row["selection_key"] != reference["selection_key"]:
        raise ContractError("ROW_IDENTITY_MISMATCH")
    if row["prepared"] is None:
        if state["trace"] not in (["preparation"], ["preparation", "technical_validation"]):
            raise ContractError("INVALID_PREPARATION_FAILURE")
        return
    prepared = PreparedDocument.from_mapping(row["prepared"])
    if not prepared.matches_source(raw):
        raise ContractError("RAW_PREPARED_MISMATCH")
    projection = FunctionalAnalysisResult.of(admission_context(reference), prepared)
    projection.stages["preparation"] = stage(asdict(PreparedReference.of(prepared)))
    if fingerprint(row["analysis"]) != fingerprint(projection.to_mapping()):
        raise ContractError("INVALID_PREPARATION_PROJECTION")
    options = ContextOptions(**config["context"])
    context = state["retrieval"]["result"]
    expected_trace = ["preparation", "retrieval"]
    failed = state["retrieval"]["status"] != "SUCCEEDED"
    if not failed:
        verify(context, prepared, options)
    elif state["retrieval"] != {"status": "FAILED", "result": None, "error_code": "CONTEXT_FAILED"}:
        raise ContractError("CONTEXT_STATE_MISMATCH")
    upstream: dict[str, Any] = {}
    if set(row["experimental"]) != {*AGENTS, "prioritization"}:
        raise ContractError("INVALID_EXPERIMENTAL_STEPS")
    for name in (*AGENTS, "prioritization"):
        step = row["experimental"][name]
        if set(step) != {"status", "error", "result", "attempt"}:
            raise ContractError("INVALID_STEP_FIELDS")
        if failed:
            if step != vacant():
                raise ContractError("DEPENDENT_STEP_EXECUTED")
            continue
        expected_trace.append(name)
        if step["status"] == "SUCCEEDED":
            if name == "prioritization" or step["error"] is not None:
                raise ContractError("UNSUPPORTED_PRIORITY_OR_STATE")
            attempt = step["attempt"]
            if (
                attempt["mode"] != "SIMULATED"
                or config["mode"] != "SIMULATED"
                or any(
                    attempt[k] is not None for k in ("tokens", "model_observed", "runtime_observed")
                )
            ):
                raise ContractError("FALSE_EXECUTION_PROVENANCE")
            if attempt["request"] != request(name, prepared, context, upstream):
                raise ContractError("REQUEST_CONTEXT_OR_UPSTREAM_MISMATCH")
            parsed, refs = parse(
                name,
                attempt["response"],
                prepared,
                context,
                upstream,
                datetime.fromisoformat(attempt["created_at"]),
                fingerprint(config),
            )
            if (
                fingerprint(parsed) != fingerprint(step["result"])
                or refs != attempt["context_references"]
            ):
                raise ContractError("RESULT_RESPONSE_MISMATCH")
            upstream[name] = parsed
        else:
            if (
                step["status"]
                not in {"BLOCKED", "NOT_EXECUTED", "INVALID_RESPONSE", "OPERATIONAL_ERROR"}
                or step["result"] is not None
            ):
                raise ContractError("INVALID_FAILURE_STATE")
            if name == "prioritization" and step != vacant(
                "BLOCKED", "EXTRACTION_METHOD_NOT_SUPPORTED_BY_S34"
            ):
                raise ContractError("INVALID_PRIORITY_BLOCK")
            if name != "prioritization":
                if config["mode"] != "SIMULATED":
                    expected = vacant(
                        "NOT_EXECUTED" if config["mode"] == "NOT_EXECUTED" else "BLOCKED",
                        "NO_AUTHORIZED_EXECUTOR",
                    )
                    if step != expected:
                        raise ContractError("INVALID_BLOCKED_MODE")
                else:
                    attempt = step["attempt"]
                    if (
                        not attempt
                        or attempt["request"] != request(name, prepared, context, upstream)
                        or attempt["mode"] != "SIMULATED"
                        or any(
                            attempt[k] is not None
                            for k in ("tokens", "model_observed", "runtime_observed")
                        )
                        or attempt["context_references"] != []
                    ):
                        raise ContractError("INVALID_FAILURE_PROVENANCE")
                    if step["status"] == "INVALID_RESPONSE":
                        if step["error"] != "RESPONSE_REJECTED" or attempt["response"] is None:
                            raise ContractError("INVALID_REJECTION")
                        try:
                            parse(
                                name,
                                attempt["response"],
                                prepared,
                                context,
                                upstream,
                                datetime.fromisoformat(attempt["created_at"]),
                                fingerprint(config),
                            )
                        except (ContractError, ValueError, TypeError, KeyError):
                            pass  # Reopening proves the stored response is invalid.
                        else:
                            raise ContractError("VALID_RESPONSE_MARKED_INVALID")
                    elif (
                        step["status"] != "OPERATIONAL_ERROR"
                        or step["error"] not in {"EXECUTOR_TIMEOUT", "EXECUTOR_FAILED"}
                        or attempt["response"] is not None
                    ):
                        raise ContractError("INVALID_OPERATIONAL_FAILURE")
            failed = True
    observed = state["trace"]
    if observed not in (expected_trace, [*expected_trace, "technical_validation"]):
        raise ContractError("GRAPH_TRACE_MISMATCH")
