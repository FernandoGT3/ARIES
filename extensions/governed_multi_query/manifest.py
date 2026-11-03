"""Prospective composition of immutable PREPARE bundles and later-use rights.

This module creates no approval and performs no execution.  It can validate a
review draft or, only after every independent gate is satisfied, project the
same six records into the existing governed_multi_query runner.
"""

from __future__ import annotations

from collections import Counter
from copy import deepcopy
from dataclasses import asdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, cast

from functional_batch.admission import CATEGORIES, RESERVED, related, validate_identity
from multi_query.segmentation import Policy
from multi_query.workflow import implementation as multi_query_implementation
from prospective_batch.admission import boundary, validate_candidate
from prospective_batch.workflow import (
    reopen_context,
    reopen_preparation,
    validate_records,
)
from s39_p.storage import hashes, private, save, unseal
from s48.governance import verify_snapshot
from s48.retrieval import verify_index

from aries.annotation.rights import RightsRecord
from aries.classification.contracts import digest, instant_from_json, object_fields
from aries.contracts import ContractError, RawDocument
from aries.extraction.workflow import file_hash
from aries.preprocessing.contracts import fingerprint, raw_fingerprint

from . import individual_transition, transition
from .input_policy import A08Policy, AgentBudgetPolicy, InputPolicy, SummarySimulationPolicy

SCHEMA = "p0-composed-manifest-v1"
EXECUTION_SCHEMA = "p0-composed-execution-v1"
RIGHTS_SCHEMA = "p0-prospective-use-rights-v1"
REFERENCE_SCHEMA = "p0-preparation-reference-v1"
CONTEXT_SCHEMA = "p0-context-reference-v1"
INVENTORY_SCHEMA = "p0-reserved-inventory-v2"
REQUIRED_USE = {
    "EMBED_TEMPORARY_QUERY": True,
    "RETRIEVE_LOCAL_R1": True,
    "PROCESS_SIMULATED": True,
    "DISPLAY_INTERNAL_TECHNICAL": True,
    "INDEX_PERSISTENT_QUERY": False,
    "DISPLAY_S50": False,
    "TRANSMIT": False,
}
POLICIES = {
    "multi_query": asdict(Policy()),
    "primary_input": asdict(InputPolicy()),
    "a08_budget": asdict(A08Policy()),
    "agent_budget": asdict(AgentBudgetPolicy()),
    "simulated_summary": asdict(SummarySimulationPolicy()),
}


def implementation() -> dict[str, Any]:
    value = multi_query_implementation()
    root = Path(__file__).resolve().parents[2]
    for path in sorted(Path(__file__).parent.glob("*.py")):
        value["files"][str(path.relative_to(root))] = file_hash(path)
    return value


def _reference(directory: Path) -> dict[str, str]:
    directory = private(directory)
    return {"directory": str(directory), "receipt_sha256": file_hash(directory / "receipt.json")}


def current_bundle_reference(directory: Path, positions: list[int]) -> dict[str, Any]:
    """Bind one current producer bundle to declared final positions."""
    directory = private(directory)
    result = reopen_preparation(directory)
    plan = unseal(directory / "plan.json")
    if len(result["records"]) != len(positions):
        raise ContractError("COMPOSITION_POSITION_COUNT_MISMATCH")
    return {
        "schema": REFERENCE_SCHEMA,
        "kind": "CURRENT_PREPARATION",
        **_reference(directory),
        "producer_sha256": fingerprint(plan["software"]),
        "plan_sha256": fingerprint(plan),
        "approval_sha256": fingerprint(unseal(directory / "approval.json")),
        "records_sha256": fingerprint(result["records"]),
        "positions": positions,
    }


def transition_bundle_reference(directory: Path, positions: list[int]) -> dict[str, Any]:
    """Bind the query projection from an existing, immutable transition proof."""
    directory = private(directory)
    plan, proof = _stable_transition(directory)
    records = _transition_inputs(plan)[0]
    if len(records) != len(positions):
        raise ContractError("COMPOSITION_POSITION_COUNT_MISMATCH")
    return {
        "schema": REFERENCE_SCHEMA,
        "kind": "HISTORICAL_TRANSITION",
        **_reference(directory),
        "producer_sha256": plan["producer_software_sha256"],
        "plan_sha256": fingerprint(plan),
        "approval_sha256": fingerprint(proof["historical"]["preparations"][0]),
        "records_sha256": fingerprint(records),
        "positions": positions,
    }


