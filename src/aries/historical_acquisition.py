"""Aquisição limitada por fonte; governança precede toda persistência de conteúdo."""

import calendar
from collections.abc import Callable
from dataclasses import dataclass
from datetime import date, datetime, timezone
from hashlib import sha256
from typing import Any
from uuid import uuid4

from aries.annotation.selection import STRATA, validate_plan
from aries.classification.contracts import object_fields
from aries.collection import CollectionError, CollectionRequest
from aries.collection.pubmed import PARSER_VERSION as PUBMED_VERSION
from aries.collection.pubmed import parse_records, parse_search
from aries.collection.pubmed_http import PubMedHttpClient
from aries.collection.rss import PARSER_VERSION as RSS_VERSION
from aries.collection.rss import FeedRequest, RSSSource, parse_feed
from aries.collection.rss_http import RSSHttpClient
from aries.contracts import ContractError, RawDocument, _text
from aries.historical_pool import (
    ContentPermission,
    HistoricalCandidatePool,
    PoolEntry,
    eligibility,
    govern,
    make_candidate,
    observed_fingerprint,
)
from aries.preprocessing import PreparedDocument, Preprocessor
from aries.preprocessing.contracts import fingerprint, raw_fingerprint
from aries.preprocessing.repository import PreparedDocumentRepository
from aries.repository import DocumentRepository, PersistenceError

STRATEGY_VERSION = "historical-acquisition-v1"
FEED_URL = "https://www.ecdc.europa.eu/en/taxonomy/term/1307/feed"


def acquisition_plan(data: object) -> dict[str, Any]:
    plan = object_fields(
        data,
        {
            "strategy_version",
            "publication_start",
            "publication_end",
            "language",
            "seed",
            "pubmed",
            "ecdc",
        },
    )
    if (
        plan["strategy_version"],
        plan["publication_start"],
        plan["publication_end"],
        plan["language"],
    ) != (STRATEGY_VERSION, "2025-01-01", "2026-08-31", "en"):
        raise ContractError("acquisition: estratégia/recorte inválido")
    _text("seed", plan["seed"])
    pubmed = object_fields(
        plan["pubmed"],
        {
            "queries",
            "partition",
            "frame_limit",
            "records_per_cell",
            "fetch_batch_size",
            "sort",
            "request_budget",
        },
    )
    queries = object_fields(pubmed["queries"], set(STRATA))
    for stratum, query in queries.items():
        if stratum == "random_source":
            if query is not None:
                raise ContractError("acquisition: random_source não admite filtro temático")
        else:
            CollectionRequest(query)
    for key, ceiling in (
        ("frame_limit", 1000),
        ("records_per_cell", 10),
        ("fetch_batch_size", 100),
        ("request_budget", 100),
    ):
        if type(pubmed[key]) is not int or not 1 <= pubmed[key] <= ceiling:
            raise ContractError("acquisition: limite inválido")
    if (
        pubmed["records_per_cell"] > pubmed["frame_limit"]
        or pubmed["partition"] != "calendar_month"
        or pubmed["sort"] != "pub_date"
    ):
        raise ContractError("acquisition: frame inválido")
    ecdc = object_fields(
        plan["ecdc"], {"source_id", "feed_url", "max_records", "sampling_stratum", "history"}
    )
    if (ecdc["source_id"], ecdc["feed_url"], ecdc["sampling_stratum"], ecdc["history"]) != (
        "ecdc_news",
        FEED_URL,
        "random_source",
        "not_verified",
    ):
        raise ContractError("acquisition: interface RSS não verificada")
    FeedRequest(ecdc["max_records"])
    return plan


def windows(plan: dict[str, Any]) -> list[tuple[str, str]]:
    start, end = (
        date.fromisoformat(plan["publication_start"]),
        date.fromisoformat(plan["publication_end"]),
    )
    result = []
    while start <= end:
        last = min(
            date(start.year, start.month, calendar.monthrange(start.year, start.month)[1]), end
        )
        result.append((start.isoformat(), last.isoformat()))
        start = date(
            start.year + (start.month == 12), 1 if start.month == 12 else start.month + 1, 1
        )
    return result


