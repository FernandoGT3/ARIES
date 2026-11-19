"""E1: catálogo do acervo ChatGPT + E23 com pacote autoral sintético (sem rede, LLM ou dados reais)."""

import csv
import json
import sqlite3
import sys
from hashlib import sha256
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "extensions"))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "experimental"))

from briefing_catalog import __main__ as cli
from briefing_catalog.catalog import (
    Catalog,
    briefing_provenance,
    build,
    import_package,
    reopen,
    view,
)
from briefing_catalog.identity import normalize_doi, normalize_pmid, normalize_url
from briefing_catalog.package import load

from aries.contracts import ContractError

INVENTORY_COLUMNS = [
    "candidate_id", "origin", "stratum", "source", "title_source", "url", "pmid", "doi",
    "declared_first_date", "rights_status", "eligibility", "curation_status",
]  # fmt: skip


def briefing(bid, date, **over):
    record = {
        "briefing_id": bid, "title": f"Report {date}", "report_date": date,
        "coverage_start": None, "coverage_end": date, "generated_at": None,
        "generation_type": None, "recovery_status": "FULL_TEXT_RECOVERED",
        "recovery_date": "2026-11-19", "provenance_locator": f"conv:{bid}",
        "original_text": "Authored synthetic weekly text.", "text_representation": None,
        "original_bytes_available": True, "finding_ids": [], "source_ids": [],
        "limitations": [], "automation_execution": None,
        "full_primary_documents_included": False,
    }  # fmt: skip
    record.update(over)
    return record


def finding(fid, sources, briefings, **over):
    record = {
        "finding_id": fid, "title_original": fid, "title": f"Finding {fid}", "description": "d",
        "finding_type": "REPORTED_FINDING", "publication_date": "2026-10-01", "event_date": None,
        "event_period": None, "identified_by_chatgpt_at": "2026-10-02", "geography": None,
        "organisms": None, "antimicrobials_genes_mechanisms": None, "one_health_dimensions": None,
        "primary_source_ids": sources, "original_urls": [], "doi": None, "pmid": None,
        "evidence_presented": "e", "limitations_uncertainties": "l",
        "scientific_epidemiological_relevance": None, "monitoring_reason": "m",
        "briefing_ids": briefings, "reference_verification_status": {"status": "PENDING"},
        "provenance_type": "CHATGPT_SYNTHESIS", "recovered_at": "2026-11-19",
        "original_text": "Authored synthetic finding text.", "source_locator": "loc",
        "source_mention_ids": [], "metadata_original": {}, "aries_analysis_ids": [],
        "human_expert_annotation": False, "gold_standard": False,
        "e23_link": {"status": "NOT_CONFIRMED", "document_ids": []},
        "structured_extraction_note": "", "entity_extraction_basis": "",
    }  # fmt: skip
    record.update(over)
    return record


def source(sid, url, *, doi=None, pmid=None, findings=(), briefings=(), status=None):
    return {
        "source_id": sid, "identity_key": f"url:{url}", "provenance_type": "DOCUMENTO_PRIMARIO",
        "document_type": None, "title_original_recorded": f"Source {sid}",
        "title_variants_recorded": [], "canonical_url": url, "canonical_url_basis": "x",
        "urls_original": [url], "doi": doi, "pmid": pmid, "doi_values": [doi] if doi else [],
        "pmid_values": [pmid] if pmid else [], "publication_date_assertions": [],
        "verification_status": status or "NOT_REVERIFIED_IN_EXPORT",
        "verification_operations": [], "historical_assertions": [],
        "finding_ids": list(findings), "briefing_ids": list(briefings),
        "e23_link": {"status": "NOT_CONFIRMED"}, "aries_analysis_ids": [], "note": "",
    }  # fmt: skip


