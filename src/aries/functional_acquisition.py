"""Aquisição S31-P limitada; direitos conferidos antes do armazenamento experimental."""

import json
from collections import Counter
from datetime import datetime, timezone
from hashlib import sha256
from pathlib import Path
from typing import Any
from urllib.robotparser import RobotFileParser
from uuid import uuid4

from aries.annotation.workflow import write_artifact
from aries.collection import CollectionError, CollectionRequest
from aries.collection.pubmed import PubMedCollector
from aries.collection.pubmed_http import PubMedConfig, PubMedHttpClient, urllib_transport
from aries.collection.rss import FeedRequest, RSSCollector, RSSSource
from aries.collection.rss_http import RSSHttpClient, RSSHttpConfig
from aries.contracts import RawDocument
from aries.functional_classification import admit, historical_identities, identities, open_workspace
from aries.preprocessing import Preprocessor
from aries.reaudit.ecdc import HOST, TERMS, Page, article_evidence
from aries.reaudit.http import OfficialClient
from aries.reaudit.policy import resolve_rights
from aries.reaudit.rights import efetch_evidence, pmc_articles

FEED = HOST + "/en/taxonomy/term/1307/feed"


def pubmed_rights(raw: RawDocument, client: PubMedHttpClient) -> dict[str, Any]:
    ids = {
        i["value"]
        for i in json.loads(raw.metadata_json or "{}").get("identifiers", [])
        if i["type"] == "pmc" and i["value"]
    }
    evidence: dict[str, Any] = {
        "checked_at": datetime.now(timezone.utc).isoformat(),
        "status": "NO_UNIQUE_PMC_LINK",
    }
    if len(ids) == 1:
        pmcid = next(iter(ids))
        payload = client.request("efetch", {"id": pmcid[3:]})
        article = pmc_articles(payload, ids).get(pmcid)
        if article is not None:
            evidence.update(efetch_evidence(article, pmcid, raw))
            evidence["response_sha256"] = sha256(payload).hexdigest()
    return evidence


def acquire(
    workspace: Path,
    history: Path,
    *,
    query: str,
    per_source: int,
    config: PubMedConfig,
    source_filter: str = "both",
) -> dict[str, Any]:
    open_workspace(workspace)
    excluded, db_count = historical_identities(history, workspace)
    receipts: list[dict[str, Any]] = []
    counts: Counter[str] = Counter()
    failures: list[dict[str, str]] = []
    client = PubMedHttpClient(
        config, observer=lambda row: receipts.append({"source": "pubmed", **row})
    )
    pmc = PubMedHttpClient(
        config,
        transport=lambda op, params, timeout: urllib_transport(
            op, {**params, "db": "pmc"}, timeout
        ),
        observer=lambda row: receipts.append({"source": "pmc_rights", **row}),
    )
    pubmed = PubMedCollector(client)
    official = OfficialClient(budget=2 * per_source + 6)
    started = datetime.now(timezone.utc).isoformat()
    for source in ("pubmed", "ecdc_news"):
        if source_filter != "both" and source != source_filter:
            continue
        try:
            terms_hash = ""
            robots = RobotFileParser()
            if source == "pubmed":
                documents = pubmed.collect(CollectionRequest(query, per_source, per_source))
            else:
                robots.parse(official.get(HOST + "/robots.txt").decode().splitlines())
                if not robots.can_fetch("ARIES", TERMS) or not robots.can_fetch("ARIES", FEED):
                    raise CollectionError("ROBOTS_DISALLOWED")
                terms = official.get(TERMS)
                if (
                    "https://creativecommons.org/licenses/by/4.0/legalcode.en"
                    not in Page(terms).links
                ):
                    raise CollectionError("ECDC_TERMS_CHANGED")
                terms_hash = sha256(terms).hexdigest()
                documents = RSSCollector(
                    RSSSource("ecdc_news", FEED, "ECDC News / Press Releases"),
                    RSSHttpClient(
                        RSSHttpConfig(max_attempts=1),
                        observer=lambda row: receipts.append({"source": "rss", **row}),
                    ),
                ).collect(FeedRequest(per_source))
            for raw in documents:
                counts[source + ":collected"] += 1
                if identities(raw) & excluded:
                    counts[source + ":HISTORICAL_OVERLAP"] += 1
                    continue
                if source == "pubmed":
                    evidence = pubmed_rights(raw, pmc)
                else:
                    if not robots.can_fetch("ARIES", raw.original_url):
                        raise CollectionError("ROBOTS_DISALLOWED")
                    payload = official.get(raw.original_url)
                    editorial, _, evidence = article_evidence(
                        payload, raw.original_url, None, terms_hash
                    )
                    # A licença da página só cobre o RSS quando título/summary coincidem.
                    processor = Preprocessor()
                    rss_text, page_text = processor.prepare(raw), processor.prepare(editorial)
                    if (rss_text.normalized_title, rss_text.prepared_text) != (
                        page_text.normalized_title,
                        page_text.prepared_text,
                    ):
                        counts[source + ":RSS_ARTIFACT_MISMATCH"] += 1
                        continue
                resolution, permission = resolve_rights(raw, evidence)
                outcome = admit(workspace, raw, resolution, permission, excluded)
                counts[source + ":" + outcome] += 1
        except CollectionError as error:
            failures.append({"source": source, "error_code": error.code})
            if source == "pubmed" and error.code in {
                "HTTP_401",
                "HTTP_403",
                "HTTP_429",
                "TLS_ERROR",
            }:
                # Não volta a chamar E-utilities após bloqueio; ECDC é outro host.
                continue
    report = {
        "schema_version": "functional-acquisition-v1",
        "query": query,
        "per_source": per_source,
        "source_filter": source_filter,
        "feed": FEED,
        "started_at": started,
        "finished_at": datetime.now(timezone.utc).isoformat(),
        "counts": dict(counts),
        "failures": failures,
        "historical_databases_checked": db_count,
        "search": {"total": pubmed.search_result.total, "ids": pubmed.search_result.ids}
        if pubmed.search_result
        else None,
        "http_attempts": receipts,
        "official_receipts": official.receipts,
    }
    write_artifact(workspace / ("acquisition-" + str(uuid4()) + ".json"), report)
    return {key: report[key] for key in ("counts", "failures", "historical_databases_checked")}
