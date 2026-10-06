"""Reabre artefatos/recibos independentemente do builder e da aceitação principal."""

import json
from datetime import datetime, timezone
from hashlib import sha256
from pathlib import Path
from typing import Any

from aries.annotation.response_io import read_private, verify_files
from aries.annotation_packages.workflow import ROOT
from aries.candidate_provisioning.local import (
    PROBE_INPUT,
    PROBE_PROMPT,
    PROBE_SCHEMA,
    RUNNER,
    file_digest,
    runtime_files,
)
from aries.candidate_provisioning.method import verify_method_plan
from aries.candidate_provisioning.profile import benchmark_transport, configuration
from aries.classification.contracts import instant_from_json, object_fields
from aries.historical_cli import software_snapshot
from aries.machine_executor.contracts import checked_hash, equal, gate_failures, require
from aries.preprocessing.contracts import fingerprint


def private_path(relative: str) -> Path:
    rel = Path(relative)
    require(
        bool(rel.parts)
        and not rel.is_absolute()
        and ".." not in rel.parts
        and rel.parts[0] == "data",
        "S27_PRIVATE_PATH_REQUIRED",
    )
    path = ROOT / rel
    for parent in (path, *path.parents):
        if parent == ROOT:
            break
        require(not parent.is_symlink(), "S27_SYMLINK_REJECTED")
        if parent != ROOT / "data" and parent.is_dir():
            require(parent.stat().st_mode & 0o777 == 0o700, "S27_PRIVATE_DIRECTORY_MODE")
    require(path.is_file() and path.stat().st_mode & 0o777 == 0o600, "S27_PRIVATE_FILE_MODE")
    return path


