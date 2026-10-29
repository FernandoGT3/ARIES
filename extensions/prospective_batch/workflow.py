"""Local two-phase composition; all agents and validators remain historical."""

from collections import Counter
from copy import deepcopy
from pathlib import Path
from typing import Any, cast

from functional_batch.admission import (
    CATEGORIES,
    RESERVED,
    identity,
    related,
    validate_entry,
    validate_identity,
)
from functional_batch.workflow import SnapshotCollector, files
from functional_batch.workflow import implementation as previous_software
from functional_batch.workflow import project as project_item
from s39_p.storage import create, hashes, private, save, unseal
from s48.embedding import Encoder, descriptor
from s48.retrieval import build_index, verify_index
from s49.workflow import run as run_graph

from aries.classification.contracts import object_fields
from aries.collection import CollectionRequest
from aries.contracts import ContractError, ExecutionStatus
from aries.extraction.workflow import file_hash
from aries.ingestion import ingest
from aries.persistence.prepared_sqlite import SQLitePreparedDocumentRepository
from aries.persistence.sqlite import SQLiteDocumentRepository
from aries.preprocessing import PreparedDocument
from aries.preprocessing.contracts import fingerprint
from aries.preprocessing.service import PreparationService

from . import SCHEMA
from .admission import Approval, boundary, require, validate_candidate


def implementation() -> dict[str, Any]:
    value = previous_software()
    root = Path(__file__).resolve().parents[2]
    for path in sorted(Path(__file__).parent.glob("*.py")):
        value["files"][str(path.relative_to(root))] = file_hash(path)
    return value


def finish(output: Path) -> None:
    save(output / "receipt.json", {"schema": SCHEMA, "files": hashes(output, files(output))})


def checked(output: Path) -> Path:
    output = private(output)
    if any(p.is_symlink() for p in output.rglob("*")):
        raise ContractError("UNSAFE_PATH")
    if unseal(output / "receipt.json") != {
        "schema": SCHEMA,
        "files": hashes(output, files(output)),
    }:
        raise ContractError("PROSPECTIVE_RECEIPT_MISMATCH")
    return output


@boundary
def preparation_plan(candidates: list[dict[str, Any]]) -> dict[str, Any]:
    if not isinstance(candidates, list) or not 0 <= len(candidates) <= 12:
        raise ContractError("BOUNDED_CANDIDATES_REQUIRED")
    for candidate in candidates:
        validate_candidate(candidate)
        if candidate["decision"] == "INCLUDE":
            require(candidate, "USE_SNAPSHOT", "PREPARE")
    return {
        "schema": "p0-preparation-v1",
        "candidates": deepcopy(candidates),
        "software": implementation(),
    }


@boundary
def prepare(candidates: list[dict[str, Any]], approval: Approval, output: Path) -> dict[str, Any]:
    """Use existing snapshots only: no remote acquisition or new collector transport."""
    plan = preparation_plan(candidates)
    origins = {c["origin"] for c in candidates}
    decision = approval.check(plan, "PREPARE", origins)
    output = private(output)
    if output.exists():
        result = reopen_preparation(output)
        if unseal(output / "plan.json") != plan:
            raise ContractError("PREPARATION_PLAN_CONFLICT")
        return result
    create(output, (approval.path.parent,))
    save(output / "plan.json", plan)
    save(output / "approval.json", decision)
    records = []
    with (
        SQLiteDocumentRepository(output / "raw.sqlite") as raw_repo,
        SQLitePreparedDocumentRepository(output / "prepared.sqlite") as prepared_repo,
    ):
        service = PreparationService(raw_repo, prepared_repo)
        for candidate in plan["candidates"]:
            approval.check(plan, "PREPARE", origins)
            raw = validate_candidate(candidate)
            record: dict[str, Any] = {
                "candidate": candidate,
                "snapshot": None,
                "ingestion": None,
                "preparation": None,
                "status": "EXCLUDED",
                "error": None,
            }
            if candidate["decision"] == "INCLUDE":
                require(candidate, "USE_SNAPSHOT", "PREPARE")
                ingestion = ingest(
                    SnapshotCollector(raw), CollectionRequest("admitted-snapshot", 1), raw_repo
                )
                record["ingestion"] = ingestion.to_mapping()
                record["status"], record["error"] = "INGESTION_FAILED", "INGESTION_FAILED"
                if not ingestion.execution.error_count:
                    prepared = service.prepare(raw.document_id, raw.document_version)
                    record["preparation"] = prepared.to_mapping()
                    record["status"], record["error"] = "PREPARATION_FAILED", "PREPARATION_FAILED"
                    if prepared.document is not None:
                        record.update(
                            status="PREPARED",
                            error=None,
                            snapshot={
                                "grant": candidate["grant"],
                                "prepared": prepared.document.to_mapping(),
                            },
                        )
            records.append(record)
    save(output / "result.json", {"records": records})
    finish(output)
    return reopen_preparation(output)


