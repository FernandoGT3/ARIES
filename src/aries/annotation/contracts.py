"""Contratos P4-01B: candidatos e decisões individuais, separados do corpus avaliado."""

import re
from dataclasses import asdict, dataclass, fields
from datetime import datetime
from typing import Any, Mapping

from aries.classification.contracts import (
    GUIDE_VERSION,
    TASK_VERSION,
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
from aries.preprocessing.contracts import fingerprint

PROTOCOL_VERSION = "relevance-annotation-v1"
GOVERNANCE = {
    "redistribution_unknown",
    "allowed_internal",
    "redistributable",
    "restricted",
    "excluded",
}


def identifier(value: object) -> None:
    """Código opaco, nunca email; atribuição de pseudônimo continua humana."""
    if not isinstance(value, str) or not re.fullmatch(r"[A-Za-z][A-Za-z0-9._-]{0,63}", value):
        raise ContractError("annotation: código pseudônimo/opaco obrigatório")


def versions(task: object, guide: object, protocol: object) -> None:
    if (task, guide, protocol) != (TASK_VERSION, GUIDE_VERSION, PROTOCOL_VERSION):
        raise ContractError("annotation: tarefa/guia/protocolo não suportado")


def choice(value: object, allowed: set[str]) -> None:
    if not isinstance(value, str) or value not in allowed:
        raise ContractError("annotation: estado não suportado")


def positive(value: object) -> None:
    if type(value) is not int or value < 1:
        raise ContractError("annotation: inteiro positivo obrigatório")


@dataclass(frozen=True, kw_only=True)
class CandidateExample:
    example_id: str
    prepared: PreparedReference
    source_id: str
    language: str | None
    group_id: str | None
    selection_reason: str
    governance_status: str
    governance_reference: str | None
    attribution: str | None
    annotation_status: str = "candidate"

    def __post_init__(self) -> None:
        identifier(self.example_id)
        identifier(self.source_id)
        if not isinstance(self.prepared, PreparedReference):
            raise ContractError("candidate: referência obrigatória")
        _text("language", self.language, optional=True)
        if self.group_id is not None:
            identifier(self.group_id)
        _text("selection_reason", self.selection_reason)
        choice(self.governance_status, GOVERNANCE)
        choice(self.annotation_status, {"candidate"})
        if self.governance_reference is not None:
            identifier(self.governance_reference)
        _text("attribution", self.attribution, optional=True)
        if self.governance_status in {"allowed_internal", "redistributable"}:
            _text("governance_reference", self.governance_reference)
        if self.governance_status == "redistributable":
            _text("attribution", self.attribution)

    @classmethod
    def from_mapping(cls, data: object) -> "CandidateExample":
        values = object_fields(data, {field.name for field in fields(cls)})
        values["prepared"] = PreparedReference.from_mapping(values["prepared"])
        return cls(**values)


@dataclass(frozen=True, kw_only=True)
class CandidateManifest:
    corpus_id: str
    corpus_version: str
    provenance: str
    examples: tuple[CandidateExample, ...]
    target_sample_size: int | None = None
    sampling_rationale: str | None = None
    class_balance_strategy: str | None = None
    task_version: str = TASK_VERSION
    label_guide_version: str = GUIDE_VERSION
    annotation_protocol_version: str = PROTOCOL_VERSION
    schema_version: str = "corpus-manifest-v1"

    def __post_init__(self) -> None:
        identifier(self.corpus_id)
        identifier(self.corpus_version)
        choice(self.provenance, {"synthetic", "human"})
        versions(self.task_version, self.label_guide_version, self.annotation_protocol_version)
        if self.schema_version != "corpus-manifest-v1":
            raise ContractError("candidate: schema não suportado")
        if self.target_sample_size is not None:
            positive(self.target_sample_size)
            _text("sampling_rationale", self.sampling_rationale)
        _text("sampling_rationale", self.sampling_rationale, optional=True)
        _text("class_balance_strategy", self.class_balance_strategy, optional=True)
        if (
            not isinstance(self.examples, tuple)
            or not self.examples
            or any(not isinstance(item, CandidateExample) for item in self.examples)
        ):
            raise ContractError("candidate: exemplos obrigatórios")
        if len({item.example_id for item in self.examples}) != len(self.examples) or len(
            {item.prepared.prepared_id for item in self.examples}
        ) != len(self.examples):
            raise ContractError("candidate: exemplo/referência duplicada")

    def validate(self, documents: Mapping[str, PreparedDocument]) -> None:
        for item in self.examples:
            document = documents.get(item.prepared.prepared_id)
            if document is None:
                raise ContractError("candidate: snapshot ausente")
            item.prepared.validate(document)
            if document.language != item.language:
                raise ContractError("candidate: idioma diverge do snapshot")

    @property
    def manifest_sha256(self) -> str:
        return fingerprint(asdict(self))

    def to_mapping(self) -> dict[str, Any]:
        return {**asdict(self), "manifest_sha256": self.manifest_sha256}

    @classmethod
    def from_mapping(cls, data: object) -> "CandidateManifest":
        values = object_fields(data, {field.name for field in fields(cls)} | {"manifest_sha256"})
        checksum = values.pop("manifest_sha256")
        if not isinstance(values["examples"], list):
            raise ContractError("candidate: lista obrigatória")
        values["examples"] = tuple(
            CandidateExample.from_mapping(item) for item in values["examples"]
        )
        result = cls(**values)
        if checksum != result.manifest_sha256:
            raise ContractError("candidate: fingerprint divergente")
        return result


@dataclass(frozen=True, kw_only=True)
class HumanAnnotation:
    annotation_id: str
    example_id: str
    prepared: PreparedReference
    manifest_sha256: str
    annotator_id: str
    annotation_round: int
    status: str
    decision: str
    label: Label | None
    evidence: tuple[EvidenceSpan, ...]
    rationale: str | None
    created_at: datetime
    provenance: str
    task_version: str = TASK_VERSION
    label_guide_version: str = GUIDE_VERSION
    annotation_protocol_version: str = PROTOCOL_VERSION
    schema_version: str = "human-annotation-v1"

    def __post_init__(self) -> None:
        from aries.classification.contracts import digest

        for value in (self.annotation_id, self.example_id, self.annotator_id):
            identifier(value)
        digest(self.manifest_sha256)
        positive(self.annotation_round)
        choice(self.status, {"draft", "submitted"})
        choice(self.decision, {"labeled", "needs_review"})
        choice(self.provenance, {"synthetic", "human"})
        versions(self.task_version, self.label_guide_version, self.annotation_protocol_version)
        if (
            not isinstance(self.prepared, PreparedReference)
            or self.schema_version != "human-annotation-v1"
        ):
            raise ContractError("annotation: referência/schema inválido")
        validate_decision(self.decision, self.label, self.evidence, self.rationale)
        _instant("created_at", self.created_at)

    def to_mapping(self) -> dict[str, Any]:
        return {**asdict(self), "created_at": self.created_at.isoformat()}

    @classmethod
    def from_mapping(cls, data: object) -> "HumanAnnotation":
        values = object_fields(data, {field.name for field in fields(cls)})
        values["prepared"] = PreparedReference.from_mapping(values["prepared"])
        values["evidence"] = evidence_from_json(values["evidence"])
        values["created_at"] = instant_from_json(values["created_at"])
        try:
            values["label"] = Label(values["label"]) if values["label"] is not None else None
        except (ValueError, TypeError) as error:
            raise ContractError("annotation: label inválido") from error
        return cls(**values)


def validate_decision(
    decision: str, label: Label | None, evidence: tuple[EvidenceSpan, ...], rationale: str | None
) -> None:
    choice(decision, {"labeled", "needs_review"})
    validate_evidence(evidence)
    _text("rationale", rationale, optional=True)
    if rationale is not None and len(rationale) > 1000:
        raise ContractError("annotation: justificativa acima de 1000 caracteres")
    if decision == "labeled":
        if not isinstance(label, Label) or not evidence:
            raise ContractError("annotation: decisão exige label/evidência")
    elif label is not None or not rationale:
        raise ContractError("annotation: needs_review exige motivo, sem label")


@dataclass(frozen=True, kw_only=True)
class Adjudication:
    adjudication_id: str
    example_id: str
    prepared: PreparedReference
    manifest_sha256: str
    # Hashes das anotações integrais: mudar evidência/decisão/autor invalida o vínculo.
    annotation_sha256: tuple[str, ...]
    adjudicator_id: str
    decision: str
    label: Label | None
    evidence: tuple[EvidenceSpan, ...]
    rationale: str
    created_at: datetime
    provenance: str
    task_version: str = TASK_VERSION
    label_guide_version: str = GUIDE_VERSION
    annotation_protocol_version: str = PROTOCOL_VERSION
    schema_version: str = "adjudication-v1"

    def __post_init__(self) -> None:
        from aries.classification.contracts import digest

        for value in (self.adjudication_id, self.example_id, self.adjudicator_id):
            identifier(value)
        digest(self.manifest_sha256)
        if not isinstance(self.annotation_sha256, tuple) or not self.annotation_sha256:
            raise ContractError("adjudication: referências únicas obrigatórias")
        for value in self.annotation_sha256:
            digest(value)
        if len(set(self.annotation_sha256)) != len(self.annotation_sha256):
            raise ContractError("adjudication: referências duplicadas")
        choice(self.provenance, {"synthetic", "human"})
        versions(self.task_version, self.label_guide_version, self.annotation_protocol_version)
        if (
            not isinstance(self.prepared, PreparedReference)
            or self.schema_version != "adjudication-v1"
        ):
            raise ContractError("adjudication: referência/schema inválido")
        _text("rationale", self.rationale)
        validate_decision(self.decision, self.label, self.evidence, self.rationale)
        _instant("created_at", self.created_at)

    def to_mapping(self) -> dict[str, Any]:
        return {**asdict(self), "created_at": self.created_at.isoformat()}

    @classmethod
    def from_mapping(cls, data: object) -> "Adjudication":
        values = object_fields(data, {field.name for field in fields(cls)})
        values["prepared"] = PreparedReference.from_mapping(values["prepared"])
        values["evidence"] = evidence_from_json(values["evidence"])
        values["created_at"] = instant_from_json(values["created_at"])
        if not isinstance(values["annotation_sha256"], list):
            raise ContractError("adjudication: lista obrigatória")
        values["annotation_sha256"] = tuple(values["annotation_sha256"])
        try:
            values["label"] = Label(values["label"]) if values["label"] is not None else None
        except (ValueError, TypeError) as error:
            raise ContractError("adjudication: label inválido") from error
        return cls(**values)
