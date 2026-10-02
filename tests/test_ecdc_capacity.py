"""S19 fixtures SYNTHETIC / ENGINEERING ONLY, sem dados ou respostas humanos."""

import copy
from dataclasses import replace
from hashlib import sha256
from html import escape
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

import pytest
from test_governed_expansion import audit_client, synthetic_view
from test_historical_acquisition import permission
from test_reaudit import base_files
from test_scientific_calibration import PLAN

from aries.annotation.audited import load_audited_input
from aries.classification.corpus import read_json
from aries.collection.http_common import HttpResponse
from aries.contracts import ContractError
from aries.ecdc_capacity.__main__ import main
from aries.ecdc_capacity.listing import Listing, canonical_identity, frame_summary, listing_status
from aries.ecdc_capacity.workflow import (
    acquire,
    audited_capacity_view,
    capacity_report,
    configuration,
    report,
)
from aries.preprocessing.contracts import fingerprint
from aries.reaudit.artifacts import AuditStore
from aries.reaudit.ecdc import HOST, QUERIES, TERMS, article_evidence, search_url
from aries.reaudit.http import OfficialClient
from aries.reaudit.policy import resolve_rights
from aries.reaudit.pubmed import audit_pubmed

CONFIG = read_json(Path("config/ecdc-capacity-v1.json"))
NEWS = HOST + "/en/news-events/synthetic-"


def html_listing(url, rows, *, next_page=None, controls=None, current=None):
    query = parse_qs(urlsplit(url).query, keep_blank_values=True)
    values = {k: v[0] for k, v in query.items() if k != "page"}
    values.update(controls or {})
    elements = []
    for k, v in values.items():
        if k in {"items_per_page", "sort_bef_combine"}:
            elements.append(
                f'<select name="{k}"><option value="{v}" selected="selected">choice</option></select>'
            )
        else:
            elements.append(f'<input name="{k}" value="{escape(v, quote=True)}">')
    for name, day, category in rows:
        elements.append(
            f'<article class="{category} vm-list-item-advanced"><a href="{NEWS + name}">SYNTHETIC ONLY</a><time datetime="{day}"></time></article>'
        )
    number = int(query.get("page", ["0"])[0]) if current is None else current
    elements.append(
        f'<nav aria-label="Pagination"><li aria-current="page"><span>{number + 1}</span></li>'
    )
    if next_page:
        elements.append(f'<a aria-label="Next" href="{escape(next_page, quote=True)}">next</a>')
    elements.append("</nav>")
    return "".join(elements).encode()


def listing_record(stratum, rows, *, page=0, next_page=None, controls=None):
    url = search_url(stratum) + (f"&page={page}" if page else "")
    meta = Listing(html_listing(url, rows, next_page=next_page, controls=controls)).metadata()
    return {"url": url, "stratum": stratum, "metadata": meta, "listing_sha256": fingerprint(meta)}


def article(url, *, day="2025-06-01", category="News", notice=""):
    return f'''<link rel="canonical" href="{url}"><meta property="og:url" content="{url}">
<meta property="og:type" content="{category}"><meta property="og:site_name" content="European Centre for Disease Prevention and Control">
<meta property="og:title" content="SYNTHETIC {url}"><meta name="abstract" content="Engineering only {url}">
<meta property="article:published_time" content="{day}T09:00:00+02:00">
<meta property="og:updated_time" content="2026-10-02">{notice}
<article class="ct-news full">UNLICENSED BODY</article><a href="{TERMS}">notice</a>'''.encode()


def test_official_pagination_dedup_and_local_dates():
    first = search_url("random_source")
    nxt = first + "&page=1"
    pages = [
        listing_record(
            "random_source",
            [
                ("a", "2025-06-01", "ct-news"),
                ("a#same", "2025-06-01", "ct-news"),
                ("event", "2025-05-01", "ct-event"),
            ],
            next_page=nxt,
        ),
        listing_record(
            "random_source", [("old", "2024-12-31", "ct-news")], page=1, next_page=first + "&page=2"
        ),
    ]
    s = frame_summary(pages, {"random_source": "ORDERED_WINDOW_CROSSED"})
    assert s["discovered_occurrences"] == 3 and s["discovered_unique"] == 2
    assert s["duplicates"] == 1
    assert set(s["candidate_origins"]) == {NEWS + "a"}
    assert s["exhausted_by_query"]["random_source"]
    assert not s["sufficiently_exhaustive"]
    assert canonical_identity(NEWS + "a#same") == NEWS + "a"


