"""New authored fixtures only; actual ingestion, S11, graph, FAISS and parsers."""

import json
import sys
from concurrent.futures import ThreadPoolExecutor
from copy import deepcopy
from dataclasses import replace
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import patch

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "extensions"))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "experimental"))

from functional_batch import SCHEMA
from functional_batch.admission import CATEGORIES, RESERVED, identity, validate
from functional_batch.workflow import reopen, run
from s39_p.storage import seal, unseal
from s48.demo import authored
from s48.embedding import Encoder, descriptor
from s48.graph import config
from s48.retrieval import build_index

from aries.contracts import ContractError
from aries.preprocessing.contracts import fingerprint
from aries.preprocessing.service import PreparationService


def entry(snapshot, category, dataset="TECHNICAL_PILOT"):
    name = snapshot["prepared"]["source_document_id"]
    return {
        "admission_state": "ADMITTED",
        "snapshot": snapshot,
        "identity": identity(snapshot, name),
        "category": category,
        "dataset": dataset,
        "origin": "NEW_AUTHOR_FIXTURE",
        "decision": "INCLUDE",
        "reason": "Authored TEST ONLY engineering fixture",
        "allowed_fields": ["normalized_title", "prepared_text"],
        "display_fields": ["normalized_title", "prepared_text"],
        "rag_policy": "QUERY_ONLY" if dataset == "TECHNICAL_PILOT" else "CONTEXT_AUTHORIZED",
        "rights_reference": fingerprint(snapshot["grant"]["admission"]["rights"]),
        "settings": config(),
    }