def e23_doc(example_id, candidate_id, url, *, doi=None, pmid=None, title="Doc"):
    aliases = [f"url:{url}"] + ([f"doi:{doi}"] if doi else []) + ([f"pmid:{pmid}"] if pmid else [])
    return {
        "example_id": example_id, "candidate_id": candidate_id, "category": "SCIENTIFIC_ARTICLE",
        "source_id": "pubmed", "title": title, "original_url": url,
        "published_at_raw": "2026-10-01", "document_id": f"doc-{example_id}",
        "document_version": "v1", "prepared_id": f"p-{example_id}",
        "prepared_sha256": "0" * 64, "aliases": aliases, "governance_status": "allowed_internal",
    }  # fmt: skip


E23 = [
    e23_doc("ex-1", "ART-1", "https://journal.example/a1", doi="10.1000/ABC.1", pmid="111"),
    e23_doc("ex-2", "NWS-1", "https://news.example/story-1"),
    e23_doc("ex-3", "ART-3", "https://journal.example/a3", doi="10.1000/xyz.3"),
]


def records():
    briefings = [
        briefing("b-auto", "2026-10-23", generation_type="AUTOMATED_BRIEFING",
                 generated_at="2026-10-23T11:36:25Z", automation_execution={"run": "r1"}),
        briefing("b-retro", "2026-10-30", generation_type="RETROSPECTIVE_BRIEFING",
                 generated_at="2026-11-14"),
        briefing("b-plain", "2026-10-02"),
        briefing("b-partial", "2026-09-25", recovery_status="PARTIAL_TEXT_RECOVERED"),
        briefing("b-none", "2026-09-09", recovery_status="MENTION_ONLY", original_text=None),
    ]  # fmt: skip
    sources = [
        # DOI em maiúsculas e via URL doi.org: liga por DOI e PMID ao ex-1.
        source("s-doi", "https://JOURNAL.example/a1/#top", doi="https://doi.org/10.1000/abc.1",
               pmid="111", findings=["f-1"], briefings=["b-auto"],
               status="METADATA_VERIFIED_PRIMARY"),
        # Só URL normalizada: liga ao ex-2.
        source("s-url", "https://news.example/story-1/", findings=["f-2"], briefings=["b-retro"]),
        # Mesma URL do ex-3, mas DOI diferente: conflito, sem vínculo.
        source("s-conflict", "https://journal.example/a3", doi="10.1000/other", findings=["f-2"]),
        # http em vez de https: não liga.
        source("s-http", "http://news.example/story-1", findings=["f-3"]),
        # Título igual ao do E23, identificadores diferentes: não liga.
        source("s-title", "https://elsewhere.example/doc", findings=["f-3"], status="ACCESS_FAILED"),
    ]  # fmt: skip
    findings = [
        finding("f-1", ["s-doi"], ["b-auto"], one_health_dimensions=["humana", "animal"]),
        finding("f-2", ["s-url", "s-conflict"], ["b-retro"], provenance_type="MANUAL_RESEARCH"),
        finding("f-3", ["s-http", "s-title"], [], finding_type="SEARCH_DISCOVERY",
                provenance_type="DOCUMENTO_PRIMARIO"),
    ]  # fmt: skip
    briefings[0].update(finding_ids=["f-1"], source_ids=["s-doi"])
    briefings[1].update(finding_ids=["f-2"], source_ids=["s-url"])
    inventory = [
        {"candidate_id": "ART-1", "stratum": "SCIENTIFIC_ARTICLE",
         "url": "https://journal.example/a1", "doi": "10.1000/abc.1", "pmid": "111"},
        {"candidate_id": "NWS-1", "stratum": "NEWS", "url": "https://news.example/story-1",
         "doi": "", "pmid": ""},
        {"candidate_id": "NWS-9", "stratum": "NEWS", "url": "https://news.example/other",
         "doi": "", "pmid": ""},
    ]  # fmt: skip
    return briefings, findings, sources, inventory


