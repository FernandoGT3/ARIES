"""Bundles locais privados, exclusivos; plano lógico separado do recibo de freeze."""

from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from aries.annotation.response_io import read_private, verify_files, write_bundle
from aries.classification.contracts import instant_from_json
from aries.historical_cli import software_snapshot
from aries.machine_executor.contracts import require
from aries.machine_executor.selection import create_plan, verify_plan
from aries.machine_executor.verification import verify_result


def freeze_plan(output: Path, specification: object, *, confirm: bool = False) -> dict[str, Any]:
    require(confirm is True, "S26_EXPLICIT_WRITE_REQUIRED")
    plan = create_plan(specification)
    current = software_snapshot()
    require(
        plan["aries_commit"] == current["commit"]
        and plan["executor_code_sha256"] == current["tree_sha256"],
        "S26_FREEZE_SOFTWARE_MISMATCH",
    )
    write_bundle(output, {"plan.json": plan})
    return inspect_plan(output, plan["plan_sha256"])


def inspect_plan(directory: Path, expected_sha256: str) -> dict[str, Any]:
    verify_files(directory, {"plan.json"})
    plan = verify_plan(read_private(directory / "plan.json"), expected_sha256)
    software = read_private(directory / "software.json")
    require(
        plan["aries_commit"] == software["commit"]
        and plan["executor_code_sha256"] == software["tree_sha256"],
        "S26_FROZEN_SOFTWARE_MISMATCH",
    )
    created = instant_from_json(read_private(directory / "execution.json")["created_at"])
    require(created <= datetime.now(timezone.utc), "S26_FUTURE_FREEZE_RECEIPT")
    return {
        "status": "PLAN_VERIFIED",
        "plan_status": plan["status"],
        "plan_sha256": expected_sha256,
        "candidate_count": len(plan["candidates"]),
        "real_benchmark_executed": False,
    }


def inspect_result(directory: Path, plan_directory: Path, expected_sha256: str) -> dict[str, Any]:
    inspect_plan(plan_directory, expected_sha256)
    verify_files(directory, {"runs.json", "result.json"})
    plan = read_private(plan_directory / "plan.json")
    runs = read_private(directory / "runs.json")
    require(set(runs) == {"attempts"})
    freeze_time = instant_from_json(read_private(plan_directory / "execution.json")["created_at"])
    receipt_time = instant_from_json(read_private(directory / "execution.json")["created_at"])
    for row in runs["attempts"]:
        require(
            freeze_time
            <= instant_from_json(row["provenance"]["started_at"])
            <= instant_from_json(row["provenance"]["finished_at"])
            <= receipt_time,
            "S26_RUN_OUTSIDE_FROZEN_WINDOW",
        )
    return verify_result(
        read_private(directory / "result.json"), plan, runs["attempts"], expected_sha256
    )