@pytest.mark.parametrize(
    "key,value",
    [
        ("s", ""),
        ("f[0]", "categories:1244"),
        ("items_per_page", "10"),
        ("sort_bef_combine", "relevance_DESC"),
    ],
)
def test_ignored_filter_cannot_be_exhaustion(key, value):
    p = listing_record("amr_enriched", [("a", "2025-06-01", "ct-news")], controls={key: value})
    assert listing_status(p["metadata"], p["url"], p["stratum"]) == "FILTER_NOT_APPLIED"
    s = frame_summary([p], {"amr_enriched": "FILTER_NOT_APPLIED"})
    assert not s["candidate_origins"] and not s["sufficiently_exhaustive"]


@pytest.mark.parametrize("category", ["ct-publication", "unknown", "ct-dataset"])
def test_wrong_category_not_news(category):
    p = listing_record("random_source", [("a", "2025-06-01", category)])
    assert listing_status(p["metadata"], p["url"], p["stratum"]) == "CATEGORY_UNVERIFIED"


@pytest.mark.parametrize(
    "url",
    [
        "https://example.org/en/news-events/a",
        HOST + "/en/publications-data/a",
        HOST + "/en/news-events/a?query=x",
    ],
)
def test_source_identity_rejected(url):
    with pytest.raises(ContractError):
        canonical_identity(url)


@pytest.mark.parametrize(
    "day,inside",
    [("2024-12-31", False), ("2025-01-01", True), ("2026-08-31", True), ("2026-09-01", False)],
)
def test_window_not_update_date(day, inside):
    raw, temporal, _ = article_evidence(article(NEWS + "a", day=day), NEWS + "a", None, "a" * 64)
    assert temporal["temporal_eligible"] is inside
    assert raw.published_at_raw.startswith(day)


def test_repeated_page_and_nonmonotonic_dates_not_exhaustion():
    first = search_url("random_source")
    rows = [("a", "2025-06-01", "ct-news")]
    pages = [
        listing_record("random_source", rows, next_page=first + "&page=1"),
        listing_record("random_source", rows, page=1),
    ]
    s = frame_summary(pages, {"random_source": "REPEATED_PAGE"})
    assert not s["exhausted_by_query"]["random_source"]
    pages[1] = listing_record("random_source", [("b", "2026-08-01", "ct-news")], page=1)
    assert (
        frame_summary(pages, {"random_source": "ORDER_NOT_APPLIED"})["terminations"][
            "random_source"
        ]
        == "ORDER_NOT_APPLIED"
    )


def test_cursor_drops_query_and_current_page_ignored():
    p = listing_record("amr_enriched", [("a", "2025-06-01", "ct-news")], next_page="?page=1")
    assert listing_status(p["metadata"], p["url"], p["stratum"]) == "FILTER_NOT_APPLIED"
    p["metadata"]["next"] = None
    p["metadata"]["current_page"] = 1
    assert listing_status(p["metadata"], p["url"], p["stratum"]) == "PAGINATION_UNVERIFIED"


def test_official_last_page_all_queries_and_unknown_date():
    pages = [listing_record(s, [("a", "2025-06-01", "ct-news")]) for s in QUERIES]
    summary = frame_summary(pages, {s: "OFFICIAL_LAST_PAGE" for s in QUERIES})
    assert summary["sufficiently_exhaustive"]
    pages[-1] = listing_record("boundary", [("a", "unknown", "ct-news")])
    assert not frame_summary(pages, {s: "OFFICIAL_LAST_PAGE" for s in QUERIES})[
        "sufficiently_exhaustive"
    ]


@pytest.fixture
def baseline(tmp_path):
    base, _ = base_files(tmp_path)
    store = AuditStore(tmp_path / "old")
    audit_pubmed(base, store, audit_client(), audit_client())
    return base, [store.directory]


