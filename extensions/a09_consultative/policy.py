"""A09-P1 — política consultiva determinística ``a09-consultative-routing/a09-p1-v1``.

Regras R1–R10 do incremento A09-P1. A política:

- preserva uma avaliação S34 canônica e íntegra, sem chamar ``decide()``/``assess()``;
- encaminha extrações de métodos sem política numérica validada com ``score=None``;
- distingue abstenção, irrelevância, incompletude, falha e ausência de observação;
- vincula referências somente por identidade exata, sem reconstrução textual;
- nunca declara revisão realizada sem registro externo e nunca autoriza alertas.

Descrições vêm de um catálogo fixo; nenhuma justificativa é gerada por modelo.
"""

from __future__ import annotations

from aries.classification.contracts import (
    ClassificationResult,
    Decision,
    Label,
    PreparedReference,
)
from aries.extraction.contracts import ExtractionResult
from aries.prioritization.contracts import PriorityAssessment
from aries.prioritization.policy import LIMITATIONS as S34_LIMITATIONS
from aries.prioritization.policy import METHOD as S34_METHOD
from aries.prioritization.policy import VERSION as S34_VERSION
from aries.summarization.contracts import SummaryResult

from .contracts import (
    FAILURE_OUTCOMES,
    NOT_EXECUTED_OUTCOMES,
    S34_EXTRACTION,
    STAGE_OUTCOMES,
    STAGES,
    VALID_OUTCOMES,
    ConsultativeAssessment,
    ConsultativeInput,
    Criterion,
    EventQualifier,
    EvidenceCatalog,
    Limitation,
    OriginRef,
    Reason,
    Review,
    ReviewRecordRef,
    StageObservation,
    StageRecord,
    Support,
    SupportReference,
    nonblank,
    require,
)

#: Motivos estáveis → descrição para pesquisadores (pt-BR). Mudança de texto exige
#: nova versão da política, pois a descrição integra a representação selada.
REASONS = {
    "S34_REVIEW_PRIORITY_PRESERVED": (
        "Prioridade ordinal S34 preservada de uma avaliação canônica, íntegra e vinculada "
        "às etapas informadas; a pontuação não foi recalculada."
    ),
    "EXTRACTION_POLICY_NOT_VALIDATED": (
        "Extração estruturalmente válida de um método sem política numérica validada; "
        "encaminhada para apreciação humana sem score."
    ),
    "CLASSIFICATION_ABSTAINED": (
        "O A05 absteve-se de classificar; a pertinência permanece indeterminada e "
        "depende de apreciação humana."
    ),
    "CLASSIFIED_IRRELEVANT": (
        "O A05 classificou o documento como irrelevante; isso não comprova ausência de "
        "AMR nem de eventos."
    ),
    "GENERATIVE_EXTRACTION_EMPTY": (
        "O A06 é estruturalmente válido, mas não contém menções nem eventos; ausência de "
        "evidência reconhecida não comprova ausência de AMR."
    ),
    "S34_ASSESSMENT_NOT_PROVIDED": (
        "A extração é elegível à política S34, mas nenhuma avaliação S34 canônica foi "
        "fornecida; esta política não calcula a pontuação."
    ),
    "STAGE_NOT_EXECUTED": (
        "Uma etapa necessária não foi executada segundo a origem; a avaliação está "
        "incompleta e não equivale a resultado negativo."
    ),
    "STAGE_NOT_OBSERVED": (
        "Não há registro observado de uma etapa necessária; a avaliação está incompleta."
    ),
    "CONTRACT_REJECTED": (
        "A resposta da etapa foi rejeitada pelo contrato; trata-se de falha técnica, não "
        "de resultado negativo."
    ),
    "OPERATIONAL_ERROR": ("Erro operacional na etapa; não existe observação utilizável do agente."),
    "BLOCKED_BEFORE_SEND": (
        "A etapa foi bloqueada antes do envio; não existe observação do agente."
    ),
    "NOT_OBSERVED": "Nenhum resultado do A05 foi observado para o documento.",
}

