"""S43 message/parser consumers composed into the existing S42 graph only."""

import json
import re
from copy import deepcopy
from dataclasses import asdict
from datetime import datetime, timezone
from time import perf_counter
from typing import Any, Protocol

from langsmith import tracing_context
from s42_m.graph import GraphState, build, initial
from s43_m.agents import AGENTS, SyntheticExecutor, parse, request
from s43_m.context import ContextOptions
from s43_m.graph import preparation, vacant
from s47.normalization import normalize
from s47.normalization import validate as validate_normalization
from s47.priority import route
from s47.workflow import reference

from aries.classification.contracts import ClassificationResult, Decision, Label
from aries.contracts import ContractError
from aries.extraction.contracts import ExtractionResult
from aries.functional_pipeline.contracts import stage
from aries.preprocessing import PreparedDocument
from aries.preprocessing.contracts import fingerprint
from aries.summarization.contracts import SummaryResult

from .governance import validate as validate_grant
from .governance import verify_snapshot
from .retrieval import SemanticRetriever, context, verify_index


class RetrievalStrategy(Protocol):
    """Opt-in prospective retrieval and pure context proof; legacy remains default."""

    def retrieve(self, document: PreparedDocument) -> dict[str, Any]: ...

    def context(
        self,
        retrieved: dict[str, Any] | None,
        index: dict[str, Any],
        document: PreparedDocument,
        options: ContextOptions,
    ) -> dict[str, Any]: ...


def access_effect(chunks: list[dict[str, Any]]) -> dict[str, Any]:
    """Observable engineering projection of actual text access, not a task label."""
    accessed = [
        {
            "id": c["id"],
            "sha256": c["sha256"],
            "text_sha256": fingerprint(c["text"]),
            "characters": len(c["text"]),
            "qualifier_tokens": re.findall(
                r"\b(?:no|not|may|possible|suspected)\b", c["text"].casefold()
            ),
        }
        for c in chunks
    ]
    return {
        "accessed": accessed,
        "effect_sha256": fingerprint(accessed),
        "characters_processed": sum(c["characters"] for c in accessed),
        "interpretation": "DETERMINISTIC_TEXT_SCAN_NOT_LLM_UNDERSTANDING",
    }


class InstrumentedConsumer:
    """Only S43 synthetic transport. Real model execution belongs to S49."""

    def __init__(self, failure: str | None = None, failure_agent: str = "classification") -> None:
        self.executor = SyntheticExecutor(failure, failure_agent)

    def invoke(self, payload: dict[str, Any]) -> tuple[str, dict[str, Any]]:
        envelope = json.loads(payload["messages"][1]["content"])
        observed = access_effect(envelope["retrieved_context"]["chunks"])
        response = self.executor.invoke(payload)
        return response, observed


def config(
    *,
    enabled: bool = True,
    normalization: bool = True,
    failure: str | None = None,
    failure_agent: str = "classification",
    max_chunks: int = 3,
    max_characters: int = 1200,
) -> dict[str, Any]:
    value = {
        "mode": "SIMULATED",
        "context": asdict(ContextOptions(enabled, max_chunks, max_characters)),
        "normalization": normalization,
        "failure": failure,
        "failure_agent": failure_agent,
    }
    validate_config(value)
    return value


def validate_config(value: dict[str, Any]) -> None:
    if (
        set(value) != {"mode", "context", "normalization", "failure", "failure_agent"}
        or value["mode"] != "SIMULATED"
        or type(value["normalization"]) is not bool
        or value["failure"] not in {None, "invalid", "timeout", "retrieval"}
        or value["failure_agent"] not in AGENTS
    ):
        raise ContractError("OFFLINE_CONFIGURATION_REQUIRED")
    ContextOptions(**value["context"])


def classification_route(value: dict[str, Any]) -> str:
    c = ClassificationResult.from_mapping(value)
    return (
        "STOP_ABSTAINED"
        if c.decision == Decision.ABSTAINED
        else "FORWARD_RELEVANT"
        if c.label == Label.RELEVANT
        else "STOP_IRRELEVANT"
    )


