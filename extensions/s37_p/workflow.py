"""Execução serial dos componentes históricos, sem criar ClassificationRun fictício."""

from collections import Counter
from copy import deepcopy
from dataclasses import asdict
from datetime import datetime, timezone
from pathlib import Path
from time import perf_counter
from typing import Any
from uuid import uuid4

from aries.classification import RuleBaselineClassifier
from aries.classification.contracts import ClassificationError, PreparedReference
from aries.contracts import ContractError, RawDocument
from aries.extraction.contracts import ExtractionError
from aries.extraction.rules import RuleExtractor
from aries.extraction.workflow import file_hash
from aries.functional_pipeline.contracts import STAGES, FunctionalAnalysisResult, stage
from aries.preprocessing import PreparedDocument, Preprocessor
from aries.preprocessing.contracts import fingerprint
from aries.prioritization.baseline import ConservativePrioritizer
from aries.prioritization.contracts import PrioritizationError
from aries.prioritization.workflow import queue_for
from aries.summarization.baseline import ExtractiveBaseline
from aries.summarization.contracts import SummarizationError

from . import SCHEMA
from .selection import reopen_plan
from .storage import new_directory, software, unchanged, write


def context(reference: dict[str, Any]) -> dict[str, Any]:
    return {"source": reference["source"], "rights_reference": reference["admission_file"]}


def failed_preparation(reference: dict[str, Any]) -> dict[str, Any]:
    return {
        "document_id": reference["document_id"],
        "document_version": reference["document_version"],
        "prepared_id": None,
        **context(reference),
        "stages": {
            n: stage(None, "PREPARATION_FAILED_OR_INVALID" if n == "preparation" else None)
            for n in STAGES
        },
    }


def validate_row(row: dict[str, Any], reference: dict[str, Any], raw: RawDocument) -> None:
    if (
        set(row) != {"selection_key", "prepared", "analysis"}
        or row["selection_key"] != reference["selection_key"]
    ):
        raise ContractError("RESULT_IDENTITY_MISMATCH")
    if row["prepared"] is None:
        if row["analysis"] != failed_preparation(reference):
            raise ContractError("INVALID_PREPARATION_FAILURE")
        return
    prepared = PreparedDocument.from_mapping(row["prepared"])
    if not prepared.matches_source(raw):
        raise ContractError("PREPARED_LINEAGE_MISMATCH")
    FunctionalAnalysisResult.from_mapping(row["analysis"]).validate(context(reference), prepared)
    if row["analysis"]["stages"]["preparation"]["status"] != "SUCCEEDED":
        raise ContractError("PREPARATION_STATE_MISMATCH")


def execute(raw: RawDocument, reference: dict[str, Any]) -> tuple[dict[str, Any], dict[str, Any]]:
    durations: dict[str, Any] = {n: None for n in STAGES}
    clock = perf_counter()
    try:
        prepared = Preprocessor().prepare(raw)
    except ContractError:
        durations["preparation"] = perf_counter() - clock
        return {
            "selection_key": reference["selection_key"],
            "prepared": None,
            "analysis": failed_preparation(reference),
        }, durations
    durations["preparation"] = perf_counter() - clock
    if not isinstance(prepared, PreparedDocument) or not prepared.matches_source(raw):
        raise ContractError("INVALID_PREPROCESSOR_OUTPUT")
    result = FunctionalAnalysisResult.of(context(reference), prepared)
    result.stages["preparation"] = stage(asdict(PreparedReference.of(prepared)))
    c = e = s = None
    for name in STAGES[1:]:
        clock = perf_counter()
        try:
            if name == "classification":
                c = RuleBaselineClassifier().classify(prepared)
                value = c.to_mapping()
            elif name == "extraction":
                assert c is not None
                e = RuleExtractor().extract(prepared, c)
                value = e.to_mapping()
            elif name == "summarization":
                assert c is not None and e is not None
                s = ExtractiveBaseline().summarize(prepared, c, e, authorized=True)
                value = s.to_mapping()
            else:
                assert c is not None and e is not None and s is not None
                value = (
                    ConservativePrioritizer()
                    .assess(prepared, c, e, s, authorized=True)
                    .to_mapping()
                )
            result.stages[name] = stage(value)
        except (ClassificationError, ExtractionError, SummarizationError, PrioritizationError):
            result.stages[name] = stage(None, name.upper() + "_FAILED_OR_INVALID")
        durations[name] = perf_counter() - clock
        if result.stages[name]["status"] == "FAILED":
            break
        # Validação antes de entregar a saída ao próximo consumidor. Corrupção aborta o lote.
        if name == "classification":
            assert c is not None
            c.validate(prepared)
        elif name == "extraction":
            assert e is not None and c is not None
            e.validate(prepared, c)
        elif name == "summarization":
            assert s is not None and e is not None and c is not None
            s.validate(prepared, c, e, authorized=True)
    row = {
        "selection_key": reference["selection_key"],
        "prepared": prepared.to_mapping(),
        "analysis": result.to_mapping(),
    }
    validate_row(row, reference, raw)
    return row, durations