LIMITATIONS = {
    "CONSULTATIVE_NOT_HEALTH_RISK": (
        "Encaminhamento consultivo de revisão; não estima risco epidemiológico nem confirma surtos."
    ),
    "STRUCTURAL_VALIDITY_NOT_SCIENTIFIC_ACCURACY": (
        "Validade estrutural das etapas não implica correção ou completude científica."
    ),
    "REVIEW_INDICATION_NOT_REVIEW_PERFORMED": (
        "Revisão indicada não equivale a revisão realizada."
    ),
    "ORIGIN_MODALITY_UNKNOWN": "A modalidade da condição de origem não foi informada.",
    # Limitações S34 preservadas da avaliação persistida.
    "EXPERIMENTAL_REVIEW_PRIORITY_NOT_HEALTH_RISK": (
        "S34: prioridade experimental de revisão, não risco sanitário."
    ),
    "LEXICAL_ABSENCE_NOT_AMR_ABSENCE": ("S34: ausência lexical não comprova ausência de AMR."),
    "LEXICAL_MENTIONS_NOT_NORMALIZED": "S34: menções lexicais não normalizadas.",
    "LIMITED_ENGLISH_GRAMMAR_AND_CROSS_SENTENCE_CONTEXT": (
        "S34: gramática limitada ao inglês e sem contexto entre frases."
    ),
    "REPEATED_MENTIONS_NOT_INDEPENDENT_EVIDENCE": (
        "S34: menções repetidas não são evidências independentes."
    ),
    "CANDIDATE_EVENTS_NOT_CONFIRMED": (
        "Eventos são candidatos textuais, não ocorrências epidemiológicas confirmadas."
    ),
    "HUMAN_VALIDATION_NOT_PERFORMED": "S34: validação humana não realizada.",
    # Limitações próprias do encaminhamento sem score.
    "GENERATIVE_SCORE_NOT_VALIDATED": (
        "Não há política numérica validada para este método de extração; score nulo "
        "não significa prioridade zero."
    ),
    "QUALIFIERS_AS_RECORDED_NOT_REVERIFIED": (
        "Negação e incerteza são preservadas como registradas pela origem, sem "
        "reverificação pela gramática S34."
    ),
    "EMPTY_EXTRACTION_NOT_AMR_ABSENCE": ("Extração vazia não comprova ausência de AMR."),
    "PARTIAL_EXTRACTION_RECORDED": (
        "A origem registrou aceitação parcial do A06; elementos descartados não são "
        "restaurados nem inferidos."
    ),
    "SUMMARY_NOT_AVAILABLE": (
        "O resumo A08 não está disponível; o encaminhamento usa somente o A06."
    ),
    "IRRELEVANCE_NOT_AMR_ABSENCE": ("Classificação como irrelevante não comprova ausência de AMR."),
    "ABSTENTION_NOT_NEGATIVE_RESULT": "Abstenção não equivale a resultado negativo.",
    "INCOMPLETE_NOT_NEGATIVE_RESULT": (
        "Processamento incompleto não equivale a resultado negativo."
    ),
    "FAILURE_NOT_NEGATIVE_RESULT": "Falha técnica não equivale a resultado negativo.",
    "SUPPORT_NOT_FULLY_AVAILABLE": (
        "Parte das referências não possui evidência literal disponível; nenhuma foi "
        "reconstruída por busca textual."
    ),
    "SUPPORT_REDACTED": "A exibição das evidências literais não está autorizada.",
    "REVIEW_RECORD_NOT_SCIENTIFIC_VALIDATION": (
        "O registro de revisão é referenciado só por identidade e hash, sem verificação de "
        "autenticidade nesta versão; não equivale a validação humana científica nem a "
        "referência gold."
    ),
}
_BASE = (
    "CONSULTATIVE_NOT_HEALTH_RISK",
    "STRUCTURAL_VALIDITY_NOT_SCIENTIFIC_ACCURACY",
    "REVIEW_INDICATION_NOT_REVIEW_PERFORMED",
)
_FAILURE_REASON = {
    "REJECTED": "CONTRACT_REJECTED",
    "OPERATIONAL_ERROR": "OPERATIONAL_ERROR",
    "BLOCKED_BEFORE_SEND": "BLOCKED_BEFORE_SEND",
}
_STAGE_ATTR = {"A05": "classification", "A06": "extraction", "A08": "summary"}


class _Routing:
    """Resultado intermediário da decisão; sem score salvo no caminho S34."""

    def __init__(
        self,
        routing: str,
        code: str,
        stage: str | None,
        review: str,
        limitations: tuple[str, ...] = (),
    ) -> None:
        self.routing, self.code, self.stage = routing, code, stage
        self.review, self.limitations = review, limitations


Result = ClassificationResult | ExtractionResult | SummaryResult | PriorityAssessment


