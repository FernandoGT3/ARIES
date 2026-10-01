"""S17: exemplos sintéticos; nenhuma anotação ou métrica científica."""

from dataclasses import replace
from datetime import datetime, timezone

import pytest

from aries.collection import CollectionError
from aries.collection.http_common import HttpResponse
from aries.collection.pubmed import parse_records
from aries.contracts import ContractError
from aries.reaudit.http import OfficialClient, validate_url
from aries.reaudit.rights import NS, pmc_evidence, pmc_url
from aries.reaudit.temporal import (
    local_status,
    membership_query,
    publication_fields,
    temporal_audit,
)

XML = b"""<PubmedArticleSet><PubmedArticle><MedlineCitation><PMID>123</PMID>
<DateCompleted><Year>2027</Year></DateCompleted><Article><ArticleTitle>Synthetic title</ArticleTitle>
<Journal><JournalIssue><PubDate><Year>2027</Year><Month>01</Month></PubDate></JournalIssue></Journal>
<ArticleDate DateType="Electronic"><Year>2025</Year><Month>02</Month><Day>01</Day></ArticleDate>
<Abstract><AbstractText>Synthetic abstract.</AbstractText></Abstract><Language>eng</Language></Article>
</MedlineCitation><PubmedData><History><PubMedPubDate PubStatus="entrez"><Year>2026</Year></PubMedPubDate></History>
<ArticleIdList><ArticleId IdType="pmc">PMC123</ArticleId></ArticleIdList></PubmedData></PubmedArticle></PubmedArticleSet>"""


def raw():
    return parse_records(XML, ("123",))[0].to_document(datetime(2026, 10, 1, tzinfo=timezone.utc))


def pmc_xml(license_url="https://creativecommons.org/licenses/by/4.0/", pmid="123"):
    return f'''<OAI-PMH xmlns="{NS[1:-1]}"><GetRecord><record><header>
<identifier>oai:pubmedcentral.nih.gov:123</identifier><datestamp>2025-02-01</datestamp></header>
<metadata><article xmlns=""><front><article-meta><article-id pub-id-type="pmid">{pmid}</article-id>
<title-group><article-title>Synthetic title</article-title></title-group>
<abstract><p>Synthetic abstract.</p></abstract><permissions>
<license xmlns:xlink="http://www.w3.org/1999/xlink" xlink:href="{license_url}"><license-p>SYNTHETIC license evidence</license-p></license>
</permissions></article-meta></front></article></metadata></record></GetRecord></OAI-PMH>'''.encode()


def test_pdat_conflict_preserves_all_dates_and_does_not_use_entry_date():
    fields = publication_fields(XML, ("123",))["123"]
    assert len(fields["fields"]) == 4
    result = temporal_audit("2027 01", fields, matched=True)
    assert result["status"] == "QUERY_PDAT_VS_LOCAL_DATE_CONFLICT"
    assert result["temporal_eligible"] and result["eligibility_corrected"]
    assert result["local_publication"] == result["previous_publication"] == "2027 01"
    assert not temporal_audit("2027 01", fields, matched=False)["temporal_eligible"]
    assert not temporal_audit("2027 01", fields, matched=None)["temporal_eligible"]


@pytest.mark.parametrize(
    "value,status",
    [
        (None, "MISSING_PUBLICATION_DATE"),
        ("2026", "AMBIGUOUS_PUBLICATION_DATE"),
        ("2025 Winter", "UNSUPPORTED_DATE_FORMAT"),
        ("2025 02", "CONSISTENT_IN_WINDOW"),
        ("2026-09-01", "CONSISTENT_OUT_OF_WINDOW"),
    ],
)
def test_dates_preserve_precision(value, status):
    assert local_status(value) == status


def test_query_is_explicit_dp_and_rejects_injection_or_duplicates():
    assert (
        membership_query(("123", "456")) == "(123[pmid] OR 456[pmid]) AND 2025/01/01:2026/08/31[dp]"
    )
    for ids in [("123", "123"), (), ("1 OR 2",)]:
        with pytest.raises((ContractError, CollectionError)):
            membership_query(ids)


@pytest.mark.parametrize(
    "license_url,expected",
    [
        ("https://creativecommons.org/licenses/by/4.0/", "CC-BY-4.0"),
        ("http://creativecommons.org/licenses/by-nc/3.0/", "CC-BY-NC-3.0"),
        ("https://example.org/open-access", None),
        ("https://creativecommons.org/licenses/by-nd/4.0/", None),
    ],
)
def test_rights_exact_license_and_exact_artifact(license_url, expected):
    evidence = pmc_evidence(pmc_xml(license_url), "PMC123", raw())
    assert evidence["license_id"] == expected
    assert evidence["grant"] is bool(expected)
    changed = pmc_evidence(
        pmc_xml(license_url), "PMC123", replace(raw(), original_text="Other abstract")
    )
    assert changed["grant"] is False
    assert "Other abstract" not in str(changed)


