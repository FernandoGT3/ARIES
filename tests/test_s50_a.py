"""S50-A read-only projection over persisted authored batch fixtures."""

import json
import sys
from copy import deepcopy
from http.client import HTTPResponse
from pathlib import Path
from types import SimpleNamespace

import pytest
from test_demo_ui import _pair
from test_functional_batch import batch as batch_fixture
from test_prospective_batch import prospective as prospective_fixture

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "extensions"))

from demo.s38 import server
from demo.s50.presentation import KINDS, PRESENTATION_VERSION, Presentation, implementation
from functional_batch.workflow import run as run_functional
from prospective_batch.workflow import run as run_prospective
from s48.embedding import Encoder

from aries.contracts import ContractError
from aries.preprocessing.contracts import fingerprint
from aries.preprocessing.service import PreparationService

batch = batch_fixture
prospective = prospective_fixture


@pytest.fixture
def functional(batch):
    run_functional(*batch)
    return batch[3]


@pytest.fixture
def prospective_output(prospective):
    run_prospective(*prospective)
    return prospective[3]


def request(paths, path):
    with _pair() as (client, peer):
        client.settimeout(10)
        client.sendall(f"GET {path} HTTP/1.0\r\nHost: 127.0.0.1:8766\r\n\r\n".encode())
        s50 = {kind: Presentation(kind, value) for kind, value in paths.items()}
        instance = SimpleNamespace(adapters={}, s50_adapters=s50, server_port=8766)
        server.Handler(peer, ("127.0.0.1", 1), instance)
        response = HTTPResponse(client)
        response.begin()
        return response.status, dict(response.headers), response.read()


def forbid_processing(monkeypatch):
    def forbidden(*args, **kwargs):
        pytest.fail("S50-A tentou executar pipeline")

    monkeypatch.setattr("functional_batch.workflow.ingest", forbidden)
    monkeypatch.setattr("functional_batch.workflow.run_graph", forbidden)
    monkeypatch.setattr("prospective_batch.workflow.run_graph", forbidden)
    monkeypatch.setattr(PreparationService, "prepare", forbidden)
    monkeypatch.setattr(Encoder, "encode", forbidden)
    monkeypatch.setattr("s48.retrieval.SemanticRetriever.retrieve", forbidden)
    monkeypatch.setattr("s48.retrieval.build_index", forbidden)
    monkeypatch.setattr("aries.prioritization.baseline.ConservativePrioritizer.assess", forbidden)


def test_reopens_both_origins_without_processing(functional, prospective_output, monkeypatch):
    forbid_processing(monkeypatch)
    for kind, output, count, schema in (
        (KINDS[0], functional, 6, "functional-batch-query-v1"),
        (KINDS[1], prospective_output, 6, "prospective-batch-query-v1"),
    ):
        adapter = Presentation(kind, output)
        overview = adapter.overview()
        assert overview["presentation_version"] == PRESENTATION_VERSION
        assert overview["presentation_sha256"]
        assert overview["presentation_sha256"] == fingerprint(implementation())
        assert overview["source_schema"] == schema
        assert overview["batch"]["documents"] == count
        assert overview["batch"]["real_generation_calls"] == 0
        assert overview["batch"]["scientific_evaluation"] == "NOT_PERFORMED"
        assert overview["batch"]["alert_authorized"] is False
        detail = adapter.document(overview["items"][0]["query_identity"])
        assert detail["document"]["identity"]["document_version"]
        assert detail["document"]["validity"]["contract_validated"] is True
        assert detail["document"]["processing"]["a09"]["score"] is None
        assert detail["document"]["processing"]["a09"]["alert_authorized"] is False
        assert all("text" not in hit for hit in detail["document"]["rag"]["hits"])
        for observation in detail["document"]["rag"]["agents"].values():
            for field in ("included", "sent", "cited"):
                for reference in observation.get(field, []):
                    if isinstance(reference, dict):
                        assert reference
                        assert set(reference) <= {
                            "id",
                            "sha256",
                            "chunk_id",
                            "prepared_id",
                            "content_sha256",
                            "rank",
                            "score",
                        }