def logical_value(rows: list[dict[str, Any]], queue: dict[str, Any]) -> dict[str, Any]:
    """Alpha-renaming explícito de identidades dependentes do timestamp S11.

    Só chamar depois de validar a cadeia integral. Referências viram nomes de nós;
    campos, evidências, arestas e demais hashes continuam na comparação.
    """
    aliases: dict[str, str] = {}
    copied = deepcopy(rows)
    for row in copied:
        prefix = "node:" + row["selection_key"]
        if row["prepared"] is None:
            continue
        steps = row["analysis"]["stages"]
        aliases[steps["preparation"]["result"]["snapshot_sha256"]] = prefix + ":snapshot"
        del row["prepared"]["created_at"]
        for name in STAGES[1:]:
            value = steps[name]["result"]
            if value is None:
                continue
            for key in ("result_id", "result_sha256"):
                if key in value:
                    aliases[value[key]] = prefix + ":" + name + ":" + key
            if name == "classification":
                del value["created_at"]
            if name == "extraction":
                for group, key in (("mentions", "mention_id"), ("events", "event_id")):
                    for index, item in enumerate(value[group]):
                        aliases[item[key]] = f"{prefix}:{group}:{index}"

    def rename(value: Any) -> Any:
        if isinstance(value, str):
            return aliases.get(value, value)
        if isinstance(value, dict):
            return {k: rename(v) for k, v in value.items()}
        if isinstance(value, (list, tuple)):
            return [rename(v) for v in value]
        return value

    normalized = rename(copied)
    for row in normalized:
        priority = row["analysis"]["stages"]["prioritization"]["result"]
        if priority is not None:
            # S34 ordena estes conjuntos por hashes derivados do timestamp.
            # Após alpha-renaming, a ordem lógica usa as mesmas identidades simbólicas.
            decision = priority["decision"]
            decision["mention_ids"].sort()
            decision["event_reviews"].sort(key=lambda event: event["event_id"])
    return {"items": normalized, "queue": rename(queue)}


def aggregate(
    rows: list[dict[str, Any]], manifest: dict[str, Any]
) -> tuple[dict[str, Any], dict[str, Any], list[Any]]:
    priority_rows = []
    failures = []
    labels: Counter[str] = Counter()
    scores: Counter[str] = Counter()
    extractions: Counter[str] = Counter()
    summaries: Counter[str] = Counter()
    mentions = events = spans = 0
    for row in rows:
        analysis = row["analysis"]
        steps = analysis["stages"]
        c, e, s, p = (steps[n]["result"] for n in STAGES[1:])
        for name, step in steps.items():
            if step["status"] == "FAILED":
                failures.append(
                    {
                        "selection_key": row["selection_key"],
                        "prepared_id": analysis["prepared_id"],
                        "stage": name,
                        "reason": step["error_code"],
                    }
                )
        if c:
            labels[c["label"] or "abstained"] += 1
        if e:
            extractions[e["state"]] += 1
            mentions += len(e["mentions"])
            events += len(e["events"])
        if s:
            summaries[s["status"]] += 1
            spans += len(s["evidence"])
        if p:
            scores[str(p["decision"]["review_priority"])] += 1
            priority_rows.append(
                {
                    "prepared_id": analysis["prepared_id"],
                    "assessment": p,
                    "state": p["state"],
                    "error_code": None,
                }
            )
    queue = {**queue_for(priority_rows), "schema_version": SCHEMA, "processing_errors": failures}
    report = {
        "documents": len(rows),
        "labels": dict(labels),
        "extractions": dict(extractions),
        "summaries": dict(summaries),
        "mentions": mentions,
        "candidate_events": events,
        "evidence_spans": spans,
        "sources": dict(Counter(r["analysis"]["source"]["source_name"] for r in rows)),
        "scores": {str(i): scores[str(i)] for i in range(3)},
        "error_count": len(failures),
        "review_candidates": len(queue["review_items"]),
        "alert_authorized": False,
        "scientific_evaluation": "NOT_PERFORMED",
        "logical_sha256": fingerprint({"manifest": manifest, **logical_value(rows, queue)}),
    }
    return queue, report, failures


def run(plan_directory: Path, output: Path) -> dict[str, Any]:
    manifest, documents, plan_receipt = reopen_plan(plan_directory)
    if not manifest["selected"]:
        raise ContractError("EMPTY_SELECTION")
    output = new_directory(
        output, (plan_directory, Path(plan_receipt["workspace"]), Path(plan_receipt["history"]))
    )
    started = datetime.now(timezone.utc).isoformat()
    clock = perf_counter()
    code = software()
    plan_files = {
        str((plan_directory / name).resolve()): file_hash(plan_directory / name)
        for name in ("plan.json", "manifest.json")
    }
    rows, timings = [], {}
    for ref in manifest["selected"]:
        row, durations = execute(documents[ref["selection_key"]], ref)
        rows.append(row)
        timings[ref["selection_key"]] = durations
    queue, report, failures = aggregate(rows, manifest)
    reopen_plan(plan_directory)
    unchanged(plan_files)
    if software() != code:
        raise ContractError("SOFTWARE_CHANGED_DURING_RUN")
    outputs = {
        "manifest.json": manifest,
        "results.json": {"schema_version": SCHEMA, "items": rows},
        "queue.json": queue,
        "summary.json": report,
        "failures.json": failures,
    }
    for name, value in outputs.items():
        write(output, name, value)
    write(
        output,
        "receipt.json",
        {
            "schema_version": SCHEMA,
            "execution_id": str(uuid4()),
            "plan_directory": str(plan_directory.resolve()),
            "plan_files": plan_files,
            "software": code,
            "started_at": started,
            "finished_at": datetime.now(timezone.utc).isoformat(),
            "duration_seconds": perf_counter() - clock,
            "stage_duration_seconds": timings,
            "output_files": {name: file_hash(output / name) for name in outputs},
        },
    )
    return report
