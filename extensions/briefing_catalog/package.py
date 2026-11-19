"""Auditoria e leitura do pacote exportado do ChatGPT (``aries_chatgpt_export``).

Falha fechada (``ContractError``) em integridade: arquivo ausente ou inesperado, SHA-256
divergente, manifesto incoerente, esquema incompleto, IDs repetidos, chaves estrangeiras
ausentes ou contagens declaradas não reproduzíveis. Observações semânticas que não impedem a
importação (por exemplo, rótulos de proveniência otimistas) vão para ``notes``.
"""

from __future__ import annotations

import csv
import json
from collections import Counter
from hashlib import sha256
from pathlib import Path
from typing import Any

from aries.contracts import ContractError

MANIFEST = "aries_chatgpt_manifest.json"
CHECKSUMS = "CHECKSUMS.sha256"
BRIEFINGS = "aries_chatgpt_briefings.json"
FINDINGS = "aries_chatgpt_findings.json"
SOURCES = "aries_chatgpt_sources.json"
INVENTORY = "support/s51_inventory_79.csv"
MAX_FILE = 5 * 1024 * 1024

BRIEFING_FIELDS = {
    "briefing_id", "title", "report_date", "coverage_start", "coverage_end", "generated_at",
    "generation_type", "recovery_status", "recovery_date", "provenance_locator", "original_text",
    "text_representation", "original_bytes_available", "finding_ids", "source_ids", "limitations",
    "automation_execution", "full_primary_documents_included",
}  # fmt: skip
FINDING_FIELDS = {
    "finding_id", "title_original", "title", "description", "finding_type", "publication_date",
    "event_date", "event_period", "identified_by_chatgpt_at", "geography", "organisms",
    "antimicrobials_genes_mechanisms", "one_health_dimensions", "primary_source_ids",
    "original_urls", "doi", "pmid", "evidence_presented", "limitations_uncertainties",
    "scientific_epidemiological_relevance", "monitoring_reason", "briefing_ids",
    "reference_verification_status", "provenance_type", "recovered_at", "original_text",
    "source_locator", "source_mention_ids", "metadata_original", "aries_analysis_ids",
    "human_expert_annotation", "gold_standard", "e23_link", "structured_extraction_note",
    "entity_extraction_basis",
}  # fmt: skip
SOURCE_FIELDS = {
    "source_id", "identity_key", "provenance_type", "document_type", "title_original_recorded",
    "title_variants_recorded", "canonical_url", "canonical_url_basis", "urls_original", "doi",
    "pmid", "doi_values", "pmid_values", "publication_date_assertions", "verification_status",
    "verification_operations", "historical_assertions", "finding_ids", "briefing_ids",
    "e23_link", "aries_analysis_ids", "note",
}  # fmt: skip
RECOVERY = {
    "FULL_TEXT_RECOVERED": "briefings_full_text",
    "PARTIAL_TEXT_RECOVERED": "briefings_partial",
    "SUMMARY_ONLY": "briefings_summary_only",
    "MENTION_ONLY": "briefings_mention_only",
}


def _hash(path: Path) -> str:
    return sha256(path.read_bytes()).hexdigest()


def _files(root: Path) -> dict[str, Path]:
    found = {}
    for path in sorted(root.rglob("*")):
        if path.is_symlink():
            raise ContractError("PACKAGE_SYMLINK")
        if path.is_file():
            if path.stat().st_size > MAX_FILE:
                raise ContractError("PACKAGE_FILE_TOO_LARGE")
            found[path.relative_to(root).as_posix()] = path
    return found


def _records(path: Path, fields: set[str]) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    value = json.loads(path.read_text(encoding="utf-8"))
    records = value.get("records") if isinstance(value, dict) else None
    if not isinstance(records, list) or any(
        not isinstance(r, dict) or not fields <= set(r) for r in records
    ):
        raise ContractError("PACKAGE_SCHEMA")
    return value, records


def _unique(records: list[dict[str, Any]], key: str) -> set[str]:
    ids = [r[key] for r in records]
    if len(set(ids)) != len(ids) or not all(isinstance(i, str) and i for i in ids):
        raise ContractError("PACKAGE_DUPLICATE_ID")
    return set(ids)


