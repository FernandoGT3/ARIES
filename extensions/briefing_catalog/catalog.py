"""Catálogo lógico do acervo: entidades, vínculos e livro SQLite de acréscimo.

Entidades: reportes e achados do ChatGPT, fontes externas citadas, documentos do E23 e
candidatos do inventário S51-A. Vínculos explícitos com base declarada: relações afirmadas
pela exportação (``EXPORT_ASSERTED``), identidade exata (DOI, PMID, URL normalizada) e
identificador interno comprovado (``candidate_id`` do E23). Conflitos de identidade nunca
viram vínculo; ficam registrados.

O livro grava cada entidade por ``(entity_id, payload_sha256)``: reimportar o mesmo pacote
não acrescenta nada; uma mudança de conteúdo vira nova versão, sem sobrescrever a anterior.
"""

from __future__ import annotations

import importlib
import json
import sqlite3
from collections import Counter
from collections.abc import Callable, Iterable, Iterator, Mapping
from contextlib import contextmanager
from datetime import datetime, timezone
from hashlib import sha256
from pathlib import Path
from typing import Any

from s39_p.storage import private, save, unseal

from aries.contracts import ContractError
from aries.preprocessing.contracts import fingerprint

from . import CATALOG_SCHEMA, E23_FINGERPRINT, IMPORT_SCHEMA, VERSION
from .identity import alias_keys, identity_keys
from .package import BRIEFINGS, FINDINGS, SOURCES, load

RIGHTS_CHATGPT = {
    "storage": "PRIVATE_INTERNAL",
    "display": "INTERNAL_PORTAL",
    "redistribution": "NOT_AUTHORIZED",
    "basis": "Material do responsável exportado do ChatGPT; uso interno no ARIES.",
}
RIGHTS_REFERENCE = {
    "storage": "METADATA_AND_URL_ONLY",
    "display": "METADATA_AND_LINK",
    "redistribution": "NOT_AUTHORIZED",
    "basis": "Referência externa; texto da fonte não é armazenado pelo catálogo.",
}
FINDING_PROVENANCE = {
    "CHATGPT_SYNTHESIS": "EXTERNAL_SYNTHESIS",
    "MANUAL_RESEARCH": "EXTERNAL_RESEARCH_RECORD",
    "DOCUMENTO_PRIMARIO": "PRIMARY_DOCUMENT_EXCERPT_RECORDED",
}
SOURCE_VERIFICATION = {
    "METADATA_VERIFIED_PRIMARY": "VERIFIED",
    "METADATA_VERIFIED_SEARCH": "VERIFIED",
    "PARTIALLY_CORROBORATED": "PENDING",
    "NOT_REVERIFIED_IN_EXPORT": "PENDING",
    "ACCESS_FAILED": "FAILED",
}
COMPLETENESS = {
    "FULL_TEXT_RECOVERED": "FULL",
    "PARTIAL_TEXT_RECOVERED": "PARTIAL",
    "SUMMARY_ONLY": "SUMMARY_ONLY",
    "MENTION_ONLY": "MENTION_ONLY",
}
NOT_GOLD = "EXTERNAL_MATERIAL_NOT_EVIDENCE_NOT_GOLD"


def _sha(value: Any) -> str:
    return sha256(json.dumps(value, sort_keys=True, ensure_ascii=False).encode()).hexdigest()


def briefing_provenance(record: Mapping[str, Any]) -> str:
    """Classe de proveniência de um reporte, derivada só de evidência presente no registro."""
    kind = record["generation_type"]
    if kind == "AUTOMATED_BRIEFING":
        if not record["automation_execution"]:
            raise ContractError("CATALOG_AUTOMATION_WITHOUT_EVIDENCE")
        return "AUTOMATED_EXECUTION_CONFIRMED"
    if kind == "RETROSPECTIVE_BRIEFING":
        return "RETROSPECTIVE_RECONSTRUCTION"
    if kind is not None:
        raise ContractError("CATALOG_UNKNOWN_GENERATION_TYPE")
    if record["original_text"]:
        return "REPORT_WITHOUT_EXECUTION_EVIDENCE"
    return "NO_TEXT_RECOVERED"


# -- E23 -----------------------------------------------------------------------------------


