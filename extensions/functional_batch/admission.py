"""Exact admissions and declared experiment isolation, before any ingestion."""

from collections import Counter
from typing import Any

from s48.governance import verify_snapshot
from s48.graph import validate_config
from s48.retrieval import verify_index

from aries.classification.contracts import digest, object_fields
from aries.contracts import ContractError
from aries.preprocessing.contracts import fingerprint

from . import SCHEMA

CATEGORIES = ("SCIENTIFIC_ARTICLE", "NEWS", "OFFICIAL_COMMUNICATION")
RESERVED = {"S51", "CALIBRATION_60", "HISTORICAL_FIXTURES_S47_S49"}
IDENTITY = {
    "document_id",
    "document_version",
    "source_id",
    "external_id",
    "raw_sha256",
    "prepared_sha256",
    "content_sha256",
    "duplicate_group",
}
ENTRY = {
    "admission_state",
    "snapshot",
    "identity",
    "category",
    "dataset",
    "origin",
    "decision",
    "reason",
    "allowed_fields",
    "display_fields",
    "rag_policy",
    "rights_reference",
    "settings",
}


def identity(snapshot: dict[str, Any], group: str) -> dict[str, Any]:
    doc = verify_snapshot(snapshot)
    raw = snapshot["grant"]["admission"]["raw"]
    return {
        "document_id": doc.source_document_id,
        "document_version": doc.source_document_version,
        "source_id": raw["source_id"],
        "external_id": raw["external_id"],
        "raw_sha256": doc.input_sha256,
        "prepared_sha256": doc.output_sha256,
        "content_sha256": doc.content_sha256,
        "duplicate_group": group,
    }


def validate_identity(value: dict[str, Any]) -> None:
    object_fields(value, IDENTITY)
    for key in ("document_id", "document_version", "source_id", "duplicate_group"):
        if not isinstance(value[key], str) or not value[key].strip():
            raise ContractError("IDENTITY_REQUIRED")
    if value["external_id"] is not None and (
        not isinstance(value["external_id"], str) or not value["external_id"].strip()
    ):
        raise ContractError("EXTERNAL_ID_INVALID")
    for key in ("raw_sha256", "prepared_sha256", "content_sha256"):
        if value[key] is not None:
            digest(value[key])
        elif key != "content_sha256":
            raise ContractError("HASH_REQUIRED")


def related(a: dict[str, Any], b: dict[str, Any]) -> bool:
    """Relations are not epidemiological events; versions remain distinct records."""
    return bool(
        a["document_id"] == b["document_id"]
        or (
            a["external_id"] is not None
            and (a["source_id"], a["external_id"]) == (b["source_id"], b["external_id"])
        )
        or any(
            a[k] is not None and a[k] == b[k]
            for k in ("raw_sha256", "prepared_sha256", "content_sha256", "duplicate_group")
        )
    )


def validate_entry(entry: dict[str, Any], dataset: str) -> None:
    object_fields(entry, ENTRY)
    validate_identity(entry["identity"])
    doc = verify_snapshot(entry["snapshot"])
    if identity(entry["snapshot"], entry["identity"]["duplicate_group"]) != entry["identity"]:
        raise ContractError("SNAPSHOT_IDENTITY_MISMATCH")
    admission = entry["snapshot"]["grant"]["admission"]
    if entry["rights_reference"] != fingerprint(admission["rights"]):
        raise ContractError("RIGHTS_REFERENCE_MISMATCH")
    if entry["dataset"] != dataset or entry["category"] not in CATEGORIES:
        raise ContractError("DATASET_OR_CATEGORY_INVALID")
    if entry["origin"] not in {"NEW_AUTHOR_FIXTURE", "REAL_DOCUMENT"}:
        raise ContractError("ORIGIN_INVALID")
    if (
        entry["decision"] not in {"INCLUDE", "EXCLUDE"}
        or not isinstance(entry["reason"], str)
        or not entry["reason"].strip()
    ):
        raise ContractError("ADMISSION_DECISION_REQUIRED")
    if (
        entry["admission_state"]
        != {"INCLUDE": "ADMITTED", "EXCLUDE": "EXCLUDED"}[entry["decision"]]
    ):
        raise ContractError("ADMISSION_STATE_MISMATCH")
    if entry["rag_policy"] not in {"QUERY_ONLY", "CONTEXT_AUTHORIZED"}:
        raise ContractError("RAG_POLICY_INVALID")
    for key in ("allowed_fields", "display_fields"):
        fields = entry[key]
        if (
            not isinstance(fields, list)
            or len(fields) != len(set(fields))
            or not set(fields) <= {"normalized_title", "prepared_text"}
        ):
            raise ContractError("FIELD_POLICY_INVALID")
    required = {k for k in ("normalized_title", "prepared_text") if getattr(doc, k)}
    if not required <= set(entry["allowed_fields"]):
        # Do not silently redact an input and change its prepared identity.
        raise ContractError("INPUT_FIELD_NOT_AUTHORIZED")
    if not set(entry["display_fields"]) <= set(entry["allowed_fields"]):
        raise ContractError("DISPLAY_FIELD_NOT_AUTHORIZED")
    validate_config(entry["settings"])
    if entry["settings"]["mode"] != "SIMULATED":
        raise ContractError("OFFLINE_MODE_REQUIRED")


