"""I/O S24 privado; reutiliza verificadores históricos sem reescrever snapshots."""

import os
import subprocess
import sys
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any

from aries.annotation.checkpoint import Context, IntegrationError, validate_checkpoint
from aries.annotation.checkpoint import dossier as s23_dossier
from aries.annotation.response_io import load_context, read_private, verify_files, write_bundle
from aries.annotation_packages.workflow import ROOT, Inputs, no_symlinks
from aries.preprocessing.contracts import fingerprint
from aries.reviewer_presentation import build, dossier, pending_checkpoint, predecessor, verify

FILES = {
    "presentation-plan.json",
    "reviewer-A.json",
    "reviewer-B.json",
    "checkpoint.json",
    "dossier.json",
    "readiness.json",
}
HISTORICAL_RUNNER = """
import socket, sys
from pathlib import Path
def forbidden(*a, **k):
    raise RuntimeError('S24_NETWORK_FORBIDDEN')
socket.socket.connect = socket.socket.connect_ex = socket.create_connection = socket.getaddrinfo = forbidden
from aries.annotation.response_io import verify_files
verify_files(Path(sys.argv[1]), {'checkpoint.json', 'dossier.json'})
"""


def verify_s23_layout(directory: Path) -> None:
    """Verificador original S23 em snapshot exato; adições S24 não alteram seu recibo."""
    software = read_private(directory / "software.json")
    files = software["files"]
    if not isinstance(files, dict) or software["tree_sha256"] != fingerprint(files):
        raise IntegrationError("HISTORICAL_SOFTWARE_INVALID")
    with TemporaryDirectory(prefix="aries-s23-verifier-") as folder:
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
                raise IntegrationError("HISTORICAL_SOFTWARE_PATH_INVALID")
            no_symlinks(ROOT / relative)
            content = (ROOT / relative).read_bytes()
            if sha256(content).hexdigest() != checksum:
                raise IntegrationError("HISTORICAL_SOURCE_MODIFIED")
            target = root / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(content)
        completed = subprocess.run(
            [sys.executable, "-c", HISTORICAL_RUNNER, str(directory.absolute())],
            cwd=root,
            capture_output=True,
            check=False,
            env={
                "PATH": os.defpath,
                "PYTHONPATH": str(root / "src"),
                "PYTHONDONTWRITEBYTECODE": "1",
            },
        )
        if completed.returncode:
            raise IntegrationError("HISTORICAL_S23_LAYOUT_INVALID")


def load_s23(s22: Path, inputs: Inputs, s23: Path) -> Context:
    context = load_context(s22, inputs)
    verify_s23_layout(s23)
    expected = s23_dossier(context)
    if fingerprint(read_private(s23 / "dossier.json")) != fingerprint(expected) or fingerprint(
        read_private(s23 / "checkpoint.json")
    ) != fingerprint(expected["checkpoint"]):
        raise IntegrationError("HISTORICAL_S23_CHECKPOINT_MISMATCH")
    return context


def verify_rejection(path: Path, context: Context) -> dict[str, Any]:
    value = read_private(path)
    validate_checkpoint(value, context)
    predecessor(value, context)
    return value


def verify_bundle(output: Path, context: Context, rejected: object) -> dict[str, Any]:
    verify_files(output, FILES)
    plan = read_private(output / "presentation-plan.json")
    packages = {r: read_private(output / (r + ".json")) for r in ("reviewer-A", "reviewer-B")}
    report = verify(plan, packages, context, rejected)
    expected = {
        "readiness.json": report,
        "checkpoint.json": pending_checkpoint(plan, packages, context, rejected),
        "dossier.json": dossier(plan, packages, context, rejected),
    }
    for name, value in expected.items():
        if fingerprint(read_private(output / name)) != fingerprint(value):
            raise IntegrationError("S24_GOVERNANCE_OR_READINESS_MISMATCH")
    # Somente contagens/estados/hashes agregados. Sem decisão, rationale ou IDs individuais.
    return {
        key: report[key]
        for key in (
            "status",
            "selected_count",
            "reviewer_counts",
            "same_membership",
            "distinct_orders",
            "plan_sha256",
            "package_sha256",
            "human_governance",
            "human_checkpoint",
            "ready_for_human_annotation",
        )
    }


def create_bundle(
    output: Path, context: Context, rejected: object, *, confirm_preparation: bool = False
) -> dict[str, Any]:
    if confirm_preparation is not True:
        raise IntegrationError("EXPLICIT_PRIVATE_PREPARATION_REQUIRED")
    no_symlinks(output)
    if output.exists():
        raise IntegrationError("DESTINATION_EXISTS")
    plan, packages = build(context, rejected)
    report = verify(plan, packages, context, rejected)
    artifacts = {
        "presentation-plan.json": plan,
        **{r + ".json": v for r, v in packages.items()},
        "readiness.json": report,
        "checkpoint.json": pending_checkpoint(plan, packages, context, rejected),
        "dossier.json": dossier(plan, packages, context, rejected),
    }
    write_bundle(output, artifacts)
    return verify_bundle(output, context, rejected)