def send_source(calls, *, blocked=None, notice="", category="News"):
    def send(url, timeout):
        calls.append(url)
        if blocked and (url == HOST + "/robots.txt" or "/synthetic-" in url):
            return HttpResponse(blocked, b"")
        if url == HOST + "/robots.txt":
            return HttpResponse(200, b"User-agent: *\nAllow: /\n")
        if url == TERMS:
            return HttpResponse(
                200,
                b'<a href="https://creativecommons.org/licenses/by/4.0/deed.en">cc</a><a href="https://creativecommons.org/licenses/by/4.0/legalcode.en">cc</a>',
            )
        if "/en/search?" in url:
            assert all("/synthetic-" not in call for call in calls)
            return HttpResponse(
                200,
                html_listing(
                    url,
                    [
                        ("a", "2025-06-01", "ct-news"),
                        ("a#copy", "2025-06-01", "ct-news"),
                        ("event", "2025-06-01", "ct-event"),
                    ],
                ),
            )
        return HttpResponse(200, article(url, notice=notice, category=category))

    return send


def test_integrated_discovery_rights_capacity_and_replay(baseline, tmp_path, monkeypatch):
    def forbidden(*args, **kwargs):
        raise AssertionError("classification/selection invoked")

    monkeypatch.setattr("aries.classification.baseline.RuleBaselineClassifier.classify", forbidden)
    monkeypatch.setattr("aries.annotation.audited.select_calibration", forbidden)
    base, audits = baseline
    before = load_audited_input(base, audits, PLAN).to_mapping()
    calls = []
    run = tmp_path / "s19"
    acquire(
        base,
        audits,
        run,
        PLAN,
        CONFIG,
        client=OfficialClient(budget=300, send=send_source(calls), sleep=lambda _: None),
    )
    assert calls.count(NEWS + "a") == 1
    assert not any("/synthetic-event" in u for u in calls)
    result = report(base, audits, run, PLAN)
    assert result["verdict"] == "ECDC_CAPACITY_INSUFFICIENT"
    assert result["frame_coverage"]["discovered_occurrences"] == 8
    assert result["frame_coverage"]["discovered_unique"] == 1
    assert result["ecdc_rights_eligible"] == 1 and result["selected_count"] == 0
    assert result["capacity_by_ecdc_stratum"]["amr_enriched"]["eligible"] == 1
    assert result["capacity_by_ecdc_stratum"]["boundary"]["eligible"] == 0
    assert report(base, audits, run, PLAN) == result
    assert load_audited_input(base, audits, PLAN).to_mapping() == before
    assert not list(run.glob("*manifest*")) and not list(run.glob("*reviewer*"))
    assert all("UNLICENSED BODY" not in p.read_text() for p in (run / "items").glob("*.json"))
    view, _, _ = audited_capacity_view(base, audits, run, PLAN)
    assert len(view.candidates) == len(load_audited_input(base, audits, PLAN).candidates) + 1
    page = run / "listing-0000.json"
    original = page.read_bytes()
    page.write_bytes(original.replace(b"2025-06-01", b"2026-06-01"))
    with pytest.raises(ContractError):
        report(base, audits, run, PLAN)


@pytest.mark.parametrize("status", [401, 403, 429])
def test_access_block_stops_entire_execution(baseline, tmp_path, status):
    base, audits = baseline
    calls = []
    run = tmp_path / "blocked"
    acquire(
        base,
        audits,
        run,
        PLAN,
        CONFIG,
        client=OfficialClient(
            budget=300, send=send_source(calls, blocked=status), sleep=lambda _: None
        ),
    )
    assert len(calls) == 1
    assert report(base, audits, run, PLAN)["verdict"] == "ECDC_CAPACITY_UNRESOLVED"
    assert not list((run / "items").glob("*"))


@pytest.mark.parametrize(
    "notice,expected", [("", 1), ('<meta name="rights" content="Third party">', 0)]
)
def test_source_rights_before_storage(baseline, tmp_path, notice, expected):
    base, audits = baseline
    run = tmp_path / "rights"
    acquire(
        base,
        audits,
        run,
        PLAN,
        CONFIG,
        client=OfficialClient(
            budget=300, send=send_source([], notice=notice), sleep=lambda _: None
        ),
    )
    assert report(base, audits, run, PLAN)["ecdc_rights_eligible"] == expected
    item = read_json(next((run / "items").glob("*.json")))
    assert bool(item["raw"]["original_text"]) is bool(expected)


