"""Individual transition fixtures are authored and never execute real documents."""

import json
from concurrent.futures import ThreadPoolExecutor
from copy import deepcopy
from datetime import datetime, timezone
from unittest.mock import patch

import pytest
from governed_multi_query.individual_transition import (
    TEST_PROFILE,
    individual_plan,
    inputs,
    materialize,
    reopen,
)
from governed_multi_query.manifest import (
    execution_base,
    individual_transition_bundle_reference,
    manifest,
)
from prospective_batch.admission import Approval
from prospective_batch.workflow import preparation_plan, prepare
from s39_p.storage import hashes, seal, unseal
from test_composed_manifest import composed as composed
from test_composed_manifest import identity, use_rights
from test_functional_batch import batch as batch
from test_prospective_batch import approval, candidate

from aries.contracts import ContractError
from aries.preprocessing.contracts import fingerprint


@pytest.fixture
def individual(batch):
    source, _, _, output = batch
    root = output.parent
    archive = root / "authored-source.tar.gz"
    archive.write_bytes(b"AUTHOR TEST SOURCE; NOT EXECUTABLE")
    archive.chmod(0o600)
    selected = [candidate(source["documents"][0])]
    prepared = root / "individual-prepared"
    prepare(selected, approval(root, preparation_plan(selected), "PREPARE"), prepared)
    plan = individual_plan(prepared, archive, profile=TEST_PROFILE)
    return plan, root / "individual-transition", prepared, archive


def test_individual_transition_materializes_reopens_and_never_authorizes(individual):
    plan, output, _, _ = individual
    result = materialize(plan, output)
    assert result["status"] == "ELIGIBLE_FOR_PROSPECTIVE_COMPOSITION"
    assert result["execution_authorization"] is False
    assert reopen(output) == result
    projected = inputs(output)
    assert len(projected["records"]) == 1
    assert projected["execution_authorization"] is False
    assert projected["producer_software_sha256"]
    assert projected["consumer_software_sha256"]


@pytest.mark.parametrize("change", ["producer", "profile", "archive", "receipt"])
def test_individual_transition_rejects_wrong_identity(individual, change):
    plan, output, _, _ = individual
    plan = deepcopy(plan)
    if change == "producer":
        plan["producer_software_sha256"] = "0" * 64
    elif change == "profile":
        plan["profile"] = "UNKNOWN"
    elif change == "archive":
        plan["source_archive"]["sha256"] = "0" * 64
    else:
        plan["artifact"]["receipt_sha256"] = "0" * 64
    with pytest.raises(ContractError):
        materialize(plan, output)


def test_source_archive_change_is_fail_closed(individual):
    plan, output, _, archive = individual
    archive.write_bytes(b"changed")
    with pytest.raises(ContractError, match="SOURCE_ARCHIVE_MISMATCH"):
        materialize(plan, output)


@pytest.mark.parametrize("name", ["plan.json", "approval.json", "result.json", "receipt.json"])
def test_original_artifact_change_is_fail_closed(individual, name):
    plan, output, prepared, _ = individual
    (prepared / name).write_text("{}")
    with pytest.raises(ContractError):
        materialize(plan, output)


def test_resigned_snapshot_change_is_still_rejected(individual):
    plan, output, prepared, _ = individual
    result = unseal(prepared / "result.json")
    result["records"][0]["snapshot"]["prepared"]["content_sha256"] = "0" * 64
    (prepared / "result.json").write_text(json.dumps(seal(result)))
    receipt = unseal(prepared / "receipt.json")
    receipt["files"] = hashes(prepared, tuple(receipt["files"]))
    (prepared / "receipt.json").write_text(json.dumps(seal(receipt)))
    plan["artifact"]["receipt_sha256"] = __import__(
        "aries.extraction.workflow", fromlist=["file_hash"]
    ).file_hash(prepared / "receipt.json")
    with pytest.raises(ContractError):
        materialize(plan, output)


def test_proof_missing_or_incomplete_is_rejected(individual):
    plan, output, _, _ = individual
    materialize(plan, output)
    (output / "proof.json").unlink()
    with pytest.raises(ContractError):
        reopen(output)


