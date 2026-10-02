"""Quatro populações, replay offline e déficits; nenhuma amostra ou pacote é criado."""

import re
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

from aries.annotation.selection import SOURCES, STRATA, validate_plan
from aries.classification.contracts import object_fields
from aries.classification.corpus import read_json
from aries.contracts import ContractError, RawDocument
from aries.historical_cli import load_pool
from aries.historical_pool import ContentPermission, observed_fingerprint
from aries.preprocessing import PreparedDocument
from aries.preprocessing.contracts import fingerprint
from aries.reaudit.ecdc import published_day
from aries.reaudit.temporal import (
    local_status,
    membership_query,
    temporal_audit,
    verify_translation,
)


def load_items(directory: Path, base_hash: str) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    index = read_json(directory / "index.json")
    if (
        index.get("schema_version") != "reaudit-index-v1"
        or index.get("base_pool_sha256") != base_hash
        or index.get("calibration_sample") != "NOT_CREATED"
    ):
        raise ContractError("reaudit: índice/base inválido")
    receipts = [read_json(path) for path in sorted((directory / "receipts").glob("receipt-*.json"))]
    if fingerprint(receipts) != index.get("receipts_sha256"):
        raise ContractError("reaudit: recibos alterados")
    rows = []
    for entry in index["items"]:
        if re.fullmatch(r"items/[a-f0-9]{64}\.json", entry["file"]) is None:
            raise ContractError("reaudit: caminho inválido")
        row = read_json(directory / entry["file"])
        checksum = row.pop("item_sha256")
        if checksum != entry["item_sha256"] or checksum != fingerprint(row):
            raise ContractError("reaudit: item alterado")
        object_fields(
            row,
            {
                "schema_version",
                "source_id",
                "external_id",
                "previous_reference",
                "raw",
                "prepared",
                "temporal",
                "rights_evidence",
                "permission",
                "origins",
                "group_id",
            },
        )
        if row.get("schema_version") not in {
            "eligibility-audit-item-v1",
            "eligibility-audit-item-v2",
        }:
            raise ContractError("reaudit: schema inválido")
        raw = RawDocument.from_mapping(row["raw"])
        prepared = PreparedDocument.from_mapping(row["prepared"])
        permission = ContentPermission.from_mapping(row["permission"])
        if (
            not prepared.matches_source(raw)
            or (raw.source_id, raw.external_id) != (row["source_id"], row["external_id"])
            or (permission.source_id, permission.external_id) != (raw.source_id, raw.external_id)
        ):
            raise ContractError("reaudit: lineage inválido")
        rights = row["rights_evidence"]
        if row["schema_version"] == "eligibility-audit-item-v2":
            from aries.reaudit.policy import validate_resolution

            validate_resolution(raw, rights, permission)
            if permission.internal_storage is True:
                if permission.observed_sha256 != observed_fingerprint(raw):
                    raise ContractError("reaudit: autorização de outro artefato")
            else:
                import json

                if (
                    raw.original_text is not None
                    or raw.title is not None
                    or json.loads(raw.metadata_json or "{}").get("observed_sha256")
                    != permission.observed_sha256
                ):
                    raise ContractError("reaudit: projeção de referência inválida")
        else:
            grant = rights.get("grant") is True
            if grant != (
                permission.internal_storage is True
                and permission.internal_display is True
                and permission.annotation_display is True
            ):
                raise ContractError("reaudit: autorização divergente")
            if grant:
                if permission.observed_sha256 != observed_fingerprint(
                    raw
                ) or permission.evidence != "rights-evidence-sha256:" + fingerprint(rights):
                    raise ContractError("reaudit: autorização de outro artefato")
            elif raw.original_text is not None or raw.title is not None:
                raise ContractError("reaudit: texto sem autorização")
        temporal = row["temporal"]
        if raw.source_id == "pubmed":
            receipt_id = temporal.get("receipt_id", "")
            if re.fullmatch(r"receipt-\d{4}", receipt_id) is None:
                raise ContractError("reaudit: receipt ausente")
            receipt = read_json(directory / "receipts" / (receipt_id + ".json"))
            if (
                receipt["status"] != "succeeded"
                or not verify_translation(receipt.get("query_translation"))
                or receipt["query"] != membership_query(tuple(receipt["ids"]))
                or raw.external_id not in receipt["ids"]
                or not set(receipt["matched_ids"]) <= set(receipt["ids"])
            ):
                raise ContractError("reaudit: query/identidade divergente")
            evidence = {
                key: temporal[key]
                for key in ("fields", "local_publication", "identifiers", "pmid_version")
            }
            expected = temporal_audit(
                temporal["previous_publication"],
                evidence,
                matched=raw.external_id in receipt["matched_ids"],
            )
            if temporal != {**expected, "receipt_id": receipt_id}:
                raise ContractError("reaudit: gate temporal divergente")
        else:
            literal = temporal.get("publication_literal")
            state = (
                local_status(published_day(literal))
                if temporal["semantics"] == "ecdc-article-published-time"
                else local_status(raw.published_at_raw)
            )
            if temporal["status"] != state or temporal["temporal_eligible"] != (
                state == "CONSISTENT_IN_WINDOW"
            ):
                raise ContractError("reaudit: data ECDC divergente")
        row["item_sha256"] = checksum
        rows.append(row)
    return rows, index


