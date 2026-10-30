"""Governed TEST_ONLY graph composition; exclusive storage and pure contract replay."""

from copy import deepcopy
from dataclasses import asdict
from pathlib import Path
from typing import Any

from functional_batch.admission import validate as validate_manifest
from prospective_batch.admission import boundary
from prospective_batch.workflow import implementation as previous_implementation
from s39_p.storage import create, hashes, private, save, unseal
from s48.embedding import Encoder
from s48.governance import verify_snapshot
from s48.graph import execute, validate_state
from s48.workflow import status
from s49.executor import SimulatedExecutor
from s49.graph import GraphPorts
from s49.workflow import logical_state

from aries.classification.contracts import object_fields
from aries.contracts import ContractError
from aries.extraction.workflow import file_hash
from aries.preprocessing.contracts import fingerprint

from . import SCHEMA
from .retrieval import MultiQuery
from .segmentation import Policy, Segmenter

FILES = ("plan.json", "result.json")


def implementation() -> dict[str, Any]:
    value = previous_implementation()
    root = Path(__file__).resolve().parents[2]
    for path in sorted(Path(__file__).parent.glob("*.py")):
        value["files"][str(path.relative_to(root))] = file_hash(path)
    return value


@boundary
def plan(
    manifest: dict[str, Any], index: dict[str, Any], position: int, policy: Policy = Policy()
) -> dict[str, Any]:
    value = deepcopy(
        {
            "schema": SCHEMA,
            "manifest": manifest,
            "index": index,
            "position": position,
            "policy": asdict(policy),
            "software": implementation(),
        }
    )
    validate_plan(value)
    return value


@boundary
def validate_plan(value: dict[str, Any]) -> None:
    object_fields(value, {"schema", "manifest", "index", "position", "policy", "software"})
    if value["schema"] != SCHEMA or value["software"] != implementation():
        raise ContractError("MULTI_QUERY_SOFTWARE_OR_SCHEMA")
    Policy(**value["policy"])
    manifest = value["manifest"]
    validate_manifest(manifest, value["index"])
    if manifest["isolation"] != "EXCLUDE_RELATED" or any(
        e["origin"] != "NEW_AUTHOR_FIXTURE" for e in manifest["documents"] + manifest["context"]
    ):
        raise ContractError("MULTI_QUERY_AUTHOR_FIXTURES_ONLY")
    pos = value["position"]
    if (
        type(pos) is not int
        or not 0 <= pos < len(manifest["documents"])
        or manifest["documents"][pos]["decision"] != "INCLUDE"
    ):
        raise ContractError("MULTI_QUERY_POSITION_NOT_ADMITTED")


@boundary
def run(value: dict[str, Any], encoder: Encoder, tokenizer: Path, output: Path) -> dict[str, Any]:
    value = deepcopy(value)
    validate_plan(value)
    segmenter = Segmenter(tokenizer)
    policy = Policy(**value["policy"])
    entry = value["manifest"]["documents"][value["position"]]
    snapshot, settings, index = entry["snapshot"], entry["settings"], value["index"]
    doc = verify_snapshot(snapshot)
    output = private(output)
    if output.exists():
        result = reopen(output, tokenizer)
        if fingerprint(unseal(output / "plan.json")) != fingerprint(value):
            raise ContractError("PLAN_CONFLICT")
        return result
    strategy = MultiQuery.online_local(segmenter, policy, index, encoder)
    create(output)
    save(output / "plan.json", value)
    ports = GraphPorts(
        doc, "SIMULATED", SimulatedExecutor(settings["failure"], settings["failure_agent"])
    )
    assert strategy.search is not None
    state = execute(
        snapshot,
        index,
        strategy.search,
        settings,
        fingerprint(value),
        ports=ports,
        strategy=strategy,
    )
    stored = {k: v for k, v in state.items() if k != "raw"}
    result = {
        "schema": SCHEMA,
        "plan_sha256": fingerprint(value),
        "state": stored,
        "logical_sha256": logical_state(stored),
        "processing_status": status(stored),
        "retrieval_failure": strategy.failure,
        "provenance": "SIMULATED",
        "real_generation_calls": 0,
        "scientific_evaluation": "NOT_PERFORMED",
    }
    save(output / "result.json", result)
    save(output / "receipt.json", {"schema": SCHEMA, "files": hashes(output, FILES)})
    return reopen(output, tokenizer)


@boundary
def reopen(output: Path, tokenizer: Path) -> dict[str, Any]:
    """Retokenization + numerical proof only; no ONNX, FAISS, graph or agent execution."""
    output = private(output)
    if unseal(output / "receipt.json") != {"schema": SCHEMA, "files": hashes(output, FILES)}:
        raise ContractError("RECEIPT_MISMATCH")
    value, result = (unseal(output / name) for name in FILES)
    validate_plan(value)
    object_fields(
        result,
        {
            "schema",
            "plan_sha256",
            "state",
            "logical_sha256",
            "processing_status",
            "retrieval_failure",
            "provenance",
            "real_generation_calls",
            "scientific_evaluation",
        },
    )
    entry = value["manifest"]["documents"][value["position"]]
    snapshot, settings, index = entry["snapshot"], entry["settings"], value["index"]
    doc = verify_snapshot(snapshot)
    strategy = MultiQuery(Segmenter(tokenizer), Policy(**value["policy"]))
    validate_state(
        result["state"],
        snapshot,
        index,
        settings,
        fingerprint(value),
        ports=GraphPorts(doc, "SIMULATED"),
        strategy=strategy,
    )
    if (
        result["schema"] != SCHEMA
        or result["plan_sha256"] != fingerprint(value)
        or result["logical_sha256"] != logical_state(result["state"])
        or result["processing_status"] != status(result["state"])
        or result["provenance"] != "SIMULATED"
        or type(result["real_generation_calls"]) is not int
        or result["real_generation_calls"] != 0
        or result["scientific_evaluation"] != "NOT_PERFORMED"
    ):
        raise ContractError("MULTI_QUERY_RESULT_MISMATCH")
    failure = result["retrieval_failure"]
    if failure is not None:
        object_fields(
            failure,
            {"code", "phase", "completed_queries", "failed_segment_order", "partial_results_used"},
        )
        if (
            result["state"]["retrieval"]["status"] != "FAILED"
            or failure["code"]
            not in {
                "QUERY_CHARACTER_BUDGET",
                "QUERY_SEGMENT_OR_TOKEN_BUDGET",
                "QUERY_SEGMENT_NO_PROGRESS",
                "EMBEDDING_TOKEN_BUDGET",
                "SEGMENT_RETRIEVAL_FAILED",
            }
            or type(failure["completed_queries"]) is not int
            or not 0 <= failure["completed_queries"] < strategy.policy.max_segments
            or failure["phase"] not in {"SEGMENTATION", "RETRIEVAL"}
            or (
                failure["phase"] == "SEGMENTATION"
                and (
                    failure["completed_queries"] != 0 or failure["failed_segment_order"] is not None
                )
            )
            or (
                failure["phase"] == "RETRIEVAL"
                and (
                    type(failure["failed_segment_order"]) is not int
                    or failure["failed_segment_order"] != failure["completed_queries"]
                )
            )
            or failure["partial_results_used"] is not False
        ):
            raise ContractError("RETRIEVAL_FAILURE_PROOF")
    elif result["state"]["retrieval"]["status"] == "FAILED" and settings["failure"] != "retrieval":
        raise ContractError("RETRIEVAL_FAILURE_MISSING")
    return result
