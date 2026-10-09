"""Reabertura somente leitura, direitos e fila privada determinística."""

from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from time import perf_counter
from typing import Any

from aries.annotation.workflow import write_artifact
from aries.classification.contracts import ClassificationResult
from aries.contracts import ContractError
from aries.extraction.contracts import ExtractionResult
from aries.extraction.workflow import file_hash, load_inputs, read
from aries.preprocessing import PreparedDocument
from aries.preprocessing.contracts import fingerprint
from aries.prioritization.baseline import ConservativePrioritizer
from aries.prioritization.contracts import PrioritizationError, Prioritizer, PriorityAssessment
from aries.summarization.contracts import SummaryResult

Input = tuple[
    dict[str, Any], PreparedDocument, ClassificationResult, ExtractionResult, SummaryResult
]


def canonical_files(files: dict[str, str]) -> dict[str, str]:
    result = {str(Path(p).resolve()): digest for p, digest in files.items()}
    if len(result) != len(files):
        raise ContractError("priority: referências de arquivo duplicadas")
    return result


def load_bundle(
    directory: Path, schema: str, run_id: str, expected_inputs: dict[str, str], module: str
) -> tuple[list[dict[str, Any]], dict[str, Any], dict[str, str]]:
    paths = [directory / n for n in ("results.json", "summary.json", "receipt.json")]
    if any(p.is_symlink() or any(a.is_symlink() for a in p.parents) for p in paths):
        raise ContractError("priority: symlink de entrada não permitido")
    files = {str(p): file_hash(p) for p in paths}
    bundle, aggregate, receipt = (read(p) for p in paths)
    rows = bundle["items"]
    if (
        bundle["schema_version"] != schema
        or not isinstance(rows, list)
        or not rows
        or aggregate["documents"] != len(rows)
        or aggregate["validated_results"] != len(rows)
        or aggregate["error_count"] != 0
        or aggregate["logical_sha256"] != fingerprint(rows)
        or receipt["classification_run"] != run_id
        or receipt["results_sha256"] != files[str(paths[0])]
        or canonical_files(receipt["input_files"]) != canonical_files(expected_inputs)
    ):
        raise ContractError("priority: bundle anterior incompleto/divergente")
    software = {
        str(p): file_hash(p) for p in sorted((Path(__file__).parent.parent / module).glob("*.py"))
    }
    if canonical_files(receipt["software"]) != canonical_files(software):
        raise ContractError("priority: proveniência de software anterior divergente")
    return rows, aggregate, files


def reopen(
    workspace: Path, run_id: str, extraction_dir: Path, summary_dir: Path, history: Path
) -> tuple[list[Input], dict[str, str]]:
    inputs, files = load_inputs(workspace, run_id, history)
    ext_rows, ext_report, ext_files = load_bundle(
        extraction_dir, "functional-extraction-v1", run_id, files, "extraction"
    )
    files.update(ext_files)
    sum_rows, sum_report, sum_files = load_bundle(
        summary_dir, "functional-summarization-v1", run_id, files, "summarization"
    )
    files.update(sum_files)
    if len(ext_rows) != len(inputs) or len(sum_rows) != len(inputs):
        raise ContractError("priority: conjunto de documentos divergente")
    # Contexto e identidade determinam o vínculo; ordem dos artefatos anteriores é preservada.
    checked = []
    for (context, prepared, classification), erow, srow in zip(
        inputs, ext_rows, sum_rows, strict=True
    ):
        extraction = ExtractionResult.from_mapping(erow["extraction"])
        summary = SummaryResult.from_mapping(srow["summarization"])
        summary.validate(prepared, classification, extraction, authorized=True)
        if (
            fingerprint(context) != fingerprint(erow["context"])
            or fingerprint(context) != fingerprint(srow["context"])
            or erow["state"] != extraction.state
            or srow["status"] != summary.status
            or erow["error_code"] is not None
            or srow["error_code"] is not None
            or (extraction.method, extraction.version)
            != (ext_report["method"], ext_report["version"])
            or (summary.method, summary.version) != (sum_report["method"], sum_report["version"])
        ):
            raise ContractError("priority: contexto/estado/método anterior divergente")
        checked.append((context, prepared, classification, extraction, summary))
    if (
        ext_report["states"] != dict(Counter(e.state for _, _, _, e, _ in checked))
        or ext_report["documents_with_mentions"]
        != sum(bool(e.mentions) for _, _, _, e, _ in checked)
        or ext_report["mentions_by_category"]
        != dict(Counter(m.category for _, _, _, e, _ in checked for m in e.mentions))
        or ext_report["candidate_events"] != sum(len(e.events) for _, _, _, e, _ in checked)
        or sum_report["states"] != dict(Counter(s.status for _, _, _, _, s in checked))
        or sum_report["evidence_spans"] != sum(len(s.evidence) for _, _, _, _, s in checked)
    ):
        raise ContractError("priority: agregado anterior divergente")
    return checked, files


