"""Port de persistência do ARIES, sem dependência de banco ou SDK."""

from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum
from typing import Protocol

from aries.contracts import RawDocument


class PersistenceError(RuntimeError):
    """Falha de armazenamento sem detalhes sensíveis do backend."""

    code = "PERSISTENCE_ERROR"
    retryable = False

    def __init__(self) -> None:
        super().__init__(self.code)


class StorageBusy(PersistenceError):
    code = "STORAGE_BUSY"
    retryable = True


class IdentityConflict(PersistenceError):
    code = "IDENTITY_CONFLICT"


class VersionConflict(PersistenceError):
    code = "VERSION_CONFLICT"


class IncompatibleDatabase(PersistenceError):
    code = "INCOMPATIBLE_DATABASE"


class CorruptStorage(PersistenceError):
    code = "CORRUPT_STORAGE"


class SaveOutcome(StrEnum):
    CREATED = "created"
    VERSION_CREATED = "version_created"
    UNCHANGED = "unchanged"


@dataclass(frozen=True)
class SaveResult:
    document: RawDocument
    outcome: SaveOutcome


class DocumentRepository(Protocol):
    """Contrato de snapshots/identidades; sem semântica de eventos científicos."""

    def save(self, document: RawDocument) -> SaveResult:
        """Salva atomicamente ou retorna identidade/versão já existente (ADR-016)."""
        ...

    def get(self, document_id: str, document_version: str | None = None) -> RawDocument | None:
        """Obtém versão explícita ou a última inserida; None quando não encontrada."""
        ...

    def get_by_external_identity(self, source_id: str, external_id: str) -> RawDocument | None:
        """Obtém a última versão da identidade externa exata."""
        ...

    def collection_times(self, document_id: str, document_version: str) -> tuple[datetime, ...]:
        """Instantes de aquisição distintos, em ordem de inserção, com offsets."""
        ...
