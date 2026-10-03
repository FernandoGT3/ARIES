"""Seleção S21 offline e opt-in; diagnose não escolhe IDs; verify reabre o bundle."""

import argparse
import json
import sys
from pathlib import Path

from aries.annotation.workflow import write_artifact
from aries.calibration_selection.workflow import create_bundle, load_inputs, verify_bundle
from aries.classification.corpus import read_json
from aries.collection import CollectionError
from aries.contracts import ContractError
from aries.repository import PersistenceError


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("operation", choices=("diagnose", "select", "verify"))
    parser.add_argument("--base", type=Path, required=True)
    parser.add_argument("--audits", type=Path, nargs="+", required=True)
    parser.add_argument("--run", type=Path, required=True)
    parser.add_argument("--capacity-proof", type=Path, required=True)
    parser.add_argument(
        "--output", type=Path, required=True, help="Novo destino, ou bundle a verificar"
    )
    parser.add_argument("--design", type=Path, default=Path("config/calibration-design-v2.json"))
    parser.add_argument(
        "--historical-plan", type=Path, default=Path("config/calibration-selection-v1.json")
    )
    parser.add_argument("--confirm-human-checkpoint", action="store_true")
    args = parser.parse_args(argv)
    if args.operation == "select" and not args.confirm_human_checkpoint:
        parser.error("select exige --confirm-human-checkpoint")
    try:
        design, plan = read_json(args.design), read_json(args.historical_plan)
        view, proof, lineage = load_inputs(
            args.base, args.audits, args.run, design, plan, args.capacity_proof
        )
        if args.operation == "diagnose":
            write_artifact(args.output, proof)
            result = {
                k: proof[k] for k in ("status", "feasible", "selected_count", "calibration_sample")
            }
        elif args.operation == "verify":
            result = verify_bundle(args.output, view, design, plan, lineage)
        else:
            result = create_bundle(
                args.output,
                view,
                design,
                plan,
                lineage,
                confirm_human_checkpoint=args.confirm_human_checkpoint,
            )
    except (
        ContractError,
        CollectionError,
        PersistenceError,
        OSError,
        ValueError,
        KeyError,
        TypeError,
        RecursionError,
        MemoryError,
    ):
        print(
            json.dumps(
                {
                    "component": "aries.calibration_selection",
                    "status": "incomplete",
                    "error_code": "SELECTION_INPUT_OR_EXECUTION_ERROR",
                    "feasible": None,
                    "selected_count": 0,
                    "calibration_sample": "NOT_CREATED",
                }
            ),
            file=sys.stderr,
        )
        return 1
    print(json.dumps(result))
    return 1 if result["status"] == "NOT_CREATED" else 0


if __name__ == "__main__":
    sys.exit(main())
