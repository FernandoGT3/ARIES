"""Leitura dos documentos do piloto E3-B para o Briefing (contrato ``aries-briefing-pilot-v1``).

Cada consulta reabre a população ``PILOT_DOCUMENT`` (que reabre a execução pelo leitor do
piloto), confere o documento no ARIE/1 e aplica a política de exibição vigente. Só documentos
``DISPLAYABLE`` agora são projetados; dos demais saem apenas contagens agregadas, nunca título,
identificador bibliográfico, trecho ou vínculo com fonte. Sem população ou sem política válida,
nada é exibível (falha fechada) e o restante do Briefing continua funcionando.

A prioridade S34 é ordinal e consultiva: não é probabilidade nem risco epidemiológico. A
indicação de revisão não é revisão realizada; nenhum documento é marcado como validado.
"""

from __future__ import annotations

import json
import re
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from briefing_catalog import pilot as population
from briefing_catalog import pilot_rights
from s39_p.storage import unseal

from aries.contracts import ContractError
from aries.persistence.sqlite import SQLiteDocumentRepository
from aries.repository import PersistenceError

VERSION = "aries-briefing-pilot-v1"
PILOT_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]{0,63}:[A-Z][0-9]{1,2}")
LIMITATIONS = (
    "Processado no piloto E3-B por pipeline determinístico (A04 → A05 → A06 → A08 → S34), sem "
    "LLM; não há validação científica independente nem revisão humana realizada.",
    "Só o registro PubMed (título, resumo e metadados) foi coletado; o texto integral não foi "
    "analisado.",
    "A05 decide por expressão AMR literal; A06 usa léxico restrito (genes, siglas e resistoma "
    "podem não ser reconhecidos) e não gerou eventos; ausência de menção não é ausência no texto.",
    "A08 seleciona frases literais do resumo; a cobertura é parcial.",
    "A prioridade S34 é ordinal e consultiva, não risco calibrado; a indicação de revisão não "
    "significa revisão realizada.",
    "Quatro documentos escolhidos a partir de reportes do ChatGPT não são amostra representativa.",
)


def valid_pilot_id(value: str) -> bool:
    return PILOT_ID.fullmatch(value) is not None


@dataclass
class Snapshot:
    available: bool
    reason: str | None
    population: dict[str, Any] | None
    population_sha256: str | None
    states: dict[str, str]
    decisions: dict[str, dict[str, Any]]
    rows: dict[str, dict[str, Any]]
    raws: dict[str, Any]

    @property
    def shown(self) -> set[str]:
        return {k for k, v in self.states.items() if v == pilot_rights.DISPLAYABLE}

    def links(self) -> dict[str, dict[str, Any]]:
        """Fonte (id curto) → documento exibível ligado a ela; ocultos não aparecem."""
        if self.population is None:
            return {}
        return {
            d["source"].split(":", 1)[1]: {"pilot_id": d["pilot_id"], "basis": d["identity_basis"]}
            for d in self.population["documents"]
            if d["pilot_id"] in self.shown and d["source"] is not None
        }


def _unavailable(reason: str) -> Snapshot:
    return Snapshot(False, reason, None, None, {}, {}, {}, {})