def entry(record: dict[str, Any], dataset: str) -> dict[str, Any]:
    candidate, snapshot = record["candidate"], record["snapshot"]
    return {
        "admission_state": "ADMITTED",
        "snapshot": snapshot,
        "identity": identity(snapshot, candidate["duplicate_group"]),
        "category": candidate["category"],
        "dataset": dataset,
        "origin": candidate["origin"],
        "decision": "INCLUDE",
        "reason": candidate["reason"],
        "allowed_fields": candidate["allowed_fields"],
        "display_fields": candidate["display_fields"],
        "rag_policy": candidate["rag_policy"],
        "rights_reference": fingerprint(candidate["grant"]["admission"]["rights"]),
        "settings": candidate["settings"],
    }


@boundary
def validate_records(records: list[dict[str, Any]]) -> None:
    if not isinstance(records, list):
        raise ContractError("RECORD_LIST_REQUIRED")
    for record in records:
        object_fields(
            record, {"candidate", "snapshot", "ingestion", "preparation", "status", "error"}
        )
        candidate = record["candidate"]
        raw = validate_candidate(candidate)
        status = record["status"]
        if status not in {"EXCLUDED", "INGESTION_FAILED", "PREPARATION_FAILED", "PREPARED"}:
            raise ContractError("PREPARATION_STATUS_INVALID")
        if (candidate["decision"] == "EXCLUDE") != (status == "EXCLUDED"):
            raise ContractError("EXCLUSION_MISMATCH")
        if status == "PREPARED":
            prepared = PreparedDocument.from_mapping(record["snapshot"]["prepared"])
            if not prepared.matches_source(raw):
                raise ContractError("PREPARATION_LINEAGE_MISMATCH")
            doc = record["snapshot"]["prepared"]
            receipt = record["preparation"]
            if (
                record["snapshot"]["grant"] != candidate["grant"]
                or doc["source_document_id"] != raw.document_id
                or receipt["prepared_id"] != doc["prepared_id"]
                or receipt["output_sha256"] != doc["output_sha256"]
                or record["error"] is not None
            ):
                raise ContractError("PREPARATION_LINEAGE_MISMATCH")
        elif record["snapshot"] is not None:
            raise ContractError("FAILED_PREPARATION_HAS_SNAPSHOT")
        if status == "EXCLUDED":
            if any(
                record[k] is not None for k in ("snapshot", "ingestion", "preparation", "error")
            ):
                raise ContractError("EXCLUDED_RECORD_INVALID")
        else:
            ingestion = record["ingestion"]
            if (status == "INGESTION_FAILED") != bool(ingestion["error_count"]):
                raise ContractError("INGESTION_STATUS_MISMATCH")
            if status != "INGESTION_FAILED":
                receipt = record["preparation"]
                if (receipt["requested_document_id"], receipt["requested_document_version"]) != (
                    raw.document_id,
                    raw.document_version,
                ):
                    raise ContractError("PREPARATION_IDENTITY_MISMATCH")
                if (status == "PREPARED") != (receipt["status"] == ExecutionStatus.SUCCEEDED):
                    raise ContractError("PREPARATION_STATUS_MISMATCH")
            if status.endswith("FAILED") and record["error"] != status:
                raise ContractError("PREPARATION_ERROR_MISMATCH")