def individual_transition_bundle_reference(directory: Path, position: int) -> dict[str, Any]:
    """Bind one old PREPARE through its own version-pinned verifier proof."""
    directory = private(directory)
    plan, proof, records = _stable_individual_transition(directory)
    if len(records) != 1 or not 0 <= position < 6:
        raise ContractError("COMPOSITION_POSITION_COUNT_MISMATCH")
    original_reference = _individual_original_reference(plan, proof, records, position)
    return {
        "schema": REFERENCE_SCHEMA,
        "kind": "HISTORICAL_INDIVIDUAL_PREPARATION",
        **_reference(directory),
        "producer_sha256": plan["producer_software_sha256"],
        "consumer_sha256": individual_transition.implementation_sha256(),
        "plan_sha256": fingerprint(plan),
        "approval_sha256": proof["historical"]["artifact"]["approval_sha256"],
        "proof_sha256": fingerprint(proof),
        "rights_source_reference_sha256": fingerprint(original_reference),
        "records_sha256": fingerprint(records),
        "positions": [position],
    }


def _individual_original_reference(
    plan: dict[str, Any],
    proof: dict[str, Any],
    records: list[dict[str, Any]],
    position: int,
) -> dict[str, Any]:
    """Reconstruct the exact PREPARE reference already bound by use rights."""
    historical = proof["historical"]["artifact"]
    return {
        "schema": REFERENCE_SCHEMA,
        "kind": "CURRENT_PREPARATION",
        "directory": plan["artifact"]["directory"],
        "receipt_sha256": plan["artifact"]["receipt_sha256"],
        "producer_sha256": plan["producer_software_sha256"],
        "plan_sha256": historical["plan_sha256"],
        "approval_sha256": historical["approval_sha256"],
        "records_sha256": fingerprint(records),
        "positions": [position],
    }


def current_context_reference(directory: Path) -> dict[str, Any]:
    directory = private(directory)
    value = reopen_context(directory)
    plan = unseal(directory / "plan.json")
    return {
        "schema": CONTEXT_SCHEMA,
        "kind": "CURRENT_CONTEXT",
        **_reference(directory),
        "producer_sha256": fingerprint(plan["software"]),
        "plan_sha256": fingerprint(plan),
        "approval_sha256": fingerprint(unseal(directory / "approval.json")),
        "context_sha256": fingerprint(plan["context"]),
        "index_sha256": value["index_sha256"],
        "index_result_sha256": fingerprint(value),
    }


def transition_context_reference(directory: Path) -> dict[str, Any]:
    directory = private(directory)
    plan, proof = _stable_transition(directory)
    _, context, index = _transition_inputs(plan)
    return {
        "schema": CONTEXT_SCHEMA,
        "kind": "HISTORICAL_TRANSITION",
        **_reference(directory),
        "producer_sha256": plan["producer_software_sha256"],
        "plan_sha256": fingerprint(plan),
        "approval_sha256": fingerprint(proof["historical"]["index"]),
        "context_sha256": fingerprint(context),
        "index_sha256": index["index_sha256"],
        "index_result_sha256": fingerprint(index),
    }


