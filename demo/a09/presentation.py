"""A09-P3 — projeção read-only da fila consultiva derivada (A09-P2) para o portal.

Cada consulta reabre a saída A09-P2 por ``reopen_derived`` (selos, recibo, manifesto,
software, registros, índice e contagens), exige o ``manifest_sha256`` fixado pelo
operador e recalcula a exibição corrente por ``availability``, que reabre E23/C0/C1-v2
pelas projeções S51 e falha se as autorizações estiverem inativas. Nenhuma avaliação,
score S34, agente, modelo ou escrita é executado; o estado persistido de exibição nunca
substitui o corrente. A resposta é uma allowlist sem texto documental nem caminhos.
"""

from __future__ import annotations

import re
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable

from a09_consultative.derived import RECORD_FILES, availability, reopen_derived
from a09_consultative.sources import CONDITIONS, Sources
from demo.s51.presentation import _checked

from aries.contracts import ContractError

PRESENTATION_VERSION = "a09-consultative-queue-presentation-v1"
#: Áreas semânticas da fila; não são níveis de gravidade.
AREAS = ("REVIEW", "TECHNICAL", "NOT_INDICATED")
AREA_OF = {"REQUIRED": "REVIEW", "NOT_DETERMINED": "TECHNICAL", "NOT_INDICATED": "NOT_INDICATED"}
_SHA = re.compile(r"[0-9a-f]{64}")
LIMITATIONS = (
    "Avaliações consultivas derivadas (A09-P2) dos resultados selados de C0 e C1-v2; não "
    "fazem parte das condições científicas originais.",
    "Encaminhamento de revisão não é risco epidemiológico, confirmação de surto nem alerta.",
    "Score S34 é ordinal, lexical e experimental; existe apenas em C0 elegível. C1-v2 não "
    "tem política numérica validada e não recebe score.",
    "Condições não são comparadas numericamente: um mesmo documento pode ter "
    "encaminhamentos diferentes em C0 e C1-v2, sem que isso indique qual está correto.",
    "Revisão indicada não equivale a revisão realizada; nenhum registro de revisão humana "
    "está ligado a estas avaliações.",
    "Validade estrutural não implica correção científica; não há gold nem métricas.",
    "A exibição segue os direitos verificados no instante da consulta.",
)


def _require(condition: bool, code: str) -> None:
    if not condition:
        raise ContractError(code)


def _ordered(records: list[dict[str, Any]]) -> tuple[list[str], list[str]]:
    """S34 pela regra S34 (score decrescente, ``prepared_id``); sem score pela posição E23."""
    scored = sorted(
        (r for r in records if r["assessment"]["score"] is not None),
        key=lambda r: (-r["assessment"]["score"], r["prepared_id"]),
    )
    unscored = sorted(
        (r for r in records if r["assessment"]["score"] is None), key=lambda r: r["rank"]
    )
    return [r["record_id"] for r in scored], [r["record_id"] for r in unscored]


def _support(assessment: dict[str, Any], displayable: bool) -> dict[str, Any]:
    """Suporte conforme a exibição corrente; redação remove identidades e qualificadores."""
    support = assessment["support"]
    if displayable:
        return {
            "status": support["status"],
            "references": [
                {
                    "kind": r["kind"],
                    "target_id": r["target_id"],
                    "category": r["category"],
                    "status": r["status"],
                    "evidence_id": r["evidence_id"] if r["status"] == "AVAILABLE" else None,
                }
                for r in support["references"]
            ],
            "events": [
                {
                    "event_id": e["event_id"],
                    "event_type": e["event_type"],
                    "negation": e["negation"],
                    "uncertainty": e["uncertainty"],
                    "candidate_state": e["candidate_state"],
                    "s34_reason_code": e["s34_reason_code"],
                }
                for e in support["events"]
            ],
        }
    return {
        "status": "NOT_APPLICABLE" if support["status"] == "NOT_APPLICABLE" else "REDACTED",
        "references": [
            {
                "kind": r["kind"],
                "target_id": None,
                "category": r["category"],
                "status": "REDACTED",
                "evidence_id": None,
            }
            for r in support["references"]
        ],
        "events": [],
    }


