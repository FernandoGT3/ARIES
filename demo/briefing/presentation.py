"""Leitura somente leitura do Briefing selado para o portal (contrato ``aries-briefing-presentation-v1``).

Cada consulta reabre o registro e confere recibo e partes; nada é recalculado. O texto
original dos reportes só sai na consulta de um período, nunca na visão geral.

Direitos de exibição (E2-F1): o registro é um retrato do momento da geração. A cada consulta,
o estado de exibição de cada documento E23 é revalidado pela vista C0 do portal S51 (mesmo
mecanismo de direitos do detalhe S51). Se o documento não estiver exibível agora — ou se a
vista não estiver configurada (falha fechada) —, título, data de publicação, rótulos e
contagens por etapa e justificativas A09 são redigidos; ficam só estados e encaminhamentos.
Nas três rotas, o vínculo desse documento com o acervo também sai, e a fonte pública ligada a
ele fica indistinguível de uma fonte sem documento ARIES: a política S51 (seção 7 de
``docs/s51-portal-integration-v1.md``) não projeta a identidade bibliográfica de documento não
exibível, e marcar a URL pública como "analisada" revelaria essa identidade. Pela mesma razão,
as contagens públicas (por período, por fonte e de cobertura) são recalculadas na leitura só com
vínculos exibíveis; o registro selado guarda a cobertura real. A referência externa em si
(título e URL registrados pelo ChatGPT) continua exibível.
Referências internas da exportação (caminhos de origem, IDs de reporte) não saem pela API.
"""

from __future__ import annotations

import re
from collections import Counter
from collections.abc import Mapping
from pathlib import Path
from typing import Any, Protocol

from aries.contracts import ContractError

from .pilot import PilotView
from .record import reopen

PRESENTATION_VERSION = "aries-briefing-presentation-v1"
ARCHIVE = "archive"
DISPLAYABLE = "DISPLAYABLE"
REDACTED = "REDACTED"
_PERIOD = re.compile(r"\d{4}-\d{2}-\d{2}")
_INTERNAL_PERIOD_FIELDS = ("briefing_id", "report_reference")
_A09_PUBLIC = ("area", "routing", "display_state")


class DisplayView(Protocol):
    def overview(self) -> dict[str, Any]: ...


def valid_period(value: str) -> bool:
    return value == ARCHIVE or _PERIOD.fullmatch(value) is not None


def _public_period(period: dict[str, Any]) -> dict[str, Any]:
    return {k: v for k, v in period.items() if k not in _INTERNAL_PERIOD_FIELDS}


def redact_document(document: dict[str, Any]) -> dict[str, Any]:
    """Mantém identidade técnica, posição, categoria e estados; retira o resto e os vínculos."""
    conditions: dict[str, Any] = {}
    for name, view in document["conditions"].items():
        kept = {"query_identity": view["query_identity"], "display_state": REDACTED}
        if "stages" in view:
            kept["stages"] = {
                stage: {"status": values["status"]} for stage, values in view["stages"].items()
            }
        else:
            kept["populations"] = view["populations"]
            kept["variants"] = {}
        conditions[name] = kept
    return {
        **document,
        "display_state": REDACTED,
        "title": None,
        "publication_date": None,
        "candidate_id": None,
        "s51a_candidate": None,
        "conditions": conditions,
        # Vínculos com o acervo também saem: com a URL pública da fonte, reconstruiriam a
        # identidade bibliográfica que o S51 oculta para documento não exibível.
        "chatgpt": {"sources": [], "findings": [], "periods": []},
        "a09": {
            name: {
                **{k: view[k] for k in _A09_PUBLIC},
                "display_state": REDACTED,
                "record_id": view["record_id"],
                "score": None,
                "reason_code": "REDACTED",
                "review_indication": view["review_indication"],
                "review_performed": view["review_performed"],
            }
            for name, view in document["a09"].items()
        },
    }


def public_source(
    source: dict[str, Any],
    shown: set[str],
    pilot: Mapping[str, Mapping[str, Any]] | None = None,
) -> dict[str, Any]:
    """Fonte como referência pública; sem documento exibível, nada indica análise ARIES.

    E23 e piloto ficam em campos separados: ``aries_processed`` continua significando E23.
    ``pilot`` só contém documentos do piloto exibíveis agora (E3-D).
    """
    link = (pilot or {}).get(source["source_id"])
    base = {
        **source,
        "pilot_document": link["pilot_id"] if link else None,
        "pilot_identity_basis": list(link["basis"]) if link else None,
    }
    if source["e23"] is None or source["e23"] in shown:
        return base
    return {
        **base,
        "e23": None,
        "s51a_candidate": None,
        "identity_basis": None,
        "aries_processed": False,
    }


