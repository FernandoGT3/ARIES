"""S18 SYNTHETIC / ENGINEERING ONLY; nunca seleciona dados reais."""

import copy
import json
import re
from dataclasses import asdict, replace
from xml.etree import ElementTree as ET

import pytest
from test_annotation import NOW
from test_historical_acquisition import FakeSource, acquire_test, fetch, permission
from test_reaudit import pmc_xml, raw
from test_scientific_calibration import PLAN, pool_data

from aries.annotation.audited import AuditedSamplerInput, audited_report, validate_audited_input
from aries.annotation.contracts import CandidateManifest
from aries.annotation.publication import PublicationGate
from aries.annotation.replacement import replace_candidates
from aries.annotation.selection import candidate_from_snapshot, selection_metadata
from aries.classification.contracts import PreparedReference
from aries.classification.corpus import read_json
from aries.collection.http_common import HttpResponse
from aries.collection.pubmed_http import PubMedConfig, PubMedHttpClient
from aries.contracts import ContractError
from aries.expansion import main, make_plan
from aries.expansion_plan import expanded_origins
from aries.historical_pool import govern
from aries.preprocessing import Preprocessor
from aries.reaudit.artifacts import AuditStore
from aries.reaudit.ecdc import TERMS, article_evidence
from aries.reaudit.policy import resolve_rights, validate_resolution
from aries.reaudit.pubmed import audit_pubmed
from aries.reaudit.rights import efetch_evidence
from aries.reaudit.temporal import membership_query, temporal_audit

CONFIG = {
    "strategy_version": "historical-expansion-v1",
    "records_per_cell": 10,
    "request_budget": 60,
}


def evidence(document=None, license_url="https://creativecommons.org/licenses/by/4.0/"):
    document = document or raw()
    article = ET.fromstring(pmc_xml(license_url)).find(".//article-meta")
    return {
        **efetch_evidence(article, "PMC123", document),
        "response_sha256": "a" * 64,
        "checked_at": NOW.isoformat(),
    }


@pytest.mark.parametrize(
    "license_url,grant,redistribution",
    [
        ("https://creativecommons.org/licenses/by/4.0/", True, True),
        ("https://creativecommons.org/licenses/by-nc/3.0/", True, None),
        ("https://creativecommons.org/licenses/by-nd/4.0/", False, None),
        ("https://example.org/unknown", False, None),
    ],
)
def test_source_policy_exact_license_four_dimensions(license_url, grant, redistribution):
    decision, rights = resolve_rights(raw(), evidence(license_url=license_url))
    assert (rights.internal_storage is True) is grant
    assert (rights.internal_display is True) is grant
    assert (rights.annotation_display is True) is grant
    assert rights.redistribution is redistribution
    validate_resolution(raw(), decision, rights)
    projected = govern(raw(), rights)
    assert (projected.original_text is not None) is grant
    validate_resolution(projected, decision, rights)


@pytest.mark.parametrize(
    "change",
    [
        {"artifact_match": False},
        {"status": "NO_PMC_LINK"},
        {"license_id": None},
        {"response_sha256": None},
        {"pmcid": None},
        {"rights_source": "public URL"},
    ],
)
def test_unknown_pmcid_and_incompatible_artifacts_never_grant(change):
    _, rights = resolve_rights(raw(), {**evidence(), **change})
    assert rights.internal_storage is None
    assert govern(raw(), rights).original_text is None


@pytest.mark.parametrize(
    "field,value",
    [
        ("internal_storage", False),
        ("internal_display", None),
        ("annotation_display", False),
        ("redistribution", False),
    ],
)
def test_item_override_precedes_source_and_keeps_dimensions(field, value):
    override = permission(raw(), **{field: value})
    decision, rights = resolve_rights(raw(), evidence(), override=override)
    assert getattr(rights, field) is value
    assert decision["item_override"] == override.to_mapping()
    validate_resolution(govern(raw(), rights), decision, rights)
    assert rights.redistribution is False
    with pytest.raises(ContractError, match="outro artefato"):
        resolve_rights(raw(), evidence(), override=replace(override, observed_sha256="b" * 64))


def ecdc_page(notice="", owner="European Centre for Disease Prevention and Control"):
    url = "https://www.ecdc.europa.eu/en/news-events/synthetic-only"
    html = f'''<link rel="canonical" href="{url}"><meta property="og:url" content="{url}">
<meta property="og:type" content="News"><meta property="og:site_name" content="{owner}">
<meta property="og:title" content="SYNTHETIC"><meta name="abstract" content="SYNTHETIC ONLY">
<meta property="article:published_time" content="2026-08-31">{notice}
<article class="ct-news full"><img src="third-party.png">EXCLUDED BODY</article><a href="{TERMS}">Terms</a>'''
    return article_evidence(html.encode(), url, None, "a" * 64)