@boundary
def reopen_preparation(output: Path, *, revoked: bool = False) -> dict[str, Any]:
    if revoked:
        raise ContractError("RIGHTS_REVOKED")
    output = checked(output)
    plan, result = unseal(output / "plan.json"), unseal(output / "result.json")
    if (
        plan != preparation_plan(plan["candidates"])
        or [r["candidate"] for r in result["records"]] != plan["candidates"]
    ):
        raise ContractError("PREPARATION_PLAN_MISMATCH")
    validate_records(result["records"])
    decision = unseal(output / "approval.json")
    Approval(output / "approval.json", fingerprint(decision)).check(
        plan, "PREPARE", {c["origin"] for c in plan["candidates"]}, active=False
    )
    return result


@boundary
def index_plan(context: list[dict[str, Any]]) -> dict[str, Any]:
    validate_records(context)
    if any(r["status"] != "PREPARED" for r in context):
        raise ContractError("PREPARED_CONTEXT_REQUIRED")
    for record in context:
        require(record["candidate"], "EMBED")
        validate_entry(entry(record, "RAG_CONTEXT"), "RAG_CONTEXT")
        if record["candidate"]["rag_policy"] != "CONTEXT_AUTHORIZED":
            raise ContractError("CONTEXT_PERMISSION_REQUIRED")
    return {"schema": "p0-index-v1", "context": deepcopy(context), "software": implementation()}


@boundary
def preparation_reference(directory: Path) -> dict[str, str]:
    directory = private(directory)
    reopen_preparation(directory)
    return {"directory": str(directory), "receipt_sha256": file_hash(directory / "receipt.json")}


@boundary
def resolve_preparation(reference: dict[str, str]) -> list[dict[str, Any]]:
    object_fields(reference, {"directory", "receipt_sha256"})
    directory = private(Path(reference["directory"]))
    if file_hash(directory / "receipt.json") != reference["receipt_sha256"]:
        raise ContractError("PREPARATION_RECEIPT_CHANGED")
    return cast(list[dict[str, Any]], reopen_preparation(directory)["records"])


@boundary
def context_plan(preparation: Path) -> dict[str, Any]:
    reference = preparation_reference(preparation)
    plan = index_plan(resolve_preparation(reference))
    return {**plan, "preparation": reference}


@boundary
def build_context(
    preparation: Path, encoder: Encoder, approval: Approval, output: Path
) -> dict[str, Any]:
    plan = context_plan(preparation)
    if encoder.identity != descriptor():
        raise ContractError("MODEL_IDENTITY_MISMATCH")
    context = plan["context"]
    origins = {r["candidate"]["origin"] for r in context}
    approval.check(plan, "INDEX", origins)
    output = private(output)
    if output.exists():
        result = reopen_context(output)
        if unseal(output / "plan.json") != plan:
            raise ContractError("INDEX_PLAN_CONFLICT")
        return result
    create(output, (preparation, approval.path.parent))
    save(output / "plan.json", plan)
    save(output / "approval.json", approval.check(plan, "INDEX", origins))
    result = build_index([r["snapshot"] for r in context], encoder)
    approval.check(plan, "INDEX", origins)
    save(output / "index.json", result)
    finish(output)
    return reopen_context(output)


@boundary
def reopen_context(output: Path) -> dict[str, Any]:
    output = checked(output)
    plan = unseal(output / "plan.json")
    context = resolve_preparation(plan["preparation"])
    if plan != {**index_plan(context), "preparation": plan["preparation"]}:
        raise ContractError("INDEX_PLAN_MISMATCH")
    decision = unseal(output / "approval.json")
    Approval(output / "approval.json", fingerprint(decision)).check(
        plan, "INDEX", {r["candidate"]["origin"] for r in context}, active=False
    )
    result = unseal(output / "index.json")
    verify_index(result)
    if result["sources"] != sorted([r["snapshot"] for r in context], key=fingerprint):
        raise ContractError("INDEX_SOURCE_MISMATCH")
    return result