def restat(
    stats: dict[str, Any], cited: set[str], processed: set[str], pilot: set[str] | None = None
) -> dict[str, Any]:
    """Contagens de um conjunto de fontes citadas com o processamento visível agora."""
    visible = len(cited & processed)
    return {
        **stats,
        "aries_processed": visible,
        "not_processed": len(cited) - visible,
        "pilot_processed": len(cited & (pilot or set())),
    }


def _a05(document: dict[str, Any], condition: str) -> str:
    """Pertinência AMR atribuída pelo A05 numa condição; nenhum rótulo novo é criado."""
    stage = document["conditions"].get(condition, {}).get("stages", {}).get("A05", {})
    if stage.get("decision") == "abstained":
        return "abstained"
    label = stage.get("label")
    return label if isinstance(label, str) else "unavailable"


def period_themes(
    period: dict[str, Any], documents: dict[str, dict[str, Any]], shown: set[str]
) -> dict[str, Any]:
    """Três dimensões distintas por período, sem rótulo novo.

    - Saúde Única: dimensões registradas pelo ChatGPT nos achados (material externo).
    - Destaque editorial: já está em ``stats.finding_types`` (tipos de achado do reporte).
    - Pertinência AMR: rótulo A05 dos documentos E23 ligados, só os exibíveis agora.
    """
    dimensions: Counter[str] = Counter()
    recorded = 0
    for finding in period["findings"]:
        values = finding.get("one_health_dimensions") or []
        recorded += bool(values)
        dimensions.update(values)
    linked = sorted({d for f in period["findings"] for d in f["aries_documents"] if d in shown})
    return {
        "one_health_dimensions": dict(sorted(dimensions.items())),
        "findings_with_dimensions": recorded,
        "aries_documents": len(linked),
        "a05_pertinence": {
            condition: dict(sorted(Counter(_a05(documents[d], condition) for d in linked).items()))
            for condition in ("C0", "C1-v2")
        },
    }


