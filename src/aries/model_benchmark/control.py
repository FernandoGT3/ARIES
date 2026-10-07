"""Controles novos canônicos; planos S26/S27 nunca são reescritos."""

import json
import os
from copy import deepcopy
from datetime import datetime, timezone
from hashlib import sha256
from pathlib import Path
from typing import Any

from aries.annotation.checkpoint import seal
from aries.annotation.response_io import no_symlinks, read_private
from aries.annotation_packages.workflow import ROOT
from aries.candidate_provisioning.local import file_digest, runtime_files, validate_probe_output
from aries.candidate_provisioning.method import create_method_plan, verify_method_plan
from aries.candidate_provisioning.profile import benchmark_transport
from aries.historical_cli import software_snapshot
from aries.machine_executor.contracts import checked_hash, equal, require
from aries.preprocessing.contracts import fingerprint

S27_ANCHOR = "c49402154b91508771eb0117d5d8c2c3081ce14ffc37b6549831ec914ee68c19"
BASELINE = "68485602343ed2f275d23966f6d4590b680c75fd"
S27_DIRECTORY = ROOT / "data/s27-candidate-plan-v1"
SERIALIZATION = "json-sort_keys-ensure_ascii-compact-utf8-v1"


def canonical(value: object) -> bytes:
    return json.dumps(
        value, sort_keys=True, ensure_ascii=True, separators=(",", ":"), allow_nan=False
    ).encode()


def write(path: Path, value: object) -> None:
    no_symlinks(path)
    require(
        path.parent.stat().st_mode & 0o777 == 0o700 or path.parent == ROOT / "data",
        "S28_PRIVATE_PARENT",
    )
    with os.fdopen(os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "wb") as stream:
        stream.write(canonical(value))
        stream.flush()
        os.fsync(stream.fileno())


def directory(path: Path) -> None:
    no_symlinks(path)
    path.mkdir(mode=0o700)
    require(path.stat().st_mode & 0o777 == 0o700)


def read(path: Path) -> dict[str, Any]:
    result = read_private(path)
    require(path.read_bytes() == canonical(result), "S28_NONCANONICAL_BYTES")
    return result


def escalation_policy() -> dict[str, Any]:
    return {
        "schema_version": "machine-model-escalation-policy-v1",
        "trigger": "NO_ELIGIBLE_WINNER",
        "other_insufficiency_criterion": None,
        "eligible_winner": "KEEP_FROZEN_RANKING_WINNER_NO_ESCALATION",
        "preferred_candidate": "gpt-oss-20b",
        "second_phase": "NEW_CANDIDATE_SET_PLAN_VERSION_EXTERNAL_ANCHOR_BEFORE_RESULTS",
        "requirements": [
            "OFFICIAL_PINNED_ARTIFACT",
            "COMPATIBLE_LICENSE",
            "HOST_CAPACITY",
            "LOCAL_ONLY",
            "ISOLATED_PREFLIGHT_PASS",
            "PROSPECTIVE_PLAN",
            "SAME_MINIMUM_ACCEPTANCE_PRINCIPLES",
        ],
        "unavailable_capacity": "ESCALATION_REQUIRED_NOT_EXECUTED_NO_FORCED_WINNER",
        "posthoc_tuning": False,
        "s21_allowed": False,
    }


def source_snapshot() -> dict[str, Any]:
    value = software_snapshot()
    value["scripts"] = {
        str(p.relative_to(ROOT)): file_digest(p)
        for p in sorted((ROOT / "scripts").glob("*s28*.py"))
    }
    return value


def predecessor(*, check_files: bool = True) -> dict[str, Any]:
    p = read_private(S27_DIRECTORY / "plan.json")
    checked_hash(p, "plan_sha256")
    require(p["plan_sha256"] == S27_ANCHOR, "S28_S27_CHANGED")
    require(read_private(ROOT / "data/s27-freeze-anchor-v1.json")["plan_sha256"] == S27_ANCHOR)
    verify_method_plan(p["method"], p["method"]["plan_sha256"])
    require(equal(p["transport"], benchmark_transport()))
    if check_files:
        for name, digest in p["evidence"]["files"].items():
            require(file_digest(ROOT / name) == digest, "S28_PREDECESSOR_EVIDENCE_CHANGED")
        for name, digest in p["evidence"]["system_files"].items():
            require(file_digest(Path(name)) == digest, "S28_SYSTEM_CHANGED")
        require(
            runtime_files(ROOT / p["evidence"]["runtime_directory"])
            == p["evidence"]["runtime_files"]
        )
        sw = read_private(S27_DIRECTORY / "software.json")
        require(
            all(file_digest(ROOT / n) == h for n, h in sw["files"].items()),
            "S28_HISTORICAL_SOURCE_CHANGED",
        )
    return p


