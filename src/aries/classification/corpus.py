"""Manifesto versionado, referências e validação de partições; não gera gold/splits."""

import json
import re
from dataclasses import asdict, dataclass, fields
from datetime import datetime
from enum import StrEnum
from pathlib import Path
from typing import Any, Mapping

from aries.classification.contracts import (
    EvidenceSpan,
    Label,
    PreparedReference,
    evidence_from_json,
    instant_from_json,
    object_fields,
    validate_evidence,
)
from aries.contracts import ContractError, _instant, _text
from aries.preprocessing import PreparedDocument


class AnnotationStatus(StrEnum):
    SYNTHETIC = "synthetic"
    DRAFT = "draft"
    NEEDS_REVIEW = "needs_review"
    ADJUDICATED = "adjudicated"


class Split(StrEnum):
    TRAIN = "train"
    VALIDATION = "validation"
    TEST = "test"


@dataclass(frozen=True, kw_only=True)
class LabeledExample:
    example_id: str
    prepared: PreparedReference
    label: Label | None
    evidence: tuple[EvidenceSpan, ...]
    rationale: str
    annotation_status: AnnotationStatus
    annotation_version: str
    annotator_id: str | None
    annotated_at: datetime
    task_version: str
    label_guide_version: str
    corpus_version: str
    provenance: str
    leakage_group_id: str
    split: Split | None = None

    def __post_init__(self) -> None:
        for name in (
            "example_id",
            "rationale",
            "annotation_version",
            "task_version",
            "label_guide_version",
            "corpus_version",
            "leakage_group_id",
        ):
            _text(name, getattr(self, name))
        if not isinstance(self.prepared, PreparedReference) or not isinstance(
            self.annotation_status, AnnotationStatus
        ):
            raise ContractError("annotation: referência/status inválido")
        if self.annotation_status == AnnotationStatus.NEEDS_REVIEW:
            if self.label is not None:
                raise ContractError("annotation: revisão pendente não é classe temática")
        elif not isinstance(self.label, Label) or not self.evidence:
            raise ContractError("annotation: rótulo/evidência obrigatórios")
        validate_evidence(self.evidence)
        if self.provenance == "synthetic":
            if (
                self.annotation_status
                not in {AnnotationStatus.SYNTHETIC, AnnotationStatus.NEEDS_REVIEW}
                or self.annotator_id is not None
            ):
                raise ContractError("annotation: fixture não representa anotação humana")
        elif self.provenance == "human":
            if (
                self.annotation_status == AnnotationStatus.SYNTHETIC
                or not isinstance(self.annotator_id, str)
                or not re.fullmatch(r"[A-Za-z0-9._-]{1,64}", self.annotator_id)
            ):
                raise ContractError("annotation: identificador humano pseudônimo obrigatório")
        else:
            raise ContractError("annotation: procedência inválida")
        if self.split is not None and not isinstance(self.split, Split):
            raise ContractError("split: valor inválido")
        _instant("annotated_at", self.annotated_at)

    def validate(self, document: PreparedDocument) -> None:
        self.prepared.validate(document)
        for span in self.evidence:
            span.validate(document)

    def to_mapping(self) -> dict[str, Any]:
        values = asdict(self)
        values["annotated_at"] = self.annotated_at.isoformat()
        return values

    @classmethod
    def from_mapping(cls, data: object) -> "LabeledExample":
        values = object_fields(data, {field.name for field in fields(cls)})
        try:
            values["prepared"] = PreparedReference.from_mapping(values["prepared"])
            values["evidence"] = evidence_from_json(values["evidence"])
            values["annotated_at"] = instant_from_json(values["annotated_at"])
            values["annotation_status"] = AnnotationStatus(values["annotation_status"])
            values["label"] = Label(values["label"]) if values["label"] is not None else None
            values["split"] = Split(values["split"]) if values["split"] is not None else None
            return cls(**values)
        except (ValueError, TypeError) as error:
            raise ContractError("annotation: contrato inválido") from error


