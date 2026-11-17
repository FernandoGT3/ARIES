"""A09-P1 — contrato consultivo versionado, estrito e independente do produtor.

Representa a prioridade ordinal S34 somente quando ela já existe em uma avaliação
canônica, e o encaminhamento consultivo nos demais casos. Não calcula risco, não
confirma eventos, não registra revisão humana a partir da recomendação e nunca
autoriza alertas. Nenhum texto documental é copiado: apenas identidades, hashes,
categorias, qualificadores e códigos.
"""

from __future__ import annotations

import re
from dataclasses import asdict, dataclass, fields
from typing import Any

from aries.classification.contracts import ClassificationResult
from aries.contracts import ContractError
from aries.extraction.contracts import ExtractionResult
from aries.preprocessing.contracts import fingerprint
from aries.prioritization.contracts import PriorityAssessment
from aries.summarization.contracts import SummaryResult

SCHEMA = "a09-consultative-assessment-v1"
METHOD = "a09-consultative-routing"
VERSION = "a09-p1-v1"

STAGES = ("A05", "A06", "A08")
#: Vocabulário alinhado ao desfecho descritivo S51 (`demo/s51/c1v2.outcome`), mais
#: ``VALID_PARTIAL`` (aceitação parcial registrada pela origem) e ``NOT_OBSERVED``.
VALID_OUTCOMES = frozenset({"VALID", "VALID_EMPTY", "VALID_PARTIAL"})
FAILURE_OUTCOMES = frozenset({"REJECTED", "OPERATIONAL_ERROR", "BLOCKED_BEFORE_SEND"})
NOT_EXECUTED_OUTCOMES = frozenset({"SKIPPED", "SKIPPED_NOT_FORWARDED", "SKIPPED_UPSTREAM_FAILURE"})
_COMMON = frozenset({"VALID", "NOT_OBSERVED"}) | FAILURE_OUTCOMES | NOT_EXECUTED_OUTCOMES
STAGE_OUTCOMES = {
    "A05": _COMMON | {"ABSTAINED"},
    "A06": _COMMON | {"VALID_EMPTY", "VALID_PARTIAL"},
    "A08": _COMMON,
}
MODALITIES = frozenset({"RULE_BASELINE", "GENERATIVE", "UNKNOWN"})
ROUTINGS = (
    "S34_COMPATIBLE",
    "NEEDS_HUMAN_REVIEW",
    "ABSTAINED",
    "NOT_RELEVANT",
    "INCOMPLETE",
    "PROCESSING_ERROR",
    "NOT_OBSERVED",
)
REVIEW_INDICATIONS = frozenset({"REQUIRED", "NOT_INDICATED", "NOT_DETERMINED"})
REVIEW_PERFORMED = frozenset({"NOT_OBSERVED", "RECORDED"})
REFERENCE_STATUSES = frozenset(
    {"AVAILABLE", "NOT_AVAILABLE", "AMBIGUOUS", "INCOMPATIBLE", "REDACTED"}
)
SUPPORT_STATUSES = frozenset(
    {"AVAILABLE", "PARTIALLY_AVAILABLE", "NOT_AVAILABLE", "REDACTED", "NOT_APPLICABLE"}
)
#: Único par extrator elegível à política S34 ``conservative-review/amr-evidence-v1``.
S34_EXTRACTION = ("rule-extractor", "limited-en-v1")

CODE = re.compile(r"[A-Z][A-Z0-9_]{0,79}")
_SHA256 = re.compile(r"[0-9a-f]{64}")
_LABEL = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]{0,63}")
_IDENTIFIER = re.compile(r"[A-Za-z0-9][A-Za-z0-9:._-]{0,127}")


def require(condition: bool, code: str) -> None:
    """Falha fechada com código estável; a mensagem nunca contém o valor recebido."""
    if not condition:
        raise ContractError(code)


def _sha(value: object) -> bool:
    return isinstance(value, str) and _SHA256.fullmatch(value) is not None


def nonblank(value: object) -> bool:
    return isinstance(value, str) and bool(value.strip()) and value == value.strip()


def _optional(value: object, pattern: re.Pattern[str]) -> bool:
    return value is None or (isinstance(value, str) and pattern.fullmatch(value) is not None)


# -- entradas ---------------------------------------------------------------


@dataclass(frozen=True)
class StageObservation:
    """Desfecho de uma etapa como registrado pela origem; nunca inferido aqui."""

    outcome: str
    reason_code: str | None = None

    def __post_init__(self) -> None:
        require(isinstance(self.outcome, str), "A09_STAGE_OUTCOME_INVALID")
        require(_optional(self.reason_code, CODE), "A09_STAGE_REASON_INVALID")


