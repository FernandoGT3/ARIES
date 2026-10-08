"""Tentativa artificial real e protegida; nunca processa documentos do estudo."""

import argparse
from pathlib import Path

from aries.local_readiness.workflow import probe

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--profile", required=True, choices=["exploratory-2k", "exploratory-8k", "operational-32k"]
    )
    parser.add_argument("--attempt", required=True, type=int)
    parser.add_argument("--confirm-artificial-only", action="store_true", required=True)
    args = parser.parse_args()
    if not 1 <= args.attempt <= 9:
        parser.error("attempt must be 1..9")
    report = probe(
        Path(f"data/s30-local-v1/{args.profile}-{args.attempt}"),
        Path("data/s30-weights-v1/gpt-oss-20b-MXFP4.gguf"),
        Path("data/s27-provisioned-v1/runtime/llama-b11429"),
        args.profile,
        confirm=args.confirm_artificial_only,
    )
    print(
        {
            k: report[k]
            for k in (
                "status",
                "error",
                "wall_seconds",
                "context_observed",
                "generation_steps_observed",
                "resource_semantics",
            )
        }
    )
