"""Prospective composition uses authored fixtures only; no real execution."""

import json
from copy import deepcopy
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest
from governed_multi_query.manifest import (
    INVENTORY_SCHEMA,
    REQUIRED_USE,
    RIGHTS_SCHEMA,
    current_bundle_reference,
    current_context_reference,
    execution_base,
    manifest,
    reopen_manifest,
    rights_reference,
    rights_target,
    save_manifest,
)
from governed_multi_query.workflow import plan as governed_plan
from governed_multi_query.workflow import run as governed_run
from prospective_batch.admission import Approval
from prospective_batch.workflow import (
    build_context,
    context_plan,
    preparation_plan,
    prepare,
)
from s39_p.storage import save, seal, unseal
from test_functional_batch import batch as authored_batch
from test_multi_query import tokenizer as tokenizer
from test_prospective_batch import approval, candidate

from aries.contracts import ContractError
from aries.extraction.workflow import file_hash
from aries.preprocessing.contracts import fingerprint


def constituted(value):
    return {
        "schema": INVENTORY_SCHEMA,
        "state": "CONSTITUTED",
        "evidence_reference": value["evidence_reference"],
        "members": deepcopy(value["members"]),
        "sha256": value["sha256"],
    }


def identity(record):
    return rights_target(record, {"fixture": True})["identity"]


def reserved(manifest_value, records, context, *, s51_not_constituted=False):
    values = {name: constituted(value) for name, value in manifest_value["reserved"].items()}
    if s51_not_constituted:
        excluded = [identity(record) for record in [*records, *context]]
        values["S51"] = {
            "schema": INVENTORY_SCHEMA,
            "state": "NOT_CONSTITUTED",
            "evidence_reference": "TEST_ONLY responsible fixture declaration",
            "members": None,
            "excluded_identities": excluded,
            "exclusions_sha256": fingerprint(excluded),
            "future_check_commitment": "Check these exact exclusions when S51 is constituted",
            "reviewed_at": datetime.now(timezone.utc).isoformat(),
        }
    return values


def use_rights(root, record, reference, **changes):
    now = datetime.now(timezone.utc)
    value = {
        "schema": RIGHTS_SCHEMA,
        "target": rights_target(record, reference),
        "operations": deepcopy(REQUIRED_USE),
        "license_evidence": "Authored TEST_ONLY fixture rights evidence",
        "scope": "Exact authored fixture and prepared version",
        "purpose": "P0_B1_D_LOCAL_SIMULATED_TECHNICAL_PILOT",
        "valid_from": (now - timedelta(minutes=1)).isoformat(),
        "valid_until": (now + timedelta(hours=1)).isoformat(),
        "limitations": ["No LIVE", "No transmission", "No S50 display"],
        "decision": {
            "kind": "TEST_ONLY",
            "reviewer": "Authored fixture reviewer",
            "decision_reference": "TEST_ONLY regression only",
            "decided_at": (now - timedelta(minutes=2)).isoformat(),
        },
        "revoked": False,
    }
    for key, change in changes.items():
        if key == "target":
            value["target"] = change
        else:
            value[key] = change
    path = root / f"rights-{fingerprint(value)}.json"
    save(path, value)
    return rights_reference(path)


@pytest.fixture
def composed(tmp_path, monkeypatch):
    source, _, encoder, output = authored_batch.__wrapped__(tmp_path, monkeypatch)
    root = output.parent
    candidates = [candidate(entry) for entry in source["documents"]]
    # Exercise a later-use rights view without modifying the PREPARE record.
    candidates[2]["grant"]["admission"]["rights"]["may_display_internal"] = False
    candidates[2]["permissions"].update(EMBED=False, PROCESS_SIMULATED=False, DISPLAY=False)
    candidates[2]["display_fields"] = []
    bundles, records = [], []
    for number, positions in enumerate(([0, 1], [2, 3], [4, 5])):
        selected = [candidates[position] for position in positions]
        directory = root / f"bundle-{number}"
        result = prepare(
            selected,
            approval(root, preparation_plan(selected), "PREPARE"),
            directory,
        )
        bundles.append(current_bundle_reference(directory, list(positions)))
        records.extend(result["records"])
    contexts = [candidate(entry) for entry in source["context"]]
    context_prep = root / "context-prep"
    context_result = prepare(
        contexts,
        approval(root, preparation_plan(contexts), "PREPARE"),
        context_prep,
    )
    index = root / "context-index"
    build_context(
        context_prep,
        encoder,
        approval(root, context_plan(context_prep), "INDEX"),
        index,
    )
    context_reference = current_context_reference(index)
    rights = {"2": use_rights(root, records[2], bundles[1])}
    inventories = reserved(source, records, context_result["records"], s51_not_constituted=True)
    value = manifest("three-bundle-fixture", bundles, context_reference, rights, inventories)
    return value, encoder, output, root


def test_three_bundles_and_s51_not_constituted_are_valid(composed):
    value, _, _, _ = composed
    assert value["status"] == "READY_FOR_EXECUTION_PLAN"
    assert [r["candidate"]["category"] for r in value["records"]] == [
        "SCIENTIFIC_ARTICLE",
        "SCIENTIFIC_ARTICLE",
        "NEWS",
        "NEWS",
        "OFFICIAL_COMMUNICATION",
        "OFFICIAL_COMMUNICATION",
    ]
    assert value["reserved"]["S51"]["state"] == "NOT_CONSTITUTED"
    assert value["reserved"]["S51"]["members"] is None
    assert value["policies"]["primary_input"]["version"] == "governed-primary-input-v1"
    assert value["policies"]["a08_budget"]["version"] == "governed-a08-budget-v2"
    assert value["policies"]["agent_budget"]["version"] == "governed-agent-budget-v3"
    assert value["policies"]["multi_query"]["rrf_k"] == 60
    assert value["rights_lineage"][2]["kind"] == "PROSPECTIVE_USE_RIGHTS"
    assert (
        value["records"][2]["snapshot"]["prepared"]
        == unseal(Path(value["bundles"][1]["directory"]) / "result.json")["records"][0]["snapshot"][
            "prepared"
        ]
    )