def _stable_transition(directory: Path) -> tuple[dict[str, Any], dict[str, Any]]:
    """Verify sealed evidence without pretending its old target is the new target."""
    names = ("plan.json", "proof.json", "result.json")
    if (
        any(path.is_symlink() for path in directory.rglob("*"))
        or {path.name for path in directory.iterdir()} != set(names) | {"receipt.json"}
        or unseal(directory / "receipt.json")
        != {"schema": transition.SCHEMA, "files": hashes(directory, names)}
    ):
        raise ContractError("TRANSITION_RECEIPT_MISMATCH")
    plan, proof, result = (unseal(directory / name) for name in names)
    object_fields(proof, {"historical", "interfaces"})
    observed = transition.historical_probe(Path(plan["source_archive"]["path"]), plan["artifacts"])
    if (
        proof["historical"] != observed
        or proof["historical"]["producer_software_sha256"] != plan["producer_software_sha256"]
        or result.get("schema") != transition.SCHEMA
        or result.get("plan_sha256") != fingerprint(plan)
        or result.get("proof_sha256") != fingerprint(proof)
        or result.get("status") != "ELIGIBLE_FOR_PROSPECTIVE_COMPOSITION"
        or result.get("execution_authorization") is not False
    ):
        raise ContractError("TRANSITION_PROOF_MISMATCH")
    records, context, index = _transition_inputs(plan)
    validate_records(records + context)
    verify_index(index)
    interfaces = proof["interfaces"]
    if (
        interfaces["records_sha256"] != fingerprint(records)
        or interfaces["context_sha256"] != fingerprint(context)
        or interfaces["index_result_sha256"] != fingerprint(index)
        or interfaces["execution_authorization"] is not False
    ):
        raise ContractError("TRANSITION_LINEAGE_MISMATCH")
    return plan, proof


def _stable_individual_transition(
    directory: Path,
) -> tuple[dict[str, Any], dict[str, Any], list[dict[str, Any]]]:
    individual_transition.reopen(directory)
    plan = unseal(directory / "plan.json")
    proof = unseal(directory / "proof.json")
    projected = individual_transition.inputs(directory)
    records = projected["records"]
    if (
        projected["execution_authorization"] is not False
        or projected["producer_software_sha256"] != plan["producer_software_sha256"]
        or len(records) != 1
    ):
        raise ContractError("INDIVIDUAL_TRANSITION_PROOF_MISMATCH")
    return plan, proof, records


def _transition_inputs(
    plan: dict[str, Any],
) -> tuple[list[dict[str, Any]], list[dict[str, Any]], dict[str, Any]]:
    artifacts = plan["artifacts"]
    for reference in artifacts.values():
        directory = private(Path(reference["directory"]))
        if file_hash(directory / "receipt.json") != reference["receipt_sha256"]:
            raise ContractError("TRANSITION_SOURCE_RECEIPT_CHANGED")
    return (
        unseal(Path(artifacts["queries"]["directory"]) / "result.json")["records"],
        unseal(Path(artifacts["context"]["directory"]) / "result.json")["records"],
        unseal(Path(artifacts["index"]["directory"]) / "index.json"),
    )


def _load_bundle(reference: dict[str, Any]) -> list[dict[str, Any]]:
    common_fields = {
        "schema",
        "kind",
        "directory",
        "receipt_sha256",
        "producer_sha256",
        "plan_sha256",
        "approval_sha256",
        "records_sha256",
        "positions",
    }
    if reference.get("kind") == "HISTORICAL_INDIVIDUAL_PREPARATION":
        object_fields(
            reference,
            common_fields | {"consumer_sha256", "proof_sha256", "rights_source_reference_sha256"},
        )
        digest(reference["consumer_sha256"])
        digest(reference["proof_sha256"])
        digest(reference["rights_source_reference_sha256"])
    else:
        object_fields(reference, common_fields)
    if reference["schema"] != REFERENCE_SCHEMA:
        raise ContractError("COMPOSITION_REFERENCE_INVALID")
    for value in (
        reference["receipt_sha256"],
        reference["producer_sha256"],
        reference["plan_sha256"],
        reference["approval_sha256"],
        reference["records_sha256"],
    ):
        digest(value)
    directory = private(Path(reference["directory"]))
    if file_hash(directory / "receipt.json") != reference["receipt_sha256"]:
        raise ContractError("COMPOSITION_RECEIPT_CHANGED")
    if reference["kind"] == "CURRENT_PREPARATION":
        result = reopen_preparation(directory)
        plan = unseal(directory / "plan.json")
        if (
            fingerprint(plan["software"]) != reference["producer_sha256"]
            or fingerprint(plan) != reference["plan_sha256"]
            or fingerprint(unseal(directory / "approval.json")) != reference["approval_sha256"]
        ):
            raise ContractError("COMPOSITION_PRODUCER_MISMATCH")
        records = result["records"]
    elif reference["kind"] == "HISTORICAL_TRANSITION":
        plan, proof = _stable_transition(directory)
        records = _transition_inputs(plan)[0]
        if (
            plan["producer_software_sha256"] != reference["producer_sha256"]
            or fingerprint(plan) != reference["plan_sha256"]
            or fingerprint(proof["historical"]["preparations"][0]) != reference["approval_sha256"]
        ):
            raise ContractError("COMPOSITION_PRODUCER_MISMATCH")
    elif reference["kind"] == "HISTORICAL_INDIVIDUAL_PREPARATION":
        plan, proof, records = _stable_individual_transition(directory)
        if (
            plan["producer_software_sha256"] != reference["producer_sha256"]
            or individual_transition.implementation_sha256() != reference["consumer_sha256"]
            or fingerprint(plan) != reference["plan_sha256"]
            or proof["historical"]["artifact"]["approval_sha256"] != reference["approval_sha256"]
            or fingerprint(proof) != reference["proof_sha256"]
            or fingerprint(
                _individual_original_reference(plan, proof, records, reference["positions"][0])
            )
            != reference["rights_source_reference_sha256"]
        ):
            raise ContractError("COMPOSITION_PRODUCER_MISMATCH")
    else:
        raise ContractError("COMPOSITION_REFERENCE_KIND")
    if fingerprint(records) != reference["records_sha256"]:
        raise ContractError("COMPOSITION_RECORDS_CHANGED")
    positions = reference["positions"]
    if (
        not isinstance(positions, list)
        or len(positions) != len(records)
        or any(type(position) is not int or not 0 <= position < 6 for position in positions)
    ):
        raise ContractError("COMPOSITION_POSITION_INVALID")
    return cast(list[dict[str, Any]], records)