def e23_documents(corpus_dir: Path) -> list[dict[str, Any]]:
    """Reabre o E23 congelado pelo leitor canônico e confere a impressão digital."""
    corpus = importlib.import_module("s51_a.corpus").reopen(corpus_dir)
    if fingerprint(corpus) != E23_FINGERPRINT:
        raise ContractError("CATALOG_E23_IDENTITY_MISMATCH")
    selected = set(corpus["report"]["selected"])
    documents = []
    for row in corpus["request"]["candidates"]:
        candidate = row["candidate"]
        if candidate["example_id"] not in selected:
            continue
        metadata = json.loads(candidate["selection_metadata"])
        prepared = row["prepared"]
        documents.append(
            {
                "example_id": candidate["example_id"],
                "candidate_id": metadata.get("candidate_id"),
                "category": row["category"],
                "source_id": candidate["source_id"],
                "title": row["raw"].get("title"),
                "original_url": row["raw"].get("original_url"),
                "published_at_raw": row["raw"].get("published_at_raw"),
                "document_id": prepared["source_document_id"],
                "document_version": prepared["source_document_version"],
                "prepared_id": prepared["prepared_id"],
                "prepared_sha256": prepared["output_sha256"],
                "aliases": list(row["record"]["aliases"]),
                "governance_status": candidate["governance_status"],
            }
        )
    if len(documents) != 23:
        raise ContractError("CATALOG_E23_SIZE")
    return documents


# -- construção das entidades e vínculos -----------------------------------------------------


def _link(source: str, target: str, relation: str, basis: str, **detail: Any) -> dict[str, Any]:
    return {
        "link_id": _sha([source, target, relation])[:32],
        "from_id": source,
        "to_id": target,
        "relation": relation,
        "basis": basis,
        "detail": detail,
    }


def _match(
    keys: set[str], strong: Mapping[str, set[str]], index: Mapping[str, set[str]]
) -> tuple[str | None, list[str], list[str]]:
    """Alvo único compatível, bases e motivo de conflito (nunca une por título)."""
    hits = {k: index[k] for k in keys if k in index}
    targets = set().union(*hits.values()) if hits else set()
    if not targets:
        return None, [], []
    bases = sorted({k.split(":", 1)[0].upper() + "_EXACT" for k in hits})
    if len(targets) > 1:
        return None, bases, ["MULTIPLE_TARGETS"]
    target = next(iter(targets))
    conflicts = []
    for kind in ("doi", "pmid"):
        mine = {k for k in keys if k.startswith(kind + ":")}
        theirs = {k for k in strong.get(target, set()) if k.startswith(kind + ":")}
        if mine and theirs and not mine & theirs:
            conflicts.append(f"{kind.upper()}_DISAGREES")
    return (None if conflicts else target), bases, conflicts


