"""Search oficial e Newsroom: HTML limitado, validação de filtros e summary editorial."""

import json
from dataclasses import replace
from datetime import datetime, timezone
from hashlib import sha256
from html.parser import HTMLParser
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, urlencode, urljoin, urlsplit
from urllib.robotparser import RobotFileParser
from uuid import uuid4

from aries.annotation.workflow import write_artifact
from aries.collection import CollectionError
from aries.contracts import RawDocument
from aries.historical_cli import load_pool
from aries.persistence.prepared_sqlite import SQLitePreparedDocumentRepository
from aries.persistence.sqlite import SQLiteDocumentRepository
from aries.reaudit.artifacts import AuditStore, instant
from aries.reaudit.http import OfficialClient
from aries.reaudit.temporal import END, START, local_status

HOST = "https://www.ecdc.europa.eu"
TERMS = HOST + "/en/ecdc-intellectual-property-notices"
SEARCH = HOST + "/en/search"
NEWSROOM = HOST + "/en/news-events"
# Queries prospectivas de aquisição, nunca rótulos. Quotas S15 não são alteradas.
QUERIES = {
    "amr_enriched": "antimicrobial resistance",
    "hard_negative": "infection",
    "random_source": "",
    "boundary": "One Health",
}


class Page(HTMLParser):
    def __init__(self, payload: bytes) -> None:
        super().__init__(convert_charrefs=True)
        self.meta: dict[str, str] = {}
        self.canonical: str | None = None
        self.inputs: dict[str, str] = {}
        self.links: list[str] = []
        self.next: str | None = None
        self.rows: list[dict[str, str | None]] = []
        self._depth = 0
        self._row: dict[str, str | None] | None = None
        self.news_article = False
        self.active_filters: list[str] = []
        self.feed(payload.decode("utf-8-sig"))
        self.close()

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        a = {k: v or "" for k, v in attrs}
        classes = a.get("class", "").split()
        if tag == "meta":
            self.meta[a.get("property", a.get("name", ""))] = a.get("content", "")
        if tag == "link" and a.get("rel") == "canonical":
            self.canonical = a.get("href")
        if tag == "input" and "name" in a:
            self.inputs[a["name"]] = a.get("value", "")
        if tag == "article":
            self._depth += 1
            if self._depth == 1:
                self._row = {"url": None, "date": None} if "ct-news" in classes else None
                self.news_article |= "ct-news" in classes and "full" in classes
        if tag == "a":
            href = a.get("href", "")
            self.links.append(href)
            if a.get("aria-label") == "Next":
                self.next = href
            if "is-active" in classes or "facet-item--active" in classes:
                self.active_filters.append(href)
            if (
                self._row is not None
                and self._row["url"] is None
                and href.startswith("/en/news-events/")
            ):
                self._row["url"] = HOST + href
        if tag == "time" and self._row is not None and self._row["date"] is None:
            self._row["date"] = a.get("datetime")

    def handle_endtag(self, tag: str) -> None:
        if tag == "article" and self._depth:
            if self._depth == 1 and self._row is not None and self._row["url"]:
                self.rows.append(self._row)
                self._row = None
            self._depth -= 1


def published_day(value: str | None) -> str | None:
    if value is None:
        return None
    try:
        # Mantém o dia no offset editorial, sem converter para a data da coleta.
        return datetime.fromisoformat(value).date().isoformat()
    except ValueError:
        return None


def search_url(stratum: str) -> str:
    return (
        SEARCH
        + "?"
        + urlencode(
            {
                "s": QUERIES[stratum],
                "items_per_page": "25",
                "sort_bef_combine": "date_DESC",
                "f[0]": "categories:1307",
            }
        )
    )


def check_search(page: Page, requested: str) -> None:
    query = parse_qs(urlsplit(requested).query, keep_blank_values=True)
    if page.inputs.get("s") != query.get("s", [""])[0]:
        raise CollectionError("SEARCH_FILTER_NOT_APPLIED")
    # O next precisa conservar os filtros observados; não inventa paginação/endpoint.
    if page.next and not all(
        parse_qs(urlsplit(urljoin(requested, page.next)).query, keep_blank_values=True).get(k)
        == query.get(k)
        for k in ("s", "f[0]")
    ):
        raise CollectionError("SEARCH_FILTER_NOT_APPLIED")