@dataclass(frozen=True)
class OriginRef:
    """Condição/modalidade de origem, quando conhecida, e hash opaco do artefato."""

    modality: str = "UNKNOWN"
    condition: str | None = None
    source_sha256: str | None = None

    def __post_init__(self) -> None:
        require(self.modality in MODALITIES, "A09_ORIGIN_MODALITY_INVALID")
        require(_optional(self.condition, _LABEL), "A09_ORIGIN_CONDITION_INVALID")
        require(self.source_sha256 is None or _sha(self.source_sha256), "A09_ORIGIN_HASH_INVALID")


@dataclass(frozen=True)
class EvidenceRef:
    """Evidência literal autorizada já projetada por outro componente (ex.: S50)."""

    evidence_id: str
    kind: str
    target_id: str
    extraction_sha256: str

    def __post_init__(self) -> None:
        require(
            isinstance(self.evidence_id, str)
            and _IDENTIFIER.fullmatch(self.evidence_id) is not None,
            "A09_EVIDENCE_ID_INVALID",
        )
        require(self.kind in {"mention", "event"}, "A09_EVIDENCE_KIND_INVALID")
        require(_sha(self.target_id) and _sha(self.extraction_sha256), "A09_EVIDENCE_LINK_INVALID")


@dataclass(frozen=True)
class EvidenceCatalog:
    """Catálogo de evidências exibíveis; ``redacted`` impede qualquer vínculo literal."""

    redacted: bool
    entries: tuple[EvidenceRef, ...] = ()

    def __post_init__(self) -> None:
        require(type(self.redacted) is bool, "A09_EVIDENCE_CATALOG_INVALID")
        require(
            isinstance(self.entries, tuple)
            and all(isinstance(e, EvidenceRef) for e in self.entries),
            "A09_EVIDENCE_CATALOG_INVALID",
        )
        require(not (self.redacted and self.entries), "A09_REDACTED_CATALOG_HAS_ENTRIES")
        ids = [e.evidence_id for e in self.entries]
        require(len(ids) == len(set(ids)), "A09_EVIDENCE_ID_DUPLICATED")


@dataclass(frozen=True)
class ReviewRecordRef:
    """Referência opaca a um registro externo de revisão humana (ex.: futuro S50-B).

    A09-P1 confere apenas formato e identidade documental; não autentica o registro,
    não lê S50-B e não o trata como validação humana científica nem como gold. A
    ligação autenticada com S50-B pertence a um incremento posterior.
    """

    record_id: str
    record_sha256: str
    document_id: str
    document_version: str

    def __post_init__(self) -> None:
        require(
            isinstance(self.record_id, str) and _IDENTIFIER.fullmatch(self.record_id) is not None,
            "A09_REVIEW_RECORD_INVALID",
        )
        require(_sha(self.record_sha256), "A09_REVIEW_RECORD_INVALID")
        require(
            nonblank(self.document_id) and nonblank(self.document_version),
            "A09_REVIEW_RECORD_INVALID",
        )


@dataclass(frozen=True)
class ConsultativeInput:
    """Entrada tipada: resultados canônicos já reabertos e desfechos registrados."""

    document_id: str
    document_version: str
    a05: StageObservation
    a06: StageObservation
    a08: StageObservation
    origin: OriginRef = OriginRef()
    classification: ClassificationResult | None = None
    extraction: ExtractionResult | None = None
    summary: SummaryResult | None = None
    s34_assessment: PriorityAssessment | None = None
    evidence: EvidenceCatalog | None = None
    review_record: ReviewRecordRef | None = None

    def stage(self, name: str) -> StageObservation:
        value: StageObservation = getattr(self, name.lower())
        return value


# -- saída ------------------------------------------------------------------


@dataclass(frozen=True)
class Criterion:
    code: str
    value: str


@dataclass(frozen=True)
class Reason:
    code: str
    stage: str | None
    description: str
    criteria: tuple[Criterion, ...]


@dataclass(frozen=True)
class Limitation:
    code: str
    description: str


@dataclass(frozen=True)
class StageRecord:
    stage: str
    outcome: str
    reason_code: str | None
    result_sha256: str | None
    method: str | None
    version: str | None


@dataclass(frozen=True)
class SupportReference:
    kind: str
    target_id: str
    category: str
    status: str
    evidence_id: str | None


@dataclass(frozen=True)
class EventQualifier:
    event_id: str
    event_type: str
    negation: str
    uncertainty: str
    candidate_state: str
    s34_reason_code: str | None


@dataclass(frozen=True)
class Support:
    status: str
    references: tuple[SupportReference, ...]
    events: tuple[EventQualifier, ...]


@dataclass(frozen=True)
class Review:
    indication: str
    performed: str
    record_id: str | None
    record_sha256: str | None


