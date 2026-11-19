"""Composição determinística do Briefing a partir do catálogo E1 e das vistas do portal.

``aries_view`` lê as vistas já usadas pelo portal (C0, C1-v2, C1-v3 e fila A09) e devolve,
por documento E23, só estados, contagens e identidades de consulta; títulos e datas seguem o
estado de exibição dessas vistas. ``compose`` não consulta rede nem modelos e não cria
afirmações novas: agrupa, conta e liga registros existentes.
"""

from __future__ import annotations

from collections import Counter, defaultdict
from collections.abc import Mapping
from typing import Any

from briefing_catalog.catalog import Catalog
from briefing_catalog.metrics import report_coverage
from demo.s51.source_link import safe_url

from . import SCHEMA, VERSION

A09_CONDITIONS = ("C0", "C1-v2")
LIMITATIONS = (
    "Reportes e achados do ChatGPT são material externo do responsável: não são evidência "
    "primária, gold nem resultado dos agentes ARIES.",
    "Vínculo entre fonte e documento E23 é identidade bibliográfica exata (DOI, PMID ou URL); "
    "não verifica conteúdo, disponibilidade ou direitos da fonte.",
    "Fontes pendentes não foram reverificadas; um link existente não comprova a fonte.",
    "Só os 23 documentos do E23 têm análise ARIES (C0, C1-v2, C1-v3, A09 consultiva); as demais "
    "fontes citadas não foram processadas pelos agentes.",
    "O E23 é seleção histórica (S51-A), não coleta dos agentes, e serve a desenvolvimento, "
    "demonstração e regressão, não a validação independente.",
    "A A09 é consultiva: sem alerta, sem risco calibrado e sem revisão humana registrada.",
    "Reconstruções retrospectivas de 14/11 não comprovam execução automática nas datas cobertas.",
    "Nenhuma síntese global foi gerada; o Briefing só agrega e conta registros existentes.",
)


def aries_view(
    c0: Any, c1v2: Any, c1v3: Any, a09: Any
) -> tuple[dict[str, dict[str, Any]], dict[str, Any]]:
    """Resultados ARIES por ``example_id`` do E23 e identidades das vistas lidas."""
    documents: dict[str, dict[str, Any]] = defaultdict(dict)
    inputs: dict[str, Any] = {}
    for name, adapter in (("C0", c0), ("C1-v2", c1v2)):
        overview = adapter.overview()
        inputs[name] = (
            overview["execution"]["results_sha256"] if name == "C0" else overview["manifest_sha256"]
        )
        for item in overview["items"]:
            entry = documents[item["candidate_id"]]
            entry.setdefault("rank", item["rank"])
            entry.setdefault("category", item["category"])
            if name == "C0":
                entry["title"] = item["title"]
                entry["display_state"] = item["display_state"]
            entry.setdefault("conditions", {})[name] = {
                "query_identity": item["query_identity"],
                "display_state": item["display_state"],
                "stages": item["stages"],
            }
    overview = c1v3.overview()
    inputs["C1-v3"] = overview["closure_sha256"]
    for item in overview["items"]:
        entry = documents[item["candidate_id"]]
        entry.setdefault("conditions", {})["C1-v3"] = {
            "query_identity": item["query_identity"],
            "display_state": item["display_state"],
            "populations": item["populations"],
            "variants": {
                variant: {k: values.get(k) for k in (
                    "a06_status", "a08_status", "summary_status", "summary_spans",
                )}
                for variant, values in sorted(item["conditions"].items())
            },
        }  # fmt: skip
    a09_overview = a09.overview()
    inputs["A09"] = a09_overview["manifest_sha256"]
    for condition in A09_CONDITIONS:
        for item in a09.queue(condition)["items"]:
            documents[item["candidate_id"]].setdefault("a09", {})[condition] = {
                k: item[k]
                for k in (
                    "record_id", "area", "routing", "score", "reason_code",
                    "review_indication", "review_performed", "display_state",
                )
            }  # fmt: skip
    return dict(documents), inputs


def _counts(values: list[str]) -> dict[str, int]:
    return dict(sorted(Counter(values).items()))