def test_pmc_membership_not_license_and_identity_mismatch_fails():
    assert (
        pmc_evidence(
            pmc_xml().replace(b"https://creativecommons.org/licenses/by/4.0/", b""), "PMC123", raw()
        )["grant"]
        is False
    )
    with pytest.raises(CollectionError, match="PMC_PMID_MISMATCH"):
        pmc_evidence(pmc_xml(pmid="456"), "PMC123", raw())


@pytest.mark.parametrize(
    "url",
    [
        "https://evil.example/x",
        "http://www.ecdc.europa.eu/en/search",
        "https://pmc.ncbi.nlm.nih.gov/articles/PMC123/",
        "https://user@www.ecdc.europa.eu/en/search",
    ],
)
def test_only_official_documented_interfaces(url):
    with pytest.raises(ContractError):
        validate_url(url)


@pytest.mark.parametrize("status", [301, 403, 429])
def test_access_blocks_never_retried_or_redirected(status):
    calls = []

    def send(url, timeout):
        calls.append(url)
        return HttpResponse(status, b"")

    client = OfficialClient(send=send, sleep=lambda _: None)
    with pytest.raises(CollectionError):
        client.get(pmc_url("PMC123"))
    assert len(calls) == 1
    assert client.receipts[0]["error_code"] == f"HTTP_{status}"
    if status in (403, 429):
        with pytest.raises(CollectionError, match="HOST_STOPPED"):
            client.get(pmc_url("PMC456"))
        assert len(calls) == 1


def test_transient_retry_bounded_and_receipted():
    responses = iter([HttpResponse(503, b""), HttpResponse(200, b"synthetic")])
    client = OfficialClient(send=lambda *_: next(responses), sleep=lambda _: None, budget=2)
    assert client.get(pmc_url("PMC123")) == b"synthetic"
    assert [r["attempt"] for r in client.receipts] == [1, 2]
    with pytest.raises(CollectionError, match="REQUEST_BUDGET_EXHAUSTED"):
        client.get(pmc_url("PMC456"))


def test_efetch_nested_license_links_and_missing_artifact():
    from xml.etree import ElementTree as ET

    from aries.reaudit.rights import efetch_evidence, pmc_articles

    article = ET.fromstring(pmc_xml()).find(".//article")
    meta = article.find("front/article-meta")
    ET.SubElement(meta, "article-id", {"pub-id-type": "pmcid"}).text = "PMC123"
    license = meta.find("permissions/license")
    url = license.attrib.pop("{http://www.w3.org/1999/xlink}href")
    ET.SubElement(license, "ext-link", {"{http://www.w3.org/1999/xlink}href": url}).text = "license"
    root = ET.Element("pmc-articleset")
    root.append(article)
    parsed = pmc_articles(ET.tostring(root), {"PMC123"})
    assert efetch_evidence(parsed["PMC123"], "PMC123", raw())["grant"] is True
    with pytest.raises(CollectionError):
        pmc_articles(ET.tostring(root), {"PMC999"})
    assert pmc_articles(b"<pmc-articleset/>", {"PMC123"}) == {}


def test_ecdc_scope_dates_and_unapplied_search():
    from aries.reaudit.ecdc import TERMS, Page, article_evidence, check_search, search_url

    url = "https://www.ecdc.europa.eu/en/news-events/synthetic-only"
    payload = f'''<html><head><link rel="canonical" href="{url}">
<meta property="og:url" content="{url}"><meta property="og:type" content="News">
<meta property="og:site_name" content="European Centre for Disease Prevention and Control">
<meta property="og:title" content="SYNTHETIC"><meta name="abstract" content="Engineering only.">
<meta property="article:published_time" content="2026-08-31T23:30:00-0300"></head>
<body><article class="ct-news full"><img src="thirdparty.jpg"><p>UNLICENSED FULL BODY</p></article>
<a href="{TERMS}">notice</a></body></html>'''.encode()
    document, temporal, rights = article_evidence(payload, url, None, "a" * 64)
    assert temporal["temporal_eligible"] is True
    assert document.original_text == "Engineering only."
    assert "UNLICENSED" not in document.metadata_json
    assert rights["grant"] is True
    _, _, unknown = article_evidence(
        payload.replace(b'content="News"', b'content="Third-party"'), url, None, "a" * 64
    )
    assert unknown["grant"] is False
    with pytest.raises(CollectionError, match="SEARCH_FILTER_NOT_APPLIED"):
        check_search(
            Page(b'<input name="s" value=""><a aria-label="Next" href="?page=1">next</a>'),
            search_url("amr_enriched"),
        )
    with pytest.raises(CollectionError, match="ECDC_CANONICAL_MISMATCH"):
        article_evidence(payload, url + "/other", None, "a" * 64)


