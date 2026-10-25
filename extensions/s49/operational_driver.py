"""Import-safe S49 operational bootstrap; private plans remain outside Git.

The previous private wrapper executed at module import time. Python ``spawn``
imports the parent entrypoint before invoking its target, so that wrapper repeated
the whole preflight in the child. This module deliberately performs no work until
``main`` is called under the ``__main__`` guard.
"""

import argparse
import json
from pathlib import Path
from typing import Any, Sequence

from s39_p import storage
from s41_p.contracts import require

from .operational import execute, preflight


def run(directory: Path, expected_dossier_sha256: str, *, execute_live: bool) -> dict[str, Any]:
    """Compose existing S49 boundaries without embedding session-specific data."""
    directory = directory.resolve()
    if execute_live:
        result = execute(directory, expected_dossier_sha256, enable_live=True)
        return {
            "status": result.get("status"),
            "calls": result.get("calls"),
            "shutdown": result.get("shutdown"),
            "result_sha256": result.get("result_sha256"),
        }
    dossier, control = preflight(directory, expected_dossier_sha256)
    recovered = storage.unseal(directory / "recovery-result.json")
    require(recovered.get("status") == "RECOVERED", "RECOVERY_NOT_CONFIRMED")
    return {
        "status": "PASS",
        "session_id": dossier["session_id"],
        "recovery": "RECOVERED",
        "stop_at": control.stop_at.isoformat(),
        "finish_at": control.finish_at.isoformat(),
        "mutations": 0,
    }


def parser() -> argparse.ArgumentParser:
    value = argparse.ArgumentParser()
    value.add_argument("directory", type=Path)
    value.add_argument("expected_dossier_sha256")
    value.add_argument(
        "--execute-live",
        action="store_true",
        help="Use the existing hash-bound LIVE path; omitted means read-only preflight",
    )
    return value


def main(argv: Sequence[str] | None = None) -> int:
    args = parser().parse_args(argv)
    result = run(
        args.directory,
        args.expected_dossier_sha256,
        execute_live=args.execute_live,
    )
    print(json.dumps(result, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