def compose(
    catalog: Catalog, aries: Mapping[str, Mapping[str, Any]], inputs: Mapping[str, Any]
) -> dict[str, Any]:
    entities, links = catalog.entities(), catalog.links()
    imports = catalog.imports()
    outgoing: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for link in links:
        outgoing[link["from_id"]].append(link)

    def targets(entity_id: str, relation: str, prefix: str) -> list[str]:
        return sorted(
            link["to_id"] for link in outgoing[entity_id]
            if link["relation"] == relation and link["to_id"].startswith(prefix)
        )  # fmt: skip

    def short(entity_id: str) -> str:
        return entity_id.split(":", 1)[1]

    sources: dict[str, dict[str, Any]] = {}
    for entity_id, e in sorted(entities.items()):
        if e["kind"] != "EXTERNAL_SOURCE":
            continue
        record = e["record"]
        e23 = [short(t) for t in targets(entity_id, "SAME_DOCUMENT", "e23:")]
        sources[short(entity_id)] = {
            "source_id": short(entity_id),
            "title": record["title_original_recorded"],
            "url": safe_url(record["canonical_url"]),
            "doi": record["doi"],
            "pmid": record["pmid"],
            "verification_status": e["verification_status"],
            "verification_class": e["verification_class"],
            "e23": e23[0] if e23 else None,
            "s51a_candidate": next(
                (short(t) for t in targets(entity_id, "SAME_DOCUMENT", "s51a-candidate:")), None
            ),
            "identity_basis": next(
                (
                    link["basis"]
                    for link in outgoing[entity_id]
                    if link["relation"] == "SAME_DOCUMENT" and link["to_id"].startswith("e23:")
                ),
                None,
            ),  # fmt: skip
            "aries_processed": bool(e23),
            "findings": [],
            "periods": [],
        }

    def finding_view(entity_id: str) -> dict[str, Any]:
        e = entities[entity_id]
        record = e["record"]
        cited = [short(t) for t in targets(entity_id, "CITES", "external-source:")]
        return {
            "finding_id": short(entity_id),
            "title": record["title"],
            "type": e["content_type"],
            "provenance_class": e["provenance_class"],
            "publication_date": e["publication_date"],
            "identified_at": e["generated_at"],
            "description": record["description"],
            "evidence_presented": record["evidence_presented"],
            "limitations_uncertainties": record["limitations_uncertainties"],
            "monitoring_reason": record["monitoring_reason"],
            # Dimensões registradas pela exportação do ChatGPT; descritivas, não rótulo ARIES.
            "one_health_dimensions": sorted(record["one_health_dimensions"] or []),
            "sources": cited,
            "aries_documents": sorted({sources[s]["e23"] for s in cited if sources[s]["e23"]}),
            "scientific_status": e["scientific_status"],
        }

    def stats(findings: list[dict[str, Any]], cited: list[str]) -> dict[str, Any]:
        return {
            "findings": len(findings),
            "finding_types": _counts([f["type"] for f in findings]),
            "sources": len(cited),
            "verification": _counts([sources[s]["verification_class"] for s in cited]),
            "aries_processed": sum(sources[s]["aries_processed"] for s in cited),
            "not_processed": sum(not sources[s]["aries_processed"] for s in cited),
        }

    periods = []
    in_briefings: set[str] = set()
    briefings = sorted(
        (e for e in entities.values() if e["kind"] == "CHATGPT_BRIEFING"),
        key=lambda e: (e["report_date"], e["entity_id"]),
    )
    for e in briefings:
        record = e["record"]
        finding_ids = targets(e["entity_id"], "CONTAINS", "chatgpt-finding:")
        in_briefings.update(finding_ids)
        findings = [finding_view(f) for f in finding_ids]
        cited = sorted(
            {short(t) for t in targets(e["entity_id"], "CITES", "external-source:")}
            | {s for f in findings for s in f["sources"]}
        )
        for s in cited:
            sources[s]["periods"].append(e["report_date"])
        periods.append(
            {
                "period_id": e["report_date"],
                "briefing_id": short(e["entity_id"]),
                "title": record["title"],
                "report_date": e["report_date"],
                "coverage": e["coverage"],
                "provenance_class": e["provenance_class"],
                "completeness": e["completeness"],
                "generated_at": e["generated_at"],
                "generated_at_basis": e["generated_at_basis"],
                "recovered_at": e["recovered_at"],
                "report_reference": e["report_reference"],
                "limitations": list(record["limitations"]),
                "original_text": record["original_text"],
                "findings": findings,
                "sources": cited,
                "stats": stats(findings, cited),
            }
        )
    outside = [
        finding_view(entity_id)
        for entity_id, e in sorted(entities.items())
        if e["kind"] == "CHATGPT_FINDING" and entity_id not in in_briefings
    ]
    for entity_id, e in entities.items():
        if e["kind"] == "CHATGPT_FINDING":
            for s in targets(entity_id, "CITES", "external-source:"):
                sources[short(s)]["findings"].append(short(entity_id))
    for value in sources.values():
        value["findings"] = sorted(value["findings"])
        value["periods"] = sorted(set(value["periods"]))

    documents = []
    for entity_id, e in sorted(entities.items()):
        if e["kind"] != "E23_DOCUMENT":
            continue
        example = short(entity_id)
        view = aries.get(example, {})
        displayable = view.get("display_state") == "DISPLAYABLE"
        linked = sorted(s for s, v in sources.items() if v["e23"] == example)
        candidate = next(
            (short(link["from_id"]) for link in links
             if link["relation"] == "SELECTED_AS_E23" and link["to_id"] == entity_id),
            None,
        )  # fmt: skip
        documents.append(
            {
                "example_id": example,
                "candidate_id": e["record"]["candidate_id"],
                "s51a_candidate": candidate,
                "rank": view.get("rank"),
                "category": e["content_type"],
                "display_state": view.get("display_state"),
                "title": view.get("title") if displayable else None,
                "publication_date": e["publication_date"] if displayable else None,
                "conditions": view.get("conditions", {}),
                "a09": view.get("a09", {}),
                "chatgpt": {
                    "sources": linked,
                    "findings": sorted({f for s in linked for f in sources[s]["findings"]}),
                    "periods": sorted({p for s in linked for p in sources[s]["periods"]}),
                },
            }
        )
    documents.sort(key=lambda d: (d["rank"] is None, d["rank"] or 0, d["example_id"]))

    all_sources = sorted(sources)
    coverage = report_coverage(entities, links)
    overview = {
        "schema": SCHEMA,
        "version": VERSION,
        "inputs": {
            "catalog_imports": [i["import_id"] for i in imports],
            "catalog_reports": [i["report_sha256"] for i in imports],
            "aries_views": dict(inputs),
        },
        "stats": {
            "periods": len(periods),
            "findings_in_reports": len(in_briefings),
            "findings_outside_reports": len(outside),
            "e23_documents": len(documents),
            "e23_with_chatgpt_mentions": sum(bool(d["chatgpt"]["findings"]) for d in documents),
            "e23_in_weekly_reports": sum(bool(d["chatgpt"]["periods"]) for d in documents),
            "sources": {
                k: v
                for k, v in stats([], all_sources).items()
                if k not in {"findings", "finding_types"}
            },
            "sources_in_reports_not_processed": coverage["not_processed"],
            "report_coverage": coverage,
        },
        "periods": [
            {k: v for k, v in p.items() if k not in {"findings", "original_text"}} for p in periods
        ],
        "documents": documents,
        "validity": {
            "alert_authorized": False,
            "scientific_evaluation": "NOT_PERFORMED",
            "llm_calls": 0,
            "gold_reference": False,
            "chatgpt_material": "EXTERNAL_NOT_EVIDENCE_NOT_GOLD",
        },
        "limitations": list(LIMITATIONS),
    }
    return {
        "overview": overview,
        "periods": {"schema": SCHEMA, "periods": periods},
        "archive": {
            "schema": SCHEMA,
            "findings": outside,
            "stats": stats(outside, sorted({s for f in outside for s in f["sources"]})),
        },
        "sources": {"schema": SCHEMA, "sources": [sources[s] for s in all_sources]},
    }
