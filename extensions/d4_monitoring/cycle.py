"""Grafo LangGraph de ciclos da D4 (contrato ``d4-monitoring-cycle-v1``).

Grafo de controle: start_cycle → acquire → admit → analyze → persist → (wait →
start_cycle | finalize). ``analyze`` invoca, por documento admitido, o grafo analítico
S42-M compilado (A04 → retrieval → A05 → A06 → A08 → A09 → technical_validation) sem
alterá-lo. A repetição é limitada pela aresta condicional; o gatilho é um comando local.
Deduplicação entre execuções: repositório ARIE/1 (documentos) + livro de análises.
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from time import sleep as real_sleep
from typing import Any, TypedDict
from uuid import uuid4

from langgraph.graph import END, START, StateGraph
from langsmith import tracing_context
from s37_p.workflow import validate_row
from s39_p.storage import create, hashes, private, save, unseal
from s42_m.graph import build as build_analysis
from s42_m.graph import initial
from s42_m.workflow import configuration as analysis_configuration

from aries.collection import CollectionError
from aries.collection.rss import FeedRequest, RSSCollector, RSSSource
from aries.collection.rss_http import RSSHttpClient, RSSHttpConfig
from aries.contracts import ContractError
from aries.extraction.workflow import file_hash
from aries.ingestion import ingest
from aries.persistence.sqlite import SQLiteDocumentRepository
from aries.preprocessing.contracts import fingerprint

from . import CONFIG_SCHEMA, RUN_SCHEMA, SCHEMA, VERSION
from .ledger import AnalysisLedger
from .replay import ReplayClient

MODES = ("REPLAY", "LIVE_COLLECT")
MAX_CYCLES = 10
MAX_INTERVAL = 3600
MAX_RECORDS = 50
CYCLE_FILES = ("started.json", "results.json")
INGESTED = {"created": "NEW", "version_created": "NEW_VERSION", "unchanged": "PENDING"}


# -- configuração ---------------------------------------------------------------


@dataclass(frozen=True)
class Source:
    source_id: str
    source_name: str
    feed_url: str
    replay: Path | None
    replay_sha256: str | None


def load_config(value: Mapping[str, Any]) -> dict[str, Any]:
    """Valida e normaliza a configuração; campos desconhecidos são recusados."""
    allowed = {
        "schema",
        "mode",
        "sources",
        "rights",
        "max_cycles",
        "interval_seconds",
        "max_records",
    }
    if not isinstance(value, Mapping) or set(value) != allowed:
        raise ContractError("D4_CONFIG_FIELDS")
    if value["schema"] != CONFIG_SCHEMA or value["mode"] not in MODES:
        raise ContractError("D4_CONFIG_SCHEMA")
    for name, upper in (
        ("max_cycles", MAX_CYCLES),
        ("interval_seconds", MAX_INTERVAL),
        ("max_records", MAX_RECORDS),
    ):
        number = value[name]
        lower = 0 if name == "interval_seconds" else 1
        if type(number) is not int or not lower <= number <= upper:
            raise ContractError("D4_CONFIG_LIMIT")
    rights = value["rights"]
    if (
        not isinstance(rights, Mapping)
        or set(rights) != {"reference", "approved_sources"}
        or not isinstance(rights["reference"], str)
        or not rights["reference"].strip()
        or not isinstance(rights["approved_sources"], list)
    ):
        raise ContractError("D4_CONFIG_RIGHTS")
    sources = value["sources"]
    if not isinstance(sources, list) or not 1 <= len(sources) <= 5:
        raise ContractError("D4_CONFIG_SOURCES")
    seen = set()
    for item in sources:
        if not isinstance(item, Mapping) or set(item) != {
            "source_id",
            "source_name",
            "feed_url",
            "replay",
            "replay_sha256",
        }:
            raise ContractError("D4_CONFIG_SOURCE_FIELDS")
        RSSSource(item["source_id"], item["feed_url"], item["source_name"])
        if item["source_id"] in seen:
            raise ContractError("D4_CONFIG_DUPLICATE_SOURCE")
        seen.add(item["source_id"])
        if value["mode"] == "REPLAY" and (
            not isinstance(item["replay"], str) or not isinstance(item["replay_sha256"], str)
        ):
            raise ContractError("D4_CONFIG_REPLAY_REQUIRED")
    return {key: value[key] for key in sorted(allowed)}


def sources(config: Mapping[str, Any]) -> list[Source]:
    return [
        Source(
            s["source_id"],
            s["source_name"],
            s["feed_url"],
            Path(s["replay"]) if s["replay"] is not None else None,
            s["replay_sha256"],
        )
        for s in config["sources"]
    ]


def implementation() -> dict[str, str]:
    """Software que define o ciclo; o S42-M entra pela própria ``configuration()``."""
    root = Path(__file__).resolve().parents[2]
    paths = [
        *Path(__file__).parent.glob("*.py"),
        root / "src/aries/collection/rss.py",
        root / "src/aries/collection/rss_http.py",
        root / "src/aries/ingestion.py",
        root / "src/aries/persistence/sqlite.py",
    ]
    return {str(p.relative_to(root)): file_hash(p) for p in sorted(paths)}


def topology(compiled: Any) -> dict[str, Any]:
    graph = compiled.get_graph()
    return {
        "nodes": sorted(graph.nodes),
        "edges": sorted([edge.source, edge.target] for edge in graph.edges),
    }


# -- estado do grafo de ciclos ----------------------------------------------------


class CycleState(TypedDict):
    run_id: str
    index: int
    max_cycles: int
    cycle_id: str
    trace: list[str]
    run_trace: list[str]
    sources: list[dict[str, Any]]
    observed: list[dict[str, Any]]
    admission: list[dict[str, Any]]
    processed: list[dict[str, Any]]
    cycles: list[dict[str, Any]]


@dataclass
class Context:
    config: dict[str, Any]
    output: Path
    repository: SQLiteDocumentRepository
    ledger: AnalysisLedger
    analysis_configuration_sha256: str
    clock: Callable[[], datetime]
    sleep: Callable[[float], None]
    analysis_overrides: Mapping[str, Callable[..., dict[str, Any]]]
    before_document: Callable[[dict[str, Any]], None] | None
    live_client: Callable[[Source], Any] | None


def _client(ctx: Context, source: Source) -> Any:
    if ctx.config["mode"] == "REPLAY":
        assert source.replay is not None and source.replay_sha256 is not None
        return ReplayClient(source.feed_url, source.replay, source.replay_sha256)
    if ctx.live_client is not None:
        return ctx.live_client(source)
    return RSSHttpClient(RSSHttpConfig())


def _reference(config: Mapping[str, Any], entry: dict[str, Any], name: str) -> dict[str, Any]:
    return {
        "selection_key": fingerprint(
            ["d4", entry["source_id"], entry["document_id"], entry["document_version"]]
        ),
        "source": {"source_id": entry["source_id"], "source_name": name},
        "admission_file": config["rights"]["reference"],
        "document_id": entry["document_id"],
        "document_version": entry["document_version"],
    }


def build_cycle_graph(ctx: Context) -> Any:
    analysis = build_analysis(overrides=dict(ctx.analysis_overrides))
    names = {s.source_id: s.source_name for s in sources(ctx.config)}

    def step(state: CycleState, name: str) -> dict[str, Any]:
        return {"trace": [*state["trace"], name], "run_trace": [*state["run_trace"], name]}

    def start_cycle(state: CycleState) -> dict[str, Any]:
        index = state["index"] + 1
        cycle_id = f"cycle-{index:03d}"
        directory = create(ctx.output / cycle_id)
        save(
            directory / "started.json",
            {
                "schema": SCHEMA,
                "run_id": state["run_id"],
                "cycle_id": cycle_id,
                "index": index,
                "started_at": ctx.clock().isoformat(),
            },
        )
        return {
            "index": index,
            "cycle_id": cycle_id,
            "trace": ["start_cycle"],
            "run_trace": [*state["run_trace"], "start_cycle"],
            "sources": [],
            "observed": [],
            "admission": [],
            "processed": [],
        }

    def acquire(state: CycleState) -> dict[str, Any]:
        approved = set(ctx.config["rights"]["approved_sources"])
        source_rows, observed = [], []
        request = FeedRequest(max_records=ctx.config["max_records"])
        for source in sources(ctx.config):
            collector = RSSCollector(
                RSSSource(source.source_id, source.feed_url, source.source_name),
                _client(ctx, source),
                now=ctx.clock,
            )
            row: dict[str, Any] = {
                "source_id": source.source_id,
                "mode": ctx.config["mode"],
                "replay_sha256": source.replay_sha256,
                "rights": "APPROVED" if source.source_id in approved else "NOT_APPROVED",
            }
            if source.source_id not in approved:
                # Sem direitos: só identidade de referência; nada é gravado nem analisado.
                try:
                    for document in collector.collect(request):
                        observed.append(
                            {
                                "source_id": source.source_id,
                                "external_id": document.external_id,
                                "document_id": None,
                                "document_version": None,
                                "content_sha256": document.content_sha256,
                                "ingestion_outcome": "REFERENCE_ONLY",
                            }
                        )
                    row["status"], row["error_code"] = "SUCCEEDED", None
                except (CollectionError, ContractError) as error:
                    row["status"] = "FAILED"
                    row["error_code"] = getattr(error, "code", "INVALID_DOCUMENT")
                source_rows.append(row)
                continue
            result = ingest(
                collector,
                request,
                ctx.repository,
                execution_id=f"{state['run_id']}:{state['cycle_id']}:{source.source_id}",
                now=ctx.clock,
            )
            execution = result.to_mapping()
            row.update(
                status="SUCCEEDED" if execution["error_code"] is None else "FAILED",
                error_code=execution["error_code"],
                retryable=execution["status"] == "failed_retryable",
                processed=execution["processed_count"],
                created=execution["created_count"],
                duplicates=execution["duplicate_count"],
                updated=result.updated_count,
            )
            source_rows.append(row)
            for receipt in result.documents:
                observed.append(
                    {
                        "source_id": source.source_id,
                        "external_id": receipt.external_id,
                        "document_id": receipt.document_id,
                        "document_version": receipt.document_version,
                        "content_sha256": receipt.content_sha256,
                        "ingestion_outcome": receipt.outcome.value,
                    }
                )
        return {**step(state, "acquire"), "sources": source_rows, "observed": observed}

    def admit(state: CycleState) -> dict[str, Any]:
        admission, seen = [], set()
        for source in state["sources"]:
            if source["status"] == "FAILED":
                admission.append(
                    {
                        "source_id": source["source_id"],
                        "document_id": None,
                        "document_version": None,
                        "decision": "ACQUISITION_FAILED",
                        "reason": source["error_code"],
                    }
                )
        for entry in state["observed"]:
            base = {
                "source_id": entry["source_id"],
                "document_id": entry["document_id"],
                "document_version": entry["document_version"],
            }
            if entry["ingestion_outcome"] == "REFERENCE_ONLY":
                admission.append({**base, "decision": "REJECTED_RIGHTS", "reason": "NOT_APPROVED"})
                continue
            key = (entry["document_id"], entry["document_version"])
            if key in seen or ctx.ledger.contains(*key, ctx.analysis_configuration_sha256):
                admission.append({**base, "decision": "DUPLICATE_ALREADY_ANALYZED", "reason": None})
                continue
            seen.add(key)
            decision = INGESTED.get(entry["ingestion_outcome"])
            if decision is None:
                raise ContractError("D4_UNKNOWN_INGESTION_OUTCOME")
            # PENDING: já ingerido, ainda sem análise (por exemplo, após interrupção).
            admission.append({**base, "decision": decision, "reason": None})
        return {**step(state, "admit"), "admission": admission}

    def analyze(state: CycleState) -> dict[str, Any]:
        processed = []
        for entry in state["admission"]:
            if entry["decision"] not in {"NEW", "NEW_VERSION", "PENDING"}:
                continue
            raw = ctx.repository.get(entry["document_id"], entry["document_version"])
            if raw is None:
                raise ContractError("D4_DOCUMENT_MISSING")
            reference = _reference(ctx.config, entry, names[entry["source_id"]])
            if ctx.before_document is not None:
                ctx.before_document(entry)
            with tracing_context(enabled=False):
                result = analysis.invoke(
                    initial(
                        raw,
                        reference,
                        f"{state['run_id']}:{state['cycle_id']}",
                        ctx.analysis_configuration_sha256,
                    ),
                    config={"recursion_limit": 16},
                )
            validate_row(result["row"], reference, raw)
            processed.append(
                {
                    "selection_key": reference["selection_key"],
                    "source_id": entry["source_id"],
                    "document_id": entry["document_id"],
                    "document_version": entry["document_version"],
                    "decision": entry["decision"],
                    "row": result["row"],
                    "row_sha256": fingerprint(result["row"]),
                    "retrieval": result["retrieval"],
                    "trace": result["trace"],
                    "errors": result["errors"],
                    "failed": result["failed"],
                }
            )
        return {**step(state, "analyze"), "processed": processed}

    def persist(state: CycleState) -> dict[str, Any]:
        trace = [*state["trace"], "persist"]
        results = cycle_results(state, trace)
        directory = ctx.output / state["cycle_id"]
        save(directory / "results.json", results)
        # Ordem deliberada: resultados e recibo selam o ciclo antes do livro. Uma queda
        # entre o recibo e o livro deixa o ciclo selado sem confirmação no livro; a
        # execução seguinte reanalisa esses documentos (ao menos uma vez), mas nenhuma
        # análise fica confirmada sem ciclo selado. Não há garantia de exatamente uma vez.
        save(
            directory / "receipt.json",
            {"schema": SCHEMA, "complete": True, "files": hashes(directory, CYCLE_FILES)},
        )
        ctx.ledger.record(
            [
                {
                    "document_id": item["document_id"],
                    "document_version": item["document_version"],
                    "configuration_sha256": ctx.analysis_configuration_sha256,
                    "run_id": state["run_id"],
                    "cycle_id": state["cycle_id"],
                    "selection_key": item["selection_key"],
                    "row_sha256": item["row_sha256"],
                    "outcome": "STAGE_FAILED" if item["failed"] else "ANALYZED",
                    "recorded_at": ctx.clock().isoformat(),
                }
                for item in state["processed"]
            ]
        )
        summary = {
            "cycle_id": state["cycle_id"],
            "status": results["status"],
            "counts": results["counts"],
        }
        return {
            "trace": trace,
            "run_trace": [*state["run_trace"], "persist"],
            "cycles": [*state["cycles"], summary],
        }

    def wait(state: CycleState) -> dict[str, Any]:
        ctx.sleep(float(ctx.config["interval_seconds"]))
        return {"run_trace": [*state["run_trace"], "wait"]}

    def finalize(state: CycleState) -> dict[str, Any]:
        return {"run_trace": [*state["run_trace"], "finalize"]}

    def next_or_stop(state: CycleState) -> str:
        return "next" if state["index"] < state["max_cycles"] else "stop"

    graph = StateGraph(CycleState)
    for name, node in (
        ("start_cycle", start_cycle),
        ("acquire", acquire),
        ("admit", admit),
        ("analyze", analyze),
        ("persist", persist),
        ("wait", wait),
        ("finalize", finalize),
    ):
        graph.add_node(name, node)
    graph.add_edge(START, "start_cycle")
    graph.add_edge("start_cycle", "acquire")
    graph.add_edge("acquire", "admit")
    graph.add_edge("admit", "analyze")
    graph.add_edge("analyze", "persist")
    graph.add_conditional_edges("persist", next_or_stop, {"next": "wait", "stop": "finalize"})
    graph.add_edge("wait", "start_cycle")
    graph.add_edge("finalize", END)
    return graph.compile(), analysis


def a05_state(stage: Mapping[str, Any]) -> str:
    """Falha, abstenção e rótulo ficam distintos."""
    if stage["status"] == "FAILED":
        return "FAILED"
    result = stage["result"]
    if result is None:
        return "NOT_REACHED"
    if result["decision"] != "classified":
        return str(result["decision"])
    return str(result["label"])


def cycle_results(state: Mapping[str, Any], trace: list[str]) -> dict[str, Any]:
    decisions = Counter(a["decision"] for a in state["admission"])
    a05: Counter[str] = Counter()
    scores: Counter[str] = Counter()
    for item in state["processed"]:
        stages = item["row"]["analysis"]["stages"]
        a05[a05_state(stages["classification"])] += 1
        priority = stages["prioritization"]["result"]
        if priority is not None:
            scores[str(priority["decision"]["review_priority"])] += 1
    stage_failures = sum(item["failed"] for item in state["processed"])
    failed_sources = sum(s["status"] == "FAILED" for s in state["sources"])
    status = (
        "ACQUISITION_FAILED"
        if failed_sources == len(state["sources"])
        else "COMPLETED_WITH_STAGE_FAILURES"
        if stage_failures
        else "COMPLETED"
    )
    return {
        "schema": SCHEMA,
        "run_id": state["run_id"],
        "cycle_id": state["cycle_id"],
        "index": state["index"],
        "sources": state["sources"],
        "observed": state["observed"],
        "admission": state["admission"],
        "processed": state["processed"],
        "counts": {
            "observed": len(state["observed"]),
            "new": decisions["NEW"],
            "new_versions": decisions["NEW_VERSION"],
            "pending_resumed": decisions["PENDING"],
            "duplicates": decisions["DUPLICATE_ALREADY_ANALYZED"],
            "rejected_rights": decisions["REJECTED_RIGHTS"],
            "acquisition_failures": decisions["ACQUISITION_FAILED"],
            "processed": len(state["processed"]),
            "stage_failures": stage_failures,
            "a05": dict(sorted(a05.items())),
            "s34_scores": dict(sorted(scores.items())),
        },
        "graph_trace": trace,
        "status": status,
        "alert_authorized": False,
        "notifications": 0,
        "scientific_evaluation": "NOT_PERFORMED",
    }


# -- execução e reabertura ---------------------------------------------------------


def analysis_configuration_sha256() -> str:
    return str(fingerprint({"d4": VERSION, "s42_m": analysis_configuration()}))


def run(
    config: Mapping[str, Any],
    state_dir: Path,
    output: Path,
    *,
    clock: Callable[[], datetime] = lambda: datetime.now(timezone.utc),
    sleep: Callable[[float], None] = real_sleep,
    analysis_overrides: Mapping[str, Callable[..., dict[str, Any]]] | None = None,
    before_document: Callable[[dict[str, Any]], None] | None = None,
    live_client: Callable[[Source], Any] | None = None,
) -> dict[str, Any]:
    """Executa ``max_cycles`` ciclos supervisionados; diretório de saída sempre novo."""
    config = load_config(config)
    state_dir = private(state_dir)
    state_dir.mkdir(mode=0o700, exist_ok=True)
    output = create(output, (state_dir,))
    repository = SQLiteDocumentRepository(state_dir / "documents.sqlite3")
    ledger = AnalysisLedger(state_dir / "analyses.sqlite3")
    ctx = Context(
        config,
        output,
        repository,
        ledger,
        analysis_configuration_sha256(),
        clock,
        sleep,
        dict(analysis_overrides or {}),
        before_document,
        live_client,
    )
    try:
        cycle_graph, analysis = build_cycle_graph(ctx)
        run_id = str(uuid4())
        save(
            output / "run.json",
            {
                "schema": RUN_SCHEMA,
                "run_id": run_id,
                "started_at": clock().isoformat(),
                "configuration": config,
                "configuration_sha256": fingerprint(config),
                "analysis_configuration_sha256": ctx.analysis_configuration_sha256,
                "software": implementation(),
                "graph_topology": {
                    "cycle": topology(cycle_graph),
                    "analysis": topology(analysis),
                },
                "rights_decision": config["rights"],
                "state": {"documents": "documents.sqlite3", "analyses": "analyses.sqlite3"},
                "alert_authorized": False,
                "notifications": 0,
                "scientific_evaluation": "NOT_PERFORMED",
            },
        )
        initial_state: CycleState = {
            "run_id": run_id,
            "index": 0,
            "max_cycles": config["max_cycles"],
            "cycle_id": "",
            "trace": [],
            "run_trace": [],
            "sources": [],
            "observed": [],
            "admission": [],
            "processed": [],
            "cycles": [],
        }
        try:
            final = cycle_graph.invoke(
                initial_state, config={"recursion_limit": 6 * config["max_cycles"] + 4}
            )
        except BaseException as error:
            # Ciclo interrompido: sem results/receipt; o livro não recebe análises parciais.
            save(
                output / "interrupted.json",
                {
                    "schema": RUN_SCHEMA,
                    "run_id": run_id,
                    "error_type": type(error).__name__,
                    "at": clock().isoformat(),
                },
            )
            raise
        save(
            output / "report.json",
            {
                "schema": RUN_SCHEMA,
                "run_id": run_id,
                "cycles": final["cycles"],
                "run_trace": final["run_trace"],
                "finished_at": clock().isoformat(),
                "alert_authorized": False,
            },
        )
    finally:
        repository.close()
    return reopen(output, state_dir)


def reopen(output: Path, state_dir: Path) -> dict[str, Any]:
    """Reabre e revalida a execução; recalcula contagens e confere livro e linhas."""
    output, state_dir = private(output), private(state_dir)
    run_value = unseal(output / "run.json")
    report = unseal(output / "report.json")
    if (
        run_value["schema"] != RUN_SCHEMA
        or report["run_id"] != run_value["run_id"]
        or run_value["software"] != implementation()
        or run_value["analysis_configuration_sha256"] != analysis_configuration_sha256()
        or run_value["alert_authorized"] is not False
        or report["alert_authorized"] is not False
        or len(report["cycles"]) != run_value["configuration"]["max_cycles"]
    ):
        raise ContractError("D4_RUN_INTEGRITY")
    ledger = {
        (e["document_id"], e["document_version"]): e
        for e in AnalysisLedger(state_dir / "analyses.sqlite3").entries()
        if e["configuration_sha256"] == run_value["analysis_configuration_sha256"]
    }
    repository = SQLiteDocumentRepository(state_dir / "documents.sqlite3")
    cycles = []
    try:
        for summary in report["cycles"]:
            directory = output / summary["cycle_id"]
            receipt = unseal(directory / "receipt.json")
            if receipt["complete"] is not True or receipt["files"] != hashes(
                directory, CYCLE_FILES
            ):
                raise ContractError("D4_CYCLE_INTEGRITY")
            results = unseal(directory / "results.json")
            names = {
                s["source_id"]: s["source_name"] for s in run_value["configuration"]["sources"]
            }
            for item in results["processed"]:
                raw = repository.get(item["document_id"], item["document_version"])
                if raw is None:
                    raise ContractError("D4_DOCUMENT_MISSING")
                reference = _reference(run_value["configuration"], item, names[item["source_id"]])
                validate_row(item["row"], reference, raw)
                entry = ledger.get((item["document_id"], item["document_version"]))
                if (
                    item["row_sha256"] != fingerprint(item["row"])
                    or entry is None
                    or entry["cycle_id"] != summary["cycle_id"]
                    or entry["run_id"] != run_value["run_id"]
                    or entry["row_sha256"] != item["row_sha256"]
                ):
                    raise ContractError("D4_LEDGER_MISMATCH")
                priority = item["row"]["analysis"]["stages"]["prioritization"]["result"]
                if priority is not None and priority.get("alert_authorized") is not False:
                    raise ContractError("D4_ALERT_FORBIDDEN")
            expected = cycle_results(
                {**results, "processed": results["processed"]}, results["graph_trace"]
            )
            if (
                expected["counts"] != results["counts"]
                or expected["status"] != results["status"]
                or summary["counts"] != results["counts"]
                or results["alert_authorized"] is not False
            ):
                raise ContractError("D4_COUNTS_MISMATCH")
            cycles.append(
                {
                    "cycle_id": summary["cycle_id"],
                    "status": results["status"],
                    "counts": results["counts"],
                    "graph_trace": results["graph_trace"],
                }
            )
    finally:
        repository.close()
    return {
        "run_id": run_value["run_id"],
        "cycles": cycles,
        "run_trace": report["run_trace"],
        "graph_topology": run_value["graph_topology"],
    }
