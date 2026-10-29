"""Offline composition: local Collector/S11 -> S49 SIMULATED -> sealed batch."""

import json
from collections import Counter
from collections.abc import Iterator
from copy import deepcopy
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from s39_p.storage import create, hashes, private, save, unseal
from s48.embedding import Encoder
from s49.workflow import implementation as graph_implementation
from s49.workflow import reopen as reopen_graph
from s49.workflow import run as run_graph

from aries.collection import CollectionRequest
from aries.contracts import ContractError, RawDocument
from aries.extraction.workflow import file_hash
from aries.ingestion import ingest
from aries.persistence.prepared_sqlite import SQLitePreparedDocumentRepository
from aries.persistence.sqlite import SQLiteDocumentRepository
from aries.preprocessing import PreparedDocument
from aries.preprocessing.contracts import fingerprint
from aries.preprocessing.service import PreparationService

from . import SCHEMA
from .admission import validate

AGENTS = ("classification", "extraction", "summarization")


def implementation() -> dict[str, Any]:
    value = graph_implementation()
    root = Path(__file__).resolve().parents[2]
    for path in sorted(Path(__file__).parent.glob("*.py")):
        value["files"][str(path.relative_to(root))] = file_hash(path)
    return value


@dataclass
class SnapshotCollector:
    """Only already admitted in-memory snapshots; no URLs, remote clients or callbacks."""

    raw: RawDocument
    component: str = "functional_batch.snapshot_collector"
    version: str = "1"

    source_id: str = field(init=False)

    def __post_init__(self) -> None:
        self.source_id = self.raw.source_id

    def collect(self, request: CollectionRequest) -> Iterator[RawDocument]:
        yield self.raw


def files(output: Path) -> tuple[str, ...]:
    return tuple(
        sorted(
            str(p.relative_to(output))
            for p in output.rglob("*")
            if p.is_file() and p != output / "receipt.json"
        )
    )


def plan_for(manifest: dict[str, Any], index: dict[str, Any]) -> dict[str, Any]:
    manifest, index = json.loads(json.dumps([manifest, index]))
    validate(manifest, index)
    if any(
        e["origin"] != "NEW_AUTHOR_FIXTURE" for e in [*manifest["documents"], *manifest["context"]]
    ):
        raise ContractError("REAL_DOCUMENT_EXECUTION_NOT_AUTHORIZED")
    return {
        "schema": SCHEMA,
        "manifest": manifest,
        "index": index,
        "software": implementation(),
        "provenance": "TEST_ONLY/SIMULATED",
    }


