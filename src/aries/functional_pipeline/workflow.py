"""Orquestração pequena, serial e offline; consultas nunca chamam os executores."""

import sqlite3
from contextlib import closing
from dataclasses import asdict
from datetime import datetime, timezone
from pathlib import Path
from time import perf_counter
from typing import Any
from uuid import uuid4

from aries.annotation.workflow import write_artifact
from aries.classification import RuleBaselineClassifier
from aries.classification.contracts import ClassificationError, PreparedReference
from aries.contracts import ContractError, RawDocument
from aries.extraction.contracts import ExtractionError, ExtractionResult
from aries.extraction.rules import RuleExtractor
from aries.extraction.workflow import file_hash, load_inputs, read
from aries.functional_pipeline.contracts import (
    MODES,
    SCHEMA,
    STAGES,
    FunctionalAnalysisResult,
    aggregates,
    stage,
)
from aries.persistence.sqlite import _decode as decode_raw
from aries.preprocessing import PreparedDocument, Preprocessor
from aries.preprocessing.contracts import fingerprint
from aries.prioritization.baseline import ConservativePrioritizer
from aries.prioritization.contracts import PrioritizationError, PriorityAssessment
from aries.prioritization.workflow import canonical_files, inspect_run, load_bundle
from aries.summarization.baseline import ExtractiveBaseline
from aries.summarization.contracts import SummarizationError, SummaryResult


def index(rows: list[dict[str, Any]], key: str) -> dict[str, dict[str, Any]]:
    result = {row[key]: row for row in rows}
    if len(result) != len(rows):
        raise ContractError("integration: identidade duplicada")
    return result


def unchanged(files: dict[str, str]) -> None:
    if any(file_hash(Path(p)) != h for p, h in files.items()):
        raise ContractError("integration: arquivo de entrada alterado")


def software() -> dict[str, str]:
    root = Path(__file__).parent.parent
    return {str(p.resolve()): file_hash(p) for p in sorted(root.rglob("*.py"))}


def raw_snapshot(workspace: Path, prepared: PreparedDocument) -> RawDocument:
    with closing(
        sqlite3.connect((workspace / "raw.sqlite3").resolve().as_uri() + "?mode=ro", uri=True)
    ) as db:
        db.row_factory = sqlite3.Row
        raw = decode_raw(
            db.execute(
                "SELECT v.*, d.source_id, d.external_id FROM document_versions v "
                "JOIN documents d USING(document_id) WHERE v.document_id=? AND v.document_version=?",
                (prepared.source_document_id, prepared.source_document_version),
            ).fetchone()
        )
    if raw is None or not prepared.matches_source(raw):
        raise ContractError("integration: snapshot bruto divergente")
    return raw


def execute(
    workspace: Path, context: dict[str, Any], prepared: PreparedDocument
) -> tuple[dict[str, Any], dict[str, Any]]:
    result = FunctionalAnalysisResult.of(context, prepared)
    durations: dict[str, Any] = {}
    c = e = s = None
    for name in STAGES:
        clock = perf_counter()
        try:
            if name == "preparation":
                # Reprodução controlada: data do snapshot original, não data desta execução.
                fresh = Preprocessor().prepare(
                    raw_snapshot(workspace, prepared), created_at=prepared.created_at
                )
                if fresh != prepared:
                    raise ContractError("integration: reprodução da preparação divergente")
                value = asdict(PreparedReference.of(fresh))
            elif name == "classification":
                c = RuleBaselineClassifier().classify(prepared)
                c.validate(prepared)
                value = c.to_mapping()
            elif name == "extraction":
                assert c is not None
                e = RuleExtractor().extract(prepared, c)
                e.validate(prepared, c)
                value = e.to_mapping()
            elif name == "summarization":
                assert c is not None and e is not None
                s = ExtractiveBaseline().summarize(prepared, c, e, authorized=True)
                s.validate(prepared, c, e, authorized=True)
                value = s.to_mapping()
            else:
                assert c is not None and e is not None and s is not None
                p = ConservativePrioritizer().assess(prepared, c, e, s, authorized=True)
                p.validate(prepared, c, e, s, authorized=True)
                value = p.to_mapping()
            result.stages[name] = stage(value)
        except (
            ContractError,
            ClassificationError,
            ExtractionError,
            SummarizationError,
            PrioritizationError,
        ):
            result.stages[name] = stage(None, name.upper() + "_FAILED_OR_INVALID")
        durations[name] = perf_counter() - clock
        if result.stages[name]["status"] == "FAILED":
            break
    for name in STAGES:
        durations.setdefault(name, None)
    result.validate(context, prepared)
    return result.to_mapping(), durations