def query_for(plan: dict[str, Any], stratum: str, start: str, end: str) -> str:
    theme = plan["pubmed"]["queries"][stratum]
    query = (
        (f"({theme}) AND " if theme else "")
        + f"english[Language] AND {start.replace('-', '/')}:{end.replace('-', '/')}[Date - Publication]"
    )
    CollectionRequest(query)
    return query


@dataclass(frozen=True)
class AcquisitionResult:
    pool: HistoricalCandidatePool
    acquisition: dict[str, Any]
    raws: dict[tuple[str, str], RawDocument]
    prepared: dict[str, PreparedDocument]


def acquire(
    plan_data: object,
    sampling_plan: object,
    pubmed: PubMedHttpClient,
    rss: RSSHttpClient,
    raw_repository: DocumentRepository,
    prepared_repository: PreparedDocumentRepository,
    *,
    permissions: tuple[ContentPermission, ...],
    pool_version: str,
    provenance: str,
    software_commit: str | None,
    software_tree_sha256: str,
    now: Callable[[], datetime] = lambda: datetime.now(timezone.utc),
) -> AcquisitionResult:
    plan = acquisition_plan(plan_data)
    validate_plan(sampling_plan)  # Nunca relaxa as quotas S15.
    # Valida metadados antes de qualquer efeito externo.
    HistoricalCandidatePool(
        pool_version=pool_version,
        provenance=provenance,
        created_at=now(),
        strategy_sha256=fingerprint(plan),
        software_commit=software_commit,
        software_tree_sha256=software_tree_sha256,
        acquisition_sha256="0" * 64,
        entries=(),
    )
    grants = {(row.source_id, row.external_id, row.observed_sha256): row for row in permissions}
    if len(grants) != len(permissions):
        raise ContractError("acquisition: permissão duplicada")
    started = now()
    executions: list[dict[str, Any]] = []
    origins: dict[tuple[str, str], list[dict[str, str]]] = {}
    entries: dict[tuple[str, str], PoolEntry] = {}
    raw_documents: dict[tuple[str, str], RawDocument] = {}
    prepared_documents: dict[str, PreparedDocument] = {}
    observed = duplicates = errors = 0
    original_observer, rss_observer = pubmed.observer, rss.observer
    original_transport = pubmed.transport
    attempts: list[dict[str, object]] = []
    rss_attempts: list[dict[str, object]] = []
    count_requests = 0

    def budget_transport(operation: str, params: Any, timeout: float) -> Any:
        nonlocal count_requests
        if count_requests >= plan["pubmed"]["request_budget"]:
            raise CollectionError("REQUEST_BUDGET_EXHAUSTED")
        count_requests += 1
        return original_transport(operation, params, timeout)

    pubmed.transport = budget_transport
    pubmed.observer = lambda event: attempts.append(dict(event))
    rss.observer = lambda event: rss_attempts.append(dict(event))

    def retain(raw: RawDocument, origin_rows: list[dict[str, str]]) -> None:
        nonlocal duplicates
        if raw.external_id is None:
            raise ContractError("acquisition: identidade externa ausente")
        key = (raw.source_id, raw.external_id)
        if key in entries:
            duplicates += 1
            return
        observed_hash = observed_fingerprint(raw)
        grant = grants.get((*key, observed_hash))
        safe = govern(raw, grant)
        saved = raw_repository.save(safe)
        prepared = prepared_repository.save(
            Preprocessor().prepare(saved.document, created_at=saved.document.collected_at)
        ).document
        candidate = make_candidate(
            saved.document,
            prepared,
            observed_sha256=observed_hash,
            permission=grant,
            stratum=origin_rows[0]["sampling_stratum"],
        )
        entries[key] = PoolEntry(
            candidate=candidate,
            observed_sha256=observed_hash,
            raw_sha256=raw_fingerprint(saved.document),
            source_text_available=bool(raw.original_text),
            origins=tuple(origin_rows),
            permission=grant,
            exclusion_reasons=eligibility(candidate, saved.document, prepared, grant),
        )
        raw_documents[(saved.document.document_id, saved.document.document_version)] = (
            saved.document
        )
        prepared_documents[prepared.prepared_id] = prepared

    try:
        exhausted = False
        # Primeiro captura os frames; não refaz query durante batching de EFetch.
        for stratum in STRATA:
            for start, end in windows(plan):
                record: dict[str, Any] = {
                    "execution_id": str(uuid4()),
                    "source_id": "pubmed",
                    "category": "scientific_literature",
                    "operation": "esearch",
                    "strategy_version": STRATEGY_VERSION,
                    "collector_version": PUBMED_VERSION,
                    "started_at": now().isoformat(),
                    "requested_interval": [start, end],
                    "sampling_stratum": stratum,
                    "query": query_for(plan, stratum, start, end),
                    "retstart": 0,
                    "retmax": plan["pubmed"]["frame_limit"],
                    "sort": "pub_date",
                    "source_count": None,
                    "observed_ids": [],
                    "selected_ids": [],
                    "status": "failed",
                    "error_code": None,
                }
                first_attempt = len(attempts)
                try:
                    payload = pubmed.request(
                        "esearch",
                        {
                            "term": record["query"],
                            "retstart": "0",
                            "retmax": str(record["retmax"]),
                            "sort": "pub_date",
                        },
                    )
                    search = parse_search(payload, record["retmax"])
                    record.update(
                        source_count=search.total,
                        observed_ids=list(search.ids),
                        query_translation=search.query_translation,
                        warnings=list(search.warnings),
                        response_sha256=sha256(payload).hexdigest(),
                        limited=search.total > len(search.ids),
                        status="succeeded",
                    )
                    selected = sorted(
                        search.ids,
                        key=lambda pmid: (fingerprint([plan["seed"], stratum, start, pmid]), pmid),
                    )[: plan["pubmed"]["records_per_cell"]]
                    record["selected_ids"] = selected
                    observed += len(search.ids)
                    for pmid in selected:
                        key = ("pubmed", pmid)
                        if key in origins:
                            duplicates += 1
                        origins.setdefault(key, []).append(
                            {
                                "execution_id": record["execution_id"],
                                "sampling_stratum": stratum,
                                "partition": start[:7],
                            }
                        )
                except CollectionError as error:
                    errors += 1
                    record["error_code"] = error.code
                    exhausted = error.code in {
                        "REQUEST_BUDGET_EXHAUSTED",
                        "HTTP_401",
                        "HTTP_403",
                        "HTTP_429",
                        "TLS_ERROR",
                    }
                record.update(finished_at=now().isoformat(), attempts=attempts[first_attempt:])
                executions.append(record)
                if exhausted:
                    break
            if exhausted:
                break
        selected_ids = [] if exhausted else sorted(key[1] for key in origins)
        for offset in range(0, len(selected_ids), plan["pubmed"]["fetch_batch_size"]):
            ids = tuple(selected_ids[offset : offset + plan["pubmed"]["fetch_batch_size"]])
            record = {
                "execution_id": str(uuid4()),
                "source_id": "pubmed",
                "category": "scientific_literature",
                "operation": "efetch",
                "collector_version": PUBMED_VERSION,
                "started_at": now().isoformat(),
                "ids": list(ids),
                "offset": offset,
                "acquired_ids": [],
                "status": "failed",
                "error_code": None,
            }
            first_attempt = len(attempts)
            try:
                payload = pubmed.request("efetch", {"id": ",".join(ids)})
                record["response_sha256"] = sha256(payload).hexdigest()
                documents = parse_records(payload, ids)
                for item in documents:
                    retain(item.to_document(now()), origins[("pubmed", item.pmid)])
                    record["acquired_ids"].append(item.pmid)
                record["status"] = "succeeded"
            except (CollectionError, PersistenceError, ContractError) as error:
                errors += 1
                record["error_code"] = (
                    error.code
                    if isinstance(error, (CollectionError, PersistenceError))
                    else "INVALID_HISTORICAL_DOCUMENT"
                )
            record.update(finished_at=now().isoformat(), attempts=attempts[first_attempt:])
            executions.append(record)
            if record["error_code"] in {
                "REQUEST_BUDGET_EXHAUSTED",
                "HTTP_401",
                "HTTP_403",
                "HTTP_429",
                "TLS_ERROR",
            }:
                break
        record = {
            "execution_id": str(uuid4()),
            "source_id": "ecdc_news",
            "category": "official_news",
            "operation": "rss",
            "collector_version": RSS_VERSION,
            "started_at": now().isoformat(),
            "feed_url": FEED_URL,
            "requested_interval": [plan["publication_start"], plan["publication_end"]],
            "max_records": plan["ecdc"]["max_records"],
            "history": "not_verified",
            "cursor": None,
            "observed_ids": [],
            "acquired_ids": [],
            "status": "failed",
            "error_code": None,
        }
        try:
            payload = rss.fetch(FEED_URL)
            record["response_sha256"] = sha256(payload).hexdigest()
            source = RSSSource("ecdc_news", FEED_URL, "ECDC News / Press Releases")
            for raw in parse_feed(payload, source, FeedRequest(plan["ecdc"]["max_records"]), now()):
                observed += 1
                record["observed_ids"].append(raw.external_id)
                retain(
                    raw,
                    [
                        {
                            "execution_id": record["execution_id"],
                            "sampling_stratum": "random_source",
                            "partition": "current_feed",
                        }
                    ],
                )
                record["acquired_ids"].append(raw.external_id)
            record["status"] = "succeeded"
        except (CollectionError, PersistenceError, ContractError) as error:
            errors += 1
            record["error_code"] = (
                error.code
                if isinstance(error, (CollectionError, PersistenceError))
                else "INVALID_HISTORICAL_DOCUMENT"
            )
        record.update(finished_at=now().isoformat(), attempts=rss_attempts)
        executions.append(record)
    finally:
        pubmed.observer, pubmed.transport, rss.observer = (
            original_observer,
            original_transport,
            rss_observer,
        )
    receipt = {
        "schema_version": "historical-acquisition-receipt-v1",
        "execution_id": str(uuid4()),
        "strategy": plan,
        "strategy_sha256": fingerprint(plan),
        "started_at": started.isoformat(),
        "finished_at": now().isoformat(),
        "software_commit": software_commit,
        "software_tree_sha256": software_tree_sha256,
        "executions": executions,
        "observed_id_occurrences": observed,
        "acquired_unique": len(entries),
        "duplicate_acquisition_hits": duplicates,
        "technical_errors": errors,
        "status": "PARTIAL" if errors else "BOUNDED_ACQUISITION_COMPLETED",
        "pubmed_http_requests": count_requests,
        "preparation_version": "preprocessing-v1",
        "preparation_configuration": "preparation-default-v1",
    }
    pool = HistoricalCandidatePool(
        pool_version=pool_version,
        provenance=provenance,
        created_at=now(),
        strategy_sha256=fingerprint(plan),
        software_commit=software_commit,
        software_tree_sha256=software_tree_sha256,
        acquisition_sha256=fingerprint(receipt),
        entries=tuple(entries[key] for key in sorted(entries)),
    )
    pool.validate(raw_documents, prepared_documents, receipt)
    return AcquisitionResult(pool, receipt, raw_documents, prepared_documents)
