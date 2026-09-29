"""Seleção explícita → snapshot exato → preparação → persistência derivada."""

from collections.abc import Callable, Sequence
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from uuid import uuid4

from aries.contracts import ContractError, ExecutionRecord, ExecutionStatus
from aries.preprocessing.contracts import PreparedDocument
from aries.preprocessing.pipeline import Preprocessor
from aries.preprocessing.repository import PreparedDocumentRepository
from aries.repository import DocumentRepository, PersistenceError, SaveOutcome

MAX_BATCH_SIZE = 100


@dataclass(frozen=True)
class PreparationResult:
    requested_document_id: str
    requested_document_version: str
    execution: ExecutionRecord
    document: PreparedDocument | None
    outcome: SaveOutcome | None

    def to_mapping(self) -> dict[str, object]:
        """Recibo operacional sem corpo, título, URL, idioma original ou caminho."""
        values = asdict(self.execution)
        values["started_at"] = self.execution.started_at.isoformat()
        values["finished_at"] = self.execution.finished_at.isoformat()
        values["duration_seconds"] = (
            self.execution.finished_at - self.execution.started_at
        ).total_seconds()
        values.update(
            requested_document_id=self.requested_document_id,
            requested_document_version=self.requested_document_version,
            prepared_id=self.document.prepared_id if self.document else None,
            input_sha256=self.document.input_sha256 if self.document else None,
            output_sha256=self.document.output_sha256 if self.document else None,
            content_sha256=self.document.content_sha256 if self.document else None,
            warnings=self.document.warnings if self.document else (),
            persistence_outcome=self.outcome,
        )
        return values


class PreparationService:
    def __init__(
        self,
        raw_repository: DocumentRepository,
        prepared_repository: PreparedDocumentRepository,
        *,
        preprocessor: Preprocessor | None = None,
        now: Callable[[], datetime] = lambda: datetime.now(timezone.utc),
    ) -> None:
        self.raw_repository = raw_repository
        self.prepared_repository = prepared_repository
        self.preprocessor = preprocessor if preprocessor is not None else Preprocessor()
        self.now = now

    def prepare(self, document_id: str, document_version: str) -> PreparationResult:
        """Nunca usa latest; ausência de snapshot é falha, ausência de texto é warning."""
        if (
            not isinstance(document_id, str)
            or not document_id.strip()
            or not isinstance(document_version, str)
            or not document_version.strip()
        ):
            raise ContractError("selection: ID e versão explícitos obrigatórios")
        started = self.now()
        raw = None
        prepared = None
        outcome = None
        error_code = None
        retryable = False
        try:
            raw = self.raw_repository.get(document_id, document_version)
            if raw is None:
                error_code = "RAW_DOCUMENT_NOT_FOUND"
            else:
                prepared = self.preprocessor.prepare(raw, created_at=self.now())
                if not prepared.matches_source(raw):
                    raise ContractError("prepared: origem divergente")
                saved = self.prepared_repository.save(prepared)
                prepared, outcome = saved.document, saved.outcome
        except PersistenceError as error:
            error_code, retryable = error.code, error.retryable
            prepared = None
        except ContractError:
            error_code = "INVALID_PREPARED_DOCUMENT"
            prepared = None
        execution = ExecutionRecord(
            execution_id=str(uuid4()),
            stage="prepare_document",
            component="aries.preprocessing",
            component_version=self.preprocessor.version,
            configuration_version=self.preprocessor.configuration_version,
            started_at=started,
            finished_at=self.now(),
            status=(
                ExecutionStatus.SUCCEEDED
                if error_code is None
                else ExecutionStatus.FAILED_RETRYABLE
                if retryable
                else ExecutionStatus.FAILED_TERMINAL
            ),
            document_id=raw.document_id if raw else None,
            document_version=raw.document_version if raw else None,
            source_id=raw.source_id if raw else None,
            processed_count=int(raw is not None),
            created_count=int(outcome == SaveOutcome.CREATED),
            duplicate_count=int(outcome == SaveOutcome.UNCHANGED),
            error_count=int(error_code is not None),
            error_code=error_code,
        )
        return PreparationResult(document_id, document_version, execution, prepared, outcome)

    def prepare_batch(self, selections: Sequence[tuple[str, str]]) -> tuple[PreparationResult, ...]:
        """Lote limitado; falha esperada por item não desfaz nem impede os demais saves."""
        if not 1 <= len(selections) <= MAX_BATCH_SIZE:
            raise ContractError("selection: lote deve conter de 1 a 100 snapshots")
        return tuple(self.prepare(document_id, version) for document_id, version in selections)