def build(package: Mapping[str, Any], e23: Iterable[Mapping[str, Any]]) -> dict[str, Any]:
    """Entidades e vínculos determinísticos (sem datas de importação)."""
    files = package["files"]
    entities: list[dict[str, Any]] = []
    links: list[dict[str, Any]] = []
    conflicts: list[dict[str, Any]] = []

    for b in package["briefings"]:
        entities.append(
            {
                "entity_id": f"chatgpt-briefing:{b['briefing_id']}",
                "kind": "CHATGPT_BRIEFING",
                "content_type": "EXTERNAL_SYNTHESIS_REPORT",
                "origin": "CHATGPT_EXPORT",
                "provenance_class": briefing_provenance(b),
                "report_reference": b["provenance_locator"],
                "report_date": b["report_date"],
                "coverage": {"start": b["coverage_start"], "end": b["coverage_end"]},
                "publication_date": None,
                "generated_at": b["generated_at"],
                "generated_at_basis": "RECORDED_IN_EXPORT" if b["generated_at"] else "UNKNOWN",
                "recovered_at": b["recovery_date"],
                "completeness": COMPLETENESS[b["recovery_status"]],
                "verification_status": "NOT_INDEPENDENTLY_VALIDATED",
                "scientific_status": NOT_GOLD,
                "rights": RIGHTS_CHATGPT,
                "origin_sha256": files[BRIEFINGS],
                "record": b,
            }
        )
        for finding in b["finding_ids"]:
            links.append(
                _link(f"chatgpt-briefing:{b['briefing_id']}", f"chatgpt-finding:{finding}",
                      "CONTAINS", "EXPORT_ASSERTED")
            )  # fmt: skip
        for source in b["source_ids"]:
            links.append(
                _link(f"chatgpt-briefing:{b['briefing_id']}", f"external-source:{source}",
                      "CITES", "EXPORT_ASSERTED")
            )  # fmt: skip

    for f in package["findings"]:
        entities.append(
            {
                "entity_id": f"chatgpt-finding:{f['finding_id']}",
                "kind": "CHATGPT_FINDING",
                "content_type": f["finding_type"],
                "origin": "CHATGPT_EXPORT",
                "provenance_class": FINDING_PROVENANCE[f["provenance_type"]],
                "report_reference": f["source_locator"],
                "report_date": None,
                "coverage": {"start": None, "end": None},
                "publication_date": f["publication_date"] or None,
                "generated_at": f["identified_by_chatgpt_at"] or None,
                "generated_at_basis": "IDENTIFIED_BY_CHATGPT_AT",
                "recovered_at": f["recovered_at"],
                "completeness": "RECORD",
                "verification_status": f["reference_verification_status"],
                "scientific_status": NOT_GOLD,
                "rights": RIGHTS_CHATGPT,
                "origin_sha256": files[FINDINGS],
                "record": f,
            }
        )
        for source in f["primary_source_ids"]:
            links.append(
                _link(f"chatgpt-finding:{f['finding_id']}", f"external-source:{source}",
                      "CITES", "EXPORT_ASSERTED")
            )  # fmt: skip
    for group in package["event_relations"]:
        members = sorted(group["finding_ids"])
        for left, right in zip(members, members[1:], strict=False):
            links.append(
                _link(f"chatgpt-finding:{left}", f"chatgpt-finding:{right}",
                      str(group["relation_type"]), "EXPORT_ASSERTED",
                      event_group_id=group["event_group_id"], basis_text=group["basis"])
            )  # fmt: skip

    e23_index: dict[str, set[str]] = {}
    e23_strong: dict[str, set[str]] = {}
    by_candidate = {}
    for d in e23:
        keys = alias_keys(d["aliases"]) | identity_keys(urls=[d["original_url"]])
        entity_id = f"e23:{d['example_id']}"
        for key in keys:
            e23_index.setdefault(key, set()).add(entity_id)
        e23_strong[entity_id] = keys
        by_candidate[d["candidate_id"]] = entity_id
        entities.append(
            {
                "entity_id": entity_id,
                "kind": "E23_DOCUMENT",
                "content_type": d["category"],
                "origin": "S51_A_E23_FROZEN_CORPUS",
                "provenance_class": "PRIMARY_DOCUMENT_FROZEN_E23",
                "report_reference": d["example_id"],
                "report_date": None,
                "coverage": {"start": None, "end": None},
                "publication_date": d["published_at_raw"],
                "generated_at": None,
                "generated_at_basis": "NOT_APPLICABLE",
                "recovered_at": None,
                "completeness": "FROZEN",
                "verification_status": "FROZEN_CORPUS_FINGERPRINT_VERIFIED",
                "scientific_status": "HISTORICAL_SELECTION_NOT_ARIES_COLLECTION",
                "rights": {"governance_status": d["governance_status"]},
                "origin_sha256": E23_FINGERPRINT,
                "keys": sorted(keys),
                "record": dict(d),
            }
        )

    inventory_index: dict[str, set[str]] = {}
    inventory_strong: dict[str, set[str]] = {}
    for row in package["inventory"]:
        keys = identity_keys(dois=[row["doi"]], pmids=[row["pmid"]], urls=[row["url"]])
        entity_id = f"s51a-candidate:{row['candidate_id']}"
        for key in keys:
            inventory_index.setdefault(key, set()).add(entity_id)
        inventory_strong[entity_id] = keys
        entities.append(
            {
                "entity_id": entity_id,
                "kind": "S51A_CANDIDATE",
                "content_type": row["stratum"],
                "origin": "S51_A_INVENTORY_79",
                "provenance_class": "CANDIDATE_REFERENCE_NOT_ADMITTED",
                "report_reference": row["candidate_id"],
                "report_date": None,
                "coverage": {"start": None, "end": None},
                "publication_date": row["declared_first_date"] or None,
                "generated_at": None,
                "generated_at_basis": "NOT_APPLICABLE",
                "recovered_at": None,
                "completeness": "INVENTORY_ROW",
                "verification_status": row["curation_status"] or "UNKNOWN",
                "scientific_status": "CANDIDATE_NOT_CORPUS",
                "rights": {"rights_status": row["rights_status"], **RIGHTS_REFERENCE},
                "origin_sha256": files["support/s51_inventory_79.csv"],
                "keys": sorted(keys),
                "record": {k: row[k] for k in (
                    "candidate_id", "origin", "stratum", "source", "title_source", "url", "pmid",
                    "doi", "declared_first_date", "rights_status", "eligibility", "curation_status",
                )},
            }
        )  # fmt: skip
        target = by_candidate.get(row["candidate_id"])
        if target:
            links.append(
                _link(entity_id, target, "SELECTED_AS_E23", "INTERNAL_CANDIDATE_ID",
                      candidate_id=row["candidate_id"])
            )  # fmt: skip

    for s in package["sources"]:
        keys = identity_keys(
            dois=[s["doi"], *s["doi_values"]],
            pmids=[s["pmid"], *s["pmid_values"]],
            urls=[s["canonical_url"], *s["urls_original"]],
        )
        entity_id = f"external-source:{s['source_id']}"
        entities.append(
            {
                "entity_id": entity_id,
                "kind": "EXTERNAL_SOURCE",
                "content_type": s["document_type"] or "EXTERNAL_REFERENCE_UNTYPED",
                "origin": "CHATGPT_EXPORT",
                "provenance_class": "EXTERNAL_REFERENCE",
                "report_reference": s["identity_key"],
                "report_date": None,
                "coverage": {"start": None, "end": None},
                "publication_date": None,
                "generated_at": None,
                "generated_at_basis": "NOT_APPLICABLE",
                "recovered_at": None,
                "completeness": "METADATA",
                "verification_status": s["verification_status"],
                "verification_class": SOURCE_VERIFICATION[s["verification_status"]],
                "scientific_status": "REFERENCE_NOT_PROOF_OF_CONTENT",
                "rights": RIGHTS_REFERENCE,
                "origin_sha256": files[SOURCES],
                "keys": sorted(keys),
                "record": s,
            }
        )
        for kind, index, strong in (
            ("E23", e23_index, e23_strong),
            ("S51A", inventory_index, inventory_strong),
        ):
            target, bases, problems = _match(keys, strong, index)
            if target:
                links.append(_link(entity_id, target, "SAME_DOCUMENT", "+".join(bases)))
            elif problems:
                conflicts.append(
                    {"from_id": entity_id, "scope": kind, "bases": bases, "problems": problems}
                )
    ids = [e["entity_id"] for e in entities]
    if len(set(ids)) != len(ids):
        raise ContractError("CATALOG_DUPLICATE_ENTITY")
    known = set(ids)
    if any(link["from_id"] not in known or link["to_id"] not in known for link in links):
        raise ContractError("CATALOG_DANGLING_LINK")
    return {"entities": entities, "links": links, "conflicts": conflicts}