def run(
    manifest: dict[str, Any], index: dict[str, Any], encoder: Encoder, output: Path
) -> dict[str, Any]:
    """No executor injection or LIVE option. One exclusive claim, never resume a partial run."""
    plan = plan_for(deepcopy(manifest), deepcopy(index))
    manifest, index = plan["manifest"], plan["index"]
    output = private(output)
    if output.exists():
        value = reopen(output)
        if unseal(output / "plan.json") != plan:
            raise ContractError("BATCH_PLAN_CONFLICT")
        return value
    create(output)  # atomic directory claim; a concurrent caller cannot overwrite it
    save(output / "plan.json", plan)
    with (
        SQLiteDocumentRepository(output / "raw.sqlite") as raw_repo,
        SQLitePreparedDocumentRepository(output / "prepared.sqlite") as prepared_repo,
    ):
        service = PreparationService(raw_repo, prepared_repo)
        for position, entry in enumerate(manifest["documents"]):
            validate(manifest, index)
            item = output / f"item-{position}"
            create(item)
            if entry["decision"] == "EXCLUDE":
                save(item / "item.json", {"status": "EXCLUDED", "error": None})
                continue
            admission = entry["snapshot"]["grant"]["admission"]
            from s47.workflow import validate_admission

            raw = validate_admission(admission)
            ingestion = ingest(
                SnapshotCollector(raw), CollectionRequest("admitted-snapshot", 1), raw_repo
            )
            save(item / "ingestion.json", ingestion.to_mapping())
            if ingestion.execution.error_count:
                save(
                    item / "item.json", {"status": "INGESTION_FAILED", "error": "INGESTION_FAILED"}
                )
                continue
            prepared = service.prepare(raw.document_id, raw.document_version)
            save(item / "preparation.json", prepared.to_mapping())
            if prepared.document is None:
                save(
                    item / "item.json",
                    {"status": "PREPARATION_FAILED", "error": "PREPARATION_FAILED"},
                )
                continue
            doc = prepared.document
            expected = entry["snapshot"]["prepared"]
            if any(
                fingerprint(doc.to_mapping()[k]) != fingerprint(expected[k])
                for k in expected
                if k != "created_at"
            ):
                save(
                    item / "item.json",
                    {"status": "PREPARATION_FAILED", "error": "PREPARATION_IDENTITY_MISMATCH"},
                )
                continue
            snapshot = {"grant": entry["snapshot"]["grant"], "prepared": doc.to_mapping()}
            # S48's preparation hook uses this exact persisted document; no second prepare.
            run_graph(snapshot, index, encoder, item / "graph", settings=entry["settings"])
            save(item / "item.json", {"status": "GRAPH_COMPLETED", "error": None})
    result = project(output, plan)
    save(output / "result.json", result)
    save(output / "receipt.json", {"schema": SCHEMA, "files": hashes(output, files(output))})
    return reopen(output)