@pytest.mark.parametrize(
    "notice,owner,grant",
    [
        ("", "European Centre for Disease Prevention and Control", True),
        (
            '<meta name="copyright" content="Third party">',
            "European Centre for Disease Prevention and Control",
            False,
        ),
        (
            '<meta name="rights" content="unknown">',
            "European Centre for Disease Prevention and Control",
            False,
        ),
        ("", "Third party", False),
        ("", "", False),
    ],
)
def test_ecdc_owned_summary_and_item_exceptions(notice, owner, grant):
    document, _, item = ecdc_page(notice, owner)
    decision, rights = resolve_rights(document, item)
    assert decision["grant"] is grant
    assert "EXCLUDED BODY" not in (govern(document, rights).original_text or "")
    assert "third-party.png" not in str(decision)


def synthetic_view(extra=False):
    from test_scientific_calibration import rights

    candidates, documents, raws = [], {}, {}
    gates = {}
    original_candidates, old_documents, old_raws = pool_data()
    if extra:
        original_candidates.append(original_candidates[0])
    for index, candidate in enumerate(original_candidates):
        ref = candidate.prepared
        document = old_raws[(ref.source_document_id, ref.source_document_version)]
        document = replace(
            document,
            external_id=str(100000 + index),
            document_id=f"s18-{index}",
            original_text=f"SYNTHETIC ENGINEERING ONLY {index}",
            published_at_raw="2026 08",
        )
        prepared = Preprocessor().prepare(document, created_at=NOW)
        item = candidate_from_snapshot(
            document,
            prepared,
            rights(PreparedReference.of(prepared)),
            sampling_stratum=selection_metadata(candidate)["sampling_stratum"],
            selection_reason="SYNTHETIC ONLY",
            attribution="SYNTHETIC ONLY",
        )
        if document.source_id == "pubmed":
            ids = [document.external_id]
            temporal = temporal_audit(
                document.published_at_raw,
                {
                    "fields": [],
                    "identifiers": [],
                    "pmid_version": "1",
                    "local_publication": document.published_at_raw,
                },
                matched=True,
            )
            temporal["receipt_id"] = "receipt-0000"
            receipt = {
                "receipt_id": "receipt-0000",
                "status": "succeeded",
                "ids": ids,
                "matched_ids": ids,
                "warnings": [],
                "query": membership_query(tuple(ids)),
                "query_translation": "2025/01/01:2026/08/31[dp]",
            }
        else:
            temporal = {
                "policy_version": "publication-evidence-v1",
                "semantics": "ecdc-rss-pubDate",
                "verification_error": "SYNTHETIC_FAILURE",
                "status": "CONSISTENT_IN_WINDOW",
                "temporal_eligible": True,
            }
            receipt = {}
        row = {
            "raw": {**asdict(document), "collected_at": document.collected_at.isoformat()},
            "prepared": prepared.to_mapping(),
            "temporal": temporal,
            "item_sha256": "a" * 64,
        }
        gate = PublicationGate.from_audit(row, receipt)
        candidates.append(item)
        documents[prepared.prepared_id] = prepared
        raws[(document.document_id, document.document_version)] = document
        gates[prepared.prepared_id] = gate
    return AuditedSamplerInput(tuple(candidates), documents, raws, gates, ("a" * 64,), "b" * 64, ())


def test_ready_diagnostic_does_not_select_or_classify(monkeypatch):
    def forbidden(*args, **kwargs):
        raise AssertionError("selection or classifier called")

    monkeypatch.setattr("aries.annotation.audited.select_calibration", forbidden)
    monkeypatch.setattr("aries.classification.baseline.RuleBaselineClassifier.classify", forbidden)
    view = synthetic_view()
    result = view.diagnose(PLAN)
    assert result["ready_to_select"] is True and result["capacity_under_sampler"] == 60
    assert result["selected_count"] == 0 and result["calibration_sample"] == "NOT_CREATED"
    assert not result["quota_deficits"]
    assert (
        replace(view, candidates=tuple(reversed(view.candidates))).diagnose(PLAN)["quota_deficits"]
        == {}
    )


def test_total_over_sixty_does_not_fill_missing_cell_or_group():
    view = synthetic_view(extra=True)
    candidate = view.candidates[-2]
    changed = replace(
        candidate,
        selection_metadata=json.dumps(
            {**selection_metadata(candidate), "sampling_stratum": "random_source"}
        ),
    )
    shifted = replace(view, candidates=(*view.candidates[:-2], changed, view.candidates[-1]))
    report = shifted.diagnose(PLAN)
    assert report["eligible_count"] == 61 and not report["ready_to_select"]
    assert report["quota_deficits"] == {"ecdc_news/boundary": 1}
    grouped = replace(
        view, candidates=tuple(replace(c, group_id="all-known-related") for c in view.candidates)
    )
    assert grouped.diagnose(PLAN)["capacity_under_sampler"] == 1
    assert grouped.diagnose(PLAN)["known_groups"] == 1


