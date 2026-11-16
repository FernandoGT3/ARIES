"""CLI offline da A09-P2: ``derive``, ``verify`` e ``reopen``.

Executar a partir da raiz cujo ``data/`` contém os pacotes privados (regra de
``s39_p.storage``), com ``src``, ``extensions``, ``experimental`` e a raiz do código no
``PYTHONPATH``. A saída impressa contém somente identidades, hashes e contagens; nunca
texto documental.
"""

from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

from aries.contracts import ContractError

from .derived import derive, persist, reopen_derived, verify
from .sources import Sources


def _sources(args: argparse.Namespace) -> Sources:
    return Sources(
        Path(args.corpus),
        args.corpus_sha256,
        Path(args.c0),
        Path(args.c1v2_batch),
        Path(args.c1v2_ledger),
        args.c1v2_manifest_sha256,
    )


def _summary(package: dict[str, object]) -> dict[str, object]:
    manifest = package["manifest.json"]
    receipt = package["receipt"]
    assert isinstance(manifest, dict) and isinstance(receipt, dict)
    return {
        "manifest_sha256": receipt["manifest_sha256"],
        "files": receipt["files"],
        "sources": manifest["sources"],
        "counts": manifest["counts"],
        "operational": receipt["operational"],
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m a09_consultative")
    commands = parser.add_subparsers(dest="command", required=True)
    for name in ("derive", "verify"):
        command = commands.add_parser(name)
        command.add_argument("--corpus", required=True)
        command.add_argument("--corpus-sha256", required=True)
        command.add_argument("--c0", required=True)
        command.add_argument("--c1v2-batch", required=True)
        command.add_argument("--c1v2-ledger", required=True)
        command.add_argument("--c1v2-manifest-sha256", required=True)
        command.add_argument("--output", required=True)
    commands.add_parser("reopen").add_argument("--output", required=True)
    args = parser.parse_args(argv)

    def clock() -> datetime:
        return datetime.now(timezone.utc)

    try:
        if args.command == "derive":
            sources = _sources(args)
            result = _summary(persist(derive(sources, clock), Path(args.output), sources))
        elif args.command == "verify":
            result = verify(Path(args.output), _sources(args), clock)
        else:
            result = _summary(reopen_derived(Path(args.output)))
    except ContractError as error:
        print(json.dumps({"error": str(error)}), file=sys.stderr)
        return 2
    print(json.dumps(result, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
