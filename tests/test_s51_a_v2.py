"""Política prospectiva fixa; somente fixtures autorais e armazenamento temporário."""

import hashlib
import json
import subprocess
import sys
from copy import deepcopy
from pathlib import Path
from types import ModuleType

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "extensions"))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "experimental"))

from s39_p.storage import seal, unseal
from s51_a import corpus
from test_s51_a import approval, row
from test_s51_a import request_data as request_data

from aries.contracts import ContractError
from aries.preprocessing.contracts import fingerprint


@pytest.fixture
def v2(request_data):
    request_data["schema"] = corpus.SCHEMA_V2
    request_data["policy"].update(
        version=corpus.POLICY_V2,
        seed="20261106",
        protocol_sha256=corpus.protocol_digest(corpus.SCHEMA_V2),
        quotas={"NEWS": 3, "SCIENTIFIC_ARTICLE": 10, "OFFICIAL_COMMUNICATION": 10},
    )
    news = [r for r in request_data["candidates"] if r["category"] == "NEWS"]
    request_data["candidates"] = [
        r for r in request_data["candidates"] if r["category"] != "NEWS" or r in news[:3]
    ]
    return request_data


def approval_v2(request):
    value = approval(request)
    value["schema"] = "s51-corpus-freeze-approval-v2"
    return value


def test_v2_complete_and_reopen(v2, tmp_path):
    report = corpus.inspect(v2)
    assert report["counts"] == v2["policy"]["quotas"]
    assert len(report["selected"]) == 23
    assert report["execution_authorization"] is False
    assert report["scientific_evaluation"] == "NOT_PERFORMED"
    out = tmp_path / "data" / "v2"
    value = corpus.freeze(v2, approval_v2(v2), out)
    assert corpus.reopen(out) == value
    assert value["schema"] == corpus.SCHEMA_V2
    assert value["producer"]["protocol"]["path"].endswith("-v2.md")


@pytest.mark.parametrize(
    "field,value",
    [
        ("quotas", {c: 10 for c in corpus.CATEGORIES}),
        ("quotas", {"NEWS": 2, "SCIENTIFIC_ARTICLE": 10, "OFFICIAL_COMMUNICATION": 10}),
        ("quotas", {"NEWS": 3.0, "SCIENTIFIC_ARTICLE": 10, "OFFICIAL_COMMUNICATION": 10}),
        ("version", "test-v1"),
        ("seed", "20261107"),
        ("seed", 20261106),
        ("languages", ["pt"]),
        ("start", "2026-08-01"),
        ("end", "2026-11-01"),
        ("protocol_sha256", corpus.protocol_hash()),
        ("sources", []),
        ("queries", []),
        ("selection_basis", "AFTER_PREDICTIONS"),
    ],
)
def test_v2_closed_policy(v2, field, value):
    v2["policy"][field] = value
    with pytest.raises(ContractError):
        corpus.inspect(v2)


def test_v1_still_rejects_23(request_data):
    request_data["policy"]["quotas"]["NEWS"] = 3
    with pytest.raises(ContractError, match="QUOTAS_INVALID"):
        corpus.inspect(request_data)


def test_v2_ranking_permutation(v2):
    v2["candidates"].extend(row(i) for i in range(30, 36))
    before = corpus.inspect(v2)
    v2["candidates"] = v2["candidates"][7:] + v2["candidates"][:7]
    after = corpus.inspect(v2)
    assert before["selected"] == after["selected"]
    assert before["decisions"] == after["decisions"]


def test_v2_exact_lookahead(v2, monkeypatch):
    rows = v2["candidates"]
    rows.extend([row(30)])  # Alternative article; NEWS has exactly three available.
    rows[0]["record"]["aliases"].append("doi:10.123/shared")
    rows[1]["record"]["aliases"].append("doi:10.123/shared")
    monkeypatch.setattr(corpus, "ranking_key", lambda c, seed: (int(c.example_id[5:]), ""))
    report = corpus.inspect(v2)
    assert report["status"] == "READY_FOR_FREEZE_REVIEW"
    assert report["counts"] == v2["policy"]["quotas"]
    assert "item-0" not in report["selected"]
    assert {"item-1", "item-30"} <= set(report["selected"])


def test_v2_transitive_groups(v2):
    rows = v2["candidates"]
    rows[0]["record"]["aliases"].append("doi:10.123/bridge")
    rows[1]["record"]["aliases"].extend(["doi:10.123/BRIDGE", "pmid:123"])
    rows[2]["record"]["aliases"].append("pmid:0123")
    report = corpus.inspect(v2)
    assert report["status"] == "BLOCKED_QUOTAS"
    assert sum(d["reason"] == "RELATED_CANDIDATE_EXCLUDED" for d in report["decisions"]) == 2


@pytest.mark.parametrize("defect", ["missing", "rights", "expired", "revoked"])
def test_v2_less_than_three_eligible_news_blocks_freeze(v2, tmp_path, defect):
    news = next(r for r in v2["candidates"] if r["category"] == "NEWS")
    if defect == "missing":
        v2["candidates"].remove(news)
    elif defect == "rights":
        del news["candidate"]["rights"]
    elif defect == "expired":
        news["valid_until"] = "2000-01-01T00:00:00Z"
    else:
        news["revoked"] = True
    report = corpus.inspect(v2)
    assert report["counts"]["NEWS"] == 2
    assert report["status"] == "BLOCKED_QUOTAS"
    with pytest.raises(ContractError, match="FREEZE_NOT_AUTHORIZED"):
        corpus.freeze(v2, approval_v2(v2), tmp_path / "data" / "blocked")
    assert not (tmp_path / "data" / "blocked").exists()