def build_binding(
    p: dict[str, Any], host: dict[str, Any], probes: dict[str, str]
) -> dict[str, Any]:
    from aries.model_benchmark.transport import RUNNER, command_arguments

    sw = source_snapshot()
    old = p["method"]["s26_plan"]
    method = create_method_plan(
        {
            "plan_version": "s28-execution-v1",
            "candidates": deepcopy(old["candidates"]),
            "hardware": host,
            "aries_commit": sw["commit"],
            "executor_code_sha256": sw["tree_sha256"],
        }
    )
    return seal(
        {
            "schema_version": "machine-model-selection-execution-binding-v1",
            "host_inventory_sha256": file_digest(ROOT / "data/s28-host-v1.json"),
            "s27_plan_sha256": S27_ANCHOR,
            "s27_plan_file_sha256": file_digest(S27_DIRECTORY / "plan.json"),
            "s27_external_anchor_file_sha256": file_digest(ROOT / "data/s27-freeze-anchor-v1.json"),
            "software": sw,
            "method": method,
            "candidate_order": [c["candidate_id"] for c in old["candidates"]],
            "transport": deepcopy(p["transport"]),
            "command_profile": command_arguments(11),
            "runner_sha256": sha256(RUNNER.encode()).hexdigest(),
            "probes": probes,
            "escalation": escalation_policy(),
            "serialization": SERIALIZATION,
            "parser": "STRICT_S26_ASSESS_NO_REPAIR_EXACT_CLI_EOG_FRAMING",
            "provenance": "machine-run-provenance-v1 + s28-process-evidence-v1",
            "resource_policy": "RSS_RUSAGE; CPU_RUSAGE; VRAM_UNKNOWN_IS_NULL_AND_S26_MISSING_COST_EXCLUSION",
            "context_gate_60": "PENDING_NO_TRUNCATION_ACTUAL_TOKENIZER_REQUIRED",
            "real_pass_authorized": False,
        },
        "binding_sha256",
    )