def article_evidence(
    payload: bytes, url: str, previous: RawDocument | None, terms_sha: str
) -> tuple[RawDocument, dict[str, Any], dict[str, Any]]:
    page = Page(payload)
    if page.canonical != url or page.meta.get("og:url") != url:
        raise CollectionError("ECDC_CANONICAL_MISMATCH")
    value = page.meta.get("article:published_time")
    day = published_day(value)
    state = local_status(day)
    before = local_status(previous.published_at_raw) if previous else None
    temporal = {
        "policy_version": "publication-evidence-v1",
        "semantics": "ecdc-article-published-time",
        "previous_publication": previous.published_at_raw if previous else None,
        "previous_status": before,
        "publication_literal": value,
        "publication_day": day,
        "updated_time": page.meta.get("og:updated_time"),
        "status": state,
        "temporal_eligible": state == "CONSISTENT_IN_WINDOW",
        "eligibility_corrected": before != state if previous else False,
        "response_sha256": sha256(payload).hexdigest(),
    }
    own_summary = (
        page.news_article
        and page.meta.get("og:type") == "News"
        and page.meta.get("og:site_name") == "European Centre for Disease Prevention and Control"
        and any(urljoin(HOST, link) == TERMS for link in page.links)
    )
    title, summary = (
        page.meta.get("og:title"),
        page.meta.get("abstract") or page.meta.get("description"),
    )
    # Um aviso específico (inclusive desconhecido) prevalece sobre a regra da fonte.
    notices = {
        key: value
        for key, value in page.meta.items()
        if any(token in key.lower() for token in ("copyright", "rights", "license"))
    }
    notice_status = "item_notice_requires_review" if notices else "no_override_observed"
    grant = bool(own_summary and title and summary and not notices)
    rights = {
        "rights_source": "ECDC copyright notice + item editorial metadata",
        "item_notice_status": notice_status,
        "item_notice_sha256": sha256(json.dumps(notices, sort_keys=True).encode()).hexdigest(),
        "checked_at": instant(),
        "evidence_locator": TERMS,
        "terms_sha256": terms_sha,
        "item_locator": url,
        "response_sha256": sha256(payload).hexdigest(),
        "license_id": "CC-BY-4.0" if grant else None,
        "license_url": "https://creativecommons.org/licenses/by/4.0/" if grant else None,
        "scope": "ECDC-authored title and editorial abstract/description only; no images, figures, logos, attachments, quoted body or third-party material",
        "status": "VERIFIED_EDITORIAL_SUMMARY" if grant else "EDITORIAL_OWNERSHIP_UNCONFIRMED",
        "grant": grant,
    }
    raw = RawDocument(
        schema_version="2",
        document_id=str(uuid4()),
        document_version=str(uuid4()),
        source_id="ecdc_news",
        source_name="ECDC News / Press Releases",
        external_id=url,
        original_url=url,
        collected_at=datetime.now(timezone.utc),
        title=title,
        original_text=summary,
        published_at_raw=value,
        language="en",
        metadata_json=json.dumps(
            {
                "content_scope": "ecdc_editorial_summary",
                "parser_version": "ecdc-html-summary-v1",
                "canonical_url": url,
                "publication_literal": value,
                "publication_day": day,
                "updated_time": page.meta.get("og:updated_time"),
                "source_type": page.meta.get("og:type"),
                "omitted_scope": "full article, images, attachments, third-party material",
            }
        ),
    )
    return raw, temporal, rights


