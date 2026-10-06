"""Opt-in S27: apenas probe técnico fixo, dois candidatos provisionados, zero benchmark."""

import argparse
from pathlib import Path

from aries.annotation.response_io import read_private
from aries.annotation.workflow import write_artifact
from aries.candidate_provisioning.local import PROBE_INPUT, PROBE_PROMPT, LocalCPUPreflightExecutor
from aries.machine_executor.executor import MachineInferenceRequest
from aries.preprocessing.contracts import fingerprint


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--confirm-preflight", action="store_true", required=True)
    args = parser.parse_args()
    args.output.mkdir(mode=0o700)
    files = read_private(Path("data/s27-runtime-files-v1.json"))["files"]
    anchor = read_private(Path("data/s27-method-anchor-v1.json"))["sha256"]
    for name in ["smol", "qwen"]:
        c = read_private(Path(f"data/s27-{name}-configuration-v1.json"))
        adapter = LocalCPUPreflightExecutor(
            c["descriptor"],
            c["configuration"],
            Path("data/s27-provisioned-v1/runtime/llama-b11429"),
            Path("data/s27-provisioned-v1") / c["descriptor"]["model"]["artifact"],
            files,
        )
        for seed, repeat in [(11, 0), (11, 1), (29, 0)]:
            request = MachineInferenceRequest(
                "S27_PREFLIGHT_ONLY",
                "transport-probe-v1",
                PROBE_INPUT,
                fingerprint(PROBE_INPUT),
                PROBE_PROMPT,
                c["configuration"],
                {"candidate_id": c["candidate_id"], "method_anchor": anchor},
                seed,
                repeat,
            )
            response = adapter.infer(request)
            write_artifact(args.output / f"{name}-{seed}-{repeat}.json", response.provenance)
            print(
                {
                    "candidate": name,
                    "seed": seed,
                    "repeat": repeat,
                    "status": response.provenance["status"],
                },
                flush=True,
            )
            if response.provenance["status"] != "PASS":
                raise SystemExit("STOP: S27_CRITICAL_PREFLIGHT_FAILURE")


if __name__ == "__main__":
    main()
