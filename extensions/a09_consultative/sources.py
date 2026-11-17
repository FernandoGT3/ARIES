"""A09-P2 — leitura canônica de E23/C0/C1-v2 e montagem das entradas consultivas.

Somente leitura. Reutiliza as projeções S51 sem modificá-las:

- ``C0Presentation._reopen`` reabre C0 por ``s51_b.adapter.reopen_deterministic`` e o
  corpus por ``s51_a.corpus.reopen``, exige autorização ativa e calcula
  ``display_state`` por documento no instante da consulta;
- ``C1V2Presentation._reopen`` reabre o lote por ``reopen_gcp_live_resumable`` sobre
  cópia temporária do ledger, aberto só em ``mode=ro`` e conferido antes/depois;
- ``outcome``/``reason_code`` dão o vocabulário de desfecho já usado pela P1;
- ``_Evidence`` + ``C0Presentation._stage`` montam as evidências literais exibíveis,
  na mesma ordem do detalhe do portal, sem copiar texto para a A09.

Nenhum agente A05/A06/A08, LLM, GCP, rede ou transporte é executado. O único cálculo
novo é o assessment S34 derivado para C0 elegível, pelo priorizador existente.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, replace
from datetime import datetime
from pathlib import Path
from typing import Any, Callable

from demo.s51.c1v2 import CONDITION as C1V2
from demo.s51.c1v2 import C1V2Presentation, outcome, reason_code
from demo.s51.comparison import PAIRING_KEYS
from demo.s51.presentation import FIELDS, C0Presentation, _Evidence
from s39_p.storage import unseal
from s51_b.adapter import validate_processing_authorization

from aries.classification.contracts import ClassificationResult, Label, PreparedReference
from aries.contracts import ContractError
from aries.extraction.contracts import ExtractionResult
from aries.preprocessing import PreparedDocument
from aries.preprocessing.contracts import fingerprint
from aries.prioritization.baseline import ConservativePrioritizer
from aries.prioritization.contracts import PriorityAssessment
from aries.summarization.contracts import SummaryResult

from .contracts import (
    S34_EXTRACTION,
    STAGES,
    VALID_OUTCOMES,
    ConsultativeInput,
    EvidenceCatalog,
    EvidenceRef,
    OriginRef,
    StageObservation,
    require,
)

C0 = "C0"
CONDITIONS = (C0, C1V2)
#: Estado da derivação S34 por registro; nunca é score nem prioridade.
S34_STATUSES = (
    "DERIVED",
    "NOT_FORWARDED",
    "UPSTREAM_INCOMPLETE",
    "NOT_APPLICABLE_GENERATIVE",
)


@dataclass(frozen=True)
class Sources:
    """Configuração do operador: caminhos privados e identidades fixadas."""

    corpus: Path
    corpus_sha256: str
    c0_results: Path
    c1v2_batch: Path
    c1v2_ledger: Path
    c1v2_manifest_sha256: str


@dataclass(frozen=True)
class Entry:
    """Um documento em uma condição: identidade, exibição e entrada tipada P1."""

    condition: str
    rank: int
    candidate_id: str
    document_id: str
    document_version: str
    prepared_id: str
    prepared_sha256: str
    content_sha256: str
    query_identity: str
    display_state: str
    display_reason: str | None
    s34_status: str
    item: ConsultativeInput


def observation(name: str, stage: dict[str, Any]) -> StageObservation:
    """Desfecho S51 da etapa (o mesmo ``outcome`` do portal) e motivo estável."""
    # ``displayable=True``: o desfecho descreve o resultado selado, não a exibição;
    # a redação é aplicada ao catálogo de evidências e ao índice.
    return StageObservation(outcome(name, stage, True), reason_code(stage["reason"]))


def typed_results(
    row: dict[str, Any],
) -> tuple[ClassificationResult | None, ExtractionResult | None, SummaryResult | None]:
    """Reabre os resultados selados por contrato; ``None`` quando a etapa não tem resultado."""
    a05, a06, a08 = (row["stages"][name]["result"] for name in STAGES)
    return (
        None if a05 is None else ClassificationResult.from_mapping(a05),
        None if a06 is None else ExtractionResult.from_mapping(a06),
        None if a08 is None else SummaryResult.from_mapping(a08),
    )


def evidence_catalog(
    query_identity: str,
    row: dict[str, Any],
    source: dict[str, Any],
    document: PreparedDocument,
    displayable: bool,
) -> EvidenceCatalog:
    """Catálogo por identidade exata, com os mesmos ``evidence_id`` de apresentação do portal.

    O ``evidence_id`` identifica a evidência literal projetada para exibição; não é
    identificador científico do resultado primário. Documento não exibível gera
    catálogo redigido. O texto literal fica no objeto ``_Evidence`` e não é copiado.
    """
    if not displayable:
        return EvidenceCatalog(True)
    fields = tuple(f for f in FIELDS if f in source["fields"])
    evidence = _Evidence(query_identity, document, fields)
    # Mesma ordem A05 → A06 → A08 do detalhe do portal: o ordinal integra o evidence_id.
    views = {}
    for name in STAGES:
        stage = row["stages"][name]
        views[name] = C0Presentation._stage(
            name,
            {"status": stage["status"], "reason": None, "result": stage["result"]},
            evidence,
            True,
        )
    projected = views["A06"]["result"]
    if projected is None:
        return EvidenceCatalog(False)
    digest = projected["result_sha256"]
    entries = [
        EvidenceRef(m["evidence_id"], "mention", m["mention_id"], digest)
        for m in projected["mentions"]
    ]
    entries += [
        EvidenceRef(x["evidence_id"], "event", x["event_id"], digest) for x in projected["events"]
    ]
    return EvidenceCatalog(False, tuple(entries))


def s34_eligibility(item: ConsultativeInput) -> str:
    """Pré-condições da S34 sobre a entrada C0; ``DERIVED`` só quando todas valem."""
    c, e = item.classification, item.extraction
    if item.a05.outcome != "VALID" or c is None or c.label != Label.RELEVANT:
        return (
            "NOT_FORWARDED" if item.a05.outcome in {"VALID", "ABSTAINED"} else "UPSTREAM_INCOMPLETE"
        )
    if item.a06.outcome not in VALID_OUTCOMES or item.a08.outcome != "VALID" or e is None:
        return "UPSTREAM_INCOMPLETE"
    # C0 só tem extração por regra; outro método é incompatível com a condição.
    require((e.method, e.version) == S34_EXTRACTION, "A09P2_C0_METHOD_INCOMPATIBLE")
    return "DERIVED"


def derive_s34(
    item: ConsultativeInput, document: PreparedDocument, *, authorized: bool
) -> PriorityAssessment:
    """Assessment S34 novo e independente pelo priorizador existente, sem alterá-lo.

    ``authorized`` vem da verificação canônica de direitos; sem ela, nada é calculado.
    A forma selada é reaberta por ``from_mapping`` antes do uso.
    """
    require(authorized is True, "A09P2_DERIVATION_NOT_AUTHORIZED")
    c, e, s = item.classification, item.extraction, item.summary
    require(c is not None and e is not None and s is not None, "A09P2_S34_INPUT_MISSING")
    assert c is not None and e is not None and s is not None
    reference = PreparedReference.of(document)
    require(
        c.prepared == reference and e.prepared == reference and s.prepared == reference,
        "A09P2_IDENTITY_MISMATCH",
    )
    assessment = ConservativePrioritizer().assess(document, c, e, s, authorized=authorized)
    return PriorityAssessment.from_mapping(json.loads(json.dumps(assessment.to_mapping())))


def build_entry(
    condition: str,
    origin: OriginRef,
    query_identity: str,
    row: dict[str, Any],
    source: dict[str, Any],
    display_state: str,
    display_reason: str | None,
    *,
    s34_authorized: bool,
) -> Entry:
    """Converte uma linha selada em entrada P1; deriva S34 apenas para C0 elegível."""
    require(condition in CONDITIONS, "A09P2_CONDITION_UNKNOWN")
    document = PreparedDocument.from_mapping(source["prepared"])
    require(
        (row["document_id"], row["document_version"], row["prepared_id"])
        == (document.source_document_id, document.source_document_version, document.prepared_id)
        and row["candidate_id"] == source["candidate"]["example_id"],
        "A09P2_IDENTITY_MISMATCH",
    )
    c, e, s = typed_results(row)
    stages = row["stages"]
    item = ConsultativeInput(
        row["document_id"],
        row["document_version"],
        observation("A05", stages["A05"]),
        observation("A06", stages["A06"]),
        observation("A08", stages["A08"]),
        origin=origin,
        classification=c,
        extraction=e,
        summary=s,
        evidence=evidence_catalog(
            query_identity, row, source, document, display_state == "DISPLAYABLE"
        ),
    )
    if condition == C0:
        # C0 só registra extração por regra; outro método é incompatível com a condição,
        # independentemente de A08 ou da elegibilidade S34.
        require(
            e is None or (e.method, e.version) == S34_EXTRACTION, "A09P2_C0_METHOD_INCOMPATIBLE"
        )
        status = s34_eligibility(item)
        if status == "DERIVED":
            assessment = derive_s34(item, document, authorized=s34_authorized)
            item = replace(item, s34_assessment=assessment)
    else:
        # Resultado generativo: nenhuma política numérica validada, nunca S34.
        status = "NOT_APPLICABLE_GENERATIVE"
    return Entry(
        condition,
        row["rank"],
        row["candidate_id"],
        row["document_id"],
        row["document_version"],
        row["prepared_id"],
        row["prepared_sha256"],
        row["content_sha256"],
        query_identity,
        display_state,
        display_reason,
        status,
        item,
    )


def pair(c0: dict[str, Any], c1: dict[str, Any]) -> None:
    """Mesmos candidatos, na mesma ordem E23, com as chaves de pareamento S51."""
    left, right = c0["rows"], c1["rows"]
    require(
        c0["corpus_sha256"] == c1["corpus_sha256"] and len(left) == len(right) > 0,
        "A09P2_PAIRING_MISMATCH",
    )
    keys = (*PAIRING_KEYS, "rank", "document_id", "document_version")
    seen: set[str] = set()
    for (_, r0, s0, *_), (_, r1, s1, *_) in zip(left, right, strict=True):
        require(
            all(r0[k] == r1[k] for k in keys)
            and s0["candidate"]["example_id"]
            == s1["candidate"]["example_id"]
            == r0["candidate_id"],
            "A09P2_PAIRING_MISMATCH",
        )
        require(r0["candidate_id"] not in seen, "A09P2_DUPLICATE_CANDIDATE")
        seen.add(r0["candidate_id"])


def reopen_sources(sources: Sources, clock: Callable[[], datetime]) -> dict[str, Any]:
    """Reabre as duas condições no mesmo instante e confere direitos de derivação."""
    now = clock()

    def fixed() -> datetime:
        return now

    c0 = C0Presentation(
        sources.c0_results, sources.corpus, sources.corpus_sha256, clock=fixed
    )._reopen()
    c1 = C1V2Presentation(
        sources.c1v2_batch,
        sources.c1v2_ledger,
        sources.corpus,
        sources.corpus_sha256,
        sources.c1v2_manifest_sha256,
        clock=fixed,
    )._reopen()
    pair(c0, c1)
    # A autorização C0 está vinculada ao plano validado; sua regra canônica, aplicada
    # agora, confere autorização ativa e direitos de cada documento (armazenamento e
    # exibição interna, validade, revogação). Falha impede qualquer derivação.
    authorization = unseal(sources.c0_results / "authorization.json")
    require(
        fingerprint(authorization) == c0["plan"]["authorization_sha256"],
        "A09P2_C0_AUTHORIZATION_UNBOUND",
    )
    try:
        validate_processing_authorization(c0["corpus"], authorization, now)
    except ContractError as error:
        raise ContractError("A09P2_DERIVATION_NOT_AUTHORIZED") from error
    return {
        "now": now,
        C0: c0,
        C1V2: c1,
        "c0_authorization": authorization,
        # Única origem do ``authorized`` passado à S34: a validação acima concluída.
        "derivation_authorized": True,
    }


def entries(origins: dict[str, Any]) -> list[Entry]:
    """Entradas das duas condições, em ordem (condição, posição E23)."""
    c0, c1 = origins[C0], origins[C1V2]
    authorized = origins.get("derivation_authorized") is True
    origin_c0 = OriginRef("RULE_BASELINE", C0, fingerprint(c0["results"]))
    origin_c1 = OriginRef("GENERATIVE", C1V2, fingerprint(c1["batch"]["manifest"]))
    result = [
        build_entry(C0, origin_c0, identity, row, source, state, reason, s34_authorized=authorized)
        for identity, row, source, state, reason in c0["rows"]
    ]
    result += [
        build_entry(C1V2, origin_c1, identity, row, source, state, reason, s34_authorized=False)
        for identity, row, source, state, reason, _ in c1["rows"]
    ]
    return result