@dataclass(frozen=True, kw_only=True)
class Corpus:
    corpus_id: str
    corpus_version: str
    task_version: str
    label_guide_version: str
    provenance: str
    examples: tuple[LabeledExample, ...]
    schema_version: str = "1"

    def __post_init__(self) -> None:
        for name in ("corpus_id", "corpus_version", "task_version", "label_guide_version"):
            _text(name, getattr(self, name))
        if (
            self.schema_version != "1"
            or not isinstance(self.provenance, str)
            or self.provenance not in {"synthetic", "human"}
        ):
            raise ContractError("corpus: schema/procedência inválido")
        if (
            not isinstance(self.examples, tuple)
            or not self.examples
            or any(not isinstance(item, LabeledExample) for item in self.examples)
        ):
            raise ContractError("corpus: exemplos obrigatórios")
        if len({item.example_id for item in self.examples}) != len(self.examples) or len(
            {item.prepared.prepared_id for item in self.examples}
        ) != len(self.examples):
            raise ContractError("corpus: exemplo/referência duplicada")
        for item in self.examples:
            if any(
                getattr(item, name) != getattr(self, name)
                for name in ("corpus_version", "task_version", "label_guide_version", "provenance")
            ):
                raise ContractError("corpus: versão/procedência inconsistente")
        assigned = [item.split is not None for item in self.examples]
        if any(assigned) and not all(assigned):
            raise ContractError("split: atribuição parcial inválida")

    def validate(self, documents: Mapping[str, PreparedDocument]) -> None:
        groups: dict[tuple[str, str], Split] = {}
        for item in self.examples:
            document = documents.get(item.prepared.prepared_id)
            if document is None:
                raise ContractError("corpus: snapshot preparado ausente")
            item.validate(document)
            if item.split is None:
                continue
            keys = [("identity", document.source_document_id), ("group", item.leakage_group_id)]
            if document.prepared_text:
                keys.append(("exact_text", document.content_sha256 or ""))
            for key in keys:
                if key in groups and groups[key] != item.split:
                    raise ContractError("split: identidade/texto/grupo cruza partições")
                groups[key] = item.split

    def to_mapping(self) -> dict[str, Any]:
        values = asdict(self)
        values["examples"] = [example.to_mapping() for example in self.examples]
        return values

    @classmethod
    def from_mapping(cls, data: object) -> "Corpus":
        values = object_fields(data, {field.name for field in fields(cls)})
        if not isinstance(values["examples"], list):
            raise ContractError("corpus: lista obrigatória")
        values["examples"] = tuple(LabeledExample.from_mapping(item) for item in values["examples"])
        return cls(**values)


def read_json(path: Path) -> Any:
    """Entrada local até 1 MiB; chaves duplicadas, NaN e erros são explícitos."""

    def unique(pairs: list[tuple[str, object]]) -> dict[str, object]:
        values: dict[str, object] = {}
        for key, value in pairs:
            if key in values:
                raise ContractError("json: chave duplicada")
            values[key] = value
        return values

    def invalid_constant(value: str) -> None:
        raise ContractError("json: número não finito")

    try:
        with path.open("rb") as handle:
            content = handle.read(1_048_577)
        if len(content) > 1_048_576:
            raise ContractError("json: limite de 1 MiB excedido")
        return json.loads(
            content.decode("utf-8"), object_pairs_hook=unique, parse_constant=invalid_constant
        )
    except (OSError, ValueError, RecursionError) as error:
        raise ContractError("input: JSON local inválido/inacessível") from error


def load_corpus(path: Path, documents: Mapping[str, PreparedDocument]) -> Corpus:
    corpus = Corpus.from_mapping(read_json(path))
    corpus.validate(documents)
    return corpus


def load_prepared_documents(path: Path) -> dict[str, PreparedDocument]:
    data = read_json(path)
    if not isinstance(data, list):
        raise ContractError("documents: lista obrigatória")
    documents: dict[str, PreparedDocument] = {}
    for entry in data:
        document = PreparedDocument.from_mapping(entry)
        if document.prepared_id in documents:
            raise ContractError("documents: referência duplicada")
        documents[document.prepared_id] = document
    return documents
