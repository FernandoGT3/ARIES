"""Generate only authored fixtures and demonstrate S47 in a new private directory."""

import argparse
import json
import os
import subprocess
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

from s39_p.storage import create, hashes, save

from aries.annotation.rights import RightsRecord
from aries.contracts import RawDocument
from aries.preprocessing.contracts import fingerprint, raw_fingerprint

from .workflow import admission, run

TEXTS = (
    "Surveillance detected antimicrobial resistance in E. coli in Brazil. Colistin was discussed.",
    "A fictional sports competition ended with a celebration.",
    "Possible antimicrobial resistance was reported. No outbreak was confirmed in animals.",
)

REOPEN = """
from contextlib import ExitStack
from pathlib import Path
from unittest.mock import patch
import json, sys
from s47.workflow import reopen
targets = ["s47.workflow.execute", "s47.workflow.normalize",
"aries.preprocessing.Preprocessor.prepare", "aries.classification.RuleBaselineClassifier.classify",
"aries.extraction.rules.RuleExtractor.extract", "aries.summarization.baseline.ExtractiveBaseline.summarize",
"aries.prioritization.baseline.ConservativePrioritizer.assess", "s42_m.retrieval.Retriever.retrieve"]
with ExitStack() as stack:
    for target in targets:
        stack.enter_context(patch(target, side_effect=AssertionError("NO_REPROCESSING")))
    print(json.dumps(reopen(Path(sys.argv[1])), sort_keys=True))
"""


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    args = parser.parse_args()
    directory = create(args.directory)
    now = datetime.now(timezone.utc)
    report = []
    root = Path(__file__).resolve().parents[2]
    environment = {
        **os.environ,
        "PYTHONPATH": os.pathsep.join(str(root / p) for p in ("src", "extensions", "experimental")),
    }
    for index, text in enumerate(TEXTS, 1):
        raw = RawDocument(
            document_id=f"s47-authored-{index}",
            document_version="1",
            source_id="s47-authored",
            source_name="Authored engineering demonstration",
            original_url=f"https://example.invalid/s47/{index}",
            collected_at=now,
            original_text=text,
            language="en",
        )
        rights = RightsRecord(
            artifact_sha256=raw_fingerprint(raw),
            may_display_internal=True,
            may_store_internal=True,
            may_redistribute=False,
            license_id=None,
            terms_reference="S47 task: authored offline fixtures permitted",
            rights_evidence="New artificial text created by the S47 demo; no third-party document",
            rights_checked_at=now,
            rights_notes="No scientific reference labels; local processing only",
        )
        value = admission(
            raw,
            rights,
            authorization="S47 requested authored offline demonstration",
            valid_until=now + timedelta(days=30),
        )
        save(directory / f"admission-{index}.json", value)
        output = directory / f"run-{index}"
        result = run(value, output)
        before = hashes(output, ("plan.json", "result.json", "receipt.json"))
        process = subprocess.run(
            [sys.executable, "-c", REOPEN, str(output)],
            check=True,
            capture_output=True,
            text=True,
            env=environment,
            timeout=60,
        )
        reopened = json.loads(process.stdout)
        after = hashes(output, ("plan.json", "result.json", "receipt.json"))
        if before != after or fingerprint(result) != fingerprint(reopened):
            raise RuntimeError("READ_ONLY_REOPEN_MISMATCH")
        report.append(
            {
                "input_sha256": raw_fingerprint(raw),
                "result_sha256": fingerprint(result),
                "files": after,
                "processing_status": result["processing_status"],
                "priority_state": result["priority"]["state"],
                "second_process": "VERIFIED",
                "unchanged": True,
            }
        )
    save(
        directory / "demonstration.json",
        {"schema": "s47-demonstration-v1", "inputs": "AUTHORED_ONLY", "runs": report},
    )
    print(
        json.dumps(
            {
                "count": len(report),
                "report_sha256": hashes(directory, ("demonstration.json",))["demonstration.json"],
                "second_process": "VERIFIED",
                "unchanged": True,
            }
        )
    )


if __name__ == "__main__":
    main()