@boundary
def execution_plan(
    batch_id: str, preparation: Path, context_directory: Path, reserved: dict[str, Any]
) -> dict[str, Any]:
    reference = preparation_reference(preparation)
    records = resolve_preparation(reference)
    index = reopen_context(context_directory)
    context = unseal(private(context_directory) / "plan.json")["context"]
    plan = {
        "schema": SCHEMA,
        "batch_id": batch_id,
        "mode": "SIMULATED",
        "records": deepcopy(records),
        "context": deepcopy(context),
        "index": deepcopy(index),
        "reserved": deepcopy(reserved),
        "isolation": "EXCLUDE_RELATED",
        "software": implementation(),
        "preparation": reference,
        "context_receipt": {
            "directory": str(private(context_directory)),
            "receipt_sha256": file_hash(private(context_directory) / "receipt.json"),
        },
    }
    validate_plan(plan)
    return plan


@boundary
def validate_plan(plan: dict[str, Any]) -> None:
    object_fields(
        plan,
        {
            "schema",
            "batch_id",
            "mode",
            "records",
            "context",
            "index",
            "reserved",
            "isolation",
            "software",
            "preparation",
            "context_receipt",
        },
    )
    if (
        plan["schema"] != SCHEMA
        or plan["mode"] != "SIMULATED"
        or plan["isolation"] != "EXCLUDE_RELATED"
        or plan["software"] != implementation()
    ):
        raise ContractError("PROSPECTIVE_SCOPE_OR_SOFTWARE_MISMATCH")
    if not isinstance(plan["batch_id"], str) or not plan["batch_id"].strip():
        raise ContractError("BATCH_ID_REQUIRED")
    records, context = plan["records"], plan["context"]
    if resolve_preparation(plan["preparation"]) != records:
        raise ContractError("PREPARATION_MANIFEST_MISMATCH")
    ref = object_fields(plan["context_receipt"], {"directory", "receipt_sha256"})
    directory = private(Path(ref["directory"]))
    if (
        file_hash(directory / "receipt.json") != ref["receipt_sha256"]
        or reopen_context(directory) != plan["index"]
        or unseal(directory / "plan.json")["context"] != context
    ):
        raise ContractError("CONTEXT_RECEIPT_MISMATCH")
    validate_records(records)
    index_plan(context)
    if len(records) != 6 or Counter(r["candidate"]["category"] for r in records) != Counter(
        {k: 2 for k in CATEGORIES}
    ):
        raise ContractError("SIX_STRATIFIED_POSITIONS_REQUIRED")
    verify_index(plan["index"])
    if sorted(fingerprint(r["snapshot"]) for r in context) != sorted(
        fingerprint(s) for s in plan["index"]["sources"]
    ):
        raise ContractError("INDEX_MANIFEST_MISMATCH")
    identities: list[dict[str, Any]] = []
    context_ids = [entry(r, "RAG_CONTEXT")["identity"] for r in context]
    for record in records:
        if record["status"] != "PREPARED":
            continue
        require(record["candidate"], "EMBED", "PROCESS_SIMULATED")
        validate_entry(entry(record, "TECHNICAL_PILOT"), "TECHNICAL_PILOT")
        current = entry(record, "TECHNICAL_PILOT")["identity"]
        if any(related(current, old) for old in identities + context_ids):
            raise ContractError("RELATED_DOCUMENT_REQUIRES_SELECTION_REVIEW")
        identities.append(current)
    if set(plan["reserved"]) != RESERVED:
        raise ContractError("RESERVED_INVENTORIES_REQUIRED")
    for inventory in plan["reserved"].values():
        object_fields(inventory, {"evidence_reference", "members", "sha256"})
        if (
            not inventory["evidence_reference"]
            or fingerprint(inventory["members"]) != inventory["sha256"]
        ):
            raise ContractError("INVENTORY_INTEGRITY")
        for member in inventory["members"]:
            validate_identity(member)
            if any(related(current, member) for current in identities + context_ids):
                raise ContractError("RESERVED_SET_COLLISION")