def existing(
    inputs: list[Any],
    files: dict[str, str],
    run_id: str,
    extraction_dir: Path,
    summary_dir: Path,
    priority_dir: Path,
) -> list[dict[str, Any]]:
    erows, ereport, efiles = load_bundle(
        extraction_dir, "functional-extraction-v1", run_id, files, "extraction"
    )
    files.update(efiles)
    srows, sreport, sfiles = load_bundle(
        summary_dir, "functional-summarization-v1", run_id, files, "summarization"
    )
    files.update(sfiles)
    for directory in (extraction_dir, summary_dir, priority_dir):
        if directory.is_symlink() or any(p.is_symlink() for p in directory.parents):
            raise ContractError("integration: symlink não permitido")
    inspect_run(priority_dir)
    preceipt = read(priority_dir / "receipt.json")
    expected_software = {
        str(p): file_hash(p)
        for p in Path(__file__).parent.parent.joinpath("prioritization").glob("*.py")
    }
    if (
        canonical_files(preceipt["input_files"]) != canonical_files(files)
        or preceipt["classification_run"] != run_id
        or canonical_files(preceipt["software"]) != canonical_files(expected_software)
    ):
        raise ContractError("integration: recibo de prioridade divergente")
    prows = read(priority_dir / "results.json")["items"]
    # Vinculação por identidade, nunca por posição dos arrays.
    emap = index(
        [dict(r, prepared_id=r["extraction"]["prepared"]["prepared_id"]) for r in erows],
        "prepared_id",
    )
    smap = index(
        [dict(r, prepared_id=r["summarization"]["prepared"]["prepared_id"]) for r in srows],
        "prepared_id",
    )
    pmap = index(prows, "prepared_id")
    ids = {p.prepared_id for _, p, _ in inputs}
    if any(set(m) != ids for m in (emap, smap, pmap)):
        raise ContractError("integration: conjuntos incompatíveis")
    rows = []
    for context, prepared, classification in inputs:
        erow, srow, prow = (m[prepared.prepared_id] for m in (emap, smap, pmap))
        if any(fingerprint(r["context"]) != fingerprint(context) for r in (erow, srow, prow)):
            raise ContractError("integration: contexto incompatível")
        e = ExtractionResult.from_mapping(erow["extraction"])
        s = SummaryResult.from_mapping(srow["summarization"])
        p = PriorityAssessment.from_mapping(prow["assessment"])
        if (
            erow["state"] != e.state
            or srow["status"] != s.status
            or any(r["error_code"] is not None for r in (erow, srow, prow))
            or (e.method, e.version) != (ereport["method"], ereport["version"])
            or (s.method, s.version) != (sreport["method"], sreport["version"])
        ):
            raise ContractError("integration: estado/método divergente")
        result = FunctionalAnalysisResult.of(context, prepared)
        result.stages.update(
            {
                name: stage(value)
                for name, value in zip(
                    STAGES,
                    (
                        asdict(PreparedReference.of(prepared)),
                        classification.to_mapping(),
                        e.to_mapping(),
                        s.to_mapping(),
                        p.to_mapping(),
                    ),
                    strict=True,
                )
            }
        )
        result.validate(context, prepared)
        rows.append(result.to_mapping())
    files.update(
        {
            str(priority_dir / n): file_hash(priority_dir / n)
            for n in ("results.json", "queue.json", "summary.json", "receipt.json")
        }
    )
    return rows


def run(
    workspace: Path,
    run_id: str,
    history: Path,
    output: Path,
    *,
    previous: tuple[Path, Path, Path] | None = None,
) -> dict[str, Any]:
    protected = (workspace, *(previous or ()))
    if (
        output.exists()
        or output.is_symlink()
        or any(p.is_symlink() for p in output.parents)
        or any(output.resolve().is_relative_to(p.resolve()) for p in protected)
    ):
        raise ContractError("integration: sortie exige diretório novo independente")
    started = datetime.now(timezone.utc).isoformat()
    clock = perf_counter()
    inputs, files = load_inputs(workspace, run_id, history)
    mode = MODES[1] if previous else MODES[0]
    timings = {}
    if previous:
        rows = existing(inputs, files, run_id, *previous)
    else:
        rows = []
        for context, prepared, _ in inputs:
            row, durations = execute(workspace, context, prepared)
            rows.append(row)
            timings[prepared.prepared_id] = durations
    rows.sort(key=lambda r: r["prepared_id"])
    queue, report = aggregates(rows)
    unchanged(files)
    output.mkdir(mode=0o700, exist_ok=False)
    write_artifact(output / "results.json", {"schema_version": SCHEMA, "items": rows})
    write_artifact(output / "queue.json", queue)
    write_artifact(output / "summary.json", report)
    receipt = {
        "schema_version": SCHEMA,
        "mode": mode,
        "execution_id": str(uuid4()),
        "started_at": started,
        "finished_at": datetime.now(timezone.utc).isoformat(),
        "duration_seconds": perf_counter() - clock,
        "stage_duration_seconds": timings,
        "workspace": str(workspace.resolve()),
        "classification_run": run_id,
        "history_root": str(history.resolve()),
        "previous": [str(p.resolve()) for p in previous] if previous else None,
        "input_files": canonical_files(files),
        "software": software(),
        "output_files": {
            n: file_hash(output / n) for n in ("results.json", "queue.json", "summary.json")
        },
    }
    write_artifact(output / "receipt.json", receipt)
    return {"mode": mode, **report}
