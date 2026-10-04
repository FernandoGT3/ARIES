"""S25 offline: entradas/import opt-in; nenhum executor, entrega ou operação científica."""

import argparse
import json
import subprocess
import sys
from pathlib import Path

from aries.annotation.response_io import read_private, write_bundle
from aries.annotation_packages.workflow import Inputs
from aries.collection import CollectionError
from aries.contracts import ContractError
from aries.provisional_labeling.contracts import PASSES, governance
from aries.provisional_labeling.verification import compare
from aries.provisional_labeling.workflow import (
    destination,
    import_pass,
    inspect_governance,
    inspect_pass,
    inspect_request,
    load_source,
    prepare,
)
from aries.repository import PersistenceError


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "operation",
        choices=(
            "prepare",
            "verify-input",
            "import-pass",
            "verify-pass",
            "compare",
            "record-governance",
            "verify-governance",
        ),
    )
    for name in (
        "base",
        "run",
        "capacity-proof",
        "selection",
        "packages",
        "s23",
        "rejection",
        "s24",
        "output",
    ):
        parser.add_argument("--" + name, type=Path, required=True)
    parser.add_argument("--audits", type=Path, nargs="+", required=True)
    parser.add_argument("--pass-id", choices=tuple(PASSES))
    for name in ("inputs", "response", "other-pass", "generation-receipt"):
        parser.add_argument("--" + name, type=Path)
    parser.add_argument("--confirm-machine-only", action="store_true")
    args = parser.parse_args(argv)
    if (
        args.operation in {"prepare", "import-pass", "record-governance"}
        and not args.confirm_machine_only
    ):
        parser.error("escrita exige --confirm-machine-only; não autoriza uso humano")
    if (
        args.operation not in {"compare", "record-governance", "verify-governance"}
        and args.pass_id is None
    ):
        parser.error("operação exige --pass-id")
    if args.operation == "import-pass" and (
        args.inputs is None or args.response is None or args.generation_receipt is None
    ):
        parser.error("import-pass exige --inputs, --response e --generation-receipt privados")
    if args.operation == "compare" and args.other_pass is None:
        parser.error("compare exige --output passe A e --other-pass passe B")
    try:
        source = load_source(
            args.packages,
            Inputs(args.base, tuple(args.audits), args.run, args.capacity_proof, args.selection),
            args.s23,
            args.rejection,
            args.s24,
        )
        if args.operation == "prepare":
            result = prepare(args.output, source, args.pass_id, confirm=True)
        elif args.operation == "verify-input":
            result = inspect_request(args.output, source, args.pass_id)
        elif args.operation == "import-pass":
            result = import_pass(
                args.output,
                read_private(args.response),
                args.inputs,
                source,
                args.pass_id,
                confirm=True,
                generation_receipt=read_private(args.generation_receipt),
            )
        elif args.operation == "verify-pass":
            result = inspect_pass(args.output, source, args.pass_id)
        elif args.operation == "record-governance":
            destination(args.output)
            value = governance(source)
            write_bundle(args.output, {"governance.json": value})
            result = inspect_governance(args.output, source)
        elif args.operation == "verify-governance":
            result = inspect_governance(args.output, source)
        else:
            directories = {"machine-pass-A": args.output, "machine-pass-B": args.other_pass}
            for pass_id, directory in directories.items():
                inspect_pass(directory, source, pass_id)
            result = compare(
                read_private(args.output / "response.json"),
                read_private(args.other_pass / "response.json"),
                {p: read_private(d / "request.json") for p, d in directories.items()},
                source,
            )
    except (
        ContractError,
        CollectionError,
        PersistenceError,
        OSError,
        ValueError,
        TypeError,
        KeyError,
        subprocess.SubprocessError,
        RecursionError,
        MemoryError,
    ):
        # Nunca imprimir exceção recebida do modelo, paths, IDs, textos ou rationales.
        print(
            json.dumps(
                {
                    "status": "S25_INCOMPLETE",
                    "error_code": "INVALID_OR_INCOMPLETE_EVIDENCE",
                    "ready_for_human_annotation": "NO",
                }
            ),
            file=sys.stderr,
        )
        return 1
    print(json.dumps(result))
    return 0


if __name__ == "__main__":
    sys.exit(main())