def project(output: Path, plan: dict[str, Any]) -> dict[str, Any]:
    """Deterministic allowlisted view. No raw response, prompt, grant, URL or credential."""
    rows = []
    for position, entry in enumerate(plan["manifest"]["documents"]):
        item = output / f"item-{position}"
        receipt = unseal(item / "item.json")
        if set(receipt) != {"status", "error"} or receipt["status"] not in {
            "EXCLUDED",
            "INGESTION_FAILED",
            "PREPARATION_FAILED",
            "GRAPH_COMPLETED",
        }:
            raise ContractError("ITEM_RECEIPT_INVALID")
        if (receipt["status"] == "EXCLUDED") != (entry["decision"] == "EXCLUDE"):
            raise ContractError("EXCLUSION_MISMATCH")
        row: dict[str, Any] = {
            "identity": entry["identity"],
            "category": entry["category"],
            "status": receipt["status"],
            "error": receipt["error"],
            "provenance": "NOT_EXECUTED",
            "rights_reference": entry["rights_reference"],
            "preparation": {
                k: entry["snapshot"]["prepared"][k]
                for k in (
                    "prepared_id",
                    "transformation_version",
                    "configuration_version",
                    "output_sha256",
                )
            },
            "decision": entry["decision"],
            "display_fields": entry["display_fields"],
            "content_redacted": True,
            "agents": {n: {"status": "SKIPPED", "result": None} for n in AGENTS},
            "rag": {},
            "normalization": None,
            "priority": None,
            "bundle_sha256": None,
        }
        if receipt["status"] == "GRAPH_COMPLETED":
            graph_dir = item / "graph"
            value = reopen_graph(graph_dir)
            graph_plan = unseal(graph_dir / "plan.json")
            snapshot = graph_plan["snapshot"]
            expected = entry["snapshot"]
            doc = PreparedDocument.from_mapping(snapshot["prepared"])
            preparation = unseal(item / "preparation.json")
            if (
                snapshot["grant"] != expected["grant"]
                or any(
                    fingerprint(snapshot["prepared"][k]) != fingerprint(expected["prepared"][k])
                    for k in expected["prepared"]
                    if k != "created_at"
                )
                or preparation["prepared_id"] != doc.prepared_id
                or preparation["output_sha256"] != doc.output_sha256
                or graph_plan["config"] != entry["settings"]
                or unseal(graph_dir / "index.json") != plan["index"]
                or graph_plan["session"] is not None
                or value["provenance"] != "SIMULATED"
            ):
                raise ContractError("BATCH_GRAPH_LINEAGE_MISMATCH")
            state = value["state"]
            graph_row = state["row"]
            visible = all(
                k in entry["display_fields"] for k in ("normalized_title", "prepared_text")
            )
            row.update(
                status=value["processing_status"],
                provenance="SIMULATED",
                route=graph_row["route"],
                content_redacted=not visible,
                bundle_sha256=file_hash(graph_dir / "receipt.json"),
            )
            priority = graph_row.get("priority")
            if priority and (
                priority["score"] is not None or priority["alert_authorized"] is not False
            ):
                raise ContractError("CONSULTATIVE_PRIORITY_REQUIRED")
            row["priority"] = (
                {k: v for k, v in priority.items() if k != "extraction"} if priority else None
            )
            row["normalization"] = state.get("normalization") if visible else None
            retrieval = state["retrieval"]
            row["retrieval_status"] = retrieval["status"]
            for name, step in graph_row["experimental"].items():
                attempt = step["attempt"]
                access = attempt.get("access") if attempt else None
                row["agents"][name] = {
                    "status": step["status"],
                    "error": step["error"],
                    "result": step["result"] if visible else None,
                    "result_sha256": fingerprint(step["result"]) if step["result"] else None,
                }
                row["rag"][name] = {
                    "included": access["included"] if access else [],
                    "sent": access["sent_to_endpoint"] if access else [],
                    "accessed": "NOT_OBSERVED",
                    "retrieval_consumed": False,
                    "cited": attempt["cited"] if attempt else [],
                    "citation_provenance": "SIMULATED" if attempt else "NOT_EXECUTED",
                    "contract_validated": step["status"] == "SUCCEEDED",
                }
                if access and (access["retrieval_consumed"] or access["sent_to_endpoint"]):
                    raise ContractError("UNEXPECTED_LIVE_TRANSPORT")
            # Only identifiers/hashes of retrieved context; never its text in the view.
            recovered = retrieval["result"]
            retrieved = recovered["retrieved"] if recovered else None
            row["retrieved"] = (
                [
                    {
                        k: hit[k]
                        for k in ("chunk_id", "prepared_id", "content_sha256", "rank", "score")
                    }
                    for hit in retrieved["hits"]
                ]
                if retrieved
                else []
            )
            row["retrieval_sha256"] = fingerprint(retrieved) if retrieved else None
        rows.append(row)
    return {
        "schema": "functional-batch-query-v1",
        "plan_sha256": fingerprint(plan),
        "batch_id": plan["manifest"]["batch_id"],
        "provenance": "TEST_ONLY/SIMULATED",
        "scientific_evaluation": "NOT_PERFORMED",
        "real_generation_calls": 0,
        "documents": rows,
        "counts": dict(Counter(r["status"] for r in rows)),
        "projection_access": "PRIVATE_INTERNAL_ONLY",
    }


def reopen(output: Path, *, revoked: bool = False) -> dict[str, Any]:
    """Revalidate rights, exact manifest and bundles; never collect, encode or run agents."""
    try:
        if revoked:
            raise ContractError("BATCH_RIGHTS_REVOKED")
        output = private(output)
        receipt = unseal(output / "receipt.json")
        if receipt != {"schema": SCHEMA, "files": hashes(output, files(output))}:
            raise ContractError("BATCH_RECEIPT_MISMATCH")
        plan = unseal(output / "plan.json")
        if plan_for(plan["manifest"], plan["index"]) != plan:
            raise ContractError("BATCH_SOFTWARE_OR_PLAN_MISMATCH")
        result = unseal(output / "result.json")
        if project(output, plan) != result:
            raise ContractError("BATCH_PROJECTION_MISMATCH")
        return result
    except ContractError:
        raise
    except (OSError, KeyError, TypeError, ValueError) as error:
        raise ContractError("BATCH_INCOMPLETE_OR_INVALID") from error
