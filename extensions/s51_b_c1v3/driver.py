"""Versioned C1-v3 entrypoint: dry readiness by default; LIVE only with `--execute-live`.

    python -m s51_b_c1v3.driver <campaign-dir> <campaign-sha256> \
        --tokenizer-runtime <dir> --model <gguf> [--execute-live]

Import safe: spawned S49 workers re-import this module, so nothing runs at import.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Sequence

from s39_p import storage
from s49.generative_tokens import LlamaCppTokenCounter
from s49.token_preflight import Preflight
from s51_b_c1_operational.driver import failure_code

from .campaign import campaign_readiness, run_campaign


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("directory", type=Path, help="campaign directory")
    parser.add_argument("campaign_sha256")
    parser.add_argument("--tokenizer-runtime", type=Path, required=True)
    parser.add_argument("--model", type=Path, required=True)
    parser.add_argument("--execute-live", action="store_true")
    args = parser.parse_args(argv)
    try:
        # Only located here; every gate verifies it against the plans and the decision.
        first = storage.unseal(args.directory / "campaign.json")["slots"][0]["dossier_directory"]
        plan = storage.unseal(Path(first) / "plan.json")
        exact = Preflight(
            plan["token_preflight"], LlamaCppTokenCounter(args.tokenizer_runtime, args.model)
        )
        result = (
            run_campaign(args.directory, args.campaign_sha256, exact)
            if args.execute_live
            else campaign_readiness(args.directory, args.campaign_sha256, exact)
        )
    except Exception as error:
        print(json.dumps({"status": "FAIL", "code": failure_code(error, "C1V3_GATE_FAILED")}))
        return 2
    print(json.dumps(result, sort_keys=True))
    return (
        0 if result["status"] in {"C1V3_CAMPAIGN_READINESS_PASS", "C1V3_CAMPAIGN_COMPLETED"} else 2
    )


if __name__ == "__main__":
    raise SystemExit(main())