class PilotView:
    def __init__(
        self,
        population_dir: Path,
        rights: Path | None,
        clock: Callable[[], datetime] = lambda: datetime.now(timezone.utc),
    ) -> None:
        self.population_dir = population_dir
        self.rights = rights
        self.clock = clock

    def snapshot(self) -> Snapshot:
        try:
            opened = population.reopen(self.population_dir)
        except (ContractError, PersistenceError, OSError, KeyError, ValueError):
            # Qualquer falha de reabertura (selo, execução, ARIE/1) fecha o piloto inteiro.
            return _unavailable("POPULATION_UNAVAILABLE")
        value, digest = opened["value"], opened["population_sha256"]
        run = Path(value["run"]["path"])
        results = unseal(run / "results.json")
        rows = {p["target_id"]: p for p in results["processed"]}
        try:
            policy = pilot_rights.load(self.rights)
            decisions = pilot_rights.latest(policy)
            if policy["population_sha256"] != digest:
                raise ContractError("PILOT_RIGHTS_POPULATION_MISMATCH")
        except (ContractError, OSError):
            decisions, policy = {}, None
        now = self.clock()
        states: dict[str, str] = {}
        raws: dict[str, Any] = {}
        repository = SQLiteDocumentRepository(Path(value["run"]["state"]) / "documents.sqlite3")
        try:
            for d in value["documents"]:
                item = d["document"]
                try:
                    raw = repository.get(item["document_id"], item["document_version"])
                except Exception:  # documento ilegível ou adulterado: nunca exibível
                    raw = None
                if raw is None or raw.content_sha256 != item["content_sha256"]:
                    states[d["pilot_id"]] = "DOCUMENT_UNAVAILABLE"
                    continue
                raws[d["pilot_id"]] = raw
                states[d["pilot_id"]] = (
                    "NO_RIGHTS_POLICY"
                    if policy is None
                    else pilot_rights.state(decisions.get(d["pilot_id"]), d, now)
                )
        finally:
            repository.close()
        return Snapshot(
            True,
            None if policy is not None else "NO_RIGHTS_POLICY",
            value,
            digest,
            states,
            decisions,
            {d["pilot_id"]: rows[d["target_id"]] for d in value["documents"]},
            raws,
        )

    # -- projeções -------------------------------------------------------------------------

    @staticmethod
    def counts(snap: Snapshot) -> dict[str, Any]:
        if snap.population is None:
            return {
                "admitted": None,
                "displayable": 0,
                "not_displayable": None,
                "linked_sources": 0,
                "condition": population.CONDITION,
            }
        admitted = len(snap.population["documents"])
        shown = len(snap.shown)
        return {
            "admitted": admitted,
            "displayable": shown,
            "not_displayable": admitted - shown,
            "linked_sources": len(snap.links()),
            "condition": population.CONDITION,
        }

    def _summary(self, snap: Snapshot, d: Mapping[str, Any]) -> dict[str, Any]:
        raw = snap.raws[d["pilot_id"]]
        metadata = json.loads(raw.metadata_json or "{}")
        stages = snap.rows[d["pilot_id"]]["row"]["analysis"]["stages"]
        c = stages["classification"]["result"]
        e = stages["extraction"]["result"]
        s = stages["summarization"]["result"]
        z = stages["prioritization"]["result"]
        decision = snap.decisions[d["pilot_id"]]
        return {
            "pilot_id": d["pilot_id"],
            "target_id": d["target_id"],
            "role": d["role"],
            "substitutes": d["substitutes"],
            "label": population.LABEL,
            "scientific_status": d["scientific_status"],
            "human_review": d["human_review"],
            "title": raw.title,
            "journal": metadata.get("journal"),
            "publication_date": raw.published_at_raw,
            "pmid": d["observed"]["pmid"],
            "dois": d["observed"]["dois"],
            "source": d["source"].split(":", 1)[1] if d["source"] else None,
            "identity_basis": d["identity_basis"],
            "dimension_declared": d["dimension_declared"],
            "a05": None if c is None else {"label": c["label"], "decision": c["decision"]},
            "a06": None
            if e is None
            else {"mentions": len(e["mentions"]), "events": len(e["events"])},
            "a08": None if s is None else {"status": s["status"], "sentences": len(s["evidence"])},
            "s34": None
            if z is None
            else {
                "review_priority": z["decision"]["review_priority"],
                "reason_code": z["decision"]["reason_code"],
            },
            "display": {
                "purpose": decision["purpose"],
                "scope": decision["scope"],
                "basis": decision["basis"],
                "valid_until": decision["valid_until"],
            },
        }

    def overview(self) -> dict[str, Any]:
        snap = self.snapshot()
        value = snap.population
        documents = (
            [self._summary(snap, d) for d in value["documents"] if d["pilot_id"] in snap.shown]
            if value is not None
            else []
        )
        return {
            "presentation_version": VERSION,
            "label": population.LABEL,
            "available": snap.available,
            "unavailable_reason": snap.reason,
            "counts": self.counts(snap),
            "documents": documents,
            "diagnostics": [] if value is None else value["diagnostics"],
            "integrity": None
            if value is None
            else {
                "population_sha256": snap.population_sha256,
                "run_id": value["run"]["run_id"],
                "mode": value["run"]["mode"],
                "profile_id": value["run"]["profile_id"],
                "profile_sha256": value["run"]["profile_sha256"],
                "run_status": value["run"]["status"],
                "receipt_sha256": value["run"]["files"]["receipt.json"],
                "reopened": True,
                "replay_equivalent": None
                if value["replay"] is None
                else value["replay"]["equivalent"],
            },
            "validity": {
                "alert_authorized": False,
                "scientific_evaluation": "NOT_PERFORMED",
                "human_review": "NOT_PERFORMED",
                "llm_calls": 0,
            },
            "limitations": list(LIMITATIONS),
        }

    def document(self, pilot_id: str) -> dict[str, Any] | None:
        snap = self.snapshot()
        if snap.population is None or pilot_id not in snap.shown:
            return None
        d = next(x for x in snap.population["documents"] if x["pilot_id"] == pilot_id)
        processed = snap.rows[pilot_id]
        row = processed["row"]
        prepared = row["prepared"]
        stages = row["analysis"]["stages"]
        raw = snap.raws[pilot_id]

        def span(evidence: Mapping[str, Any]) -> str:
            text = (
                prepared["prepared_text"]
                if evidence["field"] == "prepared_text"
                else prepared["normalized_title"]
            )
            return str(text[evidence["start"] : evidence["end"]])

        c, e = stages["classification"]["result"], stages["extraction"]["result"]
        s, z = stages["summarization"]["result"], stages["prioritization"]["result"]
        mentions = {} if e is None else {m["mention_id"]: m for m in e["mentions"]}
        sentences = (
            []
            if s is None
            else [
                {
                    "text": x["text"],
                    "field": x["span"]["field"],
                    "literal": span(x["span"]) == x["text"],
                }
                for x in s["evidence"]
            ]
        )
        metadata = json.loads(raw.metadata_json or "{}")
        return {
            "presentation_version": VERSION,
            "document": {
                **self._summary(snap, d),
                "abstract": raw.original_text,
                "content_scope": metadata.get("content_scope"),
                "languages": metadata.get("languages"),
                "publication_types": metadata.get("publication_types"),
            },
            "acquisition": {
                "decision": "ADMITTED",
                "requests": len(d["responses"]),
                "response_sha256": d["responses"],
                "substitutes": d["substitutes"],
            },
            "stages": {name: v["status"] for name, v in stages.items()},
            "errors": processed["errors"],
            "a04": {
                "prepared_id": prepared["prepared_id"],
                "output_sha256": prepared["output_sha256"],
                "language": prepared["language"],
                "characters": len(prepared["prepared_text"]),
                "warnings": prepared["warnings"],
                "transformation_version": prepared["transformation_version"],
            },
            "a05": None
            if c is None
            else {
                "decision": c["decision"],
                "label": c["label"],
                "reason_code": c["reason_code"],
                "evidence": [span(x) for x in c["evidence"]],
                "classifier": c["classifier_id"],
            },
            "a06": None
            if e is None
            else {
                "state": e["state"],
                "mentions": [
                    {
                        "category": m["category"],
                        "text": m["text"],
                        "normalized": m["normalized"],
                        "field": m["evidence"]["field"],
                        "snippet": span(m["evidence"]),
                        "rule_id": m["rule_id"],
                    }
                    for m in e["mentions"]
                ],
                "events": e["events"],
            },
            "a08": None
            if s is None
            else {
                "status": s["status"],
                "structurally_valid": s["status"] == "SUMMARIZED"
                and all(x["literal"] for x in sentences),
                "sentences": sentences,
                "limitations": s["limitations"],
            },
            "s34": None
            if z is None
            else {
                "review_priority": z["decision"]["review_priority"],
                "reason_code": z["decision"]["reason_code"],
                "state": z["state"],
                "signal_candidate": z["signal_candidate"],
                "requires_human_review": z["requires_human_review"],
                "review_performed": False,
                "alert_authorized": z["alert_authorized"],
                "supporting_mentions": [
                    mentions[m]["text"] for m in z["decision"]["mention_ids"] if m in mentions
                ],
                "event_reviews": z["decision"]["event_reviews"],
                "limitations": z["limitations"],
            },
            "integrity": {
                "document_id": d["document"]["document_id"],
                "document_version": d["document"]["document_version"],
                "content_sha256": d["document"]["content_sha256"],
                "row_sha256": d["analysis"]["row_sha256"],
                "analysis_configuration_sha256": d["analysis"]["configuration_sha256"],
                "condition": d["analysis"]["condition"],
                "run_id": snap.population["run"]["run_id"],
                "population_sha256": snap.population_sha256,
            },
            "limitations": list(LIMITATIONS),
        }
