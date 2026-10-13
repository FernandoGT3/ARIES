"""Explicit live opt-in: at most three fixed synthetic requests, private fresh output."""

import argparse
import json
import os
from dataclasses import asdict
from datetime import datetime, timezone
from hashlib import sha256
from pathlib import Path
from time import monotonic
from typing import Any
from uuid import uuid4

from aries.classification.contracts import Classifier, PreparedReference
from aries.preprocessing.contracts import fingerprint

from .adapter import LlamaClassifier
from .config import (
    ADAPTER_VERSION,
    MODEL_REVISION,
    MODEL_SHA256,
    RUNTIME_COMMIT,
    InferenceError,
    Settings,
)
from .protocol import PARSER_VERSION, PROMPT_VERSION, SYSTEM_PROMPT, configuration_id
from .synthetic import documents
from .transport import HttpTransport, Transport, readiness


def plan(settings: Settings) -> dict[str, Any]:
    return {
        "schema_version": "s37-synthetic-run-v1",
        "purpose": "SYNTHETIC_ENGINEERING_ONLY",
        "adapter_version": ADAPTER_VERSION,
        "configuration": asdict(settings),
        "configuration_sha256": configuration_id(settings),
        "prompt_version": PROMPT_VERSION,
        "prompt_sha256": fingerprint(SYSTEM_PROMPT),
        "parser_version": PARSER_VERSION,
        "contract_version": "ClassificationResult/1",
        "expected_model_sha256": MODEL_SHA256,
        "expected_model_revision": MODEL_REVISION,
        "expected_runtime_commit": RUNTIME_COMMIT,
        "artifact_identity_observed_by_http": False,
        "rights_basis": "PROJECT_AUTHORED_SYNTHETIC_INPUTS_ONLY",
        "inputs": [asdict(PreparedReference.of(p)) for p in documents()],
        "max_generation_requests": 3,
        "generation_retries": 0,
        "software": {
            p.name: sha256(p.read_bytes()).hexdigest()
            for p in sorted(Path(__file__).parent.glob("*.py"))
        },
    }


def save(directory: Path, name: str, value: object) -> None:
    data = (
        json.dumps(value, ensure_ascii=True, sort_keys=True, indent=2, allow_nan=False) + "\n"
    ).encode()
    fd = os.open(directory / name, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, "wb") as file:
        file.write(data)


def run(transport: Transport, settings: Settings, output: Path) -> dict[str, Any]:
    # Operator-owned storage under ignored data/, no overwrite or symlink aliases.
    root = Path.cwd() / "data"
    if (
        not output.resolve().is_relative_to(root.resolve())
        or output.resolve() == root.resolve()
        or output.is_symlink()
        or any(p.is_symlink() for p in output.absolute().parents)
    ):
        raise InferenceError("PRIVATE_OUTPUT_REQUIRED")
    output.mkdir(mode=0o700, parents=False, exist_ok=False)
    frozen_plan = plan(settings)
    save(output, "plan.json", frozen_plan)
    run_id = str(uuid4())
    started_at = datetime.now(timezone.utc).isoformat()
    start = monotonic()
    attempts: list[dict[str, Any]] = []
    readiness_error = None
    health_seconds = None
    classifier = LlamaClassifier(transport, settings)
    port: Classifier = classifier
    try:
        readiness(transport, settings)
        health_seconds = monotonic() - start
    except InferenceError as error:
        readiness_error = error.code
    if readiness_error is None:
        for index, document in enumerate(documents(), 1):
            begin = monotonic()
            row: dict[str, Any] = {
                "attempt_id": f"{run_id}:{index}",
                "input": asdict(PreparedReference.of(document)),
                "result": None,
                "error_code": None,
            }
            try:
                result = port.classify(document)
                result.validate(document)
                row["result"] = result.to_mapping()
            except InferenceError as error:
                row["error_code"] = error.code
            row.update(duration_seconds=monotonic() - begin, telemetry=classifier.last_telemetry)
            row["sha256"] = fingerprint(row)
            save(output, f"attempt-{index}.json", row)
            attempts.append(row)
            if row["error_code"] in {
                "HTTP_UNAUTHORIZED",
                "HTTP_FORBIDDEN",
                "HTTP_RATE_LIMIT",
                "HTTP_SERVER_ERROR",
                "HTTP_UNAVAILABLE",
                "TRANSPORT_FAILED",
                "CONNECT_TIMEOUT",
                "READ_TIMEOUT",
            }:
                break
    report = {
        "run_id": run_id,
        "started_at": started_at,
        "finished_at": datetime.now(timezone.utc).isoformat(),
        "duration_seconds": monotonic() - start,
        "readiness_seconds": health_seconds,
        "readiness_error": readiness_error,
        "attempt_count": len(attempts),
        "valid_results": sum(a["result"] is not None for a in attempts),
        "operational_errors": sum(a["error_code"] is not None for a in attempts),
        "attempt_hashes": [a["sha256"] for a in attempts],
        "plan_sha256": fingerprint(frozen_plan),
        "scientific_evaluation": "NOT_PERFORMED",
        # These are operational observations outside the HTTP response, never invented.
        "vm_memory_bytes": None,
        "vm_cost_usd": None,
        "vm_final_state": "NOT_OBSERVED_BY_CLIENT",
    }
    report["sha256"] = fingerprint(report)
    save(output, "report.json", report)
    return report


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--live", action="store_true", help="Explicit synthetic inference opt-in")
    parser.add_argument("--key-file", type=Path)
    parser.add_argument("--output", type=Path)
    parser.add_argument("--endpoint", default="http://127.0.0.1:8080")
    parser.add_argument("--connect-timeout", type=float, default=5.0)
    parser.add_argument("--read-timeout", type=float, default=180.0)
    parser.add_argument("--max-tokens", type=int, default=1024)
    args = parser.parse_args()
    try:
        settings = Settings(
            endpoint=args.endpoint,
            connect_timeout=args.connect_timeout,
            read_timeout=args.read_timeout,
            max_tokens=args.max_tokens,
        )
        if not args.live:
            print(json.dumps(plan(settings), indent=2))
            return 0
        if args.key_file is None or args.output is None:
            parser.error("--live requires --key-file and --output")
        report = run(HttpTransport(settings, args.key_file), settings, args.output)
        print(
            json.dumps(
                {
                    n: report[n]
                    for n in (
                        "attempt_count",
                        "valid_results",
                        "operational_errors",
                        "readiness_error",
                    )
                }
            )
        )
        return int(report["readiness_error"] is not None or report["operational_errors"] > 0)
    except InferenceError as error:
        print(error.code)
        return 1
    except OSError:
        print("PRIVATE_STORAGE_UNAVAILABLE")
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
