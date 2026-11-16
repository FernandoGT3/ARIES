"""A09-P1: contrato e política consultiva sobre fixtures somente autorais e sintéticas.

Nenhum teste usa rede, GCP, modelo, corpus E23 ou artefato selado. Extrações
"generativas" são reidentificações autorais de extrações por regra sob um método
sem política numérica validada, como no teste S47 equivalente.
"""

import inspect
import json
import sys
from dataclasses import asdict, replace
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "extensions"))

from a09_consultative import (
    LIMITATIONS,
    REASONS,
    ROUTINGS,
    ConsultativeAssessment,
    ConsultativeInput,
    EvidenceCatalog,
    EvidenceRef,
    OriginRef,
    ReviewRecordRef,
    StageObservation,
    evaluate,
)
from a09_consultative import contracts as a09_contracts
from a09_consultative import policy as a09_policy
from test_extraction import extract

from aries.classification.contracts import Label
from aries.contracts import ContractError
from aries.extraction.rules import RuleExtractor
from aries.preprocessing.contracts import fingerprint
from aries.prioritization import policy as s34_policy
from aries.prioritization.baseline import ConservativePrioritizer
from aries.prioritization.contracts import PriorityAssessment
from aries.summarization.baseline import ExtractiveBaseline

GENERATIVE = ("authored-generative-a06-fixture", "authored-v1")
RULE = OriginRef("RULE_BASELINE", "AUTHORED-S34", None)
GEN = OriginRef("GENERATIVE", "AUTHORED-GEN", "c" * 64)
ROOT = Path(__file__).resolve().parents[1]


def persisted(assessment):
    """Simula a reabertura canônica de um assessment S34 selado."""
    return PriorityAssessment.from_mapping(json.loads(json.dumps(assessment.to_mapping())))


def observed(p, *, a05="VALID", a06="VALID", a08="VALID", origin=RULE, **results):
    return ConsultativeInput(
        p.source_document_id,
        p.source_document_version,
        StageObservation(a05),
        StageObservation(a06),
        StageObservation(a08),
        origin=origin,
        **results,
    )


def s34(text, *, relevant_fixture=False):
    p, c, e = extract(text)
    if relevant_fixture:
        # A05 autoral "relevante" (como um classificador S44-M) seguido de A06/S34 por regra.
        c = replace(
            c,
            classifier_id="authored-relevance-fixture",
            label=Label.RELEVANT,
            reason_code="AUTHORED_RELEVANT_FIXTURE",
        )
        e = RuleExtractor().extract(p, c)
    s = ExtractiveBaseline().summarize(p, c, e, authorized=True)
    a = persisted(ConservativePrioritizer().assess(p, c, e, s, authorized=True))
    return p, c, e, s, a


def s34_input(text, *, relevant_fixture=False, **kwargs):
    p, c, e, s, a = s34(text, relevant_fixture=relevant_fixture)
    return observed(p, classification=c, extraction=e, summary=s, s34_assessment=a, **kwargs)


def generative(p, c, e, *, keep_mentions=True, keep_events=True):
    method, version = GENERATIVE
    snapshot = e.prepared.snapshot_sha256

    def mention_id(m):
        return fingerprint([snapshot, method, version, m.category, asdict(m.evidence), m.rule_id])

    ids = {m.mention_id: mention_id(m) for m in e.mentions}
    mentions = tuple(replace(m, mention_id=ids[m.mention_id]) for m in e.mentions)
    events = tuple(
        replace(
            x,
            event_id=fingerprint([snapshot, method, version, x.rule_id, asdict(x.evidence)]),
            mention_ids=tuple(ids[i] for i in x.mention_ids),
        )
        for x in e.events
    )
    result = replace(
        e,
        method=method,
        version=version,
        mentions=mentions if keep_mentions else (),
        events=events if keep_events else (),
    )
    result.validate(p, c)
    return result


def gen_input(text, *, a06="VALID", a08="VALID", keep_mentions=True, keep_events=True, **kw):
    p, c, e = extract(text)
    g = generative(p, c, e, keep_mentions=keep_mentions, keep_events=keep_events)
    s = ExtractiveBaseline().summarize(p, c, g, authorized=True) if a08 == "VALID" else None
    return observed(
        p, a06=a06, a08=a08, origin=GEN, classification=c, extraction=g, summary=s, **kw
    )


