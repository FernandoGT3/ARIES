"""Reconsulta limitada dos PMIDs S16: temporalidade e licenças oficiais por artefato."""

from datetime import datetime, timezone
from hashlib import sha256
from pathlib import Path
from typing import Any

from aries.collection import CollectionError
from aries.collection.pubmed import parse_records, parse_search
from aries.collection.pubmed_http import PubMedHttpClient
from aries.historical_cli import load_pool
from aries.persistence.prepared_sqlite import SQLitePreparedDocumentRepository
from aries.persistence.sqlite import SQLiteDocumentRepository
from aries.reaudit.artifacts import AuditStore, instant
from aries.reaudit.rights import efetch_evidence, pmc_articles
from aries.reaudit.temporal import (
    membership_query,
    publication_fields,
    temporal_audit,
    verify_translation,
)


def audit_pubmed(
    base: Path,
    store: AuditStore,
    client: PubMedHttpClient,
    pmc: PubMedHttpClient,
    *,
    expansion: dict[str, Any] | None = None,
) -> None:
    pool, raws, _, _ = load_pool(base)
    previous = {r.external_id: r for r in raws.values() if r.source_id == "pubmed"}
    origins = {
        raws[
            (e.candidate.prepared.source_document_id, e.candidate.prepared.source_document_version)
        ].external_id: list(e.origins)
        for e in pool.entries
        if e.candidate.source_id == "pubmed"
    }
    if expansion is not None:
        from aries.annotation.workflow import write_artifact
        from aries.expansion_plan import validate_expansion_record

        validate_expansion_record(expansion, load_pool(base)[3])
        origins = expansion["origins"]
        write_artifact(store.directory / "expansion-plan.json", expansion)
    ids = sorted(i for i in (origins if expansion is not None else previous) if i is not None)
    started, attempts = instant(), []
    client.observer = lambda row: attempts.append(row)
    index, failures = [], []
    with (
        SQLiteDocumentRepository(store.directory / "raw.sqlite3") as rr,
        SQLitePreparedDocumentRepository(store.directory / "prepared.sqlite3") as pr,
    ):
        for offset in range(0, len(ids), 50):
            batch = tuple(ids[offset : offset + 50])
            query = membership_query(batch)
            first = len(attempts)
            receipt: dict[str, Any] = {
                "operation": "pubmed_dp_reaudit",
                "ids": batch,
                "query": query,
                "started_at": instant(),
            }
            try:
                search_payload = client.request(
                    "esearch", {"term": query, "retstart": "0", "retmax": "50"}
                )
                search = parse_search(search_payload, 50)
                receipt.update(
                    matched_ids=search.ids,
                    query_translation=search.query_translation,
                    warnings=search.warnings,
                    search_response_sha256=sha256(search_payload).hexdigest(),
                )
                if (
                    not set(search.ids) <= set(batch)
                    or search.warnings
                    or not verify_translation(search.query_translation)
                ):
                    raise CollectionError("UNVERIFIED_DP_RESPONSE")
                payload = client.request("efetch", {"id": ",".join(batch)})
                receipt["fetch_response_sha256"] = sha256(payload).hexdigest()
                fields = publication_fields(payload, batch)
                records = parse_records(payload, batch)
                receipt["status"] = "succeeded"
            except CollectionError as error:
                receipt.update(status="failed", error_code=error.code)
                failures.append({"ids": batch, "error_code": error.code})
                receipt.update(finished_at=instant(), attempts=attempts[first:])
                store.receipt(receipt)
                if error.code in {"HTTP_401", "HTTP_403", "HTTP_429", "TLS_ERROR"}:
                    break
                continue
            receipt.update(finished_at=instant(), attempts=attempts[first:])
            store.receipt(receipt)
            receipt_id = store.receipts[-1]["receipt_id"]
            pmc_ids = {
                i["value"]
                for value in fields.values()
                for i in value["identifiers"]
                if i["type"] == "pmc" and i["value"]
            }
            articles = {}
            pmc_error = None
            pmc_hash = None
            if pmc_ids:
                pmc_attempts: list[dict[str, object]] = []
                pmc.observer = lambda row: pmc_attempts.append(row)
                pmc_receipt: dict[str, Any] = {
                    "operation": "pmc_efetch_rights",
                    "ids": sorted(pmc_ids),
                    "started_at": instant(),
                }
                try:
                    pmc_payload = pmc.request(
                        "efetch", {"id": ",".join(i[3:] for i in sorted(pmc_ids))}
                    )
                    pmc_hash = sha256(pmc_payload).hexdigest()
                    articles = pmc_articles(pmc_payload, pmc_ids)
                    pmc_receipt.update(
                        status="succeeded", response_sha256=pmc_hash, returned_ids=sorted(articles)
                    )
                except CollectionError as error:
                    pmc_error = error.code
                    failures.append(
                        {
                            "operation": "pmc_efetch_rights",
                            "ids": sorted(pmc_ids),
                            "error_code": error.code,
                        }
                    )
                    pmc_receipt.update(status="failed", error_code=error.code)
                pmc_receipt.update(finished_at=instant(), attempts=pmc_attempts)
                store.receipt(pmc_receipt)
            for record in records:
                raw = record.to_document(datetime.now(timezone.utc))
                evidence = fields[record.pmid]
                temporal = temporal_audit(
                    previous[record.pmid].published_at_raw
                    if record.pmid in previous
                    else evidence["local_publication"],
                    evidence,
                    matched=record.pmid in search.ids,
                )
                temporal["receipt_id"] = receipt_id
                rights: dict[str, Any] = {
                    "rights_source": "PubMed ArticleIdList",
                    "status": "NO_PMC_LINK",
                    "license_id": None,
                    "grant": False,
                    "identifiers": evidence["identifiers"],
                    "checked_at": instant(),
                    "evidence_locator": raw.original_url,
                }
                pmcids = sorted(
                    {
                        i["value"]
                        for i in evidence["identifiers"]
                        if i["type"] == "pmc" and i["value"]
                    }
                )
                if len(pmcids) == 1:
                    rights.update(pmcid=pmcids[0], response_sha256=pmc_hash)
                    article = articles.get(pmcids[0])
                    if article is None:
                        rights["status"] = pmc_error or "PMC_CONTENT_NOT_RETURNED"
                    else:
                        try:
                            rights.update(efetch_evidence(article, pmcids[0], raw))
                        except CollectionError as error:
                            rights["status"] = error.code
                elif pmcids:
                    rights.update(status="AMBIGUOUS_PMC_LINK", pmcids=pmcids)
                index.append(
                    store.item(
                        raw,
                        previous=previous.get(record.pmid),
                        temporal=temporal,
                        rights=rights,
                        origins=origins[record.pmid],
                        raw_repo=rr,
                        prepared_repo=pr,
                    )
                )
            if pmc_error in {"HTTP_401", "HTTP_403", "HTTP_429", "TLS_ERROR"}:
                break  # Mesmo host E-utilities: não inicia outro lote após bloqueio.
    store.finish(
        {
            "schema_version": "reaudit-index-v1",
            "source_id": "pubmed",
            **({"expansion_plan_sha256": expansion["plan_sha256"]} if expansion else {}),
            "base_pool_sha256": pool.pool_sha256,
            "started_at": started,
            "finished_at": instant(),
            "items": index,
            "requested": len(ids),
            "failures": failures,
            "calibration_sample": "NOT_CREATED",
        },
    )
