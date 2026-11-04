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

from .generative_tokens import LlamaCppTokenCounter
from .operational import execute, preflight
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
    if exact is None:
        dossier, control = preflight(directory, expected_dossier_sha256)
    else:
        dossier, control = preflight(directory, expected_dossier_sha256, token_preflight=exact)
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
    result = run(
        args.directory,
        args.expected_dossier_sha256,
        execute_live=args.execute_live,
        tokenizer_runtime=args.tokenizer_runtime,
        model=args.model,
    )
    print(json.dumps(result, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
