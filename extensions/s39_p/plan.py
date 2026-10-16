"""Plano prospectivo persistido antes dos resultados; reabertura sem preparação."""

from dataclasses import asdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from uuid import UUID, uuid4

from aries.classification.contracts import PreparedReference, instant_from_json, object_fields
from aries.contracts import ContractError
from aries.preprocessing import PreparedDocument
from aries.preprocessing.contracts import fingerprint

from . import SCHEMA, history
from .inputs import open_inputs
from .methods import Method, method_list
from .storage import create, hashes, private, save, software, unseal

INPUT_FILES = ("inputs.json", "rights.json")
POLICY = {
    "live_authorized": False,
    "generation_retries": 0,
    "serial": True,
    "expected_method_failure": "CONTINUE_OTHER_METHOD",
    "integrity_or_unexpected_failure": "INVALIDATE_BATCH",
    "scientific_evaluation": "NOT_PERFORMED",
    "input_scope": "AUTHOR_SYNTHETIC_ONLY",
}
PLAN_FIELDS = {
    "schema",
    "experiment_id",
    "created_at",
    "admission_directory",
    "input_files",
    "inputs",
    "methods",
    "policy",
    "software",
    "historical",
}


def build(
    admission: Path, output: Path, methods: tuple[Method, ...], *, historical: Path | None = None
) -> str:
    before = hashes(admission, INPUT_FILES)
    _, documents = open_inputs(admission)
    descriptors = [m.descriptor() for m in methods]
    method_list(descriptors)
    replay = any(m.mode == "HISTORICAL_REPLAY" for m in methods)
    if replay != (historical is not None):
        raise ContractError("HISTORICAL_ORIGIN_REQUIRED_ONLY_FOR_REPLAY")
    provenance = None
    if historical is not None:
        history.reopen(historical, documents)
        provenance = {
            "directory": str(private(historical)),
            "files": hashes(historical, history.FILES),
        }
    value = {
        "schema": SCHEMA,
        "experiment_id": str(uuid4()),
        "created_at": datetime.now(timezone.utc).isoformat(),
        "admission_directory": str(private(admission)),
        "input_files": before,
        "inputs": [asdict(PreparedReference.of(p)) for p in documents],
        "methods": descriptors,
        "policy": POLICY.copy(),
        "software": software(),
        "historical": provenance,
    }
    if hashes(admission, INPUT_FILES) != before:
        raise ContractError("INPUT_CHANGED_DURING_PLAN")
    output = create(output, (admission,) + ((historical,) if historical is not None else ()))
    save(output / "plan.json", value)
    reopen(output)
    return fingerprint(value)


def reopen(directory: Path) -> tuple[dict[str, Any], list[PreparedDocument]]:
    value = object_fields(unseal(directory / "plan.json"), PLAN_FIELDS)
    if value["schema"] != SCHEMA or value["software"] != software() or value["policy"] != POLICY:
        raise ContractError("PLAN_SCHEMA_SOFTWARE_OR_POLICY_MISMATCH")
    try:
        if str(UUID(value["experiment_id"])) != value["experiment_id"]:
            raise ValueError
    except (ValueError, TypeError, AttributeError) as error:
        raise ContractError("INVALID_EXPERIMENT_ID") from error
    instant_from_json(value["created_at"])
    methods = method_list(value["methods"])
    admission = private(Path(value["admission_directory"]))
    before = hashes(admission, INPUT_FILES)
    _, documents = open_inputs(admission)
    if before != value["input_files"] or hashes(admission, INPUT_FILES) != before:
        raise ContractError("ADMISSION_OR_RIGHTS_CHANGED")
    if value["inputs"] != [asdict(PreparedReference.of(p)) for p in documents]:
        raise ContractError("PLAN_SNAPSHOT_MISMATCH")
    replay = any(m.mode == "HISTORICAL_REPLAY" for m in methods)
    if replay:
        origin = object_fields(value["historical"], {"directory", "files"})
        source = private(Path(origin["directory"]))
        if origin["files"] != hashes(source, history.FILES):
            raise ContractError("HISTORICAL_SOURCE_CHANGED")
        history.reopen(source, documents)
    elif value["historical"] is not None:
        raise ContractError("UNEXPECTED_HISTORICAL_SOURCE")
    return value, documents