def verify_concrete_plan(value: object, anchor: str) -> dict[str, Any]:
    p = object_fields(
        value,
        {
            "schema_version",
            "status",
            "s26_predecessor",
            "method",
            "transport",
            "evidence",
            "future_benchmark_driver",
            "benchmark_executed",
            "winner",
            "machine_pass_authorized",
            "human_release_authorized",
            "plan_sha256",
        },
    )
    checked_hash(p, "plan_sha256")
    require(equal(p["transport"], benchmark_transport()), "S27_TRANSPORT_CHANGED")
    require(p["plan_sha256"] == anchor, "S27_EXTERNAL_ANCHOR_MISMATCH")
    require(
        p["schema_version"] == "machine-model-selection-plan-v2"
        and p["status"] == "FROZEN_BEFORE_BENCHMARK"
    )
    require(
        p["s26_predecessor"]
        == {
            "implementation": "77f46143d8cc170284726732c6531a4351abb55b",
            "publication": "643ce6ac0f44b52b0e14990b694a6c23f762520e",
            "procedure_plan_sha256": "cb7ea360b29590ffd71e35fdc524f9d56b44f58818afafdab5a25bb316a36fb2",
        }
    )
    require(
        p["benchmark_executed"] is False
        and p["winner"] is None
        and p["machine_pass_authorized"] is False
        and p["human_release_authorized"] is False
    )
    require(p["future_benchmark_driver"] == "NOT_IMPLEMENTED_REAL_EXECUTION_REQUIRES_SEPARATE_TASK")
    method = verify_method_plan(p["method"], p["method"]["plan_sha256"])
    plan = method["s26_plan"]
    candidates = plan["candidates"]
    require(0 < len(candidates) <= 4, "S27_NO_VIABLE_CANDIDATE_SET")
    current = software_snapshot()
    require(
        plan["aries_commit"] == current["commit"]
        and plan["executor_code_sha256"] == current["tree_sha256"],
        "S27_SOFTWARE_CHANGED",
    )
    e = object_fields(
        p["evidence"],
        {
            "files",
            "host",
            "runtime_directory",
            "runtime_files",
            "preflights",
            "licenses",
            "models",
            "intent",
            "method_anchor",
            "system_files",
        },
    )
    require(isinstance(e["files"], dict) and bool(e["files"]))
    paths = {}
    for name, digest in e["files"].items():
        paths[name] = private_path(name)
        require(file_digest(paths[name]) == digest, "S27_EVIDENCE_CHANGED")
    for name, digest in e["system_files"].items():
        require(
            name.startswith("/usr/") and not Path(name).is_symlink(), "S27_SYSTEM_IDENTITY_REQUIRED"
        )
        require(file_digest(Path(name)) == digest, "S27_SYSTEM_CHANGED")
    require("/usr/bin/bwrap" in e["system_files"] and "/usr/bin/python3.12" in e["system_files"])
    runtime = ROOT / e["runtime_directory"]
    require(
        runtime.is_relative_to(ROOT / "data") and ".." not in Path(e["runtime_directory"]).parts
    )
    require(runtime_files(runtime) == e["runtime_files"], "S27_RUNTIME_CHANGED")
    host = read_private(paths[e["host"]])
    intent = read_private(paths[e["intent"]])
    method_anchor = read_private(paths[e["method_anchor"]])
    require(
        method_anchor["sha256"] == fingerprint(method["procedure"])
        and equal(method_anchor["procedure"], method["procedure"])
    )
    require(
        method_anchor["before_host_inspection"] is True
        and method_anchor["benchmark_executed"] is False
    )
    require(
        instant_from_json(method_anchor["created_at"])
        <= instant_from_json(host["observed_at"])
        <= instant_from_json(intent["created_at"])
    )
    require(
        intent["host_sha256"] == fingerprint(host) and intent["real_benchmark_executed"] is False
    )
    require(
        plan["hardware"]
        == {
            "host_id": host["host_id"],
            "os": host["os"]["PRETTY_NAME"],
            "architecture": host["architecture"],
            "cpu": host["cpu"]["model name"],
            "ram_available_bytes": host["memory_bytes"]["MemAvailable"],
            "gpus": [g["vendor"] + ":" + g["device"] for g in host["gpus"]],
            "vram_bytes": None,
            "disk_available_bytes": host["disk_bytes"]["free"],
        },
        "S27_HARDWARE_BINDING_CHANGED",
    )
    ids = {c["candidate_id"] for c in candidates}
    require(set(e["preflights"]) == set(e["licenses"]) == set(e["models"]) == ids)
    require(
        {c["descriptor"]["model"]["sha256"] for c in candidates}
        == {i["sha256"] for i in intent["candidates"]},
        "S27_CANDIDATE_MEMBERSHIP_CHANGED",
    )
    for c in candidates:
        d = c["descriptor"]
        require(not gate_failures(c), "S27_HARD_GATE_NOT_PASSED")
        require(c["configuration"] == configuration(), "S27_CONFIGURATION_CHANGED")
        require(d["synthetic_only"] is False and d["license"]["identifier"] == "Apache-2.0")
        require(d["context_window"] >= 8192 and d["structured_output_support"] == "NATIVE")
        require(
            d["runtime_requirements"]["ram_bytes"] is not None
            and host["memory_bytes"]["MemAvailable"] >= d["runtime_requirements"]["ram_bytes"],
            "S27_INSUFFICIENT_HARDWARE",
        )
        require(host["disk_bytes"]["free"] >= d["runtime_requirements"]["disk_bytes"])
        require(d["backend"]["artifact_sha256"] == fingerprint(e["runtime_files"]))
        model = paths[e["models"][c["candidate_id"]]]
        require(
            e["files"][e["models"][c["candidate_id"]]] == d["model"]["sha256"]
            and model.stat().st_size == d["model"]["size_bytes"]
        )
        require(
            d["tokenizer"]["status"] == "IDENTIFIED"
            and d["tokenizer"]["sha256"] == d["model"]["sha256"]
        )
        license_refs = e["licenses"][c["candidate_id"]]
        require(isinstance(license_refs, list) and len(license_refs) >= 2, "S27_LICENSE_MISSING")
        licenses = [read_private(paths[ref]) for ref in license_refs]
        require(
            any(
                x["sha256"] == d["license"]["evidence_sha256"]
                and x["url"] == d["license"]["reference"]
                and "license: apache-2.0" in x["text"].lower()
                for x in licenses
            ),
            "S27_LICENSE_UNKNOWN",
        )
        require(all(sha256(x["text"].encode()).hexdigest() == x["sha256"] for x in licenses))
        receipts = [read_private(paths[n]) for n in e["preflights"][c["candidate_id"]]]
        require([(r["seed"], r["repeat"]) for r in receipts] == [(11, 0), (11, 1), (29, 0)])
        evidence_hash = fingerprint([e["files"][n] for n in e["preflights"][c["candidate_id"]]])
        require(all(g["evidence_sha256"] == evidence_hash for g in c["gates"].values()))
        for r in receipts:
            require(
                r["schema_version"] == "s27-technical-probe-v2" and r["status"] == "PASS",
                "S27_PREFLIGHT_NOT_PASSED",
            )
            require(
                r["binding"]
                == {"candidate_id": c["candidate_id"], "method_anchor": method_anchor["sha256"]}
            )
            require(
                r["descriptor_sha256"] == d["descriptor_sha256"]
                and r["configuration_sha256"] == fingerprint(c["configuration"])
                and r["configuration"] == c["configuration"]
            )
            require(
                r["software"]["tree_sha256"] == current["tree_sha256"]
                and r["software"]["files"] == current["files"],
                "S27_PREFLIGHT_SOFTWARE_CHANGED",
            )
            require(
                r["input_sha256"] == fingerprint(PROBE_INPUT)
                and r["prompt_sha256"] == sha256(PROBE_PROMPT.encode()).hexdigest()
                and r["schema_sha256"] == fingerprint(PROBE_SCHEMA)
                and r["runner_sha256"] == sha256(RUNNER.encode()).hexdigest()
            )
            require(
                r["exit_code"] == 0
                and r["error_code"] is None
                and r["schema_conformant"] is True
                and r["eog_observed"] is True
            )
            require(
                r["isolation"]
                == {
                    "interfaces": ["lo"],
                    "external_connect": "ENETUNREACH",
                    "private_workspace_visible": False,
                }
            )
            require(
                r["resources"]["exit_code"] == 0
                and 0 < r["resources"]["peak_ram_bytes"] <= host["memory_bytes"]["MemAvailable"]
            )
            require(
                r["benchmark_executed"] is False
                and r["s21_access"] is False
                and r["human_data_seen"] is False
                and r["gpu_used"] is False
            )
            require(
                instant_from_json(intent["created_at"])
                <= instant_from_json(r["started_at"])
                <= instant_from_json(r["finished_at"])
                <= datetime.now(timezone.utc)
            )
            require("n_ctx = 8192" in r["stderr"] and f"sampler seed: {r['seed']}" in r["stderr"])
            raw = r["stdout"].rstrip("\n") + "\n"
            suffix = " [end of text]\n"
            require(raw.endswith(suffix))
            raw = raw[: -len(suffix)].strip()
            require(sha256(raw.encode()).hexdigest() == r["output_sha256"])
            parsed = json.loads(raw)
            require(
                set(parsed) == {"status", "count"}
                and parsed["status"] in ("ok", "ready")
                and type(parsed["count"]) is int
                and 1 <= parsed["count"] <= 3
            )
    return p


def inspect_concrete_plan(directory: Path, anchor: str) -> dict[str, Any]:
    verify_files(directory, {"plan.json"})
    plan = verify_concrete_plan(read_private(directory / "plan.json"), anchor)
    created = instant_from_json(read_private(directory / "execution.json")["created_at"])
    for names in plan["evidence"]["preflights"].values():
        for name in names:
            require(
                instant_from_json(read_private(private_path(name))["finished_at"]) <= created,
                "S27_PREFLIGHT_AFTER_FREEZE",
            )
    return {
        "status": "CONCRETE_PLAN_VERIFIED",
        "plan_sha256": anchor,
        "candidate_count": len(plan["method"]["s26_plan"]["candidates"]),
        "benchmark_executed": False,
        "winner": None,
    }
