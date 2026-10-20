"""Prospective exact snapshots, private receipts and independent offline reopening."""

from copy import deepcopy
from dataclasses import asdict
from datetime import datetime, timezone
from importlib.metadata import version
from math import isfinite
from pathlib import Path
from typing import Any
from uuid import uuid4

from langsmith import tracing_context
from s37_p.storage import new_directory, read, write
from s37_p.workflow import validate_row
from s42_m.graph import ORDER, build, initial
from s42_m.workflow import admitted, private
from s42_m.workflow import configuration as base_configuration

from aries.contracts import ContractError
from aries.extraction.workflow import file_hash
from aries.preprocessing import PreparedDocument, Preprocessor
from aries.preprocessing.contracts import fingerprint

from . import VERSION
from .context import ContextOptions
from .graph import execute, preparation, validate


def software() -> dict[str, Any]:
    value = base_configuration()
    root = Path(__file__).resolve().parents[2]
    for path in [
        *Path(__file__).parent.glob("*.py"),
        *(root / "experimental/s37_gcp_v2").glob("*.py"),
        *(root / "experimental/s37_gcp").glob("*.py"),
    ]:
        value["software"][str(path.relative_to(root))] = file_hash(path)
    return {
        "files": value["software"],
        "libraries": {**value["libraries"], "langchain-core": version("langchain-core")},
        "predecessor_schema": value["schema"],
    }


def prepare(plan: Path, output: Path) -> None:
    manifest, documents = admitted(private(plan))
    target = new_directory(private(output), (plan,))
    value = {
        "version": VERSION,
        "plan": str(private(plan)),
        "manifest_sha256": fingerprint(manifest),
        "snapshots": {k: Preprocessor().prepare(v).to_mapping() for k, v in documents.items()},
    }
    write(target, "inputs.json", {"value": value, "sha256": fingerprint(value)})


def inputs(directory: Path) -> tuple[dict[str, Any], dict[str, Any], dict[str, Any]]:
    envelope = read(private(directory) / "inputs.json")
    value = envelope["value"]
    manifest, documents = admitted(private(Path(value["plan"])))
    if (
        envelope["sha256"] != fingerprint(value)
        or value["version"] != VERSION
        or value["manifest_sha256"] != fingerprint(manifest)
        or set(value["snapshots"]) != set(documents)
    ):
        raise ContractError("INPUT_MANIFEST_MISMATCH")
    for key, mapping in value["snapshots"].items():
        document = PreparedDocument.from_mapping(mapping)
        if not document.matches_source(documents[key]):
            raise ContractError("RAW_PREPARED_MISMATCH")
    return value, manifest, documents


def configuration(mode: str, enabled: bool, failure: str | None) -> dict[str, Any]:
    if mode not in {
        "RULE_BASELINE",
        "SIMULATED",
        "LOCAL_MODEL",
        "HISTORICAL_REPLAY",
        "BLOCKED",
        "NOT_EXECUTED",
    } or failure not in {None, "timeout", "invalid"}:
        raise ContractError("INVALID_METHOD_CONFIGURATION")
    if mode != "SIMULATED" and failure is not None:
        raise ContractError("FAILURE_REQUIRES_SIMULATION")
    return {
        "version": VERSION,
        "mode": mode,
        "context": asdict(ContextOptions(enabled=enabled)),
        "failure": failure,
        "failure_agent": "classification",
        "software": software(),
        "live": False,
    }


def logical(items: list[dict[str, Any]]) -> str:
    value = deepcopy(items)
    for item in value:
        item.pop("durations", None)
        stages = item["row"].get("experimental", item["row"]["analysis"]["stages"])
        for step in stages.values():
            if isinstance(step.get("result"), dict):
                step["result"].pop("created_at", None)
            if step.get("attempt"):
                step["attempt"].pop("created_at", None)
    return fingerprint(value)