def catalog(item, *, skip=(), duplicate=(), other_hash=()):
    e = item.extraction
    digest = e.to_mapping()["result_sha256"]
    entries = []
    targets = [("mention", m.mention_id) for m in e.mentions]
    targets += [("event", x.event_id) for x in e.events]
    for n, (kind, target) in enumerate(targets):
        if target in skip:
            continue
        bound = "e" * 64 if target in other_hash else digest
        entries.append(EvidenceRef(f"{n:064x}", kind, target, bound))
        if target in duplicate:
            entries.append(EvidenceRef(f"dup-{n}", kind, target, bound))
    return EvidenceCatalog(False, tuple(entries))


def codes(result):
    return [x.code for x in result.limitations]


def criteria(result):
    return {c.code: c.value for c in result.reason.criteria}


@pytest.fixture
def forbid_recalculation(monkeypatch):
    """Ativado depois de montar as fixtures S34, que chamam o priorizador legitimamente."""

    def activate():
        def forbidden(*args, **kwargs):
            pytest.fail("A09-P1 recalculated S34")

        monkeypatch.setattr(ConservativePrioritizer, "assess", forbidden)
        monkeypatch.setattr("aries.prioritization.policy.decide", forbidden)
        monkeypatch.setattr("aries.prioritization.contracts.decide", forbidden)

    return activate


# -- R1: S34 preservada ----------------------------------------------------


@pytest.mark.parametrize(
    "text,score,reason,review",
    [
        ("Antimicrobial resistance is a concern.", 1, "RESISTANCE_MENTION_ONLY", "REQUIRED"),
        ("Antibiotic resistance was detected.", 2, "SUPPORTED_AFFIRMATIVE_AMR_EVENT", "REQUIRED"),
        (
            "Surveillance of antimicrobial resistance was conducted in France.",
            2,
            "SUPPORTED_AFFIRMATIVE_AMR_EVENT",
            "REQUIRED",
        ),
    ],
)
def test_s34_score_preserved_without_recalculation(
    forbid_recalculation, text, score, reason, review
):
    item = s34_input(text)
    forbid_recalculation()
    result = evaluate(item)
    assert result.routing == "S34_COMPATIBLE"
    assert result.score == score == item.s34_assessment.decision.review_priority
    assert (result.score_method, result.score_version) == ("conservative-review", "amr-evidence-v1")
    assert result.s34_assessment_sha256 == item.s34_assessment.to_mapping()["result_sha256"]
    assert result.reason.code == "S34_REVIEW_PRIORITY_PRESERVED"
    assert criteria(result)["S34_REASON"] == reason
    assert result.review.indication == review
    assert result.review.performed == "NOT_OBSERVED"
    assert result.alert_authorized is False
    assert set(s34_policy.LIMITATIONS) <= set(codes(result))
    mentions = [r.target_id for r in result.support.references if r.kind == "mention"]
    assert mentions == list(item.s34_assessment.decision.mention_ids)
    assert all(r.category == "resistance" for r in result.support.references if r.kind == "mention")


def test_s34_affirmative_event_with_permitted_reference(forbid_recalculation):
    item = s34_input("Antibiotic resistance was detected.")
    item = replace(item, evidence=catalog(item))
    forbid_recalculation()
    result = evaluate(item)
    assert result.score == 2
    assert result.support.status == "AVAILABLE"
    by_target = {e.target_id: e.evidence_id for e in item.evidence.entries}
    for ref in result.support.references:
        assert ref.status == "AVAILABLE"
        assert ref.evidence_id == by_target[ref.target_id]
    (event,) = result.support.events
    assert event.s34_reason_code == "AFFIRMATIVE_AMR_EVENT"
    assert event.candidate_state == "TEXTUAL_CANDIDATE_NOT_CONFIRMED"
    assert "SUPPORT_NOT_FULLY_AVAILABLE" not in codes(result)


def test_s34_score_zero_does_not_claim_absence(forbid_recalculation):
    item = s34_input("Humans, animals and wastewater were studied.", relevant_fixture=True)
    forbid_recalculation()
    result = evaluate(item)
    assert result.routing == "S34_COMPATIBLE"
    assert result.score == 0
    assert result.review.indication == "NOT_INDICATED"
    assert result.support.status == "NOT_APPLICABLE"
    assert "LEXICAL_ABSENCE_NOT_AMR_ABSENCE" in codes(result)
    assert "CONSULTATIVE_NOT_HEALTH_RISK" in codes(result)


