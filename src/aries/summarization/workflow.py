"""Reabre S31/S32 somente para leitura; publica JSON privado em diretório novo."""

from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from aries.annotation.workflow import write_artifact
from aries.contracts import ContractError
from aries.extraction.contracts import ExtractionResult
from aries.extraction.workflow import file_hash, load_inputs, read
from aries.preprocessing.contracts import fingerprint
from aries.summarization.baseline import ExtractiveBaseline
from aries.summarization.contracts import SummarizationError, Summarizer, SummaryResult


def run(
    workspace: Path,
    run_id: str,
    extraction_dir: Path,
    history: Path,
    output: Path,
    *,
    summarizer: Summarizer | None = None,
) -> dict[str, Any]:
    if (
        output.exists()
        or output.is_symlink()
        or any(p.is_symlink() for p in output.parents)
        or any(output.resolve().is_relative_to(p.resolve()) for p in (workspace, extraction_dir))
    ):
        raise ContractError("summary: saída exige diretório novo independente")
    paths = [extraction_dir / n for n in ("results.json", "summary.json", "receipt.json")]
    if any(p.is_symlink() or any(a.is_symlink() for a in p.parents) for p in paths):
        raise ContractError("summary: entrada indireta não permitida")
    extraction_files = {str(p): file_hash(p) for p in paths}
    bundle, aggregate, receipt = (read(p) for p in paths)
    inputs, files = load_inputs(workspace, run_id, history)
    previous = bundle["items"]
    if (
        bundle["schema_version"] != "functional-extraction-v1"
        or len(previous) != len(inputs)
        or aggregate["documents"] != len(inputs)
        or aggregate["error_count"] != 0
        or aggregate["validated_results"] != len(inputs)
        or aggregate["logical_sha256"] != fingerprint(previous)
        or receipt["classification_run"] != run_id
        or receipt["results_sha256"] != extraction_files[str(paths[0])]
        or receipt["input_files"] != files
    ):
        raise ContractError("summary: bundle de extração divergente/incompleto")
    # Sem executar extração: valida hashes de software e artefatos declarados no recibo.
    if not receipt["software"]:
        raise ContractError("summary: proveniência de software ausente")
    for name, digest in receipt["software"].items():
        if file_hash(Path(name)) != digest:
            raise ContractError("summary: software de extração divergente")
    files.update(extraction_files)
    checked = []
    for (context, prepared, classification), row in zip(inputs, previous, strict=True):
        extraction = ExtractionResult.from_mapping(row["extraction"])
        extraction.validate(prepared, classification)
        if (
            fingerprint(row["context"]) != fingerprint(context)
            or row["state"] != extraction.state
            or row["error_code"] is not None
            or (extraction.method, extraction.version)
            != (aggregate["method"], aggregate["version"])
        ):
            raise ContractError("summary: contexto/estado de extração divergente")
        checked.append((context, prepared, classification, extraction))
    if aggregate["states"] != dict(Counter(e.state for _, _, _, e in checked)):
        raise ContractError("summary: estados agregados divergentes")
    summarizer = summarizer or ExtractiveBaseline()
    started = datetime.now(timezone.utc).isoformat()
    rows: list[dict[str, Any]] = []
    states: Counter[str] = Counter()
    for context, prepared, classification, extraction in checked:
        value = None
        error = None
        try:
            result = summarizer.summarize(prepared, classification, extraction, authorized=True)
            if not isinstance(result, SummaryResult) or (result.method, result.version) != (
                summarizer.method,
                summarizer.version,
            ):
                raise ContractError("summary: adapter inválido")
            result.validate(prepared, classification, extraction, authorized=True)
            value = result.to_mapping()
            SummaryResult.from_mapping(value).validate(
                prepared, classification, extraction, authorized=True
            )
            status = result.status
        except (SummarizationError, ContractError):
            value = None
            status, error = "PROCESSING_ERROR", "SUMMARIZATION_FAILED_OR_INVALID"
        states[status] += 1
        rows.append(
            {"context": context, "status": status, "error_code": error, "summarization": value}
        )
    if any(file_hash(Path(p)) != h for p, h in files.items()):
        raise ContractError("summary: entrada alterada durante execução")
    summary = {
        "documents": len(rows),
        "states": dict(states),
        "error_count": states["PROCESSING_ERROR"],
        "validated_results": len(rows) - states["PROCESSING_ERROR"],
        "evidence_spans": sum(
            len(r["summarization"]["evidence"]) for r in rows if r["summarization"]
        ),
        "method": summarizer.method,
        "version": summarizer.version,
        "logical_sha256": fingerprint(rows),
        "scientific_evaluation": "NOT_PERFORMED",
    }
    output.mkdir(mode=0o700, parents=False, exist_ok=False)
    write_artifact(
        output / "results.json", {"schema_version": "functional-summarization-v1", "items": rows}
    )
    write_artifact(output / "summary.json", summary)
    write_artifact(
        output / "receipt.json",
        {
            "started_at": started,
            "finished_at": datetime.now(timezone.utc).isoformat(),
            "classification_run": run_id,
            "extraction_directory": str(extraction_dir),
            "input_files": files,
            "software": {str(p): file_hash(p) for p in sorted(Path(__file__).parent.glob("*.py"))},
            "results_sha256": file_hash(output / "results.json"),
        },
    )
    return summary