# -- livro SQLite ---------------------------------------------------------------------------


class Catalog:
    def __init__(self, path: Path) -> None:
        self.path = path
        with self._connect() as db:
            for statement in (
                "CREATE TABLE IF NOT EXISTS imports ( import_id TEXT PRIMARY KEY, package_sha256 TEXT, checksums_sha256 TEXT NOT NULL, manifest_sha256 TEXT NOT NULL, e23_fingerprint TEXT NOT NULL, imported_at TEXT NOT NULL, report_sha256 TEXT NOT NULL)",
                "CREATE TABLE IF NOT EXISTS entities ( entity_id TEXT NOT NULL, payload_sha256 TEXT NOT NULL, kind TEXT NOT NULL, import_id TEXT NOT NULL, payload TEXT NOT NULL, PRIMARY KEY (entity_id, payload_sha256))",
                "CREATE TABLE IF NOT EXISTS links ( link_id TEXT PRIMARY KEY, from_id TEXT NOT NULL, to_id TEXT NOT NULL, relation TEXT NOT NULL, basis TEXT NOT NULL, import_id TEXT NOT NULL, detail TEXT NOT NULL)",
            ):
                db.execute(statement)
            for table in ("imports", "entities", "links"):
                for action in ("UPDATE", "DELETE"):
                    db.execute(
                        f"CREATE TRIGGER IF NOT EXISTS {table}_no_{action.lower()} BEFORE {action} "
                        f"ON {table} BEGIN SELECT RAISE(ABORT, 'CATALOG_APPEND_ONLY'); END"
                    )

    @contextmanager
    def _connect(self) -> Iterator[sqlite3.Connection]:
        db = sqlite3.connect(self.path, timeout=5.0, isolation_level=None)
        try:
            db.execute("BEGIN IMMEDIATE")
            yield db
            db.execute("COMMIT")
        except BaseException:
            db.execute("ROLLBACK")
            raise
        finally:
            db.close()

    def has_import(self, import_id: str) -> bool:
        with self._connect() as db:
            return (
                db.execute("SELECT 1 FROM imports WHERE import_id=?", (import_id,)).fetchone()
                is not None
            )

    def record(self, header: dict[str, Any], built: Mapping[str, Any]) -> dict[str, int]:
        """Grava uma importação numa única transação; devolve contagens de novidades."""
        counts: Counter[str] = Counter()
        with self._connect() as db:
            existing = {
                (row[0], row[1])
                for row in db.execute("SELECT entity_id, payload_sha256 FROM entities")
            }
            known_ids = {pair[0] for pair in existing}
            for entity in built["entities"]:
                digest = _sha(entity)
                pair = (entity["entity_id"], digest)
                if pair in existing:
                    counts["entities_unchanged"] += 1
                    continue
                counts["entities_new_version" if pair[0] in known_ids else "entities_new"] += 1
                db.execute(
                    "INSERT INTO entities VALUES (?, ?, ?, ?, ?)",
                    (*pair, entity["kind"], header["import_id"],
                     json.dumps(entity, sort_keys=True, ensure_ascii=False)),
                )  # fmt: skip
            links = {row[0] for row in db.execute("SELECT link_id FROM links")}
            for link in built["links"]:
                if link["link_id"] in links:
                    counts["links_unchanged"] += 1
                    continue
                counts["links_new"] += 1
                db.execute(
                    "INSERT INTO links VALUES (?, ?, ?, ?, ?, ?, ?)",
                    (link["link_id"], link["from_id"], link["to_id"], link["relation"],
                     link["basis"], header["import_id"], json.dumps(link["detail"], sort_keys=True)),
                )  # fmt: skip
            db.execute(
                "INSERT INTO imports VALUES (?, ?, ?, ?, ?, ?, ?)",
                tuple(header[k] for k in (
                    "import_id", "package_sha256", "checksums_sha256", "manifest_sha256",
                    "e23_fingerprint", "imported_at", "report_sha256",
                )),
            )  # fmt: skip
        return dict(counts)

    def entities(self, kind: str | None = None) -> dict[str, dict[str, Any]]:
        """Versão mais recente de cada entidade (ordem de importação)."""
        with self._connect() as db:
            rows = db.execute(
                "SELECT e.entity_id, e.payload FROM entities e JOIN imports i "
                "ON e.import_id = i.import_id ORDER BY i.imported_at, i.import_id"
            ).fetchall()
        latest = {entity_id: json.loads(payload) for entity_id, payload in rows}
        return {k: v for k, v in latest.items() if kind is None or v["kind"] == kind}

    def links(self) -> list[dict[str, Any]]:
        with self._connect() as db:
            rows = db.execute(
                "SELECT link_id, from_id, to_id, relation, basis, detail FROM links ORDER BY link_id"
            ).fetchall()
        return [
            {"link_id": r[0], "from_id": r[1], "to_id": r[2], "relation": r[3], "basis": r[4],
             "detail": json.loads(r[5])}
            for r in rows
        ]  # fmt: skip

    def imports(self) -> list[dict[str, Any]]:
        names = ("import_id", "package_sha256", "checksums_sha256", "manifest_sha256",
                 "e23_fingerprint", "imported_at", "report_sha256")  # fmt: skip
        with self._connect() as db:
            rows = db.execute(
                f"SELECT {', '.join(names)} FROM imports ORDER BY imported_at"
            ).fetchall()
        return [dict(zip(names, r, strict=True)) for r in rows]


