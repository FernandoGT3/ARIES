"""Port para derivados, separado de identidade/coleta de documentos brutos."""

from dataclasses import dataclass
from typing import Protocol

from aries.preprocessing.contracts import PreparedDocument
from aries.repository import PersistenceError, SaveOutcome


class PreparationConflict(PersistenceError):
    code = "PREPARATION_CONFLICT"


@dataclass(frozen=True)
class PreparedSaveResult:
    document: PreparedDocument
    outcome: SaveOutcome


class PreparedDocumentRepository(Protocol):
    def save(self, document: PreparedDocument) -> PreparedSaveResult:
        """CREATED ou UNCHANGED; divergência sob mesma chave falha, sem overwrite."""
        ...

    def get(self, prepared_id: str) -> PreparedDocument | None: ...
