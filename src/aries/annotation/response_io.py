"""I/O S23 exclusivo, fontes históricas verificadas e import futuro opt-in."""

import json
import os
import stat
import subprocess
import sys
from datetime import datetime, timezone
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any, Sequence

from aries.annotation.checkpoint import Context, IntegrationError, dossier
from aries.annotation.contracts import HumanAnnotation
from aries.annotation.responses import integrate
from aries.annotation.workflow import write_artifact
from aries.annotation_packages.workflow import ROOT, Inputs, no_symlinks, reopen
from aries.classification.contracts import instant_from_json, object_fields
from aries.classification.corpus import read_json
from aries.historical_cli import software_snapshot
from aries.preprocessing.contracts import fingerprint

S22_REVISION = "877ba80dcce5e68c3a35700ce19879b385128616"
RUNNER = """
import json, socket, sys
from pathlib import Path
def forbidden(*args, **kwargs):
    raise RuntimeError('S23_FORBIDDEN_OPERATION')
socket.socket.connect = forbidden
socket.socket.connect_ex = forbidden
socket.create_connection = forbidden
socket.getaddrinfo = forbidden
import aries.calibration_selection as selection
selection.select = selection.choose = forbidden
import aries.calibration_selection.selector as selector
selector.choose = forbidden
from aries.annotation_packages.workflow import Inputs, verify_bundle
v = json.loads(sys.argv[1])
inputs = Inputs(Path(v['base']), tuple(map(Path,v['audits'])), Path(v['run']),
                Path(v['proof']), Path(v['selection']), Path(v['design']), Path(v['plan']))
print(json.dumps(verify_bundle(Path(v['bundle']), inputs)))
"""


def read_private(path: Path) -> dict[str, Any]:
    no_symlinks(path)
    if not path.is_file() or stat.S_IMODE(path.stat().st_mode) != 0o600:
        raise IntegrationError("PRIVATE_FILE_REQUIRED")
    payload = read_json(path)
    if not isinstance(payload, dict):
        raise IntegrationError("SCHEMA_VIOLATION")
    return payload