def base_files(tmp_path):
    import json
    from dataclasses import asdict

    from test_historical_acquisition import acquire_test

    result = acquire_test(tmp_path)
    base = tmp_path / "base"
    base.mkdir()
    for name, value in [
        ("pool", result.pool.to_mapping()),
        ("acquisition", result.acquisition),
        (
            "raw",
            [
                {**asdict(r), "collected_at": r.collected_at.isoformat()}
                for r in result.raws.values()
            ],
        ),
        ("prepared", [r.to_mapping() for r in result.prepared.values()]),
    ]:
        (base / f"{name}.json").write_text(json.dumps(value))
    return base, result


def test_full_offline_audit_replay_and_tamper_rejection(tmp_path, monkeypatch):
    import json

    from test_historical_acquisition import clients
    from test_scientific_calibration import PLAN

    from aries.reaudit.artifacts import AuditStore
    from aries.reaudit.pubmed import audit_pubmed
    from aries.reaudit.report import build_report

    base, result = base_files(tmp_path)
    client, _ = clients()
    original_transport = client.transport

    def send(op, params, timeout):
        response = original_transport(op, params, timeout)
        return (
            HttpResponse(
                response.status,
                response.body.replace(
                    b"SYNTHETIC ONLY", b"2025/01/01:2026/08/31[Date - Publication]"
                ),
            )
            if op == "esearch"
            else response
        )

    client.transport = send
    out = tmp_path / "audit"
    store = AuditStore(out)
    audit_pubmed(base, store, client, client)
    report = build_report(base, [out], PLAN)
    assert report["population"]["MATERIALIZED"]["total"] == len(result.pool.entries)
    assert report["population"]["ELIGIBLE"]["total"] == 0
    assert report["exclusion_reason_occurrence_total"] == 2 * len(result.pool.entries)
    assert report["calibration_sample"] == "NOT_CREATED"
    assert report["ready_to_select"] is False
    assert not (out / "candidate-manifest.json").exists()
    assert not (out / "reviewer-A.json").exists()
    # O relatório não chama o baseline. Campos científicos injetados são rejeitados,
    # inclusive quando o atacante recompõe os hashes locais (não são assinaturas).
    from aries.classification.baseline import RuleBaselineClassifier
    from aries.preprocessing.contracts import fingerprint

    def forbidden(*args, **kwargs):
        raise AssertionError("classifier called during eligibility")

    monkeypatch.setattr(RuleBaselineClassifier, "classify", forbidden)
    assert build_report(base, [out], PLAN) == report
    index_path = out / "index.json"
    original_index = index_path.read_text()
    index = json.loads(original_index)
    item_path = out / index["items"][0]["file"]
    original_item = item_path.read_text()
    for key, value in (("label", "relevant"), ("prediction", "irrelevant"), ("score", 0.99)):
        item = json.loads(original_item)
        item.pop("item_sha256")
        item[key] = value
        item["item_sha256"] = fingerprint(item)
        index["items"][0]["item_sha256"] = item["item_sha256"]
        item_path.write_text(json.dumps(item))
        index_path.write_text(json.dumps(index))
        with pytest.raises(ContractError, match="campos ausentes/desconhecidos"):
            build_report(base, [out], PLAN)
    item_path.write_text(original_item)
    index_path.write_text(original_index)
    assert build_report(base, [out], PLAN) == report
    path = next((out / "receipts").glob("*.json"))
    row = json.loads(path.read_text())
    row["matched_ids"] = []
    path.write_text(json.dumps(row))
    with pytest.raises(ContractError, match="recibos alterados"):
        build_report(base, [out], PLAN)


