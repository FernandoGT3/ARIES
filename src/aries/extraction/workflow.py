"""Reabertura somente leitura e saída privada exclusiva; classificação é contexto."""

import json
import sqlite3
from collections import Counter
from contextlib import closing
from datetime import datetime, timezone
from hashlib import sha256
from pathlib import Path
from typing import Any

from aries.annotation.workflow import write_artifact
from aries.classification.contracts import ClassificationResult
from aries.contracts import ContractError, RawDocument
from aries.extraction.contracts import ExtractionError, ExtractionResult, Extractor
from aries.extraction.rules import RuleExtractor
from aries.functional_classification import historical_identities, identities, open_workspace
from aries.historical_pool import ContentPermission, observed_fingerprint
from aries.persistence.prepared_sqlite import APPLICATION_ID as PREPARED_ID
from aries.persistence.prepared_sqlite import _decode as decode_prepared
from aries.persistence.sqlite import APPLICATION_ID as RAW_ID
from aries.persistence.sqlite import _decode as decode_raw
from aries.preprocessing import PreparedDocument
from aries.preprocessing.contracts import fingerprint
from aries.reaudit.policy import validate_resolution


def file_hash(path: Path) -> str:
    return sha256(path.read_bytes()).hexdigest()


def read(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def load_inputs(
    workspace: Path, run_id: str, history: Path
) -> tuple[list[tuple[dict[str, Any], PreparedDocument, ClassificationResult]], dict[str, str]]:
    open_workspace(workspace)
    if not run_id or Path(run_id).name != run_id or run_id in {".", ".."}:
        raise ContractError("extraction: run_id inválido")
    run = workspace / "runs" / run_id
    results, summary = read(run / "results.json"), read(run / "summary.json")
    rows = results["items"]
    if (
        results["run_id"] != run_id
        or summary["run_id"] != run_id
        or not rows
        or len(rows) != summary["requested_count"]
    ):
        raise ContractError("extraction: execução incompleta/divergente")
    excluded, _ = historical_identities(history, workspace)
    files = [
        run / "results.json",
        run / "summary.json",
        workspace / "raw.sqlite3",
        workspace / "prepared.sqlite3",
    ]
    inputs = []
    seen: set[str] = set()
    with (
        closing(
            sqlite3.connect((workspace / "raw.sqlite3").resolve().as_uri() + "?mode=ro", uri=True)
        ) as raw_db,
        closing(
            sqlite3.connect(
                (workspace / "prepared.sqlite3").resolve().as_uri() + "?mode=ro", uri=True
            )
        ) as prepared_db,
    ):
        for db, app in ((raw_db, RAW_ID), (prepared_db, PREPARED_ID)):
            db.row_factory = sqlite3.Row
            if (
                db.execute("PRAGMA application_id").fetchone()[0] != app
                or db.execute("PRAGMA user_version").fetchone()[0] != 1
            ):
                raise ContractError("extraction: banco incompatível")
        for row in rows:
            classification = ClassificationResult.from_mapping(row["classification"]["result"])
            prepared = decode_prepared(
                prepared_db.execute(
                    "SELECT * FROM prepared_documents WHERE prepared_id=?",
                    (classification.prepared.prepared_id,),
                ).fetchone()
            )
            if prepared is None:
                raise ContractError("extraction: preparado ausente")
            raw = decode_raw(
                raw_db.execute(
                    "SELECT v.*, d.source_id, d.external_id FROM document_versions v JOIN documents d USING(document_id) WHERE v.document_id=? AND v.document_version=?",
                    (prepared.source_document_id, prepared.source_document_version),
                ).fetchone()
            )
            if raw is None or not prepared.matches_source(raw):
                raise ContractError("extraction: lineage divergente")
            classification.validate(prepared)
            if identities(raw) & (excluded | seen):
                raise ContractError("extraction: duplicação/sobreposição histórica")
            seen.update(identities(raw))
            key = (
                sha256((raw.document_id + ":" + raw.document_version).encode()).hexdigest()
                + ".json"
            )
            expected = str(Path("items") / key)
            if (
                row["rights_reference"] != expected
                or row["preparation"]["prepared_id"] != prepared.prepared_id
                or row["source"] != source(raw)
            ):
                raise ContractError("extraction: referência/origem divergente")
            item_path = workspace / expected
            item = read(item_path)
            permission = ContentPermission.from_mapping(item["permission"])
            if (item["document_id"], item["document_version"], item["observed_sha256"]) != (
                raw.document_id,
                raw.document_version,
                observed_fingerprint(raw),
            ) or permission.observed_sha256 != observed_fingerprint(raw):
                raise ContractError("extraction: permissão de outro conteúdo")
            validate_resolution(raw, item["rights"], permission)
            if permission.internal_storage is not True or permission.internal_display is not True:
                raise ContractError("extraction: direitos insuficientes")
            files.append(item_path)
            inputs.append((row, prepared, classification))
    return inputs, {str(p): file_hash(p) for p in files}


def source(raw: RawDocument) -> dict[str, Any]:
    return {
        "source_id": raw.source_id,
        "source_name": raw.source_name,
        "external_id": raw.external_id,
        "original_url": raw.original_url,
        "collected_at": raw.collected_at.isoformat(),
        "published_at_raw": raw.published_at_raw,
        "content_scope": json.loads(raw.metadata_json or "{}").get("content_scope"),
    }


def run(
    workspace: Path, run_id: str, history: Path, output: Path, *, extractor: Extractor | None = None
) -> dict[str, Any]:
    if (
        output.exists()
        or output.is_symlink()
        or any(p.is_symlink() for p in output.parents)
        or output.resolve().is_relative_to(workspace.resolve())
    ):
        raise ContractError("extraction: saída exige diretório novo e independente")
    inputs, files = load_inputs(workspace, run_id, history)
    extractor = extractor or RuleExtractor()
    started = datetime.now(timezone.utc).isoformat()
    rows = []
    categories: Counter[str] = Counter()
    states: Counter[str] = Counter()
    entity_documents = events = verified = 0
    for context, prepared, classification in inputs:
        value = None
        error = None
        try:
            result = extractor.extract(prepared, classification)
            if not isinstance(result, ExtractionResult) or (result.method, result.version) != (
                extractor.method,
                extractor.version,
            ):
                raise ContractError("extraction: saída/método inválido")
            result.validate(prepared, classification)
            value = result.to_mapping()
            ExtractionResult.from_mapping(value).validate(prepared, classification)
            state = result.state
            categories.update(m.category for m in result.mentions)
            entity_documents += bool(result.mentions)
            events += len(result.events)
            verified += 1
        except (ExtractionError, ContractError):
            state, error = "PROCESSING_ERROR", "EXTRACTION_FAILED_OR_INVALID"
            value = None
        states[state] += 1
        rows.append({"context": context, "state": state, "error_code": error, "extraction": value})
    if any(file_hash(Path(p)) != h for p, h in files.items()):
        raise ContractError("extraction: entrada alterada durante execução")
    summary = {
        "documents": len(inputs),
        "documents_with_mentions": entity_documents,
        "mentions_by_category": dict(categories),
        "candidate_events": events,
        "states": dict(states),
        "error_count": states["PROCESSING_ERROR"],
        "validated_results": verified,
        "valid_results_percent": 100 * verified / len(inputs),
        "method": extractor.method,
        "version": extractor.version,
        "logical_sha256": fingerprint(rows),
        "scientific_evaluation": "NOT_PERFORMED",
    }
    output.mkdir(mode=0o700, parents=False, exist_ok=False)
    write_artifact(
        output / "results.json", {"schema_version": "functional-extraction-v1", "items": rows}
    )
    write_artifact(output / "summary.json", summary)
    write_artifact(
        output / "receipt.json",
        {
            "started_at": started,
            "finished_at": datetime.now(timezone.utc).isoformat(),
            "classification_run": run_id,
            "input_files": files,
            "software": {str(p): file_hash(p) for p in sorted(Path(__file__).parent.glob("*.py"))},
            "results_sha256": file_hash(output / "results.json"),
        },
    )
    return summary
