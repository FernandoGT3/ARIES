"""Explicit offline demonstration with real S48 embeddings and simulated generation."""

import argparse
import json
import os
import subprocess
import sys
from pathlib import Path
from typing import Any

from s39_p.storage import create, hashes, save
from s44_m.graph import execute as baseline
from s47.workflow import reference
from s48.demo import authored
from s48.embedding import Encoder
from s48.governance import verify_snapshot
from s48.graph import config
from s48.retrieval import build_index

from aries.classification import RuleBaselineClassifier
from aries.contracts import RawDocument
from aries.preprocessing.contracts import fingerprint

from .workflow import run

REOPEN = """
from contextlib import ExitStack
from unittest.mock import patch
from pathlib import Path
import sys,json
from s49.workflow import reopen
with ExitStack() as stack:
    for target in ('s48.graph.build','s48.embedding.Encoder.encode','s48.embedding.Encoder.__init__',
        's49.executor.LiveExecutor.invoke','s49.executor.SimulatedExecutor.invoke',
        'aries.preprocessing.Preprocessor.prepare','faiss.IndexFlatIP'):
        stack.enter_context(patch(target,side_effect=AssertionError('NO ANALYSIS')))
    value=reopen(Path(sys.argv[1]))
    print(json.dumps({'logical_sha256':value['logical_sha256'],'status':value['processing_status']}))
"""


def demonstrate(model: Path, output: Path) -> dict[str, Any]:
    create(output)
    encoder = Encoder(model)
    sample = authored(
        "Antibiotic resistance was not detected in Escherichia coli in Brazil.",
        "s49-authored-query",
    )
    sources = [
        authored(
            "Bacteria can survive medicines. This describes antimicrobial resistance.",
            "s49-authored-context",
        )
    ]
    index = build_index(sources, encoder)
    empty = build_index([], encoder)
    save(output / "inputs.json", {"snapshot": sample, "index": index})
    doc = verify_snapshot(sample)
    raw = RawDocument.from_mapping(sample["grant"]["admission"]["raw"])
    base = baseline(
        raw,
        reference(sample["grant"]["admission"]),
        RuleBaselineClassifier(),
        prepared=doc,
        provenance="RULE_BASELINE",
    )
    save(output / "baseline.json", {k: v for k, v in base.items() if k != "raw"})
    rows = []
    for name, selected, options in (
        ("no-rag", index, config(enabled=False)),
        ("semantic-rag", index, config()),
        ("empty-index", empty, config()),
        ("context-unavailable", index, config(failure="retrieval")),
        ("invalid-response", index, config(failure="invalid")),
        ("repeat", index, config()),
    ):
        target = output / name
        result = run(sample, selected, encoder, target, settings=options)
        before = hashes(target, ("plan.json", "index.json", "result.json", "receipt.json"))
        process = subprocess.run(
            [sys.executable, "-c", REOPEN, str(target.resolve())],
            check=True,
            capture_output=True,
            text=True,
            env=os.environ.copy(),
        )
        reopened = json.loads(process.stdout)
        if reopened["logical_sha256"] != result["logical_sha256"] or before != hashes(
            target, tuple(before)
        ):
            raise RuntimeError("REOPEN_CHANGED")
        rows.append(
            {
                "case": name,
                "status": result["processing_status"],
                "logical_sha256": result["logical_sha256"],
                "reopened_without_analysis": True,
            }
        )
    if rows[1]["logical_sha256"] != rows[-1]["logical_sha256"]:
        raise RuntimeError("NONDETERMINISTIC_SIMULATED_CONTROL")
    report = {
        "schema": "s49-offline-demonstration-v1",
        "mode": "SIMULATED",
        "embeddings": "REAL_LOCAL_ONNX",
        "snapshot_sha256": fingerprint(sample),
        "cases": rows,
        "live_calls": 0,
        "scientific_evaluation": "NOT_PERFORMED",
    }
    save(output / "report.json", report)
    return report


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("model", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    print(json.dumps(demonstrate(args.model, args.output), sort_keys=True))


if __name__ == "__main__":
    main()