class BriefingPresentation:
    def __init__(
        self, output: Path, display: DisplayView | None = None, pilot: PilotView | None = None
    ) -> None:
        self.output = output
        self.display = display
        self.pilot = pilot
        self._envelope()  # falha cedo se o registro não reabrir

    def _envelope(self) -> tuple[dict[str, Any], dict[str, Any]]:
        opened = reopen(self.output)
        receipt = opened["receipt"]
        return opened, {
            "presentation_version": PRESENTATION_VERSION,
            "briefing_sha256": receipt["parts"]["overview"],
            "generated_at": receipt["generated_at"],
        }

    def _live_display(self) -> dict[str, str]:
        """Estado de exibição atual por ``example_id``; vazio quando não há vista (falha fechada)."""
        if self.display is None:
            return {}
        return {
            item["candidate_id"]: item["display_state"] for item in self.display.overview()["items"]
        }

    def _shown(self, opened: dict[str, Any]) -> set[str]:
        """Documentos E23 exibíveis agora: exibíveis na geração e na vista viva."""
        live = self._live_display()
        return {
            d["example_id"]
            for d in opened["overview"]["documents"]
            if d["display_state"] == DISPLAYABLE and live.get(d["example_id"]) == DISPLAYABLE
        }

    def _pilot_links(self) -> tuple[dict[str, dict[str, Any]], dict[str, Any] | None]:
        """Vínculos fonte → documento do piloto exibível agora, e as contagens do piloto."""
        if self.pilot is None:
            return {}, None
        snap = self.pilot.snapshot()
        return snap.links(), PilotView.counts(snap)

    def _public(
        self, opened: dict[str, Any]
    ) -> tuple[set[str], dict[str, dict[str, Any]], dict[str, Any] | None]:
        shown = self._shown(opened)
        links, pilot_counts = self._pilot_links()
        sources = {
            s["source_id"]: public_source(s, shown, links) for s in opened["sources"]["sources"]
        }
        return shown, sources, pilot_counts

    @staticmethod
    def _with_pilot(
        finding: dict[str, Any], sources: Mapping[str, dict[str, Any]]
    ) -> dict[str, Any]:
        pilot = sorted(
            {
                sources[s]["pilot_document"]
                for s in finding["sources"]
                if sources[s]["pilot_document"]
            }
        )
        return {**finding, "pilot_documents": pilot}

    def pilot_overview(self) -> dict[str, Any]:
        _, envelope = self._envelope()
        if self.pilot is None:
            return {**envelope, "pilot": None}
        return {**envelope, "pilot": self.pilot.overview()}

    def pilot_document(self, pilot_id: str) -> dict[str, Any] | None:
        if self.pilot is None:
            return None
        _, envelope = self._envelope()
        found = self.pilot.document(pilot_id)
        return None if found is None else {**envelope, **found}

    def overview(self) -> dict[str, Any]:
        opened, envelope = self._envelope()
        overview = opened["overview"]
        shown, sources, pilot_counts = self._public(opened)
        processed = {k for k, s in sources.items() if s["aries_processed"]}
        piloted = {k for k, s in sources.items() if s["pilot_document"]}
        documents = [
            d if d["example_id"] in shown else redact_document(d) for d in overview["documents"]
        ]
        cited = {k for k, s in sources.items() if s["periods"]}
        missing = cited - processed
        stats = overview["stats"]
        public_stats = {
            **stats,
            "e23_with_chatgpt_mentions": sum(bool(d["chatgpt"]["findings"]) for d in documents),
            "e23_in_weekly_reports": sum(bool(d["chatgpt"]["periods"]) for d in documents),
            "sources": {
                **stats["sources"],
                "aries_processed": len(processed),
                "not_processed": len(sources) - len(processed),
            },
            "sources_in_reports_not_processed": len(missing),
            "report_coverage": {
                **stats["report_coverage"],
                "cited_in_reports": len(cited),
                "processed": len(cited & processed),
                "not_processed": len(missing),
                "not_processed_linked_to_s51a_candidate": sum(
                    sources[k]["s51a_candidate"] is not None for k in missing
                ),
            },
            # Piloto E3-B em indicadores próprios; o E23 acima mantém o significado histórico.
            "pilot": pilot_counts,
            "report_coverage_pilot": {
                "cited_in_reports": len(cited),
                "with_pilot_document": len(cited & piloted),
            },
        }
        archive_cited = {s for f in opened["archive"]["findings"] for s in f["sources"]}
        full = {p["period_id"]: p for p in opened["periods"]["periods"]}
        by_id = {d["example_id"]: d for d in overview["documents"]}
        return {
            **envelope,
            **{k: overview[k] for k in ("validity", "limitations")},
            "stats": public_stats,
            "periods": [
                {
                    **_public_period(p),
                    "stats": restat(p["stats"], set(p["sources"]), processed, piloted),
                    "themes": period_themes(full[p["period_id"]], by_id, shown),
                }
                for p in overview["periods"]
            ],
            "documents": documents,
            "inputs": overview["inputs"],
            "display_revalidated": self.display is not None,
            "archive": {
                "findings": len(opened["archive"]["findings"]),
                "stats": restat(opened["archive"]["stats"], archive_cited, processed, piloted),
            },
        }

    def period(self, period: str) -> dict[str, Any] | None:
        if not valid_period(period):
            raise ContractError("BRIEFING_PERIOD_INVALID")
        opened, envelope = self._envelope()
        if period == ARCHIVE:
            value: dict[str, Any] | None = {
                "period_id": ARCHIVE,
                "findings": opened["archive"]["findings"],
                "stats": opened["archive"]["stats"],
            }
        else:
            found = next(
                (p for p in opened["periods"]["periods"] if p["period_id"] == period), None
            )
            value = _public_period(found) if found is not None else None
        if value is None:
            return None
        shown, sources, _ = self._public(opened)
        processed = {k for k, s in sources.items() if s["aries_processed"]}
        piloted = {k for k, s in sources.items() if s["pilot_document"]}
        cited = {s for f in value["findings"] for s in f["sources"]} | set(value.get("sources", []))
        value = {
            **value,
            "findings": [
                self._with_pilot(
                    {**f, "aries_documents": [d for d in f["aries_documents"] if d in shown]},
                    sources,
                )
                for f in value["findings"]
            ],
            "stats": restat(value["stats"], cited, processed, piloted),
        }
        if period != ARCHIVE:
            by_id = {d["example_id"]: d for d in opened["overview"]["documents"]}
            value["themes"] = period_themes(value, by_id, shown)
        return {**envelope, "period": value, "sources": [sources[s] for s in sorted(cited)]}

    def sources(self) -> dict[str, Any]:
        opened, envelope = self._envelope()
        _, sources, _ = self._public(opened)
        return {**envelope, "sources": [sources[k] for k in sorted(sources)]}
