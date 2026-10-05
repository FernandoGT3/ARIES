"""Port próprio e preflight genérico. Nenhum adapter concreto, rede ou instalação."""

import os
import platform
import shutil
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Protocol

from aries.annotation_packages import require_internal_permissions
from aries.classification.contracts import object_fields
from aries.machine_executor.benchmark import assess, case_by_id, prompt_text
from aries.machine_executor.contracts import (
    ExecutorError,
    equal,
    gate_failures,
    number,
    require,
    validate_candidate,
    validate_descriptor,
    validate_hardware,
)
from aries.machine_executor.provenance import binding, verify_provenance
from aries.machine_executor.selection import schedule, verify_plan
from aries.preprocessing.contracts import fingerprint
from aries.provisional_labeling.contracts import Source
from aries.provisional_labeling.verification import verify_request

PREFLIGHT_STATES = (
    "NOT_TESTED",
    "AVAILABLE",
    "AVAILABLE_WITH_LIMITATIONS",
    "UNAVAILABLE",
    "INCOMPLETE",
)


@dataclass(frozen=True)
class MachineInferenceRequest:
    purpose: str
    case_id: str
    input: dict[str, Any]
    input_sha256: str
    prompt: str
    configuration: dict[str, Any]
    run_binding: dict[str, Any]
    seed: int | None
    repetition: int


@dataclass(frozen=True)
class RawMachineResponse:
    raw_response: str | None
    provenance: dict[str, Any]


class MachineExecutor(Protocol):
    def describe(self) -> dict[str, Any]: ...
    def preflight(self) -> dict[str, Any]: ...
    def infer(self, request: MachineInferenceRequest) -> RawMachineResponse: ...


def hardware_inventory() -> dict[str, Any]:
    ram = None
    try:
        ram = os.sysconf("SC_AVPHYS_PAGES") * os.sysconf("SC_PAGE_SIZE")
    except (OSError, ValueError):
        pass  # Explicit unknown, not zero. No probing proprietary GPU runtimes.
    return {
        "host_id": fingerprint(platform.node()),
        "os": platform.platform(),
        "architecture": platform.machine(),
        "cpu": platform.processor() or "UNKNOWN",
        "ram_available_bytes": ram,
        "gpus": None,
        "vram_bytes": None,
        "disk_available_bytes": shutil.disk_usage(Path.cwd()).free,
    }


def unavailable_preflight() -> dict[str, Any]:
    return {
        "schema_version": "machine-executor-preflight-v1",
        "status": "UNAVAILABLE",
        "hardware": hardware_inventory(),
        "runtime_version": None,
        "artifact_loaded": None,
        "configured_context": None,
        "synthetic_smoke": "NOT_TESTED",
        "structured_conformance": None,
        "wall_time_ms": None,
        "peak_ram_bytes": None,
        "peak_vram_bytes": None,
        "output_sha256": None,
        "error_code": "EXECUTOR_UNAVAILABLE",
        "limitations": [
            "NO_ADAPTER_CONFIGURED",
            "GPU_NOT_PROBED",
            "NETWORK_ISOLATION_NOT_ATTESTED",
        ],
    }


