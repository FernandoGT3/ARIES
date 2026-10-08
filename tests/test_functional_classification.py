"""S31-P: fixtures sintéticas, nunca corpus ou referência científica."""

import json
from dataclasses import replace

import pytest
from test_preprocessing import raw

from aries.classification import RuleBaselineClassifier
from aries.classification.contracts import ClassificationError, ClassificationResult
from aries.contracts import ContractError
from aries.functional_classification import (
    admit,
    historical_identities,
    open_workspace,
    read,
    run_offline,
)
from aries.functional_cli import main
from aries.persistence.prepared_sqlite import SQLitePreparedDocumentRepository
from aries.persistence.sqlite import SQLiteDocumentRepository
from aries.reaudit.ecdc import TERMS
from aries.reaudit.policy import resolve_rights


def document(index=1, text="Antimicrobial resistance was investigated."):
    return raw(
        schema_version="2",
        metadata_json='{"content_scope": "summary"}',
        document_id=f"functional-{index}",
        source_id="ecdc_news",
        source_name="Synthetic ECDC fixture",
        external_id=f"https://www.ecdc.europa.eu/en/news-events/synthetic-{index}",
        original_url=f"https://www.ecdc.europa.eu/en/news-events/synthetic-{index}",
        language="en",
        title="Synthetic engineering fixture",
        original_text=text,
    )


def rights(doc):
    return resolve_rights(
        doc,
        {
            "checked_at": doc.collected_at.isoformat(),
            "status": "VERIFIED_EDITORIAL_SUMMARY",
            "evidence_locator": TERMS,
            "item_locator": doc.original_url,
            "license_id": "CC-BY-4.0",
            "terms_sha256": "a" * 64,
            "response_sha256": "b" * 64,
            "scope": "ECDC-authored title and editorial abstract/description only; SYNTHETIC",
        },
    )


@pytest.fixture
def storage(tmp_path):
    history = tmp_path / "history"
    history.mkdir()
    with SQLiteDocumentRepository(history / "raw.sqlite3") as repo:
        repo.save(document(999, "Historical protected synthetic text"))
    workspace = tmp_path / "functional"
    open_workspace(workspace, create=True)
    return workspace, history


def test_integration_roundtrip_lineage_evidence_and_offline_replay(storage, capsys):
    workspace, history = storage
    excluded, _ = historical_identities(history, workspace)
    before = (history / "raw.sqlite3").read_bytes()
    docs = [document(), document(2, "General health update."), document(3, None)]
    for doc in docs:
        assert admit(workspace, doc, *rights(doc), excluded) == "created"
        assert admit(workspace, doc, *rights(doc), excluded) == "unchanged"
    assert len(list((workspace / "items").glob("*.json"))) == 3
    first = run_offline(workspace, history)
    assert first["distribution"] == {"relevant": 1, "irrelevant": 1, "abstained": 1}
    assert first["error_count"] == 0 and first["prepared_count"] == 3
    results = read(workspace / "runs" / first["run_id"] / "results.json")["items"]
    with SQLitePreparedDocumentRepository(workspace / "prepared.sqlite3") as repo:
        for row in results:
            result = ClassificationResult.from_mapping(row["classification"]["result"])
            prepared = repo.get(result.prepared.prepared_id)
            result.validate(prepared)
            assert result.prepared.source_document_id in {d.document_id for d in docs}
            for span in result.evidence:
                assert getattr(prepared, span.field)[span.start : span.end]
            assert row["source"]["original_url"].startswith("https://www.ecdc.europa.eu/")
    before_replay = [(workspace / p).read_bytes() for p in ("raw.sqlite3", "prepared.sqlite3")]
    assert main(["offline", "--workspace", str(workspace), "--history-root", str(history)]) == 0
    second = json.loads(capsys.readouterr().out)
    replay = read(workspace / "runs" / second["run_id"] / "results.json")["items"]
    assert [r["classification"]["result"]["result_sha256"] for r in results] == [
        r["classification"]["result"]["result_sha256"] for r in replay
    ]
    assert first["run_id"] != second["run_id"]
    assert before_replay == [
        (workspace / p).read_bytes() for p in ("raw.sqlite3", "prepared.sqlite3")
    ]
    assert before == (history / "raw.sqlite3").read_bytes()


def test_history_overlap_rights_and_foreign_workspace_fail_closed(storage):
    workspace, history = storage
    excluded, _ = historical_identities(history, workspace)
    old = document(999, "Historical protected synthetic text")
    assert admit(workspace, old, *rights(old), excluded) == "HISTORICAL_OVERLAP"
    copied = replace(old, document_id="different", external_id="another")
    assert admit(workspace, copied, *rights(copied), excluded) == "HISTORICAL_OVERLAP"
    doc = document()
    denied = resolve_rights(doc, {"checked_at": doc.collected_at.isoformat(), "status": "UNKNOWN"})
    assert admit(workspace, doc, *denied, excluded) == "RIGHTS_NOT_GRANTED"
    assert not (workspace / "raw.sqlite3").exists()
    with pytest.raises(FileNotFoundError):
        open_workspace(history)
    with pytest.raises(FileExistsError):
        open_workspace(history, create=True)
    with pytest.raises(ContractError):
        admit(workspace, replace(doc, original_text="changed"), *rights(doc), excluded)


