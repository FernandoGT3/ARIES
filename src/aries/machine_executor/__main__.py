"""CLI de inspeção/plano, sem comando de inferência ou benchmark de modelos reais."""

import argparse
import json
import sys
from pathlib import Path
from typing import Any

from aries.annotation.response_io import read_private
from aries.contracts import ContractError
from aries.machine_executor.contracts import (
    LOCAL_POLICY,
    gate_failures,
    validate_candidate,
    validate_descriptor,
)
from aries.machine_executor.executor import unavailable_preflight, validate_preflight
from aries.machine_executor.selection import PROCEDURE
from aries.machine_executor.workflow import freeze_plan, inspect_plan, inspect_result
from aries.preprocessing.contracts import fingerprint


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="ARIES S26: local machine-only, no real inference")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("describe")
    sub.add_parser("preflight")
    for command in ("validate-descriptor", "inspect-candidate"):
        sub.add_parser(command).add_argument("--input", type=Path, required=True)
    p = sub.add_parser("create-plan")
    p.add_argument("--specification", type=Path, required=True)
    p.add_argument("--output", type=Path, required=True)
    p.add_argument("--confirm-private-write", action="store_true")
    for command in ("verify-plan", "verify-result"):
        p = sub.add_parser(command)
        p.add_argument("--plan", type=Path, required=True)
        p.add_argument("--expected-plan-sha256", required=True)
        if command == "verify-result":
            p.add_argument("--result", type=Path, required=True)
    args = parser.parse_args(argv)
    result: dict[str, Any]
    try:
        if args.command == "describe":
            result = {
                "status": "NOT_CONFIGURED",
                "policy": LOCAL_POLICY,
                "procedure_sha256": fingerprint(PROCEDURE),
                "concrete_backend": "NOT_SELECTED",
                "concrete_model": "NOT_SELECTED",
            }
        elif args.command == "preflight":
            preflight = validate_preflight(unavailable_preflight())
            # Hardware inventory is available via API; CLI never prints host details.
            result = {
                "status": preflight["status"],
                "error_code": preflight["error_code"],
                "execution": "NOT_EXECUTED",
                "hardware_sha256": fingerprint(preflight["hardware"]),
            }
        elif args.command == "validate-descriptor":
            validate_descriptor(read_private(args.input))
            result = {"status": "DESCRIPTOR_VALID", "runtime_tested": False}
        elif args.command == "inspect-candidate":
            c = validate_candidate(read_private(args.input))
            failures = gate_failures(c)
            result = {
                "status": "CANDIDATE_INELIGIBLE"
                if failures
                else "DECLARED_GATES_PASSED_NOT_ATTESTED",
                "failed_gates": failures,
            }
        elif args.command == "create-plan":
            result = freeze_plan(
                args.output, read_private(args.specification), confirm=args.confirm_private_write
            )
        elif args.command == "verify-plan":
            result = inspect_plan(args.plan, args.expected_plan_sha256)
        else:
            result = inspect_result(args.result, args.plan, args.expected_plan_sha256)
    except (ContractError, OSError, ValueError, TypeError, KeyError, RecursionError):
        print(
            json.dumps(
                {
                    "status": "S26_INCOMPLETE",
                    "error_code": "INVALID_OR_INCOMPLETE_EVIDENCE",
                    "execution": "NOT_EXECUTED",
                }
            ),
            file=sys.stderr,
        )
        return 1
    print(json.dumps(result))
    return 0


if __name__ == "__main__":
    sys.exit(main())