def _hash(value: Result | None) -> str | None:
    """Hash selado do resultado canônico, como cada contrato existente o define."""
    if value is None:
        return None
    if isinstance(value, ClassificationResult):
        return value.result_sha256
    digest: str = value.to_mapping()["result_sha256"]
    return digest


def _method(value: Result | None) -> tuple[str | None, str | None]:
    if value is None:
        return None, None
    if isinstance(value, ClassificationResult):
        return value.classifier_id, value.classifier_version
    return value.method, value.version


def _validate(item: ConsultativeInput) -> PreparedReference | None:
    """R8: tipos, identidade, sequência, hashes e modalidade; falha fechada."""
    require(isinstance(item, ConsultativeInput), "A09_INPUT_INVALID")
    require(nonblank(item.document_id) and nonblank(item.document_version), "A09_IDENTITY_INVALID")
    for attribute, kind in (
        ("origin", OriginRef),
        ("classification", ClassificationResult),
        ("extraction", ExtractionResult),
        ("summary", SummaryResult),
        ("s34_assessment", PriorityAssessment),
        ("evidence", EvidenceCatalog),
        ("review_record", ReviewRecordRef),
    ):
        value = getattr(item, attribute)
        require(
            isinstance(value, kind) or (value is None and attribute != "origin"),
            "A09_INPUT_INVALID",
        )
    for name in STAGES:
        observation = item.stage(name)
        require(isinstance(observation, StageObservation), "A09_INPUT_INVALID")
        require(observation.outcome in STAGE_OUTCOMES[name], "A09_STAGE_OUTCOME_INVALID")
        result = getattr(item, _STAGE_ATTR[name])
        if observation.outcome in VALID_OUTCOMES:
            require(result is not None, "A09_STAGE_RESULT_MISSING")
        elif not (name == "A05" and observation.outcome == "ABSTAINED"):
            # Falhas, etapas não executadas e não observadas não carregam resultado.
            require(result is None, "A09_STAGE_RESULT_UNEXPECTED")
    c, e, s = item.classification, item.extraction, item.summary
    if c is not None:
        abstained = item.a05.outcome == "ABSTAINED"
        require(
            (c.decision == Decision.ABSTAINED) is abstained, "A09_CLASSIFICATION_OUTCOME_MISMATCH"
        )
    relevant = item.a05.outcome == "VALID" and c is not None and c.label == Label.RELEVANT
    downstream_allowed = NOT_EXECUTED_OUTCOMES | {"NOT_OBSERVED"}
    if not relevant:
        require(
            item.a06.outcome in downstream_allowed and item.a08.outcome in downstream_allowed,
            "A09_STAGE_SEQUENCE_INCONSISTENT",
        )
    else:
        require(item.a06.outcome != "SKIPPED_NOT_FORWARDED", "A09_STAGE_SEQUENCE_INCONSISTENT")
    if item.a06.outcome not in VALID_OUTCOMES:
        require(item.a08.outcome in downstream_allowed, "A09_STAGE_SEQUENCE_INCONSISTENT")
    if e is not None:
        empty = not e.mentions and not e.events
        if item.a06.outcome == "VALID_EMPTY":
            require(empty, "A09_EXTRACTION_OUTCOME_MISMATCH")
        if item.a06.outcome == "VALID_PARTIAL":
            require(not empty, "A09_EXTRACTION_OUTCOME_MISMATCH")
        require(
            c is not None and e.classification_sha256 == c.result_sha256, "A09_UPSTREAM_MISMATCH"
        )
        rule = (e.method, e.version) == S34_EXTRACTION
        require(
            not (rule and item.origin.modality == "GENERATIVE")
            and not (not rule and item.origin.modality == "RULE_BASELINE"),
            "A09_ORIGIN_MODALITY_MISMATCH",
        )
        # Aceitação parcial é registro de validadores generativos, não da gramática S34.
        require(not (rule and item.a06.outcome == "VALID_PARTIAL"), "A09_PARTIAL_NOT_S34")
    if s is not None:
        require(
            c is not None
            and e is not None
            and s.classification_sha256 == c.result_sha256
            and s.extraction_sha256 == _hash(e),
            "A09_UPSTREAM_MISMATCH",
        )
    prepared: PreparedReference | None = None
    for result in (c, e, s, item.s34_assessment):
        if result is None:
            continue
        reference = result.prepared
        require(
            (reference.source_document_id, reference.source_document_version)
            == (item.document_id, item.document_version),
            "A09_IDENTITY_MISMATCH",
        )
        require(prepared is None or reference == prepared, "A09_PREPARED_MISMATCH")
        prepared = reference
    if item.s34_assessment is not None:
        _validate_s34(item)
    if item.review_record is not None:
        require(
            (item.review_record.document_id, item.review_record.document_version)
            == (item.document_id, item.document_version),
            "A09_REVIEW_RECORD_MISMATCH",
        )
    return prepared


