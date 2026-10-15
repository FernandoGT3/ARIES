"""Consulta privada somente leitura; reabre admissão e valida contratos, sem analisar."""

from dataclasses import asdict
from pathlib import Path
from typing import Any

from aries.classification.contracts import EvidenceSpan
from aries.contracts import ContractError
from aries.extraction.workflow import file_hash
from aries.preprocessing import PreparedDocument
from aries.preprocessing.contracts import fingerprint

from . import SCHEMA
from .selection import reopen_plan
from .storage import read, safe, software, unchanged
from .workflow import aggregate, validate_row

OUTPUTS = ("manifest.json", "results.json", "queue.json", "summary.json", "failures.json")


def reopen(directory: Path) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    safe(directory)
    receipt = read(directory / "receipt.json")
    if receipt["schema_version"] != SCHEMA or receipt["software"] != software():
        raise ContractError("RESULT_SOFTWARE_OR_SCHEMA_MISMATCH")
    expected = {name: file_hash(safe(directory / name)) for name in OUTPUTS}
    if receipt["output_files"] != expected:
        raise ContractError("RESULT_FILE_HASH_MISMATCH")
    unchanged(receipt["plan_files"])
    plan_directory = Path(receipt["plan_directory"])
    if receipt["plan_files"] != {
        str(safe(plan_directory / name)): file_hash(safe(plan_directory / name))
        for name in ("plan.json", "manifest.json")
    }:
        raise ContractError("PLAN_REFERENCES_MISMATCH")
    manifest, documents, plan_receipt = reopen_plan(plan_directory)
    if read(directory / "manifest.json") != manifest:
        raise ContractError("RESULT_SELECTION_MISMATCH")
    bundle = read(directory / "results.json")
    rows = bundle["items"]
    if (
        bundle["schema_version"] != SCHEMA
        or not rows
        or [r["selection_key"] for r in rows] != [r["selection_key"] for r in manifest["selected"]]
    ):
        raise ContractError("RESULT_MEMBERSHIP_OR_ORDER_MISMATCH")
    for row, ref in zip(rows, manifest["selected"], strict=True):
        validate_row(row, ref, documents[ref["selection_key"]])
    queue, report, failures = aggregate(rows, manifest)
    for name, value in (
        ("queue.json", queue),
        ("summary.json", report),
        ("failures.json", failures),
    ):
        if fingerprint(read(directory / name)) != fingerprint(value):
            raise ContractError("RESULT_AGGREGATE_MISMATCH")
    unchanged(plan_receipt["input_files"])
    unchanged({str(safe(directory / name)): digest for name, digest in expected.items()})
    return rows, {"summary": report, "queue": queue, "receipt": receipt}


def inspect(directory: Path) -> dict[str, Any]:
    rows, metadata = reopen(directory)
    items = []
    for row in rows:
        analysis = row["analysis"]
        c, e, s, p = (
            analysis["stages"][n]["result"]
            for n in ("classification", "extraction", "summarization", "prioritization")
        )
        items.append(
            {
                "selection_key": row["selection_key"],
                "document_id": analysis["document_id"],
                "document_version": analysis["document_version"],
                "source": analysis["source"],
                "label": c["label"] if c else None,
                "classification_decision": c["decision"] if c else None,
                "extraction": e["state"] if e else None,
                "summary": s["status"] if s else None,
                "score": p["decision"]["review_priority"] if p else None,
                "stages": {n: v["status"] for n, v in analysis["stages"].items()},
            }
        )
    return {"items": items, "summary": metadata["summary"], "queue": metadata["queue"]}


def show(
    directory: Path,
    selection_key: str,
    *,
    evidence_stage: str | None = None,
    evidence_index: int = 0,
) -> dict[str, Any]:
    rows, _ = reopen(directory)
    matches = [r for r in rows if r["selection_key"] == selection_key]
    if len(matches) != 1:
        raise ContractError("UNKNOWN_SELECTION_KEY")
    row = matches[0]
    if evidence_stage is None:
        return row
    if (
        evidence_stage not in {"classification", "mentions", "events", "summarization"}
        or evidence_index < 0
    ):
        raise ContractError("INVALID_EVIDENCE_SELECTOR")
    stage = "extraction" if evidence_stage in {"mentions", "events"} else evidence_stage
    result = row["analysis"]["stages"][stage]["result"]
    if result is None:
        raise ContractError("NO_STAGE_RESULT")
    candidates = result[evidence_stage if stage == "extraction" else "evidence"]
    if evidence_index >= len(candidates):
        raise ContractError("EVIDENCE_NOT_FOUND")
    candidate = candidates[evidence_index]
    span = EvidenceSpan.from_mapping(
        candidate["evidence"]
        if stage == "extraction"
        else candidate["span"]
        if stage == "summarization"
        else candidate
    )
    prepared = PreparedDocument.from_mapping(row["prepared"])
    span.validate(prepared)
    return {
        "selection_key": selection_key,
        "document_id": prepared.source_document_id,
        "source_document_version": prepared.source_document_version,
        "prepared_id": prepared.prepared_id,
        "rights_reference": row["analysis"]["rights_reference"],
        "coordinate_system": "PREPARED_UNICODE_CODEPOINTS_HALF_OPEN",
        "evidence": asdict(span),
        "text": getattr(prepared, span.field)[span.start : span.end],
    }