@pytest.mark.parametrize(
    "text,attribute,s34_reason",
    [
        ("Antibiotic resistance was not detected.", "negation", "NEGATED_EVENT"),
        ("Antibiotic resistance was possibly detected.", "uncertainty", "UNCERTAIN_EVENT"),
    ],
)
def test_s34_negated_or_uncertain_event_not_promoted(
    forbid_recalculation, text, attribute, s34_reason
):
    item = s34_input(text)
    forbid_recalculation()
    result = evaluate(item)
    assert result.score == 1
    (event,) = result.support.events
    assert getattr(event, attribute) == "explicit"
    assert event.s34_reason_code == s34_reason
    assert event.candidate_state == "TEXTUAL_CANDIDATE_NOT_CONFIRMED"


def test_s34_eligible_extraction_without_assessment_is_not_scored(forbid_recalculation):
    p, c, e, s, _ = s34("Antibiotic resistance was detected.")
    forbid_recalculation()
    result = evaluate(observed(p, classification=c, extraction=e, summary=s))
    assert result.routing == "INCOMPLETE"
    assert result.reason.code == "S34_ASSESSMENT_NOT_PROVIDED"
    assert result.score is None
    assert result.review.indication == "NOT_DETERMINED"


# -- R2–R6: resultados generativos ----------------------------------------


def test_generative_extraction_routes_to_review_with_null_score(forbid_recalculation):
    item = gen_input("Antibiotic resistance was detected in Escherichia coli.")
    forbid_recalculation()
    result = evaluate(item)
    assert result.routing == "NEEDS_HUMAN_REVIEW"
    assert result.score is None and result.score_method is None
    assert result.s34_assessment_sha256 is None
    assert result.reason.code == "EXTRACTION_POLICY_NOT_VALIDATED"
    assert result.review.indication == "REQUIRED"
    assert result.review.performed == "NOT_OBSERVED"
    for code in (
        "GENERATIVE_SCORE_NOT_VALIDATED",
        "QUALIFIERS_AS_RECORDED_NOT_REVERIFIED",
        "CANDIDATE_EVENTS_NOT_CONFIRMED",
    ):
        assert code in codes(result)
    e = item.extraction
    assert {r.target_id for r in result.support.references} == {
        m.mention_id for m in e.mentions
    } | {x.event_id for x in e.events}
    assert {r.category for r in result.support.references} >= {"resistance", "microorganism"}
    assert all(x.s34_reason_code is None for x in result.support.events)
    assert result.support.status == "NOT_AVAILABLE"  # sem catálogo, nada é reconstruído


def test_generative_negated_event_preserved_and_not_promoted():
    result = evaluate(gen_input("Antibiotic resistance was not detected."))
    assert result.routing == "NEEDS_HUMAN_REVIEW"
    assert result.score is None
    (event,) = result.support.events
    assert event.negation == "explicit"
    assert event.candidate_state == "TEXTUAL_CANDIDATE_NOT_CONFIRMED"


@pytest.mark.parametrize("outcome", ["VALID_EMPTY", "VALID"])
def test_generative_empty_extraction_is_not_score_zero(outcome):
    item = gen_input(
        "Antibiotic resistance was detected.", a06=outcome, keep_mentions=False, keep_events=False
    )
    result = evaluate(item)
    assert result.routing == "INCOMPLETE"
    assert result.reason.code == "GENERATIVE_EXTRACTION_EMPTY"
    assert result.score is None
    assert result.review.indication == "REQUIRED"
    assert "EMPTY_EXTRACTION_NOT_AMR_ABSENCE" in codes(result)
    assert criteria(result)["A06_MENTIONS"] == "0"
    # Evidência insuficiente, não erro técnico: resultado válido e hash preservados.
    assert result.reason.code not in {"CONTRACT_REJECTED", "OPERATIONAL_ERROR"}
    assert "FAILURE_NOT_NEGATIVE_RESULT" not in codes(result)
    assert "INCOMPLETE_NOT_NEGATIVE_RESULT" not in codes(result)
    assert "estruturalmente válido" in result.reason.description
    a06 = result.upstream[1]
    assert (a06.stage, a06.outcome) == ("A06", outcome)
    assert a06.result_sha256 == item.extraction.to_mapping()["result_sha256"]


