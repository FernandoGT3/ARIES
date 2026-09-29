"""ESearch/EFetch → registros bibliográficos → RawDocument, sem SQL ou inferência."""

import json
import re
from collections.abc import Callable, Iterator
from dataclasses import dataclass
from datetime import datetime, timezone
from uuid import uuid4
from xml.etree import ElementTree as ET

from aries.collection import CollectionError, CollectionRequest
from aries.collection.pubmed_http import BASE_URL, MAX_RESPONSE_BYTES, PubMedHttpClient
from aries.contracts import RawDocument

PARSER_VERSION = "pubmed-xml-v1"


def _xml(payload: bytes, root_tag: str) -> ET.Element:
    try:
        if len(payload) > MAX_RESPONSE_BYTES:
            raise CollectionError("RESPONSE_TOO_LARGE")
        text = payload.decode("utf-8-sig")
        # O DTD externo oficial é permitido, mas nunca carregado por ElementTree.
        # Proíbe entidades declaradas/internas e outros encodings antes do parsing.
        if (
            "\x00" in text
            or "<!ENTITY" in text.upper()
            or re.search(r"<!DOCTYPE[^>]*\[", text, re.I)
        ):
            raise CollectionError("UNSAFE_XML")
        root = ET.fromstring(text)
    except (UnicodeError, ET.ParseError):
        raise CollectionError("INVALID_XML") from None
    if (
        root.tag == "ERROR"
        or root.find(".//ERROR") is not None
        or root.find("ErrorList") is not None
    ):
        raise CollectionError("SOURCE_ERROR")
    if root.tag != root_tag:
        raise CollectionError("INVALID_RESPONSE")
    return root


def _text(element: ET.Element | None) -> str | None:
    if element is None:
        return None
    text = "".join(element.itertext())
    return text if text.strip() else None


def _pmid(value: str | None) -> str:
    if value is None or re.fullmatch(r"[1-9][0-9]*", value) is None:
        raise CollectionError("INVALID_PMID")
    return value


@dataclass(frozen=True)
class SearchResult:
    total: int
    ids: tuple[str, ...]
    query_translation: str | None
    warnings: tuple[str, ...]


def parse_search(payload: bytes, maximum: int) -> SearchResult:
    root = _xml(payload, "eSearchResult")
    try:
        total = int(root.findtext("Count", ""))
        start = int(root.findtext("RetStart", ""))
    except ValueError:
        raise CollectionError("INVALID_SEARCH_RESPONSE") from None
    ids = tuple(_pmid(node.text) for node in root.findall("IdList/Id"))
    if (
        total < 0
        or start != 0
        or root.find("IdList") is None
        or len(ids) != min(total, maximum)
        or len(set(ids)) != len(ids)
    ):
        raise CollectionError("PARTIAL_SEARCH_RESPONSE")
    return SearchResult(
        total,
        ids,
        root.findtext("QueryTranslation"),
        tuple(node.tag for node in root.findall("WarningList/*")),
    )


@dataclass(frozen=True)
class PubMedRecord:
    pmid: str
    title: str | None
    abstract: str | None
    published_at_raw: str | None
    language: str | None
    metadata_json: str

    def to_document(self, collected_at: datetime) -> RawDocument:
        return RawDocument(
            schema_version="2",
            document_id=str(uuid4()),
            document_version=str(uuid4()),
            source_id="pubmed",
            source_name="PubMed",
            external_id=self.pmid,
            original_url=f"https://pubmed.ncbi.nlm.nih.gov/{self.pmid}/",
            collected_at=collected_at,
            title=self.title,
            original_text=self.abstract,
            published_at_raw=self.published_at_raw,
            language=self.language,
            metadata_json=self.metadata_json,
        )


