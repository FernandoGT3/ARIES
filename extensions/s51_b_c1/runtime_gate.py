"""Identity-based local runtime gate for a future S51-B C1 execution."""

from __future__ import annotations

import re
import subprocess
from collections.abc import Callable
from hashlib import sha256
from pathlib import Path
from typing import Any

from aries.classification.contracts import object_fields
from aries.contracts import ContractError
from aries.extraction.workflow import file_hash
from aries.preprocessing.contracts import fingerprint

RUNTIME_EVIDENCE_SCHEMA = "s51-protocol-a-c1-runtime-evidence-v1"
REMOTE_FLAGS = {
    "--api-base",
    "--endpoint",
    "--proxy",
    "--remote",
    "--rpc",
    "--rpc-server",
    "--ssh",
    "--tunnel",
    "--url",
}


def _model_argument(arguments: list[str]) -> Path:
    model_flags = {"-m", "--model", "--model-file", "--model-path"}
    values: list[str] = []
    for index, argument in enumerate(arguments):
        if argument in model_flags and index + 1 < len(arguments):
            values.append(arguments[index + 1])
        else:
            for flag in model_flags - {"-m"}:
                prefix = f"{flag}="
                if argument.startswith(prefix):
                    values.append(argument[len(prefix) :])
    if len(values) != 1 or not values[0].lower().endswith(".gguf"):
        raise ContractError("RUNTIME_MODEL_IDENTITY_MISSING")
    return Path(values[0])


def _validate_local_arguments(arguments: list[str], port: int) -> None:
    for index, argument in enumerate(arguments):
        flag, separator, inline_value = argument.partition("=")
        if flag in REMOTE_FLAGS:
            raise ContractError("RUNTIME_REMOTE_ARGUMENT_FORBIDDEN")
        if argument.startswith(("http://", "https://", "ssh://")):
            raise ContractError("RUNTIME_REMOTE_ARGUMENT_FORBIDDEN")
        if flag in {"--host", "--bind", "--listen"}:
            value = (
                inline_value
                if separator
                else (arguments[index + 1] if index + 1 < len(arguments) else "")
            )
            if value not in {"127.0.0.1", "::1", "[::1]", "localhost"}:
                raise ContractError("RUNTIME_REMOTE_ARGUMENT_FORBIDDEN")
        if flag == "--port":
            value = (
                inline_value
                if separator
                else (arguments[index + 1] if index + 1 < len(arguments) else "")
            )
            if value != str(port):
                raise ContractError("RUNTIME_PORT_ARGUMENT_MISMATCH")


def validate_runtime_evidence(
    evidence: dict[str, Any],
    *,
    port: int,
    expected_runtime_identity: str,
    expected_arguments_sha256: str,
    expected_model_identity: str,
) -> None:
    object_fields(
        evidence,
        {
            "schema",
            "verified",
            "loopback",
            "port",
            "pid",
            "process_start_ticks",
            "arguments_sha256",
            "runtime_identity",
            "model_identity",
            "process_identity",
        },
    )
    if (
        evidence["schema"] != RUNTIME_EVIDENCE_SCHEMA
        or evidence["verified"] is not True
        or evidence["loopback"] is not True
        or evidence["port"] != port
        or type(evidence["pid"]) is not int
        or evidence["pid"] <= 0
        or not isinstance(evidence["process_start_ticks"], str)
        or not evidence["process_start_ticks"].isdigit()
        or evidence["runtime_identity"] != expected_runtime_identity
        or evidence["arguments_sha256"] != expected_arguments_sha256
        or evidence["model_identity"] != expected_model_identity
        or any(
            not isinstance(evidence[key], str)
            or len(evidence[key]) != 64
            or any(character not in "0123456789abcdef" for character in evidence[key])
            for key in ("arguments_sha256", "process_identity")
        )
        or evidence["process_identity"]
        != fingerprint(
            {
                "pid": evidence["pid"],
                "process_start_ticks": evidence["process_start_ticks"],
                "arguments_sha256": evidence["arguments_sha256"],
                "runtime_identity": evidence["runtime_identity"],
                "model_identity": evidence["model_identity"],
                "port": evidence["port"],
            }
        )
    ):
        raise ContractError("RUNTIME_EVIDENCE_INVALID")