def validate(manifest: dict[str, Any], index: dict[str, Any]) -> None:
    """Admit the exact private manifest. This is not a human approval or LIVE grant."""
    try:
        object_fields(
            manifest,
            {
                "schema",
                "batch_id",
                "purpose",
                "mode",
                "documents",
                "context",
                "reserved",
                "isolation",
                "index_sha256",
            },
        )
        if (
            manifest["schema"] != SCHEMA
            or manifest["mode"] != "TEST_ONLY"
            or manifest["purpose"] != "OFFLINE_FUNCTIONAL_ENGINEERING"
            or not isinstance(manifest["batch_id"], str)
            or not manifest["batch_id"].strip()
        ):
            raise ContractError("BATCH_SCOPE_INVALID")
        if manifest["isolation"] not in {"EXCLUDE_RELATED", "ALLOW_AUTHORIZED_CONTEXT"}:
            raise ContractError("ISOLATION_REQUIRED")
        docs, context = manifest["documents"], manifest["context"]
        if not isinstance(docs, list) or len(docs) != 6 or not isinstance(context, list):
            raise ContractError("SIX_DOCUMENT_PILOT_REQUIRED")
        if Counter(d["category"] for d in docs) != Counter({k: 2 for k in CATEGORIES}):
            raise ContractError("SOURCE_STRATA_MISMATCH")
        for entry in docs:
            validate_entry(entry, "TECHNICAL_PILOT")
        for entry in context:
            validate_entry(entry, "RAG_CONTEXT")
            if entry["decision"] != "INCLUDE" or entry["rag_policy"] != "CONTEXT_AUTHORIZED":
                raise ContractError("INDEX_ADMISSION_REQUIRED")
        verify_index(index)
        if manifest["index_sha256"] != index["index_sha256"]:
            raise ContractError("INDEX_HASH_MISMATCH")
        if sorted(fingerprint(e["snapshot"]) for e in context) != sorted(
            fingerprint(s) for s in index["sources"]
        ):
            raise ContractError("INDEX_MANIFEST_MISMATCH")
        inventories = manifest["reserved"]
        if not isinstance(inventories, dict) or set(inventories) != RESERVED:
            raise ContractError("RESERVED_INVENTORIES_REQUIRED")
        reserved = []
        for inventory in inventories.values():
            object_fields(inventory, {"evidence_reference", "members", "sha256"})
            if (
                not isinstance(inventory["evidence_reference"], str)
                or not inventory["evidence_reference"].strip()
                or not isinstance(inventory["members"], list)
                or fingerprint(inventory["members"]) != inventory["sha256"]
            ):
                raise ContractError("INVENTORY_INTEGRITY")
            for member in inventory["members"]:
                validate_identity(member)
            reserved.extend(inventory["members"])
        selected = [e for e in docs if e["decision"] == "INCLUDE"]
        for i, entry in enumerate(selected):
            if any(related(entry["identity"], e["identity"]) for e in selected[:i]):
                raise ContractError("PILOT_RELATED_DOCUMENT_COLLISION")
        for entry in [*selected, *context]:
            if any(related(entry["identity"], member) for member in reserved):
                raise ContractError("RESERVED_SET_COLLISION")
        for entry in selected:
            matches = [e for e in context if related(entry["identity"], e["identity"])]
            if matches and (
                manifest["isolation"] == "EXCLUDE_RELATED"
                or entry["rag_policy"] != "CONTEXT_AUTHORIZED"
            ):
                raise ContractError("QUERY_CONTEXT_COLLISION")
    except ContractError:
        raise
    except (KeyError, TypeError, ValueError, AttributeError) as error:
        raise ContractError("INVALID_BATCH_MANIFEST") from error
