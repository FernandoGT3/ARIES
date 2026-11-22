"""E2a: registro Briefing determinístico sobre catálogo sintético e vistas ARIES falsas."""

import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "extensions"))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "experimental"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from briefing_catalog.catalog import import_package
from demo.briefing.record import generate, reopen
from test_briefing_catalog import E23, records, write_package

from aries.contracts import ContractError


def stages(label):
    return {
        "A05": {"status": "SUCCEEDED", "decision": "classified", "label": label},
        "A06": {"status": "SUCCEEDED", "mentions": 2, "events": 0},
        "A08": {"status": "SUCCEEDED", "summary_spans": 1},
    }


class View:
    def __init__(self, name, hidden=()):
        self.name, self.hidden = name, set(hidden)

    def overview(self):
        items = []
        for rank, doc in enumerate(E23, 1):
            shown = doc["example_id"] not in self.hidden
            items.append(
                {
                    "query_identity": f"{self.name}-{rank}".ljust(64, "0"),
                    "rank": rank,
                    "candidate_id": doc["example_id"],
                    "category": doc["category"],
                    "display_state": "DISPLAYABLE" if shown else "REDACTED_RIGHTS",
                    "title": doc["title"] if shown else None,
                    "stages": stages("relevant"),
                    "populations": ["P13"],
                    "conditions": {"P·r1:P": {"a06_status": "ACCEPTED", "a08_status": "ACCEPTED",
                                              "summary_status": "OK", "summary_spans": 1}},
                }
            )  # fmt: skip
        return {
            "items": items,
            "execution": {"results_sha256": "c0" * 32},
            "manifest_sha256": "c1" * 32,
            "closure_sha256": "c3" * 32,
        }


class A09:
    def overview(self):
        return {"manifest_sha256": "a9" * 32}

    def queue(self, condition):
        return {
            "items": [
                {"candidate_id": d["example_id"], "record_id": f"{condition}-{d['example_id']}",
                 "area": "REVIEW", "routing": "S34_COMPATIBLE", "score": 1,
                 "reason_code": "R", "review_indication": "REQUIRED",
                 "review_performed": "NOT_OBSERVED", "display_state": "DISPLAYABLE"}
                for d in E23
            ]
        }  # fmt: skip


def views(hidden=()):
    return View("c0", hidden), View("c1v2"), View("c1v3"), A09()