def _load_context(reference: dict[str, Any]) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    object_fields(
        reference,
        {
            "schema",
            "kind",
            "directory",
            "receipt_sha256",
            "producer_sha256",
            "plan_sha256",
            "approval_sha256",
            "context_sha256",
            "index_sha256",
            "index_result_sha256",
        },
    )
    if reference["schema"] != CONTEXT_SCHEMA:
        raise ContractError("CONTEXT_REFERENCE_INVALID")
    for value in (
        reference["receipt_sha256"],
        reference["producer_sha256"],
        reference["plan_sha256"],
        reference["approval_sha256"],
        reference["context_sha256"],
        reference["index_sha256"],
        reference["index_result_sha256"],
    ):
        digest(value)
    directory = private(Path(reference["directory"]))
    if file_hash(directory / "receipt.json") != reference["receipt_sha256"]:
        raise ContractError("CONTEXT_RECEIPT_CHANGED")
    if reference["kind"] == "CURRENT_CONTEXT":
        index = reopen_context(directory)
        plan = unseal(directory / "plan.json")
        context = plan["context"]
        if (
            fingerprint(plan["software"]) != reference["producer_sha256"]
            or fingerprint(plan) != reference["plan_sha256"]
            or fingerprint(unseal(directory / "approval.json")) != reference["approval_sha256"]
        ):
            raise ContractError("CONTEXT_PRODUCER_MISMATCH")
    elif reference["kind"] == "HISTORICAL_TRANSITION":
        plan, proof = _stable_transition(directory)
        _, context, index = _transition_inputs(plan)
        if (
            plan["producer_software_sha256"] != reference["producer_sha256"]
            or fingerprint(plan) != reference["plan_sha256"]
            or fingerprint(proof["historical"]["index"]) != reference["approval_sha256"]
        ):
            raise ContractError("CONTEXT_PRODUCER_MISMATCH")
    else:
        raise ContractError("CONTEXT_REFERENCE_KIND")
    if (
        fingerprint(context) != reference["context_sha256"]
        or index["index_sha256"] != reference["index_sha256"]
        or fingerprint(index) != reference["index_result_sha256"]
    ):
        raise ContractError("CONTEXT_LINEAGE_MISMATCH")
    verify_index(index)
    if sorted(fingerprint(r["snapshot"]) for r in context) != sorted(
        fingerprint(source) for source in index["sources"]
    ):
        raise ContractError("INDEX_MANIFEST_MISMATCH")
    return context, index


