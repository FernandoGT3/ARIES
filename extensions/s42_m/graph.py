"""Explicit graph of existing domain components; technical validation is not A07."""

from collections.abc import Callable, Mapping
from copy import deepcopy
from dataclasses import asdict
from time import perf_counter
from typing import Any, NotRequired, TypedDict

from langchain_core.runnables import RunnableLambda
from langgraph.graph import END, START, StateGraph
from langsmith import tracing_context
from s37_p.workflow import context, failed_preparation, validate_row

from aries.classification import RuleBaselineClassifier
from aries.classification.contracts import ClassificationResult, PreparedReference
from aries.contracts import ContractError, RawDocument
from aries.extraction.contracts import ExtractionResult
from aries.extraction.rules import RuleExtractor
from aries.functional_pipeline.contracts import FunctionalAnalysisResult, stage
from aries.preprocessing import PreparedDocument, Preprocessor
from aries.prioritization.baseline import ConservativePrioritizer
from aries.summarization.baseline import ExtractiveBaseline
from aries.summarization.contracts import SummaryResult

from .retrieval import Retriever, validate

ORDER = (
    "preparation",
    "retrieval",
    "classification",
    "extraction",
    "summarization",
    "prioritization",
)


class GraphState(TypedDict):
    normalization: NotRequired[dict[str, Any]]
    raw: RawDocument
    reference: dict[str, Any]
    execution_id: str
    configuration_sha256: str
    row: dict[str, Any]
    retrieval: dict[str, Any]
    trace: list[str]
    durations: dict[str, float]
    errors: dict[str, str]
    failed: bool


def initial(
    raw: RawDocument, reference: dict[str, Any], execution_id: str, config: str
) -> GraphState:
    return {
        "raw": raw,
        "reference": reference,
        "execution_id": execution_id,
        "configuration_sha256": config,
        "row": {
            "selection_key": reference["selection_key"],
            "prepared": None,
            "analysis": failed_preparation(reference),
        },
        "retrieval": stage(None),
        "trace": [],
        "durations": {},
        "errors": {},
        "failed": False,
    }


def build(
    retriever: Retriever | None = None,
    *,
    overrides: Mapping[str, Callable[[GraphState], dict[str, Any]]] | None = None,
    after_extraction: Callable[[GraphState], dict[str, Any]] | None = None,
) -> Any:
    """S43 injects nodes into this topology; the default S42 behavior is unchanged."""
    overrides = dict(overrides or {})
    if set(overrides) - {*ORDER, "technical_validation"}:
        raise ContractError("UNKNOWN_GRAPH_NODE")
    retrieval = retriever or Retriever()

    def node(name: str) -> Any:
        def apply(state: GraphState) -> dict[str, Any]:
            row = deepcopy(state["row"])
            recovered = deepcopy(state["retrieval"])
            errors = dict(state["errors"])
            clock = perf_counter()
            failed = False
            try:
                if name == "preparation":
                    prepared = Preprocessor().prepare(state["raw"])
                    if not prepared.matches_source(state["raw"]):
                        raise ContractError("PREPARED_LINEAGE_MISMATCH")
                    result = FunctionalAnalysisResult.of(context(state["reference"]), prepared)
                    result.stages[name] = stage(asdict(PreparedReference.of(prepared)))
                    row.update(prepared=prepared.to_mapping(), analysis=result.to_mapping())
                else:
                    prepared = PreparedDocument.from_mapping(row["prepared"])
                    steps = row["analysis"]["stages"]
                    if name == "retrieval":
                        value = retrieval.retrieve(prepared)
                        validate(value, prepared)
                        recovered = stage(value)
                    elif name == "classification":
                        c = RuleBaselineClassifier().classify(prepared)
                        c.validate(prepared)
                        steps[name] = stage(c.to_mapping())
                    else:
                        c = ClassificationResult.from_mapping(steps["classification"]["result"])
                        if name == "extraction":
                            e = RuleExtractor().extract(prepared, c)
                            e.validate(prepared, c)
                            steps[name] = stage(e.to_mapping())
                        else:
                            e = ExtractionResult.from_mapping(steps["extraction"]["result"])
                            if name == "summarization":
                                s = ExtractiveBaseline().summarize(prepared, c, e, authorized=True)
                                s.validate(prepared, c, e, authorized=True)
                                steps[name] = stage(s.to_mapping())
                            else:
                                s = SummaryResult.from_mapping(steps["summarization"]["result"])
                                p = ConservativePrioritizer().assess(
                                    prepared, c, e, s, authorized=True
                                )
                                p.validate(prepared, c, e, s, authorized=True)
                                steps[name] = stage(p.to_mapping())
            except Exception as error:
                # Persist only the exception class; never content, credentials or a false label.
                errors[name] = type(error).__name__
                if name == "retrieval":
                    recovered = stage(None, "RETRIEVAL_FAILED_OR_INVALID")
                else:
                    row["analysis"]["stages"][name] = stage(
                        None, name.upper() + "_FAILED_OR_INVALID"
                    )
                    failed = True
            return {
                "row": row,
                "retrieval": recovered,
                "errors": errors,
                "failed": failed,
                "trace": [*state["trace"], name],
                "durations": {**state["durations"], name: perf_counter() - clock},
            }

        return apply

    def technical(state: GraphState) -> dict[str, Any]:
        validate_row(state["row"], state["reference"], state["raw"])
        if state["retrieval"]["status"] == "SUCCEEDED":
            validate(
                state["retrieval"]["result"],
                PreparedDocument.from_mapping(state["row"]["prepared"]),
            )
        return {"trace": [*state["trace"], "technical_validation"]}

    order = list(ORDER)
    if after_extraction is not None:
        order.insert(order.index("extraction") + 1, "normalization")
        overrides["normalization"] = after_extraction
    graph = StateGraph(GraphState)
    for name in order:
        graph.add_node(name, overrides.get(name, node(name)))
    graph.add_node(
        "technical_validation", RunnableLambda(overrides.get("technical_validation", technical))
    )
    graph.add_edge(START, ORDER[0])
    for index, name in enumerate(order):
        following = order[index + 1] if index + 1 < len(order) else "technical_validation"
        graph.add_conditional_edges(
            name,
            lambda state: "failed" if state["failed"] else "next",
            {"failed": "technical_validation", "next": following},
        )
    graph.add_edge("technical_validation", END)
    return graph.compile()


def execute(state: GraphState, retriever: Retriever | None = None) -> GraphState:
    # Explicitly suppress tracing even if the invoking shell has LangSmith enabled.
    with tracing_context(enabled=False):
        result: GraphState = build(retriever).invoke(state, config={"recursion_limit": 16})
    return result
