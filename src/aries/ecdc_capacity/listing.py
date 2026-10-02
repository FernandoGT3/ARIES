"""Metadados de listagens oficiais; nenhum texto editorial é persistido no frame."""

import re
from html.parser import HTMLParser
from typing import Any
from urllib.parse import parse_qs, urljoin, urlsplit, urlunsplit

from aries.contracts import ContractError
from aries.preprocessing.contracts import fingerprint
from aries.reaudit.ecdc import HOST, QUERIES, SEARCH, published_day, search_url
from aries.reaudit.http import validate_url
from aries.reaudit.temporal import END, START

VERSION = "ecdc-historical-frame-v1"


def canonical_identity(link: str, base: str = HOST) -> str:
    url = urljoin(base, link)
    p = urlsplit(url)
    url = urlunsplit((p.scheme, p.netloc, p.path, p.query, ""))
    validate_url(url)
    if p.netloc != "www.ecdc.europa.eu" or p.query or not p.path.startswith("/en/news-events/"):
        raise ContractError("ecdc-frame: identidade fora de News/Press")
    return url


class Listing(HTMLParser):
    """Subset observado do Search Drupal: controles, artigos e cursor público."""

    def __init__(self, body: bytes) -> None:
        super().__init__(convert_charrefs=True)
        self.controls: dict[str, str] = {}
        self.rows: list[dict[str, Any]] = []
        self.next: str | None = None
        self.current_text = ""
        self.pagination = False
        self._select: str | None = None
        self._active = False
        self._depth = 0
        self._row: dict[str, Any] | None = None
        self.feed(body.decode("utf-8-sig"))
        self.close()

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        a = {k: v or "" for k, v in attrs}
        if tag == "input" and a.get("name"):
            self.controls[a["name"]] = a.get("value", "")
        if tag == "select":
            self._select = a.get("name")
        if tag == "option" and self._select and "selected" in a:
            self.controls[self._select] = a.get("value", "")
        if tag == "nav" and a.get("aria-label") == "Pagination":
            self.pagination = True
        if tag == "li" and a.get("aria-current") == "page":
            self._active = True
        if tag == "article":
            self._depth += 1
            if self._depth == 1:
                types = [c for c in a.get("class", "").split() if c.startswith("ct-")]
                self._row = {
                    "category": types[0] if len(types) == 1 else "unknown",
                    "url": None,
                    "date": None,
                }
        if tag == "a":
            if a.get("aria-label") == "Next":
                self.next = a.get("href")
            if self._row is not None and self._row["url"] is None and a.get("href"):
                self._row["url"] = urljoin(HOST, a["href"])
        if tag == "time" and self._row is not None and self._row["date"] is None:
            self._row["date"] = a.get("datetime")

    def handle_data(self, data: str) -> None:
        if self._active:
            self.current_text += data

    def handle_endtag(self, tag: str) -> None:
        if tag == "li":
            self._active = False
        if tag == "select":
            self._select = None
        if tag == "article" and self._depth:
            if self._depth == 1 and self._row is not None:
                self.rows.append(self._row)
                self._row = None
            self._depth -= 1

    def metadata(self) -> dict[str, Any]:
        numbers = re.findall(r"\d+", self.current_text)
        return {
            "controls": self.controls,
            "rows": self.rows,
            "next": self.next,
            "pagination": self.pagination,
            "current_page": int(numbers[0]) - 1 if len(numbers) == 1 else None,
        }


def listing_status(
    metadata: dict[str, Any], url: str, stratum: str, *, broader: bool = False
) -> str:
    """Fail closed: eco de query/faceta/sort/page size e progresso do cursor."""
    expected = parse_qs(urlsplit(search_url(stratum)).query, keep_blank_values=True)
    actual = parse_qs(urlsplit(url).query, keep_blank_values=True)
    if urlsplit(url).scheme + "://" + urlsplit(url).netloc + urlsplit(url).path != SEARCH:
        return "SOURCE_OUT_OF_SCOPE"
    if any(actual.get(k) != v for k, v in expected.items()) or set(actual) - set(expected) - {
        "page"
    }:
        return "FILTER_NOT_APPLIED"
    if any(metadata["controls"].get(k) != v[0] for k, v in expected.items()):
        return "FILTER_NOT_APPLIED"
    try:
        number = int(actual.get("page", ["0"])[0])
    except (TypeError, ValueError):
        return "PAGINATION_UNVERIFIED"
    if number < 0 or not metadata["pagination"] or metadata["current_page"] != number:
        return "PAGINATION_UNVERIFIED"
    if metadata["next"]:
        nxt = urljoin(url, metadata["next"])
        p = urlsplit(nxt)
        nq = parse_qs(p.query, keep_blank_values=True)
        if p.scheme + "://" + p.netloc + p.path != SEARCH or nq != {
            **expected,
            "page": [str(number + 1)],
        }:
            return "FILTER_NOT_APPLIED"
    if len(metadata["rows"]) > int(expected["items_per_page"][0]):
        return "PAGE_SIZE_NOT_APPLIED"
    for row in metadata["rows"]:
        types = {"ct-news", "ct-event"}
        if broader:
            types |= {
                "ct-data",
                "ct-landing-page",
                "ct-procurement",
                "ct-publication",
                "ct-standard",
            }
        if row["category"] not in types:
            return "CATEGORY_UNVERIFIED"
        try:
            if row["category"] == "ct-news" or not broader:
                canonical_identity(row["url"] or "")
            else:
                validate_url(row["url"] or "")
                if urlsplit(row["url"]).hostname != "www.ecdc.europa.eu":
                    return "SOURCE_OUT_OF_SCOPE"
        except (ContractError, ValueError):
            return "SOURCE_OUT_OF_SCOPE"
    return "VERIFIED"


