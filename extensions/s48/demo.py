"""Explicit real local embeddings on authored text; no generative model or network."""

import argparse
import json
import os
import resource
import subprocess
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path
from time import perf_counter
from typing import Any

from s39_p.storage import create, hashes, save
from s44_m.graph import execute as baseline_execute
from s44_m.graph import validate as baseline_validate
from s47.workflow import admission, reference

from aries.annotation.rights import RightsRecord
from aries.classification import RuleBaselineClassifier
from aries.contracts import RawDocument
from aries.preprocessing.contracts import fingerprint, raw_fingerprint

from .embedding import Encoder
from .governance import grant, snapshot, verify_snapshot
from .graph import config
from .retrieval import build_index
from .workflow import run

CONTEXTS = (
    "Bacteria can survive medicines designed to kill them. This describes antimicrobial resistance.",
    "Shared monitoring of people, livestock and waterways connects human, animal and environmental health.",
    "Possible findings are uncertain. A statement that resistance was not detected does not confirm an outbreak.",
)
QUERIES = (
    "Antimicrobial resistance means that germs withstand drugs intended to eliminate them.",
    "Antimicrobial resistance surveillance links patients, farm animals and rivers.",
    "Antibiotic resistance was not detected in Escherichia coli in Brazil.",
)


def authored(text: str, name: str) -> dict[str, Any]:
    now = datetime.now(timezone.utc)
    raw = RawDocument(
        document_id=name,
        document_version="1",
        source_id="s48-author",
        source_name="S48 authored engineering fixture",
        original_url=f"https://example.invalid/{name}",
        collected_at=now,
        original_text=text,
        language="en",
    )
    rights = RightsRecord(
        artifact_sha256=raw_fingerprint(raw),
        may_store_internal=True,
        may_display_internal=True,
        may_redistribute=False,
        license_id=None,
        terms_reference="S48 task: authored offline embedding/context demonstration",
        rights_evidence="New authored engineering fixture; no third-party corpus",
        rights_checked_at=now,
        rights_notes="No scientific labels or live authorization",
    )
    admitted = admission(
        raw,
        rights,
        authorization="Author-created offline fixture",
        valid_until=now + timedelta(days=30),
    )
    return snapshot(grant(admitted, "S48 requested local embeddings, context and private display"))


REOPEN = """
from contextlib import ExitStack
from pathlib import Path
from unittest.mock import patch
import json,sys
from s48.workflow import reopen
with ExitStack() as s:
 for name in ["s48.workflow.execute", "s48.graph.build", "s48.embedding.Encoder.__init__",
              "s48.embedding.Encoder.encode", "s48.retrieval.SemanticRetriever.retrieve",
              "s48.graph.InstrumentedConsumer.invoke", "aries.preprocessing.Preprocessor.prepare",
              "faiss.IndexFlatIP"]:
  s.enter_context(patch(name, side_effect=AssertionError("REPROCESSING_FORBIDDEN")))
 print(json.dumps(reopen(Path(sys.argv[1])), sort_keys=True))
"""


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    parser.add_argument("--model-directory", required=True, type=Path)
    args = parser.parse_args()
    started = perf_counter()
    encoder = Encoder(args.model_directory)
    model_load_seconds = perf_counter() - started
    output = create(args.directory)
    sources = [authored(t, f"s48-context-{i}") for i, t in enumerate(CONTEXTS)]
    index_started = perf_counter()
    index = build_index(sources, encoder)
    index_build_seconds = perf_counter() - index_started
    save(output / "index.json", index)
    records = []
    root = Path(__file__).resolve().parents[2]
    environment = {
        **os.environ,
        "PYTHONPATH": os.pathsep.join(str(root / p) for p in ("src", "extensions", "experimental")),
    }
    for i, text in enumerate(QUERIES):
        sample = authored(text, f"s48-query-{i}")
        doc = verify_snapshot(sample)
        admitted = sample["grant"]["admission"]
        from .governance import validate

        raw = validate(sample["grant"])
        baseline = baseline_execute(
            raw,
            reference(admitted),
            RuleBaselineClassifier(),
            prepared=doc,
            provenance="RULE_BASELINE",
        )
        baseline_validate(baseline, raw, reference(admitted))
        baseline_stored = {k: v for k, v in baseline.items() if k != "raw"}
        save(output / f"baseline-{i}.json", baseline_stored)
        hashes_by_condition = {}
        for name, settings in (
            ("context", config()),
            ("empty", config(enabled=False)),
            ("unavailable", config(failure="retrieval")),
            ("repeat", config()),
        ):
            directory = output / f"{name}-{i}"
            result = run(sample, index, encoder, directory, settings=settings)
            before = hashes(directory, ("plan.json", "index.json", "result.json", "receipt.json"))
            proc = subprocess.run(
                [sys.executable, "-c", REOPEN, str(directory)],
                check=True,
                capture_output=True,
                text=True,
                env=environment,
                timeout=60,
            )
            if json.loads(proc.stdout) != result or before != hashes(directory, tuple(before)):
                raise RuntimeError("INDEPENDENT_REOPEN_FAILED")
            hashes_by_condition[name] = result["logical_sha256"]
            state = result["state"]
            records.append(
                {
                    "input_sha256": fingerprint(sample),
                    "condition": name,
                    "processing_status": result["processing_status"],
                    "route": state["row"]["route"],
                    "logical_sha256": result["logical_sha256"],
                    "files": before,
                    "second_process": "VERIFIED",
                    "unchanged": True,
                    "agent_access": {
                        n: step["attempt"]["access"]["characters_processed"]
                        if step["attempt"] and step["attempt"]["access"]
                        else 0
                        for n, step in state["row"]["experimental"].items()
                    },
                    "baseline_consumed": baseline["row"]["classification_execution"][
                        "retrieval_consumed"
                    ],
                }
            )
        if hashes_by_condition["context"] != hashes_by_condition["repeat"]:
            raise RuntimeError("REPEAT_LOGICAL_MISMATCH")
    save(
        output / "demonstration.json",
        {
            "schema": "s48-demo-v1",
            "model": encoder.identity,
            "records": records,
            "observed_resources": {
                "model_load_seconds": model_load_seconds,
                "index_build_seconds": index_build_seconds,
                "total_seconds": perf_counter() - started,
                "peak_self_rss_kib_linux": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
            },
            "scientific_evaluation": "NOT_PERFORMED",
        },
    )
    print(
        json.dumps(
            {
                "runs": len(records),
                "report_sha256": hashes(output, ("demonstration.json",))["demonstration.json"],
                "repeat": "VERIFIED",
            }
        )
    )


if __name__ == "__main__":
    main()