def _record(node: ET.Element) -> PubMedRecord:
    if node.tag == "PubmedArticle":
        citation = node.find("MedlineCitation")
        article = node.find("MedlineCitation/Article")
        data = node.find("PubmedData")
        date_path = "Journal/JournalIssue/PubDate"
    elif node.tag == "PubmedBookArticle":
        citation = node.find("BookDocument")
        article = citation
        data = node.find("PubmedBookData")
        date_path = "Book/PubDate"
    else:
        raise CollectionError("UNSUPPORTED_RECORD_TYPE")
    if citation is None or article is None:
        raise CollectionError("INVALID_RECORD")
    pmid_node = citation.find("PMID")
    pmid = _pmid(_text(pmid_node))
    title = _text(article.find("ArticleTitle"))
    sections = []
    for section in article.findall("Abstract/AbstractText"):
        sections.append(
            {
                "text": "".join(section.itertext()),
                "label": section.get("Label"),
                "category": section.get("NlmCategory"),
            }
        )
    abstract = (
        "\n".join((f"{s['label']}: " if s["label"] else "") + (s["text"] or "") for s in sections)
        if sections
        else None
    )
    date = article.find(date_path)
    if date is None:
        date_path = "ArticleDate"
        date = article.find(date_path)
    date_parts = (
        [{"name": child.tag, "value": _text(child)} for child in date] if date is not None else []
    )
    publication = " ".join(part["value"] for part in date_parts if part["value"]) or None
    languages = [text for e in article.findall("Language") if (text := _text(e)) is not None]
    identifiers: list[dict[str, str | None]] = []
    if data is not None:
        identifiers.extend(
            {"type": e.get("IdType"), "value": _text(e)}
            for e in data.findall("ArticleIdList/ArticleId")
        )
    identifiers.extend(
        {"type": e.get("EIdType"), "value": _text(e)} for e in article.findall("ELocationID")
    )
    authors = [
        {
            child.tag: _text(child)
            for child in author
            if child.tag in {"LastName", "ForeName", "Initials", "Suffix", "CollectiveName"}
        }
        for author in article.findall("AuthorList/Author")
    ]
    metadata = {
        "content_scope": "abstract" if sections else ("title_only" if title else "metadata_only"),
        "provenance": {
            "acquisition_endpoint": BASE_URL + "efetch.fcgi",
            "format": "pubmed-xml",
            "parser_version": PARSER_VERSION,
            "record_type": node.tag,
        },
        "abstract_sections": sections,
        "languages": languages,
        "identifiers": identifiers,
        "journal": _text(article.find("Journal/Title")),
        "authors": authors,
        "publication_types": [
            _text(e) for e in article.findall("PublicationTypeList/PublicationType")
        ],
        "publication_date": {
            "path": date_path if date is not None else None,
            "parts": date_parts,
            "attributes": dict(date.attrib) if date is not None else {},
        },
        "pmid_version": pmid_node.get("Version") if pmid_node is not None else None,
        "mesh_terms": [
            {
                "descriptor": _text(e.find("DescriptorName")),
                "qualifiers": [_text(q) for q in e.findall("QualifierName")],
            }
            for e in citation.findall("MeshHeadingList/MeshHeading")
        ],
        "source_dates": {
            name: [{"name": e.tag, "value": _text(e)} for e in parent]
            for name in ("DateRevised", "DateCompleted")
            if (parent := citation.find(name)) is not None
        },
    }
    return PubMedRecord(
        pmid,
        title,
        abstract,
        publication,
        languages[0] if languages else None,
        json.dumps(metadata, ensure_ascii=False, sort_keys=True),
    )


def parse_records(payload: bytes, expected_ids: tuple[str, ...]) -> tuple[PubMedRecord, ...]:
    root = _xml(payload, "PubmedArticleSet")
    records = tuple(_record(node) for node in root)
    ids = tuple(record.pmid for record in records)
    if len(set(ids)) != len(ids) or set(ids) != set(expected_ids):
        raise CollectionError("PARTIAL_FETCH_RESPONSE")
    by_id = {record.pmid: record for record in records}
    return tuple(by_id[pmid] for pmid in expected_ids)


class PubMedCollector:
    source_id = "pubmed"
    component = "aries.collection.pubmed"
    version = PARSER_VERSION

    def __init__(
        self,
        client: PubMedHttpClient,
        *,
        now: Callable[[], datetime] = lambda: datetime.now(timezone.utc),
    ) -> None:
        self.client = client
        self.now = now
        self.search_result: SearchResult | None = None

    def collect(self, request: CollectionRequest) -> Iterator[RawDocument]:
        self.search_result = None
        payload = self.client.request(
            "esearch",
            {
                "term": request.query,
                "retstart": "0",
                "retmax": str(request.max_records),
                "sort": "pub_date",
            },
        )
        # Captura IDs de uma única busca limitada antes dos fetches: páginas não
        # refazem a query sobre um índice que pode ter mudado entre requisições.
        search = parse_search(payload, request.max_records)
        self.search_result = search
        for start in range(0, len(search.ids), request.batch_size):
            ids = search.ids[start : start + request.batch_size]
            response = self.client.request("efetch", {"id": ",".join(ids)})
            collected_at = self.now()
            for record in parse_records(response, ids):
                yield record.to_document(collected_at)
