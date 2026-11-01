"""Author fixtures only, phase decisions TEST_ONLY; no human approval fabricated."""

import sys
from concurrent.futures import ThreadPoolExecutor
from copy import deepcopy
from pathlib import Path
from unittest.mock import patch

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "extensions"))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "experimental"))
from governed_multi_query.workflow import (
    RESULT_SCHEMA,
    _compact_result,
    _expanded_result,
    plan,
    reopen,
    run,
)
from multi_query.segmentation import Policy
from s39_p.storage import hashes, save, seal, unseal
from s48.embedding import Encoder
from test_multi_query import tokenizer as tokenizer
from test_prospective_batch import approval
from test_prospective_batch import batch as batch
from test_prospective_batch import prospective as prospective

from aries.contracts import ContractError
from aries.extraction.workflow import file_hash


def execute(prospective, tokenizer):
    base, _, encoder, output = prospective
    target = plan(base)
    decision = approval(output.parent, target, "EXECUTE_SIMULATED")
    return target, decision, encoder, tokenizer, output


def test_integrated_reopen_without_execution(prospective, tokenizer):
    args = execute(prospective, tokenizer)
    with patch("s49.executor.LiveExecutor.invoke", side_effect=AssertionError("LIVE")):
        result = run(*args)
    assert len(result["documents"]) == 6
    assert result["real_generation_calls"] == 0
    assert result["documents"][4]["state"]["row"]["route"] == "STOP_ABSTAINED"
    assert result["documents"][5]["state"]["row"]["route"] == "STOP_IRRELEVANT"
    assert result["documents"][0]["state"]["row"]["priority"]["alert_authorized"] is False
    assert result["documents"][0]["state"]["retrieval"]["result"]["retrieved"]["queries"]
    with (
        patch.object(Encoder, "encode", side_effect=AssertionError("ENCODE")),
        patch("governed_multi_query.workflow.execute", side_effect=AssertionError("GRAPH")),
    ):
        assert reopen(args[-1], tokenizer) == result
        assert run(*args) == result


def test_compact_result_references_complete_records(prospective, tokenizer):
    args = execute(prospective, tokenizer)
    expanded = run(*args)
    output = args[-1]
    compact = unseal(output / "result.json")
    assert compact["schema"] == RESULT_SCHEMA
    assert "documents" not in compact
    assert [item["position"] for item in compact["records"]] == list(range(6))
    assert all(
        item["record_file"] == f"record-{item['position']}.json" for item in compact["records"]
    )
    assert all(
        item["record_file_sha256"] == file_hash(output / item["record_file"])
        for item in compact["records"]
    )
    assert (output / "result.json").stat().st_size < 1_048_576
    assert reopen(output, tokenizer) == expanded


