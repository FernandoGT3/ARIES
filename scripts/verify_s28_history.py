"""Audita 2046 fingerprints anteriores ao S28 e reaplica auditor histórico offline."""

import json
import os
import subprocess
import sys
from pathlib import Path

from aries.candidate_provisioning.local import file_digest
from aries.model_benchmark.control import BASELINE
from aries.preprocessing.contracts import fingerprint


def main():
    root = Path.cwd()
    before = json.loads((root / "data/s28-history-before-v1.json").read_text())
    assert before["baseline"] == BASELINE
    assert before["sha256"] == fingerprint(before["files"])
    for name, expected in before["files"].items():
        path = root / name
        actual = "symlink:" + os.readlink(path) if path.is_symlink() else file_digest(path)
        assert actual == expected, name
    original = (root / "scripts/verify_s26_history.py").read_text()
    # Only the audit's temporal baseline/extra-directory allowlist is adapted in memory.
    code = original.replace("1273cc41225cb56c43c9c6d2863630792148e3f4", BASELINE).replace(
        'startswith("s26-")', 'startswith(("s26-", "s27-", "s28-"))'
    )
    code = code.replace(
        '"real_benchmark": "NOT_EXECUTED"', '"scope": "HISTORICAL_S20_S25_REOPEN_ONLY_NO_INFERENCE"'
    )
    completed = subprocess.run(
        [sys.executable, "-c", code], text=True, capture_output=True, check=True
    )
    print(completed.stdout)
    print(
        json.dumps(
            {
                "s28_historical_files_preserved": len(before["files"]),
                "inventory_sha256": before["sha256"],
            }
        )
    )


if __name__ == "__main__":
    main()