def _validate_s34(item: ConsultativeInput) -> None:
    """R1/R8: verifica vínculos da avaliação persistida sem recalcular a decisão."""
    assessment, e = item.s34_assessment, item.extraction
    assert assessment is not None
    require(
        e is not None and (e.method, e.version) == S34_EXTRACTION,
        "A09_EXPERIMENTAL_SCORE_FORBIDDEN",
    )
    assert e is not None
    require(
        assessment.schema_version == "priority-assessment-v1"
        and (assessment.method, assessment.version) == (S34_METHOD, S34_VERSION)
        and assessment.limitations == S34_LIMITATIONS,
        "A09_S34_ASSESSMENT_INCOMPATIBLE",
    )
    require(
        item.a08.outcome == "VALID"
        and item.summary is not None
        and item.classification is not None
        and assessment.classification_sha256 == item.classification.result_sha256
        and assessment.extraction_sha256 == _hash(e)
        and assessment.summary_sha256 == _hash(item.summary),
        "A09_S34_ASSESSMENT_INCOMPATIBLE",
    )
    mentions = {m.mention_id for m in e.mentions}
    events = {x.event_id for x in e.events}
    decision = assessment.decision
    require(
        set(decision.mention_ids) <= mentions
        and {r.event_id for r in decision.event_reviews} <= events,
        "A09_S34_REFERENCE_UNKNOWN",
    )


def _route(item: ConsultativeInput) -> _Routing:
    """Precedência fixa A05 → A06 → A08; a primeira condição determinante decide."""
    a05, a06, a08 = item.a05.outcome, item.a06.outcome, item.a08.outcome
    if a05 == "NOT_OBSERVED":
        return _Routing("NOT_OBSERVED", "NOT_OBSERVED", "A05", "NOT_DETERMINED")
    if a05 in FAILURE_OUTCOMES:
        return _Routing(
            "PROCESSING_ERROR",
            _FAILURE_REASON[a05],
            "A05",
            "NOT_DETERMINED",
            ("FAILURE_NOT_NEGATIVE_RESULT",),
        )
    if a05 in NOT_EXECUTED_OUTCOMES:
        return _Routing(
            "INCOMPLETE",
            "STAGE_NOT_EXECUTED",
            "A05",
            "NOT_DETERMINED",
            ("INCOMPLETE_NOT_NEGATIVE_RESULT",),
        )
    if a05 == "ABSTAINED":
        return _Routing(
            "ABSTAINED",
            "CLASSIFICATION_ABSTAINED",
            "A05",
            "REQUIRED",
            ("ABSTENTION_NOT_NEGATIVE_RESULT",),
        )
    assert item.classification is not None
    if item.classification.label != Label.RELEVANT:
        return _Routing(
            "NOT_RELEVANT",
            "CLASSIFIED_IRRELEVANT",
            "A05",
            "NOT_INDICATED",
            ("IRRELEVANCE_NOT_AMR_ABSENCE",),
        )
    if a06 in FAILURE_OUTCOMES:
        return _Routing(
            "PROCESSING_ERROR",
            _FAILURE_REASON[a06],
            "A06",
            "NOT_DETERMINED",
            ("FAILURE_NOT_NEGATIVE_RESULT",),
        )
    if a06 not in VALID_OUTCOMES:
        code = "STAGE_NOT_OBSERVED" if a06 == "NOT_OBSERVED" else "STAGE_NOT_EXECUTED"
        return _Routing(
            "INCOMPLETE", code, "A06", "NOT_DETERMINED", ("INCOMPLETE_NOT_NEGATIVE_RESULT",)
        )
    e = item.extraction
    assert e is not None
    if (e.method, e.version) == S34_EXTRACTION:
        return _route_s34(item)
    # R2/R5/R6: método sem política numérica validada; score permanece nulo.
    extra = ["GENERATIVE_SCORE_NOT_VALIDATED"]
    if a06 == "VALID_PARTIAL":
        extra.append("PARTIAL_EXTRACTION_RECORDED")
    # O estado do A08 é declarado nos dois ramos; nunca muda o encaminhamento do A06.
    summary = ("SUMMARY_NOT_AVAILABLE",) if a08 != "VALID" else ()
    if not e.mentions and not e.events:
        # A06 válido e vazio é evidência insuficiente, não falha técnica: sem
        # PROCESSING_ERROR nem limitação de falha; o hash do resultado é preservado.
        return _Routing(
            "INCOMPLETE",
            "GENERATIVE_EXTRACTION_EMPTY",
            "A06",
            "REQUIRED",
            (*extra, "EMPTY_EXTRACTION_NOT_AMR_ABSENCE", *summary),
        )
    if e.events:
        extra += ["QUALIFIERS_AS_RECORDED_NOT_REVERIFIED", "CANDIDATE_EVENTS_NOT_CONFIRMED"]
    extra += summary
    return _Routing(
        "NEEDS_HUMAN_REVIEW", "EXTRACTION_POLICY_NOT_VALIDATED", "A06", "REQUIRED", tuple(extra)
    )