def load(root: Path) -> dict[str, Any]:
    """Audita e carrega o pacote extraído; devolve registros e relatório de auditoria."""
    files = _files(root)
    if CHECKSUMS not in files or MANIFEST not in files:
        raise ContractError("PACKAGE_INCOMPLETE")
    listed = {}
    for line in files[CHECKSUMS].read_text(encoding="utf-8").splitlines():
        digest, _, name = line.partition("  ")
        if not name or name in listed:
            raise ContractError("PACKAGE_CHECKSUMS_FORMAT")
        listed[name] = digest
    if set(listed) != set(files) - {CHECKSUMS}:
        raise ContractError("PACKAGE_UNEXPECTED_OR_MISSING_FILE")
    if any(_hash(files[name]) != digest for name, digest in listed.items()):
        raise ContractError("PACKAGE_HASH_MISMATCH")
    manifest = json.loads(files[MANIFEST].read_text(encoding="utf-8"))
    entries = {e["path"]: e for e in manifest.get("files", [])}
    if set(entries) != set(files) - {CHECKSUMS, MANIFEST} or any(
        e["sha256"] != listed[p] or e["size_bytes"] != files[p].stat().st_size
        for p, e in entries.items()
    ):
        raise ContractError("PACKAGE_MANIFEST_MISMATCH")

    _, briefings = _records(files[BRIEFINGS], BRIEFING_FIELDS)
    findings_doc, findings = _records(files[FINDINGS], FINDING_FIELDS)
    sources_doc, sources = _records(files[SOURCES], SOURCE_FIELDS)
    b_ids, f_ids = _unique(briefings, "briefing_id"), _unique(findings, "finding_id")
    s_ids = _unique(sources, "source_id")
    _unique(sources, "identity_key")
    references = [
        *((x, f_ids) for b in briefings for x in b["finding_ids"]),
        *((x, s_ids) for b in briefings for x in b["source_ids"]),
        *((x, b_ids) for f in findings for x in f["briefing_ids"]),
        *((x, s_ids) for f in findings for x in f["primary_source_ids"]),
        *((x, f_ids) for s in sources for x in s["finding_ids"]),
        *((x, b_ids) for s in sources for x in s["briefing_ids"]),
    ]
    if any(x not in target for x, target in references):
        raise ContractError("PACKAGE_DANGLING_REFERENCE")
    inventory = list(csv.DictReader(files[INVENTORY].open(encoding="utf-8-sig")))

    declared = manifest["counts"]
    observed = {
        "briefing_records": len(briefings),
        "findings_total": len(findings),
        "sources_distinct": len(sources),
        "sources_with_doi": sum(bool(s["doi"] or s["doi_values"]) for s in sources),
        "sources_with_pmid": sum(bool(s["pmid"] or s["pmid_values"]) for s in sources),
        "sources_with_url": sum(bool(s["canonical_url"]) for s in sources),
        "merged_source_mentions": len(sources_doc.get("deduplication_operations", [])),
        "findings_outside_briefings": sum(not f["briefing_ids"] for f in findings),
        "finding_types": dict(Counter(f["finding_type"] for f in findings)),
        "source_verification_status": dict(Counter(s["verification_status"] for s in sources)),
        **{RECOVERY[k]: v for k, v in Counter(b["recovery_status"] for b in briefings).items()},
    }
    mismatches = sorted(k for k, v in observed.items() if declared.get(k) != v)
    if mismatches:
        raise ContractError("PACKAGE_COUNTS_MISMATCH")

    notes = []
    if {s["provenance_type"] for s in sources} == {"DOCUMENTO_PRIMARIO"}:
        notes.append(
            "Todas as fontes vêm rotuladas DOCUMENTO_PRIMARIO, inclusive as não reverificadas; "
            "o catálogo as trata como referências externas com o status de verificação declarado."
        )
    if all(s["document_type"] is None for s in sources):
        notes.append("document_type ausente em todas as fontes: notícia × artigo não é inferido.")
    if any(f["human_expert_annotation"] or f["gold_standard"] for f in findings):
        raise ContractError("PACKAGE_GOLD_CLAIM")
    return {
        "manifest": manifest,
        "manifest_sha256": listed[MANIFEST],
        "checksums_sha256": _hash(files[CHECKSUMS]),
        "files": listed,
        "briefings": briefings,
        "findings": findings,
        "event_relations": findings_doc.get("event_relations", []),
        "sources": sources,
        "deduplication_operations": sources_doc.get("deduplication_operations", []),
        "inventory": inventory,
        "audit": {"counts": observed, "notes": notes},
    }
