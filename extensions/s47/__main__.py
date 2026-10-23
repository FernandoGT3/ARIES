"""Offline execute/admit or read-only query; stdout can contain private text."""

import argparse
import json
from pathlib import Path

from s39_p.storage import unseal

from .workflow import audit, reopen, run


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("operation", choices=("run", "query", "audit"))
    parser.add_argument("output", type=Path)
    parser.add_argument("--admission", type=Path)
    parser.add_argument("--revoked", action="store_true")
    args = parser.parse_args()
    if args.operation == "run":
        if args.admission is None:
            parser.error("run requires a sealed private --admission")
        if args.revoked:
            parser.error("run does not accept --revoked")
        result = run(unseal(args.admission), args.output)
    elif args.operation == "query":
        if args.admission is not None:
            parser.error("query accepts no input or execution option")
        result = reopen(args.output, revoked=args.revoked)
    else:
        if args.admission is not None:
            parser.error("audit accepts no input or execution option")
        result = audit(args.output, revoked=args.revoked)
    print(json.dumps(result, ensure_ascii=True, sort_keys=True))


if __name__ == "__main__":
    main()
