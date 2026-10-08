"""S31-P: lote experimental privado; serviços e contratos S11/S12 preservados."""

import json
import sqlite3
from collections import Counter
from dataclasses import replace
from datetime import datetime, timezone
from hashlib import sha256
from pathlib import Path
from typing import Any
from uuid import uuid4

from aries.annotation.workflow import write_artifact
from aries.classification import RuleBaselineClassifier
from aries.classification.contracts import ClassificationResult, Classifier
from aries.classification.service import ClassificationService
from aries.contracts import ContractError, RawDocument
from aries.historical_pool import ContentPermission, observed_fingerprint
from aries.persistence.prepared_sqlite import SQLitePreparedDocumentRepository
from aries.persistence.sqlite import APPLICATION_ID, SQLiteDocumentRepository
from aries.preprocessing.service import PreparationService
from aries.reaudit.policy import validate_resolution

VERSION = "functional-classification-v1"


def read(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def identities(raw: RawDocument) -> set[str]:
    """Proteção documental exata, sem pretensão de deduplicação semântica."""
    result = {"id:" + raw.document_id, "url:" + raw.original_url}
    if raw.external_id:
        result.add(f"external:{raw.source_id}:{raw.external_id}")
    if raw.original_text and raw.original_text.strip():
        result.add("text:" + str(raw.content_sha256))
    return result


def historical_identities(history: Path, workspace: Path) -> tuple[set[str], int]:
    if not history.is_dir() or history.resolve() == workspace.resolve():
        raise ContractError("history: diretório independente obrigatório")
    excluded: set[str] = set()
    count = 0
    for path in sorted(history.rglob("*")):
        if path.suffix not in {".sqlite3", ".sqlite", ".db"} or not path.is_file():
            continue
        if path.resolve().is_relative_to(workspace.resolve()):
            continue
        with sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True) as db:
            if db.execute("PRAGMA application_id").fetchone()[0] != APPLICATION_ID:
                continue
            for (payload,) in db.execute("SELECT payload FROM document_versions"):
                excluded.update(identities(RawDocument.from_mapping(json.loads(payload))))
            count += 1
    if count == 0:
        raise ContractError("history: nenhum banco bruto para verificar sobreposição")
    return excluded, count


def open_workspace(path: Path, *, create: bool = False) -> None:
    if path.is_symlink() or any(parent.is_symlink() for parent in path.parents):
        raise ContractError("workspace: symlink não permitido")
    if create:
        path.mkdir(mode=0o700, parents=False, exist_ok=False)
        write_artifact(path / "workspace.json", {"schema_version": VERSION})
        (path / "items").mkdir(mode=0o700)
        (path / "runs").mkdir(mode=0o700)
    if read(path / "workspace.json") != {"schema_version": VERSION}:
        raise ContractError("workspace: somente armazenamento S31-P")
    if any(p.is_symlink() for p in path.rglob("*")):
        raise ContractError("workspace: symlink não permitido")


def admit(
    workspace: Path,
    raw: RawDocument,
    resolution: dict[str, Any],
    permission: ContentPermission,
    excluded: set[str],
) -> str:
    """Direitos e exclusão antes de persistir qualquer texto; replay não duplica."""
    open_workspace(workspace)
    if identities(raw) & excluded:
        return "HISTORICAL_OVERLAP"
    if permission.observed_sha256 != observed_fingerprint(raw):
        raise ContractError("rights: conteúdo divergente")
    validate_resolution(raw, resolution, permission)
    if permission.internal_storage is not True or permission.internal_display is not True:
        return "RIGHTS_NOT_GRANTED"
    with SQLiteDocumentRepository(workspace / "raw.sqlite3") as repository:
        existing = repository.get_by_external_identity(raw.source_id, raw.external_id or "")
        if existing is not None:
            raw = replace(raw, document_id=existing.document_id)
        saved = repository.save(raw)
    raw = saved.document
    key = sha256((raw.document_id + ":" + raw.document_version).encode()).hexdigest()
    target = workspace / "items" / (key + ".json")
    if not target.exists():
        write_artifact(
            target,
            {
                "document_id": raw.document_id,
                "document_version": raw.document_version,
                "observed_sha256": observed_fingerprint(raw),
                "rights": resolution,
                "permission": permission.to_mapping(),
            },
        )
    (workspace / "raw.sqlite3").chmod(0o600)
    return saved.outcome.value


