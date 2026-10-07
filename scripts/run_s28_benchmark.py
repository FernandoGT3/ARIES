"""Operação privada S28 opt-in; nenhum comando aceita corpus humano.

PYTHONPATH=src .venv/bin/python scripts/run_s28_benchmark.py {probes,freeze,run,verify} --confirm-local-synthetic-only
"""

import argparse
from datetime import datetime, timezone

from aries.annotation.response_io import read_private
from aries.annotation_packages.workflow import ROOT
from aries.candidate_provisioning.local import file_digest
from aries.candidate_provisioning.method import select_method
from aries.machine_executor.contracts import require
from aries.machine_executor.selection import schedule
from aries.model_benchmark.control import (
    build_binding,
    canonical,
    directory,
    freeze,
    predecessor,
    read,
    verify_binding,
    write,
)
from aries.model_benchmark.verification import verify_result

PLAN = ROOT / "data/s28-execution-binding-v1"
ANCHOR = ROOT / "data/s28-external-anchor-v1.json"
PROBES = ROOT / "data/s28-probes-v1"
RESULT = ROOT / "data/s28-benchmark-v1"


def open_binding(p):
    b, anchor = read(PLAN / "binding.json"), read(ANCHOR)
    require(file_digest(PLAN / "binding.json") == anchor["binding_file_sha256"])
    verify_binding(b, anchor["binding_sha256"], p)
    return b, anchor


def records():
    return [read(path) for path in sorted((RESULT / "attempts").glob("*.json"))]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("probes", "freeze", "run", "verify"))
    parser.add_argument("--confirm-local-synthetic-only", action="store_true", required=True)
    args = parser.parse_args()
    p = predecessor()
    candidates = p["method"]["s26_plan"]["candidates"]
    if args.action == "probes":
        from aries.model_benchmark.driver import probe

        directory(PROBES)
        for candidate in candidates:
            result = probe(p, candidate)
            write(PROBES / (candidate["candidate_id"] + ".json"), result)
            require(result["probe_passed"], "S28_PREFLIGHT_FAILED")
            print(candidate["candidate_id"], "TECHNICAL_PROBE_PASS", flush=True)
    elif args.action == "freeze":
        inventory = read_private(ROOT / "data/s28-host-v1.json")
        old = p["method"]["s26_plan"]["hardware"]
        host = dict(old)
        require(
            inventory["os"]["PRETTY_NAME"] == old["os"]
            and inventory["cpu"]["model name"] == old["cpu"]
            and inventory["architecture"] == old["architecture"]
        )
        # Current availability is recorded, identity and device observations preserved.
        host["ram_available_bytes"] = inventory["memory_bytes"]["MemAvailable"]
        host["disk_available_bytes"] = inventory["disk_bytes"]["free"]
        require([g["vendor"] + ":" + g["device"] for g in inventory["gpus"]] == old["gpus"])
        probes = {
            str(path.relative_to(ROOT)): file_digest(path) for path in sorted(PROBES.glob("*.json"))
        }
        b = build_binding(p, host, probes)
        freeze(PLAN, ANCHOR, b, p)
        replay = build_binding(p, host, dict(reversed(list(probes.items()))))
        output = ROOT / "data/s28-execution-binding-replay-v1"
        freeze(output, ROOT / "data/s28-replay-anchor-v1.json", replay, p)
        require(
            (PLAN / "binding.json").read_bytes() == (output / "binding.json").read_bytes(),
            "S28_BYTE_REPLAY_FAILED",
        )
        print(
            "FROZEN_BEFORE_RESULTS", b["binding_sha256"], "CANONICAL_BYTE_REPLAY_PASS", flush=True
        )
    elif args.action == "run":
        from aries.model_benchmark.driver import attempt

        b, anchor = open_binding(p)
        require(not RESULT.exists(), "S28_RESULT_ALREADY_EXISTS_NO_AUTOMATIC_RERUN")
        directory(RESULT)
        directory(RESULT / "attempts")
        write(
            RESULT / "start.json",
            {
                "binding_sha256": b["binding_sha256"],
                "anchor_file_sha256": file_digest(ANCHOR),
                "started_at": datetime.now(timezone.utc).isoformat(),
            },
        )
        count = 0
        for candidate in b["method"]["s26_plan"]["candidates"]:
            for case, seed, repeat in schedule(candidate):
                require(type(seed) is int)
                record = attempt(b, anchor["binding_sha256"], p, candidate, case, seed, repeat)
                write(RESULT / "attempts" / f"{count:03d}.json", record)
                count += 1
                print(
                    candidate["candidate_id"],
                    f"attempt={count}/240",
                    record["row"]["provenance"]["status"],
                    flush=True,
                )
        values = records()
        result = select_method(b["method"], [r["row"] for r in values], b["method"]["plan_sha256"])
        verify_result(result, b, values)
        write(RESULT / "result.json", result)
        write(
            RESULT / "receipt.json",
            {
                "finished_at": datetime.now(timezone.utc).isoformat(),
                "result_sha256": result["result_sha256"],
                "attempt_files": {
                    path.name: file_digest(path)
                    for path in sorted((RESULT / "attempts").glob("*.json"))
                },
            },
        )
        print(result["status"], "winner=", result["winner"], flush=True)
    else:
        # Block construction/execution/selection in the verification process itself.
        from contextlib import ExitStack
        from unittest.mock import patch

        b, anchor = open_binding(p)
        with ExitStack() as stack:
            for target in (
                "aries.model_benchmark.driver.attempt",
                "aries.model_benchmark.transport.run_process",
                "aries.model_benchmark.control.build_binding",
                "aries.candidate_provisioning.method.select_method",
                "aries.candidate_provisioning.method.accepts",
                "aries.machine_executor.verification.evaluate_runs",
                "subprocess.Popen",
                "socket.socket",
            ):
                stack.enter_context(
                    patch(target, side_effect=AssertionError("S28_INDEPENDENT_ONLY"))
                )
            values = records()
            receipt = read(RESULT / "receipt.json")
            require(
                receipt["attempt_files"]
                == {
                    path.name: file_digest(path)
                    for path in sorted((RESULT / "attempts").glob("*.json"))
                }
            )
            require(len(values) == 240)
            require(all(anchor["created_at"] <= r["process"]["started_at"] for r in values))
            result = read(RESULT / "result.json")
            require(receipt["result_sha256"] == result["result_sha256"])
            verify_result(result, b, values)
            verify_result(result, b, list(reversed(values)))
            from aries.model_benchmark.verification import recompute

            require(canonical(recompute(b, values)) == (RESULT / "result.json").read_bytes())
        print(
            "S28_INDEPENDENT_VERIFICATION_PASS; REPLAY_BYTES_PASS; 240_ATTEMPTS; NO_INFERENCE",
            flush=True,
        )


if __name__ == "__main__":
    main()
