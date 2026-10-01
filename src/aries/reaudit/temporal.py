"""Publicação PubMed dp/pdat com evidência do índice, sem substituir datas originais."""

from typing import Any
from xml.etree import ElementTree as ET

from aries.annotation.selection import END, START, publication_interval
from aries.collection import CollectionError
from aries.collection.pubmed import _pmid, _text, _xml, parse_records
from aries.contracts import ContractError

VERSION = "publication-evidence-v1"
WINDOW = "2025/01/01:2026/08/31[dp]"


def membership_query(ids: tuple[str, ...]) -> str:
    if not ids or len(ids) > 50 or len(set(ids)) != len(ids):
        raise ContractError("temporal: lote de 1–50 PMIDs únicos obrigatório")
    return "(" + " OR ".join(_pmid(i) + "[pmid]" for i in ids) + ") AND " + WINDOW


def verify_translation(value: str | None) -> bool:
    import re

    return (
        isinstance(value, str)
        and re.search(
            r"2025/01/01\s*:\s*2026/08/31\s*\[(?:Date - Publication|dp|pdat)\]",
            value,
            re.IGNORECASE,
        )
        is not None
    )


def local_status(value: str | None) -> str:
    interval = publication_interval(value)
    if interval is None:
        return "MISSING_PUBLICATION_DATE" if value is None else "UNSUPPORTED_DATE_FORMAT"
    if START <= interval[0] <= interval[1] <= END:
        return "CONSISTENT_IN_WINDOW"
    if interval[1] < START or interval[0] > END:
        return "CONSISTENT_OUT_OF_WINDOW"
    return "AMBIGUOUS_PUBLICATION_DATE"


def publication_fields(payload: bytes, ids: tuple[str, ...]) -> dict[str, dict[str, Any]]:
    # Parser existente também confere identidade/completude, sem mudar seu contrato.
    records = {r.pmid: r for r in parse_records(payload, ids)}
    root = _xml(payload, "PubmedArticleSet")
    result = {}
    for node in root:
        pmid = _pmid(node.findtext("MedlineCitation/PMID") or node.findtext("BookDocument/PMID"))
        fields: list[dict[str, Any]] = []

        def visit(element: ET.Element, path: str) -> None:
            for child in element:
                child_path = path + "/" + child.tag
                if child.tag in {
                    "PubDate",
                    "ArticleDate",
                    "PubMedPubDate",
                    "DateCompleted",
                    "DateRevised",
                }:
                    fields.append(
                        {
                            "path": child_path,
                            "attributes": dict(child.attrib),
                            "parts": [{"name": p.tag, "value": _text(p)} for p in child],
                        }
                    )
                else:
                    visit(child, child_path)

        visit(node, node.tag)
        import json

        result[pmid] = {
            "fields": fields,
            "local_publication": records[pmid].published_at_raw,
            "pmid_version": json.loads(records[pmid].metadata_json)["pmid_version"],
            "identifiers": json.loads(records[pmid].metadata_json)["identifiers"],
        }
    return result


def temporal_audit(
    previous: str | None, evidence: dict[str, Any], *, matched: bool | None
) -> dict[str, Any]:
    """Match só vem de ESearch completo com query explícita, nunca de EDAT ou coleta."""
    if matched is not None and type(matched) is not bool:
        raise CollectionError("INVALID_MEMBERSHIP")
    before = local_status(previous)
    current = local_status(evidence["local_publication"])
    status = current
    if matched is True and current != "CONSISTENT_IN_WINDOW":
        status = "QUERY_PDAT_VS_LOCAL_DATE_CONFLICT"
    elif matched is False and current == "CONSISTENT_IN_WINDOW":
        status = "QUERY_PDAT_VS_LOCAL_DATE_CONFLICT"
    elif matched is None:
        status = "AMBIGUOUS_PUBLICATION_DATE"
    # A data editorial não é corrigida: o gate usa a semântica dp decidida em S17.
    return {
        "policy_version": VERSION,
        "semantics": "pubmed-dp-pdat",
        "window": [START.isoformat(), END.isoformat()],
        "previous_publication": previous,
        "previous_status": before,
        "current_local_status": current,
        "status": status,
        "pdat_membership": matched,
        "temporal_eligible": matched is True,
        "eligibility_corrected": matched is True and before != "CONSISTENT_IN_WINDOW",
        **evidence,
    }
