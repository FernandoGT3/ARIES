"""Consulta somente leitura com revalidação dos direitos e da cadeia de referências."""

from dataclasses import asdict
from pathlib import Path
from typing import Any

from aries.classification.contracts import EvidenceSpan
from aries.contracts import ContractError
from aries.extraction.workflow import file_hash, load_inputs, read
from aries.functional_pipeline.contracts import (
    MODES,
    SCHEMA,
    FunctionalAnalysisResult,
    aggregates,
    logical_rows,
)
from aries.functional_pipeline.workflow import existing, index, software, unchanged
from aries.preprocessing import PreparedDocument
from aries.preprocessing.contracts import fingerprint
from aries.prioritization.workflow import canonical_files


def reopen(
    directory: Path,
) -> tuple[list[dict[str, Any]], dict[str, PreparedDocument], dict[str, Any]]:
    paths = [directory / n for n in ("receipt.json", "results.json", "queue.json", "summary.json")]
    if any(p.is_symlink() or any(a.is_symlink() for a in p.parents) for p in paths):
        raise ContractError("integration: symlink não permitido")
    receipt, bundle, queue, report = (read(p) for p in paths)
    if (
        receipt["schema_version"] != SCHEMA
        or receipt["mode"] not in MODES
        or receipt["output_files"] != {p.name: file_hash(p) for p in paths[1:]}
        or receipt["software"] != software()
    ):
        raise ContractError("integration: hashes/schema/software incompatíveis")
    unchanged(receipt["input_files"])
    inputs, files = load_inputs(
        Path(receipt["workspace"]), receipt["classification_run"], Path(receipt["history_root"])
    )
    rows = bundle["items"]
    by_id = index(rows, "prepared_id")
    if bundle["schema_version"] != SCHEMA or set(by_id) != {p.prepared_id for _, p, _ in inputs}:
        raise ContractError("integration: conjunto incompatível")
    prepared_by_document = {}
    for context, prepared, _ in inputs:
        FunctionalAnalysisResult.from_mapping(by_id[prepared.prepared_id]).validate(
            context, prepared
        )
        if prepared.source_document_id in prepared_by_document:
            raise ContractError("integration: documento duplicado")
        prepared_by_document[prepared.source_document_id] = prepared
    if receipt["mode"] == MODES[1]:
        previous = receipt["previous"]
        if not isinstance(previous, list) or len(previous) != 3:
            raise ContractError("integration: referências anteriores ausentes")
        reconstructed = existing(
            inputs, files, receipt["classification_run"], *(Path(p) for p in previous)
        )
        if fingerprint(logical_rows(rows)) != fingerprint(logical_rows(reconstructed)):
            raise ContractError("integration: consolidação divergente")
    elif receipt["previous"] is not None:
        raise ContractError("integration: modo incompatível")
    if canonical_files(files) != receipt["input_files"]:
        raise ContractError("integration: manifesto de entrada incompleto")
    expected_queue, expected_report = aggregates(rows)
    if fingerprint(queue) != fingerprint(expected_queue) or fingerprint(report) != fingerprint(
        expected_report
    ):
        raise ContractError("integration: agregado/fila incompatível")
    unchanged(files)
    return rows, prepared_by_document, {"summary": report, "queue": queue, "receipt": receipt}


def inspect(directory: Path) -> dict[str, Any]:
    rows, _, metadata = reopen(directory)
    listing = []
    for row in rows:
        c, e, s, p = (
            row["stages"][n]["result"]
            for n in ("classification", "extraction", "summarization", "prioritization")
        )
        listing.append(
            {
                "document_id": row["document_id"],
                "source": row["source"]["source_name"],
                "label": c["label"] if c else None,
                "extraction": e["state"] if e else None,
                "summary": s["status"] if s else None,
                "score": p["decision"]["review_priority"] if p else None,
                "requires_human_review": p["requires_human_review"] if p else None,
                "stages": {n: v["status"] for n, v in row["stages"].items()},
            }
        )
    receipt = metadata.pop("receipt")
    return {
        "mode": receipt["mode"],
        "execution_id": receipt["execution_id"],
        "duration_seconds": receipt["duration_seconds"],
        "items": listing,
        **metadata,
    }


def show(
    directory: Path, document_id: str, *, evidence_stage: str | None = None, evidence_index: int = 0
) -> dict[str, Any]:
    rows, prepared, metadata = reopen(directory)
    matches = [r for r in rows if r["document_id"] == document_id]
    if len(matches) != 1:
        raise ContractError("integration: documento não encontrado")
    row = matches[0]
    if evidence_stage is None:
        return {"execution_id": metadata["receipt"]["execution_id"], **row}
    if (
        evidence_stage not in {"classification", "mentions", "events", "summarization"}
        or evidence_index < 0
    ):
        raise ContractError("integration: seletor de evidência inválido")
    step = "extraction" if evidence_stage in {"mentions", "events"} else evidence_stage
    value = row["stages"][step]["result"]
    if value is None:
        raise ContractError("integration: etapa sem resultado")
    candidates = value[evidence_stage if step == "extraction" else "evidence"]
    if evidence_index >= len(candidates):
        raise ContractError("integration: evidência não encontrada")
    candidate = candidates[evidence_index]
    span = EvidenceSpan.from_mapping(
        candidate["evidence"]
        if step == "extraction"
        else candidate["span"]
        if step == "summarization"
        else candidate
    )
    p = prepared[document_id]
    span.validate(p)
    text = getattr(p, span.field)
    return {
        "document_id": document_id,
        "prepared_id": p.prepared_id,
        "coordinate_system": "PREPARED_UNICODE_CODEPOINTS_HALF_OPEN",
        "evidence": asdict(span),
        "text": text[span.start : span.end],
        "source_document_version": p.source_document_version,
        "rights_reference": row["rights_reference"],
    }