def test_server_endpoints_and_parameters(functional):
    overview_path = "/api/s50/overview?source=FUNCTIONAL_BATCH"
    status, headers, body = request({KINDS[0]: functional}, overview_path)
    assert status == 200 and headers["Cache-Control"] == "no-store"
    overview = json.loads(body)
    identity = overview["items"][0]["query_identity"]
    status, _, body = request(
        {KINDS[0]: functional},
        f"/api/s50/document?source=FUNCTIONAL_BATCH&id={identity}",
    )
    detail = json.loads(body)
    assert status == 200 and detail["query_identity"] == identity
    assert set(detail["document"]["processing"]["agents"]) == {
        "classification",
        "extraction",
        "summarization",
    }
    assert detail["document"]["evidence"]
    assert detail["document"]["rag"]["hits"]
    assert detail["document"]["processing"]["a09"]["alert_authorized"] is False
    serialized = json.dumps(detail).lower()
    assert all(word not in serialized for word in ("prompt", "credential", "raw_response"))
    for path in (
        "/api/s50/overview?source=FUNCTIONAL_BATCH&path=/tmp/private",
        "/api/s50/overview?source=FUNCTIONAL_BATCH&source=FUNCTIONAL_BATCH",
        "/api/s50/overview",
        "/api/s50/document?source=FUNCTIONAL_BATCH&id=../private",
        "/api/s50/document?source=FUNCTIONAL_BATCH",
        "/api/s50/overview?source=UNKNOWN",
    ):
        assert request({KINDS[0]: functional}, path)[0] in {400, 503}
    assert request({}, overview_path)[0] == 503


def test_server_sanitizes_incompatible_origin(functional, monkeypatch):
    monkeypatch.setattr(
        "functional_batch.workflow.reopen",
        lambda *_args, **_kwargs: {"schema": "unexpected-private-contract"},
    )
    status, _, body = request({KINDS[0]: functional}, "/api/s50/overview?source=FUNCTIONAL_BATCH")
    assert status == 409
    assert json.loads(body) == {
        "state": "VALIDATION_BLOCKED",
        "message": "Consulta bloqueada pelo contrato de origem: direitos, integridade ou software.",
    }


def test_display_redaction_is_not_bypassed(batch):
    manifest, index, encoder, output = batch
    manifest["documents"][0]["display_fields"] = []
    run_functional(manifest, index, encoder, output)
    adapter = Presentation(KINDS[0], output)
    overview = adapter.overview()
    item = overview["items"][0]
    assert item["content_redacted"] is True
    detail = adapter.document(item["query_identity"])
    assert detail["document"]["validity"]["content_redacted"] is True
    assert detail["document"]["evidence"] == []
    assert all(
        value["result"] is None for value in detail["document"]["processing"]["agents"].values()
    )


def test_failure_abstention_skipped_and_rag_not_sent(functional):
    adapter = Presentation(KINDS[0], functional)
    documents = [adapter.document(item["query_identity"]) for item in adapter.overview()["items"]]
    assert any(
        doc["document"]["processing"]["agents"]["classification"]["result"].get("decision")
        == "abstained"
        for doc in documents
        if doc["document"]["processing"]["agents"]["classification"]["result"]
    )
    assert any(
        doc["document"]["processing"]["agents"]["extraction"]["status"] == "SKIPPED"
        for doc in documents
    )
    assert all(
        not values.get("sent") and not values.get("retrieval_consumed", False)
        for doc in documents
        for values in doc["document"]["rag"]["agents"].values()
    )


