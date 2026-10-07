"""Identidade prospectiva do artefato, sem afirmar provisionamento dos pesos."""

import json
from pathlib import Path
from typing import Any

from aries.initial_model.control import canonical, require

PROFILE = Path(__file__).resolve().parents[3] / "config/initial-model-v1.json"


def artifact_identity() -> dict[str, Any]:
    value: dict[str, Any] = json.loads(PROFILE.read_bytes())
    require(PROFILE.read_bytes() == canonical(value), "S29_ARTIFACT_NONCANONICAL")
    require(
        value["model"] == "gpt-oss-20b"
        and value["size_bytes"] == 12109566624
        and value["sha256"] == "27cd6c432c7672cb812a92f611cf3ba7bbc35928262bb1e1253ff4ee6ae35901"
        and value["revision"] == "ef9b12f2ff56c69cf32153a02784e7a3c88bf524"
        and value["filename"] == "gpt-oss-20b-MXFP4.gguf"
        and value["repository"] == "ggml-org/gpt-oss-20b-GGUF",
        "S29_ARTIFACT_IDENTITY",
    )
    return value