def test_valid_empty_differs_from_processing_failure():
    p, c, e = extract("Antibiotic resistance was detected.")
    empty = generative(p, c, e, keep_mentions=False, keep_events=False)
    base = {"origin": GEN, "classification": c}
    results = {
        "empty": evaluate(observed(p, a06="VALID_EMPTY", a08="SKIPPED", extraction=empty, **base)),
        "rejected": evaluate(observed(p, a06="REJECTED", a08="SKIPPED_UPSTREAM_FAILURE", **base)),
        "error": evaluate(observed(p, a06="OPERATIONAL_ERROR", a08="SKIPPED", **base)),
    }
    empty_result = results["empty"]
    assert (empty_result.routing, empty_result.reason.code) == (
        "INCOMPLETE",
        "GENERATIVE_EXTRACTION_EMPTY",
    )
    assert empty_result.review.indication == "REQUIRED"
    assert "SUMMARY_NOT_AVAILABLE" in codes(empty_result)  # A08 declarado, sem virar falha
    assert "FAILURE_NOT_NEGATIVE_RESULT" not in codes(empty_result)
    assert empty_result.upstream[1].result_sha256 is not None
    for name in ("rejected", "error"):
        failed = results[name]
        assert failed.routing == "PROCESSING_ERROR"
        assert failed.review.indication == "NOT_DETERMINED"
        assert "FAILURE_NOT_NEGATIVE_RESULT" in codes(failed)
        assert failed.upstream[1].result_sha256 is None
    assert all(r.score is None for r in results.values())


def test_partial_extraction_limitation_preserved_without_restoring_elements():
    item = gen_input("Antibiotic resistance was detected.", a06="VALID_PARTIAL", keep_events=False)
    result = evaluate(item)
    assert result.routing == "NEEDS_HUMAN_REVIEW"
    assert "PARTIAL_EXTRACTION_RECORDED" in codes(result)
    assert criteria(result)["A06_OUTCOME"] == "VALID_PARTIAL"
    assert result.support.events == ()
    assert all(r.kind == "mention" for r in result.support.references)


def test_partial_outcome_requires_kept_elements_and_generative_method():
    empty = gen_input(
        "Antibiotic resistance was detected.",
        a06="VALID_PARTIAL",
        keep_mentions=False,
        keep_events=False,
    )
    with pytest.raises(ContractError, match="A09_EXTRACTION_OUTCOME_MISMATCH"):
        evaluate(empty)
    rule = s34_input("Antibiotic resistance was detected.", a06="VALID_PARTIAL")
    with pytest.raises(ContractError, match="A09_PARTIAL_NOT_S34"):
        evaluate(replace(rule, s34_assessment=None))


# -- R7: abstenção, irrelevância, incompletude e falhas --------------------


def test_a05_abstained_is_its_own_state():
    p, c, _ = extract("Antimicrobial resistance", language=None)
    for classification in (c, None):
        result = evaluate(
            observed(
                p,
                a05="ABSTAINED",
                a06="SKIPPED_NOT_FORWARDED",
                a08="SKIPPED_NOT_FORWARDED",
                classification=classification,
            )
        )
        assert result.routing == "ABSTAINED"
        assert result.reason.code == "CLASSIFICATION_ABSTAINED"
        assert result.score is None
        assert result.review.indication == "REQUIRED"
        assert "ABSTENTION_NOT_NEGATIVE_RESULT" in codes(result)


def test_a05_irrelevant_does_not_claim_scientific_absence():
    p, c, _ = extract("No recognized words.")
    result = evaluate(
        observed(
            p,
            a06="SKIPPED_NOT_FORWARDED",
            a08="SKIPPED_NOT_FORWARDED",
            classification=c,
        )
    )
    assert result.routing == "NOT_RELEVANT"
    assert result.score is None
    assert result.review.indication == "NOT_INDICATED"
    assert "IRRELEVANCE_NOT_AMR_ABSENCE" in codes(result)
    assert criteria(result)["A05_LABEL"] == "irrelevant"


