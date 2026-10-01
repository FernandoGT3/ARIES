"""Evidência PMC estruturada; licença só alcança o artefato textual conferido."""

import json
import re
import unicodedata
from typing import Any
from urllib.parse import urlencode
from xml.etree import ElementTree as ET

from aries.collection import CollectionError
from aries.collection.pubmed import _xml
from aries.contracts import RawDocument

OAI = "https://pmc.ncbi.nlm.nih.gov/api/oai/v1/mh/"
NS = "{http://www.openarchives.org/OAI/2.0/}"
XLINK = "{http://www.w3.org/1999/xlink}href"


def pmc_url(pmcid: str) -> str:
    if re.fullmatch(r"PMC[1-9][0-9]*", pmcid) is None:
        raise CollectionError("INVALID_PMCID")
    return (
        OAI
        + "?"
        + urlencode(
            {
                "verb": "GetRecord",
                "identifier": "oai:pubmedcentral.nih.gov:" + pmcid[3:],
                "metadataPrefix": "pmc_fm",
            }
        )
    )


def normalized(value: str | None) -> str:
    return " ".join(unicodedata.normalize("NFC", value or "").split())


def pmc_evidence(payload: bytes, pmcid: str, raw: RawDocument) -> dict[str, Any]:
    root = _xml(payload, NS + "OAI-PMH")
    error = root.find(NS + "error")
    result: dict[str, Any] = {
        "rights_source": "PMC OAI-PMH pmc_fm",
        "pmcid": pmcid,
        "evidence_locator": pmc_url(pmcid),
        "license_urls": [],
        "license_id": None,
        "license_text": None,
        "artifact_match": False,
        "grant": False,
        "status": "UNKNOWN",
    }
    if error is not None:
        result["status"] = "PMC_" + error.get("code", "UNKNOWN_ERROR")
        return result
    record = root.find(NS + "GetRecord/" + NS + "record")
    if (
        record is None
        or record.findtext(NS + "header/" + NS + "identifier")
        != "oai:pubmedcentral.nih.gov:" + pmcid[3:]
    ):
        raise CollectionError("PMC_IDENTITY_MISMATCH")
    result["record_datestamp"] = record.findtext(NS + "header/" + NS + "datestamp")
    result["sets"] = [e.text for e in record.findall(NS + "header/" + NS + "setSpec")]
    for element in record.iter():
        if element.tag.startswith("{") and not element.tag.startswith(NS):
            element.tag = element.tag.rsplit("}", 1)[-1]
    article = record.find(".//article-meta")
    if article is None:
        raise CollectionError("PMC_METADATA_MISSING")
    return article_rights(article, pmcid, raw, result)


def article_rights(
    article: ET.Element, pmcid: str, raw: RawDocument, result: dict[str, Any]
) -> dict[str, Any]:
    pmids = [e.text for e in article.findall("article-id") if e.get("pub-id-type") == "pmid"]
    if pmids != [raw.external_id]:
        raise CollectionError("PMC_PMID_MISMATCH")
    licenses = article.findall("permissions/license")
    urls = sorted(
        {
            url
            for license in licenses
            for e in license.iter()
            if (url := e.get(XLINK)) and "creativecommons.org/licenses/" in url
        }
    )
    result["license_urls"] = urls
    result["license_text"] = "\n".join("".join(e.itertext()) for e in licenses) or None
    result["copyright"] = [
        "".join(e.itertext()) for e in article.findall("permissions/copyright-statement")
    ]
    # Allowlist exata de identificadores estruturados; nenhuma inferência por palavras legais.
    ids = set()
    for url in urls:
        match = re.fullmatch(r"https?://creativecommons.org/licenses/(by|by-nc)/(3\.0|4\.0)/?", url)
        if match:
            ids.add("CC-" + match[1].upper() + "-" + match[2])
    if len(ids) == 1 and len(urls) == 1:
        result["license_id"] = next(iter(ids))
    title = article.find("title-group/article-title")
    abstracts = article.findall("abstract")
    pmc_title = "".join(title.itertext()) if title is not None else None
    pmc_abstract = "\n".join("".join(e.itertext()) for e in abstracts) or None
    sections = json.loads(raw.metadata_json or "{}").get("abstract_sections", [])
    section_text = " ".join(section["text"] for section in sections)
    reconstructed = "\n".join(
        (f"{section['label']}: " if section["label"] else "") + section["text"]
        for section in sections
    )
    paragraphs = " ".join(
        "".join(e.itertext()) for abstract in abstracts for e in abstract.iter("p")
    )
    # A apresentação dos títulos de seção difere entre NLM/JATS. Compara o conteúdo
    # das seções, sem remover negações/pontuação ou alterar o snapshot PubMed.
    result["match_policy"] = (
        "NFC whitespace; title terminal period; abstract full or ordered section paragraphs"
    )
    result["artifact_match"] = (
        bool(raw.original_text)
        and normalized(raw.title).rstrip(".") == normalized(pmc_title).rstrip(".")
        and (
            normalized(raw.original_text) == normalized(pmc_abstract)
            or (
                bool(sections)
                and reconstructed == raw.original_text
                and bool(paragraphs)
                and normalized(section_text) == normalized(paragraphs)
            )
        )
    )
    result["grant"] = bool(result["license_id"] and result["artifact_match"])
    result["status"] = (
        "VERIFIED_TEXT_LICENSE"
        if result["grant"]
        else "ARTIFACT_MISMATCH"
        if result["license_id"]
        else "LICENSE_UNKNOWN_OR_UNSUPPORTED"
    )
    # Não inclui abstract/título PMC no resultado se a autorização não foi demonstrada.
    return result


def pmc_articles(payload: bytes, expected: set[str]) -> dict[str, ET.Element]:
    root = _xml(payload, "pmc-articleset")
    articles: dict[str, ET.Element] = {}
    for article in root.findall("article/front/article-meta"):
        values = [e.text for e in article.findall("article-id") if e.get("pub-id-type") == "pmcid"]
        if len(values) != 1 or values[0] not in expected or values[0] in articles:
            raise CollectionError("PMC_IDENTITY_MISMATCH")
        assert values[0] is not None
        articles[values[0]] = article
    return articles


def efetch_evidence(article: ET.Element, pmcid: str, raw: RawDocument) -> dict[str, Any]:
    result: dict[str, Any] = {
        "rights_source": "PMC EFetch JATS",
        "pmcid": pmcid,
        "evidence_locator": "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/efetch.fcgi?db=pmc&id="
        + pmcid[3:],
        "license_urls": [],
        "license_id": None,
        "license_text": None,
        "artifact_match": False,
        "grant": False,
        "status": "UNKNOWN",
    }
    return article_rights(article, pmcid, raw, result)