def verify_binding(b: dict[str, Any], anchor: str, p: dict[str, Any]) -> None:
    from aries.model_benchmark.transport import RUNNER, command_arguments

    require(
        set(b)
        == {
            "schema_version",
            "host_inventory_sha256",
            "s27_plan_sha256",
            "s27_plan_file_sha256",
            "s27_external_anchor_file_sha256",
            "software",
            "method",
            "candidate_order",
            "transport",
            "command_profile",
            "runner_sha256",
            "probes",
            "escalation",
            "serialization",
            "parser",
            "provenance",
            "resource_policy",
            "context_gate_60",
            "real_pass_authorized",
            "binding_sha256",
        }
    )
    require(b["host_inventory_sha256"] == file_digest(ROOT / "data/s28-host-v1.json"))
    checked_hash(b, "binding_sha256")
    require(b["binding_sha256"] == anchor, "S28_STALE_ANCHOR")
    require(b["schema_version"] == "machine-model-selection-execution-binding-v1")
    require(b["s27_plan_sha256"] == p["plan_sha256"] == S27_ANCHOR)
    require(b["s27_plan_file_sha256"] == file_digest(S27_DIRECTORY / "plan.json"))
    require(
        b["s27_external_anchor_file_sha256"] == file_digest(ROOT / "data/s27-freeze-anchor-v1.json")
    )
    require(equal(b["software"], source_snapshot()), "S28_SOFTWARE_CHANGED_STOP")
    require(b["software"]["commit"] == BASELINE)
    m = verify_method_plan(b["method"], b["method"]["plan_sha256"])
    old, new = p["method"]["s26_plan"], m["s26_plan"]
    inventory = read_private(ROOT / "data/s28-host-v1.json")
    expected_host = deepcopy(old["hardware"])
    expected_host["ram_available_bytes"] = inventory["memory_bytes"]["MemAvailable"]
    expected_host["disk_available_bytes"] = inventory["disk_bytes"]["free"]
    require(equal(new["hardware"], expected_host), "S28_HOST_BINDING_MISMATCH")
    require(
        inventory["os"]["PRETTY_NAME"] == expected_host["os"]
        and inventory["cpu"]["model name"] == expected_host["cpu"]
        and inventory["architecture"] == expected_host["architecture"]
    )
    require([g["vendor"] + ":" + g["device"] for g in inventory["gpus"]] == expected_host["gpus"])
    for key in ("candidates", "procedure", "procedure_sha256", "artifacts", "cross_seed_rank"):
        require(equal(old[key], new[key]), "S28_FROZEN_METHOD_CHANGED")
    require(
        new["aries_commit"] == b["software"]["commit"]
        and new["executor_code_sha256"] == b["software"]["tree_sha256"]
    )
    require(b["candidate_order"] == [c["candidate_id"] for c in old["candidates"]])
    require(equal(b["transport"], p["transport"]) and b["command_profile"] == command_arguments(11))
    require(b["runner_sha256"] == sha256(RUNNER.encode()).hexdigest())
    require(equal(b["escalation"], escalation_policy()) and b["serialization"] == SERIALIZATION)
    require(b["parser"] == "STRICT_S26_ASSESS_NO_REPAIR_EXACT_CLI_EOG_FRAMING")
    require(b["provenance"] == "machine-run-provenance-v1 + s28-process-evidence-v1")
    require(
        b["resource_policy"]
        == "RSS_RUSAGE; CPU_RUSAGE; VRAM_UNKNOWN_IS_NULL_AND_S26_MISSING_COST_EXCLUSION"
    )
    require(
        b["context_gate_60"] == "PENDING_NO_TRUNCATION_ACTUAL_TOKENIZER_REQUIRED"
        and b["real_pass_authorized"] is False
    )
    require(len(b["probes"]) == 2, "S28_TWO_PREFLIGHTS_REQUIRED")
    from aries.model_benchmark.transport import observations

    seen = set()
    for name, digest in b["probes"].items():
        require(Path(name).parent == Path("data/s28-probes-v1"))
        require(file_digest(ROOT / name) == digest)
        r = read(ROOT / name)
        require(r["purpose"] == "S28_TECHNICAL_PROBE" and r["probe_passed"] is True)
        require(equal(r["software"], b["software"]), "S28_PROBE_SOFTWARE_CHANGED")
        require(r["candidate_id"] in b["candidate_order"] and r["candidate_id"] not in seen)
        seen.add(r["candidate_id"])
        candidate = next(c for c in new["candidates"] if c["candidate_id"] == r["candidate_id"])
        require(r["descriptor_sha256"] == candidate["descriptor"]["descriptor_sha256"])
        require(r["configuration_sha256"] == fingerprint(candidate["configuration"]))
        require(r["process"]["argv"] == command_arguments(11))
        raw, error, isolation, resources = observations(r["process"])
        require(
            error is None
            and raw == r["raw_response"]
            and raw is not None
            and validate_probe_output(raw)
        )
        require(r["isolation"] == isolation and r["resources"] == resources)
        require(r["benchmark_executed"] is False and r["human_data_seen"] is False)
    require(seen == set(b["candidate_order"]))


def freeze(output: Path, anchor_path: Path, b: dict[str, Any], p: dict[str, Any]) -> None:
    verify_binding(b, b["binding_sha256"], p)
    directory(output)
    write(output / "binding.json", b)
    write(
        output / "receipt.json",
        {
            "created_at": datetime.now(timezone.utc).isoformat(),
            "binding_sha256": b["binding_sha256"],
            "file_sha256": file_digest(output / "binding.json"),
        },
    )
    write(
        anchor_path,
        {
            "schema_version": "s28-external-execution-anchor-v1",
            "binding_sha256": b["binding_sha256"],
            "binding_file_sha256": file_digest(output / "binding.json"),
            "created_at": datetime.now(timezone.utc).isoformat(),
        },
    )


def escalation_state(result: dict[str, Any]) -> str:
    """Prospective trigger; no alternative insufficiency criterion after outputs."""
    checked_hash(result, "result_sha256")
    if result["status"] == "NO_ELIGIBLE_WINNER":
        require(result["winner"] is None and result["ordered_candidates"] == [])
        return "ESCALATION_REQUIRED_NEW_PROSPECTIVE_PLAN"
    require(
        result["status"] == "DECISION_RECORDED"
        and result["ordered_candidates"]
        and result["winner"] == result["ordered_candidates"][0]
    )
    return "NOT_TRIGGERED_ELIGIBLE_WINNER"