def test_audited_v3_roundtrip_replay_replacement_and_legacy_formats():
    view = synthetic_view(extra=True)
    manifest, _ = view.select(PLAN, created_at=NOW, provenance="synthetic")
    assert manifest.schema_version == "corpus-manifest-v3"
    assert CandidateManifest.from_mapping(json.loads(json.dumps(manifest.to_mapping()))) == manifest
    reversed_view = replace(view, candidates=tuple(reversed(view.candidates)))
    # IDs e ordem do sampler independem da ordem de entrada.
    assert (
        reversed_view.select(PLAN, created_at=NOW, provenance="synthetic")[0].examples
        == manifest.examples
    )
    first = next(
        c
        for c in manifest.examples
        if c.source_id == "pubmed" and selection_metadata(c)["sampling_stratum"] == "amr_enriched"
    )
    replaced, receipt = replace_candidates(
        manifest,
        view.candidates,
        view.documents,
        view.raws,
        PLAN,
        exclusions={first.example_id: "CORRUPT_ARTIFACT"},
        annotations=(),
        created_at=NOW,
        corpus_version="synthetic-v2",
        publication_gates=view.publication_gates,
        eligibility_view_sha256=view.view_sha256,
    )
    assert replaced is not None and replaced.schema_version == "corpus-manifest-v3"
    assert replaced.eligibility_view_sha256 == view.view_sha256
    with pytest.raises(ContractError):
        replace_candidates(
            manifest,
            view.candidates,
            view.documents,
            view.raws,
            PLAN,
            exclusions={first.example_id: "CORRUPT_ARTIFACT"},
            annotations=(),
            created_at=NOW,
            corpus_version="v2",
        )
    for version in ("corpus-manifest-v1", "corpus-manifest-v2"):
        legacy = replace(
            manifest,
            schema_version=version,
            eligibility_policy_version=None,
            eligibility_view_sha256=None,
            **(
                {
                    "selection_protocol_version": None,
                    "selection_plan_sha256": None,
                    "created_at": None,
                }
                if version == "corpus-manifest-v1"
                else {}
            ),
        )
        assert "eligibility_policy_version" not in legacy.to_mapping()
        assert CandidateManifest.from_mapping(legacy.to_mapping()) == legacy


def test_temporal_proof_prepared_and_plan_tampering_fail():
    view = synthetic_view()
    candidate = view.candidates[0]
    key = candidate.prepared.prepared_id
    gate = view.publication_gates[key]
    temporal = json.loads(gate.temporal_json)
    temporal["temporal_eligible"] = False
    with pytest.raises(ContractError):
        replace(
            view,
            publication_gates={
                **view.publication_gates,
                key: replace(gate, temporal_json=json.dumps(temporal)),
            },
        ).diagnose(PLAN)
    with pytest.raises(ContractError):
        replace(view, publication_gates={}).diagnose(PLAN)
    with pytest.raises(ContractError):
        replace(
            view,
            publication_gates={**view.publication_gates, key: replace(gate, raw_sha256="c" * 64)},
        ).diagnose(PLAN)
    altered = copy.deepcopy(PLAN)
    altered["quotas"]["pubmed"]["amr_enriched"] -= 1
    with pytest.raises(ContractError):
        view.diagnose(altered)


def batch_fetch(ids):
    root = ET.Element("PubmedArticleSet")
    template = ET.fromstring(fetch(("900000001",)))[0]
    for pmid in ids:
        article = copy.deepcopy(template)
        article.find("MedlineCitation/PMID").text = pmid
        article.find("MedlineCitation/Article/ArticleTitle").text = "SYNTHETIC " + pmid
        root.append(article)
    return ET.tostring(root)


class Source(FakeSource):
    def __call__(self, operation, params, timeout):
        if operation == "efetch":
            return HttpResponse(200, batch_fetch(params["id"].split(",")))
        return super().__call__(operation, params, timeout)


def audit_client():
    def send(op, params, timeout):
        if op == "efetch":
            return HttpResponse(200, batch_fetch(params["id"].split(",")))
        ids = re.findall(r"(\d+)\[pmid\]", params["term"])
        return HttpResponse(
            200,
            (
                f"<eSearchResult><Count>{len(ids)}</Count><RetStart>0</RetStart><IdList>"
                + "".join(f"<Id>{i}</Id>" for i in ids)
                + "</IdList><QueryTranslation>2025/01/01:2026/08/31[dp]</QueryTranslation></eSearchResult>"
            ).encode(),
        )

    return PubMedHttpClient(
        PubMedConfig(email="synthetic@example.org"), transport=send, sleep=lambda _: None
    )