def test_compact_projection_stays_bounded_above_incident_volume(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    output = tmp_path / "data" / "large-projection"
    output.mkdir(parents=True, mode=0o700)
    rows = []
    for position in range(6):
        row = {
            "position": position,
            "origin": "NEW_AUTHOR_FIXTURE",
            "snapshot_sha256": f"{position + 1}" * 64,
            "state": {
                "row": {
                    "route": "STOP_FAILURE",
                    "experimental": {
                        "classification": {"status": "FAILED", "fixture": "x" * 240_000}
                    },
                },
                "retrieval": {"status": "SUCCEEDED"},
            },
            "status": "FAILED",
            "logical_sha256": None,
            "provenance": "SIMULATED",
            "input_budgets": {"classification": {"code": "PASS"}},
        }
        save(output / f"record-{position}.json", row)
        rows.append(row)
    target = {"authored_fixture_plan": True}
    expanded = _expanded_result(target, rows)
    compact = _compact_result(target, rows, output)
    expanded_bytes = len(__import__("json").dumps(seal(expanded), indent=2).encode())
    save(output / "result.json", compact)
    assert expanded_bytes > 1_407_612
    assert (output / "result.json").stat().st_size < 1_048_576


def test_legacy_expanded_result_remains_readable(prospective, tokenizer):
    args = execute(prospective, tokenizer)
    expanded = run(*args)
    output = args[-1]
    (output / "result.json").write_text(__import__("json").dumps(seal(expanded)))
    receipt = unseal(output / "receipt.json")
    receipt["files"] = hashes(output, tuple(receipt["files"]))
    (output / "receipt.json").write_text(__import__("json").dumps(seal(receipt)))
    assert reopen(output, tokenizer) == expanded


@pytest.mark.parametrize("change", ["wrong_phase", "base_approval", "real", "transmit", "policy"])
def test_fail_before_claim(prospective, tokenizer, change):
    args = list(execute(prospective, tokenizer))
    target, decision, _, _, out = args
    if change == "wrong_phase":
        args[1] = approval(out.parent, target, "INDEX")
    elif change == "base_approval":
        args[1] = prospective[1]
    elif change == "real":
        # Negative contract check only; fixture text is never represented as real evidence.
        from prospective_batch.admission import Approval

        with pytest.raises(ContractError):
            Approval(decision.path, decision.sha256).check(
                target, "EXECUTE_SIMULATED", {"REAL_DOCUMENT"}
            )
        return
    elif change == "transmit":
        target["base"]["records"][0]["candidate"]["permissions"]["TRANSMIT"] = True
    else:
        target["policy"]["max_segments"] = 1000
    with pytest.raises(ContractError):
        run(*args)
    assert not out.exists()


def test_consumed_decision_cannot_authorize_changed_plan(prospective, tokenizer):
    args = list(execute(prospective, tokenizer))
    changed = deepcopy(args[0])
    changed["policy"]["top_k"] = 2
    changed["policy"]["max_hits"] = 2
    args[0] = changed
    with pytest.raises(ContractError, match="APPROVAL_BINDING_INVALID"):
        run(*args)
    assert not args[-1].exists()


@pytest.mark.parametrize("change", ["origin", "state", "usage", "missing", "extra"])
def test_reopen_tampering(prospective, tokenizer, change):
    args = execute(prospective, tokenizer)
    run(*args)
    out = args[-1]
    receipt = unseal(out / "receipt.json")
    row = unseal(out / "record-0.json")
    if change == "origin":
        row["origin"] = "REAL_DOCUMENT"
    elif change == "state":
        row["state"]["retrieval"]["result"]["retrieved"]["queries"][0]["segment"]["start"] = 9
    elif change == "usage":
        result = unseal(out / "result.json")
        result["real_generation_calls"] = 1
        (out / "result.json").write_text(__import__("json").dumps(seal(result)))
    elif change == "missing":
        (out / "record-0.json").unlink()
        with pytest.raises(ContractError):
            reopen(out, tokenizer)
        return
    else:
        save(out / "unexpected.json", {})
    (out / "record-0.json").write_text(__import__("json").dumps(seal(row)))
    receipt["files"] = hashes(out, tuple(receipt["files"]))
    (out / "receipt.json").write_text(__import__("json").dumps(seal(receipt)))
    with pytest.raises(ContractError):
        reopen(out, tokenizer)


@pytest.mark.parametrize("change", ["missing_position", "duplicate_position", "record_hash"])
def test_compact_projection_tampering(prospective, tokenizer, change):
    args = execute(prospective, tokenizer)
    run(*args)
    out = args[-1]
    result = unseal(out / "result.json")
    if change == "missing_position":
        result["records"].pop()
    elif change == "duplicate_position":
        result["records"][5]["position"] = 4
    else:
        result["records"][0]["record_file_sha256"] = "0" * 64
    (out / "result.json").write_text(__import__("json").dumps(seal(result)))
    receipt = unseal(out / "receipt.json")
    receipt["files"] = hashes(out, tuple(receipt["files"]))
    (out / "receipt.json").write_text(__import__("json").dumps(seal(receipt)))
    with pytest.raises(ContractError):
        reopen(out, tokenizer)


def test_concurrency_and_incomplete(prospective, tokenizer):
    args = execute(prospective, tokenizer)

    def attempt():
        try:
            return run(*args)
        except ContractError:
            return None

    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(lambda _: attempt(), range(2)))
    assert any(r is not None for r in results)
    assert reopen(args[-1], tokenizer)["real_generation_calls"] == 0
    (args[-1] / "receipt.json").unlink()
    with pytest.raises(ContractError):
        run(*args)


def test_bounded_failure_preserves_all_positions(prospective, tokenizer):
    base, _, encoder, output = prospective
    target = plan(deepcopy(base), Policy(max_characters=1))
    result = run(
        target, approval(output.parent, target, "EXECUTE_SIMULATED"), encoder, tokenizer, output
    )
    assert len(result["documents"]) == 6
    assert all(row["state"]["retrieval"]["status"] == "FAILED" for row in result["documents"])
    assert all(
        row["state"]["row"]["experimental"]["classification"]["status"] == "SKIPPED"
        for row in result["documents"]
    )


def test_editorial_scope_excludes_media_and_keeps_negation():
    from governed_multi_query.editorial import extract

    payload = b'<nav>Ignore</nav><div class="editorial"><p>Not resistant &amp; uncertain.</p><img src="private"><script>ignore()</script><p>Next.</p></div>'
    value = extract(payload, "class", "editorial")
    assert value["text"] == "Not resistant & uncertain.\nNext."
    with pytest.raises(ContractError):
        extract(payload + payload, "class", "editorial")
    with pytest.raises(ContractError):
        extract(payload, "id", "missing")