def build_report(base: Path, directories: list[Path], plan: object) -> dict[str, Any]:
    policy = validate_plan(plan)
    pool, base_raws, base_prepared, acquisition = load_pool(base)
    originals = {(r.source_id, r.external_id): r for r in base_raws.values()}
    legacy_groups = {
        (
            base_raws[
                (
                    e.candidate.prepared.source_document_id,
                    e.candidate.prepared.source_document_version,
                )
            ].source_id,
            base_raws[
                (
                    e.candidate.prepared.source_document_id,
                    e.candidate.prepared.source_document_version,
                )
            ].external_id,
        ): e.candidate.group_id
        for e in pool.entries
    }
    entries: dict[tuple[str, str | None], dict[str, Any]] = {}
    indexes = []
    for directory in directories:
        rows, index = load_items(directory, pool.pool_sha256)
        indexes.append(index)
        expansion = None
        if "expansion_plan_sha256" in index:
            from aries.expansion_plan import validate_expansion_record

            expansion = read_json(directory / "expansion-plan.json")
            validate_expansion_record(expansion, acquisition)
            if (
                index["expansion_plan_sha256"] != expansion["plan_sha256"]
                or expansion["base_pool_sha256"] != pool.pool_sha256
                or index["source_id"] != "pubmed"
                or index["requested"] != len(expansion["origins"])
            ):
                raise ContractError("reaudit: expansão incompatível")
        for row in rows:
            key = (row["source_id"], row["external_id"])
            if key in entries:
                raise ContractError("reaudit: múltiplas versões correntes da mesma identidade")
            old = originals.get(key)
            if old and row["previous_reference"] != [old.document_id, old.document_version]:
                raise ContractError("reaudit: referência S16 divergente")
            if old is None and row["source_id"] == "pubmed":
                if expansion is None or row["origins"] != expansion["origins"].get(
                    row["external_id"]
                ):
                    raise ContractError("reaudit: PMID sem frame/plano de expansão")
            elif expansion is not None:
                raise ContractError("reaudit: expansão não pode sobrescrever identidade")
            entries[key] = row
    missing = set(originals) - set(entries)
    # O relatório incompleto é diagnóstico, não omite candidatos ausentes silenciosamente.
    if missing:
        raise ContractError("reaudit: todos os registros S16 precisam de auditoria")
    occurrences: Counter[str] = Counter()
    discovered: dict[str, set[str]] = defaultdict(set)
    for execution in acquisition["executions"]:
        source = execution["source_id"]
        ids = execution.get("observed_ids", [])
        occurrences[source] += len(ids)
        discovered[source].update(ids)
    for index in indexes:
        for row in index.get("discovered", []):
            occurrences["ecdc_news"] += 1
            discovered["ecdc_news"].add(row["url"])
    # Agrupamento transitivo inclui inelegíveis e todas as relações já conhecidas.
    ordered = sorted(entries)
    parent = list(range(len(ordered)))

    def root(i: int) -> int:
        while parent[i] != i:
            i = parent[i]
        return i

    owners: dict[tuple[str, str], int] = {}
    for i, key in enumerate(ordered):
        row = entries[key]
        prepared = PreparedDocument.from_mapping(row["prepared"])
        keys = [("identity", prepared.source_document_id), ("external", fingerprint(key))]
        if prepared.prepared_text:
            keys.append(("body", prepared.content_sha256 or ""))
        if row["group_id"]:
            keys.append(("known_group", row["group_id"]))
        if legacy_groups.get(key):
            keys.append(("known_group", legacy_groups[key] or ""))
        for k in keys:
            if k in owners:
                parent[root(i)] = root(owners[k])
            owners[k] = i
    reasons: Counter[str] = Counter()
    by_source: dict[str, Any] = {}
    cells: dict[str, dict[str, int]] = {
        source: {stratum: 0 for stratum in STRATA} for source in SOURCES
    }
    group_cells: dict[str, set[int]] = defaultdict(set)
    rows_report = []
    eligible_total = 0
    for source in SOURCES:
        by_source[source] = {
            "materialized": 0,
            "eligible": 0,
            "excluded_unique": 0,
            "annotation_rights_confirmed": 0,
            "reference_only": 0,
            "temporal_status": Counter(),
            "language": Counter(),
            "rights_status": Counter(),
            "exclusion_reasons": Counter(),
            "acquisition_stratum": Counter(),
            "preparation_integrity": {"valid": 0, "invalid": 0},
        }
    for i, key in enumerate(ordered):
        row = entries[key]
        source = row["source_id"]
        prepared = PreparedDocument.from_mapping(row["prepared"])
        permission = ContentPermission.from_mapping(row["permission"])
        item_reasons = []
        if source not in SOURCES:
            item_reasons.append("SOURCE_OUT_OF_SCOPE")
        if (
            prepared.language is None
            or re.fullmatch(r"(?:en|eng)(?:-[A-Za-z]{2})?", prepared.language) is None
        ):
            item_reasons.append("LANGUAGE_OUT_OF_SCOPE")
        if not row["temporal"]["temporal_eligible"]:
            item_reasons.append("PUBLICATION_OUT_OF_SCOPE_OR_UNVERIFIED")
        if permission.internal_storage is not True:
            item_reasons.append("INTERNAL_STORAGE_UNCONFIRMED")
        if permission.internal_display is not True or permission.annotation_display is not True:
            item_reasons.append("ANNOTATION_DISPLAY_UNCONFIRMED")
        strata = {origin["sampling_stratum"] for origin in row["origins"]}
        if not strata or not strata <= set(STRATA):
            raise ContractError("reaudit: estrato inválido")
        stratum = next(s for s in STRATA if s in strata)
        eligible = not item_reasons
        eligible_total += eligible
        reasons.update(item_reasons)
        if eligible:
            cells[source][stratum] += 1
            group_cells[source + "/" + stratum].add(root(i))
        stats = by_source[source]
        stats["materialized"] += 1
        stats["eligible"] += eligible
        stats["excluded_unique"] += not eligible
        stats["annotation_rights_confirmed"] += (
            permission.internal_storage is True
            and permission.internal_display is True
            and permission.annotation_display is True
        )
        stats["reference_only"] += permission.internal_storage is not True
        stats["temporal_status"][row["temporal"]["status"]] += 1
        stats["language"][prepared.language or "unknown"] += 1
        stats["rights_status"][row["rights_evidence"]["status"]] += 1
        stats["exclusion_reasons"].update(item_reasons)
        stats["acquisition_stratum"][stratum] += 1
        stats["preparation_integrity"]["valid"] += 1
        rows_report.append(
            {
                "source_id": source,
                "external_id": key[1],
                "item_sha256": row["item_sha256"],
                "eligible": eligible,
                "exclusion_reasons": item_reasons,
                "sampling_stratum": stratum,
                "group": root(i),
            }
        )
    deficits = {
        f"{source}/{stratum}": max(
            0, policy["quotas"][source][stratum] - len(group_cells[source + "/" + stratum])
        )
        for source in SOURCES
        for stratum in STRATA
    }
    # Componentes compartilhados entre células exigem análise específica; não sorteia N=60.
    shared_groups = sum(
        sum(group in groups for groups in group_cells.values()) > 1
        for group in {root(i) for i in range(len(ordered))}
    )
    population = {}
    for name, counts in [
        ("DISCOVERED_OCCURRENCES", dict(occurrences)),
        ("DISCOVERED_UNIQUE", {s: len(discovered[s]) for s in SOURCES}),
        ("MATERIALIZED", {s: by_source[s]["materialized"] for s in SOURCES}),
        ("ELIGIBLE", {s: by_source[s]["eligible"] for s in SOURCES}),
        ("CALIBRATION", dict.fromkeys(SOURCES, 0)),
    ]:
        population[name] = {**counts, "total": sum(counts.values())}
    report = {
        "schema_version": "eligibility-funnel-v1",
        "base_pool_sha256": pool.pool_sha256,
        "sampling_plan_sha256": fingerprint(policy),
        "item_set_sha256": fingerprint(sorted(row["item_sha256"] for row in entries.values())),
        "population": population,
        "by_source": by_source,
        "eligible_by_cell": cells,
        "quota_deficits": deficits,
        "excluded_unique": len(entries) - eligible_total,
        "exclusion_reason_occurrences": dict(reasons),
        "exclusion_reason_occurrence_total": sum(reasons.values()),
        "known_groups": len({root(i) for i in range(len(ordered))}),
        "duplicate_group_members_beyond_first": len(ordered)
        - len({root(i) for i in range(len(ordered))}),
        "shared_eligible_groups_between_cells": shared_groups,
        "ready_to_select": eligible_total >= 60
        and not any(deficits.values())
        and not shared_groups,
        "calibration_sample": "NOT_CREATED",
        "scientific_annotation": "NOT_PERFORMED",
        "agreement": "NOT_CALCULATED",
        "scientific_evaluation": "NOT_PERFORMED",
        "items": rows_report,
        "ecdc_limitations": [limit for index in indexes for limit in index.get("limitations", [])],
    }
    return report