def _route_s34(item: ConsultativeInput) -> _Routing:
    a08 = item.a08.outcome
    if a08 in FAILURE_OUTCOMES:
        return _Routing(
            "PROCESSING_ERROR",
            _FAILURE_REASON[a08],
            "A08",
            "NOT_DETERMINED",
            ("FAILURE_NOT_NEGATIVE_RESULT",),
        )
    if a08 != "VALID":
        code = "STAGE_NOT_OBSERVED" if a08 == "NOT_OBSERVED" else "STAGE_NOT_EXECUTED"
        return _Routing(
            "INCOMPLETE", code, "A08", "NOT_DETERMINED", ("INCOMPLETE_NOT_NEGATIVE_RESULT",)
        )
    assessment = item.s34_assessment
    if assessment is None:
        # R1: sem avaliação canônica não há score; a apresentação não recalcula.
        return _Routing(
            "INCOMPLETE",
            "S34_ASSESSMENT_NOT_PROVIDED",
            None,
            "NOT_DETERMINED",
            ("INCOMPLETE_NOT_NEGATIVE_RESULT",),
        )
    priority = assessment.decision.review_priority
    return _Routing(
        "S34_COMPATIBLE",
        "S34_REVIEW_PRIORITY_PRESERVED",
        None,
        "REQUIRED" if priority > 0 else "NOT_INDICATED",
        assessment.limitations,
    )


def _support(item: ConsultativeInput, routing: _Routing) -> Support:
    """Referências usadas pela decisão, resolvidas apenas por identidade exata."""
    e = item.extraction
    if routing.routing not in {"S34_COMPATIBLE", "NEEDS_HUMAN_REVIEW"} or e is None:
        return Support("NOT_APPLICABLE", (), ())
    mentions = {m.mention_id: m for m in e.mentions}
    events = {x.event_id: x for x in e.events}
    s34: dict[str, str] = {}
    if routing.routing == "S34_COMPATIBLE":
        assert item.s34_assessment is not None
        decision = item.s34_assessment.decision
        mention_ids = tuple(decision.mention_ids)
        s34 = {r.event_id: r.reason_code for r in decision.event_reviews}
        event_ids = tuple(r.event_id for r in decision.event_reviews)
    else:
        mention_ids = tuple(sorted(mentions))
        event_ids = tuple(sorted(events))
    extraction_sha256 = _hash(e)
    catalog = item.evidence
    references = []
    for kind, ids in (("mention", mention_ids), ("event", event_ids)):
        for target in ids:
            category = mentions[target].category if kind == "mention" else events[target].event_type
            status, evidence_id = "NOT_AVAILABLE", None
            if catalog is not None and catalog.redacted:
                status = "REDACTED"
            elif catalog is not None:
                matches = [x for x in catalog.entries if (x.kind, x.target_id) == (kind, target)]
                compatible = sorted(
                    x.evidence_id for x in matches if x.extraction_sha256 == extraction_sha256
                )
                if len(compatible) == 1:
                    status, evidence_id = "AVAILABLE", compatible[0]
                elif len(compatible) > 1:
                    status = "AMBIGUOUS"
                elif matches:
                    status = "INCOMPATIBLE"
            references.append(SupportReference(kind, target, category, status, evidence_id))
    qualifiers = tuple(
        EventQualifier(
            x,
            events[x].event_type,
            events[x].negation,
            events[x].uncertainty,
            events[x].state,
            s34.get(x),
        )
        for x in event_ids
    )
    statuses = {r.status for r in references}
    if not references:
        aggregate = "NOT_APPLICABLE"
    elif statuses == {"REDACTED"}:
        aggregate = "REDACTED"
    elif statuses == {"AVAILABLE"}:
        aggregate = "AVAILABLE"
    elif "AVAILABLE" in statuses:
        aggregate = "PARTIALLY_AVAILABLE"
    else:
        aggregate = "NOT_AVAILABLE"
    return Support(aggregate, tuple(references), qualifiers)