def test_incomplete_prospective_row_stays_metadata_only(tmp_path, monkeypatch):
    origin = {
        "schema": "prospective-batch-query-v1",
        "plan_sha256": "1" * 64,
        "batch_id": "incomplete-authored-fixture",
        "documents": [
            {
                "status": "PREPARATION_FAILED",
                "error": "PREPARATION_FAILED",
                "provenance": "NOT_EXECUTED",
                "document_id": "authored-incomplete",
                "document_version": "v1",
                "source_id": "authored-source",
                "agents": {
                    name: {"status": "SKIPPED", "result": None}
                    for name in ("classification", "extraction", "summarization")
                },
                "priority": None,
            }
        ],
        "provenance": "SIMULATED",
        "real_generation_calls": 0,
        "scientific_evaluation": "NOT_PERFORMED",
        "projection_access": "PRIVATE_INTERNAL_ONLY",
        "counts": {"PREPARATION_FAILED": 1},
    }
    monkeypatch.setattr("prospective_batch.workflow.reopen", lambda *_args: origin)
    adapter = Presentation(KINDS[1], tmp_path / "missing-but-trusted")
    overview = adapter.overview()
    assert overview["items"][0]["content_redacted"] is True
    detail = adapter.document(overview["items"][0]["query_identity"])
    assert detail["document"]["identity"]["source_id"] == "authored-source"
    assert detail["document"]["evidence"] == []
    assert detail["document"]["processing"]["error"] == "PREPARATION_FAILED"


def test_a09_score_is_only_allowed_for_eligible_consultative_baseline():
    assert (
        Presentation._a09(
            {
                "priority": {
                    "state": "S34_COMPATIBLE",
                    "score": 1,
                    "alert_authorized": False,
                }
            }
        )["score"]
        == 1
    )
    with pytest.raises(ContractError, match="S50_A09_SCORE_NOT_ELIGIBLE"):
        Presentation._a09(
            {
                "priority": {
                    "state": "NEEDS_HUMAN_REVIEW",
                    "score": 1,
                    "alert_authorized": False,
                }
            }
        )


def test_query_identity_binds_source_batch_position_document_and_version(tmp_path):
    origin = {
        "batch_id": "authored-batch",
        "documents": [
            {
                "identity": {
                    "document_id": "authored-document",
                    "document_version": "v1",
                    "source_id": "authored-source",
                }
            }
        ],
    }

    def identity(kind, value, position=0):
        rows = Presentation(kind, tmp_path / "configured-private-output")._rows(value)
        return rows[position][0]

    identities = {identity(KINDS[0], origin), identity(KINDS[1], origin)}
    changed = deepcopy(origin)
    changed["batch_id"] = "other-authored-batch"
    identities.add(identity(KINDS[0], changed))
    changed = deepcopy(origin)
    changed["documents"].insert(
        0,
        {
            "identity": {
                "document_id": "other-authored-document",
                "document_version": "v1",
                "source_id": "authored-source",
            }
        },
    )
    identities.add(identity(KINDS[0], changed, 1))
    changed = deepcopy(origin)
    changed["documents"][0]["identity"]["document_id"] = "other-authored-document"
    identities.add(identity(KINDS[0], changed))
    changed = deepcopy(origin)
    changed["documents"][0]["identity"]["document_version"] = "v2"
    identities.add(identity(KINDS[0], changed))
    assert len(identities) == 6


@pytest.mark.parametrize("failure", ["revoked", "hash", "software", "incomplete"])
def test_origin_failures_release_no_partial_content(functional, failure, monkeypatch):
    adapter = Presentation(KINDS[0], functional)
    if failure == "revoked":
        monkeypatch.setattr(
            "functional_batch.workflow.reopen",
            lambda *_args, **_kwargs: (_ for _ in ()).throw(ContractError("BATCH_RIGHTS_REVOKED")),
        )
    elif failure == "incomplete":
        monkeypatch.setattr(
            "functional_batch.workflow.reopen",
            lambda *_args, **_kwargs: {"schema": "functional-batch-query-v1"},
        )
    elif failure == "hash":
        (functional / "result.json").write_text("{}")
    else:
        monkeypatch.setattr(
            "functional_batch.workflow.reopen",
            lambda *_args, **_kwargs: (_ for _ in ()).throw(
                ContractError("BATCH_SOFTWARE_OR_PLAN_MISMATCH")
            ),
        )
    with pytest.raises((ContractError, KeyError)):
        adapter.overview()


def test_paths_are_trusted_configuration_only(tmp_path):
    alias = tmp_path / "alias"
    alias.symlink_to(tmp_path)
    with pytest.raises(ContractError):
        Presentation(KINDS[0], alias)
    with pytest.raises(ContractError):
        Presentation(KINDS[0], tmp_path / ".." / tmp_path.name)
