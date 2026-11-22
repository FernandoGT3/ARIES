"""CLI do piloto E3-B. REPLAY é o padrão; LIVE exige ``--live`` e autorização vinculada.

    python -m e3_pilot profile-hash --profile PERFIL.json
    python -m e3_pilot exclusions --catalog data/CATALOGO --output data/E3/exclusions.json
    python -m e3_pilot run --profile PERFIL.json --exclusions data/E3/exclusions.json \
        --state data/E3/state --output data/E3/run-N --replay data/E3/.../acquisition.json
    python -m e3_pilot run ... --live --authorization data/E3/live-authorization.json
    python -m e3_pilot reopen --output data/E3/run-N --state data/E3/state
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

from s37_gcp.transport import strict_json
from s39_p.storage import private, save

from aries.collection import CollectionError
from aries.contracts import ContractError
from aries.repository import PersistenceError

from .pilot import reopen, run
from .profile import build_exclusions, load_profile, max_requests, profile_sha256


def _profile(path: str) -> dict[str, Any]:
    value = strict_json(Path(path).read_bytes())
    if not isinstance(value, dict):
        raise ContractError("E3_PROFILE_FIELDS")
    return value


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="e3_pilot")
    commands = parser.add_subparsers(dest="command", required=True)
    digest = commands.add_parser("profile-hash")
    digest.add_argument("--profile", required=True)
    exclusions = commands.add_parser("exclusions")
    exclusions.add_argument("--catalog", required=True)
    exclusions.add_argument("--output", required=True)
    execute = commands.add_parser("run")
    for name in ("--profile", "--exclusions", "--state", "--output"):
        execute.add_argument(name, required=True)
    execute.add_argument("--replay")
    execute.add_argument("--live", action="store_true")
    execute.add_argument("--authorization")
    opened = commands.add_parser("reopen")
    opened.add_argument("--output", required=True)
    opened.add_argument("--state", required=True)
    args = parser.parse_args(argv)
    try:
        if args.command == "profile-hash":
            profile = load_profile(_profile(args.profile))
            result: dict[str, Any] = {
                "profile_id": profile["profile_id"],
                "profile_sha256": profile_sha256(profile),
                "max_requests": max_requests(profile),
            }
        elif args.command == "exclusions":
            value = build_exclusions(Path(args.catalog))
            target = private(Path(args.output))
            target.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
            save(target, value)
            result = {
                "catalog_import_id": value["catalog_import_id"],
                "e23": len(value["e23"]),
                "s51a": len(value["s51a"]),
            }
        elif args.command == "run":
            result = run(
                _profile(args.profile),
                Path(args.exclusions),
                Path(args.state),
                Path(args.output),
                mode="LIVE" if args.live else "REPLAY",
                replay=Path(args.replay) if args.replay else None,
                authorization=Path(args.authorization) if args.authorization else None,
            )
        else:
            result = reopen(Path(args.output), Path(args.state))
    except (ContractError, CollectionError, PersistenceError, OSError) as error:
        code = getattr(error, "code", None) or str(error).split(":")[0] or type(error).__name__
        print(json.dumps({"error": code}), file=sys.stderr)
        return 2
    print(json.dumps(result, ensure_ascii=False, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
