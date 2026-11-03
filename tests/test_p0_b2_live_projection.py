"""P0-B2-T contracts: authored fixtures only; no network, LIVE or cloud."""

import os
import sys
from copy import deepcopy
from dataclasses import asdict
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import patch

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "extensions"))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "experimental"))

from multi_query.segmentation import Policy
from s39_p.storage import save
from s41_p.contracts import Limits
from s48.demo import authored
from s48.embedding import Encoder, descriptor
from s48.governance import verify_snapshot
from s48.graph import config
from s48.retrieval import build_index
from s49 import protocol
from s49.executor import LiveExecutor
from s49.live_projection import RIGHTS_SCHEMA, build
from s49.retrieval_strategy import configure
from s49.session import PURPOSE, GraphApproval, GraphWorkload, prepare
from s49.session import reopen as reopen_plan
from s49.token_preflight import Preflight, contract
from s49.token_preflight import validate as validate_token_contract
from s49.workflow import reopen, run

from aries.contracts import ContractError
from aries.preprocessing.contracts import fingerprint

ROOT = Path(__file__).resolve().parents[1]
TOKENIZER = Path(
    os.environ.get(
        "ARIES_S48_TOKENIZER",
        ROOT / "data/s48-model-minilm-1110a243/tokenizer.json",
    )
).resolve()