def test_override_does_not_infer_public_redistribution():
    raw, _, evidence = article_evidence(article(NEWS + "a"), NEWS + "a", None, "a" * 64)
    override = permission(raw, redistribution=False)
    _, rights = resolve_rights(raw, evidence, override=override)
    assert rights.internal_storage and rights.annotation_display and rights.redistribution is False
    _, restricted = resolve_rights(raw, evidence, override=replace(override, internal_storage=None))
    assert restricted.internal_storage is None


def test_article_category_gate_before_persistence(baseline, tmp_path):
    base, audits = baseline
    run = tmp_path / "category"
    acquire(
        base,
        audits,
        run,
        PLAN,
        CONFIG,
        client=OfficialClient(
            budget=300, send=send_source([], category="Report"), sleep=lambda _: None
        ),
    )
    assert not list((run / "items").glob("*.json"))
    result = report(base, audits, run, PLAN)
    assert (
        result["pending_materialization"] == 1 and result["verdict"] == "ECDC_CAPACITY_UNRESOLVED"
    )


def test_budget_is_not_exhaustion(baseline, tmp_path):
    base, audits = baseline
    run = tmp_path / "budget"
    config = {**CONFIG, "request_budget": 3}
    acquire(
        base,
        audits,
        run,
        PLAN,
        config,
        client=OfficialClient(budget=3, send=send_source([]), sleep=lambda _: None),
    )
    result = report(base, audits, run, PLAN)
    assert result["verdict"] == "ECDC_CAPACITY_UNRESOLVED"
    assert not result["frame_coverage"]["sufficiently_exhaustive"]


def test_sufficient_lower_bound_no_selection_and_blocks_override(monkeypatch):
    view = synthetic_view()
    frame = {"frame_sha256": "a" * 64, "failures": [], "endings": {}, "access": {}}
    summary = frame_summary([], {})
    result = capacity_report(view, frame, summary, PLAN)
    assert result["verdict"] == "ECDC_CAPACITY_SUFFICIENT" and result["ready_to_select"]
    assert (
        result["selected_count"] == 0
        and result["frame_coverage"]["sufficiently_exhaustive"] is False
    )
    frame["failures"] = [{"status": "HTTP_429"}]
    assert capacity_report(view, frame, summary, PLAN)["verdict"] == "ECDC_CAPACITY_UNRESOLVED"


def test_plan_seed_and_quotas_unchanged():
    assert fingerprint(PLAN) == CONFIG["selection_plan_sha256"]
    for key, value in [("seed", "changed"), ("language", "pt"), ("target_sample_size", 59)]:
        altered = copy.deepcopy(PLAN)
        altered[key] = value
        with pytest.raises(ContractError):
            configuration(CONFIG, altered)
    assert sha256(Path("config/calibration-selection-v1.json").read_bytes()).hexdigest()


@pytest.mark.parametrize("command", ["select", "acquire"])
def test_cli_no_select_or_implicit_network(tmp_path, command):
    with pytest.raises(SystemExit):
        main(
            [
                command,
                "--base",
                str(tmp_path),
                "--audits",
                str(tmp_path),
                "--output",
                str(tmp_path / "out"),
            ]
        )
    assert not (tmp_path / "out").exists()


def test_v2_broader_listing_excludes_non_news_without_inventing_strata():
    page = listing_record(
        "random_source",
        [
            ("a", "2025-06-01", "ct-news"),
            ("landing", "2025-06-01", "ct-landing-page"),
            ("report", "2025-06-01", "ct-publication"),
        ],
    )
    page["metadata"]["rows"][-1]["url"] = HOST + "/en/publications-data/synthetic-report"
    assert listing_status(page["metadata"], page["url"], "random_source") == "CATEGORY_UNVERIFIED"
    assert (
        listing_status(page["metadata"], page["url"], "random_source", broader=True) == "VERIFIED"
    )
    result = frame_summary([page], {"random_source": "OFFICIAL_LAST_PAGE"}, broader=True)
    assert set(result["candidate_origins"]) == {NEWS + "a"}
    assert result["discovered_occurrences"] == 1
    assert "SOURCE_SCOPE_UNVERIFIED" in result["issues"]
    assert result["sufficiently_exhaustive"] is False