def _identity(record: dict[str, Any]) -> dict[str, Any]:
    """Project identity after validate_records, without requiring display rights."""
    prepared = record["snapshot"]["prepared"]
    raw = record["candidate"]["grant"]["admission"]["raw"]
    return {
        "document_id": prepared["source_document_id"],
        "document_version": prepared["source_document_version"],
        "source_id": raw["source_id"],
        "external_id": raw["external_id"],
        "raw_sha256": prepared["input_sha256"],
        "prepared_sha256": prepared["output_sha256"],
        "content_sha256": prepared["content_sha256"],
        "duplicate_group": record["candidate"]["duplicate_group"],
    }


def rights_target(record: dict[str, Any], reference: dict[str, Any]) -> dict[str, Any]:
    validate_records([record])
    return {
        "schema": "p0-prospective-use-target-v1",
        "identity": _identity(record),
        "snapshot_sha256": fingerprint(record["snapshot"]),
        "prepared_sha256": record["snapshot"]["prepared"]["output_sha256"],
        "content_sha256": record["snapshot"]["prepared"]["content_sha256"],
        "original_rights_sha256": fingerprint(record["candidate"]["grant"]["admission"]["rights"]),
        "preparation_reference_sha256": reference.get(
            "rights_source_reference_sha256", fingerprint(reference)
        ),
    }


def rights_reference(path: Path) -> dict[str, str]:
    path = private(path)
    return {"path": str(path), "sha256": file_hash(path)}


def _use_rights(
    reference: dict[str, Any] | None,
    record: dict[str, Any],
    source_reference: dict[str, Any],
    *,
    active: bool,
) -> tuple[dict[str, Any], dict[str, Any]]:
    candidate = record["candidate"]
    original = RightsRecord.from_mapping(candidate["grant"]["admission"]["rights"])
    if (
        candidate["permissions"]["EMBED"] is True
        and candidate["permissions"]["PROCESS_SIMULATED"] is True
        and candidate["permissions"]["DISPLAY"] is True
        and candidate["permissions"]["TRANSMIT"] is False
        and original.may_store_internal is True
        and original.may_display_internal is True
    ):
        return deepcopy(record), {
            "kind": "PREPARATION_RIGHTS",
            "original_rights_sha256": fingerprint(candidate["grant"]["admission"]["rights"]),
        }
    if reference is None:
        raise ContractError("PROSPECTIVE_USE_RIGHTS_REQUIRED")
    object_fields(reference, {"path", "sha256"})
    digest(reference["sha256"])
    path = private(Path(reference["path"]))
    if file_hash(path) != reference["sha256"]:
        raise ContractError("PROSPECTIVE_RIGHTS_FILE_CHANGED")
    value = unseal(path)
    object_fields(
        value,
        {
            "schema",
            "target",
            "operations",
            "license_evidence",
            "scope",
            "purpose",
            "valid_from",
            "valid_until",
            "limitations",
            "decision",
            "revoked",
        },
    )
    target = rights_target(record, source_reference)
    decision = object_fields(
        value["decision"], {"kind", "reviewer", "decision_reference", "decided_at"}
    )
    now = datetime.now(timezone.utc)
    if (
        value["schema"] != RIGHTS_SCHEMA
        or value["target"] != target
        or value["operations"] != REQUIRED_USE
        or value["purpose"] != "P0_B1_D_LOCAL_SIMULATED_TECHNICAL_PILOT"
        or value["revoked"] is not False
        or not isinstance(value["license_evidence"], str)
        or not value["license_evidence"].strip()
        or not isinstance(value["scope"], str)
        or not value["scope"].strip()
        or not isinstance(value["limitations"], list)
        or not value["limitations"]
        or any(not isinstance(item, str) or not item.strip() for item in value["limitations"])
        or decision["kind"] not in {"TEST_ONLY", "HUMAN_DECISION"}
        or any(
            not isinstance(decision[name], str) or not decision[name].strip()
            for name in ("reviewer", "decision_reference")
        )
        or instant_from_json(value["valid_from"]) > instant_from_json(value["valid_until"])
        or instant_from_json(decision["decided_at"]) > instant_from_json(value["valid_from"])
        or (
            active
            and not instant_from_json(value["valid_from"])
            <= now
            < instant_from_json(value["valid_until"])
        )
        or (decision["kind"] == "TEST_ONLY" and candidate["origin"] != "NEW_AUTHOR_FIXTURE")
    ):
        raise ContractError("PROSPECTIVE_USE_RIGHTS_INVALID")
    derived = deepcopy(record)
    raw = derived["candidate"]["grant"]["admission"]["raw"]
    new_rights = RightsRecord(
        artifact_sha256=raw_fingerprint(RawDocument.from_mapping(raw)),
        may_display_internal=True,
        may_store_internal=True,
        may_redistribute=False,
        license_id=original.license_id,
        terms_reference=original.terms_reference,
        rights_evidence=value["license_evidence"],
        rights_checked_at=instant_from_json(value["valid_from"]),
        rights_notes="; ".join(value["limitations"]),
    ).to_mapping()
    admission = derived["candidate"]["grant"]["admission"]
    admission["rights"] = new_rights
    admission["authorization"] = decision["decision_reference"]
    admission["valid_until"] = value["valid_until"]
    derived["candidate"]["grant"]["authorization"] = decision["decision_reference"]
    derived["candidate"]["permissions"] = {
        **derived["candidate"]["permissions"],
        "EMBED": True,
        "PROCESS_SIMULATED": True,
        "DISPLAY": True,
        "TRANSMIT": False,
    }
    derived["candidate"]["display_fields"] = deepcopy(derived["candidate"]["allowed_fields"])
    # The immutable historical snapshot remains in its source bundle.  This is
    # a derived execution view with the exact same raw/prepared lineage and a
    # separately authorized grant.
    derived["snapshot"]["grant"] = deepcopy(derived["candidate"]["grant"])
    validate_candidate(derived["candidate"])
    if not verify_snapshot(derived["snapshot"]).matches_source(RawDocument.from_mapping(raw)):
        raise ContractError("PROSPECTIVE_RIGHTS_LINEAGE_MISMATCH")
    return derived, {"kind": "PROSPECTIVE_USE_RIGHTS", **deepcopy(reference)}