def test_expansion_integration_dedup_replay_no_new_discovery_or_selection(tmp_path, monkeypatch):
    def forbidden(*args, **kwargs):
        raise AssertionError("classifier/selection called")

    monkeypatch.setattr("aries.classification.baseline.RuleBaselineClassifier.classify", forbidden)
    monkeypatch.setattr("aries.annotation.audited.select_calibration", forbidden)
    result = acquire_test(tmp_path, source=Source(ids=tuple(str(i) for i in range(1000, 1100))))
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
    old = AuditStore(tmp_path / "old")
    audit_pubmed(base, old, audit_client(), audit_client())
    report, _ = audited_report(base, [old.directory], PLAN)
    plan = make_plan(base, [old.directory], PLAN, CONFIG)
    assert plan == make_plan(base, [old.directory], PLAN, CONFIG)
    assert plan["origins"] and not set(plan["origins"]) & set(plan["materialized_pubmed_ids"])
    assert all(
        o["sampling_stratum"] != "random_source"
        for rows in expanded_origins(
            result.acquisition, CONFIG, {"pubmed/amr_enriched": 1}, []
        ).values()
        for o in rows
    )
    changed = copy.deepcopy(result.acquisition)
    changed["executions"][0]["selected_ids"] = []
    with pytest.raises(ContractError, match="prefixo"):
        expanded_origins(changed, CONFIG, {"pubmed/amr_enriched": 1}, [])
    new = AuditStore(tmp_path / "expanded", rights_resolver=resolve_rights)
    audit_pubmed(base, new, audit_client(), audit_client(), expansion=plan)
    combined, view = audited_report(base, [old.directory, new.directory], PLAN)
    assert combined["population"]["DISCOVERED_OCCURRENCES"]["total"] == 8000
    assert combined["population"]["DISCOVERED_UNIQUE"]["total"] == 100
    assert combined["population"]["MATERIALIZED"]["total"] == report["population"]["MATERIALIZED"][
        "total"
    ] + len(plan["origins"])
    assert combined["population"]["CALIBRATION"]["total"] == 0
    assert (
        validate_audited_input(
            view.to_mapping(), base, [new.directory, old.directory], PLAN
        ).to_mapping()
        == view.to_mapping()
    )
    payload = view.to_mapping()
    payload["eligibility_policy_version"] = "unknown"
    with pytest.raises(ContractError):
        validate_audited_input(payload, base, [old.directory, new.directory], PLAN)
    output = tmp_path / "report"
    main(
        [
            "report",
            "--base",
            str(base),
            "--audits",
            str(old.directory),
            str(new.directory),
            "--output",
            str(output),
        ]
    )
    assert set(p.name for p in output.iterdir()) == {
        "funnel.json",
        "diagnostic.json",
        "sampler-input.json",
    }
    assert read_json(output / "diagnostic.json")["selected_count"] == 0
    assert not any(tmp_path.rglob("candidate-manifest.json"))


def test_v3_is_consumable_by_existing_review_contract_in_memory():
    # Simulação de discriminador em fixtures; nenhum participante/artefato humano real.
    from test_annotation import annotation

    from aries.annotation.review import agreement, close_round
    from aries.classification.contracts import Label

    view = synthetic_view()
    manifest, _ = view.select(PLAN, created_at=NOW, provenance="synthetic")
    manifest = replace(manifest, provenance="human")
    rows = [
        replace(
            annotation(manifest, item, reviewer=who),
            provenance="human",
            label=Label.RELEVANT if index % 2 else Label.IRRELEVANT,
        )
        for index, item in enumerate(manifest.examples)
        for who in ("reviewer-A", "reviewer-B")
    ]
    closure = close_round(manifest, view.documents, rows, annotation_round=1, closed_at=NOW)
    assert (
        agreement(manifest, view.documents, rows, closure=closure)["calibration_gate"] == "PASSED"
    )


def test_expansion_cli_has_no_select_and_refuses_network_without_opt_in(tmp_path, monkeypatch):
    with pytest.raises(SystemExit):
        main(
            [
                "select",
                "--base",
                str(tmp_path),
                "--audits",
                str(tmp_path),
                "--output",
                str(tmp_path / "out"),
            ]
        )
    assert not (tmp_path / "out").exists()

    monkeypatch.setattr("aries.expansion.make_plan", lambda *args: {})
    with pytest.raises(SystemExit):
        main(
            [
                "pubmed",
                "--base",
                str(tmp_path),
                "--audits",
                str(tmp_path),
                "--output",
                str(tmp_path / "out"),
            ]
        )
    assert not (tmp_path / "out").exists()