def test_classifier_failure_is_persisted_not_irrelevance(storage):
    class Broken(RuleBaselineClassifier):
        def classify(self, document):
            raise ClassificationError()

    workspace, history = storage
    doc = document()
    admit(workspace, doc, *rights(doc), set())
    report = run_offline(workspace, history, classifier=Broken())
    assert report["distribution"] == {"error": 1}
    row = read(workspace / "runs" / report["run_id"] / "results.json")["items"][0]
    assert row["classification"]["result"] is None
    assert row["classification"]["execution"]["error_code"] == "CLASSIFICATION_FAILED"


def test_offline_rechecks_exclusion_permissions_and_limit(storage):
    workspace, history = storage
    doc = document()
    admit(workspace, doc, *rights(doc), set())
    assert run_offline(workspace, history, limit=1)["requested_count"] == 1
    with SQLiteDocumentRepository(history / "raw.sqlite3") as repo:
        repo.save(doc)
    with pytest.raises(ContractError, match="sobreposição"):
        run_offline(workspace, history)


def test_cli_network_opt_in_and_symlink_refusal(storage):
    workspace, history = storage
    with pytest.raises(SystemExit) as error:
        main(["acquire", "--workspace", str(workspace), "--query", "health"])
    assert error.value.code == 2
    (workspace / "prepared.sqlite3").symlink_to(history / "raw.sqlite3")
    with pytest.raises(ContractError, match="symlink"):
        open_workspace(workspace)


def test_acquisition_pubmed_rights_before_storage_and_source_failure(storage, monkeypatch):
    from xml.etree import ElementTree as ET

    from test_reaudit import pmc_xml
    from test_reaudit import raw as pubmed_raw

    from aries import functional_acquisition as acquisition
    from aries.collection import CollectionError
    from aries.collection.pubmed_http import PubMedConfig

    workspace, history = storage
    permitted = pubmed_raw()
    denied = replace(permitted, document_id="denied", external_id="456", metadata_json="{}")
    root = ET.Element("pmc-articleset")
    article = ET.fromstring(pmc_xml()).find(".//article")
    ET.SubElement(
        article.find("front/article-meta"), "article-id", {"pub-id-type": "pmcid"}
    ).text = "PMC123"
    root.append(article)

    class Collector:
        search_result = None

        def __init__(self, client):
            pass

        def collect(self, request):
            return iter([permitted, denied])

    class Client:
        def __init__(self, *args, **kwargs):
            pass

        def request(self, operation, parameters):
            return ET.tostring(root)

    class Unavailable:
        receipts = []

        def __init__(self, **kwargs):
            pass

        def get(self, url):
            raise CollectionError("HTTP_429")

    monkeypatch.setattr(acquisition, "PubMedCollector", Collector)
    monkeypatch.setattr(acquisition, "PubMedHttpClient", Client)
    monkeypatch.setattr(acquisition, "OfficialClient", Unavailable)
    result = acquisition.acquire(
        workspace,
        history,
        query="synthetic",
        per_source=2,
        config=PubMedConfig(email="test@example.org"),
    )
    assert result["counts"]["pubmed:created"] == 1
    assert result["counts"]["pubmed:RIGHTS_NOT_GRANTED"] == 1
    assert result["failures"] == [{"source": "ecdc_news", "error_code": "HTTP_429"}]
    with SQLiteDocumentRepository(workspace / "raw.sqlite3") as repo:
        assert repo.get_by_external_identity("pubmed", "456") is None
    assert run_offline(workspace, history)["requested_count"] == 1


def test_corrupted_permission_refused_offline(storage):
    workspace, history = storage
    doc = document()
    admit(workspace, doc, *rights(doc), set())
    path = next((workspace / "items").glob("*.json"))
    item = read(path)
    item["permission"]["observed_sha256"] = "0" * 64
    path.write_text(json.dumps(item))
    with pytest.raises(ContractError, match="conteúdo"):
        run_offline(workspace, history)


@pytest.mark.parametrize("matching", [True, False])
def test_rss_requires_matching_editorial_artifact(storage, monkeypatch, matching):
    from aries import functional_acquisition as acquisition
    from aries.collection.pubmed_http import PubMedConfig

    workspace, history = storage
    doc = document()
    payload = f'''<link rel="canonical" href="{doc.original_url}">
<meta property="og:url" content="{doc.original_url}">
<meta property="og:type" content="News">
<meta property="og:site_name" content="European Centre for Disease Prevention and Control">
<meta property="og:title" content="{doc.title}">
<meta name="abstract" content="{doc.original_text if matching else "Different summary"}">
<article class="ct-news full"></article><a href="{TERMS}">Terms</a>'''.encode()

    class Official:
        receipts = []

        def __init__(self, **kwargs):
            pass

        def get(self, url):
            if url.endswith("robots.txt"):
                return b"User-agent: *\nAllow: /"
            if url == TERMS:
                return b'<a href="https://creativecommons.org/licenses/by/4.0/legalcode.en">CC</a>'
            return payload

    class RSS:
        def __init__(self, *args):
            pass

        def collect(self, request):
            return iter([doc])

    monkeypatch.setattr(acquisition, "OfficialClient", Official)
    monkeypatch.setattr(acquisition, "RSSCollector", RSS)
    report = acquisition.acquire(
        workspace,
        history,
        query="unused",
        per_source=1,
        config=PubMedConfig(email="test@example.org"),
        source_filter="ecdc_news",
    )
    outcome = "created" if matching else "RSS_ARTIFACT_MISMATCH"
    assert report["counts"]["ecdc_news:" + outcome] == 1
    assert bool(list((workspace / "items").glob("*.json"))) is matching
