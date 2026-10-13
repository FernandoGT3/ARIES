"""Separate prospective runner; a frozen matching plan is required before live I/O."""

import argparse
import json
from dataclasses import asdict
from datetime import datetime, timezone
from hashlib import sha256
from pathlib import Path
from time import monotonic
from typing import Any
from uuid import uuid4

from s37_gcp.config import InferenceError, Settings
from s37_gcp.smoke import plan as plan_v1
from s37_gcp.smoke import save
from s37_gcp.synthetic import documents
from s37_gcp.transport import HttpTransport, Transport, readiness, strict_json

from aries.classification.contracts import PreparedReference
from aries.preprocessing.contracts import fingerprint

from .adapter import LlamaClassifier
from .protocol import (
    ADAPTER_VERSION,
    LOCATOR_VERSION,
    PARSER_VERSION,
    PROMPT_VERSION,
    SYSTEM_PROMPT,
    configuration_id,
    request,
)


def plan(settings: Settings) -> dict[str, Any]:
    previous = plan_v1(settings)
    root = Path(__file__).parent.parent
    return previous | {
        "schema_version": "s37-synthetic-run-v2",
        "adapter_version": ADAPTER_VERSION,
        "configuration_sha256": configuration_id(settings),
        "prompt_version": PROMPT_VERSION,
        "prompt_sha256": fingerprint(SYSTEM_PROMPT),
        "parser_version": PARSER_VERSION,
        "locator_version": LOCATOR_VERSION,
        "predecessor_plan_sha256": fingerprint(previous),
        "wire_request_sha256": [fingerprint(request(d, settings)) for d in documents()],
        "wire_evidence_fields": ["field", "quote"],
        "response_format": {"type": "json_object"},
        "reasoning_format": "deepseek",
        "reasoning_effort": "low",
        "stream": False,
        "software": {
            str(p.relative_to(root)): sha256(p.read_bytes()).hexdigest()
            for package in ("s37_gcp", "s37_gcp_v2")
            for p in sorted((root / package).glob("*.py"))
        },
    }


def verify_plan(expected: object, settings: Settings) -> dict[str, Any]:
    current = plan(settings)
    if not isinstance(expected, dict) or fingerprint(expected) != fingerprint(current):
        raise InferenceError("PROSPECTIVE_PLAN_MISMATCH")
    return current


def run(
    transport: Transport, settings: Settings, output: Path, expected_plan: object
) -> dict[str, Any]:
    frozen = verify_plan(expected_plan, settings)
    root = Path.cwd() / "data"
    if (
        not output.resolve().is_relative_to(root.resolve())
        or output.resolve() == root.resolve()
        or output.is_symlink()
        or any(p.is_symlink() for p in output.absolute().parents)
    ):
        raise InferenceError("PRIVATE_OUTPUT_REQUIRED")
    output.mkdir(mode=0o700, parents=False, exist_ok=False)
    save(output, "plan.json", frozen)
    run_id = str(uuid4())
    started_at = datetime.now(timezone.utc).isoformat()
    begin = monotonic()
    classifier = LlamaClassifier(transport, settings)
    attempts: list[dict[str, Any]] = []
    readiness_error = None
    readiness_seconds = None
    try:
        readiness(transport, settings)
        readiness_seconds = monotonic() - begin
    except InferenceError as error:
        readiness_error = error.code
    if readiness_error is None:
        for index, document in enumerate(documents(), 1):
            start = monotonic()
            row: dict[str, Any] = {
                "attempt_id": f"{run_id}:{index}",
                "input": asdict(PreparedReference.of(document)),
                "result": None,
                "error_code": None,
            }
            try:
                result = classifier.classify(document)
                result.validate(document)
                row["result"] = result.to_mapping()
            except InferenceError as error:
                row["error_code"] = error.code
            row.update(duration_seconds=monotonic() - start, telemetry=classifier.last_telemetry)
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
        "duration_seconds": monotonic() - begin,
        "readiness_seconds": readiness_seconds,
        "readiness_error": readiness_error,
        "attempt_count": len(attempts),
        "valid_results": sum(a["result"] is not None for a in attempts),
        "operational_errors": sum(a["error_code"] is not None for a in attempts),
        "attempt_hashes": [a["sha256"] for a in attempts],
        "plan_sha256": fingerprint(frozen),
        "scientific_evaluation": "NOT_PERFORMED",
        "vm_memory_bytes": None,
        "vm_cost_usd": None,
        "vm_final_state": "NOT_OBSERVED_BY_CLIENT",
    }
    report["sha256"] = fingerprint(report)
    save(output, "report.json", report)
    return report


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--live", action="store_true")
    parser.add_argument("--key-file", type=Path)
    parser.add_argument("--output", type=Path)
    parser.add_argument("--expected-plan", type=Path)
    args = parser.parse_args()
    settings = Settings()
    if not args.live:
        print(json.dumps(plan(settings), indent=2))
        return 0
    if args.key_file is None or args.output is None or args.expected_plan is None:
        parser.error("--live requires --key-file, --output and --expected-plan")
    try:
        expected = strict_json(args.expected_plan.read_bytes())
        verify_plan(expected, settings)
        report = run(HttpTransport(settings, args.key_file), settings, args.output, expected)
        print(
            json.dumps(
                {
                    k: report[k]
                    for k in (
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
