"""E3-D: população PILOT_DOCUMENT, direitos de exibição na leitura e integração ao Briefing.

Só fixtures autorais: uma execução REPLAY sintética do piloto E3-B, um catálogo E1 sintético e
um Briefing gerado sobre ele. Rede bloqueada; nenhum documento real é usado.
"""

import json
import sqlite3
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "extensions"))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "experimental"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from briefing_catalog import pilot, pilot_rights
from briefing_catalog.__main__ import main as catalog_cli
from briefing_catalog.catalog import import_package
from demo.briefing.pilot import PilotView
from demo.briefing.presentation import BriefingPresentation
from demo.briefing.record import generate
from e3_pilot.pilot import reopen as pilot_reopen
from e3_pilot.pilot import run
from s39_p.storage import save, unseal
from test_briefing import Display, _get, views
from test_briefing_catalog import E23, records, source, write_package
from test_e3_pilot import ABSTRACT, Replay, article, profile, target

from aries.contracts import ContractError

PHRASE_NOT_FOUND = Path(__file__).parent / "fixtures/e3_pilot/esearch-phrase-not-found.xml"
NOW = datetime(2026, 11, 23, 12, 0, tzinfo=timezone.utc)
LABEL = "Processado no piloto E3-B — pipeline determinístico, sem validação científica independente"


def pilot_sources(extra=()):
    """Catálogo sintético: fontes citadas no reporte de 30/10 ligadas por DOI/PMID."""
    briefings, findings, sources, inventory = records()
    added = [
        source("s-pa", "https://pilot.example/a", doi="10.0000/E3D.A", pmid="920000001",
               findings=["f-2"]),
        source("s-pb", "https://pilot.example/b", pmid="920000002", findings=["f-2"]),
        *extra,
    ]  # fmt: skip
    sources = [*sources, *added]
    for f in findings:
        if f["finding_id"] == "f-2":
            f["primary_source_ids"] = [*f["primary_source_ids"], *(s["source_id"] for s in added)]
    return briefings, findings, sources, inventory