def load_context(bundle: Path, inputs: Inputs) -> Context:
    """Nunca regenera S22. O verificador original confere recibo/software/docs históricos."""
    mapping = read_private(bundle / "mapping.json")
    software = read_private(bundle / "software.json")
    files = software["files"]
    if not isinstance(files, dict) or software["tree_sha256"] != fingerprint(files):
        raise IntegrationError("SOFTWARE_INTEGRITY_MISMATCH")
    with TemporaryDirectory(prefix="aries-s22-verifier-") as directory:
        root = Path(directory)
        for name, checksum in files.items():
            relative = Path(name)
            if (
                not relative.parts
                or relative.is_absolute()
                or ".." in relative.parts
                or relative.parts[0] not in {"src", "config"}
                or relative.suffix not in {".py", ".json"}
            ):
                raise IntegrationError("SOFTWARE_PATH_INVALID")
            no_symlinks(ROOT / relative)
            content = (ROOT / relative).read_bytes()
            if sha256(content).hexdigest() != checksum:
                raise IntegrationError("HISTORICAL_SOURCE_MODIFIED")
            target = root / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(content)
        for key, name in {
            "task_guide": "classification-task-v1.md",
            "annotation_protocol": "classification-annotation-protocol-v1.md",
        }.items():
            content = subprocess.check_output(
                ["git", "show", S22_REVISION + ":docs/" + name],
                cwd=ROOT,
                stderr=subprocess.DEVNULL,
            )
            if sha256(content).hexdigest() != mapping["protocol_files"][key]:
                raise IntegrationError("HISTORICAL_PROTOCOL_MISMATCH")
            (root / "docs").mkdir(exist_ok=True)
            (root / "docs" / name).write_bytes(content)
        args = {
            k: str(p.absolute())
            for k, p in {
                "base": inputs.base,
                "run": inputs.run,
                "proof": inputs.capacity_proof,
                "selection": inputs.selection,
                "design": inputs.design,
                "plan": inputs.plan,
                "bundle": bundle,
            }.items()
        }
        payload: dict[str, Any] = {**args, "audits": [str(p.absolute()) for p in inputs.audits]}
        completed = subprocess.run(
            [sys.executable, "-c", RUNNER, json.dumps(payload)],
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
            raise IntegrationError("SOURCE_EVIDENCE_INCOMPLETE")
        verified = json.loads(completed.stdout)
    selection, view, design, plan, lineage = reopen(inputs)
    context = Context(
        selection,
        view,
        design,
        plan,
        lineage,
        mapping,
        {r: read_private(bundle / (r + ".json")) for r in ("reviewer-A", "reviewer-B")},
        mapping["protocol_files"],
        read_private(bundle / "execution.json")["execution_sha256"],
    )
    binding = context.binding()
    if (
        binding["mapping_sha256"] != verified["mapping_sha256"]
        or binding["package_sha256"] != verified["package_sha256"]
    ):
        raise IntegrationError("BUNDLE_CHANGED_DURING_READ")
    return context


def write_bundle(output: Path, artifacts: dict[str, Any]) -> None:
    no_symlinks(output)
    output.mkdir(mode=0o700)
    for name, value in artifacts.items():
        write_artifact(output / name, value)
    write_artifact(output / "software.json", software_snapshot())
    receipt = {
        "schema_version": "annotation-integration-execution-v1",
        "created_at": datetime.now(timezone.utc).isoformat(),
        "artifacts": {
            name: sha256((output / name).read_bytes()).hexdigest()
            for name in sorted({*artifacts, "software.json"})
        },
    }
    write_artifact(
        output / "execution.json",
        {
            **receipt,
            "execution_sha256": fingerprint(receipt),
        },
    )


def verify_files(directory: Path, names: set[str]) -> None:
    no_symlinks(directory)
    if not directory.is_dir() or stat.S_IMODE(directory.stat().st_mode) != 0o700:
        raise IntegrationError("PRIVATE_DIRECTORY_REQUIRED")
    if {p.name for p in directory.iterdir()} != names | {"software.json", "execution.json"}:
        raise IntegrationError("BUNDLE_INCOMPLETE")
    for path in directory.iterdir():
        read_private(path)
    software = read_private(directory / "software.json")
    object_fields(software, {"files", "tree_sha256", "commit", "dirty"})
    if (
        software["tree_sha256"] != fingerprint(software["files"])
        or software["files"] != software_snapshot()["files"]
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
        raise IntegrationError("SOFTWARE_INTEGRITY_MISMATCH")
    receipt = object_fields(
        read_private(directory / "execution.json"),
        {
            "schema_version",
            "created_at",
            "artifacts",
            "execution_sha256",
        },
    )
    instant_from_json(receipt["created_at"])
    if (
        receipt["schema_version"] != "annotation-integration-execution-v1"
        or receipt["execution_sha256"]
        != fingerprint({k: v for k, v in receipt.items() if k != "execution_sha256"})
        or receipt["artifacts"]
        != {
            name: sha256((directory / name).read_bytes()).hexdigest()
            for name in sorted(names | {"software.json"})
        }
    ):
        raise IntegrationError("RECEIPT_INTEGRITY_MISMATCH")


def inspect(output: Path, context: Context) -> dict[str, Any]:
    report = dossier(context)
    write_bundle(output, {"checkpoint.json": report["checkpoint"], "dossier.json": report})
    return verify_inspection(output, context)


def verify_inspection(directory: Path, context: Context) -> dict[str, Any]:
    verify_files(directory, {"checkpoint.json", "dossier.json"})
    expected = dossier(context)
    if fingerprint(read_private(directory / "dossier.json")) != fingerprint(
        expected
    ) or fingerprint(read_private(directory / "checkpoint.json")) != fingerprint(
        expected["checkpoint"]
    ):
        raise IntegrationError("CHECKPOINT_DOSSIER_MISMATCH")
    return {
        k: expected[k]
        for k in (
            "status",
            "human_checkpoint",
            "ready_for_human_annotation",
            "human_annotation",
            "imported_responses",
        )
    }


def import_batch(
    output: Path,
    batch: object,
    checkpoint: object,
    context: Context,
    *,
    history: Sequence[HumanAnnotation] | None = None,
    confirm_import: bool = False,
) -> dict[str, Any]:
    if confirm_import is not True:
        raise IntegrationError("EXPLICIT_IMPORT_REQUIRED")
    if history is None:
        raise IntegrationError("EXPLICIT_HISTORY_REQUIRED")
    result = integrate(batch, checkpoint, context, history=history)
    write_bundle(
        output,
        {"source-batch.json": batch, "checkpoint.json": checkpoint, "integrated.json": result},
    )
    return verify_import(output, context, history=history)


def verify_import(
    directory: Path,
    context: Context,
    *,
    history: Sequence[HumanAnnotation] = (),
) -> dict[str, Any]:
    verify_files(directory, {"source-batch.json", "checkpoint.json", "integrated.json"})
    expected = integrate(
        read_private(directory / "source-batch.json"),
        read_private(directory / "checkpoint.json"),
        context,
        history=history,
    )
    if fingerprint(read_private(directory / "integrated.json")) != fingerprint(expected):
        raise IntegrationError("INTEGRATION_INTEGRITY_MISMATCH")
    diagnostic: dict[str, Any] = expected["diagnostic"]
    return diagnostic  # No human contents in CLI output.


def load_history(directories: list[Path], context: Context) -> tuple[HumanAnnotation, ...]:
    history: tuple[HumanAnnotation, ...] = ()
    for directory in directories:
        verify_import(directory, context, history=history)
        rows = read_private(directory / "integrated.json")["annotations"]
        history += tuple(HumanAnnotation.from_mapping(a) for a in rows)
    return history
