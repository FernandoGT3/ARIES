"""Mede 120 apresentações privadas, apenas com tokenizer vocab-only, opt-in."""

import argparse
import fcntl
import os
from pathlib import Path

from aries.historical_cli import software_snapshot
from aries.initial_model.control import digest, write
from aries.initial_model.profile import artifact_identity
from aries.local_readiness.artifact import verify_model, verify_runtime
from aries.local_readiness.context import inputs_for_counting, source_and_requests, summarize
from aries.local_readiness.profiles import profile
from aries.local_readiness.transport import run
from aries.local_readiness.workflow import budget_now, snapshot_software

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--confirm-tokenization-only", action="store_true", required=True)
    parser.parse_args()
    folder = Path("data/s30-context-v1")
    with os.fdopen(
        os.open("data/s30-local-v1/execution.lock", os.O_CREAT | os.O_RDWR | os.O_NOFOLLOW, 0o600),
        "r+",
    ) as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        model = Path("data/s30-weights-v1/gpt-oss-20b-MXFP4.gguf")
        runtime = Path("data/s27-provisioned-v1/runtime/llama-b11429")
        artifact = verify_model(model, artifact_identity())
        runtime_hash = verify_runtime(runtime)
        source, requests = source_and_requests()
        rows = inputs_for_counting(source, requests)
        c = profile("operational-32k")
        budget = budget_now()
        folder.mkdir(mode=0o700)
        plan = {
            "schema_version": "s30-tokenization-plan-v1",
            "requests_sha256": digest(requests),
            "artifact": artifact,
            "runtime_sha256": runtime_hash,
            "configuration": c,
            "budget": budget,
            "software": software_snapshot(),
            "rights_verified": True,
            "inference_authorized": False,
        }
        snapshot_software(folder, plan["software"])
        write(folder / "plan.json", plan)
        measurements = []
        for index, row in enumerate(rows):
            result = run(runtime, model, row["prompt"], c, budget, tokenize=True)
            measurement = {k: v for k, v in row.items() if k != "prompt"}
            measurement.update({"input_tokens": result["token_count"], "observation": result})
            write(folder / f"item-{index:03}.json", measurement)
            if result["status"] != "PASS":
                raise SystemExit("S30_TOKENIZATION_FAILED; private evidence retained")
            measurements.append(measurement)
            if (index + 1) % 20 == 0:
                print(f"Tokenização: {index + 1}/120 apresentações", flush=True)
        assert digest(requests) == plan["requests_sha256"]
        assert verify_model(model, artifact_identity()) == artifact
        assert verify_runtime(runtime) == runtime_hash
        report = {
            "schema_version": "s30-context-result-v1",
            "plan_sha256": digest(plan),
            "rows_sha256": digest(measurements),
            **summarize(measurements, c["context_tokens"], c["max_output_tokens"]),
        }
        write(folder / "result.json", report)
        print(report)
