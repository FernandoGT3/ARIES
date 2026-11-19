"""Regra única de cobertura das fontes citadas nos reportes (catálogo, Briefing e testes).

- **Citada em reporte**: a fonte é citada diretamente por um reporte semanal (``CITES`` a
  partir de ``chatgpt-briefing:``) ou por um achado contido nesse reporte (``CONTAINS`` +
  ``CITES``).
- **Processada pelo ARIES**: a fonte tem vínculo ``SAME_DOCUMENT`` com um documento do E23,
  único conjunto analisado pelos agentes. Vínculo apenas com candidato do inventário S51-A não
  conta: candidatos não admitidos nunca foram analisados.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from typing import Any

RULE = (
    "Fonte citada em reporte = citada pelo reporte ou por achado contido nele; processada pelo "
    "ARIES = vínculo SAME_DOCUMENT com documento E23 (candidato S51-A não conta)."
)


def report_citations(
    entities: Mapping[str, Mapping[str, Any]], links: Iterable[Mapping[str, Any]]
) -> dict[str, set[str]]:
    """Fonte → datas dos reportes que a citam, direta ou indiretamente."""
    links = list(links)
    contained: dict[str, set[str]] = {}
    for link in links:
        if link["relation"] == "CONTAINS" and link["from_id"].startswith("chatgpt-briefing:"):
            contained.setdefault(link["to_id"], set()).add(entities[link["from_id"]]["report_date"])
    cited: dict[str, set[str]] = {}
    for link in links:
        if link["relation"] != "CITES" or not link["to_id"].startswith("external-source:"):
            continue
        origin = link["from_id"]
        if origin.startswith("chatgpt-briefing:"):
            dates = {entities[origin]["report_date"]}
        else:
            dates = contained.get(origin, set())
        if dates:
            cited.setdefault(link["to_id"], set()).update(dates)
    return cited


def processed_by_aries(links: Iterable[Mapping[str, Any]]) -> set[str]:
    return {
        link["from_id"]
        for link in links
        if link["relation"] == "SAME_DOCUMENT" and link["to_id"].startswith("e23:")
    }


def report_coverage(
    entities: Mapping[str, Mapping[str, Any]], links: Iterable[Mapping[str, Any]]
) -> dict[str, Any]:
    links = list(links)
    cited = set(report_citations(entities, links))
    processed = processed_by_aries(links)
    candidates = {
        link["from_id"]
        for link in links
        if link["relation"] == "SAME_DOCUMENT" and link["to_id"].startswith("s51a-candidate:")
    }
    missing = cited - processed
    return {
        "rule": RULE,
        "cited_in_reports": len(cited),
        "processed": len(cited & processed),
        "not_processed": len(missing),
        "not_processed_linked_to_s51a_candidate": len(missing & candidates),
    }