@boundary
def run(plan: dict[str, Any], approval: Approval, encoder: Encoder, output: Path) -> dict[str, Any]:
    plan = deepcopy(plan)
    validate_plan(plan)
    origins = {r["candidate"]["origin"] for r in plan["records"] + plan["context"]}
    decision = approval.check(plan, "EXECUTE_SIMULATED", origins)
    if encoder.identity != plan["index"]["model"]:
        raise ContractError("MODEL_IDENTITY_MISMATCH")
    output = private(output)
    if output.exists():
        result = reopen(output)
        if unseal(output / "plan.json") != plan:
            raise ContractError("EXECUTION_PLAN_CONFLICT")
        return result
    create(
        output,
        (
            Path(plan["preparation"]["directory"]),
            Path(plan["context_receipt"]["directory"]),
            Path(
                unseal(Path(plan["context_receipt"]["directory"]) / "plan.json")["preparation"][
                    "directory"
                ]
            ),
            approval.path.parent,
        ),
    )
    save(output / "plan.json", plan)
    save(output / "approval.json", decision)
    for position, record in enumerate(plan["records"]):
        approval.check(plan, "EXECUTE_SIMULATED", origins)
        validate_plan(plan)
        item = create(output / f"record-{position}")
        if record["status"] != "PREPARED":
            continue
        # Reuse the historical projection layout, not its TEST_ONLY execution gate.
        target = create(item / "item-0")
        save(target / "preparation.json", record["preparation"])
        run_graph(
            record["snapshot"],
            plan["index"],
            encoder,
            target / "graph",
            settings=record["candidate"]["settings"],
        )
        save(target / "item.json", {"status": "GRAPH_COMPLETED", "error": None})
    save(output / "result.json", project(output, plan))
    finish(output)
    return reopen(output)


def project(output: Path, plan: dict[str, Any]) -> dict[str, Any]:
    rows = []
    for position, record in enumerate(plan["records"]):
        candidate = record["candidate"]
        raw = validate_candidate(candidate)
        row: dict[str, Any] = {
            "status": record["status"],
            "error": record["error"],
            "provenance": "NOT_EXECUTED",
            "agents": {
                n: {"status": "SKIPPED", "result": None}
                for n in ("classification", "extraction", "summarization")
            },
            "priority": None,
        }
        if record["status"] == "PREPARED":
            view = project_item(
                output / f"record-{position}",
                {
                    "manifest": {
                        "documents": [entry(record, "TECHNICAL_PILOT")],
                        "batch_id": plan["batch_id"],
                    },
                    "index": plan["index"],
                },
            )
            row = view["documents"][0]
        row.update(
            origin=candidate["origin"],
            content_scope=candidate["content_scope"],
            document_id=raw.document_id,
            document_version=raw.document_version,
            source_id=raw.source_id,
            collected_at=raw.collected_at.isoformat(),
            published_at_raw=raw.published_at_raw,
            language=raw.language,
            event_date=candidate["event_date"]
            if candidate["permissions"]["DISPLAY"] is True
            and "prepared_text" in candidate["display_fields"]
            else None,
        )
        rows.append(row)
    return {
        "schema": "prospective-batch-query-v1",
        "plan_sha256": fingerprint(plan),
        "batch_id": plan["batch_id"],
        "documents": rows,
        "provenance": "SIMULATED",
        "real_generation_calls": 0,
        "scientific_evaluation": "NOT_PERFORMED",
        "projection_access": "PRIVATE_INTERNAL_ONLY",
        "counts": dict(Counter(row["status"] for row in rows)),
    }


@boundary
def reopen(output: Path, *, revoked: bool = False) -> dict[str, Any]:
    if revoked:
        raise ContractError("RIGHTS_REVOKED")
    output = checked(output)
    plan = unseal(output / "plan.json")
    validate_plan(plan)
    decision = unseal(output / "approval.json")
    Approval(output / "approval.json", fingerprint(decision)).check(
        plan,
        "EXECUTE_SIMULATED",
        {r["candidate"]["origin"] for r in plan["records"] + plan["context"]},
        active=False,
    )
    result = unseal(output / "result.json")
    if project(output, plan) != result:
        raise ContractError("PROSPECTIVE_PROJECTION_MISMATCH")
    return result
