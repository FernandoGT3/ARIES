"""Controles prospectivos S29, independentes dos manifestos congelados S26–S28."""

import json
import os
from hashlib import sha256
from pathlib import Path
from typing import Any

from aries.annotation.response_io import no_symlinks, read_private
from aries.contracts import ContractError

MODEL = "gpt-oss-20b"
DECISION = "SELECTED_BY_PROJECT_DECISION_AFTER_S28_NO_ELIGIBLE_WINNER"
BASELINE = "1f19270dad835ca606d35d5a0f0714f212277739"


class InitialModelError(ContractError):
    """Somente códigos constantes: nunca texto do modelo ou stderr."""


def require(condition: bool, code: str) -> None:
    if not condition:
        raise InitialModelError(code)


def canonical(value: object) -> bytes:
    return json.dumps(
        value, sort_keys=True, ensure_ascii=True, separators=(",", ":"), allow_nan=False
    ).encode("utf-8")


def digest(value: object) -> str:
    return sha256(canonical(value)).hexdigest()


def write(path: Path, value: object) -> None:
    no_symlinks(path)
    require(path.parent.stat().st_mode & 0o777 == 0o700, "S29_PRIVATE_PARENT_REQUIRED")
    encoded = canonical(value)
    with os.fdopen(os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "wb") as stream:
        stream.write(encoded)
        stream.flush()
        os.fsync(stream.fileno())


def read(path: Path) -> dict[str, Any]:
    value = read_private(path)
    require(path.read_bytes() == canonical(value), "S29_NONCANONICAL_BYTES")
    return value


def configuration() -> dict[str, Any]:
    """Perfil prospectivo único; não representa execução validada."""
    return {
        "model": MODEL,
        "context_tokens": 32768,
        "max_output_tokens": 4096,
        "reasoning_effort": "medium",
        "reasoning_control": "HARMONY_SYSTEM_HEADER_NOT_HARD_BUDGET",
        "temperature": 0.2,
        "top_p": 0.9,
        "top_k": 40,
        "seed": 11,
        "threads": 8,
        "threads_batch": 8,
        "gpu_layers": 0,
        "device": "CPU",
        "batch": 512,
        "ubatch": 512,
        "cache_type_k": "f16",
        "cache_type_v": "f16",
        "timeout_seconds": 1800,
        "retries": 0,
        "structured_output": "VALIDATED_JSON_FINAL_ONLY_NO_REPAIR",
        "native_grammar": None,
        "context_shift": False,
        "truncation": False,
        "offline": True,
        "samplers": "top_k;top_p;temperature",
        "min_p": 0,
        "repeat_penalty": 1,
        "transport": "s29-harmony-completion-v1",
        "reasoning_token_budget": None,
    }


def validate_configuration(value: dict[str, Any]) -> None:
    require(canonical(value) == canonical(configuration()), "S29_UNSUPPORTED_CONFIGURATION")


def validate_environment(value: dict[str, Any]) -> None:
    require(
        set(value)
        == {
            "kind",
            "provider",
            "region",
            "host_inventory_sha256",
            "private_storage",
            "encrypted_transport",
            "public_endpoint",
            "inference_egress",
            "controlled_by_project",
        },
        "S29_ENVIRONMENT_FIELDS",
    )
    require(value["kind"] in ("LOCAL_HOST", "PRIVATE_VM"), "S29_NO_HOSTED_MODEL_API")
    require(
        value["private_storage"] is True
        and value["controlled_by_project"] is True
        and value["public_endpoint"] is False
        and value["inference_egress"] == "DENIED",
        "S29_ENVIRONMENT_POLICY",
    )
    require(
        isinstance(value["host_inventory_sha256"], str)
        and len(value["host_inventory_sha256"]) == 64,
        "S29_HOST_IDENTITY_REQUIRED",
    )
    if value["kind"] == "PRIVATE_VM":
        require(
            all(isinstance(value[k], str) and value[k].strip() for k in ("provider", "region"))
            and value["encrypted_transport"] is True,
            "S29_IAAS_PROVENANCE_REQUIRED",
        )
    else:
        require(
            value["provider"] is None
            and value["region"] is None
            and value["encrypted_transport"] is None,
            "S29_LOCAL_ENVIRONMENT_FIELDS",
        )


def capacity(inventory: dict[str, Any], artifact_bytes: int) -> dict[str, Any]:
    """Gate conservador, não estimativa de RSS: pesos + reserva mínima de engenharia."""
    available = inventory["memory_bytes"]["MemAvailable"]
    # Swap e VRAM desconhecida nunca somam capacidade à RAM disponível.
    cgroup = inventory["cgroup_available_bytes"]
    if cgroup is not None:
        available = min(available, cgroup)
    reserve = 8 * 1024**3  # contexto/buffers/SO; PASS aqui ainda exige medição real.
    return {
        "status": "CAPACITY_CANDIDATE"
        if available >= artifact_bytes + reserve
        else "BLOCKED_CAPACITY",
        "effective_available_bytes": available,
        "artifact_bytes": artifact_bytes,
        "engineering_reserve_bytes": reserve,
        "required_floor_bytes": artifact_bytes + reserve,
        "model_load_attempted": False,
        "technical_preflight": "NOT_EXECUTED",
        "vram_bytes": None,
    }
