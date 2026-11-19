"""Leitura somente leitura do Briefing selado para o portal (contrato ``aries-briefing-presentation-v1``).

Cada consulta reabre o registro e confere recibo e partes; nada é recalculado. O texto
original dos reportes só sai na consulta de um período, nunca na visão geral.
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

from aries.contracts import ContractError

from .record import reopen

PRESENTATION_VERSION = "aries-briefing-presentation-v1"
ARCHIVE = "archive"
_PERIOD = re.compile(r"\d{4}-\d{2}-\d{2}")


def valid_period(value: str) -> bool:
    return value == ARCHIVE or _PERIOD.fullmatch(value) is not None


class BriefingPresentation:
    def __init__(self, output: Path) -> None:
        self.output = output
        self._envelope()  # falha cedo se o registro não reabrir

    def _envelope(self) -> tuple[dict[str, Any], dict[str, Any]]:
        opened = reopen(self.output)
        receipt = opened["receipt"]
        return opened, {
            "presentation_version": PRESENTATION_VERSION,
            "briefing_sha256": receipt["parts"]["overview"],
            "generated_at": receipt["generated_at"],
        }

    def overview(self) -> dict[str, Any]:
        opened, envelope = self._envelope()
        overview = opened["overview"]
        return {
            **envelope,
            **{
                k: overview[k] for k in ("stats", "periods", "documents", "validity", "limitations")
            },
            "inputs": overview["inputs"],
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
            value = next(
                (p for p in opened["periods"]["periods"] if p["period_id"] == period), None
            )
        if value is None:
            return None
        cited = {s for f in value["findings"] for s in f["sources"]} | set(value.get("sources", []))
        sources = [s for s in opened["sources"]["sources"] if s["source_id"] in cited]
        return {**envelope, "period": value, "sources": sources}

    def sources(self) -> dict[str, Any]:
        opened, envelope = self._envelope()
        return {**envelope, "sources": opened["sources"]["sources"]}