@pytest.mark.parametrize(
    "outcome,reason",
    [
        ("REJECTED", "CONTRACT_REJECTED"),
        ("OPERATIONAL_ERROR", "OPERATIONAL_ERROR"),
        ("BLOCKED_BEFORE_SEND", "BLOCKED_BEFORE_SEND"),
    ],
)
def test_a06_failures_are_distinguishable_technical_states(outcome, reason):
    p, c, _ = extract("Antibiotic resistance was detected.")
    result = evaluate(
        observed(p, a06=outcome, a08="SKIPPED_UPSTREAM_FAILURE", origin=GEN, classification=c)
    )
    assert result.routing == "PROCESSING_ERROR"
    assert (result.reason.code, result.reason.stage) == (reason, "A06")
    assert result.score is None
    assert result.review.indication == "NOT_DETERMINED"
    assert "FAILURE_NOT_NEGATIVE_RESULT" in codes(result)


def test_failure_never_carries_a_result():
    p, c, e = extract("Antibiotic resistance was detected.")
    item = observed(p, a06="REJECTED", a08="SKIPPED", origin=GEN, classification=c, extraction=e)
    with pytest.raises(ContractError, match="A09_STAGE_RESULT_UNEXPECTED"):
        evaluate(item)


def test_operational_error_in_a05_is_not_priority():
    p, _, _ = extract("Antibiotic resistance was detected.")
    result = evaluate(
        observed(
            p,
            a05="OPERATIONAL_ERROR",
            a06="SKIPPED_UPSTREAM_FAILURE",
            a08="SKIPPED_UPSTREAM_FAILURE",
        )
    )
    assert result.routing == "PROCESSING_ERROR"
    assert (result.reason.code, result.reason.stage) == ("OPERATIONAL_ERROR", "A05")
    assert result.score is None
    assert result.prepared_id is None  # nenhum resultado canônico observado


@pytest.mark.parametrize(
    "outcome,routing,reason",
    [
        ("SKIPPED", "INCOMPLETE", "STAGE_NOT_EXECUTED"),
        ("NOT_OBSERVED", "INCOMPLETE", "STAGE_NOT_OBSERVED"),
        ("REJECTED", "PROCESSING_ERROR", "CONTRACT_REJECTED"),
    ],
)
def test_a08_missing_on_s34_path_is_explicit(outcome, routing, reason):
    p, c, e, _, _ = s34("Antibiotic resistance was detected.")
    result = evaluate(observed(p, a08=outcome, classification=c, extraction=e))
    assert (result.routing, result.reason.code, result.reason.stage) == (routing, reason, "A08")
    assert result.score is None


def test_a08_not_executed_on_generative_path_is_explicit_limitation():
    result = evaluate(gen_input("Antibiotic resistance was detected.", a08="SKIPPED"))
    assert result.routing == "NEEDS_HUMAN_REVIEW"
    assert "SUMMARY_NOT_AVAILABLE" in codes(result)
    assert criteria(result)["A08_OUTCOME"] == "SKIPPED"
    assert result.upstream[2].result_sha256 is None


def test_not_observed_and_not_executed_a05():
    p, _, _ = extract("Antibiotic resistance was detected.")
    result = evaluate(observed(p, a05="NOT_OBSERVED", a06="NOT_OBSERVED", a08="NOT_OBSERVED"))
    assert (result.routing, result.review.indication) == ("NOT_OBSERVED", "NOT_DETERMINED")
    result = evaluate(observed(p, a05="SKIPPED", a06="SKIPPED", a08="SKIPPED"))
    assert (result.routing, result.reason.code) == ("INCOMPLETE", "STAGE_NOT_EXECUTED")


# -- evidências e referências ---------------------------------------------