def _validate_inventory(
    name: str, value: dict[str, Any], identities: list[dict[str, Any]]
) -> tuple[list[dict[str, Any]], str | None]:
    if value.get("state") == "CONSTITUTED":
        object_fields(value, {"schema", "state", "evidence_reference", "members", "sha256"})
        if (
            value["schema"] != INVENTORY_SCHEMA
            or not isinstance(value["evidence_reference"], str)
            or not value["evidence_reference"].strip()
            or not isinstance(value["members"], list)
            or fingerprint(value["members"]) != value["sha256"]
        ):
            raise ContractError("INVENTORY_INTEGRITY")
        for member in value["members"]:
            validate_identity(member)
        return value["members"], None
    if name != "S51" and value.get("state") == "REFERENCE_ONLY":
        object_fields(
            value,
            {
                "schema",
                "state",
                "evidence_reference",
                "evidence_sha256",
                "members",
                "member_projection_status",
                "future_check_commitment",
            },
        )
        path = private(Path(value["evidence_reference"]))
        if (
            value["schema"] != INVENTORY_SCHEMA
            or value["members"] is not None
            or value["member_projection_status"] != "NOT_NORMALIZED"
            or file_hash(path) != value["evidence_sha256"]
            or not isinstance(value["future_check_commitment"], str)
            or not value["future_check_commitment"].strip()
        ):
            raise ContractError("INVENTORY_REFERENCE_INVALID")
        return [], f"{name}_INVENTORY_NOT_NORMALIZED"
    if name != "S51" or value.get("state") != "NOT_CONSTITUTED":
        raise ContractError("INVENTORY_STATE_INVALID")
    object_fields(
        value,
        {
            "schema",
            "state",
            "evidence_reference",
            "members",
            "excluded_identities",
            "exclusions_sha256",
            "future_check_commitment",
            "reviewed_at",
        },
    )
    if (
        value["schema"] != INVENTORY_SCHEMA
        or value["members"] is not None
        or not isinstance(value["evidence_reference"], str)
        or not value["evidence_reference"].strip()
        or not isinstance(value["future_check_commitment"], str)
        or not value["future_check_commitment"].strip()
        or fingerprint(value["excluded_identities"]) != value["exclusions_sha256"]
        or sorted(value["excluded_identities"], key=fingerprint)
        != sorted(identities, key=fingerprint)
    ):
        raise ContractError("S51_NOT_CONSTITUTED_INVALID")
    instant_from_json(value["reviewed_at"])
    return [], None


