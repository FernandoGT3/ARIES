"""Transition contract fixtures are author-created; no real artifact or agent execution."""

import json
import sys
from concurrent.futures import ThreadPoolExecutor
from copy import deepcopy
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import patch

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "extensions"))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "experimental"))
from governed_multi_query.transition import TEST_PROFILE, inputs, materialize, reference, reopen
from governed_multi_query.transition import transition_plan as make_transition
from prospective_batch.admission import Approval
from s39_p.storage import hashes, seal, unseal
from test_functional_batch import batch as batch
from test_prospective_batch import prospective as prospective

from aries.contracts import ContractError


@pytest.fixture
def transition(prospective):
    base, _, _, output = prospective
    root = output.parent
    archive = root / "test-source.tar.gz"
    archive.write_bytes(b"AUTHOR TEST SOURCE; NOT EXECUTABLE")
    archive.chmod(0o600)
    index = Path(base["context_receipt"]["directory"])
    context = Path(unseal(index / "plan.json")["preparation"]["directory"])
    query = Path(base["preparation"]["directory"])
    plan = make_transition(query, context, index, archive, profile=TEST_PROFILE)
    return plan, root / "transition"


def test_known_version_materializes_reopens_and_projects_without_execution(transition):
    plan, output = transition
    result = materialize(plan, output)
    assert result["status"] == "ELIGIBLE_FOR_PROSPECTIVE_COMPOSITION"
    assert result["execution_authorization"] is False
    assert reopen(output) == result
    projected = inputs(output)
    assert len(projected["records"]) == 6 and len(projected["context"]) == 1
    assert projected["index"]["index_sha256"]
    assert projected["execution_authorization"] is False
    assert reference(output)["receipt_sha256"]


@pytest.mark.parametrize("change", ["producer", "target", "profile", "archive"])
def test_unexpected_version_or_fingerprint_rejected(transition, change):
    plan, output = transition
    plan = deepcopy(plan)
    if change == "producer":
        plan["producer_software_sha256"] = "0" * 64
    elif change == "target":
        plan["target_software_sha256"] = "0" * 64
    elif change == "profile":
        plan["profile"] = "UNKNOWN"
    else:
        plan["source_archive"]["sha256"] = "0" * 64
    with pytest.raises(ContractError):
        materialize(plan, output)


def test_receipt_and_transition_proof_tampering_rejected(transition):
    plan, output = transition
    materialize(plan, output)
    (output / "proof.json").write_text("{}")
    with pytest.raises(ContractError):
        reopen(output)


def test_resigned_fake_proof_still_requires_original_verification(transition):
    plan, output = transition
    materialize(plan, output)
    proof = unseal(output / "proof.json")
    proof["historical"]["index"]["index_sha256"] = "0" * 64
    (output / "proof.json").write_text(json.dumps(seal(proof)))
    receipt = unseal(output / "receipt.json")
    receipt["files"] = hashes(output, tuple(receipt["files"]))
    (output / "receipt.json").write_text(json.dumps(seal(receipt)))
    with pytest.raises(ContractError, match="PROOF_MISMATCH"):
        reopen(output)


def test_altered_source_plan_rejected_even_if_receipt_resigned(transition):
    plan, output = transition
    query = Path(plan["artifacts"]["queries"]["directory"])
    source = unseal(query / "plan.json")
    source["candidates"][0]["reason"] += " changed"
    (query / "plan.json").write_text(json.dumps(seal(source)))
    receipt = unseal(query / "receipt.json")
    receipt["files"] = hashes(query, tuple(receipt["files"]))
    (query / "receipt.json").write_text(json.dumps(seal(receipt)))
    plan["artifacts"]["queries"]["receipt_sha256"] = __import__(
        "aries.extraction.workflow", fromlist=["file_hash"]
    ).file_hash(query / "receipt.json")
    with pytest.raises(ContractError):
        materialize(plan, output)


def test_revocation_is_fail_closed(transition):
    plan, output = transition
    materialize(plan, output)
    with pytest.raises(ContractError, match="RIGHTS_REVOKED"):
        reopen(output, revoked=True)


def test_expired_rights_are_rejected(transition):
    plan, output = transition

    class Future(datetime):
        @classmethod
        def now(cls, tz=None):
            value = datetime.now(timezone.utc) + timedelta(days=365)
            return value if tz is not None else value.replace(tzinfo=None)

    with patch("prospective_batch.admission.datetime", Future):
        with pytest.raises(ContractError):
            materialize(plan, output)


def test_wrong_index_and_other_document_binding_rejected(transition):
    plan, output = transition
    changed = deepcopy(plan)
    changed["artifacts"]["index"] = deepcopy(changed["artifacts"]["queries"])
    with pytest.raises(ContractError):
        materialize(changed, output)
    changed = deepcopy(plan)
    changed["artifacts"]["context"] = deepcopy(changed["artifacts"]["queries"])
    with pytest.raises(ContractError):
        materialize(changed, output)


def test_idempotent_concurrency_and_conflict(transition):
    plan, output = transition

    def attempt():
        try:
            return materialize(plan, output)
        except ContractError:
            return None

    with ThreadPoolExecutor(max_workers=2) as pool:
        values = list(pool.map(lambda _: attempt(), range(2)))
    assert any(value is not None for value in values)
    assert reopen(output)["execution_authorization"] is False
    changed = deepcopy(plan)
    changed["interfaces"]["isolation"] = "ALLOW_RELATED"
    with pytest.raises(ContractError):
        materialize(changed, output)


def test_transition_reference_cannot_act_as_phase_approval(transition):
    plan, output = transition
    materialize(plan, output)
    ref = reference(output)
    with pytest.raises(ContractError):
        Approval(Path(ref["directory"]) / "receipt.json", ref["receipt_sha256"]).check(
            {"not": "an execution plan"}, "EXECUTE_SIMULATED", {"NEW_AUTHOR_FIXTURE"}
        )
