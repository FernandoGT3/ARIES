"""Exclusive private bundles; content query and sanitized historical audit."""

from copy import deepcopy
from datetime import datetime, timezone
from importlib.metadata import version
from pathlib import Path
from typing import Any

from s39_p.storage import create, hashes, private, save, unseal
from s43_m.workflow import logical
from s47.workflow import implementation as baseline_implementation

from aries.contracts import ContractError
from aries.extraction.workflow import file_hash
from aries.preprocessing.contracts import fingerprint

from . import SCHEMA
from .embedding import Encoder
from .governance import verify_snapshot
from .graph import config, execute, validate_config, validate_state
from .retrieval import SemanticRetriever, verify_index

FILES = ("plan.json", "index.json", "result.json")


def implementation() -> dict[str, Any]:
    value = baseline_implementation()
    root = Path(__file__).resolve().parents[2]
    for package in ("s43_m", "s48"):
        for p in sorted((root / "extensions" / package).glob("*.py")):
            value["files"][str(p.relative_to(root))] = file_hash(p)
    for name in ("onnxruntime", "tokenizers", "numpy"):
        value["dependencies"][name] = version(name)
    return value


def status(state: dict[str, Any]) -> str:
    return (
        "FAILED"
        if state["failed"]
        else "PARTIAL"
        if state.get("normalization", {}).get("status") == "FAILED"
        else "COMPLETE"
    )


def run(
    snapshot: dict[str, Any],
    index: dict[str, Any],
    encoder: Encoder,
    output: Path,
    *,
    settings: dict[str, Any] | None = None,
    revoked: bool = False,
) -> dict[str, Any]:
    settings = deepcopy(settings if settings is not None else config())
    validate_config(settings)
    verify_snapshot(snapshot, revoked=revoked)
    verify_index(index, revoked=revoked)
    if encoder.identity != index["model"]:
        raise ContractError("MODEL_IDENTITY_MISMATCH")
    plan = {
        "schema": SCHEMA,
        "snapshot": snapshot,
        "index_sha256": index["index_sha256"],
        "config": settings,
        "software": implementation(),
    }
    output = private(output)
    if output.exists():
        result = reopen(output)
        if fingerprint(unseal(output / "plan.json")) != fingerprint(plan):
            raise ContractError("PLAN_CONFLICT")
        return result
    create(output)
    save(output / "plan.json", plan)
    save(output / "index.json", index)
    state = execute(snapshot, index, SemanticRetriever(index, encoder), settings, fingerprint(plan))
    stored = {k: v for k, v in state.items() if k != "raw"}
    result = {
        "schema": SCHEMA,
        "plan_sha256": fingerprint(plan),
        "state": stored,
        "logical_sha256": logical([stored]),
        "processing_status": status(stored),
        "provenance": "REAL_LOCAL_EMBEDDINGS_SIMULATED_CONSUMERS",
        "scientific_evaluation": "NOT_PERFORMED",
    }
    save(output / "result.json", result)
    save(
        output / "receipt.json",
        {"schema": SCHEMA, "complete": True, "files": hashes(output, FILES)},
    )
    return reopen(output)


def load(output: Path, *, active: bool, revoked: bool) -> tuple[dict[str, Any], dict[str, Any]]:
    output = private(output)
    receipt = unseal(output / "receipt.json")
    if receipt != {"schema": SCHEMA, "complete": True, "files": hashes(output, FILES)}:
        raise ContractError("RECEIPT_MISMATCH")
    plan, index, result = (unseal(output / name) for name in FILES)
    if (
        set(plan) != {"schema", "snapshot", "index_sha256", "config", "software"}
        or set(result)
        != {
            "schema",
            "plan_sha256",
            "state",
            "logical_sha256",
            "processing_status",
            "provenance",
            "scientific_evaluation",
        }
        or plan["schema"] != SCHEMA
        or result["schema"] != SCHEMA
        or plan["software"] != implementation()
        or result["plan_sha256"] != fingerprint(plan)
        or plan["index_sha256"] != index["index_sha256"]
        or result["provenance"] != "REAL_LOCAL_EMBEDDINGS_SIMULATED_CONSUMERS"
        or result["scientific_evaluation"] != "NOT_PERFORMED"
    ):
        raise ContractError("BUNDLE_IDENTITY_MISMATCH")
    verify_snapshot(plan["snapshot"], active=active, revoked=revoked)
    verify_index(index, active=active, revoked=revoked)
    validate_state(result["state"], plan["snapshot"], index, plan["config"], fingerprint(plan))
    if logical([result["state"]]) != result["logical_sha256"] or result[
        "processing_status"
    ] != status(result["state"]):
        raise ContractError("RESULT_STATUS_OR_HASH_MISMATCH")
    return plan, result


def reopen(output: Path, *, revoked: bool = False) -> dict[str, Any]:
    try:
        return load(output, active=True, revoked=revoked)[1]
    except ContractError:
        raise
    except (KeyError, TypeError, ValueError, OSError) as error:
        raise ContractError("INVALID_S48_BUNDLE") from error


def audit(output: Path, *, revoked: bool = False) -> dict[str, Any]:
    try:
        plan, result = load(output, active=False, revoked=revoked)
        until = datetime.fromisoformat(plan["snapshot"]["grant"]["admission"]["valid_until"])
        index = unseal(private(output) / "index.json")
        until = min(
            [
                until,
                *[
                    datetime.fromisoformat(s["grant"]["admission"]["valid_until"])
                    for s in index["sources"]
                ],
            ]
        )
        return {
            "schema": SCHEMA,
            "plan_sha256": fingerprint(plan),
            "result_sha256": fingerprint(result),
            "logical_sha256": result["logical_sha256"],
            "processing_status": result["processing_status"],
            "content_available": False,
            "access_status": "REVOKED"
            if revoked
            else "EXPIRED"
            if until <= datetime.now(timezone.utc)
            else "ACTIVE",
            "provenance": result["provenance"],
            "scientific_evaluation": "NOT_PERFORMED",
        }
    except ContractError:
        raise
    except (KeyError, TypeError, ValueError, OSError) as error:
        raise ContractError("INVALID_S48_BUNDLE") from error