@pytest.fixture
def authored_env(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    (tmp_path / "data").mkdir()
    encoder = object.__new__(Encoder)
    encoder.identity = descriptor()

    def vectors(self, texts):
        import numpy as np

        result = []
        for number, _ in enumerate(texts, start=1):
            vector = np.zeros(384, dtype=np.float32)
            vector[0], vector[1] = 1, number / 100
            result.append((vector / np.linalg.norm(vector)).tolist())
        return result

    monkeypatch.setattr(Encoder, "encode", vectors)
    snapshot = authored(
        "Author fixture reports possible resistance. No confirmed outbreak was observed.",
        "p0-b2-author",
    )
    context = [authored("Author context about resistance and uncertainty.", "p0-b2-context")]
    index = build_index(context, encoder)
    return snapshot, index, encoder, tmp_path / "data/result"


@pytest.fixture
def portable_strategy_validation():
    """Isolate rights/authorization contracts from the private WordPiece artifact."""
    unsigned = {
        "schema": "test-only-portable-strategy-reference-v1",
        "scope": "RIGHTS_AND_AUTHORIZATION_CONTRACTS_ONLY",
    }
    strategy = {**unsigned, "sha256": fingerprint(unsigned)}
    with (
        patch("s49.live_projection.validate_strategy"),
        patch("s49.session.validate_retrieval_strategy"),
    ):
        yield strategy


def _configured_strategy(index, policy=None, *, tokenizer_path=None):
    """Run the pinned integration when present; absence alone is optional."""
    tokenizer_path = tokenizer_path or TOKENIZER
    if not tokenizer_path.exists():
        pytest.skip(f"pinned private tokenizer unavailable: {tokenizer_path}")
    return configure(tokenizer_path, index, policy)


def _right(artifact: str, destination: str, *, kind: str = "TEST_ONLY") -> dict:
    return {
        "schema": RIGHTS_SCHEMA,
        "artifact_sha256": artifact,
        "origin": "NEW_AUTHOR_FIXTURE",
        "kind": kind,
        "operations": {"PROCESS_LIVE": True, "TRANSMIT": True},
        "destination": destination,
        "valid_until": (datetime.now(timezone.utc) + timedelta(days=1)).isoformat(),
        "revoked": False,
        "decision_reference": "OFFLINE CONTRACT FIXTURE",
    }


def _limits() -> Limits:
    return Limits(
        3,
        2400,
        185,
        300,
        1,
        0.2,
        60000,
        (datetime.now(timezone.utc) + timedelta(minutes=40)).isoformat(),
        False,
    )


def test_multi_query_strategy_is_sealed_executed_and_replayed(authored_env):
    snapshot, index, encoder, output = authored_env
    strategy = _configured_strategy(index, Policy(max_segments=8))
    result = run(snapshot, index, encoder, output, retrieval_strategy=strategy)
    retrieved = result["state"]["retrieval"]["result"]["retrieved"]
    assert retrieved["schema"] == "p0-multi-query-v1"
    assert retrieved["index_sha256"] == index["index_sha256"]
    assert reopen(output) == result

    changed = deepcopy(strategy)
    changed["policy"]["rrf_k"] = 61
    with pytest.raises(ContractError):
        prepare(
            output.with_name("changed"),
            snapshot,
            index,
            config(),
            _limits(),
            retrieval_strategy=changed,
        )


def test_present_invalid_tokenizer_fails_instead_of_skipping(authored_env, tmp_path):
    _, index, _, _ = authored_env
    invalid = tmp_path / "invalid-tokenizer.json"
    invalid.write_text("{}")
    with pytest.raises(ContractError, match="TOKENIZER_ARTIFACT_MISMATCH"):
        _configured_strategy(index, tokenizer_path=invalid)


def test_governed_projection_binds_every_author_context_right(
    authored_env, portable_strategy_validation
):
    snapshot, index, _, output = authored_env
    strategy = portable_strategy_validation
    destination = "private-loopback-gpt-oss-20b"
    primary = _right(fingerprint(snapshot), destination)
    contexts = [_right(fingerprint(source), destination) for source in index["sources"]]
    projection = build(snapshot, index, strategy, primary, contexts, destination)
    assert projection["rights_kind"] == "TEST_ONLY"
    assert projection["execution_authorization"] is False
    assert len(projection["chunk_rights"]) == len(index["chunks"])

    sha = prepare(
        output.with_name("plan"),
        snapshot,
        index,
        {**config(), "mode": "LIVE"},
        _limits(),
        retrieval_strategy=strategy,
        live_projection=projection,
        token_preflight=contract({"name": "CONTROLLED_COUNTER"}, exact=False),
    )
    plan, _ = reopen_plan(output.with_name("plan"))
    assert fingerprint(plan) == sha and plan["live_projection"] == projection

    wrong = deepcopy(contexts)
    wrong[0]["destination"] = "other-endpoint"
    with pytest.raises(ContractError, match="P0_B2_LIVE_RIGHTS_REQUIRED"):
        build(snapshot, index, strategy, primary, wrong, destination)
    revoked = deepcopy(primary)
    revoked["revoked"] = True
    with pytest.raises(ContractError, match="P0_B2_LIVE_RIGHTS_REQUIRED"):
        build(snapshot, index, strategy, revoked, contexts, destination)
    changed_projection = deepcopy(projection)
    changed_projection["chunk_rights"][0]["rights_sha256"] = "0" * 64
    with pytest.raises(ContractError, match="P0_B2_PROJECTION_MISMATCH"):
        prepare(
            output.with_name("changed-projection"),
            snapshot,
            index,
            {**config(), "mode": "LIVE"},
            _limits(),
            retrieval_strategy=strategy,
            live_projection=changed_projection,
            token_preflight=contract({"name": "CONTROLLED_COUNTER"}, exact=False),
        )


def test_test_only_projection_cannot_cross_live_workload_boundary(
    authored_env, portable_strategy_validation
):
    snapshot, index, encoder, output = authored_env
    strategy = portable_strategy_validation
    destination = "private-loopback-gpt-oss-20b"
    projection = build(
        snapshot,
        index,
        strategy,
        _right(fingerprint(snapshot), destination),
        [_right(fingerprint(source), destination) for source in index["sources"]],
        destination,
    )
    plan_dir = output.with_name("plan")
    limits = _limits()
    sha = prepare(
        plan_dir,
        snapshot,
        index,
        {**config(), "mode": "LIVE"},
        limits,
        retrieval_strategy=strategy,
        live_projection=projection,
        token_preflight=contract({"name": "CONTROLLED_COUNTER"}, exact=False),
    )
    approval = plan_dir / "approval.json"
    save(
        approval,
        asdict(
            GraphApproval(
                "OFFLINE TEST ONLY",
                "TEST FIXTURE",
                sha,
                "LIVE",
                PURPOSE,
                limits.deadline_utc,
                False,
            )
        ),
    )
    workload = GraphWorkload(encoder, approval)
    with pytest.raises(ContractError, match="P0_B2_TEST_ONLY_CANNOT_AUTHORIZE_LIVE"):
        workload.execute(
            plan_dir,
            output,
            lambda: None,
            datetime.now(timezone.utc) + timedelta(minutes=10),
            Path("unused"),
        )
    assert workload.calls == 0 and not output.exists()


class _Counter:
    def __init__(self, *, exact: bool, count: int = 100) -> None:
        self.identity = {"name": "CONTROLLED_COUNTER"}
        self.exact = exact
        self.value = count

    def count(self, payload):
        return self.value


def test_token_preflight_is_exact_fail_closed_and_before_attempt(authored_env):
    snapshot, _, _, _ = authored_env
    doc = verify_snapshot(snapshot)
    request = protocol.request("classification", doc, {"chunks": []}, {})
    pending = Preflight(
        contract(_Counter(exact=False).identity, exact=False), _Counter(exact=False)
    )
    with pytest.raises(ContractError, match="S49_EXACT_TOKEN_PREFLIGHT_PENDING"):
        pending.check(protocol.http_payload(request, doc), 0)

    exact = Preflight(contract(_Counter(exact=True).identity, exact=True), _Counter(exact=True))
    executor = LiveExecutor(
        Path("unused"),
        lambda: None,
        timeout=185,
        max_calls=3,
        max_total_tokens=60000,
        token_preflight=exact,
    )
    with patch("s49.executor.attempt", side_effect=AssertionError("must not reach transport")):
        with pytest.raises(AssertionError, match="must not reach transport"):
            executor.invoke(request, doc)
    assert executor.calls == 1

    too_large = Preflight(
        contract(_Counter(exact=True, count=32000).identity, exact=True),
        _Counter(exact=True, count=32000),
    )
    with pytest.raises(ContractError, match="S49_CONTEXT_WINDOW_EXCEEDED"):
        too_large.check(protocol.http_payload(request, doc), 0)


@pytest.mark.parametrize("field", ["runtime_commit", "template", "model_sha256", "counter"])
def test_token_preflight_rejects_runtime_template_model_or_tokenizer_drift(field):
    value = contract({"name": "PINNED_TOKENIZER", "sha256": "a" * 64}, exact=True)
    changed = deepcopy(value)
    changed[field] = {"name": "OTHER"} if field == "counter" else "other"
    with pytest.raises(ContractError, match="S49_TOKEN_PREFLIGHT_CONTRACT_MISMATCH"):
        validate_token_contract(changed)

    with pytest.raises(ContractError, match="S49_TOKENIZER_IDENTITY_MISMATCH"):
        Preflight(value, _Counter(exact=True))


def test_historical_s49_plan_shape_remains_unchanged(authored_env):
    snapshot, index, _, output = authored_env
    prepare(output.with_name("historical"), snapshot, index, config(), _limits())
    plan, _ = reopen_plan(output.with_name("historical"))
    assert not {"retrieval_strategy", "live_projection", "token_preflight"} & set(plan)