class A09Presentation:
    """Reabre a saída A09-P2 a cada consulta; nada é derivado, recalculado ou gravado."""

    def __init__(
        self,
        output: Path,
        sources: Sources,
        manifest_sha256: str,
        *,
        clock: Callable[[], datetime] | None = None,
    ) -> None:
        _require(
            isinstance(manifest_sha256, str) and _SHA.fullmatch(manifest_sha256) is not None,
            "A09P3_MANIFEST_IDENTITY_INVALID",
        )
        self.output = _checked(output)
        self.sources = sources
        self.expected = manifest_sha256
        self.clock = clock or (lambda: datetime.now(timezone.utc))

    # -- reabertura -----------------------------------------------------------
    def _reopen(self) -> dict[str, Any]:
        package = reopen_derived(self.output)
        _require(package["receipt"]["manifest_sha256"] == self.expected, "A09P3_MANIFEST_MISMATCH")
        now = self.clock()
        # Direitos correntes: reabre as fontes S51 e falha se a autorização estiver inativa.
        current = availability(self.output, self.sources, lambda: now)
        records = {c: package[RECORD_FILES[c]]["records"] for c in CONDITIONS}
        return {"package": package, "current": current, "records": records}

    def _envelope(
        self, origin: dict[str, Any], condition: str | None, query_identity: str | None
    ) -> dict[str, Any]:
        manifest = origin["package"]["manifest.json"]
        return {
            "presentation_version": PRESENTATION_VERSION,
            "condition": condition,
            "query_identity": query_identity,
            "manifest_sha256": self.expected,
            "corpus_sha256": manifest["sources"]["corpus_sha256"],
        }

    @staticmethod
    def _validity(manifest: dict[str, Any]) -> dict[str, Any]:
        return {
            "derived": True,
            "part_of_condition": False,
            "scientific_evaluation": manifest["scientific_evaluation"],
            "gold_reference": False,
            "alert_authorized": False,
            "derivation": manifest["derivation"],
            "policies": manifest["policies"],
        }

    def _item(self, record: dict[str, Any], current: dict[str, Any]) -> dict[str, Any]:
        assessment = record["assessment"]
        state = current[record["record_id"]]
        displayable = state["display_state"] == "DISPLAYABLE"
        return {
            "record_id": record["record_id"],
            "condition": record["condition"],
            "rank": record["rank"],
            "candidate_id": record["candidate_id"],
            "document_id": record["document_id"],
            "document_version": record["document_version"],
            "area": AREA_OF[assessment["review"]["indication"]],
            "routing": assessment["routing"],
            "score": assessment["score"],
            "reason_code": assessment["reason"]["code"],
            "reason_stage": assessment["reason"]["stage"],
            "reason_text": assessment["reason"]["description"],
            "review_indication": assessment["review"]["indication"],
            "review_performed": assessment["review"]["performed"],
            "support_status": _support(assessment, displayable)["status"],
            "display_state": state["display_state"],
            "display_reason": state["display_reason"],
            "s51_query_identity": record["query_identity"],
        }

    # -- consultas -------------------------------------------------------------
    def overview(self) -> dict[str, Any]:
        origin = self._reopen()
        manifest = origin["package"]["manifest.json"]
        current = origin["current"]
        conditions: dict[str, Any] = {}
        candidates: set[str] = set()
        for condition in CONDITIONS:
            rows = origin["records"][condition]
            candidates.update(r["candidate_id"] for r in rows)
            items = [self._item(r, current) for r in rows]
            conditions[condition] = {
                "assessments": len(items),
                "areas": {a: sum(i["area"] == a for i in items) for a in AREAS},
                "routing": dict(sorted(Counter(i["routing"] for i in items).items())),
                "s34_scored": sum(i["score"] is not None for i in items),
                "s34_scores": dict(
                    sorted(
                        Counter(str(i["score"]) for i in items if i["score"] is not None).items()
                    )
                ),
                "displayable": sum(i["display_state"] == "DISPLAYABLE" for i in items),
                "review_recorded": sum(i["review_performed"] == "RECORDED" for i in items),
            }
        return {
            **self._envelope(origin, None, None),
            "documents": len(candidates),
            "assessments": sum(c["assessments"] for c in conditions.values()),
            "s34_assessments": manifest["counts"]["s34_assessments"],
            "areas": {a: sum(c["areas"][a] for c in conditions.values()) for a in AREAS},
            "conditions": conditions,
            "validity": self._validity(manifest),
            "limitations": list(LIMITATIONS),
        }

    def queue(self, condition: str) -> dict[str, Any]:
        _require(condition in CONDITIONS, "A09P3_CONDITION_UNKNOWN")
        origin = self._reopen()
        rows = origin["records"][condition]
        groups = {}
        for area in AREAS:
            scored, unscored = _ordered(
                [r for r in rows if AREA_OF[r["assessment"]["review"]["indication"]] == area]
            )
            groups[area] = {"s34": scored, "unscored": unscored}
        return {
            **self._envelope(origin, condition, None),
            "order": {
                "s34": "SCORE_DESC_THEN_PREPARED_ID",
                "unscored": "E23_RANK",
                "items": "E23_RANK",
            },
            "items": [self._item(r, origin["current"]) for r in rows],
            "groups": groups,
            "limitations": list(LIMITATIONS),
        }

    def document(self, condition: str, record_id: str) -> dict[str, Any] | None:
        """Detalhe permitido, ou ``None`` quando o registro não pertence à condição."""
        _require(condition in CONDITIONS, "A09P3_CONDITION_UNKNOWN")
        _require(_SHA.fullmatch(record_id) is not None, "A09P3_RECORD_ID_INVALID")
        origin = self._reopen()
        match = next((r for r in origin["records"][condition] if r["record_id"] == record_id), None)
        if match is None:
            return None
        assessment = match["assessment"]
        item = self._item(match, origin["current"])
        displayable = item["display_state"] == "DISPLAYABLE"
        return {
            **self._envelope(origin, condition, record_id),
            "item": item,
            "record": {
                "modality": assessment["origin"]["modality"],
                "derived_display_state": match["display_state"],
                "s34_derivation": match["s34_derivation"],
            },
            "assessment": {
                "assessment_id": assessment["assessment_id"],
                "assessment_sha256": assessment["result_sha256"],
                "method": assessment["method"],
                "version": assessment["version"],
                "schema_version": assessment["schema_version"],
                "routing": assessment["routing"],
                "score": assessment["score"],
                "score_method": assessment["score_method"],
                "score_version": assessment["score_version"],
                "s34_assessment_sha256": assessment["s34_assessment_sha256"],
                "reason": {
                    "code": assessment["reason"]["code"],
                    "stage": assessment["reason"]["stage"],
                    "description": assessment["reason"]["description"],
                    "criteria": [
                        {"code": c["code"], "value": c["value"]}
                        for c in assessment["reason"]["criteria"]
                    ],
                },
                "limitations": [
                    {"code": x["code"], "description": x["description"]}
                    for x in assessment["limitations"]
                ],
                "support": _support(assessment, displayable),
                "review": {
                    "indication": assessment["review"]["indication"],
                    "performed": assessment["review"]["performed"],
                },
                "upstream": [
                    {
                        "stage": u["stage"],
                        "outcome": u["outcome"],
                        "reason_code": u["reason_code"],
                        "method": u["method"],
                        "version": u["version"],
                        "result_sha256": u["result_sha256"],
                    }
                    for u in assessment["upstream"]
                ],
                "alert_authorized": False,
            },
            "limitations": list(LIMITATIONS),
        }
