"""Probe artificial opt-in no host efetivo (local ou VM privada); nunca corpus S25."""

import argparse
from pathlib import Path

from aries.candidate_provisioning.local import runtime_files
from aries.contracts import ContractError
from aries.historical_cli import software_snapshot
from aries.initial_model.control import read, write
from aries.initial_model.executor import GptOssExecutor
from aries.initial_model.profile import artifact_identity


def main():
    p = argparse.ArgumentParser(description=__doc__)
    for option in ("model", "runtime", "host", "environment", "output"):
        p.add_argument("--" + option, type=Path, required=True)
    p.add_argument("--confirm-artificial-only", action="store_true", required=True)
    a = p.parse_args()
    try:
        e = GptOssExecutor(
            artifact_identity(),
            a.runtime,
            a.model,
            runtime_files(a.runtime),
            read(a.environment),
            read(a.host),
            confirm_artificial_probe=True,
        )
        gate = e.preflight()
        if gate["status"] == "BLOCKED_CAPACITY":
            write(a.output, {"capacity": gate, "software": software_snapshot()})
            print("BLOCKED_CAPACITY; MODEL_NOT_LOADED")
            return 1
        result = e.infer(e.probe_request())
        # Validated artificial final only; raw Harmony/analysis streams are never returned.
        write(a.output, {"provenance": result.provenance, "software": software_snapshot()})
        print("ARTIFICIAL_PREFLIGHT_PASS; NO_REAL_DOCUMENTS")
        return 0
    except (ContractError, OSError, ValueError, KeyError):
        print("S29_PREFLIGHT_FAILED; NO_RAW_OUTPUT")
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
