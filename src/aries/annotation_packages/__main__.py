"""Preparação S22 opt-in ou verificação offline; nunca inicia anotação."""

import argparse
import json
import sys
from pathlib import Path

from aries.annotation_packages import PackagePreparationBlocked
from aries.annotation_packages.workflow import Inputs, create_bundle, verify_bundle
from aries.collection import CollectionError
from aries.contracts import ContractError
from aries.repository import PersistenceError


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("operation", choices=("prepare", "verify"))
    for name in ("base", "run", "capacity-proof", "selection", "output"):
        parser.add_argument("--" + name, type=Path, required=True)
    parser.add_argument("--audits", type=Path, nargs="+", required=True)
    parser.add_argument("--confirm-preparation", action="store_true")
    args = parser.parse_args(argv)
    if args.operation == "prepare" and not args.confirm_preparation:
        parser.error("prepare exige --confirm-preparation; não autoriza uso humano")
    inputs = Inputs(args.base, tuple(args.audits), args.run, args.capacity_proof, args.selection)
    try:
        report = (
            create_bundle(args.output, inputs, confirm_preparation=True)
            if args.operation == "prepare"
            else verify_bundle(args.output, inputs)
        )
    except PackagePreparationBlocked:
        print(
            json.dumps(
                {
                    "component": "aries.annotation_packages",
                    "status": "PACKAGE_PREPARATION_BLOCKED",
                    "reason": "INTERNAL_OR_ANNOTATION_RIGHTS_UNCONFIRMED",
                    "annotation_packages": "INCOMPLETE",
                    "ready_for_human_annotation": "NO",
                }
            ),
            file=sys.stderr,
        )
        return 1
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
                    "component": "aries.annotation_packages",
                    "status": "PACKAGE_PREPARATION_INCOMPLETE",
                    "annotation_packages": "INCOMPLETE",
                    "ready_for_human_annotation": "NO",
                }
            ),
            file=sys.stderr,
        )
        return 1
    print(json.dumps(report))
    return 0


if __name__ == "__main__":
    sys.exit(main())
