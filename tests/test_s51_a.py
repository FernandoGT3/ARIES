"""Corpus sintético novo; nenhum download, embedding, agente ou decisão humana."""

import json
import sys
from copy import deepcopy
from dataclasses import asdict
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "extensions"))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "experimental"))

from s39_p.storage import save, unseal
from s51_a.corpus import (
    CATEGORIES,
    INVENTORIES,
    PURPOSE,
    SCHEMA,
    canonical_alias,
    freeze,
    inspect,
    protocol_hash,
    reopen,
)
from s51_a.instruments import paired_rag, reference_gate

from aries.annotation.contracts import CandidateExample
from aries.annotation.rights import RightsRecord
from aries.classification.contracts import PreparedReference
from aries.contracts import ContractError, RawDocument
from aries.preprocessing import Preprocessor
from aries.preprocessing.contracts import fingerprint


def row(i, content=None):
    raw = RawDocument(
        document_id=f"item-{i}",
        document_version="v1",
        source_id="authored",
        source_name="TEST ONLY",
        original_url=f"https://example.test/{i}",
        collected_at=datetime.now(timezone.utc),
        original_text=content or f"Synthetic item {i}: antibiotic resistance was not detected.",
        external_id=str(i),
        language="en",
        published_at_raw="2026-09-12",
    )
    doc = Preprocessor().prepare(raw)
    ref = PreparedReference.of(doc)
    rights = RightsRecord(
        artifact_sha256=ref.snapshot_sha256,
        may_display_internal=True,
        may_store_internal=True,
        may_redistribute=False,
        license_id="AUTHOR",
        terms_reference="TEST ONLY",
        rights_evidence="authored fixture",
        rights_checked_at=datetime.now(timezone.utc),
        rights_notes=None,
    )
    candidate = CandidateExample(
        example_id=f"item-{i}",
        prepared=ref,
        source_id="authored",
        language="en",
        group_id=f"group-{i}",
        selection_reason="Authored before predictions",
        governance_status="allowed_internal",
        governance_reference="test",
        attribution=None,
        rights=rights,
    )
    record = {
        "identity": {
            "document_id": raw.document_id,
            "document_version": "v1",
            "source_id": raw.source_id,
            "external_id": raw.external_id,
            "raw_sha256": doc.input_sha256,
            "prepared_sha256": doc.output_sha256,
            "content_sha256": doc.content_sha256,
            "duplicate_group": f"group-{i}",
        },
        "aliases": ["url:" + raw.original_url],
        "group_evidence": "TEST_ONLY authored distinct item",
    }
    return {
        "candidate": candidate.to_mapping(),
        "raw": {**asdict(raw), "collected_at": raw.collected_at.isoformat()},
        "prepared": doc.to_mapping(),
        "record": record,
        "category": CATEGORIES[i % 3],
        "origin": "NEW_AUTHOR_FIXTURE",
        "purpose": PURPOSE,
        "valid_until": "2099-01-01T00:00:00Z",
        "revoked": False,
        "content_scope": "abstract",
        "fields": ["prepared_text"],
    }