@dataclass(frozen=True)
class ConsultativeAssessment:
    """Avaliação consultiva A09-P1; ``alert_authorized`` é invariavelmente falso."""

    document_id: str
    document_version: str
    prepared_id: str | None
    snapshot_sha256: str | None
    origin: OriginRef
    upstream: tuple[StageRecord, ...]
    s34_assessment_sha256: str | None
    routing: str
    score: int | None
    score_method: str | None
    score_version: str | None
    reason: Reason
    limitations: tuple[Limitation, ...]
    support: Support
    review: Review
    method: str = METHOD
    version: str = VERSION
    schema_version: str = SCHEMA
    alert_authorized: bool = False

    def __post_init__(self) -> None:
        require(self.alert_authorized is False, "A09_ALERT_FORBIDDEN")
        require(
            (self.method, self.version, self.schema_version) == (METHOD, VERSION, SCHEMA),
            "A09_POLICY_VERSION_UNSUPPORTED",
        )
        require(
            nonblank(self.document_id) and nonblank(self.document_version), "A09_IDENTITY_INVALID"
        )
        require(self.routing in ROUTINGS, "A09_ROUTING_INVALID")
        require(
            self.score is None or (type(self.score) is int and self.score in range(3)),
            "A09_SCORE_INVALID",
        )
        # Score existe somente quando a política S34 foi comprovada; nunca por default.
        numeric = self.routing == "S34_COMPATIBLE"
        require(
            (self.score is not None) is numeric
            and (self.score_method is not None) is numeric
            and (self.score_version is not None) is numeric
            and (self.s34_assessment_sha256 is not None) is numeric,
            "A09_SCORE_NOT_ELIGIBLE",
        )
        require(
            tuple(r.stage for r in self.upstream) == STAGES
            and all(r.outcome in STAGE_OUTCOMES[r.stage] for r in self.upstream),
            "A09_UPSTREAM_INVALID",
        )
        require(CODE.fullmatch(self.reason.code) is not None, "A09_REASON_INVALID")
        require(bool(self.reason.description), "A09_REASON_INVALID")
        require(self.support.status in SUPPORT_STATUSES, "A09_SUPPORT_INVALID")
        require(
            all(r.status in REFERENCE_STATUSES for r in self.support.references),
            "A09_SUPPORT_INVALID",
        )
        require(
            all(
                e.candidate_state == "TEXTUAL_CANDIDATE_NOT_CONFIRMED" for e in self.support.events
            ),
            "A09_EVENT_PROMOTED",
        )
        require(self.review.indication in REVIEW_INDICATIONS, "A09_REVIEW_INVALID")
        recorded = self.review.performed == "RECORDED"
        require(
            self.review.performed in REVIEW_PERFORMED
            and (self.review.record_id is not None) is recorded
            and (self.review.record_sha256 is not None) is recorded,
            "A09_REVIEW_INVALID",
        )

    @property
    def assessment_id(self) -> str:
        """Identidade lógica: mesma entrada e versão da política, mesma identidade."""
        return fingerprint(
            [
                self.document_id,
                self.document_version,
                self.prepared_id,
                self.snapshot_sha256,
                asdict(self.origin),
                [asdict(r) for r in self.upstream],
                self.s34_assessment_sha256,
                self.method,
                self.version,
            ]
        )

    def to_mapping(self) -> dict[str, Any]:
        value = asdict(self)
        value["assessment_id"] = self.assessment_id
        value["result_sha256"] = fingerprint(value)
        return value

    @classmethod
    def from_mapping(cls, value: object) -> ConsultativeAssessment:
        """Reabre a representação selada; qualquer divergência falha fechada."""
        try:
            require(isinstance(value, dict), "A09_CONTRACT_INVALID")
            assert isinstance(value, dict)
            expected = {f.name for f in fields(cls)} | {"assessment_id", "result_sha256"}
            require(set(value) == expected, "A09_CONTRACT_INVALID")
            data = dict(value)
            data.pop("assessment_id")
            data.pop("result_sha256")
            reason = data["reason"]
            support = data["support"]
            data.update(
                origin=OriginRef(**data["origin"]),
                upstream=tuple(StageRecord(**r) for r in data["upstream"]),
                reason=Reason(
                    **{
                        **reason,
                        "criteria": tuple(Criterion(**c) for c in reason["criteria"]),
                    }
                ),
                limitations=tuple(Limitation(**x) for x in data["limitations"]),
                support=Support(
                    support["status"],
                    tuple(SupportReference(**r) for r in support["references"]),
                    tuple(EventQualifier(**e) for e in support["events"]),
                ),
                review=Review(**data["review"]),
            )
            result = cls(**data)
        except (KeyError, TypeError, AttributeError) as error:
            raise ContractError("A09_CONTRACT_INVALID") from error
        require(fingerprint(result.to_mapping()) == fingerprint(value), "A09_SEAL_MISMATCH")
        return result
