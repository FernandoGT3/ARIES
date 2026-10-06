"""Plano concreto S27 privado; nenhum benchmark é disparado pelo freeze."""

from copy import deepcopy
from pathlib import Path
from typing import Any

from aries.annotation.checkpoint import seal
from aries.annotation.response_io import write_bundle
from aries.candidate_provisioning.method import create_method_plan
from aries.candidate_provisioning.profile import benchmark_transport
from aries.machine_executor.contracts import require


def create_concrete_plan(specification: object, evidence: dict[str, Any]) -> dict[str, Any]:
    return seal(
        {
            "schema_version": "machine-model-selection-plan-v2",
            "status": "FROZEN_BEFORE_BENCHMARK",
            "s26_predecessor": {
                "implementation": "77f46143d8cc170284726732c6531a4351abb55b",
                "publication": "643ce6ac0f44b52b0e14990b694a6c23f762520e",
                "procedure_plan_sha256": "cb7ea360b29590ffd71e35fdc524f9d56b44f58818afafdab5a25bb316a36fb2",
            },
            "method": create_method_plan(specification),
            "transport": benchmark_transport(),
            "evidence": deepcopy(evidence),
            "future_benchmark_driver": "NOT_IMPLEMENTED_REAL_EXECUTION_REQUIRES_SEPARATE_TASK",
            "benchmark_executed": False,
            "winner": None,
            "machine_pass_authorized": False,
            "human_release_authorized": False,
        },
        "plan_sha256",
    )


def freeze_concrete_plan(
    output: Path, specification: object, evidence: dict[str, Any], *, confirm: bool = False
) -> dict[str, Any]:
    from aries.candidate_provisioning.verification import (
        inspect_concrete_plan,
        verify_concrete_plan,
    )

    require(confirm is True, "S27_EXPLICIT_FREEZE_REQUIRED")
    plan = create_concrete_plan(specification, evidence)
    verify_concrete_plan(plan, plan["plan_sha256"])
    write_bundle(output, {"plan.json": plan})
    return inspect_concrete_plan(output, plan["plan_sha256"])