def test_v2_inventory_and_origin_gates(v2):
    original = deepcopy(v2)
    del v2["inventories"]["R1"]
    with pytest.raises(ContractError, match="INVENTORY_COVERAGE_REQUIRED"):
        corpus.inspect(v2)
    original["mode"] = "REAL_DOCUMENT"
    with pytest.raises(ContractError, match="INVENTORY_SCOPE_MISMATCH"):
        corpus.inspect(original)


def test_v2_reserved_collision_through_revoked_bridge(v2):
    reserved = unseal(Path(v2["inventories"]["R1"]["path"]))["members"][0]
    rows = v2["candidates"]
    rows[0]["record"]["aliases"].extend([*reserved["aliases"], "doi:10.123/bridge"])
    rows[0]["revoked"] = True
    rows[1]["record"]["aliases"].append("doi:10.123/bridge")
    report = corpus.inspect(v2)
    assert report["status"] == "BLOCKED_QUOTAS"
    assert next(d for d in report["decisions"] if d["id"] == "item-1")["reason"] == (
        "RESERVED_OR_RAG_COLLISION"
    )
    v2["inventories"]["R1"]["sha256"] = "0" * 64
    with pytest.raises(ContractError, match="INVENTORY_CHANGED"):
        corpus.inspect(v2)


def test_unknown_schema_rejected(v2):
    v2["schema"] = "s51-prospective-corpus-v3"
    with pytest.raises(ContractError, match="SCOPE_INVALID"):
        corpus.inspect(v2)


def test_approvals_cannot_cross_versions(v2, tmp_path):
    with pytest.raises(ContractError, match="FREEZE_NOT_AUTHORIZED"):
        corpus.freeze(v2, approval(v2), tmp_path / "data" / "wrong-v1")
    old = deepcopy(v2)
    old["schema"] = corpus.SCHEMA
    old["policy"].update(
        protocol_sha256=corpus.protocol_hash(), quotas={c: 10 for c in corpus.CATEGORIES}
    )
    old["candidates"] = [row(i) for i in range(30)]
    with pytest.raises(ContractError, match="FREEZE_NOT_AUTHORIZED"):
        corpus.freeze(old, approval_v2(old), tmp_path / "data" / "wrong-v2")


@pytest.mark.parametrize("part", ["schema", "request", "report", "approval", "protocol"])
def test_resealed_version_mix_rejected(v2, tmp_path, part):
    out = tmp_path / "data" / "v2"
    value = corpus.freeze(v2, approval_v2(v2), out)
    if part == "schema":
        value["schema"] = corpus.SCHEMA
    elif part == "protocol":
        value["producer"]["protocol"]["path"] = corpus.protocol_path(corpus.SCHEMA)
    else:
        value[part]["schema"] = (
            "s51-corpus-freeze-approval-v1" if part == "approval" else corpus.SCHEMA
        )
    (out / "corpus.json").write_text(json.dumps(seal(value)))
    with pytest.raises(ContractError):
        corpus.reopen(out)


def test_v2_historical_reopen_after_evolution(v2, tmp_path, monkeypatch):
    out = tmp_path / "data" / "v2"
    frozen = corpus.freeze(v2, approval_v2(v2), out)
    monkeypatch.setattr(corpus, "implementation", lambda: {"future.py": "e" * 64})
    monkeypatch.setattr(corpus, "protocol_digest", lambda schema: "f" * 64)
    assert corpus.reopen(out) == frozen


def test_actual_published_v1_producer_reopens_without_reinterpretation(request_data, tmp_path):
    # Read-only export of the published producer; no historical package is edited.
    root = Path(corpus.__file__).resolve().parents[2]
    exported = subprocess.run(
        ["git", "show", "46c149bb78c2a5a0db765715d8a25d5c5fcef0c8:extensions/s51_a/corpus.py"],
        cwd=root,
        capture_output=True,
    )
    if exported.returncode:
        pytest.skip("Published v1 producer unavailable in this checkout (e.g. shallow clone)")
    source = exported.stdout
    historical = ModuleType("historical_s51_v1")
    historical.__file__ = str(root / "extensions/s51_a/corpus.py")
    exec(compile(source, historical.__file__, "exec"), historical.__dict__)
    producer = corpus.implementation()
    producer["extensions/s51_a/corpus.py"] = hashlib.sha256(source).hexdigest()
    assert (
        fingerprint(producer) == "4f9d07fd67260839384162298ced7a5430e5a0ed3c43e0e293f2488825d283c5"
    )
    historical.implementation = lambda: producer
    old_report = historical.inspect(request_data)
    current_report = corpus.inspect(request_data)
    assert {k: v for k, v in old_report.items() if k != "software_sha256"} == {
        k: v for k, v in current_report.items() if k != "software_sha256"
    }
    a = approval(request_data)
    a["report_sha256"] = fingerprint(historical.inspect(request_data))
    out = tmp_path / "data" / "published-v1"
    frozen = historical.freeze(request_data, a, out)
    before = (out / "corpus.json").read_bytes()
    assert corpus.reopen(out) == frozen
    assert (out / "corpus.json").read_bytes() == before