def frame_summary(
    pages: list[dict[str, Any]], endings: dict[str, str], *, broader: bool = False
) -> dict[str, Any]:
    """Recompõe origens e exaustão dos recibos; nunca aceita um flag de suficiência."""
    occurrences = []
    issues: list[str] = []
    exhausted = {}
    terminations = {}
    for stratum in QUERIES:
        chain = [p for p in pages if p["stratum"] == stratum]
        expected_url: str | None = search_url(stratum)
        previous_day: str | None = None
        seen: set[str] = set()
        termination = None
        for page in chain:
            if termination is not None or (
                expected_url is None
                or page["url"].replace("%20", "+") != expected_url.replace("%20", "+")
            ):
                raise ContractError("ecdc-frame: cadeia de cursores incompatível")
            meta = page["metadata"]
            state = listing_status(meta, page["url"], stratum, broader=broader)
            if state != "VERIFIED":
                termination = state
                continue
            if broader and any(
                row["category"] not in {"ct-news", "ct-event"} for row in meta["rows"]
            ):
                # Classes técnicas não comprovam uma taxonomia editorial completa.
                # Preserva inclusão operacional S17, mas impede concluir insuficiência
                # excluindo silenciosamente tipos editoriais ainda ambíguos.
                issues.append("SOURCE_SCOPE_UNVERIFIED")
            signature = fingerprint(meta["rows"])
            if signature in seen:
                termination = "REPEATED_PAGE"
                continue
            seen.add(signature)
            news = [r for r in meta["rows"] if r["category"] == "ct-news"]
            days = [published_day(r["date"]) for r in news]
            if any(d is None for d in days):
                issues.append("PUBLICATION_METADATA_UNVERIFIED")
            known = [d for d in days if d is not None]
            if known != sorted(known, reverse=True) or (
                previous_day and known and known[0] > previous_day
            ):
                termination = "ORDER_NOT_APPLIED"
                continue
            if known:
                previous_day = known[-1]
            for row in news:
                occurrences.append(
                    {
                        "url": canonical_identity(row["url"]),
                        "date": row["date"],
                        "sampling_stratum": stratum,
                        "listing_sha256": page["listing_sha256"],
                    }
                )
            expected_url = urljoin(page["url"], meta["next"]) if meta["next"] else None
            if news and len(known) == len(news) and all(d < START.isoformat() for d in known):
                termination = "ORDERED_WINDOW_CROSSED"
            elif expected_url is None:
                termination = "OFFICIAL_LAST_PAGE"
        ending = endings.get(stratum)
        if termination is not None and ending is not None and ending != termination:
            raise ContractError("ecdc-frame: término incompatível com as páginas")
        terminations[stratum] = termination or ending or "NOT_VISITED"
        exhausted[stratum] = termination in {"ORDERED_WINDOW_CROSSED", "OFFICIAL_LAST_PAGE"}
        if not exhausted[stratum]:
            issues.append(ending or "NOT_VISITED")
    origins: dict[str, list[dict[str, str]]] = {}
    for row in occurrences:
        day = published_day(row["date"])
        # Data desconhecida é candidata a inspeção, nunca exclusão negativa silenciosa.
        if day is None or START.isoformat() <= day <= END.isoformat():
            origin = {
                "execution_id": row["listing_sha256"],
                "sampling_stratum": row["sampling_stratum"],
                "partition": "s19_official_search",
            }
            if origin not in origins.setdefault(row["url"], []):
                origins[row["url"]].append(origin)
    return {
        "occurrences": occurrences,
        "discovered_occurrences": len(occurrences),
        "discovered_unique": len({r["url"] for r in occurrences}),
        "duplicates": len(occurrences) - len({r["url"] for r in occurrences}),
        "candidate_origins": {k: v for k, v in sorted(origins.items())},
        "terminations": terminations,
        "exhausted_by_query": exhausted,
        "sufficiently_exhaustive": all(exhausted.values()) and not issues,
        "issues": sorted(set(issues)),
    }