# -- importação ------------------------------------------------------------------------------


def import_package(
    state: Path,
    export_dir: Path,
    e23: list[dict[str, Any]],
    *,
    package_sha256: str | None = None,
    e23_fingerprint: str = E23_FINGERPRINT,
    clock: Callable[[], datetime] = lambda: datetime.now(timezone.utc),
) -> dict[str, Any]:
    """Importa o pacote auditado; reimportar o mesmo pacote não grava nada novo."""
    state = private(state)
    state.mkdir(mode=0o700, parents=True, exist_ok=True)
    package = load(export_dir)
    built = build(package, e23)
    import_id = _sha(
        [VERSION, package["checksums_sha256"], e23_fingerprint, _sha(built["entities"])]
    )[:32]
    catalog = Catalog(state / "catalog.sqlite3")
    if catalog.has_import(import_id):
        report = unseal(state / "imports" / f"{import_id}.json")
        return {**report, "status": "ALREADY_IMPORTED", "new": {}}
    kinds = Counter(e["kind"] for e in built["entities"])
    relations = Counter((link["relation"], link["basis"]) for link in built["links"])
    e23_links = [
        link for link in built["links"]
        if link["relation"] == "SAME_DOCUMENT" and link["to_id"].startswith("e23:")
    ]  # fmt: skip
    sources = [e for e in built["entities"] if e["kind"] == "EXTERNAL_SOURCE"]
    report = {
        "schema": IMPORT_SCHEMA,
        "catalog_schema": CATALOG_SCHEMA,
        "version": VERSION,
        "import_id": import_id,
        "package_sha256": package_sha256,
        "checksums_sha256": package["checksums_sha256"],
        "manifest_sha256": package["manifest_sha256"],
        "e23_fingerprint": e23_fingerprint,
        "audit": package["audit"],
        "entities": dict(sorted(kinds.items())),
        "links": {f"{r}/{b}": n for (r, b), n in sorted(relations.items())},
        "e23": {
            "sources_linked": len({link["from_id"] for link in e23_links}),
            "documents_linked": len({link["to_id"] for link in e23_links}),
            "documents_total": kinds["E23_DOCUMENT"],
            "basis": dict(Counter(link["basis"] for link in e23_links)),
        },
        "source_verification": dict(Counter(s["verification_class"] for s in sources)),
        "conflicts": built["conflicts"],
        "briefing_provenance": {
            e["report_date"]: [e["provenance_class"], e["completeness"]]
            for e in sorted(
                (e for e in built["entities"] if e["kind"] == "CHATGPT_BRIEFING"),
                key=lambda e: e["report_date"],
            )
        },
        "gold_or_evidence_claims": 0,
    }
    (state / "imports").mkdir(mode=0o700, exist_ok=True)
    save(state / "imports" / f"{import_id}.json", report)
    header = {
        "import_id": import_id,
        "package_sha256": package_sha256,
        "checksums_sha256": package["checksums_sha256"],
        "manifest_sha256": package["manifest_sha256"],
        "e23_fingerprint": e23_fingerprint,
        "imported_at": clock().isoformat(),
        "report_sha256": _sha(report),
    }
    new = catalog.record(header, built)
    return {**report, "status": "IMPORTED", "new": new}