def test_missing_ambiguous_incompatible_and_redacted_references_not_fabricated():
    item = s34_input("Antibiotic resistance was detected.")
    mention = item.extraction.mentions[0].mention_id
    event = item.extraction.events[0].event_id

    def statuses(evidence):
        result = evaluate(replace(item, evidence=evidence))
        refs = {r.target_id: r for r in result.support.references}
        assert all(r.evidence_id is None for r in refs.values() if r.status != "AVAILABLE")
        return refs[mention].status, refs[event].status, result

    m, e, result = statuses(catalog(item, skip={mention}, duplicate={event}))
    assert (m, e, result.support.status) == ("NOT_AVAILABLE", "AMBIGUOUS", "NOT_AVAILABLE")
    assert "SUPPORT_NOT_FULLY_AVAILABLE" in codes(result)
    m, e, result = statuses(catalog(item, skip={event}))
    assert (m, e, result.support.status) == ("AVAILABLE", "NOT_AVAILABLE", "PARTIALLY_AVAILABLE")
    m, e, _ = statuses(catalog(item, other_hash={mention}))
    assert (m, e) == ("INCOMPATIBLE", "AVAILABLE")
    m, e, result = statuses(EvidenceCatalog(True))
    assert (m, e, result.support.status) == ("REDACTED", "REDACTED", "REDACTED")
    assert "SUPPORT_REDACTED" in codes(result)
    m, e, result = statuses(None)
    assert (m, e, result.support.status) == ("NOT_AVAILABLE", "NOT_AVAILABLE", "NOT_AVAILABLE")
    # A política não muda de estado por falta de evidência literal; apenas a declara.
    assert result.score == 2


def test_evidence_catalog_contract():
    ref = EvidenceRef("x1", "mention", "a" * 64, "b" * 64)
    with pytest.raises(ContractError, match="A09_REDACTED_CATALOG_HAS_ENTRIES"):
        EvidenceCatalog(True, (ref,))
    with pytest.raises(ContractError, match="A09_EVIDENCE_ID_DUPLICATED"):
        EvidenceCatalog(False, (ref, replace(ref, target_id="c" * 64)))
    with pytest.raises(ContractError, match="A09_EVIDENCE_LINK_INVALID"):
        EvidenceRef("x2", "event", "not-a-hash", "b" * 64)
    with pytest.raises(ContractError, match="A09_EVIDENCE_KIND_INVALID"):
        EvidenceRef("x3", "summary", "a" * 64, "b" * 64)


# -- R8: integridade --------------------------------------------------------


def test_incompatible_assessment_rejects_numeric_use():
    item = s34_input("Antibiotic resistance was detected.")
    a = item.s34_assessment
    other = s34("Antimicrobial resistance is a concern.")[4]
    cases = [
        (replace(item, s34_assessment=other), "A09_PREPARED_MISMATCH"),
        (
            replace(item, s34_assessment=replace(a, method="other")),
            "A09_S34_ASSESSMENT_INCOMPATIBLE",
        ),
        (
            replace(item, s34_assessment=replace(a, summary_sha256="0" * 64)),
            "A09_S34_ASSESSMENT_INCOMPATIBLE",
        ),
        (
            replace(item, a08=StageObservation("SKIPPED"), summary=None),
            "A09_S34_ASSESSMENT_INCOMPATIBLE",
        ),
        (
            replace(
                item,
                s34_assessment=replace(a, decision=replace(a.decision, mention_ids=("f" * 64,))),
            ),
            "A09_S34_REFERENCE_UNKNOWN",
        ),
    ]
    for case, code in cases:
        with pytest.raises(ContractError, match=code):
            evaluate(case)
    tampered = a.to_mapping()
    tampered["decision"]["review_priority"] = 1
    with pytest.raises(ContractError):
        PriorityAssessment.from_mapping(tampered)


def test_generative_extraction_never_receives_s34_score():
    # Mesmo documento: um assessment S34 legítimo da extração por regra não pode ser
    # transferido para a extração generativa irmã (R2, S47 EXPERIMENTAL_SCORE_FORBIDDEN).
    p, c, e, _, a = s34("Antibiotic resistance was detected.")
    g = generative(p, c, e)
    s = ExtractiveBaseline().summarize(p, c, g, authorized=True)
    item = observed(p, origin=GEN, classification=c, extraction=g, summary=s, s34_assessment=a)
    with pytest.raises(ContractError, match="A09_EXPERIMENTAL_SCORE_FORBIDDEN"):
        evaluate(item)


