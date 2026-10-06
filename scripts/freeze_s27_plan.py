"""Freeze/replay privado S27 após preflight; não executa modelo nem benchmark."""

import argparse
from pathlib import Path

from aries.annotation.response_io import read_private
from aries.candidate_provisioning.local import file_digest
from aries.candidate_provisioning.plan import freeze_concrete_plan
from aries.historical_cli import software_snapshot
from aries.machine_executor.contracts import GATES
from aries.preprocessing.contracts import fingerprint


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--preflight", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--reverse-candidates", action="store_true")
    parser.add_argument("--confirm-freeze", action="store_true", required=True)
    args = parser.parse_args()
    host_path = "data/s27-host-v1.json"
    host = read_private(Path(host_path))
    files = {}

    def include(path):
        name = str(path)
        files[name] = file_digest(Path(name))
        return name

    include(host_path)
    for path in Path("data/s27-sources-v1").glob("*.json"):
        include(path)
    include("data/s27-provisioning-intent-v1.json")
    include("data/s27-method-anchor-v1.json")
    include("data/s27-runtime-files-v1.json")
    for path in Path("data/s27-provisioned-v1").glob("*.receipt.json"):
        include(path)
    include("data/s27-provisioned-v1/llama-b11429-bin-ubuntu-x64.tar.gz")
    candidates, preflights, licenses, models = [], {}, {}, {}
    for name in ["qwen", "smol"] if args.reverse_candidates else ["smol", "qwen"]:
        c = read_private(Path(include(f"data/s27-{name}-configuration-v1.json")))
        id_ = c["candidate_id"]
        refs = [
            include(args.preflight / f"{name}-{s}-{r}.json") for s, r in [(11, 0), (11, 1), (29, 0)]
        ]
        digest = fingerprint([files[n] for n in refs])
        preflights[id_] = refs
        licenses[id_] = [
            f"data/s27-sources-v1/{name}-gguf-card.json",
            "data/s27-sources-v1/apache-license.json",
        ]
        models[id_] = include(
            Path("data/s27-provisioned-v1") / c["descriptor"]["model"]["artifact"]
        )
        candidates.append(
            {k: c[k] for k in ["candidate_id", "descriptor", "configuration"]}
            | {
                "origin": "OFFICIAL_DISTRIBUTION_PROVISIONED_AND_TECHNICALLY_PREFLIGHTED",
                "gates": {
                    g: {
                        "status": "PASS",
                        "evidence_sha256": digest,
                        "reason": "Technical preflight + pinned official artifact/license + independent S27 evidence verification; no scientific quality claim",
                    }
                    for g in GATES
                },
            }
        )
    system = read_private(Path(include("data/s27-system-files-v1.json")))
    evidence = {
        "files": files,
        "host": host_path,
        "runtime_directory": "data/s27-provisioned-v1/runtime/llama-b11429",
        "runtime_files": read_private(Path("data/s27-runtime-files-v1.json"))["files"],
        "preflights": preflights,
        "licenses": licenses,
        "models": models,
        "intent": "data/s27-provisioning-intent-v1.json",
        "method_anchor": "data/s27-method-anchor-v1.json",
        "system_files": system["files"],
    }
    snapshot = software_snapshot()
    spec = {
        "plan_version": "s27-concrete-candidates-v1",
        "candidates": candidates,
        "hardware": {
            "host_id": host["host_id"],
            "os": host["os"]["PRETTY_NAME"],
            "architecture": host["architecture"],
            "cpu": host["cpu"]["model name"],
            "ram_available_bytes": host["memory_bytes"]["MemAvailable"],
            "gpus": [g["vendor"] + ":" + g["device"] for g in host["gpus"]],
            "vram_bytes": None,
            "disk_available_bytes": host["disk_bytes"]["free"],
        },
        "aries_commit": snapshot["commit"],
        "executor_code_sha256": snapshot["tree_sha256"],
    }
    print(freeze_concrete_plan(args.output, spec, evidence, confirm=True))


if __name__ == "__main__":
    main()