def test_v2_query_encoding_preserves_exact_meaning():
    page = listing_record("amr_enriched", [("a", "2025-06-01", "ct-news")])
    page["url"] = page["url"].replace("+", "%20")
    assert listing_status(page["metadata"], page["url"], "amr_enriched", broader=True) == "VERIFIED"
    assert (
        frame_summary([page], {"amr_enriched": "OFFICIAL_LAST_PAGE"}, broader=True)[
            "discovered_unique"
        ]
        == 1
    )


def test_late_rate_limit_keeps_discovery_but_stops_items(baseline, tmp_path):
    base, audits = baseline
    calls = []
    original = send_source(calls)

    def send(url, timeout):
        if "/en/news-events/synthetic-" in url:
            calls.append(url)
            return HttpResponse(429, b"")
        return original(url, timeout)

    run = tmp_path / "late-block"
    acquire(
        base,
        audits,
        run,
        PLAN,
        CONFIG,
        client=OfficialClient(budget=300, send=send, sleep=lambda _: None),
    )
    result = report(base, audits, run, PLAN)
    assert result["frame_coverage"]["sufficiently_exhaustive"]
    assert result["verdict"] == "ECDC_CAPACITY_UNRESOLVED"
    assert result["pending_materialization"] == 1
    assert len([u for u in calls if "/synthetic-" in u]) == 1


def test_robots_disallow_search_before_listing(baseline, tmp_path):
    base, audits = baseline
    calls = []
    original = send_source(calls)

    def send(url, timeout):
        if url.endswith("/robots.txt"):
            calls.append(url)
            return HttpResponse(200, b"User-agent: *\nDisallow: /en/search\n")
        return original(url, timeout)

    run = tmp_path / "robots"
    acquire(
        base,
        audits,
        run,
        PLAN,
        CONFIG,
        client=OfficialClient(budget=300, send=send, sleep=lambda _: None),
    )
    assert len(calls) == 2
    assert report(base, audits, run, PLAN)["verdict"] == "ECDC_CAPACITY_UNRESOLVED"


def test_artifact_override_is_applied_by_acquisition_before_persistence(baseline, tmp_path):
    base, audits = baseline
    raw, _, _ = article_evidence(article(NEWS + "a"), NEWS + "a", None, "a" * 64)
    override = permission(raw, internal_storage=False, redistribution=False)
    run = tmp_path / "override"
    acquire(
        base,
        audits,
        run,
        PLAN,
        CONFIG,
        overrides=(override,),
        client=OfficialClient(budget=300, send=send_source([]), sleep=lambda _: None),
    )
    item = read_json(next((run / "items").glob("*.json")))
    assert item["rights_evidence"]["status"] == "ITEM_OVERRIDE"
    assert item["permission"]["internal_storage"] is False
    assert item["raw"]["original_text"] is None
    assert report(base, audits, run, PLAN)["ecdc_rights_eligible"] == 0


def test_no_override_grant_for_other_artifact(baseline, tmp_path):
    base, audits = baseline
    raw, _, _ = article_evidence(article(NEWS + "a"), NEWS + "a", None, "a" * 64)
    wrong = replace(permission(raw, internal_storage=False), observed_sha256="b" * 64)
    run = tmp_path / "wrong-override"
    acquire(
        base,
        audits,
        run,
        PLAN,
        CONFIG,
        overrides=(wrong,),
        client=OfficialClient(
            budget=300,
            send=send_source([], notice='<meta name="rights" content="unknown">'),
            sleep=lambda _: None,
        ),
    )
    item = read_json(next((run / "items").glob("*.json")))
    assert item["rights_evidence"]["item_override"] is None
    assert item["permission"]["internal_storage"] is None


def test_query_frame_claim_cannot_override_termination():
    page = listing_record("amr_enriched", [("a", "2025-06-01", "ct-news")], next_page="?page=1")
    with pytest.raises(ContractError):
        frame_summary([page], {"amr_enriched": "OFFICIAL_LAST_PAGE"})