@pytest.fixture
def batch(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    (tmp_path / "data").mkdir()
    encoder = object.__new__(Encoder)
    encoder.identity = descriptor()

    def vectors(self, texts):
        result = []
        for text in texts:
            v = np.zeros(384, dtype=np.float32)
            v[0], v[1] = 1, len(text) / 100
            result.append((v / np.linalg.norm(v)).tolist())
        return result

    monkeypatch.setattr(Encoder, "encode", vectors)
    texts = [
        f"Antibiotic resistance was not detected in Escherichia coli in Brazil. Fixture {i}."
        for i in range(4)
    ] + ["One Health", "A football match ended."]
    docs = [entry(authored(t, f"batch-{i}"), CATEGORIES[i // 2]) for i, t in enumerate(texts)]
    ctx = [
        entry(
            authored("Possible resistance needs investigation.", "batch-context"),
            CATEGORIES[0],
            "RAG_CONTEXT",
        )
    ]
    index = build_index([e["snapshot"] for e in ctx], encoder)
    reserved = {}
    for name in RESERVED:
        members = [identity(authored(f"Reserved fixture for {name}.", name), name)]
        reserved[name] = {
            "evidence_reference": "TEST_ONLY invented reservation, not real corpus",
            "members": members,
            "sha256": fingerprint(members),
        }
    manifest = {
        "schema": SCHEMA,
        "batch_id": "batch-test",
        "purpose": "OFFLINE_FUNCTIONAL_ENGINEERING",
        "mode": "TEST_ONLY",
        "documents": docs,
        "context": ctx,
        "reserved": reserved,
        "isolation": "EXCLUDE_RELATED",
        "index_sha256": index["index_sha256"],
    }
    return manifest, index, encoder, tmp_path / "data" / "batch"


def test_complete_actual_components_reopen_without_processing(batch):
    manifest, index, enc, output = batch
    with patch("s49.executor.LiveExecutor.invoke", side_effect=AssertionError("LIVE FORBIDDEN")):
        result = run(*batch)
    assert result["counts"] == {"COMPLETE": 6}
    assert result["real_generation_calls"] == 0
    assert result["documents"][0]["priority"]["state"] == "NEEDS_HUMAN_REVIEW"
    assert result["documents"][0]["priority"]["score"] is None
    assert result["documents"][0]["priority"]["alert_authorized"] is False
    assert result["documents"][4]["route"] == "STOP_ABSTAINED"
    assert result["documents"][5]["route"] == "STOP_IRRELEVANT"
    for row in result["documents"][4:]:
        assert row["agents"]["extraction"]["status"] == "SKIPPED"
    for row in result["documents"]:
        assert all(not v["retrieval_consumed"] and v["sent"] == [] for v in row["rag"].values())
    with (
        patch("functional_batch.workflow.ingest", side_effect=AssertionError("INGEST")),
        patch.object(PreparationService, "prepare", side_effect=AssertionError("PREPARE")),
        patch.object(Encoder, "encode", side_effect=AssertionError("ENCODE")),
        patch("functional_batch.workflow.run_graph", side_effect=AssertionError("GRAPH")),
    ):
        assert reopen(output) == result
        assert run(manifest, index, enc, output) == result


@pytest.mark.parametrize(
    "change",
    [
        "missing_rights",
        "expired",
        "version",
        "hash",
        "duplicate",
        "near_duplicate",
        "s51",
        "index",
        "live",
        "real",
        "missing_inventory",
        "fields",
        "strata",
    ],
)
def test_admission_rejects_before_claim(batch, change):
    manifest, index, enc, output = batch
    doc = manifest["documents"][0]
    if change == "missing_rights":
        doc["snapshot"]["grant"]["admission"]["rights"]["may_store_internal"] = None
    elif change == "expired":
        doc["snapshot"]["grant"]["admission"]["valid_until"] = (
            datetime.now(timezone.utc) - timedelta(seconds=1)
        ).isoformat()
    elif change == "version":
        doc["identity"]["document_version"] = "99"
    elif change == "hash":
        doc["snapshot"]["prepared"]["prepared_text"] += " Tampered."
    elif change == "duplicate":
        manifest["documents"][1] = deepcopy(doc)
    elif change == "near_duplicate":
        manifest["documents"][1]["identity"]["duplicate_group"] = doc["identity"]["duplicate_group"]
    elif change == "s51":
        inv = manifest["reserved"]["S51"]
        inv["members"] = [doc["identity"]]
        inv["sha256"] = fingerprint(inv["members"])
    elif change == "index":
        manifest["context"][0]["rag_policy"] = "QUERY_ONLY"
    elif change == "live":
        doc["settings"]["mode"] = "LIVE"
    elif change == "real":
        doc["origin"] = "REAL_DOCUMENT"
    elif change == "missing_inventory":
        del manifest["reserved"]["CALIBRATION_60"]
    elif change == "fields":
        doc["allowed_fields"] = []
    elif change == "strata":
        doc["category"] = "NEWS"
    with pytest.raises(ContractError):
        run(manifest, index, enc, output)
    assert not output.exists()


def test_experiment_specific_self_context_policy(batch):
    manifest, index, enc, output = batch
    query = manifest["documents"][0]
    context = deepcopy(query)
    context.update(dataset="RAG_CONTEXT", rag_policy="CONTEXT_AUTHORIZED")
    manifest["context"] = [context]
    index = build_index([context["snapshot"]], enc)
    manifest["index_sha256"] = index["index_sha256"]
    with pytest.raises(ContractError, match="QUERY_CONTEXT_COLLISION"):
        validate(manifest, index)
    manifest["isolation"] = "ALLOW_AUTHORIZED_CONTEXT"
    with pytest.raises(ContractError, match="QUERY_CONTEXT_COLLISION"):
        validate(manifest, index)
    query["rag_policy"] = "CONTEXT_AUTHORIZED"
    validate(manifest, index)


@pytest.mark.parametrize("agent", ["classification", "extraction", "summarization"])
@pytest.mark.parametrize("failure", ["invalid", "timeout"])
def test_contract_failure_preserves_independent_documents_and_predecessors(batch, agent, failure):
    manifest, index, enc, output = batch
    manifest["documents"][0]["settings"] = config(failure=failure, failure_agent=agent)
    result = run(*batch)
    stages = result["documents"][0]["agents"]
    names = list(stages)
    assert stages[agent]["status"] == (
        "INVALID_RESPONSE" if failure == "invalid" else "OPERATIONAL_ERROR"
    )
    for name in names[names.index(agent) + 1 :]:
        assert stages[name]["status"] == "SKIPPED"
    assert result["documents"][1]["status"] == "COMPLETE"
    assert reopen(output) == result


def test_preparation_failure_isolated(batch, monkeypatch):
    original = PreparationService.prepare

    def fail(self, document_id, version):
        result = original(self, document_id, version)
        return replace(result, document=None) if document_id == "batch-0" else result

    monkeypatch.setattr(PreparationService, "prepare", fail)
    result = run(*batch)
    assert result["documents"][0]["status"] == "PREPARATION_FAILED"
    assert result["documents"][1]["status"] == "COMPLETE"
    assert all(s["status"] == "SKIPPED" for s in result["documents"][0]["agents"].values())


def test_sanitized_projection_exclusion_and_field_redaction(batch):
    manifest, _, _, _ = batch
    manifest["documents"][0]["display_fields"] = []
    manifest["documents"][1]["decision"] = "EXCLUDE"
    manifest["documents"][1]["admission_state"] = "EXCLUDED"
    result = run(*batch)
    row = result["documents"][0]
    assert row["content_redacted"] and all(s["result"] is None for s in row["agents"].values())
    assert "Escherichia" not in json.dumps(row)
    assert "request" not in json.dumps(result)
    assert result["documents"][1]["provenance"] == "NOT_EXECUTED"


def test_incomplete_tamper_and_changed_plan(batch):
    manifest, index, enc, output = batch
    output.mkdir()
    with pytest.raises(ContractError):
        run(*batch)
    output.rmdir()
    run(*batch)
    changed = deepcopy(manifest)
    changed["batch_id"] = "other"
    with pytest.raises(ContractError, match="PLAN_CONFLICT"):
        run(changed, index, enc, output)
    path = output / "result.json"
    value = unseal(path)
    value["documents"][0]["provenance"] = "LIVE"
    path.write_text(json.dumps(seal(value)))
    with pytest.raises(ContractError, match="RECEIPT_MISMATCH"):
        reopen(output)


def test_concurrent_claim(batch):
    def call():
        try:
            return run(*batch)
        except (ContractError, FileExistsError):
            return None

    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(lambda _: call(), range(2)))
    assert any(v is not None for v in results)
    assert reopen(batch[3])["counts"] == {"COMPLETE": 6}


def test_resealed_projection_cannot_change_provenance(batch):
    from functional_batch.workflow import files
    from s39_p.storage import hashes

    run(*batch)
    output = batch[3]
    result = unseal(output / "result.json")
    result["documents"][0]["provenance"] = "HISTORICAL_REPLAY"
    (output / "result.json").write_text(json.dumps(seal(result)))
    (output / "receipt.json").write_text(
        json.dumps(seal({"schema": SCHEMA, "files": hashes(output, files(output))}))
    )
    with pytest.raises(ContractError, match="PROJECTION_MISMATCH"):
        reopen(output)


def test_index_source_not_declared_and_reserved_context(batch):
    manifest, index, _, _ = batch
    manifest["context"] = []
    with pytest.raises(ContractError, match="INDEX_MANIFEST_MISMATCH"):
        validate(manifest, index)


def test_future_preparation_version_does_not_get_substituted(batch):
    manifest, _, _, _ = batch
    from aries.preprocessing import PreparedDocument

    doc = PreparedDocument.from_mapping(manifest["documents"][0]["snapshot"]["prepared"])
    doc = replace(doc, transformation_version="future-not-implemented")
    manifest["documents"][0]["snapshot"]["prepared"] = doc.to_mapping()
    result = run(*batch)
    assert result["documents"][0]["error"] == "PREPARATION_IDENTITY_MISMATCH"
    assert result["documents"][1]["status"] == "COMPLETE"


def test_malformed_and_expired_reopening(batch):
    manifest, index, _, _ = batch
    malformed = deepcopy(manifest)
    malformed["documents"][0]["allowed_fields"] = [[], []]
    with pytest.raises(ContractError):
        validate(malformed, index)
    run(*batch)
    with patch(
        "functional_batch.admission.verify_snapshot", side_effect=ContractError("RIGHTS_REVOKED")
    ):
        with pytest.raises(ContractError, match="RIGHTS_REVOKED"):
            reopen(batch[3])


def test_known_revocation_blocks_display(batch):
    run(*batch)
    with pytest.raises(ContractError, match="RIGHTS_REVOKED"):
        reopen(batch[3], revoked=True)


def test_reserved_context_collision(batch):
    manifest, index, _, _ = batch
    inv = manifest["reserved"]["CALIBRATION_60"]
    inv["members"] = [manifest["context"][0]["identity"]]
    inv["sha256"] = fingerprint(inv["members"])
    with pytest.raises(ContractError, match="RESERVED_SET_COLLISION"):
        validate(manifest, index)


def test_admission_state_must_match_decision(batch):
    manifest, index, _, _ = batch
    manifest["documents"][0]["admission_state"] = "PENDING"
    with pytest.raises(ContractError, match="ADMISSION_STATE_MISMATCH"):
        validate(manifest, index)