def _criteria(item: ConsultativeInput, support: Support) -> tuple[Criterion, ...]:
    """Critérios observáveis efetivamente consultados, em ordem fixa."""
    values: list[Criterion] = [Criterion("ORIGIN_MODALITY", item.origin.modality)]
    for name in STAGES:
        values.append(Criterion(f"{name}_OUTCOME", item.stage(name).outcome))
    c, e = item.classification, item.extraction
    if c is not None:
        values.append(Criterion("A05_DECISION", c.decision.value))
        if c.label is not None:
            values.append(Criterion("A05_LABEL", c.label.value))
    if e is not None:
        values += [
            Criterion("A06_METHOD", f"{e.method}/{e.version}"),
            Criterion("A06_S34_ELIGIBLE", str((e.method, e.version) == S34_EXTRACTION).lower()),
            Criterion("A06_MENTIONS", str(len(e.mentions))),
            Criterion("A06_EVENTS", str(len(e.events))),
        ]
    if item.s34_assessment is not None:
        values += [
            Criterion("S34_REVIEW_PRIORITY", str(item.s34_assessment.decision.review_priority)),
            Criterion("S34_REASON", item.s34_assessment.decision.reason_code),
        ]
    values.append(Criterion("SUPPORT_STATUS", support.status))
    return tuple(values)


def _limitations(
    item: ConsultativeInput, routing: _Routing, support: Support
) -> tuple[Limitation, ...]:
    codes = list(_BASE)
    if item.origin.modality == "UNKNOWN":
        codes.append("ORIGIN_MODALITY_UNKNOWN")
    codes += routing.limitations
    if support.status in {"PARTIALLY_AVAILABLE", "NOT_AVAILABLE"}:
        codes.append("SUPPORT_NOT_FULLY_AVAILABLE")
    elif support.status == "REDACTED":
        codes.append("SUPPORT_REDACTED")
    if item.review_record is not None:
        codes.append("REVIEW_RECORD_NOT_SCIENTIFIC_VALIDATION")
    ordered = tuple(dict.fromkeys(codes))
    return tuple(Limitation(code, LIMITATIONS[code]) for code in ordered)


def evaluate(item: ConsultativeInput) -> ConsultativeAssessment:
    """Avaliação consultiva determinística (R10): sem relógio, rede, modelo ou I/O."""
    prepared = _validate(item)
    routing = _route(item)
    support = _support(item, routing)
    numeric = routing.routing == "S34_COMPATIBLE"
    assessment = item.s34_assessment if numeric else None
    upstream = []
    for name in STAGES:
        result = getattr(item, _STAGE_ATTR[name])
        method, version = _method(result)
        observation = item.stage(name)
        upstream.append(
            StageRecord(
                name, observation.outcome, observation.reason_code, _hash(result), method, version
            )
        )
    record = item.review_record
    return ConsultativeAssessment(
        document_id=item.document_id,
        document_version=item.document_version,
        prepared_id=prepared.prepared_id if prepared else None,
        snapshot_sha256=prepared.snapshot_sha256 if prepared else None,
        origin=item.origin,
        upstream=tuple(upstream),
        s34_assessment_sha256=_hash(assessment),
        routing=routing.routing,
        score=assessment.decision.review_priority if assessment else None,
        score_method=assessment.method if assessment else None,
        score_version=assessment.version if assessment else None,
        reason=Reason(routing.code, routing.stage, REASONS[routing.code], _criteria(item, support)),
        limitations=_limitations(item, routing, support),
        support=support,
        review=Review(
            routing.review,
            "RECORDED" if record else "NOT_OBSERVED",
            record.record_id if record else None,
            record.record_sha256 if record else None,
        ),
    )