def queue_for(rows: list[dict[str, Any]]) -> dict[str, Any]:
    review = []
    failures = []
    seen = set()
    for row in rows:
        if row["prepared_id"] in seen:
            raise ContractError("priority: identidade duplicada na fila")
        seen.add(row["prepared_id"])
        if row["assessment"] is None:
            if row["state"] != "PROCESSING_ERROR" or not row["error_code"]:
                raise ContractError("priority: ausência sem erro explícito")
            failures.append(row["prepared_id"])
            continue
        result = PriorityAssessment.from_mapping(row["assessment"])
        if (
            row["prepared_id"] != result.prepared.prepared_id
            or row["state"] != result.state
            or row["error_code"] is not None
        ):
            raise ContractError("priority: identidade/estado divergente na fila")
        score = result.decision.review_priority
        if score:
            review.append(
                {
                    "prepared_id": result.prepared.prepared_id,
                    "result_id": result.result_id,
                    "result_sha256": result.to_mapping()["result_sha256"],
                    "review_priority": score,
                    "alert_authorized": False,
                }
            )
    review.sort(key=lambda r: (-r["review_priority"], r["prepared_id"]))
    return {
        "schema_version": "experimental-review-queue-v1",
        "review_items": review,
        "processing_errors": sorted(failures),
        "human_review_performed": False,
        "alert_authorized": False,
    }


def report_for(
    rows: list[dict[str, Any]], queue: dict[str, Any], method: str, version: str
) -> dict[str, Any]:
    states = Counter(r["state"] for r in rows)
    scores = Counter(
        str(r["assessment"]["decision"]["review_priority"])
        for r in rows
        if r["assessment"] is not None
    )
    return {
        "documents": len(rows),
        "states": dict(states),
        "scores": {str(i): scores[str(i)] for i in range(3)},
        "signal_candidates": len(queue["review_items"]),
        "future_review_count": len(queue["review_items"]),
        "error_count": states["PROCESSING_ERROR"],
        "validated_results": len(rows) - states["PROCESSING_ERROR"],
        "method": method,
        "version": version,
        "logical_sha256": fingerprint({"items": rows, "queue": queue}),
        "alert_authorized": False,
        "scientific_evaluation": "NOT_PERFORMED",
    }


def run(
    workspace: Path,
    run_id: str,
    extraction_dir: Path,
    summary_dir: Path,
    history: Path,
    output: Path,
    *,
    prioritizer: Prioritizer | None = None,
) -> dict[str, Any]:
    if (
        output.exists()
        or output.is_symlink()
        or any(p.is_symlink() for p in output.parents)
        or any(
            output.resolve().is_relative_to(p.resolve())
            for p in (workspace, extraction_dir, summary_dir)
        )
    ):
        raise ContractError("priority: saída exige diretório novo independente")
    started = datetime.now(timezone.utc).isoformat()
    clock = perf_counter()
    inputs, files = reopen(workspace, run_id, extraction_dir, summary_dir, history)
    prioritizer = prioritizer or ConservativePrioritizer()
    rows: list[dict[str, Any]] = []
    for context, prepared, classification, extraction, summary in sorted(
        inputs, key=lambda item: item[1].prepared_id
    ):
        value = None
        error = None
        try:
            result = prioritizer.assess(
                prepared, classification, extraction, summary, authorized=True
            )
            if not isinstance(result, PriorityAssessment) or (result.method, result.version) != (
                prioritizer.method,
                prioritizer.version,
            ):
                raise ContractError("priority: adapter inválido")
            result.validate(prepared, classification, extraction, summary, authorized=True)
            value = result.to_mapping()
            PriorityAssessment.from_mapping(value).validate(
                prepared, classification, extraction, summary, authorized=True
            )
            state = result.state
        except (PrioritizationError, ContractError):
            value = None
            state, error = "PROCESSING_ERROR", "PRIORITIZATION_FAILED_OR_INVALID"
        rows.append(
            {
                "prepared_id": prepared.prepared_id,
                "context": context,
                "state": state,
                "error_code": error,
                "assessment": value,
            }
        )
    queue = queue_for(rows)
    report = report_for(rows, queue, prioritizer.method, prioritizer.version)
    if any(file_hash(Path(p)) != digest for p, digest in files.items()):
        raise ContractError("priority: entrada alterada durante execução")
    output.mkdir(mode=0o700, exist_ok=False)
    write_artifact(
        output / "results.json", {"schema_version": "functional-prioritization-v1", "items": rows}
    )
    write_artifact(output / "queue.json", queue)
    write_artifact(output / "summary.json", report)
    write_artifact(
        output / "receipt.json",
        {
            "started_at": started,
            "finished_at": datetime.now(timezone.utc).isoformat(),
            "duration_seconds": perf_counter() - clock,
            "input_files": files,
            "classification_run": run_id,
            "software": {str(p): file_hash(p) for p in sorted(Path(__file__).parent.glob("*.py"))},
            "output_files": {
                n: file_hash(output / n) for n in ("results.json", "queue.json", "summary.json")
            },
        },
    )
    return report


def inspect_run(directory: Path) -> dict[str, Any]:
    """Inspeção estrutural local; não substitui reabertura dos inputs para validar evidência."""
    receipt = read(directory / "receipt.json")
    names = ("results.json", "queue.json", "summary.json")
    if receipt["output_files"] != {n: file_hash(directory / n) for n in names}:
        raise ContractError("priority: arquivos de saída divergentes")
    results, queue, report = (read(directory / n) for n in names)
    rows = results["items"]
    if (
        results["schema_version"] != "functional-prioritization-v1"
        or fingerprint(queue) != fingerprint(queue_for(rows))
        or fingerprint(report)
        != fingerprint(report_for(rows, queue, report["method"], report["version"]))
    ):
        raise ContractError("priority: resultado/fila divergente")
    return {"summary": report, "queue": queue}
