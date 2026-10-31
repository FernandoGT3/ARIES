"""Author fixtures only, phase decisions TEST_ONLY; no human approval fabricated."""

import sys
from concurrent.futures import ThreadPoolExecutor
from copy import deepcopy
from pathlib import Path
from unittest.mock import patch

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "extensions"))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "experimental"))
from governed_multi_query.workflow import plan, reopen, run
from multi_query.segmentation import Policy
from s39_p.storage import hashes, save, seal, unseal
from s48.embedding import Encoder
from test_multi_query import tokenizer as tokenizer
from test_prospective_batch import approval
from test_prospective_batch import batch as batch
from test_prospective_batch import prospective as prospective

from aries.contracts import ContractError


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
