"""Import-safe S49 operational bootstrap; private plans remain outside Git.

The previous private wrapper executed at module import time. Python ``spawn``
imports the parent entrypoint before invoking its target, so that wrapper repeated
the whole preflight in the child. This module deliberately performs no work until
``main`` is called under the ``__main__`` guard.
"""

import argparse
import json
import sys
from pathlib import Path
from typing import Any, Sequence

from s41_p.contracts import require

from aries.contracts import ContractError

from .generative_tokens import LlamaCppTokenCounter
from .operational import execute, readiness
from .session import reopen
from .token_preflight import Preflight


def _exact_preflight(directory: Path, runtime: Path | None, model: Path | None) -> Preflight | None:
    if runtime is None and model is None:
        return None
    require(
        runtime is not None and model is not None,
        "P0_B2_EXACT_TOKENIZER_RUNTIME_PENDING",
    )
    assert runtime is not None and model is not None
    plan, _ = reopen(directory.resolve() / "graph-plan")
    specification = plan.get("token_preflight")
    if specification is None:
        return None
    return Preflight(specification, LlamaCppTokenCounter(runtime, model))


def run(
    directory: Path,
    expected_dossier_sha256: str,
    *,
    execute_live: bool,
    tokenizer_runtime: Path | None = None,
    model: Path | None = None,
) -> dict[str, Any]:
    """Compose existing S49 boundaries without embedding session-specific data."""
    directory = directory.resolve()
    exact = _exact_preflight(directory, tokenizer_runtime, model)
    if execute_live:
        arguments: dict[str, Any] = {"enable_live": True}
        if exact is not None:
            arguments["token_preflight"] = exact
        result = execute(directory, expected_dossier_sha256, **arguments)
        return {
            "status": result.get("status"),
            "calls": result.get("calls"),
            "shutdown": result.get("shutdown"),
            "result_sha256": result.get("result_sha256"),
        }
    dossier, _, _, _, window = readiness(
        directory,
        expected_dossier_sha256,
        token_preflight=exact,
    )
    return {
        "status": "READINESS_PASS",
        "session_id": dossier["session_id"],
        "prior_recovery_evidence": "VERIFIED",
        "stop_at": window.stop_at.isoformat(),
        "termination_at": window.termination_at.isoformat(),
        "finish_at": window.finish_at.isoformat(),
        "mutations": 0,
        "authorization_consumed": False,
    }


def parser() -> argparse.ArgumentParser:
    value = argparse.ArgumentParser()
    value.add_argument("directory", type=Path)
    value.add_argument("expected_dossier_sha256")
    value.add_argument(
        "--execute-live",
        action="store_true",
        help="Use the existing hash-bound LIVE path; omitted means pure offline readiness",
    )
    value.add_argument(
        "--tokenizer-runtime",
        type=Path,
        help="Pinned llama.cpp runtime directory used only for exact token counting",
    )
    value.add_argument(
        "--model",
        type=Path,
        help="Pinned full GGUF used only for exact token counting",
    )
    return value


def main(argv: Sequence[str] | None = None) -> int:
    args = parser().parse_args(argv)
    try:
        result = run(
            args.directory,
            args.expected_dossier_sha256,
            execute_live=args.execute_live,
            tokenizer_runtime=args.tokenizer_runtime,
            model=args.model,
        )
    except ContractError as error:
        result = {
            "status": "FAIL",
            "code": str(error),
            "mutations": 0,
            "authorization_consumed": False,
        }
        print(str(error), file=sys.stderr)
        print(json.dumps(result, sort_keys=True))
        return 2
    print(json.dumps(result, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
