"""Driver opt-in S28: somente casos sintéticos congelados, em processos isolados."""

from copy import deepcopy
from hashlib import sha256
from typing import Any

from aries.annotation_packages.workflow import ROOT
from aries.candidate_provisioning.local import (
    PROBE_PROMPT,
    PROBE_SCHEMA,
    LocalCPUPreflightExecutor,
    validate_probe_output,
)
from aries.candidate_provisioning.profile import benchmark_transport
from aries.machine_executor.benchmark import assess, case_by_id, prompt_text
from aries.machine_executor.contracts import require
from aries.machine_executor.provenance import binding
from aries.machine_executor.selection import schedule
from aries.model_benchmark.control import canonical, source_snapshot, verify_binding
from aries.model_benchmark.transport import observations, run_process
from aries.preprocessing.contracts import fingerprint


def adapter(p: dict[str, Any], c: dict[str, Any]) -> LocalCPUPreflightExecutor:
    filename = c["descriptor"]["model"]["artifact"]
    require(
        filename in ("smollm2-1.7b-instruct-q4_k_m.gguf", "qwen2.5-1.5b-instruct-q4_k_m.gguf"),
        "S28_FROZEN_MODEL_FILENAME",
    )
    model = ROOT / "data/s27-provisioned-v1" / filename
    return LocalCPUPreflightExecutor(
        c["descriptor"],
        c["configuration"],
        ROOT / p["evidence"]["runtime_directory"],
        model,
        p["evidence"]["runtime_files"],
    )


def probe(p: dict[str, Any], c: dict[str, Any]) -> dict[str, Any]:
    a = adapter(p, c)
    a.preflight()
    software = source_snapshot()
    process = run_process(a.runtime, a.model, PROBE_PROMPT, PROBE_SCHEMA, 11)
    raw, error, isolation, resources = observations(process)
    require(source_snapshot() == software, "S28_SOFTWARE_CHANGED_STOP")
    return {
        "schema_version": "s28-technical-probe-v1",
        "purpose": "S28_TECHNICAL_PROBE",
        "candidate_id": c["candidate_id"],
        "descriptor_sha256": c["descriptor"]["descriptor_sha256"],
        "configuration_sha256": fingerprint(c["configuration"]),
        "software": software,
        "process": process,
        "raw_response": raw,
        "isolation": isolation,
        "resources": resources,
        "probe_passed": error is None and raw is not None and validate_probe_output(raw),
        "benchmark_executed": False,
        "human_data_seen": False,
    }


def rendered(case: dict[str, Any]) -> str:
    return (
        "<|im_start|>system\n"
        + prompt_text()
        + "<|im_end|>\n<|im_start|>user\n"
        + canonical(case["input"]).decode()
        + "<|im_end|>\n<|im_start|>assistant\n"
    )


def attempt(
    b: dict[str, Any],
    anchor: str,
    p: dict[str, Any],
    c: dict[str, Any],
    case_id: str,
    seed: int,
    repeat: int,
) -> dict[str, Any]:
    verify_binding(b, anchor, p)
    plan = b["method"]["s26_plan"]
    require(
        c in plan["candidates"] and (case_id, seed, repeat) in schedule(c),
        "S28_ONLY_FROZEN_SYNTHETIC_CASES",
    )
    case = case_by_id(case_id)
    a = adapter(p, c)
    a.preflight()
    prompt = rendered(case)
    schema = benchmark_transport()["json_schema"]
    process = run_process(a.runtime, a.model, prompt, schema, seed)
    raw, error, isolation, resources = observations(process)
    require(source_snapshot() == b["software"], "S28_SOFTWARE_CHANGED_STOP")
    config = deepcopy(c["configuration"])
    config["seed"] = seed
    parsed = assess(raw, case)["parsed_sha256"] if raw is not None else None
    provenance = {
        "schema_version": "machine-run-provenance-v1",
        "binding": binding(plan, c),
        "input_sha256": fingerprint(case["input"]),
        "pass_id": f"benchmark-{case_id}-{seed}-{repeat}",
        "seed": seed,
        "effective_parameters": config,
        "hardware": deepcopy(plan["hardware"]),
        "hardware_sha256": fingerprint(plan["hardware"]),
        **{key: process[key] for key in ("started_at", "finished_at", "wall_time_ms")},
        "input_tokens": None,
        "output_tokens": None,
        "peak_ram_bytes": resources.get("peak_ram_bytes"),
        "peak_vram_bytes": None,
        "raw_response_sha256": sha256(raw.encode()).hexdigest() if raw is not None else None,
        "parsed_response_sha256": parsed,
        "status": "SUCCEEDED" if raw is not None else "ERROR",
        "error_code": error,
        "network_used": False,
        "truncated": False,
        "human_data_seen": False,
        "isolation_evidence_sha256": fingerprint(isolation),
        "network_evidence_sha256": fingerprint(isolation),
        "attestation": "EXECUTOR_DECLARED_NOT_ATTESTED",
    }
    return {
        "schema_version": "s28-process-evidence-v1",
        "binding_sha256": anchor,
        "row": {
            "candidate_id": c["candidate_id"],
            "case_id": case_id,
            "seed": seed,
            "repeat": repeat,
            "raw_response": raw,
            "provenance": provenance,
        },
        "process": process,
        "prompt_sha256": sha256(prompt.encode()).hexdigest(),
        "wire_schema_sha256": fingerprint(schema),
        "model_sha256": c["descriptor"]["model"]["sha256"],
        "runtime_sha256": c["descriptor"]["backend"]["artifact_sha256"],
        "stdout_sha256": sha256(process["stdout"].encode()).hexdigest(),
        "stderr_sha256": sha256(process["stderr"].encode()).hexdigest(),
        "retry_count": 0,
        "repair_count": 0,
        "s21_access": False,
        "vram_measurement": "UNKNOWN",
    }
