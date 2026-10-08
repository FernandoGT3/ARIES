"""Verificador independente; opcionalmente fecha readiness e binding elegível local."""

import argparse
from pathlib import Path

from aries.historical_cli import software_snapshot
from aries.initial_model.control import digest, read, write
from aries.initial_model.profile import artifact_identity
from aries.local_readiness.artifact import verify_model, verify_runtime
from aries.local_readiness.context import inputs_for_counting, source_and_requests
from aries.local_readiness.profiles import profile
from aries.local_readiness.readiness import assess, freeze
from aries.local_readiness.verification import verify_attempt, verify_binding, verify_context

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--close-local", action="store_true")
    args = parser.parse_args()
    root = Path("data/s30-local-v1")
    weights = verify_model(Path("data/s30-weights-v1/gpt-oss-20b-MXFP4.gguf"), artifact_identity())
    runtime = verify_runtime(Path("data/s27-provisioned-v1/runtime/llama-b11429"))
    probes = [verify_attempt(p.parent) for p in sorted(root.glob("*/result.json"))]
    source, requests = source_and_requests()
    context = (
        verify_context(Path("data/s30-context-v1"), inputs_for_counting(source, requests))
        if Path("data/s30-context-v1/result.json").exists()
        else None
    )
    host = read(root / "host.json")
    controls = read(root / "process-controls-v2.json")
    controlled = [r["result"] for r in controls["results"]] == ["oom-kill", "timeout", "success"]
    readiness = assess(weights["status"] == "VERIFIED", probes, context, controlled)
    evidence = {
        "artifact_identity": artifact_identity(),
        "runtime_sha256": runtime,
        "host": host,
        "configuration": profile("operational-32k"),
        "software": software_snapshot(),
        "requests_sha256": digest(requests),
        "probe_results": probes,
        "context_result": context,
    }
    binding = Path("data/s30-execution-binding-v1")
    anchor = root / "execution-anchor-v1.json"
    if args.close_local:
        if readiness["binding_eligible"]:
            freeze(binding, anchor, readiness, evidence)
            verify_binding(binding, anchor, evidence)
            readiness["EXECUTION_BINDING_FROZEN"] = True
            readiness["READY_FOR_MACHINE_PASSES"] = True
        else:
            assert not binding.exists() and not anchor.exists()
        write(root / "readiness.json", readiness)
        write(root / "closure-evidence.json", evidence)
    elif (root / "readiness.json").exists():
        previous = read(root / "readiness.json")
        if readiness["binding_eligible"]:
            verify_binding(binding, anchor, evidence)
            readiness["EXECUTION_BINDING_FROZEN"] = True
            readiness["READY_FOR_MACHINE_PASSES"] = True
        assert previous == readiness
        assert read(root / "closure-evidence.json") == evidence
    print(readiness)
