"""Exact gpt-oss token counting through the pinned llama.cpp vocabulary path.

This module never starts the server and never performs generation.  It renders the
restricted S49 chat envelope covered by the GGUF's pinned Jinja template and asks
``llama-tokenize`` from the verified runtime tree to tokenize that exact prompt.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import subprocess
from collections.abc import Callable
from datetime import datetime, timezone
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any, BinaryIO, cast

from aries.candidate_provisioning.local import file_digest, runtime_files
from aries.contracts import ContractError
from aries.initial_model.control import digest
from aries.initial_model.profile import artifact_identity
from aries.preprocessing.contracts import fingerprint

COUNTER_SCHEMA = "s49-llama-cpp-exact-token-counter-v1"
TOKENIZER_BINARY_SHA256 = "87bc2f547db1444bb90ffb7237b6851fc0f743830f7b068a5df2b7c410e73393"
TEMPLATE_MODE = "GGUF_EMBEDDED_JINJA"
TEMPLATE_KEY = "tokenizer.chat_template"

_SCALAR_BYTES = {0: 1, 1: 1, 2: 2, 3: 2, 4: 4, 5: 4, 6: 4, 7: 1, 10: 8, 11: 8, 12: 8}


def _read_exact(stream: BinaryIO, length: int) -> bytes:
    value = stream.read(length)
    if len(value) != length:
        raise ContractError("S49_GGUF_METADATA_INVALID")
    return value


def _integer(stream: BinaryIO, length: int) -> int:
    return int.from_bytes(_read_exact(stream, length), "little")


def _string(stream: BinaryIO) -> str:
    length = _integer(stream, 8)
    if length > 64 * 1024 * 1024:
        raise ContractError("S49_GGUF_METADATA_INVALID")
    try:
        return _read_exact(stream, length).decode()
    except UnicodeDecodeError:
        raise ContractError("S49_GGUF_METADATA_INVALID") from None


def _skip_value(stream: BinaryIO, value_type: int) -> None:
    if value_type in _SCALAR_BYTES:
        _read_exact(stream, _SCALAR_BYTES[value_type])
        return
    if value_type == 8:
        _string(stream)
        return
    if value_type == 9:
        element_type = _integer(stream, 4)
        count = _integer(stream, 8)
        if count > 10_000_000:
            raise ContractError("S49_GGUF_METADATA_INVALID")
        if element_type in _SCALAR_BYTES:
            _read_exact(stream, _SCALAR_BYTES[element_type] * count)
            return
        if element_type == 8:
            for _ in range(count):
                _string(stream)
            return
    raise ContractError("S49_GGUF_METADATA_INVALID")


def gguf_string(model: Path, key: str) -> str:
    """Read one string metadata value without loading tensor data."""
    try:
        with model.open("rb") as stream:
            if _read_exact(stream, 4) != b"GGUF" or _integer(stream, 4) != 3:
                raise ContractError("S49_GGUF_METADATA_INVALID")
            _integer(stream, 8)  # tensor count
            metadata_count = _integer(stream, 8)
            if metadata_count > 1_000_000:
                raise ContractError("S49_GGUF_METADATA_INVALID")
            for _ in range(metadata_count):
                name = _string(stream)
                value_type = _integer(stream, 4)
                if name == key:
                    if value_type != 8:
                        raise ContractError("S49_GGUF_METADATA_INVALID")
                    return _string(stream)
                _skip_value(stream, value_type)
    except (OSError, OverflowError):
        raise ContractError("S49_EXACT_TOKENIZER_RUNTIME_PENDING") from None
    raise ContractError("S49_GGUF_TEMPLATE_MISSING")


def render_chat(payload: dict[str, Any], current_date: str) -> str:
    """Render the no-tools, two-message S49 subset of the pinned GGUF template."""
    messages = payload.get("messages")
    if (
        set(payload)
        != {
            "model",
            "messages",
            "temperature",
            "seed",
            "max_tokens",
            "stream",
            "response_format",
            "reasoning_format",
            "reasoning_effort",
        }
        or payload.get("model") != "gpt-oss-20b"
        or payload.get("reasoning_effort") != "low"
        or payload.get("reasoning_format") != "deepseek"
        or payload.get("response_format") != {"type": "json_object"}
        or payload.get("max_tokens") != 1024
        or payload.get("temperature") != 0
        or payload.get("seed") != 37
        or payload.get("stream") is not False
        or not re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", current_date)
        or not isinstance(messages, list)
        or len(messages) != 2
        or [message.get("role") for message in messages if isinstance(message, dict)]
        != ["system", "user"]
        or any(
            not isinstance(message, dict)
            or set(message) != {"role", "content"}
            or not isinstance(message["content"], str)
            for message in messages
        )
    ):
        raise ContractError("S49_TOKEN_PAYLOAD_IDENTITY_MISMATCH")
    system, user = messages
    system_content = cast(str, system["content"])
    user_content = cast(str, user["content"])
    return (
        "<|start|>system<|message|>"
        "You are ChatGPT, a large language model trained by OpenAI.\n"
        "Knowledge cutoff: 2024-06\n"
        f"Current date: {current_date}\n\n"
        "Reasoning: low\n\n"
        "# Valid channels: analysis, commentary, final. Channel must be included for every message."
        "<|end|>"
        "<|start|>developer<|message|># Instructions\n\n" + system_content + "\n\n<|end|>"
        "<|start|>user<|message|>" + user_content + "<|end|><|start|>assistant"
    )


class LlamaCppTokenCounter:
    """Verified exact counter for the immutable S49 gpt-oss runtime profile."""

    exact = True

    def __init__(
        self,
        runtime: Path,
        model: Path,
        *,
        clock: Callable[[], datetime] | None = None,
    ) -> None:
        self.runtime = runtime.resolve()
        self.model = model.resolve()
        self.clock = clock or (lambda: datetime.now(timezone.utc))
        artifact = artifact_identity()
        tokenizer = self.runtime / "llama-tokenize"
        try:
            if (
                not self.runtime.is_dir()
                or not self.model.is_file()
                or self.model.is_symlink()
                or tokenizer.is_symlink()
                or self.model.stat().st_size != artifact["size_bytes"]
                or file_digest(self.model) != artifact["sha256"]
                or digest(runtime_files(self.runtime)) != artifact["runtime_tree_sha256"]
                or file_digest(tokenizer) != TOKENIZER_BINARY_SHA256
            ):
                raise ContractError("S49_EXACT_TOKENIZER_IDENTITY_MISMATCH")
            template = gguf_string(self.model, TEMPLATE_KEY)
            if hashlib.sha256(template.encode()).hexdigest() != artifact["template_sha256"]:
                raise ContractError("S49_GGUF_TEMPLATE_MISMATCH")
            version_result = subprocess.run(
                [str(tokenizer), "--version"],
                check=True,
                capture_output=True,
                text=True,
                timeout=10,
                env={"PATH": "/usr/bin:/bin"},
            )
        except ContractError:
            raise
        except (OSError, subprocess.SubprocessError):
            raise ContractError("S49_EXACT_TOKENIZER_RUNTIME_PENDING") from None
        version = version_result.stdout + version_result.stderr
        if "build 11429" not in version or "commit d81235049" not in version:
            raise ContractError("S49_EXACT_TOKENIZER_IDENTITY_MISMATCH")
        self.identity = {
            "schema": COUNTER_SCHEMA,
            "model": artifact["model"],
            "model_sha256": artifact["sha256"],
            "model_size_bytes": artifact["size_bytes"],
            "runtime_commit": artifact["runtime_commit"],
            "runtime_version": artifact["runtime_version"],
            "runtime_tree_sha256": artifact["runtime_tree_sha256"],
            "tokenizer_binary_sha256": TOKENIZER_BINARY_SHA256,
            "template_sha256": artifact["template_sha256"],
            "template_mode": TEMPLATE_MODE,
            "reasoning_effort": "low",
            "context_tokens": 32768,
            "max_output_tokens": 1024,
        }
        self.last_evidence: dict[str, Any] | None = None

    def count(self, payload: dict[str, Any]) -> int:
        now = self.clock()
        if now.tzinfo is None:
            raise ContractError("S49_TOKENIZER_CLOCK_INVALID")
        date = now.astimezone(timezone.utc).date().isoformat()
        prompt = render_chat(payload, date)
        try:
            with TemporaryDirectory(prefix="aries-s49-token-") as folder:
                directory = Path(folder)
                directory.chmod(0o700)
                prompt_file = directory / "prompt.txt"
                with os.fdopen(
                    os.open(prompt_file, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600),
                    "w",
                ) as stream:
                    stream.write(prompt)
                result = subprocess.run(
                    [
                        str(self.runtime / "llama-tokenize"),
                        "--model",
                        str(self.model),
                        "--file",
                        str(prompt_file),
                        "--ids",
                        "--offline",
                        "--no-escape",
                        "--log-disable",
                    ],
                    check=True,
                    capture_output=True,
                    text=True,
                    timeout=60,
                    env={
                        "PATH": "/usr/bin:/bin",
                        "LD_LIBRARY_PATH": str(self.runtime),
                        "LLAMA_ARG_OFFLINE": "1",
                    },
                )
            ids = json.loads(result.stdout)
        except (OSError, ValueError, subprocess.SubprocessError):
            raise ContractError("S49_EXACT_TOKENIZATION_FAILED") from None
        if not isinstance(ids, list) or not ids or any(type(item) is not int for item in ids):
            raise ContractError("S49_EXACT_TOKENIZATION_FAILED")
        count = len(ids)
        if type(count) is not int or count <= 0:
            raise ContractError("S49_TOKEN_COUNT_INVALID")
        self.last_evidence = {
            "schema": COUNTER_SCHEMA,
            "payload_sha256": fingerprint(payload),
            "rendered_prompt_sha256": fingerprint(prompt),
            "template_date_utc": date,
            "prompt_tokens": count,
            "tokenization_only": True,
            "raw_streams_persisted": False,
            "reasoning_persisted": False,
        }
        if (
            not self.last_evidence["tokenization_only"]
            or self.last_evidence["raw_streams_persisted"]
            or self.last_evidence["reasoning_persisted"]
        ):
            raise ContractError("S49_EXACT_TOKENIZATION_EVIDENCE_INVALID")
        return count


def validate_counter_identity(value: dict[str, Any]) -> None:
    expected = expected_counter_identity()
    if value != expected:
        raise ContractError("S49_EXACT_TOKENIZER_IDENTITY_MISMATCH")


def expected_counter_identity() -> dict[str, Any]:
    """Return the public identity expected from a verified private counter."""
    artifact = artifact_identity()
    return {
        "schema": COUNTER_SCHEMA,
        "model": artifact["model"],
        "model_sha256": artifact["sha256"],
        "model_size_bytes": artifact["size_bytes"],
        "runtime_commit": artifact["runtime_commit"],
        "runtime_version": artifact["runtime_version"],
        "runtime_tree_sha256": artifact["runtime_tree_sha256"],
        "tokenizer_binary_sha256": TOKENIZER_BINARY_SHA256,
        "template_sha256": artifact["template_sha256"],
        "template_mode": TEMPLATE_MODE,
        "reasoning_effort": "low",
        "context_tokens": 32768,
        "max_output_tokens": 1024,
    }
