"""Private execution and read-only reopening; admission/rights remain owned by S37."""

from datetime import datetime, timezone
from importlib.metadata import version
from math import isfinite
from pathlib import Path
from typing import Any
from uuid import uuid4

from s37_p import synthetic
from s37_p.selection import reopen_plan
from s37_p.storage import new_directory, read, safe, write
from s37_p.storage import software as predecessor_software
from s37_p.workflow import aggregate, logical_value, validate_row

from aries.contracts import ContractError, RawDocument
from aries.extraction.workflow import file_hash
from aries.preprocessing import PreparedDocument
from aries.preprocessing.contracts import fingerprint, raw_fingerprint

from . import SCHEMA
from .graph import ORDER, execute, initial
from .retrieval import CONTEXT, METHOD, Retriever, validate

PRIVATE_ROOT = Path(__file__).resolve().parents[2] / "data"


def private(path: Path) -> Path:
    path = safe(path)
    if not path.is_relative_to(safe(PRIVATE_ROOT)) or path == safe(PRIVATE_ROOT):
        raise ContractError("PRIVATE_DATA_DIRECTORY_REQUIRED")
    return path


def configuration() -> dict[str, Any]:
    root = Path(__file__).resolve().parents[2]
    files = {**predecessor_software()}
    for path in [*Path(__file__).parent.glob("*.py"), CONTEXT, root / "requirements-s42-m.txt"]:
        files[str(path.relative_to(root))] = file_hash(path)
    return {
        "schema": SCHEMA,
        "software": files,
        "retrieval_method": METHOD,
        "libraries": {name: version(name) for name in ("langgraph", "faiss-cpu", "numpy")},
        "classification": "RULE_BASELINE",
        "context_consumed": False,
        "live": False,
    }


def admitted(directory: Path) -> tuple[dict[str, Any], dict[str, RawDocument]]:
    manifest, documents, _ = reopen_plan(directory)
    allowed = {
        raw_fingerprint(synthetic.document(i, text, language))
        for i, (text, language) in enumerate(synthetic.CASES, 1)
    }
    if not manifest["selected"] or any(
        raw_fingerprint(d) not in allowed for d in documents.values()
    ):
        raise ContractError("ONLY_EXACT_AUTHORED_FIXTURES_ALLOWED")
    return manifest, documents


def digest(items: list[dict[str, Any]], queue: dict[str, Any]) -> str:
    return fingerprint(
        {
            "domain": logical_value([i["row"] for i in items], queue),
            "retrieval": [i["retrieval"] for i in items],
            "trace": [i["trace"] for i in items],
            "errors": [i["errors"] for i in items],
        }
    )


def run(plan: Path, output: Path, *, retriever: Retriever | None = None) -> dict[str, Any]:
    plan = private(plan)
    manifest, documents = admitted(plan)
    config = configuration()
    output = new_directory(private(output), (plan,))
    receipt: dict[str, Any] = {
        "schema": SCHEMA,
        "execution_id": str(uuid4()),
        "plan": str(plan),
        "manifest_sha256": fingerprint(manifest),
        "configuration": config,
        "retrieval_adapter": type(retriever).__name__ if retriever is not None else "Retriever",
        "started_at": datetime.now(timezone.utc).isoformat(),
    }
    write(output, "started.json", receipt)
    items: list[dict[str, Any]] = []
    try:
        for ref in manifest["selected"]:
            state = execute(
                initial(
                    documents[ref["selection_key"]],
                    ref,
                    receipt["execution_id"],
                    fingerprint(config),
                ),
                retriever,
            )
            items.append(
                {key: state[key] for key in ("row", "retrieval", "trace", "durations", "errors")}
            )
        # Revalidate admission and immutable inputs before publishing the result marker.
        fresh, _ = admitted(plan)
        if fresh != manifest or configuration() != config:
            raise ContractError("INPUT_OR_SOFTWARE_CHANGED")
        queue, report, _ = aggregate([i["row"] for i in items], manifest)
        report.update(
            schema=SCHEMA,
            logical_sha256=digest(items, queue),
            retrieval_failures=sum(i["retrieval"]["status"] == "FAILED" for i in items),
        )
        result = {
            "receipt_sha256": fingerprint(receipt),
            "items": items,
            "queue": queue,
            "report": report,
            "finished_at": datetime.now(timezone.utc).isoformat(),
        }
        write(output, "results.json", {"value": result, "sha256": fingerprint(result)})
    except BaseException as error:
        # Interruption is not a completed result; recovery requires a fresh output directory.
        write(
            output,
            "interrupted.json",
            {
                "completed_documents": len(items),
                "error_type": type(error).__name__,
                "at": datetime.now(timezone.utc).isoformat(),
            },
        )
        raise
    verified: dict[str, Any] = reopen(output)["report"]
    return verified