def run_offline(
    workspace: Path,
    history: Path,
    *,
    limit: int = 12,
    classifier: Classifier | None = None,
) -> dict[str, Any]:
    open_workspace(workspace)
    if type(limit) is not int or not 1 <= limit <= 100:
        raise ContractError("limit: entre 1 e 100")
    excluded, historical_databases = historical_identities(history, workspace)
    items = [read(p) for p in sorted((workspace / "items").glob("*.json"))][:limit]
    if not items or not (workspace / "raw.sqlite3").is_file():
        raise ContractError("workspace: nenhum documento admitido")
    classifier = classifier or RuleBaselineClassifier()
    started = datetime.now(timezone.utc)
    run_id = str(uuid4())
    output = workspace / "runs" / run_id
    output.mkdir(mode=0o700)
    rows: list[dict[str, Any]] = []
    distribution: Counter[str] = Counter()
    with (
        SQLiteDocumentRepository(workspace / "raw.sqlite3") as raw_repo,
        SQLitePreparedDocumentRepository(workspace / "prepared.sqlite3") as prepared_repo,
    ):
        preparation = PreparationService(raw_repo, prepared_repo)
        classification = ClassificationService(raw_repo, prepared_repo, classifier)
        for item in items:
            raw = raw_repo.get(item["document_id"], item["document_version"])
            if raw is None or observed_fingerprint(raw) != item["observed_sha256"]:
                raise ContractError("workspace: snapshot ausente/divergente")
            if identities(raw) & excluded:
                raise ContractError("workspace: sobreposição histórica")
            permission = ContentPermission.from_mapping(item["permission"])
            if permission.observed_sha256 != observed_fingerprint(raw):
                raise ContractError("rights: conteúdo divergente")
            validate_resolution(raw, item["rights"], permission)
            if permission.internal_storage is not True or permission.internal_display is not True:
                raise ContractError("workspace: permissão insuficiente")
            prepared = preparation.prepare(raw.document_id, raw.document_version)
            attempt = (
                classification.classify(prepared.document.prepared_id)
                if prepared.document
                else None
            )
            result = attempt.result if attempt else None
            if result is not None:
                assert prepared.document is not None
                # Roundtrip do serializador canônico, não um contrato paralelo.
                ClassificationResult.from_mapping(result.to_mapping()).validate(prepared.document)
            distribution[
                result.label.value
                if result and result.label
                else "abstained"
                if result
                else "error"
            ] += 1
            row = {
                "source": {
                    "source_id": raw.source_id,
                    "source_name": raw.source_name,
                    "external_id": raw.external_id,
                    "original_url": raw.original_url,
                    "collected_at": raw.collected_at.isoformat(),
                    "published_at_raw": raw.published_at_raw,
                    "content_scope": json.loads(raw.metadata_json or "{}").get("content_scope"),
                },
                "preparation": prepared.to_mapping(),
                "classification": attempt.to_mapping() if attempt else None,
                "rights_reference": str(
                    Path("items")
                    / (
                        sha256((raw.document_id + ":" + raw.document_version).encode()).hexdigest()
                        + ".json"
                    )
                ),
            }
            rows.append(row)
    (workspace / "prepared.sqlite3").chmod(0o600)
    finished = datetime.now(timezone.utc)
    # Conteúdo/IDs ficam somente nos artefatos privados; stdout contém agregados.
    summary = {
        "schema_version": VERSION,
        "run_id": run_id,
        "purpose": "engineering_functional_demonstration",
        "started_at": started.isoformat(),
        "finished_at": finished.isoformat(),
        "duration_seconds": (finished - started).total_seconds(),
        "requested_count": len(items),
        "prepared_count": sum(r["preparation"]["prepared_id"] is not None for r in rows),
        "classified_count": distribution["relevant"] + distribution["irrelevant"],
        "abstained_count": distribution["abstained"],
        "error_count": distribution["error"],
        "distribution": dict(distribution),
        "source_counts": dict(Counter(r["source"]["source_id"] for r in rows)),
        "evidence_span_count": sum(
            len(r["classification"]["result"]["evidence"])
            for r in rows
            if r["classification"] and r["classification"]["result"]
        ),
        "historical_databases_checked": historical_databases,
        "method": {
            "id": classifier.classifier_id,
            "version": classifier.version,
            "configuration_version": classifier.configuration_version,
        },
        "software_sha256": {
            str(p.relative_to(Path(__file__).parent)): sha256(p.read_bytes()).hexdigest()
            for p in sorted(Path(__file__).parent.rglob("*.py"))
        },
        "scientific_evaluation": "NOT_PERFORMED",
    }
    write_artifact(output / "results.json", {"run_id": run_id, "items": rows})
    write_artifact(output / "summary.json", summary)
    return {k: v for k, v in summary.items() if k != "software_sha256"}
