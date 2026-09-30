"""Relevância experimental: rótulo, abstenção e evidência separados de erros."""

import re
from dataclasses import asdict, dataclass, fields
from datetime import datetime
from enum import StrEnum
from typing import Any, Mapping, Protocol

from aries.contracts import ContractError, _instant, _text
from aries.preprocessing import PreparedDocument
from aries.preprocessing.contracts import fingerprint

TASK_VERSION = "relevance-task-v1"
GUIDE_VERSION = "relevance-guide-v1"


class Label(StrEnum):
    RELEVANT = "relevant"
    IRRELEVANT = "irrelevant"


class Decision(StrEnum):
    CLASSIFIED = "classified"
    ABSTAINED = "abstained"


def object_fields(data: object, expected: set[str]) -> dict[str, Any]:
    if not isinstance(data, Mapping) or set(data) != expected:
        raise ContractError("classification: campos ausentes/desconhecidos")
    return dict(data)


def instant_from_json(value: object) -> datetime:
    if not isinstance(value, str) or re.search(r"[.,]\d{7,}", value):
        raise ContractError("timestamp: ISO 8601 até microssegundos obrigatório")
    try:
        result = datetime.fromisoformat(value)
    except ValueError as error:
        raise ContractError("timestamp: instante inválido") from error
    _instant("timestamp", result)
    return result


def digest(value: object) -> None:
    if not isinstance(value, str) or re.fullmatch(r"[0-9a-f]{64}", value) is None:
        raise ContractError("fingerprint: SHA-256 obrigatório")


@dataclass(frozen=True, kw_only=True)
class PreparedReference:
    prepared_id: str
    snapshot_sha256: str
    source_document_id: str
    source_document_version: str
    transformation_version: str
    configuration_version: str

    def __post_init__(self) -> None:
        digest(self.prepared_id)
        digest(self.snapshot_sha256)
        for name in (
            "source_document_id",
            "source_document_version",
            "transformation_version",
            "configuration_version",
        ):
            _text(name, getattr(self, name))

    @classmethod
    def of(cls, document: PreparedDocument) -> "PreparedReference":
        if not isinstance(document, PreparedDocument):
            raise ContractError("input: PreparedDocument obrigatório")
        return cls(
            prepared_id=document.prepared_id,
            snapshot_sha256=fingerprint(document.to_mapping()),
            source_document_id=document.source_document_id,
            source_document_version=document.source_document_version,
            transformation_version=document.transformation_version,
            configuration_version=document.configuration_version,
        )

    def validate(self, document: PreparedDocument) -> None:
        if self != self.of(document):
            raise ContractError("reference: snapshot preparado divergente")

    @classmethod
    def from_mapping(cls, data: object) -> "PreparedReference":
        return cls(**object_fields(data, {field.name for field in fields(cls)}))


@dataclass(frozen=True, kw_only=True)
class EvidenceSpan:
    field: str
    start: int
    end: int

    def __post_init__(self) -> None:
        if not isinstance(self.field, str) or self.field not in {
            "prepared_text",
            "normalized_title",
        }:
            raise ContractError("evidence: campo inválido")
        if (
            type(self.start) is not int
            or type(self.end) is not int
            or not 0 <= self.start < self.end
        ):
            raise ContractError("evidence: intervalo não vazio obrigatório")

    def validate(self, document: PreparedDocument) -> None:
        value = getattr(document, self.field)
        if value is None or self.end > len(value):
            raise ContractError("evidence: intervalo fora do campo preparado")

    @classmethod
    def from_mapping(cls, data: object) -> "EvidenceSpan":
        return cls(**object_fields(data, {field.name for field in fields(cls)}))


def evidence_from_json(value: object) -> tuple[EvidenceSpan, ...]:
    if not isinstance(value, (list, tuple)):
        raise ContractError("evidence: lista obrigatória")
    return tuple(EvidenceSpan.from_mapping(item) for item in value)


def validate_evidence(value: object) -> None:
    if not isinstance(value, tuple) or any(not isinstance(item, EvidenceSpan) for item in value):
        raise ContractError("evidence: tupla de EvidenceSpan obrigatória")


@dataclass(frozen=True, kw_only=True)
class ClassificationResult:
    prepared: PreparedReference
    classifier_id: str
    classifier_version: str
    configuration_version: str
    task_version: str
    label_guide_version: str
    decision: Decision
    label: Label | None
    reason_code: str
    evidence: tuple[EvidenceSpan, ...]
    created_at: datetime
    schema_version: str = "1"

    def __post_init__(self) -> None:
        if not isinstance(self.prepared, PreparedReference) or self.schema_version != "1":
            raise ContractError("classification: referência/schema inválido")
        for name in (
            "classifier_id",
            "classifier_version",
            "configuration_version",
            "task_version",
            "label_guide_version",
        ):
            _text(name, getattr(self, name))
        if not isinstance(self.decision, Decision):
            raise ContractError("decision: estado inválido")
        if self.decision == Decision.CLASSIFIED:
            if not isinstance(self.label, Label) or not self.evidence:
                raise ContractError("classification: rótulo/evidência obrigatórios")
        elif self.label is not None:
            raise ContractError("abstention: não possui rótulo")
        if not isinstance(self.reason_code, str) or not re.fullmatch(
            r"[A-Z][A-Z0-9_]{0,79}", self.reason_code
        ):
            raise ContractError("reason_code: código operacional obrigatório")
        validate_evidence(self.evidence)
        _instant("created_at", self.created_at)

    def validate(self, document: PreparedDocument) -> None:
        self.prepared.validate(document)
        for span in self.evidence:
            span.validate(document)

    @property
    def result_id(self) -> str:
        return fingerprint(
            [
                asdict(self.prepared),
                self.classifier_id,
                self.classifier_version,
                self.configuration_version,
                self.task_version,
                self.label_guide_version,
            ]
        )

    @property
    def result_sha256(self) -> str:
        values = asdict(self)
        del values["created_at"]
        return fingerprint(values)

    def to_mapping(self) -> dict[str, Any]:
        values = asdict(self)
        values["created_at"] = self.created_at.isoformat()
        values.update(result_id=self.result_id, result_sha256=self.result_sha256)
        return values

    @classmethod
    def from_mapping(cls, data: object) -> "ClassificationResult":
        values = object_fields(
            data, {field.name for field in fields(cls)} | {"result_id", "result_sha256"}
        )
        result_id, result_hash = values.pop("result_id"), values.pop("result_sha256")
        try:
            values["prepared"] = PreparedReference.from_mapping(values["prepared"])
            values["evidence"] = evidence_from_json(values["evidence"])
            values["created_at"] = instant_from_json(values["created_at"])
            values["decision"] = Decision(values["decision"])
            values["label"] = Label(values["label"]) if values["label"] is not None else None
            result = cls(**values)
        except (ValueError, TypeError) as error:
            raise ContractError("classification: contrato inválido") from error
        if result.result_id != result_id or result.result_sha256 != result_hash:
            raise ContractError("classification: identidade/fingerprint divergente")
        return result


class ClassificationError(RuntimeError):
    """Falha operacional esperada; adapters futuros traduzem erros sem expor payload."""

    code = "CLASSIFICATION_FAILED"
    retryable = False

    def __init__(self) -> None:
        super().__init__(self.code)


class Classifier(Protocol):
    classifier_id: str
    version: str
    configuration_version: str
    task_version: str
    label_guide_version: str

    def classify(self, document: PreparedDocument) -> ClassificationResult: ...
