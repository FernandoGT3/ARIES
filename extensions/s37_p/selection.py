"""Admissão ARIE/1 + items S31; labels e execuções anteriores não são consultados."""

import sqlite3
from contextlib import closing
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from hashlib import sha256
from pathlib import Path
from typing import Any

from aries.contracts import ContractError, RawDocument
from aries.extraction.workflow import file_hash, source
from aries.functional_classification import identities, open_workspace
from aries.historical_pool import ContentPermission, observed_fingerprint
from aries.persistence.sqlite import APPLICATION_ID, _decode
from aries.preprocessing.contracts import fingerprint, raw_fingerprint
from aries.reaudit.policy import validate_resolution
from aries.repository import PersistenceError

from . import SCHEMA
from .storage import new_directory, read, safe, software, unchanged, write


@dataclass(frozen=True)
class SelectionParameters:
    limit: int = 20
    document_ids: tuple[str, ...] = ()
    source_ids: tuple[str, ...] = ()

    def validate(self) -> None:
        if type(self.limit) is not int or not 1 <= self.limit <= 1000:
            raise ContractError("INVALID_BATCH_LIMIT")
        for values in (self.document_ids, self.source_ids):
            if any(not isinstance(v, str) or not v for v in values) or len(set(values)) != len(
                values
            ):
                raise ContractError("INVALID_OR_DUPLICATE_FILTER")

    def to_mapping(self) -> dict[str, Any]:
        self.validate()
        return {
            "limit": self.limit,
            "document_ids": sorted(self.document_ids),
            "source_ids": sorted(self.source_ids),
        }


@dataclass(frozen=True)
class AdmittedDocumentReference:
    document_id: str
    document_version: str
    selection_key: str
    source: dict[str, Any]
    raw_sha256: str
    observed_sha256: str
    admission_file: str
    admission_sha256: str
    rights_sha256: str


def raw_documents(path: Path) -> list[RawDocument]:
    """RO: reusa o decoder que confere payload contra colunas e hashes ARIE/1."""
    path = safe(path)
    try:
        with closing(sqlite3.connect(path.as_uri() + "?mode=ro", uri=True)) as db:
            db.row_factory = sqlite3.Row
            if (
                db.execute("PRAGMA application_id").fetchone()[0] != APPLICATION_ID
                or db.execute("PRAGMA user_version").fetchone()[0] != 1
                or tuple(db.execute("PRAGMA integrity_check").fetchone()) != ("ok",)
                or db.execute("PRAGMA foreign_key_check").fetchall()
            ):
                raise ContractError("RAW_DATABASE_INTEGRITY")
            result = []
            for row in db.execute(
                "SELECT v.*, d.source_id, d.external_id FROM document_versions v "
                "JOIN documents d USING(document_id) ORDER BY v.document_id, v.document_version"
            ):
                raw = _decode(row)
                assert raw is not None
                result.append(raw)
            if len(result) != db.execute("SELECT count(*) FROM document_versions").fetchone()[0]:
                raise ContractError("RAW_ORPHAN_VERSION")
            return result
    except PersistenceError as error:
        raise ContractError("RAW_DATABASE_INTEGRITY") from error
    except sqlite3.Error as error:
        raise ContractError("RAW_DATABASE_UNAVAILABLE") from error


def history_inventory(history: Path, workspace: Path) -> tuple[set[str], dict[str, str]]:
    history, workspace = safe(history), safe(workspace)
    if not history.is_dir() or history == workspace or history.is_relative_to(workspace):
        raise ContractError("HISTORY_REQUIRED")
    excluded: set[str] = set()
    files: dict[str, str] = {}
    for path in sorted(history.rglob("*")):
        if path.suffix not in {".sqlite3", ".sqlite", ".db"} or path.is_relative_to(workspace):
            continue
        path = safe(path)
        with closing(sqlite3.connect(path.as_uri() + "?mode=ro", uri=True)) as db:
            if db.execute("PRAGMA application_id").fetchone()[0] != APPLICATION_ID:
                continue
        files[str(path)] = file_hash(path)
        for raw in raw_documents(path):
            excluded.update(identities(raw))
    if not files:
        raise ContractError("HISTORY_REQUIRED")
    unchanged(files)
    return excluded, files


