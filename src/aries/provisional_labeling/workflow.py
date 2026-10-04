"""I/O privado S25, sem inferência, rede ou escrita nos artefatos S20–S24."""

import os
import subprocess
import sys
from datetime import datetime, timezone
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any

from aries.annotation.checkpoint import IntegrationError
from aries.annotation.response_io import S22_REVISION, read_private, verify_files, write_bundle
from aries.annotation_packages.workflow import ROOT, Inputs, no_symlinks
from aries.classification.contracts import instant_from_json
from aries.preprocessing.contracts import fingerprint
from aries.provisional_labeling.contracts import Source, build_request, governance
from aries.provisional_labeling.verification import (
    verify_generation_receipt,
    verify_pass,
    verify_request,
)
from aries.reviewer_presentation import dossier, pending_checkpoint, verify
from aries.reviewer_presentation.workflow import load_s23, verify_rejection

RUNNER = """
import socket, sys
from pathlib import Path
def forbidden(*a, **k):
    raise RuntimeError('S25_NETWORK_FORBIDDEN')
socket.socket.connect = socket.socket.connect_ex = socket.create_connection = socket.getaddrinfo = forbidden
from aries.annotation.response_io import verify_files
from aries.reviewer_presentation.workflow import FILES
verify_files(Path(sys.argv[1]), FILES)
"""


def verify_s24_layout(directory: Path) -> None:
    """Snapshot exato S24: adições S25 não exigem reescrever recibos antigos."""
    software = read_private(directory / "software.json")
    files = software["files"]
    if not isinstance(files, dict) or software["tree_sha256"] != fingerprint(files):
        raise IntegrationError("S25_HISTORICAL_SOFTWARE_INVALID")
    with TemporaryDirectory(prefix="aries-s24-verifier-") as folder:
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
                raise IntegrationError("S25_HISTORICAL_PATH_INVALID")
            no_symlinks(ROOT / relative)
            content = (ROOT / relative).read_bytes()
            if sha256(content).hexdigest() != checksum:
                raise IntegrationError("S25_HISTORICAL_SOURCE_MODIFIED")
            target = root / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(content)
        completed = subprocess.run(
            [sys.executable, "-c", RUNNER, str(directory.absolute())],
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
            raise IntegrationError("S25_HISTORICAL_LAYOUT_INVALID")


def load_source(s22: Path, inputs: Inputs, s23: Path, rejection: Path, s24: Path) -> Source:
    context = load_s23(s22, inputs, s23)
    rejected = verify_rejection(rejection, context)
    verify_s24_layout(s24)
    plan = read_private(s24 / "presentation-plan.json")
    packages = {r: read_private(s24 / (r + ".json")) for r in ("reviewer-A", "reviewer-B")}
    expected = {
        "readiness.json": verify(plan, packages, context, rejected),
        "checkpoint.json": pending_checkpoint(plan, packages, context, rejected),
        "dossier.json": dossier(plan, packages, context, rejected),
    }
    for name, value in expected.items():
        if fingerprint(read_private(s24 / name)) != fingerprint(value):
            raise IntegrationError("S25_HISTORICAL_GOVERNANCE_MISMATCH")
    texts = {}
    for key, name in {
        "task_guide": "classification-task-v1.md",
        "annotation_protocol": "classification-annotation-protocol-v1.md",
    }.items():
        content = subprocess.check_output(
            ["git", "show", S22_REVISION + ":docs/" + name],
            cwd=ROOT,
            stderr=subprocess.DEVNULL,
        )
        texts[key] = content.decode("utf-8")
    source = Source(context, rejected, plan, packages, texts)
    source.validate()
    return source


def destination(output: Path) -> None:
    no_symlinks(output)
    if output.exists():
        raise IntegrationError("S25_DESTINATION_EXISTS")


def prepare(output: Path, source: Source, pass_id: str, *, confirm: bool = False) -> dict[str, Any]:
    if confirm is not True:
        raise IntegrationError("S25_EXPLICIT_PREPARATION_REQUIRED")
    destination(output)
    request = build_request(source, pass_id)
    verify_request(request, source, pass_id)
    write_bundle(output, {"request.json": request})
    return inspect_request(output, source, pass_id)


def inspect_request(directory: Path, source: Source, pass_id: str) -> dict[str, Any]:
    verify_files(directory, {"request.json"})
    request = verify_request(read_private(directory / "request.json"), source, pass_id)
    return {
        "status": "MACHINE_INPUT_VERIFIED",
        "machine_pass_id": pass_id,
        "count": 60,
        "request_sha256": request["request_sha256"],
        "model_execution": "NOT EXECUTED",
        "labels_created_by_preparation": 0,
    }


def import_pass(
    output: Path,
    batch: object,
    inputs: Path,
    source: Source,
    pass_id: str,
    *,
    confirm: bool = False,
    generation_receipt: object = None,
) -> dict[str, Any]:
    if confirm is not True:
        raise IntegrationError("S25_EXPLICIT_IMPORT_REQUIRED")
    destination(output)
    inspect_request(inputs, source, pass_id)
    request = read_private(inputs / "request.json")
    report = verify_pass(batch, request, source, pass_id)
    assert isinstance(batch, dict)
    generation = verify_generation_receipt(generation_receipt, batch)
    if instant_from_json(generation["finished_at"]) > datetime.now(timezone.utc):
        raise IntegrationError("S25_GENERATION_AFTER_IMPORT")
    write_bundle(
        output,
        {
            "request.json": request,
            "response.json": batch,
            "diagnostic.json": report,
            "generation-receipt.json": generation_receipt,
        },
    )
    return inspect_pass(output, source, pass_id)


def inspect_pass(directory: Path, source: Source, pass_id: str) -> dict[str, Any]:
    verify_files(
        directory, {"request.json", "response.json", "diagnostic.json", "generation-receipt.json"}
    )
    report = verify_pass(
        read_private(directory / "response.json"),
        read_private(directory / "request.json"),
        source,
        pass_id,
    )
    if fingerprint(report) != fingerprint(read_private(directory / "diagnostic.json")):
        raise IntegrationError("S25_DIAGNOSTIC_MISMATCH")
    generation = verify_generation_receipt(
        read_private(directory / "generation-receipt.json"),
        read_private(directory / "response.json"),
    )
    if instant_from_json(generation["finished_at"]) > instant_from_json(
        read_private(directory / "execution.json")["created_at"]
    ):
        raise IntegrationError("S25_GENERATION_AFTER_IMPORT")
    return report


def inspect_governance(directory: Path, source: Source) -> dict[str, Any]:
    verify_files(directory, {"governance.json"})
    if fingerprint(read_private(directory / "governance.json")) != fingerprint(governance(source)):
        raise IntegrationError("S25_GOVERNANCE_MISMATCH")
    return {
        "status": "S25_COORDINATOR_DECISION_VERIFIED",
        "reviewer_B": "CONFIRMED BY COORDINATOR INPUT",
        "institutional_formalization": "DEFERRED DURING MACHINE-ONLY PROTOTYPE DEVELOPMENT",
        "s24_checkpoint": "PENDING",
        "ready_for_human_annotation": "NO",
    }