def reopen(state: Path) -> dict[str, Any]:
    """Confere o livro contra os relatórios selados de cada importação."""
    state = private(state)
    catalog = Catalog(state / "catalog.sqlite3")
    imports = catalog.imports()
    for item in imports:
        report = unseal(state / "imports" / f"{item['import_id']}.json")
        if _sha(report) != item["report_sha256"]:
            raise ContractError("CATALOG_IMPORT_REPORT_MISMATCH")
    entities, links = catalog.entities(), catalog.links()
    ids = set(entities)
    if any(link["from_id"] not in ids or link["to_id"] not in ids for link in links):
        raise ContractError("CATALOG_DANGLING_LINK")
    if any(
        e["kind"] in {"CHATGPT_BRIEFING", "CHATGPT_FINDING"} and e["scientific_status"] != NOT_GOLD
        for e in entities.values()
    ):
        raise ContractError("CATALOG_GOLD_CLAIM")
    return {
        "imports": len(imports),
        "entities": dict(Counter(e["kind"] for e in entities.values())),
        "links": len(links),
    }


# -- consultas -------------------------------------------------------------------------------


def view(catalog: Catalog, entity_id: str) -> dict[str, Any]:
    """Entidade com vínculos diretos de entrada e saída e, para fontes, achados e reportes."""
    entities = catalog.entities()
    if entity_id not in entities:
        raise ContractError("CATALOG_UNKNOWN_ENTITY")
    links = catalog.links()
    out = [link for link in links if link["from_id"] == entity_id]
    incoming = [link for link in links if link["to_id"] == entity_id]

    def brief(identifier: str) -> dict[str, Any]:
        e = entities[identifier]
        record = e["record"]
        title = (
            record.get("title")
            or record.get("title_original_recorded")
            or record.get("title_source")
        )
        return {"entity_id": identifier, "kind": e["kind"], "title": title,
                "provenance_class": e["provenance_class"]}  # fmt: skip

    return {
        "entity": entities[entity_id],
        "outgoing": [{**link, "target": brief(link["to_id"])} for link in out],
        "incoming": [{**link, "origin": brief(link["from_id"])} for link in incoming],
    }