def test_consumer_change_keeps_producer_proof_but_revalidates_interfaces(individual):
    plan, output, _, _ = individual
    materialize(plan, output)
    with patch(
        "governed_multi_query.individual_transition.consumer_implementation",
        return_value={"files": {"future.py": "0" * 64}, "dependencies": {}},
    ):
        assert reopen(output)["status"] == "ELIGIBLE_FOR_PROSPECTIVE_COMPOSITION"
        assert inputs(output)["consumer_software_sha256"] != plan["producer_software_sha256"]


def test_transition_is_idempotent_and_cannot_be_used_as_approval(individual):
    plan, output, _, _ = individual

    def attempt():
        try:
            return materialize(plan, output)
        except ContractError:
            return None

    with ThreadPoolExecutor(max_workers=2) as pool:
        values = list(pool.map(lambda _: attempt(), range(2)))
    assert any(value is not None for value in values)
    with pytest.raises(ContractError):
        Approval(output / "receipt.json", fingerprint(unseal(output / "receipt.json"))).check(
            {"not": "an execution plan"}, "EXECUTE_SIMULATED", {"NEW_AUTHOR_FIXTURE"}
        )


def test_two_individual_transitions_compose_in_existing_six_positions(composed):
    value, _, _, root = composed
    archive = root / "individual-source.tar.gz"
    archive.write_bytes(b"AUTHOR TEST SOURCE; NOT EXECUTABLE")
    archive.chmod(0o600)
    references, records = [], []
    for position in (2, 3):
        candidate_value = deepcopy(value["records"][position]["candidate"])
        prepared = root / f"individual-prepared-{position}"
        prepare(
            [candidate_value],
            approval(root, preparation_plan([candidate_value]), "PREPARE"),
            prepared,
        )
        transition = root / f"individual-transition-{position}"
        materialize(individual_plan(prepared, archive, profile=TEST_PROFILE), transition)
        references.append(individual_transition_bundle_reference(transition, position))
        records.append(unseal(prepared / "result.json")["records"][0])
    bundles = [value["bundles"][0], *references, value["bundles"][2]]
    final_records = [value["records"][0], value["records"][1], *records, *value["records"][4:]]
    inventories = deepcopy(value["reserved"])
    excluded = [identity(record) for record in [*final_records, *value["context"]]]
    inventories["S51"].update(
        excluded_identities=excluded,
        exclusions_sha256=fingerprint(excluded),
        reviewed_at=datetime.now(timezone.utc).isoformat(),
    )
    rights = {"2": use_rights(root, records[0], references[0])}
    observed = manifest(
        "individual-transition-composition",
        bundles,
        value["context_reference"],
        rights,
        inventories,
    )
    assert observed["status"] == "READY_FOR_EXECUTION_PLAN"
    assert [reference["kind"] for reference in observed["bundles"]] == [
        "CURRENT_PREPARATION",
        "HISTORICAL_INDIVIDUAL_PREPARATION",
        "HISTORICAL_INDIVIDUAL_PREPARATION",
        "CURRENT_PREPARATION",
    ]
    assert execution_base(observed)["isolation"] == "EXCLUDE_RELATED"


def test_individual_reference_rejects_wrong_position_and_consumer(individual):
    plan, output, _, _ = individual
    materialize(plan, output)
    with pytest.raises(ContractError):
        individual_transition_bundle_reference(output, 6)
    reference = individual_transition_bundle_reference(output, 3)
    reference["consumer_sha256"] = "0" * 64
    with pytest.raises(ContractError, match="COMPOSITION_PRODUCER_MISMATCH"):
        from governed_multi_query.manifest import _load_bundle

        _load_bundle(reference)
    reference = individual_transition_bundle_reference(output, 3)
    reference["positions"] = [4]
    with pytest.raises(ContractError, match="COMPOSITION_PRODUCER_MISMATCH"):
        _load_bundle(reference)


def test_current_reference_does_not_accept_old_producer(individual):
    _, _, prepared, _ = individual
    plan = unseal(prepared / "plan.json")
    changed = deepcopy(plan)
    changed["software"] = {"files": {"old.py": "0" * 64}, "dependencies": {}}
    (prepared / "plan.json").write_text(json.dumps(seal(changed)))
    receipt = unseal(prepared / "receipt.json")
    receipt["files"] = hashes(prepared, tuple(receipt["files"]))
    (prepared / "receipt.json").write_text(json.dumps(seal(receipt)))
    from governed_multi_query.manifest import current_bundle_reference

    with pytest.raises(ContractError, match="PREPARATION_PLAN_MISMATCH"):
        current_bundle_reference(prepared, [3])
