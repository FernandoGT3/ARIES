"""New plan envelope, preserving S39 inputs, registry, rights and fingerprints."""

from dataclasses import asdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from s37_gcp.synthetic import documents as allowed_documents
from s39_p import inputs, methods, storage

from aries.annotation.rights import RightsRecord
from aries.classification.contracts import PreparedReference, object_fields
from aries.contracts import ContractError, RawDocument
from aries.extraction.workflow import file_hash
from aries.preprocessing import PreparedDocument
from aries.preprocessing.contracts import fingerprint, raw_fingerprint

from . import SCHEMA
from .contracts import ENVIRONMENT, PURPOSE, Limits, require

FIELDS = {
    "schema",
    "created_at",
    "admission",
    "admission_files",
    "inputs",
    "grant_path",
    "grant_sha256",
    "mode",
    "limits",
    "methods",
    "software",
    "policy",
}
POLICY = {"retries": 0, "fallback": False, "scientific_evaluation": "NOT_PERFORMED"}


def software() -> dict[str, str]:
    files = storage.software()
    root = Path(__file__).resolve().parents[2]
    files.update(
        {str(p.relative_to(root)): file_hash(p) for p in Path(__file__).parent.glob("*.py")}
    )
    return dict(sorted(files.items()))


def descriptors(mode: str) -> list[dict[str, Any]]:
    require(mode in {"SIMULATED", "LIVE"}, "UNKNOWN_PROVENANCE")
    baseline = methods.Method("RULE_BASELINE", "EXECUTE").descriptor()
    llm = methods.Method("LLM_EXPERIMENTAL", "SIMULATED").descriptor()
    llm.update(mode=mode, registry_version="s41-method-registry-v1")
    if mode == "LIVE":
        llm["simulation_version"] = None
    return [baseline, llm]


def eligible(admission: Path) -> tuple[list[dict[str, Any]], list[PreparedDocument]]:
    rows, docs = inputs.open_inputs(admission)
    require(
        [PreparedReference.of(d) for d in docs]
        == [PreparedReference.of(d) for d in allowed_documents()],
        "EXACT_ORIGINAL_THREE_REQUIRED",
    )
    return rows, docs


def grant(admission: Path, path: Path, mode: str) -> dict[str, Any]:
    rows, docs = eligible(admission)
    value = object_fields(
        storage.unseal(path),
        {
            "schema",
            "mode",
            "purpose",
            "reference",
            "predecessor_rights_sha256",
            "items",
            "processing_allowed",
            "environment",
        },
    )
    require(
        value["schema"] == "s41-processing-grant-v1"
        and value["mode"] == mode
        and value["purpose"] == PURPOSE
        and value["processing_allowed"] is True
        and value["environment"] == ENVIRONMENT
        and isinstance(value["reference"], str)
        and bool(value["reference"].strip())
        and value["predecessor_rights_sha256"]
        == file_hash(storage.private(admission / "rights.json"))
        and isinstance(value["items"], list)
        and len(value["items"]) == len(docs),
        "PROCESSING_GRANT_REQUIRED",
    )
    old = storage.read(admission / "rights.json")["items"]
    for row, doc, pair, previous in zip(rows, docs, value["items"], old, strict=True):
        require(isinstance(pair, list) and len(pair) == 2, "GRANT_ARTIFACTS_REQUIRED")
        expected = (
            raw_fingerprint(RawDocument.from_mapping(row["raw"])),
            PreparedReference.of(doc).snapshot_sha256,
        )
        for item, sha, predecessor in zip(pair, expected, previous, strict=True):
            right = RightsRecord.from_mapping(item)
            require(
                right.internal_allowed
                and right.artifact_sha256 == sha
                and right.terms_reference != predecessor["terms_reference"]
                and right.rights_notes != predecessor["rights_notes"],
                "PROCESSING_RIGHT_REVOKED_OR_MISMATCH",
            )
    return value


def build(admission: Path, grant_path: Path, output: Path, *, mode: str, limits: Limits) -> str:
    """Offline only. Does not create rights or approve limits on behalf of a person."""
    before = storage.hashes(admission, ("inputs.json", "rights.json"))
    grant_value = grant(admission, grant_path, mode)
    _, docs = eligible(admission)
    value = {
        "schema": SCHEMA,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "admission": str(storage.private(admission)),
        "admission_files": before,
        "inputs": [asdict(PreparedReference.of(d)) for d in docs],
        "grant_path": str(storage.private(grant_path)),
        "grant_sha256": fingerprint(grant_value),
        "mode": mode,
        "limits": asdict(limits),
        "methods": descriptors(mode),
        "software": software(),
        "policy": POLICY,
    }
    output = storage.create(output, (admission, grant_path.parent))
    storage.save(output / "plan.json", value)
    reopen(output)
    return fingerprint(value)


def reopen(directory: Path) -> tuple[dict[str, Any], list[PreparedDocument]]:
    value = object_fields(storage.unseal(directory / "plan.json"), FIELDS)
    require(
        value["schema"] == SCHEMA and value["policy"] == POLICY and value["software"] == software(),
        "PLAN_SOFTWARE_OR_POLICY_MISMATCH",
    )
    require(value["methods"] == descriptors(value["mode"]), "METHOD_CONFIGURATION_MISMATCH")
    try:
        Limits(**value["limits"])
    except (TypeError, KeyError) as error:
        raise ContractError("INVALID_LIMITS") from error
    admission = storage.private(Path(value["admission"]))
    require(
        storage.hashes(admission, ("inputs.json", "rights.json")) == value["admission_files"],
        "ADMISSION_CHANGED",
    )
    current = grant(admission, storage.private(Path(value["grant_path"])), value["mode"])
    require(fingerprint(current) == value["grant_sha256"], "GRANT_CHANGED")
    _, docs = eligible(admission)
    require(value["inputs"] == [asdict(PreparedReference.of(d)) for d in docs], "INPUT_CHANGED")
    return value, docs