def test_manifest_persists_and_reopens_without_processing(composed):
    value, _, output, _ = composed
    directory = output.parent / "manifest"
    assert save_manifest(value, directory) == value
    assert reopen_manifest(directory) == value


@pytest.mark.parametrize("change", ["missing", "duplicate", "receipt", "producer", "index"])
def test_composition_rejects_missing_duplicate_or_changed_sources(composed, change):
    value, _, _, _ = composed
    bundles = deepcopy(value["bundles"])
    context = deepcopy(value["context_reference"])
    if change == "missing":
        bundles[2]["positions"] = [4, 4]
    elif change == "duplicate":
        bundles[1]["positions"] = [1, 3]
    elif change == "receipt":
        bundles[0]["receipt_sha256"] = "0" * 64
    elif change == "producer":
        bundles[0]["producer_sha256"] = "0" * 64
    else:
        context["index_sha256"] = "0" * 64
    with pytest.raises(ContractError):
        manifest(value["batch_id"], bundles, context, {}, value["reserved"])


@pytest.mark.parametrize("change", ["missing", "expired", "revoked", "target", "transmit"])
def test_rights_are_exact_scoped_and_revocable(composed, change):
    value, _, _, root = composed
    bundles = value["bundles"]
    record = unseal(Path(bundles[1]["directory"]) / "result.json")["records"][0]
    rights = {}
    if change != "missing":
        modifications = {}
        if change == "expired":
            modifications["valid_until"] = "2000-01-01T00:00:00Z"
        elif change == "revoked":
            modifications["revoked"] = True
        elif change == "target":
            target = rights_target(record, bundles[1])
            target["prepared_sha256"] = "0" * 64
            modifications["target"] = target
        elif change == "transmit":
            operations = deepcopy(REQUIRED_USE)
            operations["TRANSMIT"] = True
            modifications["operations"] = operations
        rights["2"] = use_rights(root, record, bundles[1], **modifications)
    observed = manifest(
        value["batch_id"], bundles, value["context_reference"], rights, value["reserved"]
    )
    assert observed["status"] == "BLOCKED"
    assert observed["blockers"] == [{"position": 2, "code": observed["blockers"][0]["code"]}]
    with pytest.raises(ContractError, match="COMPOSED_MANIFEST_BLOCKED"):
        execution_base(observed)


def test_s51_not_constituted_requires_exact_future_exclusions(composed):
    value, _, _, _ = composed
    inventories = deepcopy(value["reserved"])
    inventories["S51"]["excluded_identities"].pop()
    inventories["S51"]["exclusions_sha256"] = fingerprint(inventories["S51"]["excluded_identities"])
    with pytest.raises(ContractError, match="S51_NOT_CONSTITUTED"):
        manifest(value["batch_id"], value["bundles"], value["context_reference"], {}, inventories)


def test_unresolved_historical_inventory_is_explicit_blocker(composed):
    value, _, _, root = composed
    evidence = root / "historical-inventory.json"
    save(evidence, {"status": "historical identities not normalized"})
    inventories = deepcopy(value["reserved"])
    inventories["CALIBRATION_60"] = {
        "schema": INVENTORY_SCHEMA,
        "state": "REFERENCE_ONLY",
        "evidence_reference": str(evidence),
        "evidence_sha256": file_hash(evidence),
        "members": None,
        "member_projection_status": "NOT_NORMALIZED",
        "future_check_commitment": "Normalize exact identities before execution",
    }
    observed = manifest(
        value["batch_id"],
        value["bundles"],
        value["context_reference"],
        {"2": {key: value["rights_lineage"][2][key] for key in ("path", "sha256")}},
        inventories,
    )
    assert observed["status"] == "BLOCKED"
    assert observed["blockers"] == [
        {
            "inventory": "CALIBRATION_60",
            "code": "CALIBRATION_60_INVENTORY_NOT_NORMALIZED",
        }
    ]


def test_related_group_still_fails_closed(composed):
    value, _, _, _ = composed
    first = Path(value["bundles"][0]["directory"])
    result = unseal(first / "result.json")
    result["records"][1]["candidate"]["duplicate_group"] = result["records"][0]["candidate"][
        "duplicate_group"
    ]
    # The source receipt is immutable; even resealing one file is insufficient.
    (first / "result.json").write_text(json.dumps(seal(result)))
    with pytest.raises(ContractError):
        manifest(
            value["batch_id"], value["bundles"], value["context_reference"], {}, value["reserved"]
        )


def test_governed_runner_still_requires_independent_execution_decision(composed, tokenizer):
    value, encoder, output, _ = composed
    target = governed_plan(execution_base(value))
    preparation = Path(value["bundles"][0]["directory"])
    old = unseal(preparation / "approval.json")
    with pytest.raises(ContractError, match="APPROVAL_BINDING"):
        governed_run(
            target,
            Approval(preparation / "approval.json", fingerprint(old)),
            encoder,
            tokenizer,
            output,
        )
    assert not output.exists()


def test_composed_execution_requires_exact_policies(composed):
    value, _, _, _ = composed
    base = execution_base(value)
    target = governed_plan(base)
    assert target["policy"] == base["policies"]["multi_query"]
    assert target["input_policy"] == base["policies"]["agent_budget"]
    changed = deepcopy(base)
    changed["policies"]["multi_query"]["rrf_k"] = 61
    with pytest.raises(ContractError):
        governed_plan(changed)
