"""Perfis prospectivos S30; configuração S29 permanece imutável."""

from typing import Any

from aries.initial_model.control import canonical, configuration, require
from aries.initial_model.transport import arguments as s29_arguments

PROFILE_SPECS = {
    "exploratory-2k": (2048, 256, 64),
    "exploratory-8k": (8192, 1024, 128),
    "operational-32k": (32768, 4096, 512),
}


def profile(name: str) -> dict[str, Any]:
    require(name in PROFILE_SPECS, "S30_UNKNOWN_PROFILE")
    ctx, output, batch = PROFILE_SPECS[name]
    return {
        **configuration(),
        "context_tokens": ctx,
        "max_output_tokens": output,
        "batch": batch,
        "ubatch": batch,
        "transport": "s30-protected-harmony-v3",
        "profile_id": name,
        "purpose": "OPERATIONAL_TECHNICAL_PREFLIGHT"
        if name == "operational-32k"
        else "EXPLORATORY_TECHNICAL_PREFLIGHT",
        "load_mode": "mmap",
        "concurrency": 1,
    }


def validate_profile(value: dict[str, Any]) -> None:
    require(value.get("profile_id") in PROFILE_SPECS, "S30_UNKNOWN_PROFILE")
    expected = profile(value["profile_id"])
    require(
        value.get("transport")
        in ("s30-protected-harmony-v1", "s30-protected-harmony-v2", "s30-protected-harmony-v3"),
        "S30_TRANSPORT_VERSION",
    )
    expected["transport"] = value["transport"]
    require(canonical(value) == canonical(expected), "S30_PROFILE_CHANGED")


def arguments(value: dict[str, Any]) -> list[str]:
    validate_profile(value)
    args = s29_arguments(configuration())
    for flag, key in (
        ("--ctx-size", "context_tokens"),
        ("--n-predict", "max_output_tokens"),
        ("--batch-size", "batch"),
        ("--ubatch-size", "ubatch"),
    ):
        args[args.index(flag) + 1] = str(value[key])
    return args + ["--load-mode", "mmap", "--parallel", "1"]


def memory_budget(available: int, physical: int) -> dict[str, int]:
    # Operational reserve is distinct from the historical S29 conservative capacity floor.
    reserve = 2 * 1024**3
    maximum = min(10 * 1024**3, available - reserve, physical - 4 * 1024**3)
    maximum = maximum // 4096 * 4096
    require(maximum >= 2 * 1024**3, "S30_INSUFFICIENT_SAFE_ATTEMPT_RESERVE")
    return {
        "memory_max": maximum,
        "memory_high": maximum,
        "swap_max": 0,
        "host_available_before": available,
        "physical_memory": physical,
        "host_reserve": reserve,
    }