def discover(
    workspace: Path, history: Path, parameters: SelectionParameters
) -> tuple[dict[str, Any], dict[str, RawDocument], dict[str, str]]:
    parameters.validate()
    workspace = safe(workspace)
    open_workspace(workspace)
    excluded, files = history_inventory(history, workspace)
    files.update(
        {str(workspace / n): file_hash(workspace / n) for n in ("raw.sqlite3", "workspace.json")}
    )
    raws = raw_documents(workspace / "raw.sqlite3")
    items = {p.name: p for p in (workspace / "items").iterdir()}
    if any(p.suffix != ".json" or not p.is_file() for p in items.values()):
        raise ContractError("INVALID_ADMISSION_DIRECTORY")
    selected: list[dict[str, Any]] = []
    decisions = []
    documents = {}
    encountered = set()
    for raw in raws:
        key = sha256((raw.document_id + ":" + raw.document_version).encode()).hexdigest()
        name = key + ".json"
        reason = "ELIGIBLE"
        ref = None
        if name not in items:
            reason = "NOT_ADMITTED"
        else:
            encountered.add(name)
            item = read(items[name])
            files[str(items[name])] = file_hash(items[name])
            if (
                item.get("document_id"),
                item.get("document_version"),
                item.get("observed_sha256"),
            ) != (raw.document_id, raw.document_version, observed_fingerprint(raw)):
                raise ContractError("ADMISSION_IDENTITY_OR_HASH_MISMATCH")
            if item.get("permission") is None or item.get("rights") is None:
                reason = "RIGHTS_MISSING"
            else:
                permission = ContentPermission.from_mapping(item["permission"])
                validate_resolution(raw, item["rights"], permission)
                if (
                    permission.observed_sha256 != observed_fingerprint(raw)
                    or permission.source_id != raw.source_id
                    or permission.external_id != raw.external_id
                ):
                    raise ContractError("RIGHTS_IDENTITY_MISMATCH")
                if (
                    permission.internal_storage is not True
                    or permission.internal_display is not True
                ):
                    reason = "RIGHTS_NOT_GRANTED"
                else:
                    ref = AdmittedDocumentReference(
                        raw.document_id,
                        raw.document_version,
                        key,
                        source(raw),
                        raw_fingerprint(raw),
                        observed_fingerprint(raw),
                        "items/" + name,
                        files[str(items[name])],
                        fingerprint(item["rights"]),
                    )
        if reason == "ELIGIBLE" and identities(raw) & excluded:
            reason = "HISTORICAL_OVERLAP"
        if reason == "ELIGIBLE" and (
            (parameters.document_ids and raw.document_id not in parameters.document_ids)
            or (parameters.source_ids and raw.source_id not in parameters.source_ids)
        ):
            reason = "FILTERED_OUT"
        if reason == "ELIGIBLE" and len(selected) >= parameters.limit:
            reason = "LIMIT_REACHED"
        if reason == "ELIGIBLE":
            assert ref is not None
            selected.append(asdict(ref))
            documents[key] = raw
        decisions.append(
            {
                "selection_key": key,
                "document_id": raw.document_id,
                "document_version": raw.document_version,
                "reason": reason,
            }
        )
    if set(items) != encountered:
        raise ContractError("ADMITTED_RAW_MISSING_OR_DUPLICATE_REFERENCE")
    unknown = set(parameters.document_ids) - {r.document_id for r in raws}
    for identity in sorted(unknown):
        decisions.append({"document_id": identity, "reason": "REQUESTED_DOCUMENT_MISSING"})
    manifest = {
        "schema_version": SCHEMA,
        "method": "identity-version-ascending-v1",
        "parameters": parameters.to_mapping(),
        "selected": selected,
        "decisions": decisions,
    }
    unchanged(files)
    return manifest, documents, files


def plan(
    workspace: Path, history: Path, output: Path, parameters: SelectionParameters
) -> dict[str, Any]:
    manifest, _, files = discover(workspace, history, parameters)
    output = new_directory(output, (workspace, history))
    write(output, "manifest.json", manifest)
    write(
        output,
        "plan.json",
        {
            "schema_version": SCHEMA,
            "created_at": datetime.now(timezone.utc).isoformat(),
            "workspace": str(safe(workspace)),
            "history": str(safe(history)),
            "input_files": files,
            "software": software(),
            "manifest_sha256": fingerprint(manifest),
        },
    )
    return {
        "selected_count": len(manifest["selected"]),
        "manifest_sha256": fingerprint(manifest),
        "decisions": manifest["decisions"],
    }


def reopen_plan(directory: Path) -> tuple[dict[str, Any], dict[str, RawDocument], dict[str, Any]]:
    receipt, manifest = read(directory / "plan.json"), read(directory / "manifest.json")
    if receipt["schema_version"] != SCHEMA or receipt["software"] != software():
        raise ContractError("PLAN_SOFTWARE_OR_SCHEMA_MISMATCH")
    if receipt["manifest_sha256"] != fingerprint(manifest):
        raise ContractError("PLAN_MANIFEST_MISMATCH")
    params = manifest["parameters"]
    fresh, documents, files = discover(
        Path(receipt["workspace"]),
        Path(receipt["history"]),
        SelectionParameters(
            params["limit"], tuple(params["document_ids"]), tuple(params["source_ids"])
        ),
    )
    if fresh != manifest or files != receipt["input_files"]:
        raise ContractError("ADMISSION_RIGHTS_OR_INVENTORY_CHANGED")
    return manifest, documents, receipt
