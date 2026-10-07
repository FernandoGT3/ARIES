"""Registra apenas decisão/capacidade local S29. Não baixa pesos nem executa A/B.

PYTHONPATH=src .venv/bin/python scripts/prepare_s29_readiness.py --confirm-capacity-only
"""

import argparse
from pathlib import Path

from aries.annotation.response_io import read_private
from aries.candidate_provisioning.local import file_digest, runtime_files
from aries.initial_model.control import (
    BASELINE,
    DECISION,
    configuration,
    digest,
    read,
    require,
    write,
)
from aries.initial_model.executor import GptOssExecutor
from aries.initial_model.profile import artifact_identity


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--confirm-capacity-only", action="store_true", required=True)
    parser.parse_args()
    out = Path("data/s29-readiness-v1")
    host = read(out / "host.json")
    artifact = artifact_identity()
    runtime = Path("data/s27-provisioned-v1/runtime/llama-b11429")
    files = runtime_files(runtime)
    require(digest(files) == artifact["runtime_tree_sha256"], "S29_RUNTIME_CHANGED")
    system = read_private(Path("data/s27-candidate-plan-v1/plan.json"))["evidence"]["system_files"]
    require(all(file_digest(Path(p)) == h for p, h in system.items()), "S29_SYSTEM_CHANGED")
    env = {
        "kind": "LOCAL_HOST",
        "provider": None,
        "region": None,
        "host_inventory_sha256": digest(host),
        "private_storage": True,
        "encrypted_transport": None,
        "public_endpoint": False,
        "inference_egress": "DENIED",
        "controlled_by_project": True,
    }
    executor = GptOssExecutor(artifact, runtime, out / artifact["filename"], files, env, host)
    gate = executor.preflight()
    require(gate["status"] == "BLOCKED_CAPACITY", "S29_NEW_ENVIRONMENT_REQUIRES_EXPLICIT_PREFLIGHT")
    value = {
        "schema_version": "s29-model-readiness-v1",
        "baseline": BASELINE,
        "model_selection": DECISION,
        "oq_002": "RESOLVED_DECIDED",
        "s28_status": "NO_ELIGIBLE_WINNER",
        "s28_winner": None,
        "artifact_identity": artifact,
        "artifact_file_verified": False,
        "artifact_provisioned": False,
        "runtime_files": files,
        "system_files": system,
        "configuration": configuration(),
        "configuration_state": "PROSPECTIVE_NOT_EXECUTION_VALIDATED",
        "local_environment": env,
        "capacity": gate,
        "execution_environment": "PENDING_PRIVATE_VM_REFERENCE",
        "technical_preflight": "NOT_EXECUTED_CAPACITY_BLOCKED",
        "context_gate_60": "NOT_EXECUTED_ARTIFACT_NOT_PROVISIONED",
        "execution_binding": "NOT_CREATED",
        "machine_pass_A": "NOT_EXECUTED",
        "machine_pass_B": "NOT_EXECUTED",
        "real_provisional_labels": 0,
        "s24": "PENDING",
        "ready_for_human_annotation": "NO",
    }
    write(out / "readiness.json", value)

    # Canonical bytes from reversed nested insertion order, not reserialization of history.
    def reverse(v):
        if isinstance(v, dict):
            return {k: reverse(x) for k, x in reversed(list(v.items()))}
        return [reverse(x) for x in v] if isinstance(v, list) else v

    write(out / "readiness-replay.json", reverse(value))
    require(
        (out / "readiness.json").read_bytes() == (out / "readiness-replay.json").read_bytes(),
        "S29_CANONICAL_REPLAY",
    )
    print("MODEL_DECIDED; LOCAL_CAPACITY_BLOCKED; ENVIRONMENT_PENDING; NO_INFERENCE")


if __name__ == "__main__":
    main()