@pytest.fixture
def request_data(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    (tmp_path / "data").mkdir()
    inventories = {}
    n = 100
    for name in sorted(INVENTORIES):
        count = {
            "CALIBRATION_60": 60,
            "HISTORICAL_FIXTURES_S47_S49": 8,
            "PROSPECTIVE_EXCLUSIONS": 7,
        }.get(name, 1)
        members = [row(n + i)["record"] for i in range(count)]
        n += count
        original = {
            "excluded_identities" if name == "PROSPECTIVE_EXCLUSIONS" else "members": [
                m["identity"] for m in members
            ]
        }
        original_path = tmp_path / "data" / (name + "-original.json")
        save(original_path, original)
        value = {
            "name": name,
            "mode": "TEST_ONLY",
            "coverage_reference": str(original_path),
            "coverage_sha256": fingerprint(original),
            "members": members,
        }
        path = tmp_path / "data" / (name + ".json")
        save(path, value)
        inventories[name] = {"path": str(path), "sha256": fingerprint(value)}
    return {
        "schema": SCHEMA,
        "mode": "TEST_ONLY",
        "inventories": inventories,
        "candidates": [row(i) for i in range(30)],
        "policy": {
            "protocol_sha256": protocol_hash(),
            "seed": "TEST_ONLY",
            "version": "test-v1",
            "languages": ["en"],
            "start": "2026-09-01",
            "end": "2026-10-31",
            "sources": ["authored"],
            "queries": ["authored fixtures only"],
            "quotas": {c: 10 for c in CATEGORIES},
            "selection_basis": "BEFORE_PREDICTIONS",
        },
    }


def approval(request):
    return {
        "schema": "s51-corpus-freeze-approval-v1",
        "kind": "TEST_ONLY",
        "approved_by": "fixture",
        "reference": "TEST_ONLY_FREEZE",
        "request_sha256": fingerprint(request),
        "report_sha256": fingerprint(inspect(request)),
        "expires_at": (datetime.now(timezone.utc) + timedelta(hours=1)).isoformat(),
        "revoked": False,
        "allow_freeze": True,
    }


def test_valid_freeze_reopen_and_no_overwrite(request_data, tmp_path):
    report = inspect(request_data)
    assert report["counts"] == {c: 10 for c in CATEGORIES}
    assert report["status"] == "READY_FOR_FREEZE_REVIEW"
    assert report["execution_authorization"] is False
    out = tmp_path / "data" / "new"
    frozen = freeze(request_data, approval(request_data), out)
    assert reopen(out) == frozen
    assert frozen["approval"]["kind"] == "TEST_ONLY"
    with pytest.raises(ContractError, match="OUTPUT_MUST_BE_NEW"):
        freeze(request_data, approval(request_data), out)


def test_ranking_independent_of_input_order(request_data):
    before = inspect(request_data)
    request_data["candidates"].reverse()
    after = inspect(request_data)
    assert before["selected"] == after["selected"]
    assert before["decisions"] == after["decisions"]


def test_incomplete_and_wrong_quota(request_data, tmp_path):
    request_data["candidates"].pop()
    assert inspect(request_data)["status"] == "BLOCKED_QUOTAS"
    with pytest.raises(ContractError, match="FREEZE_NOT_AUTHORIZED"):
        freeze(request_data, approval(request_data), tmp_path / "data" / "blocked")
    request_data["policy"]["quotas"]["NEWS"] = 9
    with pytest.raises(ContractError, match="QUOTAS_INVALID"):
        inspect(request_data)


@pytest.mark.parametrize(
    "key,value", [("purpose", "OTHER"), ("revoked", True), ("valid_until", "2000-01-01T00:00:00Z")]
)
def test_rights_scope(request_data, key, value):
    request_data["candidates"][0][key] = value
    assert inspect(request_data)["decisions"][0]["reason"] == "RIGHTS_MISSING_OR_INCOMPATIBLE"


def test_selection_requires_internal_rights_but_not_redistribution(request_data):
    rights = request_data["candidates"][0]["candidate"]["rights"]
    assert rights["may_redistribute"] is False
    assert inspect(request_data)["decisions"][0]["reason"] == "SELECTED"
    rights["may_display_internal"] = False
    assert inspect(request_data)["decisions"][0]["reason"] == "RIGHTS_MISSING_OR_INCOMPATIBLE"


def test_selection_does_not_accept_full_text_scope(request_data):
    request_data["candidates"][0]["content_scope"] = "full_text"
    with pytest.raises(ContractError, match="CONTENT_SCOPE_INVALID"):
        inspect(request_data)


def test_missing_rights_and_changed_snapshot(request_data):
    del request_data["candidates"][0]["candidate"]["rights"]
    assert inspect(request_data)["status"] == "BLOCKED_QUOTAS"
    request_data["candidates"][0]["prepared"]["prepared_text"] = "Changed"
    with pytest.raises(ContractError):
        inspect(request_data)


@pytest.mark.parametrize("name", sorted(INVENTORIES))
def test_reserved_collision_and_inventory_hash(request_data, name):
    ref = request_data["inventories"][name]
    member = unseal(Path(ref["path"]))["members"][0]
    request_data["candidates"][0]["record"]["aliases"].extend(member["aliases"])
    assert inspect(request_data)["decisions"][0]["reason"] == "RESERVED_OR_RAG_COLLISION"
    ref["sha256"] = "0" * 64
    with pytest.raises(ContractError, match="INVENTORY_CHANGED"):
        inspect(request_data)


def test_transitive_candidate_duplicate(request_data):
    rows = request_data["candidates"]
    rows[0]["record"]["aliases"].append("doi:10.123/BRIDGE")
    rows[1]["record"]["aliases"].extend(["doi:10.123/bridge", "pmid:0123"])
    rows[2]["record"]["aliases"].append("pmid:123")
    report = inspect(request_data)
    assert sum(d["reason"] == "RELATED_CANDIDATE_EXCLUDED" for d in report["decisions"]) == 2
    assert report["status"] == "BLOCKED_QUOTAS"


def test_candidate_id_conflict(request_data):
    request_data["candidates"].append(deepcopy(request_data["candidates"][0]))
    with pytest.raises(ContractError, match="CANDIDATE_ID_CONFLICT"):
        inspect(request_data)


@pytest.mark.parametrize(
    "field,value",
    [
        ("allow_freeze", False),
        ("kind", "HUMAN_DECISION"),
        ("revoked", True),
        ("request_sha256", "0" * 64),
        ("expires_at", "2000-01-01T00:00:00Z"),
    ],
)
def test_freeze_requires_specific_approval(request_data, tmp_path, field, value):
    a = approval(request_data)
    a[field] = value
    with pytest.raises(ContractError, match="FREEZE_NOT_AUTHORIZED"):
        freeze(request_data, a, tmp_path / "data" / "bad")
    assert not (tmp_path / "data" / "bad").exists()


def test_tampering_and_protocol_version(request_data, tmp_path):
    out = tmp_path / "data" / "new"
    freeze(request_data, approval(request_data), out)
    path = out / "corpus.json"
    value = json.loads(path.read_text())
    value["value"]["report"]["selected"].pop()
    path.write_text(json.dumps(value))
    with pytest.raises(ContractError, match="HASH_MISMATCH"):
        reopen(out)
    request_data["policy"]["protocol_sha256"] = "0" * 64
    with pytest.raises(ContractError, match="PROTOCOL_VERSION_MISMATCH"):
        inspect(request_data)


def test_historical_reopen_does_not_depend_on_current_protocol(request_data, tmp_path, monkeypatch):
    import s51_a.corpus as module

    out = tmp_path / "data" / "historical"
    frozen = freeze(request_data, approval(request_data), out)
    monkeypatch.setattr(module, "protocol_hash", lambda: "f" * 64)
    monkeypatch.setattr(module, "implementation", lambda: {"future.py": "e" * 64})
    assert reopen(out) == frozen


def test_frozen_producer_and_protocol_are_bound(request_data, tmp_path):
    from s39_p.storage import seal

    out = tmp_path / "data" / "new"
    value = freeze(request_data, approval(request_data), out)
    value["producer"]["protocol"]["sha256"] = "0" * 64
    (out / "corpus.json").write_text(json.dumps(seal(value)))
    with pytest.raises(ContractError, match="FREEZE_IDENTITY_MISMATCH"):
        reopen(out)


def test_incomplete_inventory(request_data):
    del request_data["inventories"]["R1"]
    with pytest.raises(ContractError, match="INVENTORY_COVERAGE_REQUIRED"):
        inspect(request_data)


def test_alias_conservative():
    assert canonical_alias("doi:https://doi.org/10.123/ABC") == "doi:10.123/abc"
    assert (
        canonical_alias("url:https://EXAMPLE.test/a?x=1#anchor") == "url:https://example.test/a?x=1"
    )
    assert canonical_alias("url:https://example.test/a?x=1") != canonical_alias(
        "url:https://example.test/a?x=2"
    )


@pytest.mark.parametrize("state", ["INVALID_RESPONSE", "OPERATIONAL_ERROR", "SKIPPED"])
def test_failures_do_not_become_labels(state):
    result = reference_gate("CONTROLLED_FIXTURE", ["SUCCEEDED", state])
    assert result["status"] == "NOT_EVALUATED"
    assert result["metrics"] is None
    assert result["observed_states"][-1] == state


def test_reference_and_abstention():
    assert reference_gate("CONTROLLED_FIXTURE", ["ABSTAINED"])["status"] == "ENGINEERING_ONLY"
    for kind in ("UNLABELED_REAL", "ACADEMIC_OBSERVATION", "BENCHMARK"):
        assert reference_gate(kind, ["SUCCEEDED"])["status"] == "NOT_EVALUATED"
    benchmark = {
        "task": "A05",
        "evidence_sha256": "a" * 64,
        "rights_verified": True,
        "independent_reference": True,
        "mapping_validated": False,
        "status": "NOT_APPROVED_FOR_S51_METRICS",
    }
    assert reference_gate("BENCHMARK", ["SUCCEEDED"], benchmark=benchmark)["blockers"] == [
        "BENCHMARK_INCOMPATIBLE"
    ]


def test_paired_rag_design_only():
    common = {
        k: "a" * 64
        for k in (
            "documents_sha256",
            "model_sha256",
            "configuration_sha256",
            "limits_sha256",
            "reference_sha256",
            "isolation_report_sha256",
        )
    }
    conditions = [
        {**common, "condition": name, "index_sha256": None if name == "NO_CONTEXT" else "b" * 64}
        for name in ("NO_CONTEXT", "LEXICAL", "SEMANTIC")
    ]
    paired_rag(conditions)
    conditions[1]["model_sha256"] = "c" * 64
    with pytest.raises(ContractError, match="UNPAIRED"):
        paired_rag(conditions)


def test_missing_approval_and_resealed_wrong_kind(request_data, tmp_path):
    with pytest.raises(ContractError):
        freeze(request_data, {}, tmp_path / "data" / "missing")
    out = tmp_path / "data" / "new"
    value = freeze(request_data, approval(request_data), out)
    value["approval"]["kind"] = "HUMAN_DECISION"
    from s39_p.storage import seal

    (out / "corpus.json").write_text(json.dumps(seal(value)))
    with pytest.raises(ContractError, match="FREEZE_NOT_AUTHORIZED"):
        reopen(out)


def test_read_only_inputs_and_changed_inventory(request_data, tmp_path):
    paths = [Path(r["path"]) for r in request_data["inventories"].values()]
    before = {str(p): p.read_bytes() for p in paths}
    out = tmp_path / "data" / "new"
    freeze(request_data, approval(request_data), out)
    assert {str(p): p.read_bytes() for p in paths} == before
    paths[0].write_text("{}")
    with pytest.raises(ContractError):
        reopen(out)


def test_transitive_reserved_through_ineligible_bridge(request_data):
    rows = request_data["candidates"]
    reserved = unseal(Path(request_data["inventories"]["R1"]["path"]))["members"][0]
    rows[0]["record"]["aliases"].extend([*reserved["aliases"], "doi:10.123/bridge"])
    rows[0]["revoked"] = True
    rows[1]["record"]["aliases"].append("doi:10.123/bridge")
    decisions = {d["id"]: d["reason"] for d in inspect(request_data)["decisions"]}
    assert decisions["item-1"] == "RESERVED_OR_RAG_COLLISION"


def test_exact_lookahead_avoids_artificial_quota_block(request_data, monkeypatch):
    # First article shares a group with the only remaining NEWS candidate.
    # There is another article candidate; a greedy first pick would block NEWS.
    import s51_a.corpus as module

    rows = request_data["candidates"]
    rows.append(row(30))
    rows[0]["record"]["aliases"].append("doi:10.123/shared")
    rows[1]["record"]["aliases"].append("doi:10.123/shared")
    monkeypatch.setattr(
        module, "ranking_key", lambda c, seed: (int(c.example_id.split("-")[1]), "")
    )
    result = inspect(request_data)
    assert result["status"] == "READY_FOR_FREEZE_REVIEW"
    assert "item-0" not in result["selected"]
    assert "item-1" in result["selected"]
    assert "item-30" in result["selected"]


def test_no_test_only_inventory_in_real_request(request_data):
    request_data["mode"] = "REAL_DOCUMENT"
    with pytest.raises(ContractError, match="INVENTORY_SCOPE_MISMATCH"):
        inspect(request_data)


def test_identity_hash_conflict(request_data):
    request_data["candidates"][0]["record"]["identity"]["raw_sha256"] = "0" * 64
    with pytest.raises(ContractError, match="IDENTITY_MISMATCH"):
        inspect(request_data)


def test_identical_text_with_distinct_document_ids(request_data):
    original = request_data["candidates"][0]
    request_data["candidates"][3] = row(3, original["raw"]["original_text"])
    result = inspect(request_data)
    assert result["status"] == "BLOCKED_QUOTAS"
    assert sum(d["reason"] == "RELATED_CANDIDATE_EXCLUDED" for d in result["decisions"]) == 1


def test_instruments_are_empty_and_unapproved():
    path = Path(__file__).resolve().parents[1] / "docs/s51-a-instruments-v1.json"
    value = json.loads(path.read_text())
    assert value["records"] == []
    assert value["execution_authorization"] is False
    assert value["proposal_not_approved"]["seed"] is None
    assert value["real_corpus_state"] == "NOT_CONSTITUTED"


def test_original_seven_exclusions_cannot_be_replaced(request_data):
    from s39_p.storage import seal

    ref = request_data["inventories"]["PROSPECTIVE_EXCLUSIONS"]
    path = Path(ref["path"])
    inventory = unseal(path)
    inventory["members"][0] = row(999)["record"]
    path.write_text(json.dumps(seal(inventory)))
    ref["sha256"] = fingerprint(inventory)
    with pytest.raises(ContractError, match="ORIGINAL_INVENTORY_MISMATCH"):
        inspect(request_data)
