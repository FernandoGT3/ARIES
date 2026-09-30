"""Classificação local com origem verificada, resultado separado do registro operacional."""

from collections.abc import Callable
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from uuid import uuid4

from aries.classification.contracts import (
    ClassificationError,
    ClassificationResult,
    Classifier,
    Decision,
)
from aries.contracts import ContractError, ExecutionRecord, ExecutionStatus
from aries.preprocessing.repository import PreparedDocumentRepository
from aries.repository import DocumentRepository, PersistenceError


@dataclass(frozen=True)
class ClassificationAttempt:
    execution: ExecutionRecord
    result: ClassificationResult | None

    def to_mapping(self) -> dict[str, object]:
        values = asdict(self.execution)
        values["started_at"] = self.execution.started_at.isoformat()
        values["finished_at"] = self.execution.finished_at.isoformat()
        values["duration_seconds"] = (
            self.execution.finished_at - self.execution.started_at
        ).total_seconds()
        return {
            "execution": values,
            "classified_count": int(
                self.result is not None and self.result.decision == Decision.CLASSIFIED
            ),
            "abstained_count": int(
                self.result is not None and self.result.decision == Decision.ABSTAINED
            ),
            "result": self.result.to_mapping() if self.result else None,
        }


class ClassificationService:
    def __init__(
        self,
        raw_repository: DocumentRepository,
        prepared_repository: PreparedDocumentRepository,
        classifier: Classifier,
        *,
        now: Callable[[], datetime] = lambda: datetime.now(timezone.utc),
    ) -> None:
        self.raw_repository = raw_repository
        self.prepared_repository = prepared_repository
        self.classifier = classifier
        self.now = now

    def classify(self, prepared_id: str) -> ClassificationAttempt:
        started = self.now()
        raw = prepared = result = None
        error_code = None
        retryable = False
        try:
            prepared = self.prepared_repository.get(prepared_id)
            if prepared is None:
                error_code = "PREPARED_DOCUMENT_NOT_FOUND"
            else:
                raw = self.raw_repository.get(
                    prepared.source_document_id, prepared.source_document_version
                )
                if raw is None:
                    error_code = "RAW_DOCUMENT_NOT_FOUND"
                elif not prepared.matches_source(raw):
                    error_code = "LINEAGE_MISMATCH"
                else:
                    result = self.classifier.classify(prepared)
                    if not isinstance(result, ClassificationResult):
                        raise ContractError("classifier: contrato de saída inválido")
                    result.validate(prepared)
                    expected = (
                        self.classifier.classifier_id,
                        self.classifier.version,
                        self.classifier.configuration_version,
                        self.classifier.task_version,
                        self.classifier.label_guide_version,
                    )
                    actual = (
                        result.classifier_id,
                        result.classifier_version,
                        result.configuration_version,
                        result.task_version,
                        result.label_guide_version,
                    )
                    if actual != expected:
                        raise ContractError("classifier: política divergente")
        except ContractError:
            error_code, result = "INVALID_CLASSIFICATION", None
        except (PersistenceError, ClassificationError) as error:
            error_code, retryable, result = error.code, error.retryable, None
        # Não inventa referência parcial quando a origem não foi recuperada.
        execution = ExecutionRecord(
            execution_id=str(uuid4()),
            stage="classify_document",
            component="aries.classification",
            component_version=self.classifier.version,
            configuration_version=self.classifier.configuration_version,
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
            processed_count=int(prepared is not None),
            error_count=int(error_code is not None),
            error_code=error_code,
        )
        return ClassificationAttempt(execution, result)
