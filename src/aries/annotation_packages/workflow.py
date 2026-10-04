"""Disco privado S22, verificação histórica isolada S21 e recibos exclusivos."""

import json
import os
import platform
import stat
import subprocess
import sys
from dataclasses import dataclass
from datetime import datetime, timezone
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any

from aries.annotation.audited import AuditedSamplerInput
from aries.annotation.review import REVIEWERS
from aries.annotation.workflow import write_artifact
from aries.annotation_packages import build, require_internal_permissions, verify
from aries.calibration_selection.workflow import load_inputs
from aries.classification.contracts import instant_from_json, object_fields
from aries.classification.corpus import read_json
from aries.contracts import ContractError
from aries.historical_cli import software_snapshot
from aries.preprocessing.contracts import fingerprint

ROOT = Path(__file__).resolve().parents[3]
FILES = {
    "reviewer-A.json",
    "reviewer-B.json",
    "mapping.json",
    "execution.json",
    "software.json",
    "readiness.json",
}
HISTORICAL_RUNNER = """
import socket, sys
def forbidden(*args, **kwargs):
    raise RuntimeError('S22_FORBIDDEN_OPERATION')
socket.socket.connect = forbidden
socket.socket.connect_ex = forbidden
socket.create_connection = forbidden
socket.getaddrinfo = forbidden
import aries.calibration_selection as selection
import aries.calibration_selection.selector as selector
selection.select = forbidden
selection.choose = forbidden
selector.choose = forbidden
from aries.calibration_selection.__main__ import main
sys.exit(main(sys.argv[1:]))
"""


@dataclass(frozen=True)
class Inputs:
    base: Path
    audits: tuple[Path, ...]
    run: Path
    capacity_proof: Path
    selection: Path
    design: Path = ROOT / "config/calibration-design-v2.json"
    plan: Path = ROOT / "config/calibration-selection-v1.json"


def no_symlinks(path: Path) -> None:
    if any(p.is_symlink() for p in (path, *path.parents)):
        raise ContractError("packages: symlink não permitido")


def historical_verify(inputs: Inputs) -> dict[str, Any]:
    """Executa o verificador S21 original com src/config exatamente como registrados."""
    software = read_json(inputs.selection / "software.json")
    files = software["files"]
    if not isinstance(files, dict) or software["tree_sha256"] != fingerprint(files):
        raise ContractError("packages: snapshot S21 inválido")
    with TemporaryDirectory(prefix="aries-s21-verifier-") as folder:
        root = Path(folder)
        for name, checksum in files.items():
            relative = Path(name)
            if (
                not relative.parts
                or relative.is_absolute()
                or ".." in relative.parts
                or relative.parts[0] not in {"src", "config"}
                or relative.suffix not in {".py", ".json"}
            ):
                raise ContractError("packages: caminho do snapshot S21 inválido")
            source = ROOT / relative
            no_symlinks(source)
            content = source.read_bytes()
            if sha256(content).hexdigest() != checksum:
                raise ContractError("packages: fonte histórica S21 modificada")
            target = root / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(content)
        args = [
            sys.executable,
            "-c",
            HISTORICAL_RUNNER,
            "verify",
            "--base",
            str(inputs.base.absolute()),
            "--audits",
            *(str(p.absolute()) for p in inputs.audits),
            "--run",
            str(inputs.run.absolute()),
            "--capacity-proof",
            str(inputs.capacity_proof.absolute()),
            "--output",
            str(inputs.selection.absolute()),
            "--design",
            str(inputs.design.absolute()),
            "--historical-plan",
            str(inputs.plan.absolute()),
        ]
        completed = subprocess.run(
            args,
            cwd=root,
            capture_output=True,
            text=True,
            check=False,
            env={
                "PATH": os.defpath,
                "PYTHONPATH": str(root / "src"),
                "PYTHONDONTWRITEBYTECODE": "1",
            },
        )
        if completed.returncode:
            raise ContractError("packages: verificação histórica independente S21 falhou")
        result: dict[str, Any] = json.loads(completed.stdout)
        if result.get("status") != "VERIFIED_LOCALLY" or result.get("selected_count") != 60:
            raise ContractError("packages: resultado S21 inválido")
        return result


def reopen(
    inputs: Inputs,
) -> tuple[dict[str, Any], AuditedSamplerInput, object, object, dict[str, Any]]:
    design, plan = read_json(inputs.design), read_json(inputs.plan)
    view, _, lineage = load_inputs(
        inputs.base, list(inputs.audits), inputs.run, design, plan, inputs.capacity_proof
    )
    selection = read_json(inputs.selection / "manifest.json")
    require_internal_permissions(selection, view)
    historical = historical_verify(inputs)
    if selection["manifest_sha256"] != historical["manifest_sha256"]:
        raise ContractError("packages: seleção mudou durante reabertura")
    return selection, view, design, plan, lineage