def test_annotation_permission_does_not_require_public_redistribution(tmp_path):
    from aries.classification.corpus import read_json
    from aries.persistence.prepared_sqlite import SQLitePreparedDocumentRepository
    from aries.persistence.sqlite import SQLiteDocumentRepository
    from aries.reaudit.artifacts import AuditStore

    document = raw()
    store = AuditStore(tmp_path / "audit")
    rights = {
        "grant": True,
        "license_id": "CC-BY-NC-4.0",
        "checked_at": document.collected_at.isoformat(),
        "status": "VERIFIED_TEXT_LICENSE",
        "evidence_locator": "https://example.org/synthetic-license",
    }
    with (
        SQLiteDocumentRepository(tmp_path / "r.db") as rr,
        SQLitePreparedDocumentRepository(tmp_path / "p.db") as pr,
    ):
        ref = store.item(
            document,
            previous=None,
            temporal={},
            rights=rights,
            origins=[],
            raw_repo=rr,
            prepared_repo=pr,
        )
    item = read_json(store.directory / ref["file"])
    assert item["permission"]["annotation_display"] is True
    assert item["permission"]["redistribution"] is None
    assert item["prepared"]["prepared_text"] == "Synthetic abstract."
    with pytest.raises(FileExistsError):
        AuditStore(store.directory)


def test_bad_port_and_dp_translation_without_publication_are_rejected():
    from aries.reaudit.temporal import verify_translation

    with pytest.raises(ContractError):
        validate_url("https://www.ecdc.europa.eu:bad/en/search")
    assert not verify_translation("2025/01/01:2026/08/31[EDAT]")
    assert not verify_translation(None)
    assert verify_translation("2025/01/01:2026/08/31[pdat]")


def test_pmc_block_stops_later_pubmed_batches(tmp_path):
    import json
    import re
    from copy import deepcopy
    from dataclasses import asdict
    from xml.etree import ElementTree as ET

    from test_historical_acquisition import FakeSource, acquire_test, fetch

    from aries.collection.pubmed_http import PubMedConfig, PubMedHttpClient
    from aries.reaudit.artifacts import AuditStore
    from aries.reaudit.pubmed import audit_pubmed

    def batch_fetch(ids):
        root = ET.Element("PubmedArticleSet")
        template = ET.fromstring(fetch(("900000001",)))[0]
        for pmid in ids:
            article = deepcopy(template)
            article.find("MedlineCitation/PMID").text = pmid
            root.append(article)
        return ET.tostring(root)

    class BatchSource(FakeSource):
        def __call__(self, operation, params, timeout):
            if operation == "efetch":
                return HttpResponse(200, batch_fetch(params["id"].split(",")))
            return super().__call__(operation, params, timeout)

    result = acquire_test(tmp_path, source=BatchSource(ids=tuple(str(i) for i in range(100, 180))))
    assert len(result.pool.entries) > 50
    base = tmp_path / "base"
    base.mkdir()
    for name, value in [
        ("pool", result.pool.to_mapping()),
        ("acquisition", result.acquisition),
        (
            "raw",
            [
                {**asdict(r), "collected_at": r.collected_at.isoformat()}
                for r in result.raws.values()
            ],
        ),
        ("prepared", [r.to_mapping() for r in result.prepared.values()]),
    ]:
        (base / f"{name}.json").write_text(json.dumps(value))
    calls = []

    def send(op, params, timeout):
        calls.append(op)
        if op == "esearch":
            ids = re.findall(r"(\d+)\[pmid\]", params["term"])
            return HttpResponse(
                200,
                (
                    "<eSearchResult><Count>"
                    + str(len(ids))
                    + "</Count><RetStart>0</RetStart><IdList>"
                    + "".join("<Id>" + i + "</Id>" for i in ids)
                    + "</IdList><QueryTranslation>2025/01/01:2026/08/31[dp]</QueryTranslation></eSearchResult>"
                ).encode(),
            )
        root = ET.fromstring(batch_fetch(params["id"].split(",")))
        for article in root:
            data = article.find("PubmedData")
            if data is None:
                data = ET.SubElement(article, "PubmedData")
            ids = data.find("ArticleIdList")
            if ids is None:
                ids = ET.SubElement(data, "ArticleIdList")
            ET.SubElement(ids, "ArticleId", {"IdType": "pmc"}).text = "PMC" + article.findtext(
                "MedlineCitation/PMID"
            )
        return HttpResponse(200, ET.tostring(root))

    config = PubMedConfig(email="synthetic@example.org", max_attempts=1)
    pub = PubMedHttpClient(config, transport=send, sleep=lambda _: None)
    pmc_calls = []

    def blocked(*args):
        pmc_calls.append(1)
        return HttpResponse(403, b"")

    pmc = PubMedHttpClient(config, transport=blocked, sleep=lambda _: None)
    out = tmp_path / "audit"
    audit_pubmed(base, AuditStore(out), pub, pmc)
    assert calls == ["esearch", "efetch"]
    assert len(pmc_calls) == 1
    index = json.loads((out / "index.json").read_text())
    assert len(index["items"]) == 50
    assert index["failures"][0]["error_code"] == "HTTP_403"