def write_package(root, briefings, findings, sources, inventory, *, counts=None, extra=None):
    root.mkdir(parents=True)
    (root / "support").mkdir()
    wrap = {"schema_version": "1.0.0", "export_date": "2026-11-19", "timezone": "x",
            "coverage": "x", "claim_validation": "x"}  # fmt: skip
    files = {
        "aries_chatgpt_briefings.json": {**wrap, "records": briefings},
        "aries_chatgpt_findings.json": {**wrap, "records": findings, "event_relations": [
            {"event_group_id": "g1", "finding_ids": ["f-1", "f-2"],
             "relation_type": "SAME_EVENT_CANDIDATE", "basis": "authored"}]},
        "aries_chatgpt_sources.json": {**wrap, "records": sources,
                                       "deduplication_rules": [], "deduplication_operations": []},
    }  # fmt: skip
    for name, value in files.items():
        (root / name).write_text(json.dumps(value), encoding="utf-8")
    with (root / "support/s51_inventory_79.csv").open("w", encoding="utf-8", newline="") as h:
        writer = csv.DictWriter(h, fieldnames=INVENTORY_COLUMNS)
        writer.writeheader()
        for row in inventory:
            writer.writerow({c: row.get(c, "") for c in INVENTORY_COLUMNS})
    recovery = {}
    for b in briefings:
        key = {
            "FULL_TEXT_RECOVERED": "briefings_full_text",
            "PARTIAL_TEXT_RECOVERED": "briefings_partial",
            "SUMMARY_ONLY": "briefings_summary_only",
            "MENTION_ONLY": "briefings_mention_only",
        }[b["recovery_status"]]
        recovery[key] = recovery.get(key, 0) + 1
    statuses, types = {}, {}
    for s in sources:
        statuses[s["verification_status"]] = statuses.get(s["verification_status"], 0) + 1
    for f in findings:
        types[f["finding_type"]] = types.get(f["finding_type"], 0) + 1
    declared = {
        "briefing_records": len(briefings), "findings_total": len(findings),
        "sources_distinct": len(sources),
        "sources_with_doi": sum(bool(s["doi"]) for s in sources),
        "sources_with_pmid": sum(bool(s["pmid"]) for s in sources),
        "sources_with_url": len(sources), "merged_source_mentions": 0,
        "findings_outside_briefings": sum(not f["briefing_ids"] for f in findings),
        "finding_types": types, "source_verification_status": statuses, **recovery,
    }  # fmt: skip
    declared.update(counts or {})
    payload = sorted(p for p in root.rglob("*") if p.is_file())
    manifest = {
        "counts": declared,
        "files": [
            {"path": p.relative_to(root).as_posix(), "size_bytes": p.stat().st_size,
             "sha256": sha256(p.read_bytes()).hexdigest()}
            for p in payload
        ],
    }  # fmt: skip
    (root / "aries_chatgpt_manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
    if extra:
        (root / extra).write_text("unexpected", encoding="utf-8")
    lines = [
        f"{sha256(p.read_bytes()).hexdigest()}  {p.relative_to(root).as_posix()}"
        for p in sorted(root.rglob("*"))
        if p.is_file() and p.name != "CHECKSUMS.sha256" and p.name != extra
    ]
    (root / "CHECKSUMS.sha256").write_text("\n".join(lines) + "\n", encoding="utf-8")
    return root


@pytest.fixture
def workspace(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    (tmp_path / "data").mkdir()

    def forbidden(*args, **kwargs):
        pytest.fail("catálogo tentou rede")

    monkeypatch.setattr("urllib.request.urlopen", forbidden)
    monkeypatch.setattr("socket.socket.connect", forbidden)
    return tmp_path


@pytest.fixture
def package(workspace):
    return write_package(workspace / "export", *records())


# -- identidade ------------------------------------------------------------------------------


def test_identifier_normalization_is_conservative():
    assert normalize_doi("https://doi.org/10.1000/ABC.1") == "10.1000/abc.1"
    assert normalize_doi("doi:10.1000/x") == "10.1000/x"
    assert normalize_doi("11.1000/x") is None
    assert normalize_pmid(" 123 ") == "123" and normalize_pmid("0123") is None
    assert normalize_pmid(True) is None
    assert normalize_url("HTTPS://Host.Example:443/a/b/?q=1#frag") == "https://host.example/a/b?q=1"
    assert normalize_url("http://host.example") == "http://host.example/"
    assert normalize_url("http://host.example/a") != normalize_url("https://host.example/a")
    assert normalize_url("https://user:pw@host.example/") is None
    assert normalize_url("ftp://host.example/") is None
    assert normalize_url("https://host.example/a b") is None


# -- auditoria do pacote -----------------------------------------------------------------------


def test_package_audit_reproduces_counts(package):
    loaded = load(package)
    assert loaded["audit"]["counts"]["findings_total"] == 3
    assert len(loaded["files"]) == 5
    assert any("DOCUMENTO_PRIMARIO" in note for note in loaded["audit"]["notes"])


@pytest.mark.parametrize(
    ("mutate", "code"),
    [
        ("tamper", "PACKAGE_HASH_MISMATCH"),
        ("extra", "PACKAGE_UNEXPECTED_OR_MISSING_FILE"),
        ("missing", "PACKAGE_UNEXPECTED_OR_MISSING_FILE"),
        ("counts", "PACKAGE_COUNTS_MISMATCH"),
        ("dangling", "PACKAGE_DANGLING_REFERENCE"),
        ("duplicate", "PACKAGE_DUPLICATE_ID"),
        ("gold", "PACKAGE_GOLD_CLAIM"),
    ],
)
def test_package_audit_fails_closed(workspace, mutate, code):
    briefings, findings, sources, inventory = records()
    kwargs = {}
    if mutate == "counts":
        kwargs["counts"] = {"findings_total": 99}
    if mutate == "extra":
        kwargs["extra"] = "notes.txt"
    if mutate == "dangling":
        findings[0]["primary_source_ids"].append("s-missing")
    if mutate == "duplicate":
        findings.append(dict(findings[0]))
    if mutate == "gold":
        findings[0]["gold_standard"] = True
    root = write_package(workspace / "export", briefings, findings, sources, inventory, **kwargs)
    if mutate == "tamper":
        path = root / "aries_chatgpt_findings.json"
        path.write_text(path.read_text().replace("Finding", "Changed"), encoding="utf-8")
    if mutate == "missing":
        (root / "support/s51_inventory_79.csv").unlink()
    with pytest.raises(ContractError, match=code):
        load(root)


# -- proveniência ------------------------------------------------------------------------------


def test_briefing_provenance_follows_recorded_evidence(package):
    built = build(load(package), E23)
    by_date = {
        e["report_date"]: (e["provenance_class"], e["completeness"], e["generated_at"])
        for e in built["entities"]
        if e["kind"] == "CHATGPT_BRIEFING"
    }
    assert by_date == {
        "2026-10-23": ("AUTOMATED_EXECUTION_CONFIRMED", "FULL", "2026-10-23T11:36:25Z"),
        "2026-10-30": ("RETROSPECTIVE_RECONSTRUCTION", "FULL", "2026-11-14"),
        "2026-10-02": ("REPORT_WITHOUT_EXECUTION_EVIDENCE", "FULL", None),
        "2026-09-25": ("REPORT_WITHOUT_EXECUTION_EVIDENCE", "PARTIAL", None),
        "2026-09-09": ("NO_TEXT_RECOVERED", "MENTION_ONLY", None),
    }
    with pytest.raises(ContractError, match="CATALOG_AUTOMATION_WITHOUT_EVIDENCE"):
        briefing_provenance(briefing("x", "2026-10-23", generation_type="AUTOMATED_BRIEFING"))
    assert all(
        e["scientific_status"] == "EXTERNAL_MATERIAL_NOT_EVIDENCE_NOT_GOLD"
        for e in built["entities"]
        if e["kind"] in {"CHATGPT_BRIEFING", "CHATGPT_FINDING"}
    )


# -- vínculos ----------------------------------------------------------------------------------


def test_links_use_exact_identifiers_and_record_conflicts(package):
    built = build(load(package), E23)
    same = {
        (link["from_id"], link["to_id"]): link["basis"]
        for link in built["links"]
        if link["relation"] == "SAME_DOCUMENT"
    }
    assert same[("external-source:s-doi", "e23:ex-1")] == "DOI_EXACT+PMID_EXACT+URL_EXACT"
    assert same[("external-source:s-url", "e23:ex-2")] == "URL_EXACT"
    linked = {pair[0] for pair in same if pair[1].startswith("e23:")}
    assert "external-source:s-http" not in linked
    assert "external-source:s-title" not in linked
    assert "external-source:s-conflict" not in linked
    assert {"from_id": "external-source:s-conflict", "scope": "E23", "bases": ["URL_EXACT"],
            "problems": ["DOI_DISAGREES"]} in built["conflicts"]  # fmt: skip
    selected = {
        (link["from_id"], link["to_id"])
        for link in built["links"]
        if link["relation"] == "SELECTED_AS_E23"
    }
    assert selected == {("s51a-candidate:ART-1", "e23:ex-1"), ("s51a-candidate:NWS-1", "e23:ex-2")}
    sources = {e["entity_id"]: e for e in built["entities"] if e["kind"] == "EXTERNAL_SOURCE"}
    assert sources["external-source:s-doi"]["verification_class"] == "VERIFIED"
    assert sources["external-source:s-title"]["verification_class"] == "FAILED"
    assert sources["external-source:s-url"]["verification_class"] == "PENDING"


def test_multiple_targets_never_link(package):
    clash = [*E23, e23_doc("ex-9", "ART-9", "https://other.example/x", doi="10.1000/abc.1")]
    built = build(load(package), clash)
    assert not any(
        link["from_id"] == "external-source:s-doi" and link["to_id"].startswith("e23:")
        for link in built["links"]
    )
    assert any(c["problems"] == ["MULTIPLE_TARGETS"] for c in built["conflicts"])


# -- importação, idempotência e reabertura ------------------------------------------------------


def test_import_is_idempotent_and_reopens(package):
    first = import_package(Path("data/catalog"), package, E23, package_sha256="z" * 64)
    assert first["status"] == "IMPORTED"
    assert first["new"]["entities_new"] == 5 + 3 + 5 + 3 + 3
    assert first["e23"] == {
        "sources_linked": 2, "documents_linked": 2, "documents_total": 3,
        "basis": {"DOI_EXACT+PMID_EXACT+URL_EXACT": 1, "URL_EXACT": 1},
    }  # fmt: skip
    second = import_package(Path("data/catalog"), package, E23, package_sha256="z" * 64)
    assert second["status"] == "ALREADY_IMPORTED" and second["new"] == {}
    assert reopen(Path("data/catalog")) == {
        "imports": 1,
        "entities": {"CHATGPT_BRIEFING": 5, "CHATGPT_FINDING": 3, "EXTERNAL_SOURCE": 5,
                     "E23_DOCUMENT": 3, "S51A_CANDIDATE": 3},
        "links": sum(first["links"].values()),
    }  # fmt: skip


def test_changed_package_adds_versions_without_overwriting(workspace):
    briefings, findings, sources, inventory = records()
    write_package(workspace / "v1", briefings, findings, sources, inventory)
    import_package(Path("data/catalog"), workspace / "v1", E23)
    findings[0]["title"] = "Finding f-1 corrected"
    write_package(workspace / "v2", briefings, findings, sources, inventory)
    second = import_package(Path("data/catalog"), workspace / "v2", E23)
    assert second["status"] == "IMPORTED"
    # O SHA-256 do arquivo de origem mudou: os três achados ganham nova versão; nada é sobrescrito.
    assert second["new"]["entities_new_version"] == 3
    assert second["new"]["entities_unchanged"] == 5 + 5 + 3 + 3
    db = sqlite3.connect("data/catalog/catalog.sqlite3")
    versions = db.execute(
        "SELECT COUNT(*) FROM entities WHERE entity_id='chatgpt-finding:f-1'"
    ).fetchone()[0]
    for statement in ("UPDATE entities SET kind='X'", "DELETE FROM links", "DELETE FROM imports"):
        with pytest.raises(sqlite3.DatabaseError, match="CATALOG_APPEND_ONLY"):
            db.execute(statement)
    db.close()
    assert versions == 2
    catalog = Catalog(Path("data/catalog/catalog.sqlite3"))
    assert catalog.entities()["chatgpt-finding:f-1"]["record"]["title"] == "Finding f-1 corrected"


def test_tampered_import_report_is_refused(package):
    result = import_package(Path("data/catalog"), package, E23)
    path = Path("data/catalog/imports") / f"{result['import_id']}.json"
    value = json.loads(path.read_text())
    value["value"]["e23"]["documents_linked"] = 99
    path.chmod(0o600)
    path.write_text(json.dumps(value))
    with pytest.raises(ContractError):
        reopen(Path("data/catalog"))


def test_view_and_cli_show_no_full_text(package, monkeypatch, capsys):
    monkeypatch.setattr(cli, "e23_documents", lambda path: E23)
    assert cli.main(["import", "--export", str(package), "--state", "data/c", "--e23", "x"]) == 0
    capsys.readouterr()
    assert cli.main(["show", "--state", "data/c", "--id", "chatgpt-briefing:b-auto"]) == 0
    shown = capsys.readouterr().out
    assert "Authored synthetic weekly text" not in shown
    assert cli.main(["e23", "--state", "data/c"]) == 0
    table = json.loads(capsys.readouterr().out)
    row = next(r for r in table if r["e23"] == "e23:ex-1")
    assert row["chatgpt_findings"] == 1 and row["chatgpt_briefings"] == ["2026-10-23"]
    item = view(Catalog(Path("data/c/catalog.sqlite3")), "e23:ex-1")
    assert {link["origin"]["entity_id"] for link in item["incoming"]} == {
        "external-source:s-doi",
        "s51a-candidate:ART-1",
    }
    assert cli.main(["show", "--state", "data/c", "--id", "missing"]) == 1


def test_report_coverage_rule_counts_only_e23_links_as_processed():
    from briefing_catalog.metrics import report_coverage

    entities = {
        "chatgpt-briefing:b": {"report_date": "2026-10-23"},
        "chatgpt-finding:f": {},
        "chatgpt-finding:out": {},
    }
    links = [
        {"from_id": "chatgpt-briefing:b", "to_id": "chatgpt-finding:f", "relation": "CONTAINS"},
        # Citada pelo reporte e ligada ao E23: processada.
        {"from_id": "chatgpt-briefing:b", "to_id": "external-source:a", "relation": "CITES"},
        {"from_id": "external-source:a", "to_id": "e23:x", "relation": "SAME_DOCUMENT"},
        # Citada só por achado do reporte e ligada só a candidato S51-A: não processada.
        {"from_id": "chatgpt-finding:f", "to_id": "external-source:b", "relation": "CITES"},
        {"from_id": "external-source:b", "to_id": "s51a-candidate:c", "relation": "SAME_DOCUMENT"},
        # Citada por achado fora de reporte: fora do denominador.
        {"from_id": "chatgpt-finding:out", "to_id": "external-source:c", "relation": "CITES"},
    ]
    coverage = report_coverage(entities, links)
    assert {k: v for k, v in coverage.items() if k != "rule"} == {
        "cited_in_reports": 2,
        "processed": 1,
        "not_processed": 1,
        "not_processed_linked_to_s51a_candidate": 1,
    }
