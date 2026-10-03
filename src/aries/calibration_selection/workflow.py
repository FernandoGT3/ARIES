"""Fronteira de arquivos S21: replay S19/S20, persistência exclusiva e reabertura."""

import json
import platform
import re
import sqlite3
import unicodedata
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from aries.annotation.audited import AuditedSamplerInput
from aries.annotation.workflow import write_artifact
from aries.calibration_capacity import report as capacity_report
from aries.calibration_selection import CHECKPOINT, select, verify
from aries.classification.contracts import instant_from_json, object_fields
from aries.classification.corpus import read_json
from aries.contracts import ContractError
from aries.ecdc_capacity.workflow import audited_capacity_view
from aries.historical_cli import software_snapshot
from aries.historical_pool import ContentPermission
from aries.preprocessing.contracts import fingerprint


def load_inputs(
    base: Path, audits: list[Path], run: Path, design: object, plan: object, proof_path: Path
) -> tuple[AuditedSamplerInput, dict[str, Any], dict[str, Any]]:
    recorded = read_json(proof_path)
    proof = capacity_report(base, audits, run, design, plan)
    if fingerprint(recorded) != fingerprint(proof):
        raise ContractError("selection: prova S20 não reproduzida")
    view, frame, _ = audited_capacity_view(base, audits, run, plan)
    if view.view_sha256 != proof["audited_view_sha256"]:
        raise ContractError("selection: vista alterada durante leitura")
    lineage = {
        "s19_frame_sha256": frame["frame_sha256"],
        "s19_verdict": proof["s19_diagnostic"]["verdict"],
        "s20_report_sha256": fingerprint(proof),
        "s20_verdict": proof["verdict"],
    }
    return view, proof, lineage


def verify_permissions(payload: dict[str, Any], view: AuditedSamplerInput) -> None:
    """Disk boundary additionally verifies all three independent content permissions."""
    rows = {row["prepared"]["prepared_id"]: row for row in view.rows}
    for selected in payload["selected"]:
        row = rows.get(selected["prepared"]["prepared_id"])
        if row is None:
            raise ContractError("selection: auditoria individual ausente")
        permission = ContentPermission.from_mapping(row["permission"])
        if (
            permission.internal_storage is not True
            or permission.internal_display is not True
            or permission.annotation_display is not True
            or json.loads(row["raw"]["metadata_json"] or "{}").get("content_scope")
            == "reference_only"
            or row["item_sha256"] != selected["audit_item_sha256"]
        ):
            raise ContractError("selection: direitos individuais incompatíveis")


def create_bundle(
    output: Path,
    view: AuditedSamplerInput,
    design: object,
    plan: object,
    lineage: dict[str, Any],
    *,
    confirm_human_checkpoint: bool = False,
) -> dict[str, Any]:
    result, diagnostic = select(
        view, design, plan, lineage, confirm_human_checkpoint=confirm_human_checkpoint
    )
    if result is not None:
        verify_permissions(result, view)
    # Exclusive directory even for identical replay; never reuse a partial attempt.
    output.mkdir(mode=0o700)
    if result is None:
        write_artifact(output / "diagnostic.json", diagnostic)
        return {"status": "NOT_CREATED", "selected_count": 0, "feasible": False}
    software = software_snapshot()
    write_artifact(output / "software.json", software)
    write_artifact(output / "manifest.json", result)
    receipt = {
        "schema_version": "calibration-selection-execution-v1",
        "status": "complete",
        "created_at": datetime.now(timezone.utc).isoformat(),
        "human_checkpoint": CHECKPOINT,
        "manifest_sha256": result["manifest_sha256"],
        "software_sha256": fingerprint(software),
        "runtime": {
            "implementation": platform.python_implementation(),
            "python": platform.python_version(),
            "sqlite": sqlite3.sqlite_version,
            "unicode": unicodedata.unidata_version,
        },
        "selected_count": 60,
    }
    write_artifact(output / "execution.json", {**receipt, "execution_sha256": fingerprint(receipt)})
    return verify_bundle(output, view, design, plan, lineage)


def verify_bundle(
    directory: Path,
    view: AuditedSamplerInput,
    design: object,
    plan: object,
    lineage: dict[str, Any],
) -> dict[str, Any]:
    if {p.name for p in directory.iterdir()} != {
        "manifest.json",
        "execution.json",
        "software.json",
    }:
        raise ContractError("selection: bundle incompleto ou com arquivos extras")
    receipt = object_fields(
        read_json(directory / "execution.json"),
        {
            "schema_version",
            "status",
            "created_at",
            "human_checkpoint",
            "manifest_sha256",
            "software_sha256",
            "runtime",
            "selected_count",
            "execution_sha256",
        },
    )
    instant_from_json(receipt["created_at"])
    runtime = object_fields(receipt["runtime"], {"implementation", "python", "sqlite", "unicode"})
    if any(not isinstance(v, str) or not v for v in runtime.values()):
        raise ContractError("selection: runtime ausente")
    software = object_fields(
        read_json(directory / "software.json"), {"commit", "dirty", "files", "tree_sha256"}
    )
    if (
        not isinstance(software["files"], dict)
        or type(software["dirty"]) is not bool
        or (
            software["commit"] is not None
            and (
                not isinstance(software["commit"], str)
                or not re.fullmatch(r"[a-f0-9]{40}", software["commit"])
            )
        )
        or software["tree_sha256"] != fingerprint(software["files"])
        or software["files"] != software_snapshot()["files"]
        or receipt["software_sha256"] != fingerprint(software)
        or receipt["execution_sha256"]
        != fingerprint({k: v for k, v in receipt.items() if k != "execution_sha256"})
        or receipt["schema_version"] != "calibration-selection-execution-v1"
        or receipt["status"] != "complete"
        or fingerprint(receipt["human_checkpoint"]) != fingerprint(CHECKPOINT)
        or type(receipt["selected_count"]) is not int
        or receipt["selected_count"] != 60
    ):
        raise ContractError("selection: recibo/software divergente; usar checkout da execução")
    payload = read_json(directory / "manifest.json")
    result = verify(payload, view, design, plan, lineage)
    verify_permissions(payload, view)
    if receipt["manifest_sha256"] != result["manifest_sha256"]:
        raise ContractError("selection: recibo de outro manifesto")
    return result
