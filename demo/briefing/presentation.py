"""Leitura somente leitura do Briefing selado para o portal (contrato ``aries-briefing-presentation-v1``).

Cada consulta reabre o registro e confere recibo e partes; nada é recalculado. O texto
original dos reportes só sai na consulta de um período, nunca na visão geral.

Direitos de exibição (E2-F1): o registro é um retrato do momento da geração. A cada consulta,
o estado de exibição de cada documento E23 é revalidado pela vista C0 do portal S51 (mesmo
mecanismo de direitos do detalhe S51). Se o documento não estiver exibível agora — ou se a
vista não estiver configurada (falha fechada) —, título, data de publicação, rótulos e
contagens por etapa e justificativas A09 são redigidos; ficam só estados e encaminhamentos.
Nas três rotas, o vínculo desse documento com o acervo (fontes, achados, reportes, candidato
S51-A) também sai, para que a URL pública de uma fonte não reconstrua a identidade que o S51
oculta; a referência externa em si (título e URL registrados pelo ChatGPT) é preservada.
Referências internas da exportação (caminhos de origem, IDs de reporte) não saem pela API.
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any, Protocol

from aries.contracts import ContractError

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
    """Mantém identidade, posição, categoria, estados e menções do acervo; retira o resto."""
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


def public_source(source: dict[str, Any], shown: set[str]) -> dict[str, Any]:
    """Referência externa pública preservada; vínculo com documento E23 oculto é retirado."""
    if source["e23"] is None or source["e23"] in shown:
        return {**source, "e23_redacted": False}
    return {
        **source,
        "e23": None,
        "s51a_candidate": None,
        "identity_basis": None,
        "e23_redacted": True,
    }


class BriefingPresentation:
    def __init__(self, output: Path, display: DisplayView | None = None) -> None:
        self.output = output
        self.display = display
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

    def overview(self) -> dict[str, Any]:
        opened, envelope = self._envelope()
        overview = opened["overview"]
        shown = self._shown(opened)
        documents = [
            d if d["example_id"] in shown else redact_document(d) for d in overview["documents"]
        ]
        return {
            **envelope,
            **{k: overview[k] for k in ("stats", "validity", "limitations")},
            "periods": [_public_period(p) for p in overview["periods"]],
            "documents": documents,
            "inputs": overview["inputs"],
            "display_revalidated": self.display is not None,
            "archive": {
                "findings": len(opened["archive"]["findings"]),
                "stats": opened["archive"]["stats"],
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
        shown = self._shown(opened)
        value = {
            **value,
            "findings": [
                {**f, "aries_documents": [d for d in f["aries_documents"] if d in shown]}
                for f in value["findings"]
            ],
        }
        cited = {s for f in value["findings"] for s in f["sources"]} | set(value.get("sources", []))
        sources = [
            public_source(s, shown) for s in opened["sources"]["sources"] if s["source_id"] in cited
        ]
        return {**envelope, "period": value, "sources": sources}

    def sources(self) -> dict[str, Any]:
        opened, envelope = self._envelope()
        shown = self._shown(opened)
        return {
            **envelope,
            "sources": [public_source(s, shown) for s in opened["sources"]["sources"]],
        }