def validate_preflight(value: object, descriptor: object | None = None) -> dict[str, Any]:
    p = object_fields(
        value,
        {
            "schema_version",
            "status",
            "hardware",
            "runtime_version",
            "artifact_loaded",
            "configured_context",
            "synthetic_smoke",
            "structured_conformance",
            "wall_time_ms",
            "peak_ram_bytes",
            "peak_vram_bytes",
            "output_sha256",
            "error_code",
            "limitations",
        },
    )
    require(
        p["schema_version"] == "machine-executor-preflight-v1" and p["status"] in PREFLIGHT_STATES
    )
    validate_hardware(p["hardware"])
    for k in ("wall_time_ms", "peak_ram_bytes", "peak_vram_bytes", "configured_context"):
        number(p[k], nullable=True)
    for k in ("artifact_loaded", "structured_conformance"):
        require(p[k] is None or type(p[k]) is bool)
    require(p["synthetic_smoke"] in ("NOT_TESTED", "PASSED", "FAILED"))
    require(
        isinstance(p["limitations"], list) and all(isinstance(x, str) for x in p["limitations"])
    )
    if descriptor is not None:
        d = validate_descriptor(descriptor)
        require(p["runtime_version"] == d["backend"]["version"])
        if p["configured_context"] is not None:
            require(0 < p["configured_context"] <= d["context_window"])
    if p["status"] in ("AVAILABLE", "AVAILABLE_WITH_LIMITATIONS"):
        from aries.classification.contracts import digest

        require(
            descriptor is not None
            and p["artifact_loaded"] is True
            and p["structured_conformance"] is True
            and p["synthetic_smoke"] == "PASSED"
            and p["configured_context"] is not None
            and p["error_code"] is None
        )
        require(p["wall_time_ms"] is not None and p["peak_ram_bytes"] is not None)
        digest(p["output_sha256"])
        require(bool(p["limitations"]) == (p["status"] == "AVAILABLE_WITH_LIMITATIONS"))
    return p


def execute_synthetic(
    executor: MachineExecutor | None,
    candidate: object,
    request: MachineInferenceRequest,
    plan: object,
    expected_plan_sha256: str,
) -> RawMachineResponse:
    """Current driver only accepts exact finite benchmark fixtures, never S21 requests."""
    require(request.purpose == "SYNTHETIC_ENGINEERING_ONLY", "S26_REAL_INFERENCE_NOT_AUTHORIZED")
    case = case_by_id(request.case_id)
    require(
        equal(request.input, case["input"])
        and request.input_sha256 == fingerprint(case["input"])
        and request.prompt == prompt_text(),
        "S26_NONCANONICAL_SYNTHETIC_INPUT",
    )
    p = verify_plan(plan, expected_plan_sha256)
    c = validate_candidate(candidate)
    require(any(equal(c, other) for other in p["candidates"]), "S26_CANDIDATE_NOT_IN_PLAN")
    require(equal(request.run_binding, binding(p, c)), "S26_REQUEST_BINDING_MISMATCH")
    require(
        (request.case_id, request.seed, request.repetition) in schedule(c), "S26_UNPLANNED_ATTEMPT"
    )
    require(not gate_failures(c), "S26_CANDIDATE_INELIGIBLE")
    require(
        c["descriptor"]["synthetic_only"] is True, "S26_REAL_CANDIDATE_BENCHMARK_NOT_AUTHORIZED"
    )
    if executor is None:
        raise ExecutorError("EXECUTOR_UNAVAILABLE")
    require(equal(executor.describe(), c["descriptor"]), "S26_EXECUTOR_DESCRIPTOR_MISMATCH")
    require(
        equal(request.configuration, {**c["configuration"], "seed": request.seed}),
        "S26_REQUEST_CONFIGURATION_MISMATCH",
    )
    preflight = validate_preflight(executor.preflight(), c["descriptor"])
    require(
        preflight["status"] in ("AVAILABLE", "AVAILABLE_WITH_LIMITATIONS"), "EXECUTOR_UNAVAILABLE"
    )
    # No fallback path. Adapter failures become constant public errors.
    try:
        response = executor.infer(request)
        require(isinstance(response, RawMachineResponse), "S26_RAW_RESPONSE_REQUIRED")
        parsed = (
            assess(response.raw_response, case)
            if response.raw_response is not None
            else {"parsed_sha256": None}
        )
        verify_provenance(
            response.provenance,
            p,
            c,
            case,
            request.seed,
            request.repetition,
            response.raw_response,
            parsed["parsed_sha256"],
        )
        return response
    except (OSError, ValueError, RuntimeError) as error:
        raise ExecutorError("S26_BACKEND_FAILURE") from error


def check_real_rights(source: Source, request: object, pass_id: str) -> None:
    """Future boundary: revalidate the S25 source and existing S22 item rights.

    This check grants neither inference authorization nor any new right.
    """
    verify_request(request, source, pass_id)
    require_internal_permissions(source.context.selection, source.context.view)