def test_identity_sequence_and_modality_integrity():
    item = s34_input("Antibiotic resistance was detected.")
    p, c, _ = extract("No recognized words.")
    irrelevant_with_a06 = observed(
        p, a08="SKIPPED", classification=c, extraction=RuleExtractor().extract(p, c)
    )
    cases = [
        (replace(item, document_version="other"), "A09_IDENTITY_MISMATCH"),
        (
            replace(item, extraction=replace(item.extraction, classification_sha256="0" * 64)),
            "A09_UPSTREAM_MISMATCH",
        ),
        (irrelevant_with_a06, "A09_STAGE_SEQUENCE_INCONSISTENT"),
        (
            replace(item, a06=StageObservation("SKIPPED_NOT_FORWARDED"), extraction=None),
            "A09_STAGE_SEQUENCE_INCONSISTENT",
        ),
        (replace(item, a05=StageObservation("SUCCESS")), "A09_STAGE_OUTCOME_INVALID"),
        (replace(item, summary=None), "A09_STAGE_RESULT_MISSING"),
        (replace(item, origin=GEN), "A09_ORIGIN_MODALITY_MISMATCH"),
        (replace(gen_input("Antibiotic resistance was detected."), origin=RULE), "MODALITY"),
        (replace(item, a06=StageObservation("VALID_EMPTY")), "A09_EXTRACTION_OUTCOME_MISMATCH"),
        (
            replace(item, review_record=ReviewRecordRef("r1", "d" * 64, "other", "1")),
            "A09_REVIEW_RECORD_MISMATCH",
        ),
        (replace(item, classification=item.classification.to_mapping()), "A09_INPUT_INVALID"),
    ]
    for case, code in cases:
        with pytest.raises(ContractError, match=code):
            evaluate(case)


# -- R10, revisão e alerta ---------------------------------------------------


def test_repetition_is_logically_identical_and_order_independent():
    item = s34_input("Antibiotic resistance was detected.")
    item = replace(item, evidence=catalog(item))
    first, second = evaluate(item).to_mapping(), evaluate(item).to_mapping()
    assert first == second
    shuffled = replace(
        item, evidence=EvidenceCatalog(False, tuple(reversed(item.evidence.entries)))
    )
    assert evaluate(shuffled).to_mapping() == first
    restored = ConsultativeAssessment.from_mapping(json.loads(json.dumps(first)))
    assert restored.to_mapping() == first
    # Sem relógio: nenhuma leitura de horário na política nem no contrato.
    for module in (a09_policy, a09_contracts):
        source = inspect.getsource(module)
        assert "datetime" not in source and "import time" not in source


def test_review_recorded_only_from_external_record():
    item = gen_input("Antibiotic resistance was detected.")
    base = evaluate(item)
    assert (base.review.indication, base.review.performed) == ("REQUIRED", "NOT_OBSERVED")
    record = ReviewRecordRef(
        "s50b-feedback-0001", "d" * 64, item.document_id, item.document_version
    )
    reviewed = evaluate(replace(item, review_record=record))
    assert reviewed.review.performed == "RECORDED"
    assert reviewed.review.record_id == "s50b-feedback-0001"
    assert reviewed.review.indication == base.review.indication
    assert reviewed.assessment_id == base.assessment_id
    assert reviewed.to_mapping()["result_sha256"] != base.to_mapping()["result_sha256"]
    # A referência não é validação científica: limitação explícita, nada mais muda.
    assert "REVIEW_RECORD_NOT_SCIENTIFIC_VALIDATION" in codes(reviewed)
    assert "REVIEW_RECORD_NOT_SCIENTIFIC_VALIDATION" not in codes(base)
    assert "REVIEW_INDICATION_NOT_REVIEW_PERFORMED" in codes(reviewed)
    assert (reviewed.routing, reviewed.score, reviewed.reason) == (
        base.routing,
        base.score,
        base.reason,
    )
    assert "STRUCTURAL_VALIDITY_NOT_SCIENTIFIC_ACCURACY" in codes(reviewed)
    with pytest.raises(ContractError, match="A09_REVIEW_INVALID"):
        replace(base, review=replace(base.review, performed="RECORDED"))