def execute(
    snapshot: dict[str, Any],
    index: dict[str, Any],
    search: SemanticRetriever,
    settings: dict[str, Any],
    execution_id: str,
    *,
    ports: Any = None,
    strategy: RetrievalStrategy | None = None,
) -> GraphState:
    (ports.validate_config if ports is not None else validate_config)(settings)
    make_request = ports.request if ports is not None else request
    parse_response = ports.parse if ports is not None else parse
    raw = validate_grant(snapshot["grant"])
    doc = verify_snapshot(snapshot)
    options = ContextOptions(**settings["context"])
    consumer = ports or InstrumentedConsumer(settings["failure"], settings["failure_agent"])
    ref = reference(snapshot["grant"]["admission"])
    state = initial(raw, ref, execution_id, fingerprint(settings))
    state["row"]["experimental"] = {n: vacant() for n in AGENTS}
    state["row"]["route"] = "STOP_FAILURE"
    state["row"]["priority"] = None

    def retrieval(current: GraphState) -> dict[str, Any]:
        clock = perf_counter()
        try:
            verify_snapshot(snapshot)
            verify_index(index)
            if settings["failure"] == "retrieval":
                raise ContractError("CONTROLLED_RETRIEVAL_FAILURE")
            retrieved = (strategy or search).retrieve(doc) if options.enabled else None
            value = (strategy.context if strategy is not None else context)(
                retrieved, index, doc, options
            )
            recovered = stage({"retrieved": retrieved, "included": value})
            failed, errors = False, current["errors"]
        except Exception as error:
            recovered = stage(None, "CONTEXT_FAILED")
            failed, errors = True, {**current["errors"], "retrieval": type(error).__name__}
        return {
            "retrieval": recovered,
            "failed": failed,
            "errors": errors,
            "trace": [*current["trace"], "retrieval"],
            "durations": {**current["durations"], "retrieval": perf_counter() - clock},
        }

    def node(name: str) -> Any:
        def apply(current: GraphState) -> dict[str, Any]:
            clock = perf_counter()
            row, errors = deepcopy(current["row"]), dict(current["errors"])
            attempt: dict[str, Any] | None = None
            failed = False
            try:
                verify_snapshot(snapshot)
                verify_index(index)
                included = current["retrieval"]["result"]["included"]
                upstream = {
                    n: row["experimental"][n]["result"] for n in AGENTS[: AGENTS.index(name)]
                }
                payload = make_request(name, doc, included, upstream)
                instant = datetime.now(timezone.utc)
                attempt = {
                    "request": payload,
                    "created_at": instant.isoformat(),
                    "response": None,
                    "access": None,
                    "cited": [],
                }
                wire, access = consumer.invoke(payload)
                attempt.update(response=wire, access=access)
                parsed, refs = parse_response(
                    name, wire, doc, included, upstream, instant, fingerprint(settings)
                )
                attempt["cited"] = refs
                row["experimental"][name] = {
                    "status": "SUCCEEDED",
                    "error": None,
                    "result": parsed,
                    "attempt": attempt,
                }
                if name == "classification":
                    row["route"] = classification_route(parsed)
                    failed = row["route"] != "FORWARD_RELEVANT"
            except Exception as error:
                invalid = attempt is not None and attempt["response"] is not None
                row["experimental"][name] = {
                    **vacant(
                        "INVALID_RESPONSE" if invalid else "OPERATIONAL_ERROR",
                        "RESPONSE_REJECTED" if invalid else "EXECUTOR_FAILED",
                    ),
                    "attempt": attempt,
                }
                row["route"] = "STOP_FAILURE"
                errors[name], failed = type(error).__name__, True
            return {
                "row": row,
                "failed": failed,
                "errors": errors,
                "trace": [*current["trace"], name],
                "durations": {**current["durations"], name: perf_counter() - clock},
            }

        return apply

    def normalized(current: GraphState) -> dict[str, Any]:
        steps = current["row"]["experimental"]
        try:
            value = stage(
                normalize(
                    doc,
                    ClassificationResult.from_mapping(steps["classification"]["result"]),
                    ExtractionResult.from_mapping(steps["extraction"]["result"]),
                )
            )
        except Exception:
            value = stage(None, "NORMALIZATION_FAILED_OR_INVALID")
        return {"normalization": value, "trace": [*current["trace"], "normalization"]}

    def priority(current: GraphState) -> dict[str, Any]:
        row = deepcopy(current["row"])
        steps = row["experimental"]
        row["priority"] = route(
            doc,
            ClassificationResult.from_mapping(steps["classification"]["result"]),
            ExtractionResult.from_mapping(steps["extraction"]["result"]),
            SummaryResult.from_mapping(steps["summarization"]["result"]),
        )
        return {"row": row, "trace": [*current["trace"], "prioritization"]}

    def technical(current: GraphState) -> dict[str, Any]:
        row = deepcopy(current["row"])
        stopped = row["route"] in {"STOP_ABSTAINED", "STOP_IRRELEVANT"}
        if stopped:
            row["priority"] = route(
                doc,
                ClassificationResult.from_mapping(row["experimental"]["classification"]["result"]),
                None,
                None,
            )
        result = {**current, "row": row, "failed": False if stopped else current["failed"]}
        validate_state(
            result, snapshot, index, settings, execution_id, ports=ports, strategy=strategy
        )
        return {
            "row": row,
            "failed": result["failed"],
            "trace": [*current["trace"], "technical_validation"],
        }

    overrides = {name: node(name) for name in AGENTS}
    overrides.update(
        preparation=preparation(doc),
        retrieval=retrieval,
        prioritization=priority,
        technical_validation=technical,
    )
    with tracing_context(enabled=False):
        value: GraphState = build(
            overrides=overrides, after_extraction=normalized if settings["normalization"] else None
        ).invoke(state, config={"recursion_limit": 16})
    return value


