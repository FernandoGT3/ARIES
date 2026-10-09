"""Contratos próprios; referências S11/S12 permanecem inalteradas."""

from dataclasses import asdict, dataclass
from typing import Any, Protocol

from aries.classification.contracts import ClassificationResult, EvidenceSpan, PreparedReference
from aries.contracts import ContractError
from aries.preprocessing import PreparedDocument
from aries.preprocessing.contracts import fingerprint

CATEGORIES = {"microorganism", "antimicrobial", "resistance", "one_health", "location", "date"}


@dataclass(frozen=True)
class Mention:
    mention_id: str
    category: str
    text: str
    evidence: EvidenceSpan
    normalized: str | None
    rule_id: str


@dataclass(frozen=True)
class CandidateEvent:
    event_id: str
    event_type: str
    text: str
    evidence: EvidenceSpan
    mention_ids: tuple[str, ...]
    location_id: str | None
    date_id: str | None
    negation: str
    uncertainty: str
    rule_id: str
    state: str = "TEXTUAL_CANDIDATE_NOT_CONFIRMED"


@dataclass(frozen=True)
class ExtractionResult:
    prepared: PreparedReference
    classification_sha256: str
    method: str
    version: str
    mentions: tuple[Mention, ...]
    events: tuple[CandidateEvent, ...]
    schema_version: str = "extraction-v1"

    @property
    def state(self) -> str:
        return "SUPPORTED_EXTRACTION" if self.mentions or self.events else "NO_SUPPORTED_EXTRACTION"

    def to_mapping(self) -> dict[str, Any]:
        value = asdict(self)
        value["state"] = self.state
        value["result_sha256"] = fingerprint(value)
        return value

    @classmethod
    def from_mapping(cls, value: dict[str, Any]) -> "ExtractionResult":
        try:
            result = cls(
                prepared=PreparedReference.from_mapping(value["prepared"]),
                classification_sha256=value["classification_sha256"],
                method=value["method"],
                version=value["version"],
                mentions=tuple(
                    Mention(**{**m, "evidence": EvidenceSpan.from_mapping(m["evidence"])})
                    for m in value["mentions"]
                ),
                events=tuple(
                    CandidateEvent(
                        **{
                            **e,
                            "evidence": EvidenceSpan.from_mapping(e["evidence"]),
                            "mention_ids": tuple(e["mention_ids"]),
                        }
                    )
                    for e in value["events"]
                ),
                schema_version=value["schema_version"],
            )
            if fingerprint(result.to_mapping()) != fingerprint(value):
                raise ContractError("extraction: schema/hash divergente")
            return result
        except (KeyError, TypeError, ValueError) as error:
            raise ContractError("extraction: contrato inválido") from error

    def validate(self, document: PreparedDocument, classification: ClassificationResult) -> None:
        self.prepared.validate(document)
        classification.validate(document)
        if (
            self.schema_version != "extraction-v1"
            or self.classification_sha256 != classification.result_sha256
        ):
            raise ContractError("extraction: classificação/schema divergente")
        if not self.method or not self.version:
            raise ContractError("extraction: método ausente")
        ids: dict[str, Mention] = {}
        for m in self.mentions:
            self._span(document, m.evidence, m.text)
            if (
                m.category not in CATEGORIES
                or not m.rule_id
                or (m.normalized is not None and not isinstance(m.normalized, str))
            ):
                raise ContractError("extraction: menção inválida")
            expected = fingerprint(
                [
                    self.prepared.snapshot_sha256,
                    self.method,
                    self.version,
                    m.category,
                    asdict(m.evidence),
                    m.rule_id,
                ]
            )
            if m.mention_id != expected or m.mention_id in ids:
                raise ContractError("extraction: identidade duplicada/divergente")
            ids[m.mention_id] = m
        event_ids = set()
        for e in self.events:
            self._span(document, e.evidence, e.text)
            if e.state != "TEXTUAL_CANDIDATE_NOT_CONFIRMED" or e.event_type not in {
                "outbreak",
                "resistance_detection",
                "surveillance",
            }:
                raise ContractError("extraction: evento inválido")
            if e.negation not in {"explicit", "not_detected"} or e.uncertainty not in {
                "explicit",
                "not_detected",
            }:
                raise ContractError("extraction: qualificador inválido")
            if not e.mention_ids or len(set(e.mention_ids)) != len(e.mention_ids):
                raise ContractError("extraction: relações inválidas")
            for mid in e.mention_ids:
                linked = ids.get(mid)
                if (
                    linked is None
                    or linked.evidence.field != e.evidence.field
                    or not e.evidence.start
                    <= linked.evidence.start
                    < linked.evidence.end
                    <= e.evidence.end
                ):
                    raise ContractError("extraction: relação sem evidência local")
            for attribute_id, category in ((e.location_id, "location"), (e.date_id, "date")):
                if attribute_id is not None and (
                    attribute_id not in e.mention_ids or ids[attribute_id].category != category
                ):
                    raise ContractError("extraction: atributo sem suporte")
            expected = fingerprint(
                [
                    self.prepared.snapshot_sha256,
                    self.method,
                    self.version,
                    e.rule_id,
                    asdict(e.evidence),
                ]
            )
            if e.event_id != expected or e.event_id in event_ids:
                raise ContractError("extraction: identidade de evento divergente")
            event_ids.add(e.event_id)

    @staticmethod
    def _span(document: PreparedDocument, span: EvidenceSpan, text: str) -> None:
        span.validate(document)
        field = getattr(document, span.field)
        if not text or field[span.start : span.end] != text:
            raise ContractError("extraction: texto não corresponde ao span")


class ExtractionError(RuntimeError):
    """Falha operacional tipada; nunca equivale a ausência de menções."""


class Extractor(Protocol):
    method: str
    version: str

    def extract(
        self, document: PreparedDocument, classification: ClassificationResult
    ) -> ExtractionResult: ...