def audit_ecdc(base: Path, store: AuditStore, client: OfficialClient) -> None:
    pool, raws, _, _ = load_pool(base)
    previous = {r.external_id: r for r in raws.values() if r.source_id == "ecdc_news"}
    targets = {
        url: [
            {
                "execution_id": "S16",
                "sampling_stratum": "random_source",
                "partition": "current_feed",
            }
        ]
        for url in previous
        if url
    }
    started = instant()
    limitations: list[dict[str, Any]] = []
    discovered: list[dict[str, Any]] = []
    robot_payload = client.get(HOST + "/robots.txt")
    robots = RobotFileParser()
    robots.parse(robot_payload.decode().splitlines())
    write_artifact(
        store.directory / "access-policy.json",
        {
            "url": HOST + "/robots.txt",
            "checked_at": instant(),
            "sha256": sha256(robot_payload).hexdigest(),
            "rules": robot_payload.decode(),
        },
    )
    terms = client.get(TERMS)
    terms_sha = sha256(terms).hexdigest()
    terms_page = Page(terms)
    if not {
        "https://creativecommons.org/licenses/by/4.0/deed.en",
        "https://creativecommons.org/licenses/by/4.0/legalcode.en",
    } <= set(terms_page.links):
        raise CollectionError("ECDC_TERMS_CHANGED")
    # Search em primeiro lugar; todo cursor vem de href oficial. Limitado a 8 páginas/célula.
    for stratum in QUERIES:
        url: str | None = search_url(stratum)
        seen_pages: set[str] = set()
        for page_number in range(8):
            if url is None:
                break
            if not robots.can_fetch("ARIES", url):
                limitations.append({"status": "ROBOTS_DISALLOWED", "url": url})
                break
            try:
                payload = client.get(url)
                page_hash = sha256(payload).hexdigest()
                if page_hash in seen_pages:
                    raise CollectionError("REPEATED_SEARCH_PAGE")
                seen_pages.add(page_hash)
                page = Page(payload)
                check_search(page, url)
                for row in page.rows:
                    discovered.append(
                        {
                            **row,
                            "sampling_stratum": stratum,
                            "page": page_number,
                            "response_sha256": page_hash,
                        }
                    )
                    day = published_day(row["date"])
                    if day and START.isoformat() <= day <= END.isoformat():
                        targets.setdefault(row["url"] or "", []).append(
                            {
                                "execution_id": store.receipts[-1]["receipt_id"],
                                "sampling_stratum": stratum,
                                "partition": "official_search",
                            }
                        )
                if page.rows and all(
                    (day := published_day(row["date"])) is not None and day < START.isoformat()
                    for row in page.rows
                ):
                    break
                url = urljoin(url, page.next) if page.next else None
            except CollectionError as error:
                limitations.append({"status": error.code, "url": url, "sampling_stratum": stratum})
                break
        if limitations and limitations[-1]["status"] in {
            "HTTP_401",
            "HTTP_403",
            "HTTP_429",
            "HOST_STOPPED",
            "SEARCH_FILTER_NOT_APPLIED",
        }:
            break
    # Newsroom é a alternativa oficial indicada na tarefa; não torna RSS um arquivo histórico.
    if robots.can_fetch("ARIES", NEWSROOM) and "www.ecdc.europa.eu" not in client.blocked:
        try:
            payload = client.get(NEWSROOM)
            page = Page(payload)
            newsroom_rows = [
                {"url": urljoin(HOST, link), "date": None}
                for link in page.links
                if urljoin(HOST, link).startswith(NEWSROOM + "/")
            ]
            for row in newsroom_rows:
                discovered.append(
                    {
                        **row,
                        "sampling_stratum": "random_source",
                        "page": "newsroom",
                        "response_sha256": sha256(payload).hexdigest(),
                    }
                )
                targets.setdefault(row["url"] or "", []).append(
                    {
                        "execution_id": store.receipts[-1]["receipt_id"],
                        "sampling_stratum": "random_source",
                        "partition": "newsroom",
                    }
                )
            limitations.append(
                {
                    "status": "NEWSROOM_LINKS_TO_SEARCH_NOT_INDEPENDENT_ARCHIVE",
                    "archive_links": [
                        urljoin(HOST, link)
                        for link in page.links
                        if "/en/search?" in link and "1307" in link
                    ],
                }
            )
        except CollectionError as error:
            limitations.append({"status": error.code, "url": NEWSROOM})
    index = []
    with (
        SQLiteDocumentRepository(store.directory / "raw.sqlite3") as rr,
        SQLitePreparedDocumentRepository(store.directory / "prepared.sqlite3") as pr,
    ):
        for url, origins in targets.items():
            if not robots.can_fetch("ARIES", url):
                limitations.append({"status": "ROBOTS_DISALLOWED", "url": url})
                continue
            try:
                payload = client.get(url)
                raw, temporal, rights = article_evidence(payload, url, previous.get(url), terms_sha)
                temporal["receipt_id"] = store.receipts[-1]["receipt_id"]
                index.append(
                    store.item(
                        raw,
                        previous=previous.get(url),
                        temporal=temporal,
                        rights=rights,
                        origins=origins,
                        raw_repo=rr,
                        prepared_repo=pr,
                    )
                )
            except CollectionError as error:
                limitations.append({"status": error.code, "url": url})
                if url in previous:
                    old = previous[url]
                    temporal = {
                        "policy_version": "publication-evidence-v1",
                        "semantics": "ecdc-rss-pubDate",
                        "previous_publication": old.published_at_raw,
                        "previous_status": local_status(old.published_at_raw),
                        "status": local_status(old.published_at_raw),
                        "temporal_eligible": local_status(old.published_at_raw)
                        == "CONSISTENT_IN_WINDOW",
                        "eligibility_corrected": False,
                        "verification_error": error.code,
                    }
                    rights = {
                        "rights_source": "unavailable official item",
                        "status": error.code,
                        "checked_at": instant(),
                        "grant": False,
                        "license_id": None,
                        "evidence_locator": url,
                    }
                    index.append(
                        store.item(
                            replace(old, document_version=str(uuid4())),
                            previous=old,
                            temporal=temporal,
                            rights=rights,
                            origins=origins,
                            raw_repo=rr,
                            prepared_repo=pr,
                        )
                    )
    store.finish(
        {
            "schema_version": "reaudit-index-v1",
            "source_id": "ecdc_news",
            "base_pool_sha256": pool.pool_sha256,
            "started_at": started,
            "finished_at": instant(),
            "items": index,
            "discovered": discovered,
            "limitations": limitations,
            "scope": "PARTIAL",
            "calibration_sample": "NOT_CREATED",
        },
    )
