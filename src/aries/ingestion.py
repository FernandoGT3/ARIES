"""Aplicação de ingestão: Collector → validação → DocumentRepository."""

import json
from collections.abc import Callable
from dataclasses import asdict, dataclass, replace
from datetime import datetime, timezone
from uuid import uuid4

from aries import __version__
from aries.collection import CollectionError, CollectionRequest, Collector
from aries.contracts import ContractError, ExecutionRecord, ExecutionStatus, RawDocument
from aries.repository import DocumentRepository, PersistenceError, SaveOutcome


@dataclass(frozen=True)
class DocumentReceipt:
    document_id: str
    document_version: str
    external_id: str | None
    outcome: SaveOutcome
    content_sha256: str | None


@dataclass(frozen=True)
class IngestionResult:
    execution: ExecutionRecord
    documents: tuple[DocumentReceipt, ...]
    updated_count: int

    def to_mapping(self) -> dict[str, object]:
        result = asdict(self.execution)
        result["started_at"] = self.execution.started_at.isoformat()
        result["finished_at"] = self.execution.finished_at.isoformat()
        result["duration_seconds"] = (
            self.execution.finished_at - self.execution.started_at
        ).total_seconds()
        result["documents"] = [asdict(item) for item in self.documents]
        result["updated_count"] = self.updated_count
        return result


def source_record(
    *,
    execution_id: str,
    collector: Collector,
    request: CollectionRequest,
    started_at: datetime,
    finished_at: datetime,
    processed: int = 0,
    created: int = 0,
    duplicates: int = 0,
    error_code: str | None = None,
    retryable: bool = False,
    failed_external_id: str | None = None,
) -> ExecutionRecord:
    return ExecutionRecord(
        schema_version="2",
        scope="source",
        execution_id=execution_id,
        stage="ingest_documents",
        component=collector.component,
        component_version=f"{__version__}/{collector.version}",
        configuration_version="ingestion-v1",
        source_id=collector.source_id,
        started_at=started_at,
        finished_at=finished_at,
        status=(
            ExecutionStatus.SUCCEEDED
            if error_code is None
            else ExecutionStatus.FAILED_RETRYABLE
            if retryable
            else ExecutionStatus.FAILED_TERMINAL
        ),
        processed_count=processed,
        created_count=created,
        duplicate_count=duplicates,
        error_count=int(error_code is not None),
        error_code=error_code,
        metadata_json=json.dumps(
            {
                "query": request.query,
                "max_records": request.max_records,
                "batch_size": request.batch_size,
                "failed_external_id": failed_external_id,
            }
        ),
    )


def ingest(
    collector: Collector,
    request: CollectionRequest,
    repository: DocumentRepository,
    *,
    execution_id: str | None = None,
    now: Callable[[], datetime] = lambda: datetime.now(timezone.utc),
) -> IngestionResult:
    """Para na primeira falha; cada documento já salvo permanece auditável."""
    started = now()
    execution_id = execution_id or str(uuid4())
    receipts = []
    processed = created = duplicates = updated = 0
    error_code = None
    retryable = False
    current_id = None
    try:
        iterator = iter(collector.collect(request))
        while True:
            current_id = None
            try:
                document = next(iterator)
            except StopIteration:
                break
            if not isinstance(document, RawDocument) or document.source_id != collector.source_id:
                raise ContractError("collector: contrato de saída inválido")
            current_id = document.external_id
            processed += 1
            if document.external_id is not None:
                existing = repository.get_by_external_identity(
                    document.source_id, document.external_id
                )
                if existing is not None:
                    document = replace(document, document_id=existing.document_id)
            saved = repository.save(document)
            created += int(saved.outcome == SaveOutcome.CREATED)
            duplicates += int(saved.outcome == SaveOutcome.UNCHANGED)
            updated += int(saved.outcome == SaveOutcome.VERSION_CREATED)
            receipts.append(
                DocumentReceipt(
                    saved.document.document_id,
                    saved.document.document_version,
                    saved.document.external_id,
                    saved.outcome,
                    saved.document.content_sha256,
                )
            )
    except (CollectionError, PersistenceError) as error:
        error_code, retryable = error.code, error.retryable
        if isinstance(error, CollectionError):
            current_id = error.external_id or current_id
    except ContractError:
        error_code = "INVALID_DOCUMENT"
    record = source_record(
        execution_id=execution_id,
        collector=collector,
        request=request,
        started_at=started,
        finished_at=now(),
        processed=processed,
        created=created,
        duplicates=duplicates,
        error_code=error_code,
        retryable=retryable,
        failed_external_id=current_id if error_code else None,
    )
    return IngestionResult(record, tuple(receipts), updated)
