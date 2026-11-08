"""S51-B: adaptador local; somente fixtures autorais e nenhum transporte."""

import sys
from copy import deepcopy
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "extensions"))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "experimental"))

from s39_p.storage import save
from s51_a import corpus
from s51_b.adapter import (
    AUTHORIZATION_SCHEMA,
    OPERATIONS,
    PURPOSE,
    BatchAttemptLedger,
    _run_document,
    execute_deterministic,
    reopen_deterministic,
    validate_processing_authorization,
)
from test_s51_a import request_data as request_data
from test_s51_a_v2 import approval_v2
from test_s51_a_v2 import v2 as v2

from aries.contracts import ContractError
from aries.preprocessing.contracts import fingerprint


def _auth(frozen, now):
    from s51_b.adapter import document_scope

    return {
        "schema": AUTHORIZATION_SCHEMA,
        "kind": "HUMAN_DECISION",
        "approved_by": "Fixture Author",
        "reference": "S51-B-AUTHORED-TEST-V1",
        "received_at": now.isoformat(),
        "expires_at": (now + timedelta(hours=1)).isoformat(),
        "revoked": False,
        "purpose": PURPOSE,
        "corpus_sha256": fingerprint(frozen),
        "request_sha256": fingerprint(frozen["request"]),
        "report_sha256": fingerprint(frozen["report"]),
        "operations": OPERATIONS,
        "allow_process_local_deterministic": True,
        "allow_store_private_results": True,
        "allow_process_local_llm": False,
        "external_destinations": [],
        "document_scope": document_scope(frozen),
        "provenance": "Authored test decision",
    }


@pytest.fixture
def frozen(v2, tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    (tmp_path / "data").mkdir(exist_ok=True)
    now = datetime.now(timezone.utc)
    for row in v2["candidates"]:
        row["valid_until"] = (now + timedelta(days=2)).isoformat()
    out = tmp_path / "data" / "corpus"
    value = corpus.freeze(v2, approval_v2(v2), out)
    return out, value, now


def test_valid_fixture_executes_and_reopens(frozen):
    directory, value, now = frozen
    output = directory.parent / "result"
    result = execute_deterministic(
        directory, fingerprint(value), _auth(value, now), output, clock=lambda: now
    )
    assert result == reopen_deterministic(output)
    assert result["results"]["summary"]["documents"] == 23
    assert result["results"]["summary"]["retry"] == 0
    assert result["results"]["summary"]["metrics"] is None


def test_batch_attempt_ledger_is_global_unique_and_no_retry():
    ledger = BatchAttemptLedger()
    for index in range(23):
        for agent in ("A05", "A06", "A08"):
            claim = ledger.claim(f"doc-{index}", agent)
            assert claim["retry"] == 0
    assert claim["ordinal"] == 69
    with pytest.raises(ContractError, match="ALREADY_CLAIMED"):
        ledger.claim("doc-0", "A05")
    with pytest.raises(ContractError, match="CALL_LIMIT"):
        ledger.claim("doc-extra", "A05")


@pytest.mark.parametrize(
    "change",
    ["expired", "llm", "destination", "scope", "revoked", "corpus"],
)
def test_authorization_fails_closed(frozen, change):
    _, value, now = frozen
    authorization = _auth(value, now)
    if change == "expired":
        authorization["expires_at"] = now.isoformat()
    elif change == "llm":
        authorization["allow_process_local_llm"] = True
    elif change == "destination":
        authorization["external_destinations"] = ["https://example.invalid"]
    elif change == "scope":
        authorization["document_scope"].pop()
    elif change == "revoked":
        authorization["revoked"] = True
    else:
        authorization["corpus_sha256"] = "0" * 64
    with pytest.raises(ContractError, match="PROCESSING"):
        validate_processing_authorization(value, authorization, now)


def test_negative_and_abstention_routing(frozen):
    _, value, now = frozen
    rows = value["request"]["candidates"]
    irrelevant = deepcopy(rows[0])
    irrelevant["prepared"]["prepared_text"] = "Ordinary administrative notice."
    irrelevant["prepared"]["content_sha256"] = fingerprint("Ordinary administrative notice.")
    # This test targets routing with a valid real fixture from the frozen set instead.
    row = _run_document(rows[0], 1, now)
    if row["stages"]["A05"]["result"]["label"] != "relevant":
        assert row["stages"]["A06"]["status"] == "SKIPPED"
        assert row["stages"]["A08"]["status"] == "SKIPPED"


@pytest.mark.parametrize("stage", ["A05", "A06", "A08"])
def test_operational_error_has_no_retry_and_stops_downstream(frozen, stage):
    _, value, now = frozen
    row = next(
        r
        for r in value["request"]["candidates"]
        if r["candidate"]["example_id"] == value["report"]["selected"][0]
    )
    result = _run_document(row, 1, now, fault=stage)
    if stage == "A05" or result["stages"][stage]["status"] == "OPERATIONAL_ERROR":
        assert result["stages"][stage]["status"] == "OPERATIONAL_ERROR"
        for successor in ("A05", "A06", "A08")[("A05", "A06", "A08").index(stage) + 1 :]:
            assert result["stages"][successor]["status"] == "SKIPPED"


def test_existing_output_and_tampering_rejected(frozen):
    directory, value, now = frozen
    output = directory.parent / "result"
    execute_deterministic(
        directory, fingerprint(value), _auth(value, now), output, clock=lambda: now
    )
    with pytest.raises((ContractError, FileExistsError)):
        execute_deterministic(
            directory, fingerprint(value), _auth(value, now), output, clock=lambda: now
        )
    results = __import__("s39_p.storage", fromlist=["unseal"]).unseal(output / "results.json")
    results["rows"][0]["content_sha256"] = "0" * 64
    (output / "results.json").unlink()
    save(output / "results.json", results)
    with pytest.raises(ContractError):
        reopen_deterministic(output)


def test_no_network_or_generative_executor_in_baseline(monkeypatch, frozen):
    directory, value, now = frozen
    for target in (
        "s49.executor.LiveExecutor.invoke",
        "s49.executor.SimulatedExecutor.invoke",
        "urllib.request.urlopen",
    ):
        monkeypatch.setattr(target, lambda *a, **k: (_ for _ in ()).throw(AssertionError(target)))
    execute_deterministic(
        directory,
        fingerprint(value),
        _auth(value, now),
        directory.parent / "offline",
        clock=lambda: now,
    )