def run(
    source: Path,
    output: Path,
    *,
    mode: str = "SIMULATED",
    enabled: bool = True,
    failure: str | None = None,
) -> dict[str, Any]:
    source = private(source)
    value, manifest, documents = inputs(source)
    config = configuration(mode, enabled, failure)
    target = new_directory(private(output), (source, Path(value["plan"])))
    receipt: dict[str, Any] = {
        "version": VERSION,
        "execution_id": str(uuid4()),
        "source": str(source),
        "inputs_sha256": fingerprint(value),
        "configuration": config,
        "started_at": datetime.now(timezone.utc).isoformat(),
    }
    write(target, "started.json", receipt)
    items = []
    try:
        for ref in manifest["selected"]:
            key = ref["selection_key"]
            document = PreparedDocument.from_mapping(value["snapshots"][key])
            if mode == "RULE_BASELINE":
                with tracing_context(enabled=False):
                    state = build(overrides={"preparation": preparation(document)}).invoke(
                        initial(documents[key], ref, receipt["execution_id"], fingerprint(config)),
                        config={"recursion_limit": 16},
                    )
            else:
                state = execute(documents[key], ref, config, prepared=document)
            items.append(
                {k: state[k] for k in ("row", "retrieval", "trace", "durations", "errors")}
            )
        if inputs(source)[0] != value or software() != config["software"]:
            raise ContractError("INPUT_OR_SOFTWARE_CHANGED")
        result = {
            "receipt_sha256": fingerprint(receipt),
            "items": items,
            "logical_sha256": logical(items),
            "alert_authorized": False,
            "finished_at": datetime.now(timezone.utc).isoformat(),
        }
        write(target, "results.json", {"value": result, "sha256": fingerprint(result)})
    except BaseException as error:
        write(
            target,
            "interrupted.json",
            {"error_type": type(error).__name__, "completed": len(items)},
        )
        raise
    return report(reopen(target), mode)


def reopen(directory: Path) -> dict[str, Any]:
    directory = private(directory)
    if (directory / "interrupted.json").exists():
        raise ContractError("INCOMPLETE_EXECUTION")
    receipt = read(directory / "started.json")
    envelope = read(directory / "results.json")
    result: dict[str, Any] = envelope["value"]
    config = receipt["configuration"]
    if receipt["version"] != VERSION or config != configuration(
        config["mode"], config["context"]["enabled"], config["failure"]
    ):
        raise ContractError("SOFTWARE_CONFIGURATION_MISMATCH")
    value, manifest, documents = inputs(private(Path(receipt["source"])))
    if (
        fingerprint(value) != receipt["inputs_sha256"]
        or fingerprint(receipt) != result["receipt_sha256"]
        or fingerprint(result) != envelope["sha256"]
    ):
        raise ContractError("RECEIPT_OR_RESULT_HASH_MISMATCH")
    if len(result["items"]) != len(manifest["selected"]) or result["alert_authorized"] is not False:
        raise ContractError("INVALID_RESULT_SET")
    for item, ref in zip(result["items"], manifest["selected"], strict=True):
        key = ref["selection_key"]
        if item["row"]["prepared"] != value["snapshots"][key]:
            raise ContractError("PREPARED_SNAPSHOT_CHANGED")
        if set(item["durations"]) != set(item["trace"][:-1]) or any(
            type(v) not in (float, int) or not isfinite(v) or v < 0
            for v in item["durations"].values()
        ):
            raise ContractError("INVALID_DURATION")
        if config["mode"] == "RULE_BASELINE":
            validate_row(item["row"], ref, documents[key])
            if (
                item["trace"] != [*ORDER, "technical_validation"]
                or item["errors"]
                or item["retrieval"]["status"] != "SUCCEEDED"
            ):
                raise ContractError("BASELINE_TRACE_MISMATCH")
            from s42_m.retrieval import validate as validate_retrieval

            validate_retrieval(
                item["retrieval"]["result"], PreparedDocument.from_mapping(item["row"]["prepared"])
            )
        else:
            validate(item, documents[key], ref, config)
    if logical(result["items"]) != result["logical_sha256"]:
        raise ContractError("LOGICAL_HASH_MISMATCH")
    return result


def report(result: dict[str, Any], mode: str) -> dict[str, Any]:
    states: dict[str, dict[str, int]] = {}
    for item in result["items"]:
        stages = item["row"].get("experimental", item["row"]["analysis"]["stages"])
        for name, step in stages.items():
            counts = states.setdefault(name, {})
            counts[step["status"]] = counts.get(step["status"], 0) + 1
    return {
        "mode": mode,
        "documents": len(result["items"]),
        "stages": states,
        "logical_sha256": result["logical_sha256"],
        "alert_authorized": False,
    }