def verify_local_runtime(
    *,
    port: int,
    expected_runtime_identity: str,
    expected_arguments_sha256: str,
    expected_model_identity: str,
    listener: Callable[[list[str]], str] | None = None,
) -> dict[str, Any]:
    """Bind a loopback listener to verified executable and GGUF file identities.

    Executable names are intentionally irrelevant. Identity comes from the
    executable and model hashes supplied by the authorization.
    """
    if (
        type(port) is not int
        or not 1 <= port <= 65535
        or any(
            not isinstance(value, str)
            or len(value) != 64
            or any(character not in "0123456789abcdef" for character in value)
            for value in (
                expected_runtime_identity,
                expected_arguments_sha256,
                expected_model_identity,
            )
        )
    ):
        raise ContractError("RUNTIME_EXPECTATION_INVALID")
    command = ["ss", "-tlnp", f"sport = :{port}"]
    try:
        output = (
            listener(command)
            if listener is not None
            else subprocess.check_output(command, stderr=subprocess.DEVNULL, text=True)
        )
    except (subprocess.SubprocessError, FileNotFoundError) as error:
        raise ContractError("RUNTIME_VERIFICATION_FAILED") from error

    listeners = [line for line in output.splitlines() if "LISTEN" in line]
    loopback = [
        line for line in listeners if f"127.0.0.1:{port}" in line or f"[::1]:{port}" in line
    ]
    if len(listeners) != 1 or len(loopback) != 1:
        raise ContractError("RUNTIME_NOT_LOOPBACK")
    selected = loopback[0]
    match = re.search(r"pid=(\d+)", selected)
    if match is None:
        raise ContractError("RUNTIME_NOT_VERIFIED")
    pid = int(match.group(1))
    try:
        executable = Path(f"/proc/{pid}/exe").resolve(strict=True)
        raw_cmdline = Path(f"/proc/{pid}/cmdline").read_bytes()
        stat_fields = Path(f"/proc/{pid}/stat").read_text(encoding="utf-8").split()
    except OSError as error:
        raise ContractError("RUNTIME_NOT_VERIFIED") from error
    if len(stat_fields) <= 21 or not stat_fields[21].isdigit():
        raise ContractError("RUNTIME_NOT_VERIFIED")
    process_start_ticks = stat_fields[21]
    arguments = [
        value.decode("utf-8", errors="strict") for value in raw_cmdline.split(b"\x00") if value
    ]
    _validate_local_arguments(arguments, port)
    model = _model_argument(arguments).resolve(strict=True)
    if not executable.is_file() or not model.is_file():
        raise ContractError("RUNTIME_NOT_VERIFIED")
    runtime_identity = file_hash(executable)
    model_identity = file_hash(model)
    if runtime_identity != expected_runtime_identity or model_identity != expected_model_identity:
        raise ContractError("RUNTIME_IDENTITY_MISMATCH")
    arguments_sha256 = sha256(raw_cmdline).hexdigest()
    if arguments_sha256 != expected_arguments_sha256:
        raise ContractError("RUNTIME_ARGUMENTS_MISMATCH")
    evidence = {
        "schema": RUNTIME_EVIDENCE_SCHEMA,
        "verified": True,
        "loopback": True,
        "port": port,
        "pid": pid,
        "process_start_ticks": process_start_ticks,
        "arguments_sha256": arguments_sha256,
        "runtime_identity": runtime_identity,
        "model_identity": model_identity,
        "process_identity": fingerprint(
            {
                "pid": pid,
                "process_start_ticks": process_start_ticks,
                "arguments_sha256": arguments_sha256,
                "runtime_identity": runtime_identity,
                "model_identity": model_identity,
                "port": port,
            }
        ),
    }
    validate_runtime_evidence(
        evidence,
        port=port,
        expected_runtime_identity=expected_runtime_identity,
        expected_arguments_sha256=expected_arguments_sha256,
        expected_model_identity=expected_model_identity,
    )
    return evidence