@boundary
def manifest(
    batch_id: str,
    bundles: list[dict[str, Any]],
    context_reference: dict[str, Any],
    rights: dict[str, dict[str, str]],
    reserved: dict[str, dict[str, Any]],
) -> dict[str, Any]:
    if not isinstance(batch_id, str) or not batch_id.strip() or not isinstance(bundles, list):
        raise ContractError("COMPOSITION_SCOPE_INVALID")
    slots: dict[int, tuple[dict[str, Any], dict[str, Any]]] = {}
    for reference in bundles:
        records = _load_bundle(reference)
        for position, record in zip(reference["positions"], records, strict=True):
            if position in slots:
                raise ContractError("COMPOSITION_DUPLICATE_POSITION")
            slots[position] = (record, reference)
    if set(slots) != set(range(6)):
        raise ContractError("COMPOSITION_MISSING_POSITION")
    context, index = _load_context(context_reference)
    source_records = [slots[position][0] for position in range(6)]
    validate_records(source_records + context)
    if Counter(r["candidate"]["category"] for r in source_records) != Counter(
        {category: 2 for category in CATEGORIES}
    ):
        raise ContractError("SIX_STRATIFIED_POSITIONS_REQUIRED")
    original_identities = [_identity(record) for record in source_records]
    context_identities = [_identity(record) for record in context]
    if any(
        related(current, previous)
        for position, current in enumerate(original_identities)
        for previous in original_identities[:position] + context_identities
    ):
        raise ContractError("RELATED_DOCUMENT_REQUIRES_SELECTION_REVIEW")
    if set(reserved) != RESERVED:
        raise ContractError("RESERVED_INVENTORIES_REQUIRED")
    reserved_members = []
    blockers: list[dict[str, Any]] = []
    all_identities = original_identities + context_identities
    for name in sorted(reserved):
        members, blocker = _validate_inventory(name, reserved[name], all_identities)
        reserved_members.extend(members)
        if blocker is not None:
            blockers.append({"inventory": name, "code": blocker})
    if any(related(current, member) for current in all_identities for member in reserved_members):
        raise ContractError("RESERVED_SET_COLLISION")
    effective, rights_lineage = [], []
    for position, (record, reference) in sorted(slots.items()):
        try:
            projected, lineage = _use_rights(
                rights.get(str(position)), record, reference, active=True
            )
        except ContractError as error:
            projected, lineage = (
                deepcopy(record),
                {
                    "kind": "BLOCKED",
                    "error": str(error),
                    "reference": deepcopy(rights.get(str(position))),
                },
            )
            blockers.append({"position": position, "code": str(error)})
        effective.append(projected)
        rights_lineage.append(lineage)
    value = {
        "schema": SCHEMA,
        "batch_id": batch_id,
        "status": "READY_FOR_EXECUTION_PLAN" if not blockers else "BLOCKED",
        "execution_authorization": False,
        "bundles": deepcopy(bundles),
        "context_reference": deepcopy(context_reference),
        "records": effective,
        "source_record_sha256": [fingerprint(record) for record in source_records],
        "rights_lineage": rights_lineage,
        "context": context,
        "index": index,
        "reserved": deepcopy(reserved),
        "isolation": "EXCLUDE_RELATED",
        "policies": deepcopy(POLICIES),
        "blockers": blockers,
        "software": implementation(),
    }
    _validate_shape(value)
    return value