def test_ecdc_pagination_deduplication_dates_and_receipts(tmp_path):
    import json
    from html import escape
    from urllib.parse import parse_qs, urlsplit

    from aries.reaudit.artifacts import AuditStore
    from aries.reaudit.ecdc import HOST, NEWSROOM, SEARCH, TERMS, audit_ecdc
    from aries.reaudit.report import load_items

    base, result = base_files(tmp_path)
    inside = NEWSROOM + "/synthetic-in-window"
    outside = NEWSROOM + "/synthetic-out-of-window"
    calls = []

    def article(url, day):
        return f'''<link rel="canonical" href="{url}">
<meta property="og:url" content="{url}"><meta property="og:type" content="News">
<meta property="og:site_name" content="European Centre for Disease Prevention and Control">
<meta property="og:title" content="Synthetic {day}">
<meta name="abstract" content="Synthetic engineering fixture {day}.">
<meta property="article:published_time" content="{day}T09:00:00+0200">
<article class="ct-news full"></article><a href="{TERMS}">notice</a>'''.encode()

    def send(url, timeout):
        calls.append(url)
        assert timeout == 20.0
        if url == HOST + "/robots.txt":
            payload = b"User-agent: *\nAllow: /\n"
        elif url == TERMS:
            payload = b"""<a href="https://creativecommons.org/licenses/by/4.0/deed.en">CC</a>
<a href="https://creativecommons.org/licenses/by/4.0/legalcode.en">terms</a>"""
        elif url.startswith(SEARCH + "?"):
            query = parse_qs(urlsplit(url).query, keep_blank_values=True)
            next_link = (
                f'<a aria-label="Next" href="{escape(url + "&page=1", quote=True)}">next</a>'
                if "page" not in query
                else ""
            )
            payload = f'''<input name="s" value="{escape(query["s"][0], quote=True)}">
<article class="ct-news"><a href="/en/news-events/synthetic-in-window">synthetic</a>
<time datetime="2025-02-01T09:00:00+0200"></time></article>{next_link}'''.encode()
        elif url == NEWSROOM:
            payload = f'<a href="{inside}">same</a><a href="{outside}">new</a>'.encode()
        elif url == inside:
            payload = article(url, "2025-02-01")
        elif url == outside:
            payload = article(url, "2026-09-01")
        else:
            raise AssertionError(url)
        return HttpResponse(200, payload)

    directory = tmp_path / "ecdc-audit"
    store = AuditStore(directory)
    client = OfficialClient(send=send, sleep=lambda _: None, save_receipt=store.receipt)
    audit_ecdc(base, store, client)
    rows, index = load_items(directory, result.pool.pool_sha256)
    assert sum(url.startswith(SEARCH + "?") for url in calls) == 8
    assert calls.count(inside) == calls.count(outside) == 1
    assert len(index["discovered"]) == 10  # oito ocorrências Search + duas Newsroom.
    assert len({entry["url"] for entry in index["discovered"]}) == 2
    assert len(rows) == 2
    assert sum(row["temporal"]["temporal_eligible"] for row in rows) == 1
    assert all(row["rights_evidence"]["grant"] for row in rows)
    assert len(list((directory / "receipts").glob("*.json"))) == len(calls)
    assert load_items(directory, result.pool.pool_sha256) == (rows, index)
    assert json.loads((directory / "execution.json").read_text())["processed_count"] == 2
    assert not list(directory.glob("*reviewer*"))
    assert not list(directory.glob("*calibration*"))


def test_malformed_ecdc_page_and_timeout_fail_explicitly(monkeypatch):
    from aries.reaudit import http
    from aries.reaudit.ecdc import NEWSROOM, article_evidence

    with pytest.raises(CollectionError, match="ECDC_CANONICAL_MISMATCH"):
        article_evidence(b"<html><article", NEWSROOM + "/synthetic", None, "a" * 64)

    calls = []

    class TimeoutOpener:
        def open(self, request, timeout):
            calls.append(timeout)
            raise TimeoutError("synthetic timeout")

    monkeypatch.setattr(http, "build_opener", lambda *_: TimeoutOpener())
    client = OfficialClient(send=http.transport, sleep=lambda _: None)
    with pytest.raises(CollectionError, match="NETWORK_ERROR"):
        client.get(NEWSROOM)
    assert calls == [20.0, 20.0]
    assert [receipt["error_code"] for receipt in client.receipts] == [
        "NETWORK_ERROR",
        "NETWORK_ERROR",
    ]