def test_alert_authorization_and_forged_scores_rejected():
    result = evaluate(gen_input("Antibiotic resistance was detected."))
    with pytest.raises(ContractError, match="A09_ALERT_FORBIDDEN"):
        replace(result, alert_authorized=True)
    with pytest.raises(ContractError, match="A09_ALERT_FORBIDDEN"):
        replace(result, alert_authorized=1)
    with pytest.raises(ContractError, match="A09_SCORE_NOT_ELIGIBLE"):
        replace(result, score=0)
    mapping = result.to_mapping()
    for key, value in (("alert_authorized", True), ("score", 2), ("routing", "S34_COMPATIBLE")):
        forged = {**mapping, key: value}
        with pytest.raises(ContractError):
            ConsultativeAssessment.from_mapping(forged)
    forged = json.loads(json.dumps(mapping))
    forged["reason"]["description"] = "Surto confirmado."
    with pytest.raises(ContractError, match="A09_SEAL_MISMATCH"):
        ConsultativeAssessment.from_mapping(forged)


# -- catálogo, cobertura e regressão S34 -----------------------------------


def test_every_routing_reachable_and_catalog_complete():
    p, c, _ = extract("No recognized words.")
    pa, ca, _ = extract("Antimicrobial resistance", language=None)
    pr, cr, _ = extract("Antibiotic resistance was detected.")
    skipped = {"a06": "SKIPPED_NOT_FORWARDED", "a08": "SKIPPED_NOT_FORWARDED"}
    produced = [
        evaluate(s34_input("Antibiotic resistance was detected.")),
        evaluate(gen_input("Antibiotic resistance was detected.")),
        evaluate(observed(pa, a05="ABSTAINED", classification=ca, **skipped)),
        evaluate(observed(p, classification=c, **skipped)),
        evaluate(observed(pr, a06="SKIPPED", a08="SKIPPED", classification=cr)),
        evaluate(observed(pr, a06="REJECTED", a08="SKIPPED", classification=cr)),
        evaluate(observed(pr, a05="NOT_OBSERVED", a06="NOT_OBSERVED", a08="NOT_OBSERVED")),
    ]
    assert tuple(r.routing for r in produced) == ROUTINGS
    assert all(r.alert_authorized is False for r in produced)
    assert all(r.score is None for r in produced[1:])
    assert {r.reason.code for r in produced} <= set(REASONS)
    assert set(s34_policy.LIMITATIONS) <= set(LIMITATIONS)
    assert all(REASONS.values()) and all(LIMITATIONS.values())
    for result in produced:
        assert result.reason.description == REASONS[result.reason.code]
        assert all(x.description == LIMITATIONS[x.code] for x in result.limitations)


def test_s34_policy_constants_unchanged():
    assert (s34_policy.METHOD, s34_policy.VERSION) == ("conservative-review", "amr-evidence-v1")
    assert s34_policy.STATES == (
        "NO_SUPPORTED_SIGNAL",
        "AMR_MENTION_REVIEW",
        "AMR_EVENT_CANDIDATE_REVIEW",
    )
    assert s34_policy.LIMITATIONS == (
        "EXPERIMENTAL_REVIEW_PRIORITY_NOT_HEALTH_RISK",
        "LEXICAL_ABSENCE_NOT_AMR_ABSENCE",
        "LEXICAL_MENTIONS_NOT_NORMALIZED",
        "LIMITED_ENGLISH_GRAMMAR_AND_CROSS_SENTENCE_CONTEXT",
        "REPEATED_MENTIONS_NOT_INDEPENDENT_EVIDENCE",
        "CANDIDATE_EVENTS_NOT_CONFIRMED",
        "HUMAN_VALIDATION_NOT_PERFORMED",
    )


def test_package_is_isolated_from_scientific_producers():
    package = ROOT / "extensions" / "a09_consultative"
    # Núcleo P1 (contrato e política) permanece independente dos produtores. Os módulos
    # P2 (sources/derived/__main__) leem S51 por interfaces read-only e têm teste próprio
    # em test_a09_p2.py.
    for name in ("__init__.py", "contracts.py", "policy.py"):
        source = (package / name).read_text(encoding="utf-8")
        path = package / name
        for forbidden in ("s51_", "demo.", "scripts", "urllib", "socket", "subprocess"):
            assert forbidden not in source, (path.name, forbidden)
    # Assinaturas C1/F/C1-v3 enumeram pacotes nomeados; o pacote A09 não é um deles.
    for signed in (
        "extensions/s51_b_c1v3/binding.py",
        "extensions/s51_b_c1_operational/driver.py",
        "extensions/s51_b_c1_diagnostic/binding.py",
    ):
        assert "a09_consultative" not in (ROOT / signed).read_text(encoding="utf-8")
