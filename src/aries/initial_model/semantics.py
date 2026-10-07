"""Semântica prospectiva S29 v2; não importa/reclassifica resultados S28."""

import math
from typing import Any, Literal

from aries.initial_model.control import MODEL, InitialModelError, require

OutputCategory = Literal[
    "syntax_malformed_count", "schema_validation_failure_count", "contract_invalid_count"
]
OUTPUT_CATEGORIES = (
    "syntax_malformed_count",
    "schema_validation_failure_count",
    "contract_invalid_count",
)


class OutputValidationError(InitialModelError):
    """Diagnóstico exclusivo da primeira etapa inválida, sem payload/raciocínio."""

    def __init__(self, code: str, category: OutputCategory) -> None:
        super().__init__(code)
        self.counts = {key: int(key == category) for key in OUTPUT_CATEGORIES}


def output_require(
    condition: bool, code: str, category: OutputCategory = "contract_invalid_count"
) -> None:
    if not condition:
        raise OutputValidationError(code, category)


def selection_readiness() -> dict[str, Any]:
    """Decisão fechada; esta complementação não autoriza qualquer execução real."""
    return {
        "model_selection": "RESOLVED",
        "selected_model": MODEL,
        "oq_002": "RESOLVED_DECIDED",
        "execution_readiness": "PENDING",
        "real_pass_authorized": False,
    }


def applicability(config: dict[str, Any]) -> dict[str, str]:
    require(
        config.get("device") in ("CPU", "GPU")
        and type(config.get("gpu_layers")) is int
        and config["gpu_layers"] >= 0,
        "S29_RESOURCE_BACKEND_REQUIRED",
    )
    return {
        "peak_ram_bytes": "APPLICABLE",
        "cpu_user_seconds": "APPLICABLE",
        "cpu_system_seconds": "APPLICABLE",
        "peak_vram_bytes": "NOT_APPLICABLE"
        if config["device"] == "CPU" and config["gpu_layers"] == 0
        else "APPLICABLE",
    }


def resource_assessment(
    config: dict[str, Any],
    measurements: dict[str, Any],
    *,
    execution_status: str,
    limits: dict[str, int | float] | None = None,
    observed_limit_exceeded: bool = False,
) -> dict[str, Any]:
    """Ausência/invalidade de telemetria não é falha de execução ou prova de OOM."""
    require(execution_status in ("NOT_EXECUTED", "SUCCEEDED", "FAILED"), "S29_EXECUTION_STATUS")
    require(type(observed_limit_exceeded) is bool, "S29_LIMIT_EVIDENCE")
    metrics = {}
    limits = {} if limits is None else limits
    requirements = applicability(config)
    require(
        set(limits) <= set(requirements)
        and all(
            requirements[k] == "APPLICABLE"
            and type(v) in (int, float)
            and math.isfinite(v)
            and v > 0
            for k, v in limits.items()
        ),
        "S29_INVALID_RESOURCE_LIMIT",
    )
    incomplete = False
    exceeded = observed_limit_exceeded
    for key, applies in requirements.items():
        value = measurements.get(key)
        status = "NOT_APPLICABLE"
        if applies == "APPLICABLE":
            if key not in measurements:
                status = "MISSING"
            elif value is None:
                status = "UNAVAILABLE"
            elif (
                type(value) not in (int, float)
                or not math.isfinite(value)
                or value < 0
                or (key.endswith("_bytes") and (type(value) is not int or value == 0))
            ):
                status = "INVALID"
            else:
                status = "MEASURED"
                exceeded |= key in limits and value > limits[key]
            incomplete |= status != "MEASURED"
        metrics[key] = {
            "applicability": applies,
            "measurement_status": status,
            "value": value if status == "MEASURED" else None,
        }
    return {
        "schema_version": "resource-semantics-v2",
        "execution_status": execution_status,
        "execution_failure": execution_status == "FAILED",
        "resource_limit_exceeded": exceeded,
        "resource_evidence_status": "INCOMPLETE" if incomplete else "COMPLETE",
        "metrics": metrics,
        "resource_gate": "NOT_EVALUATED"
        if execution_status == "NOT_EXECUTED"
        else "BLOCKED"
        if execution_status == "FAILED" or exceeded or incomplete
        else "PASS",
    }


class ResourceAssessmentError(InitialModelError):
    def __init__(self, code: str, assessment: dict[str, Any]) -> None:
        super().__init__(code)
        self.assessment = assessment
