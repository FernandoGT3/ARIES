"""RSS 2.0 UTF-8 → RawDocument v2. Conteúdo do feed é dado, nunca instrução."""

import io
import json
import re
from collections.abc import Callable, Iterator
from dataclasses import dataclass
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from urllib.parse import urlsplit
from uuid import uuid4
from xml.etree import ElementTree as ET

from aries.collection import CollectionError
from aries.collection.rss_http import MAX_RESPONSE_BYTES, RSSHttpClient, validate_feed_url
from aries.contracts import ContractError, RawDocument

PARSER_VERSION = "rss-xml-v1"
DC = "{http://purl.org/dc/elements/1.1/}"
DCTERMS = "{http://purl.org/dc/terms/}"
ATOM = "{http://www.w3.org/2005/Atom}"


@dataclass(frozen=True)
class RSSSource:
    source_id: str
    feed_url: str
    source_name: str | None = None

    def __post_init__(self) -> None:
        if (
            not isinstance(self.source_id, str)
            or not re.fullmatch(r"[a-z][a-z0-9_-]{0,79}", self.source_id)
            or self.source_id in {"rss", "pubmed"}
        ):
            raise ContractError(
                "source_id: identificador próprio do feed obrigatório; rss/pubmed reservados"
            )
        validate_feed_url(self.feed_url)
        if self.source_name is not None:
            if not isinstance(self.source_name, str) or not self.source_name.strip():
                raise ContractError("source_name: texto não vazio obrigatório")
            try:
                self.source_name.encode("utf-8")
            except UnicodeError:
                raise ContractError("source_name: UTF-8 obrigatório") from None


@dataclass(frozen=True)
class FeedRequest:
    max_records: int = 100

    def __post_init__(self) -> None:
        if type(self.max_records) is not int or not 1 <= self.max_records <= 1000:
            raise ContractError("max_records: inteiro entre 1 e 1000 obrigatório")

    def execution_metadata(self) -> dict[str, object]:
        return {"max_records": self.max_records}


def _xml(payload: bytes) -> ET.Element:
    if len(payload) > MAX_RESPONSE_BYTES:
        raise CollectionError("RESPONSE_TOO_LARGE")
    try:
        text = payload.decode("utf-8-sig")
        if "\x00" in text or "<!DOCTYPE" in text.upper() or "<!ENTITY" in text.upper():
            raise CollectionError("UNSAFE_XML")
        encoding = re.match(r"""\s*<\?xml\b[^>]*\bencoding\s*=\s*(['"])(.*?)\1""", text)
        if encoding and encoding[2].lower().replace("-", "") != "utf8":
            raise CollectionError("UNSUPPORTED_XML_ENCODING")
        parser = ET.iterparse(io.StringIO(text), events=("start", "end"))
        depth = nodes = 0
        root: ET.Element | None = None
        for event, node in parser:
            if event == "start":
                if root is None:
                    root = node
                depth += 1
                nodes += 1
                if depth > 64 or nodes > 20000:
                    raise CollectionError("XML_LIMIT_EXCEEDED")
            else:
                depth -= 1
        if root is None:
            raise CollectionError("INVALID_XML")
    except (UnicodeError, ET.ParseError):
        raise CollectionError("INVALID_XML") from None
    if root.tag != "rss" or root.get("version") != "2.0":
        raise CollectionError("UNSUPPORTED_FEED_FORMAT")
    channels = root.findall("channel")
    if len(channels) != 1:
        raise CollectionError("INVALID_FEED")
    return channels[0]


def _field(parent: ET.Element, name: str) -> str | None:
    nodes = parent.findall(name)
    if len(nodes) > 1 or (nodes and len(nodes[0])):
        # RSS textual exige HTML escapado/CDATA; não descarta markup XML silenciosamente.
        raise CollectionError("INVALID_RSS_FIELD")
    text = nodes[0].text if nodes else None
    return text if text is not None and text.strip() else None


def _item_url(value: str | None) -> str | None:
    if value is None:
        return None
    value = value.strip()
    try:
        url = urlsplit(value)
        if (
            url.scheme not in {"http", "https"}
            or not url.hostname
            or url.username is not None
            or url.password is not None
            or any(c.isspace() or ord(c) < 32 for c in value)
        ):
            return None
        url.port
    except ValueError:
        return None
    return value


