"""CLI privada: admit-synthetic → plan → run → inspect; nenhum comando live."""

import argparse
import json
from pathlib import Path

from aries.classification.contracts import ClassificationError
from aries.contracts import ContractError

from . import inputs, plan, workflow
from .methods import Method


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    admit = sub.add_parser("admit-synthetic")
    admit.add_argument("output", type=Path)
    admit.add_argument("--include-extra", action="store_true")
    build = sub.add_parser("plan")
    build.add_argument("admission", type=Path)
    build.add_argument("output", type=Path)
    build.add_argument("--baseline", action="store_true")
    build.add_argument(
        "--llm-mode", choices=("SIMULATED", "HISTORICAL_REPLAY", "LIVE_BLOCKED", "NOT_EXECUTED")
    )
    build.add_argument(
        "--scenario",
        choices=("standard", "disagree", "invalid", "timeout", "unexpected"),
        default="standard",
    )
    build.add_argument("--historical", type=Path)
    run = sub.add_parser("run")
    run.add_argument("plan", type=Path)
    run.add_argument("output", type=Path)
    run.add_argument("--plan-sha256", required=True)
    query = sub.add_parser("inspect")
    query.add_argument("directory", type=Path)
    query.add_argument(
        "--private-json", type=Path, help="Exporte resultados somente para novo arquivo privado"
    )
    args = parser.parse_args()
    try:
        if args.command == "admit-synthetic":
            inputs.admit(args.output, include_extra=args.include_extra)
            print("SYNTHETIC_ADMISSION_CREATED")
        elif args.command == "plan":
            methods = []
            if args.baseline:
                methods.append(Method("RULE_BASELINE", "EXECUTE"))
            if args.llm_mode:
                methods.append(Method("LLM_EXPERIMENTAL", args.llm_mode, args.scenario))
            print(
                plan.build(args.admission, args.output, tuple(methods), historical=args.historical)
            )
        else:
            report = (
                workflow.run(args.plan, args.output, expected_plan_sha256=args.plan_sha256)
                if args.command == "run"
                else workflow.inspect(args.directory)
            )
            if args.command == "inspect" and args.private_json:
                from .storage import save

                save(args.private_json, report)
            # IDs, textos, paths e resultados individuais continuam privados.
            print(
                json.dumps(
                    {
                        k: report[k]
                        for k in (
                            "schema",
                            "documents",
                            "purpose",
                            "scientific_evaluation",
                            "logical_sha256",
                        )
                    }
                )
            )
        return 0
    except (ContractError, ClassificationError, OSError, ValueError, TypeError, KeyError):
        print("S39_OPERATION_REJECTED; inspect private artifacts and validate inputs")
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