def protocol_files() -> dict[str, str]:
    return {
        key: sha256((ROOT / "docs" / name).read_bytes()).hexdigest()
        for key, name in {
            "task_guide": "classification-task-v1.md",
            "annotation_protocol": "classification-annotation-protocol-v1.md",
        }.items()
    }


def private_layout(directory: Path) -> None:
    no_symlinks(directory)
    if not directory.is_dir() or stat.S_IMODE(directory.stat().st_mode) != 0o700:
        raise ContractError("packages: diretório privado deve ser 0700")
    if {p.name for p in directory.iterdir()} != FILES:
        raise ContractError("packages: bundle incompleto ou arquivos extras")
    for path in directory.iterdir():
        if path.is_symlink() or not path.is_file() or stat.S_IMODE(path.stat().st_mode) != 0o600:
            raise ContractError("packages: arquivo privado deve ser regular 0600")


def verify_bundle(directory: Path, inputs: Inputs) -> dict[str, Any]:
    private_layout(directory)
    selection, view, design, plan, lineage = reopen(inputs)
    mapping = read_json(directory / "mapping.json")
    packages = {r: read_json(directory / (r + ".json")) for r in REVIEWERS}
    report = verify(mapping, packages, selection, view, design, plan, lineage, protocol_files())
    recorded = read_json(directory / "readiness.json")
    if fingerprint(recorded) != fingerprint(report):
        raise ContractError("packages: readiness divergente")
    software = object_fields(
        read_json(directory / "software.json"), {"commit", "dirty", "files", "tree_sha256"}
    )
    current = software_snapshot()
    if (
        software["files"] != current["files"]
        or software["tree_sha256"] != fingerprint(software["files"])
        or type(software["dirty"]) is not bool
        or (
            software["commit"] is not None
            and (
                not isinstance(software["commit"], str)
                or len(software["commit"]) != 40
                or any(c not in "0123456789abcdef" for c in software["commit"])
            )
        )
    ):
        raise ContractError("packages: software divergente; usar checkout da execução")
    receipt = object_fields(
        read_json(directory / "execution.json"),
        {
            "schema_version",
            "status",
            "created_at",
            "python",
            "authorization",
            "artifacts",
            "execution_sha256",
        },
    )
    instant_from_json(receipt["created_at"])
    expected_hashes = {
        name: sha256((directory / name).read_bytes()).hexdigest()
        for name in sorted(FILES - {"execution.json"})
    }
    if (
        receipt["schema_version"] != "annotation-package-execution-v1"
        or receipt["status"] != "complete"
        or receipt["authorization"] != "S22_PRIVATE_PREPARATION_ONLY"
        or not isinstance(receipt["python"], str)
        or not receipt["python"]
        or receipt["artifacts"] != expected_hashes
        or receipt["execution_sha256"]
        != fingerprint({k: v for k, v in receipt.items() if k != "execution_sha256"})
    ):
        raise ContractError("packages: recibo incompleto ou divergente")
    return report


def create_bundle(
    output: Path, inputs: Inputs, *, confirm_preparation: bool = False
) -> dict[str, Any]:
    if confirm_preparation is not True:
        raise ContractError("packages: autorização explícita de preparação obrigatória")
    no_symlinks(output)
    if output.exists():
        raise ContractError("packages: destino já existe")
    selection, view, design, plan, lineage = reopen(inputs)
    mapping, packages = build(selection, view, design, plan, lineage, protocol_files())
    report = verify(mapping, packages, selection, view, design, plan, lineage, protocol_files())
    output.mkdir(mode=0o700)
    write_artifact(output / "mapping.json", mapping)
    for reviewer, package in packages.items():
        write_artifact(output / (reviewer + ".json"), package)
    write_artifact(output / "software.json", software_snapshot())
    write_artifact(output / "readiness.json", report)
    receipt = {
        "schema_version": "annotation-package-execution-v1",
        "status": "complete",
        "created_at": datetime.now(timezone.utc).isoformat(),
        "python": platform.python_version(),
        "authorization": "S22_PRIVATE_PREPARATION_ONLY",
        "artifacts": {
            name: sha256((output / name).read_bytes()).hexdigest()
            for name in sorted(FILES - {"execution.json"})
        },
    }
    write_artifact(output / "execution.json", {**receipt, "execution_sha256": fingerprint(receipt)})
    return verify_bundle(output, inputs)