def validate_state(
    state: dict[str, Any],
    snapshot: dict[str, Any],
    index: dict[str, Any],
    settings: dict[str, Any],
    execution_id: str,
    *,
    ports: Any = None,
    strategy: RetrievalStrategy | None = None,
) -> None:
    """Pure persisted-contract replay; no preparation, embedding, FAISS or consumer."""
    (ports.validate_config if ports is not None else validate_config)(settings)
    make_request = ports.request if ports is not None else request
    parse_response = ports.parse if ports is not None else parse
    doc = verify_snapshot(snapshot, active=False)
    row = state["row"]
    ref = reference(snapshot["grant"]["admission"], require_active=False)
    if (
        state["execution_id"] != execution_id
        or state["configuration_sha256"] != fingerprint(settings)
        or state["reference"] != ref
        or row["selection_key"] != ref["selection_key"]
        or fingerprint(row["prepared"]) != fingerprint(snapshot["prepared"])
    ):
        raise ContractError("STATE_LINEAGE_MISMATCH")
    # Reuse the historical preparation-only projection, without executing preparation.
    from s37_p.workflow import context as admission_context

    from aries.classification.contracts import PreparedReference
    from aries.functional_pipeline.contracts import FunctionalAnalysisResult

    projection = FunctionalAnalysisResult.of(admission_context(ref), doc)
    projection.stages["preparation"] = stage(asdict(PreparedReference.of(doc)))
    if row["analysis"] != projection.to_mapping() or set(row["experimental"]) != set(AGENTS):
        raise ContractError("PREPARATION_PROJECTION_MISMATCH")
    trace = ["preparation", "retrieval"]
    failed = state["retrieval"]["status"] != "SUCCEEDED"
    selected: dict[str, Any] = {}
    if failed:
        if state["retrieval"] != stage(None, "CONTEXT_FAILED"):
            raise ContractError("INVALID_RETRIEVAL_FAILURE")
    else:
        recovered = state["retrieval"]["result"]
        selected = (strategy.context if strategy is not None else context)(
            recovered["retrieved"], index, doc, ContextOptions(**settings["context"])
        )
        if state["retrieval"] != stage({"retrieved": recovered["retrieved"], "included": selected}):
            raise ContractError("CONTEXT_PROOF_MISMATCH")
    upstream: dict[str, Any] = {}
    stopped = False
    expected_route = "STOP_FAILURE"
    for name in AGENTS:
        step = row["experimental"][name]
        if failed or stopped:
            if step != vacant():
                raise ContractError("DEPENDENT_EXECUTED")
            continue
        trace.append(name)
        attempt = step["attempt"]
        if not attempt or attempt["request"] != make_request(name, doc, selected, upstream):
            raise ContractError("REQUEST_MISMATCH")
        if set(attempt) != {"request", "created_at", "response", "access", "cited"}:
            raise ContractError("ATTEMPT_FIELDS")
        parsed = None
        refs: list[Any] = []
        if attempt["response"] is not None:
            if ports is not None:
                ports.verify_access(attempt["access"], attempt["request"], attempt["response"])
            elif attempt["access"] != access_effect(selected["chunks"]):
                raise ContractError("CONSUMPTION_PROOF_MISMATCH")
            try:
                parsed, refs = parse_response(
                    name,
                    attempt["response"],
                    doc,
                    selected,
                    upstream,
                    datetime.fromisoformat(attempt["created_at"]),
                    fingerprint(settings),
                )
            except (ContractError, ValueError, TypeError, KeyError):
                if step != {**vacant("INVALID_RESPONSE", "RESPONSE_REJECTED"), "attempt": attempt}:
                    raise ContractError("INVALID_REJECTION_STATE") from None
        elif attempt["access"] is not None or step != {
            **vacant("OPERATIONAL_ERROR", "EXECUTOR_FAILED"),
            "attempt": attempt,
        }:
            raise ContractError("INVALID_OPERATIONAL_FAILURE")
        if parsed is not None:
            if (
                fingerprint(step)
                != fingerprint(
                    {"status": "SUCCEEDED", "error": None, "result": parsed, "attempt": attempt}
                )
                or attempt["cited"] != refs
            ):
                raise ContractError("PARSED_RESULT_MISMATCH")
            upstream[name] = parsed
            if name == "classification":
                expected_route = classification_route(parsed)
                stopped = expected_route != "FORWARD_RELEVANT"
            if name == "extraction" and settings["normalization"]:
                trace.append("normalization")
                normalized = state["normalization"]
                if normalized != stage(None, "NORMALIZATION_FAILED_OR_INVALID"):
                    if normalized["status"] != "SUCCEEDED" or normalized["error_code"] is not None:
                        raise ContractError("INVALID_NORMALIZATION_STATE")
                    validate_normalization(
                        normalized["result"], ExtractionResult.from_mapping(parsed)
                    )
        else:
            if attempt["cited"]:
                raise ContractError("INVALID_FAILURE_CITATIONS")
            failed, expected_route = True, "STOP_FAILURE"
    priority_value = None
    if not failed:
        if not stopped:
            trace.append("prioritization")
        priority_value = route(
            doc,
            ClassificationResult.from_mapping(upstream["classification"]),
            ExtractionResult.from_mapping(upstream["extraction"])
            if "extraction" in upstream
            else None,
            SummaryResult.from_mapping(upstream["summarization"])
            if "summarization" in upstream
            else None,
        )
    if (
        row["route"] != expected_route
        or fingerprint(row["priority"]) != fingerprint(priority_value)
        or state["failed"] is not failed
        or state["trace"] not in (trace, [*trace, "technical_validation"])
    ):
        raise ContractError("GRAPH_ROUTE_OR_PRIORITY_MISMATCH")
    if "normalization" not in trace and "normalization" in state:
        raise ContractError("UNEXPECTED_NORMALIZATION")
    if any(type(t) not in (float, int) or not 0 <= t < 86400 for t in state["durations"].values()):
        raise ContractError("INVALID_DURATION")