@pytest.fixture
def catalog(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    (tmp_path / "data").mkdir()
    monkeypatch.setattr("urllib.request.urlopen", lambda *a, **k: pytest.fail("rede"))
    write_package(tmp_path / "export", *records())
    import_package(Path("data/catalog"), tmp_path / "export", E23)
    return Path("data/catalog")


def test_generation_is_deterministic_and_reopens(catalog):
    first = generate(catalog, views(), Path("data/b1"))
    second = generate(catalog, views(), Path("data/b2"))
    assert first["parts"] == second["parts"]
    opened = reopen(Path("data/b1"))
    assert opened["receipt"]["parts"] == first["parts"]
    validity = opened["overview"]["validity"]
    assert validity["alert_authorized"] is False and validity["llm_calls"] == 0
    assert validity["chatgpt_material"] == "EXTERNAL_NOT_EVIDENCE_NOT_GOLD"
    with pytest.raises(ContractError, match="OUTPUT_MUST_BE_NEW"):
        generate(catalog, views(), Path("data/b1"))


def test_periods_keep_provenance_and_processing_state(catalog):
    generate(catalog, views(), Path("data/b"))
    opened = reopen(Path("data/b"))
    periods = {p["period_id"]: p for p in opened["periods"]["periods"]}
    assert list(periods) == sorted(periods)
    auto = periods["2026-10-23"]
    assert auto["provenance_class"] == "AUTOMATED_EXECUTION_CONFIRMED"
    assert auto["original_text"] == "Authored synthetic weekly text."
    assert auto["stats"]["aries_processed"] == 1 and auto["stats"]["not_processed"] == 0
    assert auto["findings"][0]["aries_documents"] == ["ex-1"]
    retro = periods["2026-10-30"]
    assert retro["provenance_class"] == "RETROSPECTIVE_RECONSTRUCTION"
    # f-2 cita uma fonte ligada (s-url) e outra em conflito de DOI (não processada).
    assert retro["stats"]["aries_processed"] == 1 and retro["stats"]["not_processed"] == 1
    assert periods["2026-09-09"]["original_text"] is None
    overview_periods = opened["overview"]["periods"]
    assert all("original_text" not in p and "findings" not in p for p in overview_periods)
    archive = opened["archive"]["findings"]
    assert [f["finding_id"] for f in archive] == ["f-3"]
    assert all(
        f["scientific_status"] == "EXTERNAL_MATERIAL_NOT_EVIDENCE_NOT_GOLD"
        for p in periods.values()
        for f in p["findings"]
    )


def test_documents_join_aries_results_and_chatgpt_mentions(catalog):
    generate(catalog, views(hidden={"ex-2"}), Path("data/b"))
    overview = reopen(Path("data/b"))["overview"]
    docs = {d["example_id"]: d for d in overview["documents"]}
    one = docs["ex-1"]
    assert one["chatgpt"] == {
        "sources": ["s-doi"],
        "findings": ["f-1"],
        "periods": ["2026-10-23"],
    }
    assert set(one["conditions"]) == {"C0", "C1-v2", "C1-v3"}
    assert one["a09"]["C0"]["routing"] == "S34_COMPATIBLE"
    assert one["s51a_candidate"] == "ART-1"
    hidden = docs["ex-2"]
    assert hidden["title"] is None and hidden["publication_date"] is None
    assert docs["ex-3"]["chatgpt"] == {"sources": [], "findings": [], "periods": []}
    stats = overview["stats"]
    assert stats["e23_documents"] == 3 and stats["e23_in_weekly_reports"] == 2
    assert stats["sources"]["aries_processed"] == 2 and stats["sources"]["not_processed"] == 3
    assert overview["inputs"]["aries_views"] == {
        "C0": "c0" * 32,
        "C1-v2": "c1" * 32,
        "C1-v3": "c3" * 32,
        "A09": "a9" * 32,
    }


def test_sources_part_marks_verification_and_safe_urls(catalog):
    generate(catalog, views(), Path("data/b"))
    sources = {s["source_id"]: s for s in reopen(Path("data/b"))["sources"]["sources"]}
    assert sources["s-doi"]["verification_class"] == "VERIFIED"
    assert sources["s-doi"]["identity_basis"] == "DOI_EXACT+PMID_EXACT+URL_EXACT"
    assert sources["s-title"]["verification_class"] == "FAILED"
    assert sources["s-title"]["aries_processed"] is False
    assert sources["s-url"]["periods"] == ["2026-10-30"]
    assert all(
        s["url"] is None or s["url"].startswith(("http://", "https://")) for s in sources.values()
    )


@pytest.mark.parametrize("part", ["overview.json", "periods.json", "receipt.json"])
def test_tampering_is_refused(catalog, part):
    generate(catalog, views(), Path("data/b"))
    path = Path("data/b") / part
    value = json.loads(path.read_text())
    value["value"]["schema"] = "tampered"
    path.chmod(0o600)
    path.write_text(json.dumps(value))
    with pytest.raises(ContractError):
        reopen(Path("data/b"))


# -- E2b: endpoints somente leitura ------------------------------------------------------------


def _get(briefing, path):
    from http.client import HTTPResponse
    from types import SimpleNamespace

    from demo.s38 import server
    from test_demo_ui import _pair

    with _pair() as (client, peer):
        client.settimeout(10)
        client.sendall(f"GET {path} HTTP/1.0\r\nHost: 127.0.0.1:8766\r\n\r\n".encode())
        instance = SimpleNamespace(
            adapters={}, s50_adapters={}, s51_adapters={}, briefing=briefing, server_port=8766
        )
        server.Handler(peer, ("127.0.0.1", 1), instance)
        response = HTTPResponse(client)
        response.begin()
        return response.status, response.read()


def test_server_serves_the_sealed_briefing_read_only(catalog):
    from demo.briefing.presentation import BriefingPresentation

    generate(catalog, views(), Path("data/b"))
    briefing = BriefingPresentation(Path("data/b"))
    status, body = _get(briefing, "/api/briefing/overview")
    overview = json.loads(body)
    assert status == 200 and overview["presentation_version"] == "aries-briefing-presentation-v1"
    assert "Authored synthetic weekly text" not in body.decode()
    assert str(Path.cwd()) not in body.decode()
    status, body = _get(briefing, "/api/briefing/period?period=2026-10-23")
    period = json.loads(body)
    assert status == 200 and period["period"]["original_text"] == "Authored synthetic weekly text."
    assert [s["source_id"] for s in period["sources"]] == ["s-doi"]
    status, body = _get(briefing, "/api/briefing/period?period=archive")
    assert status == 200 and json.loads(body)["period"]["findings"][0]["finding_id"] == "f-3"
    assert _get(briefing, "/api/briefing/period?period=2020-01-01")[0] == 404
    assert _get(briefing, "/api/briefing/period?period=../x")[0] == 400
    assert _get(briefing, "/api/briefing/overview?x=1")[0] == 400
    status, body = _get(briefing, "/api/briefing/sources")
    assert status == 200 and len(json.loads(body)["sources"]) == 5
    assert _get(None, "/api/briefing/overview")[0] == 503


def test_presentation_refuses_a_tampered_record(catalog):
    from demo.briefing.presentation import BriefingPresentation

    generate(catalog, views(), Path("data/b"))
    briefing = BriefingPresentation(Path("data/b"))
    path = Path("data/b/sources.json")
    value = json.loads(path.read_text())
    value["value"]["sources"][0]["title"] = "forged"
    path.chmod(0o600)
    path.write_text(json.dumps(value))
    with pytest.raises(ContractError):
        briefing.sources()


def test_briefing_modules_are_outside_the_a09_p2_signature():
    from a09_consultative.derived import implementation

    assert not any("briefing" in path for path in implementation())


class Display:
    """Vista C0 viva com estado de exibição controlável (regressão de direitos)."""

    def __init__(self, hidden=()):
        self.hidden = set(hidden)

    def overview(self):
        return {
            "items": [
                {
                    "candidate_id": d["example_id"],
                    "display_state": "REDACTED"
                    if d["example_id"] in self.hidden
                    else "DISPLAYABLE",
                }
                for d in E23
            ]
        }


def test_rights_revoked_after_generation_are_enforced_on_read(catalog):
    from demo.briefing.presentation import BriefingPresentation

    generate(catalog, views(), Path("data/b"))  # todos exibíveis na geração
    sealed = reopen(Path("data/b"))["overview"]["documents"]
    assert next(d for d in sealed if d["example_id"] == "ex-1")["title"] == "Doc"
    live = Display()
    briefing = BriefingPresentation(Path("data/b"), live)
    shown = {d["example_id"]: d for d in briefing.overview()["documents"]}
    assert shown["ex-1"]["title"] == "Doc" and shown["ex-1"]["display_state"] == "DISPLAYABLE"
    live.hidden = {"ex-1"}  # direito revogado depois da geração
    status, body = _get(briefing, "/api/briefing/overview")
    assert status == 200
    hidden = next(d for d in json.loads(body)["documents"] if d["example_id"] == "ex-1")
    assert hidden["title"] is None and hidden["publication_date"] is None
    assert hidden["display_state"] == "REDACTED"
    assert hidden["conditions"]["C0"]["stages"]["A06"] == {"status": "SUCCEEDED"}
    assert hidden["conditions"]["C1-v3"]["variants"] == {}
    assert hidden["a09"]["C0"]["score"] is None
    assert hidden["a09"]["C0"]["reason_code"] == "REDACTED"
    assert hidden["chatgpt"] == {"sources": [], "findings": [], "periods": []}


def test_without_a_live_view_every_e23_field_is_redacted(catalog):
    from demo.briefing.presentation import BriefingPresentation

    generate(catalog, views(), Path("data/b"))
    overview = BriefingPresentation(Path("data/b")).overview()
    assert overview["display_revalidated"] is False
    assert all(
        d["title"] is None and d["display_state"] == "REDACTED" for d in overview["documents"]
    )


def test_api_hides_internal_references_and_uses_the_single_coverage_rule(catalog):
    from briefing_catalog.catalog import Catalog
    from briefing_catalog.metrics import report_coverage
    from demo.briefing.presentation import BriefingPresentation

    generate(catalog, views(), Path("data/b"))
    briefing = BriefingPresentation(Path("data/b"), Display())
    overview = briefing.overview()
    period = briefing.period("2026-10-23")
    for value in (overview["periods"][0], period["period"]):
        assert "report_reference" not in value and "briefing_id" not in value
    stored = Catalog(catalog / "catalog.sqlite3")
    expected = report_coverage(stored.entities(), stored.links())
    assert overview["stats"]["report_coverage"] == expected
    assert overview["stats"]["sources_in_reports_not_processed"] == expected["not_processed"]
    finding = period["period"]["findings"][0]
    assert finding["one_health_dimensions"] == ["animal", "humana"]


def test_revoked_document_cannot_be_reached_through_any_route(catalog):
    from demo.briefing.presentation import BriefingPresentation

    generate(catalog, views(), Path("data/b"))
    briefing = BriefingPresentation(Path("data/b"), Display(hidden={"ex-1"}))
    routes = (
        "/api/briefing/overview",
        "/api/briefing/period?period=2026-10-23",
        "/api/briefing/period?period=archive",
        "/api/briefing/sources",
    )
    bodies = {}
    for path in routes:
        status, body = _get(briefing, path)
        assert status == 200
        bodies[path] = json.loads(body)
        # Só a visão geral cita o documento, como entrada redigida (igual à vista S51);
        # nenhuma rota o liga mais a fontes, achados ou reportes.
        expected = 1 if path.endswith("overview") else 0
        assert body.decode().count('"ex-1"') == expected, path
    overview = bodies["/api/briefing/overview"]
    hidden = next(d for d in overview["documents"] if d["example_id"] == "ex-1")
    assert hidden["chatgpt"] == {"sources": [], "findings": [], "periods": []}
    assert hidden["candidate_id"] is None and hidden["s51a_candidate"] is None
    sources = {s["source_id"]: s for s in bodies["/api/briefing/sources"]["sources"]}
    revoked, unprocessed = sources["s-doi"], sources["s-conflict"]
    # A referência externa pública continua exibível...
    assert (
        revoked["url"] == "https://JOURNAL.example/a1/#top" and revoked["title"] == "Source s-doi"
    )
    # ...mas nada a distingue de uma fonte sem documento ARIES (política S51, seção 7).
    linkage = ("e23", "identity_basis", "s51a_candidate", "aries_processed")
    assert set(revoked) == set(unprocessed)
    assert (
        [revoked[k] for k in linkage]
        == [unprocessed[k] for k in linkage]
        == [None, None, None, False]
    )
    assert all("e23_redacted" not in body for body in map(json.dumps, bodies.values()))
    assert sources["s-url"]["e23"] == "ex-2" and sources["s-url"]["aries_processed"] is True
    period = bodies["/api/briefing/period?period=2026-10-23"]
    assert period["period"]["findings"][0]["aries_documents"] == []
    assert period["period"]["stats"]["aries_processed"] == 0
    assert period["period"]["stats"]["not_processed"] == period["period"]["stats"]["sources"]
    # Contagens públicas recalculadas só com vínculos exibíveis (nada a deduzir por subtração).
    stats = overview["stats"]
    assert stats["sources"]["aries_processed"] == 1
    assert stats["report_coverage"]["processed"] == 1
    assert stats["report_coverage"]["not_processed"] == stats["sources_in_reports_not_processed"]
    assert stats["e23_in_weekly_reports"] == 1 and stats["e23_with_chatgpt_mentions"] == 1
    summary = next(p for p in overview["periods"] if p["period_id"] == "2026-10-23")
    assert summary["stats"]["aries_processed"] == 0
    shown = BriefingPresentation(Path("data/b"), Display()).sources()["sources"]
    assert next(s for s in shown if s["source_id"] == "s-doi")["e23"] == "ex-1"


def test_public_counts_equal_sealed_counts_when_everything_is_displayable(catalog):
    from demo.briefing.presentation import BriefingPresentation

    generate(catalog, views(), Path("data/b"))
    sealed = reopen(Path("data/b"))
    public = BriefingPresentation(Path("data/b"), Display()).overview()
    # E3-D: o piloto entra em campos próprios; os indicadores E23 seguem iguais aos selados.
    pilot_keys = {"pilot", "report_coverage_pilot"}
    assert {k: v for k, v in public["stats"].items() if k not in pilot_keys} == sealed[
        "overview"
    ]["stats"]
    assert public["stats"]["pilot"] is None
    assert [
        {k: v for k, v in p["stats"].items() if k != "pilot_processed"} for p in public["periods"]
    ] == [p["stats"] for p in sealed["overview"]["periods"]]
    assert all(p["stats"]["pilot_processed"] == 0 for p in public["periods"])
    archive = dict(public["archive"]["stats"])
    assert archive.pop("pilot_processed") == 0 and archive == sealed["archive"]["stats"]


def test_period_themes_keep_the_three_dimensions_apart_and_respect_rights(catalog):
    from demo.briefing.presentation import BriefingPresentation

    generate(catalog, views(), Path("data/b"))
    shown = BriefingPresentation(Path("data/b"), Display())
    period = next(p for p in shown.overview()["periods"] if p["period_id"] == "2026-10-23")
    assert period["themes"] == {
        "one_health_dimensions": {"animal": 1, "humana": 1},
        "findings_with_dimensions": 1,
        "aries_documents": 1,
        "a05_pertinence": {"C0": {"relevant": 1}, "C1-v2": {"relevant": 1}},
    }
    # Destaque editorial = tipos de achado do reporte, já em stats.
    assert period["stats"]["finding_types"] == {"REPORTED_FINDING": 1}
    assert shown.period("2026-10-23")["period"]["themes"] == period["themes"]
    hidden = BriefingPresentation(Path("data/b"), Display(hidden={"ex-1"}))
    themes = next(p for p in hidden.overview()["periods"] if p["period_id"] == "2026-10-23")[
        "themes"
    ]
    # Dimensões do ChatGPT continuam; documento oculto sai da contagem A05.
    assert themes["one_health_dimensions"] == {"animal": 1, "humana": 1}
    assert themes["aries_documents"] == 0
    assert themes["a05_pertinence"] == {"C0": {}, "C1-v2": {}}