def reopen(directory: Path) -> dict[str, Any]:
    directory = private(directory)
    if (directory / "interrupted.json").exists():
        raise ContractError("INCOMPLETE_EXECUTION")
    receipt = read(directory / "started.json")
    envelope = read(directory / "results.json")
    result: dict[str, Any] = envelope["value"]
    if envelope["sha256"] != fingerprint(result) or result["receipt_sha256"] != fingerprint(
        receipt
    ):
        raise ContractError("RESULT_HASH_MISMATCH")
    if receipt["schema"] != SCHEMA or receipt["configuration"] != configuration():
        raise ContractError("SOFTWARE_OR_SCHEMA_MISMATCH")
    manifest, documents = admitted(private(Path(receipt["plan"])))
    if fingerprint(manifest) != receipt["manifest_sha256"]:
        raise ContractError("MANIFEST_MISMATCH")
    if len(result["items"]) != len(manifest["selected"]):
        raise ContractError("ITEM_COUNT_MISMATCH")
    for item, ref in zip(result["items"], manifest["selected"], strict=True):
        validate_row(item["row"], ref, documents[ref["selection_key"]])
        stages = item["row"]["analysis"]["stages"]
        failed = next(
            (name for name in ORDER if name != "retrieval" and stages[name]["status"] == "FAILED"),
            None,
        )
        expected = list(ORDER[: ORDER.index(failed) + 1] if failed else ORDER) + [
            "technical_validation"
        ]
        if item["trace"] != expected or set(item["durations"]) != set(expected[:-1]):
            raise ContractError("GRAPH_TRACE_MISMATCH")
        if any(
            type(v) not in (int, float) or not isfinite(v) or v < 0
            for v in item["durations"].values()
        ):
            raise ContractError("INVALID_DURATION")
        rag = item["retrieval"]
        if set(rag) != {"status", "result", "error_code"}:
            raise ContractError("INVALID_RETRIEVAL_STATE")
        if rag["status"] == "SUCCEEDED":
            if rag["error_code"] is not None:
                raise ContractError("INVALID_RETRIEVAL_STATE")
            validate(rag["result"], PreparedDocument.from_mapping(item["row"]["prepared"]))
        elif rag != {"status": "SKIPPED", "result": None, "error_code": None} and rag != {
            "status": "FAILED",
            "result": None,
            "error_code": "RETRIEVAL_FAILED_OR_INVALID",
        }:
            raise ContractError("INVALID_RETRIEVAL_FAILURE")
        if ("retrieval" in expected) != (rag["status"] != "SKIPPED"):
            raise ContractError("RETRIEVAL_STATE_MISMATCH")
        errors = {
            n for n in ORDER if (rag if n == "retrieval" else stages[n])["status"] == "FAILED"
        }
        if set(item["errors"]) != errors:
            raise ContractError("ERROR_STATE_MISMATCH")
    queue, report, _ = aggregate([i["row"] for i in result["items"]], manifest)
    report.update(
        schema=SCHEMA,
        logical_sha256=digest(result["items"], queue),
        retrieval_failures=sum(i["retrieval"]["status"] == "FAILED" for i in result["items"]),
    )
    if result["queue"] != queue or result["report"] != report:
        raise ContractError("CONSOLIDATION_MISMATCH")
    return result
