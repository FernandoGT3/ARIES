"""Prontidão técnica não concede autorização de passes nem produz labels."""

from pathlib import Path
from typing import Any

from aries.initial_model.control import digest, require, write
from aries.initial_model.profile import artifact_identity
from aries.local_readiness.profiles import profile

GATES = (
    "MODEL_SELECTED",
    "WEIGHTS_VERIFIED",
    "RUNTIME_COMPATIBLE",
    "LOCAL_TECHNICAL_PREFLIGHT_PASSED",
    "EFFECTIVE_CONTEXT_GATE_PASSED",
    "EXECUTION_ENVIRONMENT_APPROVED",
)


def assess(
    weights_verified: bool,
    probes: list[dict[str, Any]],
    context: dict[str, Any] | None,
    environment_verified: bool,
) -> dict[str, Any]:
    operational = [r for r in probes if r["profile_id"] == "operational-32k"]
    passed = [
        r
        for r in operational
        if r["result"]["status"] == "PASS"
        and r["result"]["context_observed"] == 32768
        and r["result"]["resource_semantics"]["resource_gate"] == "PASS"
        and r["result"]["isolation_verified"] is True
    ]
    repeated = (
        len({r["plan_sha256"] for r in passed}) >= 2
        and len({r["software_sha256"] for r in passed}) == 1
        and len({digest(r["result"]["final"]) for r in passed}) == 1
    )
    gates = {
        "MODEL_SELECTED": True,
        "WEIGHTS_VERIFIED": weights_verified,
        "RUNTIME_COMPATIBLE": any(r["result"]["status"] == "PASS" for r in probes),
        "LOCAL_TECHNICAL_PREFLIGHT_PASSED": repeated,
        "EFFECTIVE_CONTEXT_GATE_PASSED": bool(
            context
            and context.get("token_fit_status") == "PASS"
            and context.get("documents_checked") == 60
            and repeated
        ),
        "EXECUTION_ENVIRONMENT_APPROVED": environment_verified and repeated,
    }
    return {
        "schema_version": "s30-readiness-v1",
        "gates": gates,
        "binding_eligible": all(gates.values()),
        "EXECUTION_BINDING_FROZEN": False,
        "READY_FOR_MACHINE_PASSES": False,
        "machine_pass_authorized": False,
        "model_selection": "RESOLVED",
        "oq_002": "RESOLVED_DECIDED",
        "blocked_gates": [k for k, v in gates.items() if not v],
        "s24": "PENDING",
        "ready_for_human_annotation": False,
        "real_labels": 0,
        "p5": "NOT_STARTED",
    }


def freeze(
    folder: Path, anchor: Path, readiness: dict[str, Any], evidence: dict[str, Any]
) -> dict[str, Any]:
    require(
        set(readiness["gates"]) == set(GATES)
        and all(v is True for v in readiness["gates"].values()),
        "S30_GATES_BLOCK_BINDING",
    )
    require(
        readiness["binding_eligible"] is True and readiness["machine_pass_authorized"] is False,
        "S30_READINESS_INVALID",
    )
    require(
        set(evidence)
        == {
            "artifact_identity",
            "runtime_sha256",
            "host",
            "configuration",
            "software",
            "requests_sha256",
            "probe_results",
            "context_result",
        },
        "S30_BINDING_EVIDENCE_REQUIRED",
    )
    require(evidence["artifact_identity"] == artifact_identity(), "S30_BINDING_ARTIFACT")
    require(
        evidence["runtime_sha256"] == artifact_identity()["runtime_tree_sha256"]
        and evidence["configuration"] == profile("operational-32k"),
        "S30_BINDING_RUNTIME_PROFILE",
    )
    require(
        isinstance(evidence["requests_sha256"], str)
        and len(evidence["requests_sha256"]) == 64
        and isinstance(evidence["host"], dict)
        and bool(evidence["host"])
        and isinstance(evidence["software"], dict)
        and bool(evidence["software"]),
        "S30_BINDING_PROVENANCE",
    )
    require(
        assess(True, evidence["probe_results"], evidence["context_result"], True) == readiness,
        "S30_BINDING_GATES_INCONSISTENT",
    )
    require(not folder.exists() and not anchor.exists(), "S30_BINDING_APPEND_ONLY")
    body = {
        "schema_version": "s30-execution-binding-v1",
        "evidence": evidence,
        "readiness": readiness,
        "pass_seeds": {"machine-pass-A": 11, "machine-pass-B": 11},
        "stateless_separate_processes": True,
        "machine_pass_authorized": False,
    }
    folder.mkdir(mode=0o700)
    write(folder / "binding.json", body)
    write(anchor, {"schema_version": "s30-external-anchor-v1", "binding_sha256": digest(body)})
    return body
