"""Avaliação própria e verificável, sem alterar contratos S31–S33."""

from dataclasses import asdict, dataclass
from typing import Any, Protocol

from aries.classification.contracts import ClassificationResult, PreparedReference
from aries.contracts import ContractError
from aries.extraction.contracts import ExtractionResult
from aries.preprocessing import PreparedDocument
from aries.preprocessing.contracts import fingerprint
from aries.prioritization.policy import (
    LIMITATIONS,
    METHOD,
    STATES,
    VERSION,
    EventReview,
    TriageDecision,
    decide,
)
from aries.summarization.contracts import SummaryResult


@dataclass(frozen=True)
class PriorityAssessment:
    prepared: PreparedReference
    classification_sha256: str
    extraction_sha256: str
    summary_sha256: str
    decision: TriageDecision
    method: str = METHOD
    version: str = VERSION
    limitations: tuple[str, ...] = LIMITATIONS
    schema_version: str = "priority-assessment-v1"

    def __post_init__(self) -> None:
        if type(
            self.decision.review_priority
        ) is not int or self.decision.review_priority not in range(3):
            raise ContractError("priority: score inválido")

    @property
    def state(self) -> str:
        return STATES[self.decision.review_priority]

    @property
    def result_id(self) -> str:
        return fingerprint(
            [
                asdict(self.prepared),
                self.classification_sha256,
                self.extraction_sha256,
                self.summary_sha256,
                self.method,
                self.version,
            ]
        )

    def to_mapping(self) -> dict[str, Any]:
        value = asdict(self)
        value.update(
            state=self.state,
            signal_candidate=self.decision.review_priority > 0,
            requires_human_review=self.decision.review_priority > 0,
            alert_authorized=False,
            result_id=self.result_id,
        )
        value["result_sha256"] = fingerprint(value)
        return value

    @classmethod
    def from_mapping(cls, value: dict[str, Any]) -> "PriorityAssessment":
        try:
            d = value["decision"]
            result = cls(
                PreparedReference.from_mapping(value["prepared"]),
                value["classification_sha256"],
                value["extraction_sha256"],
                value["summary_sha256"],
                TriageDecision(
                    d["review_priority"],
                    tuple(d["mention_ids"]),
                    tuple(EventReview(**e) for e in d["event_reviews"]),
                    d["reason_code"],
                ),
                value["method"],
                value["version"],
                tuple(value["limitations"]),
                value["schema_version"],
            )
            if fingerprint(result.to_mapping()) != fingerprint(value):
                raise ContractError("priority: schema/hash divergente")
            return result
        except (TypeError, KeyError, ValueError) as error:
            raise ContractError("priority: contrato inválido") from error

    def validate(
        self,
        document: PreparedDocument,
        classification: ClassificationResult,
        extraction: ExtractionResult,
        summary: SummaryResult,
        *,
        authorized: bool,
    ) -> None:
        if authorized is not True:
            raise ContractError("priority: direitos insuficientes")
        self.prepared.validate(document)
        summary.validate(document, classification, extraction, authorized=True)
        if (
            self.schema_version != "priority-assessment-v1"
            or (self.method, self.version) != (METHOD, VERSION)
            or self.limitations != LIMITATIONS
            or self.classification_sha256 != classification.result_sha256
            or self.extraction_sha256 != extraction.to_mapping()["result_sha256"]
            or self.summary_sha256 != summary.to_mapping()["result_sha256"]
            or self.decision != decide(extraction)
        ):
            raise ContractError("priority: referência/política divergente")


class PrioritizationError(RuntimeError):
    """Falha operacional explicitamente distinta do score zero."""


class Prioritizer(Protocol):
    method: str
    version: str

    def assess(
        self,
        document: PreparedDocument,
        classification: ClassificationResult,
        extraction: ExtractionResult,
        summary: SummaryResult,
        *,
        authorized: bool,
    ) -> PriorityAssessment: ...