def _validate_shape(value: dict[str, Any]) -> None:
    object_fields(
        value,
        {
            "schema",
            "batch_id",
            "status",
            "execution_authorization",
            "bundles",
            "context_reference",
            "records",
            "source_record_sha256",
            "rights_lineage",
            "context",
            "index",
            "reserved",
            "isolation",
            "policies",
            "blockers",
            "software",
        },
    )
    if (
        value["schema"] != SCHEMA
        or value["execution_authorization"] is not False
        or value["isolation"] != "EXCLUDE_RELATED"
        or value["policies"] != POLICIES
        or value["software"] != implementation()
    ):
        raise ContractError("COMPOSED_MANIFEST_IDENTITY")
    if value["status"] not in {"BLOCKED", "READY_FOR_EXECUTION_PLAN"}:
        raise ContractError("COMPOSED_MANIFEST_STATUS")


@boundary
def validate_manifest(value: dict[str, Any]) -> None:
    _validate_shape(value)
    rebuilt = manifest(
        value["batch_id"],
        value["bundles"],
        value["context_reference"],
        {
            str(position): (
                {key: lineage[key] for key in ("path", "sha256")}
                if lineage["kind"] == "PROSPECTIVE_USE_RIGHTS"
                else lineage["reference"]
            )
            for position, lineage in enumerate(value["rights_lineage"])
            if lineage["kind"] == "PROSPECTIVE_USE_RIGHTS"
            or (lineage["kind"] == "BLOCKED" and lineage["reference"] is not None)
        },
        value["reserved"],
    )
    if rebuilt != value:
        raise ContractError("COMPOSED_MANIFEST_CHANGED")


@boundary
def execution_base(value: dict[str, Any]) -> dict[str, Any]:
    validate_manifest(value)
    if value["status"] != "READY_FOR_EXECUTION_PLAN" or value["blockers"]:
        raise ContractError("COMPOSED_MANIFEST_BLOCKED")
    return {
        "schema": EXECUTION_SCHEMA,
        "batch_id": value["batch_id"],
        "mode": "SIMULATED",
        "records": deepcopy(value["records"]),
        "context": deepcopy(value["context"]),
        "index": deepcopy(value["index"]),
        "reserved": deepcopy(value["reserved"]),
        "isolation": "EXCLUDE_RELATED",
        "policies": deepcopy(value["policies"]),
        "software": implementation(),
        "manifest": deepcopy(value),
    }


@boundary
def validate_execution_base(value: dict[str, Any]) -> None:
    object_fields(
        value,
        {
            "schema",
            "batch_id",
            "mode",
            "records",
            "context",
            "index",
            "reserved",
            "isolation",
            "policies",
            "software",
            "manifest",
        },
    )
    if value != execution_base(value["manifest"]):
        raise ContractError("COMPOSED_EXECUTION_BASE_CHANGED")


def source_directories(value: dict[str, Any]) -> tuple[Path, ...]:
    paths = [Path(reference["directory"]) for reference in value["manifest"]["bundles"]]
    paths.append(Path(value["manifest"]["context_reference"]["directory"]))
    paths.extend(
        Path(lineage["path"])
        for lineage in value["manifest"]["rights_lineage"]
        if lineage["kind"] == "PROSPECTIVE_USE_RIGHTS"
    )
    return tuple(paths)


def save_manifest(value: dict[str, Any], output: Path) -> dict[str, Any]:
    """Persist a review manifest only; no approval or execution plan is emitted."""
    from s39_p.storage import create

    output = private(output)
    validate_manifest(value)
    create(
        output,
        source_directories(execution_base(value))
        if value["status"] == "READY_FOR_EXECUTION_PLAN"
        else (),
    )
    save(output / "manifest.json", value)
    save(
        output / "receipt.json",
        {"schema": SCHEMA, "files": {"manifest.json": file_hash(output / "manifest.json")}},
    )
    return reopen_manifest(output)


def reopen_manifest(output: Path) -> dict[str, Any]:
    output = private(output)
    if (
        any(path.is_symlink() for path in output.rglob("*"))
        or {path.name for path in output.iterdir()} != {"manifest.json", "receipt.json"}
        or unseal(output / "receipt.json")
        != {"schema": SCHEMA, "files": {"manifest.json": file_hash(output / "manifest.json")}}
    ):
        raise ContractError("COMPOSED_MANIFEST_RECEIPT_MISMATCH")
    value = unseal(output / "manifest.json")
    validate_manifest(value)
    return value