@pytest.fixture
def world(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    (tmp_path / "data").mkdir()

    def forbidden(*args, **kwargs):
        pytest.fail("E3-D tentou acessar a rede")

    monkeypatch.setattr("urllib.request.urlopen", forbidden)
    monkeypatch.setattr("aries.collection.pubmed_http.urllib_transport", forbidden)
    write_package(tmp_path / "export", *pilot_sources())
    import_package(Path("data/catalog"), tmp_path / "export", E23)
    generate(Path("data/catalog"), views(), Path("data/b"))
    save(
        Path("data/exclusions.json"),
        {"schema": "e3-pilot-exclusions-v1", "catalog_import_id": "t", "e23": {}, "s51a": {}},
    )
    replay = (
        Replay()
        .record("T1", "920000001[uid]", "920000001",
                article("920000001", "10.0000/e3d.a", title="Pilot A record"))
        .record("T2", "920000002[uid]", "920000002", article("920000002", title="Pilot B record"))
        .add("T3", "esearch", _search("10.0000/e3d.missing[doi]"), PHRASE_NOT_FOUND.read_bytes())
        .record("R1", "920000003[uid]", "920000003",
                article("920000003", "10.0000/e3d.r", title="Pilot R record"))
        .write()
    )  # fmt: skip
    value = profile(
        target("T1", pmid="920000001", doi="10.0000/e3d.a"),
        target("T2", pmid="920000002"),
        target("T3", doi="10.0000/e3d.missing"),
        target("R1", pmid="920000003", role="RESERVE"),
        target("R2", pmid="920000004", role="RESERVE"),
    )
    run(value, Path("data/exclusions.json"), Path("data/state"), Path("data/run"), replay=replay)
    return tmp_path


def _search(term):
    return {"term": term, "retstart": "0", "retmax": "1", "sort": "pub_date"}


def built(name="data/pop", catalog="data/catalog"):
    value = pilot.build(Path("data/run"), Path("data/state"), Path(catalog))
    return pilot.save_population(value, Path(name))


def rights_file(opened, path="data/rights.json", **change):
    policy = pilot_rights.initial(opened["value"], opened["population_sha256"], NOW)
    for d in policy["decisions"]:
        d.update(change)
    Path(path).write_text(json.dumps(policy))
    return Path(path)


def append(path, pilot_id, **change):
    policy = json.loads(Path(path).read_text())
    last = next(d for d in reversed(policy["decisions"]) if d["pilot_id"] == pilot_id)
    entry = {**last, "decision_id": f"{pilot_id}:display:{len(policy['decisions']) + 1}",
             "recorded_at": (NOW + timedelta(minutes=1)).isoformat(), **change}  # fmt: skip
    policy["decisions"].append(entry)
    Path(path).write_text(json.dumps(policy))


def view(rights=Path("data/rights.json"), now=NOW):
    return PilotView(Path("data/pop"), rights, clock=lambda: now)


def presentation(pilot_view):
    return BriefingPresentation(Path("data/b"), Display(), pilot_view)


# -- E3-D1: população ---------------------------------------------------------------------


def test_population_holds_only_admitted_documents_with_exact_links(world):
    opened = built()
    value = opened["value"]
    ids = [d["pilot_id"] for d in value["documents"]]
    assert ids == ["e3-test:T1", "e3-test:T2", "e3-test:R1"]
    by_id = {d["pilot_id"]: d for d in value["documents"]}
    assert by_id["e3-test:T1"]["source"] == "external-source:s-pa"
    assert by_id["e3-test:T1"]["identity_basis"] == ["DOI_EXACT", "PMID_EXACT"]
    assert by_id["e3-test:T2"]["source"] == "external-source:s-pb"
    assert by_id["e3-test:T2"]["identity_basis"] == ["PMID_EXACT"]
    assert by_id["e3-test:R1"]["source"] is None  # nenhuma fonte com o mesmo DOI/PMID
    assert by_id["e3-test:R1"]["substitutes"] == {"target_id": "T3", "reason": "ACQUISITION_FAILED"}
    for d in value["documents"]:
        assert (d["kind"], d["origin"]) == ("PILOT_DOCUMENT", "E3B_PILOT_RUN")
        assert d["scientific_status"] == "PILOT_DETERMINISTIC_NOT_VALIDATED"
        assert d["human_review"] == "NOT_PERFORMED" and d["label"] == LABEL
        assert d["analysis"]["condition"] == "E3B_DETERMINISTIC_S42M"
        assert ABSTRACT[:40] not in json.dumps(d)  # referências, não cópia do resumo
    assert value["conflicts"] == []
    # T3 e R2 só no diagnóstico, sem identificador bibliográfico.
    diagnostics = {x["target_id"]: x for x in value["diagnostics"]}
    assert set(diagnostics) == {"T3", "R2"}
    assert diagnostics["T3"]["decision"] == "ACQUISITION_FAILED"
    assert diagnostics["T3"]["observation"] == "ESEARCH_ZERO_RESULTS_WITH_PHRASE_NOT_FOUND"
    assert diagnostics["R2"]["observation"] == "RESERVE_NOT_NEEDED"
    assert "10.0000" not in json.dumps(value["diagnostics"])
    assert pilot.reopen(Path("data/pop"))["population_sha256"] == opened["population_sha256"]


def test_phrase_not_found_keeps_the_current_pilot_classification(world):
    # Caracterização do E3-C2/T3: o leitor histórico registra erro da fonte, não "não
    # encontrado". O registro selado não é reinterpretado; a correção fica para o piloto v2.
    results = unseal(Path("data/run/results.json"))
    t3 = next(t for t in results["targets"] if t["target_id"] == "T3")
    assert (t3["decision"], t3["reason"], len(t3["responses"])) == (
        "ACQUISITION_FAILED",
        "SOURCE_ERROR",
        1,
    )


@pytest.mark.parametrize(
    ("extra", "conflict"),
    [
        # DOI leva a uma fonte e PMID a outra: nenhum vínculo automático.
        (
            [source("s-doi-only", "https://x.example/1", doi="10.0000/e3d.a", findings=["f-2"])],
            "MULTIPLE_TARGETS",
        ),
        # Mesmo PMID, DOI diferente na fonte: divergência registrada.
        (
            [
                source(
                    "s-other-doi",
                    "https://x.example/2",
                    doi="10.0000/other",
                    pmid="920000003",
                    findings=["f-2"],
                )
            ],
            "DOI_DISAGREES",
        ),
    ],  # fmt: skip
)
def test_identity_conflicts_are_recorded_not_linked(world, extra, conflict):
    write_package(world / "export2", *pilot_sources(extra))
    import_package(Path("data/catalog2"), world / "export2", E23)
    value = pilot.build(Path("data/run"), Path("data/state"), Path("data/catalog2"))
    assert any(conflict in c["conflicts"] for c in value["conflicts"])
    linked = {d["pilot_id"]: d["source"] for d in value["documents"]}
    if conflict == "MULTIPLE_TARGETS":
        assert linked["e3-test:T1"] is None
    else:
        assert linked["e3-test:R1"] is None


def test_url_and_title_never_link(world):
    extra = [source("s-pubmed-url", "https://pubmed.ncbi.nlm.nih.gov/920000003/", findings=["f-2"])]
    write_package(world / "export3", *pilot_sources(extra))
    import_package(Path("data/catalog3"), world / "export3", E23)
    value = pilot.build(Path("data/run"), Path("data/state"), Path("data/catalog3"))
    assert {d["pilot_id"]: d["source"] for d in value["documents"]}["e3-test:R1"] is None


def test_tampered_population_or_changed_run_is_refused(world):
    built()
    path = Path("data/pop/population.json")
    envelope = json.loads(path.read_text())
    envelope["value"]["documents"][0]["source"] = "external-source:s-pb"
    path.chmod(0o600)
    path.write_text(json.dumps(envelope))
    with pytest.raises(ContractError):
        pilot.reopen(Path("data/pop"))
    assert view().overview()["available"] is False


def test_original_run_stays_reopenable_and_unchanged(world):
    before = {p: p.read_bytes() for p in Path("data/run").rglob("*") if p.is_file()}
    status = pilot_reopen(Path("data/run"), Path("data/state"))["status"]
    built()
    rights_file(pilot.reopen(Path("data/pop")))
    presentation(view()).overview()
    after = {p: p.read_bytes() for p in Path("data/run").rglob("*") if p.is_file()}
    assert before == after
    assert pilot_reopen(Path("data/run"), Path("data/state"))["status"] == status


# -- E3-D2: direitos na leitura -----------------------------------------------------------


def test_displayable_documents_and_detail(world):
    rights_file(built())
    overview = view().overview()
    assert overview["available"] is True and overview["label"] == LABEL
    assert overview["counts"] == {
        "admitted": 3,
        "displayable": 3,
        "not_displayable": 0,
        "linked_sources": 2,
        "condition": "E3B_DETERMINISTIC_S42M",
    }
    assert overview["validity"]["human_review"] == "NOT_PERFORMED"
    detail = view().document("e3-test:T1")
    assert detail["document"]["title"] == "Pilot A record"
    assert detail["a05"]["label"] in {"relevant", "irrelevant"}
    assert detail["a08"]["structurally_valid"] is True
    assert all(s["literal"] for s in detail["a08"]["sentences"])
    assert all(m["snippet"] for m in detail["a06"]["mentions"])
    assert detail["s34"]["review_performed"] is False and detail["s34"]["alert_authorized"] is False
    assert detail["integrity"]["condition"] == "E3B_DETERMINISTIC_S42M"


@pytest.mark.parametrize(
    ("change", "state"),
    [
        ({"status": "REVOKED"}, "REVOKED"),
        ({"valid_until": (NOW - timedelta(seconds=1)).isoformat()}, "EXPIRED"),
        ({"valid_from": (NOW + timedelta(days=1)).isoformat()}, "NOT_YET_VALID"),
        ({"content_sha256": "0" * 64}, "IDENTITY_MISMATCH"),
        ({"scope": ["title", "abstract", "metadata", "full_text"]}, "SCOPE_INVALID"),
        ({"purpose": "REDISTRIBUTE"}, "SCOPE_INVALID"),
        ({"basis": "OTHER_DECISION"}, "BASIS_MISMATCH"),
    ],
)
def test_rights_after_generation_hide_the_document(world, change, state):
    opened = built()
    path = rights_file(opened)
    append(path, "e3-test:T1", **change)
    snap = view(now=NOW + timedelta(minutes=2)).snapshot()
    assert snap.states["e3-test:T1"] == state
    assert snap.states["e3-test:T2"] == "DISPLAYABLE"
    assert view(now=NOW + timedelta(minutes=2)).document("e3-test:T1") is None


@pytest.mark.parametrize("problem", ["missing", "invalid", "other_population", "reordered"])
def test_without_a_current_verifiable_policy_nothing_is_displayable(world, problem):
    opened = built()
    path = rights_file(opened)
    if problem == "missing":
        path.unlink()
    elif problem == "invalid":
        path.write_text("{")
    elif problem == "other_population":
        policy = json.loads(path.read_text())
        policy["population_sha256"] = "f" * 64
        path.write_text(json.dumps(policy))
    else:
        append(path, "e3-test:T1", recorded_at=(NOW - timedelta(days=1)).isoformat())
    overview = view().overview()
    assert overview["counts"]["displayable"] == 0 and overview["documents"] == []
    assert view().document("e3-test:T1") is None


def test_historical_profile_alone_never_displays(world):
    built()
    overview = view(rights=None).overview()
    assert overview["unavailable_reason"] == "NO_RIGHTS_POLICY"
    assert overview["documents"] == [] and overview["counts"]["displayable"] == 0


@pytest.mark.parametrize("mode", ["missing", "tampered"])
def test_missing_or_tampered_arie_document_is_not_displayable(world, mode):
    rights_file(built())
    db = sqlite3.connect("data/state/documents.sqlite3")
    if mode == "missing":
        db.execute("PRAGMA foreign_keys=OFF")
        db.execute("DELETE FROM document_collections")
        db.execute("DELETE FROM document_versions WHERE revision = 1")
    else:
        payload = json.loads(db.execute("SELECT payload FROM document_versions").fetchone()[0])
        payload["original_text"] = "tampered"
        db.execute(
            "UPDATE document_versions SET payload = ? WHERE revision = 1", (json.dumps(payload),)
        )
    db.commit()
    db.close()
    overview = view().overview()
    # A reabertura da execução falha, ou o documento sai: nada adulterado é exibido.
    assert overview["counts"]["displayable"] < 3
    assert all(d["title"] != "tampered" for d in overview["documents"])


def test_reopen_failure_closes_the_pilot_without_breaking_the_briefing(world):
    rights_file(built())
    (Path("data/run/receipt.json")).chmod(0o600)
    Path("data/run/receipt.json").write_text("{}")
    briefing = presentation(view())
    assert briefing.pilot_overview()["pilot"]["available"] is False
    assert briefing.overview()["stats"]["pilot"]["displayable"] == 0
    assert all(s["pilot_document"] is None for s in briefing.sources()["sources"])


# -- Briefing: vínculos, contagens e rotas sem vazamento ----------------------------------


def test_briefing_marks_only_displayable_pilot_links(world):
    path = rights_file(built())
    briefing = presentation(view())
    sources = {s["source_id"]: s for s in briefing.sources()["sources"]}
    assert sources["s-pa"]["pilot_document"] == "e3-test:T1"
    assert sources["s-pb"]["pilot_document"] == "e3-test:T2"
    # E23 e piloto em campos separados: o significado histórico não muda.
    assert sources["s-pa"]["aries_processed"] is False and sources["s-pa"]["e23"] is None
    overview = briefing.overview()
    assert overview["stats"]["pilot"]["displayable"] == 3
    assert overview["stats"]["report_coverage_pilot"]["with_pilot_document"] == 2
    without = BriefingPresentation(Path("data/b"), Display()).overview()["stats"]
    for key in ("report_coverage", "sources", "e23_documents", "sources_in_reports_not_processed"):
        assert overview["stats"][key] == without[key]  # E23 inalterado pelo piloto
    period = briefing.period("2026-10-30")["period"]
    f2 = next(f for f in period["findings"] if f["finding_id"] == "f-2")
    assert f2["pilot_documents"] == ["e3-test:T1", "e3-test:T2"]
    assert period["stats"]["pilot_processed"] == 2

    append(path, "e3-test:T1", status="REVOKED")
    later = presentation(view(now=NOW + timedelta(minutes=2)))
    sources = {s["source_id"]: s for s in later.sources()["sources"]}
    assert sources["s-pa"]["pilot_document"] is None
    assert sources["s-pa"]["pilot_identity_basis"] is None
    period = later.period("2026-10-30")["period"]
    assert next(f for f in period["findings"] if f["finding_id"] == "f-2")["pilot_documents"] == [
        "e3-test:T2"
    ]
    assert period["stats"]["pilot_processed"] == 1
    stats = later.overview()["stats"]
    assert stats["pilot"]["linked_sources"] == 1
    assert stats["report_coverage_pilot"]["with_pilot_document"] == 1


def test_routes_never_leak_a_hidden_pilot_document(world):
    path = rights_file(built())
    append(path, "e3-test:T1", status="REVOKED")
    briefing = presentation(view(now=NOW + timedelta(minutes=2)))
    bodies = []
    for route in (
        "/api/briefing/overview",
        "/api/briefing/sources",
        "/api/briefing/period?period=2026-10-30",
        "/api/briefing/pilot",
    ):
        status, body = _get(briefing, route)
        assert status == 200
        bodies.append(body.decode())
    status, body = _get(briefing, "/api/briefing/pilot/document?pilot_id=e3-test:T1")
    assert status == 404
    for text in bodies:
        # Nem id técnico, nem título, nem DOI observado do documento oculto.
        assert "e3-test:T1" not in text and "Pilot A record" not in text
        assert "10.0000/e3d.a" not in text
    # A fonte pública continua como referência, sem indicar processamento.
    s_pa = next(s for s in json.loads(bodies[1])["sources"] if s["source_id"] == "s-pa")
    assert s_pa["pilot_document"] is None and s_pa["title"] == "Source s-pa"
    pilot_body = json.loads(bodies[-1])["pilot"]
    assert [d["pilot_id"] for d in pilot_body["documents"]] == ["e3-test:T2", "e3-test:R1"]
    assert pilot_body["counts"]["not_displayable"] == 1
    assert _get(briefing, "/api/briefing/pilot/document?pilot_id=e3-test:T2")[0] == 200
    assert _get(briefing, "/api/briefing/pilot/document?pilot_id=../x")[0] == 400
    assert _get(briefing, "/api/briefing/pilot?x=1")[0] == 400
    assert _get(briefing, "/api/briefing/pilot/document?pilot_id=e3-test:T9")[0] == 404


def test_without_pilot_configuration_the_briefing_is_unchanged(world):
    briefing = BriefingPresentation(Path("data/b"), Display())
    assert briefing.pilot_overview()["pilot"] is None
    assert briefing.pilot_document("e3-test:T1") is None
    assert briefing.overview()["stats"]["pilot"] is None
    assert all(s["pilot_document"] is None for s in briefing.sources()["sources"])


def test_cli_builds_reopens_and_initializes_rights_once(world, capsys):
    args = ["--run", "data/run", "--run-state", "data/state", "--catalog", "data/catalog"]
    assert catalog_cli(["pilot-build", *args, "--output", "data/pop"]) == 0
    printed = json.loads(capsys.readouterr().out)
    assert [d["pilot_id"] for d in printed["documents"]] == [
        "e3-test:T1",
        "e3-test:T2",
        "e3-test:R1",
    ]
    assert "Authored AMR record" not in json.dumps(printed)
    assert catalog_cli(["pilot-reopen", "--output", "data/pop"]) == 0
    capsys.readouterr()
    assert (
        catalog_cli(["pilot-rights-init", "--population", "data/pop", "--output", "data/r.json"])
        == 0
    )
    assert json.loads(capsys.readouterr().out)["decisions"] == 3
    # Nunca sobrescreve uma política existente.
    assert (
        catalog_cli(["pilot-rights-init", "--population", "data/pop", "--output", "data/r.json"])
        == 1
    )