def _date_status(value: str | None) -> str:
    if value is None:
        return "missing"
    try:
        parsed = parsedate_to_datetime(value)
        return "valid" if parsed.utcoffset() is not None else "unknown_timezone"
    except (ValueError, TypeError, OverflowError):
        return "invalid"


def parse_feed(
    payload: bytes, source: RSSSource, request: FeedRequest, collected_at: datetime
) -> Iterator[RawDocument]:
    """Para na primeira falha de item, preservando entregas anteriores no consumidor.

    Datas inválidas ficam literais e sinalizadas; sem ID/URL suficiente o item falha.
    Somente itens selecionados pelo limite local são mapeados.
    """
    channel = _xml(payload)
    feed_title = _field(channel, "title")
    feed_language = _field(channel, "language")
    seen = set()
    for item in channel.findall("item")[: request.max_records]:
        guid_raw = _field(item, "guid")
        guid = guid_raw.strip() if guid_raw else None
        guid_node = item.find("guid")
        permalink = guid_node.get("isPermaLink", "true") if guid_node is not None else None
        if permalink not in (None, "true", "false"):
            raise CollectionError("INVALID_GUID", external_id=guid)
        raw_link = _field(item, "link")
        link = _item_url(raw_link)
        if raw_link is not None and link is None:
            raise CollectionError("INVALID_ITEM_URL", external_id=guid)
        if guid is not None and permalink == "true" and _item_url(guid) is None:
            raise CollectionError("INVALID_GUID", external_id=guid)
        url = link or (_item_url(guid) if permalink == "true" else None)
        external_id = guid or url
        if external_id is None:
            raise CollectionError("MISSING_ITEM_IDENTITY")
        if url is None:
            raise CollectionError("MISSING_ITEM_URL", external_id=external_id)
        if external_id in seen:
            raise CollectionError("DUPLICATE_ITEM_IDENTITY", external_id=external_id)
        seen.add(external_id)
        try:
            title = _field(item, "title")
            summary = _field(item, "description")
            published = _field(item, "pubDate")
            language = _field(item, DC + "language") or feed_language
            authors = [
                value
                for name in ("author", DC + "creator")
                if (value := _field(item, name)) is not None
            ]
            metadata = {
                "transport": "rss",
                "content_scope": "feed_summary" if summary is not None else "metadata_only",
                "feed_title": feed_title,
                "feed_language": feed_language,
                "identity_method": "guid" if guid else "item_url",
                "guid": {"value": guid_raw, "is_permalink": permalink},
                "item_link_raw": raw_link,
                "authors": authors,
                "categories": [
                    {"value": "".join(node.itertext()), "domain": node.get("domain")}
                    for node in item.findall("category")
                ],
                "publication_date_status": _date_status(published),
                "updated_at_raw": _field(item, DCTERMS + "modified")
                or _field(item, ATOM + "updated"),
                "provenance": {
                    "feed_url": source.feed_url,
                    "format": "rss-2.0",
                    "parser_version": PARSER_VERSION,
                },
            }
            yield RawDocument(
                schema_version="2",
                document_id=str(uuid4()),
                document_version=str(uuid4()),
                source_id=source.source_id,
                source_name=source.source_name or source.source_id,
                external_id=external_id,
                original_url=url,
                title=title,
                original_text=summary,
                published_at_raw=published,
                language=language,
                collected_at=collected_at,
                metadata_json=json.dumps(metadata, ensure_ascii=False, sort_keys=True),
            )
        except (CollectionError, ContractError) as error:
            code = error.code if isinstance(error, CollectionError) else "INVALID_DOCUMENT"
            raise CollectionError(code, external_id=external_id) from None


class RSSCollector:
    component = "aries.collection.rss"
    version = PARSER_VERSION

    def __init__(
        self,
        source: RSSSource,
        client: RSSHttpClient,
        *,
        now: Callable[[], datetime] = lambda: datetime.now(timezone.utc),
    ) -> None:
        self.source, self.source_id, self.client, self.now = source, source.source_id, client, now

    def collect(self, request: FeedRequest) -> Iterator[RawDocument]:
        payload = self.client.fetch(self.source.feed_url)
        yield from parse_feed(payload, self.source, request, self.now())
