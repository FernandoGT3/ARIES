"""Contrato próprio com referências verificáveis aos resultados anteriores."""

from dataclasses import asdict, dataclass
from typing import Any, Protocol

from aries.classification.contracts import ClassificationResult, EvidenceSpan, PreparedReference
from aries.contracts import ContractError
from aries.extraction.contracts import ExtractionResult
from aries.preprocessing import PreparedDocument
from aries.preprocessing.contracts import fingerprint

STATES = {
    "SUMMARIZED",
    "NO_SUITABLE_SENTENCE",
    "UNSUPPORTED_LANGUAGE",
    "TEXT_UNAVAILABLE",
    "TEXT_NOT_AUTHORIZED",
}
LIMITATIONS = (
    "EXTRACTIVE_NOT_SCIENTIFICALLY_VALIDATED",
    "CONTEXT_MAY_BE_OMITTED",
    "LEXICAL_MENTIONS_NOT_NORMALIZED",
    "CANDIDATE_EVENTS_NOT_CONFIRMED",
)


@dataclass(frozen=True)
class SummaryEvidence:
    text: str
    span: EvidenceSpan


@dataclass(frozen=True)
class SummaryResult:
    prepared: PreparedReference
    classification_sha256: str
    extraction_sha256: str
    method: str
    version: str
    status: str
    evidence: tuple[SummaryEvidence, ...]
    lexical_mention_ids: tuple[str, ...]
    candidate_event_ids: tuple[str, ...]
    limitations: tuple[str, ...] = LIMITATIONS
    schema_version: str = "summary-v1"

    @property
    def summary(self) -> str:
        return "\n\n".join(e.text for e in self.evidence)

    @property
    def result_id(self) -> str:
        return fingerprint(
            [
                asdict(self.prepared),
                self.classification_sha256,
                self.extraction_sha256,
                self.method,
                self.version,
            ]
        )

    def to_mapping(self) -> dict[str, Any]:
        value = asdict(self)
        value.update(summary=self.summary, result_id=self.result_id)
        value["result_sha256"] = fingerprint(value)
        return value

    @classmethod
    def from_mapping(cls, value: dict[str, Any]) -> "SummaryResult":
        try:
            result = cls(
                prepared=PreparedReference.from_mapping(value["prepared"]),
                classification_sha256=value["classification_sha256"],
                extraction_sha256=value["extraction_sha256"],
                method=value["method"],
                version=value["version"],
                status=value["status"],
                evidence=tuple(
                    SummaryEvidence(e["text"], EvidenceSpan.from_mapping(e["span"]))
                    for e in value["evidence"]
                ),
                lexical_mention_ids=tuple(value["lexical_mention_ids"]),
                candidate_event_ids=tuple(value["candidate_event_ids"]),
                limitations=tuple(value["limitations"]),
                schema_version=value["schema_version"],
            )
            if fingerprint(result.to_mapping()) != fingerprint(value):
                raise ContractError("summary: schema/hash divergente")
            return result
        except (KeyError, TypeError, ValueError) as error:
            raise ContractError("summary: contrato inválido") from error

    def validate(
        self,
        document: PreparedDocument,
        classification: ClassificationResult,
        extraction: ExtractionResult,
        *,
        authorized: bool,
    ) -> None:
        self.prepared.validate(document)
        extraction.validate(document, classification)
        if type(authorized) is not bool:
            raise ContractError("summary: autorização explícita obrigatória")
        if (
            self.schema_version != "summary-v1"
            or self.status not in STATES
            or not self.method
            or not self.version
            or self.classification_sha256 != classification.result_sha256
            or self.extraction_sha256 != extraction.to_mapping()["result_sha256"]
            or self.limitations != LIMITATIONS
        ):
            raise ContractError("summary: referência/estado/método inválido")
        if not authorized and self.status != "TEXT_NOT_AUTHORIZED":
            raise ContractError("summary: texto não autorizado")
        if authorized and self.status == "TEXT_NOT_AUTHORIZED":
            raise ContractError("summary: estado de direitos divergente")
        if authorized:
            has_text = bool(
                (document.prepared_text or "").strip() or (document.normalized_title or "").strip()
            )
            expected = (
                "TEXT_UNAVAILABLE"
                if not has_text
                else "UNSUPPORTED_LANGUAGE"
                if document.language not in {"en", "eng"}
                else None
            )
            if (expected is not None and self.status != expected) or (
                expected is None and self.status in {"TEXT_UNAVAILABLE", "UNSUPPORTED_LANGUAGE"}
            ):
                raise ContractError("summary: disponibilidade/idioma divergente")
        if (
            bool(self.evidence) != (self.status == "SUMMARIZED")
            or len(self.evidence) > 3
            or len(self.summary) > 1200
        ):
            raise ContractError("summary: evidência/orçamento divergente")
        seen = set()
        last_end: dict[str, int] = {}
        for e in self.evidence:
            e.span.validate(document)
            if e.span.start < last_end.get(e.span.field, 0):
                raise ContractError("summary: sobreposição/ordem divergente")
            last_end[e.span.field] = e.span.end
            text = getattr(document, e.span.field)
            if not e.text or e.text != text[e.span.start : e.span.end] or e.text.casefold() in seen:
                raise ContractError("summary: trecho inválido/duplicado")
            seen.add(e.text.casefold())

        def covered(span: EvidenceSpan) -> bool:
            return any(
                e.span.field == span.field and e.span.start <= span.start < span.end <= e.span.end
                for e in self.evidence
            )

        if self.lexical_mention_ids != tuple(
            m.mention_id for m in extraction.mentions if covered(m.evidence)
        ) or self.candidate_event_ids != tuple(
            e.event_id for e in extraction.events if covered(e.evidence)
        ):
            raise ContractError("summary: relação lexical/candidata sem suporte")


class SummarizationError(RuntimeError):
    """Falha operacional, distinta de ausência de sentença."""


class Summarizer(Protocol):
    method: str
    version: str

    def summarize(
        self,
        document: PreparedDocument,
        classification: ClassificationResult,
        extraction: ExtractionResult,
        *,
        authorized: bool,
    ) -> SummaryResult: ...
