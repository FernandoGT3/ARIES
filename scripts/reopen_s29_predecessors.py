"""Audita 2046 fingerprints anteriores ao S28 e reaplica auditor histórico offline."""

import json
import os
import shutil
import subprocess
import sys
from hashlib import file_digest as stream_digest
from pathlib import Path
from tempfile import TemporaryDirectory

from aries.candidate_provisioning.local import file_digest
from aries.preprocessing.contracts import fingerprint

BASELINE = "1f19270dad835ca606d35d5a0f0714f212277739"


def reopen_early():
    root = Path.cwd()
    before = json.loads((root / "data/s28-history-before-v1.json").read_text())
    assert before["baseline"] == "68485602343ed2f275d23966f6d4590b680c75fd"
    assert before["sha256"] == fingerprint(before["files"])
    for name, expected in before["files"].items():
        path = root / name
        actual = "symlink:" + os.readlink(path) if path.is_symlink() else file_digest(path)
        assert actual == expected, name
    original = (root / "scripts/verify_s26_history.py").read_text()
    # Only the audit's temporal baseline/extra-directory allowlist is adapted in memory.
    code = original.replace("1273cc41225cb56c43c9c6d2863630792148e3f4", BASELINE).replace(
        'startswith("s26-")', 'startswith(("s26-", "s27-", "s28-", "s29-"))'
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


def reopen_later():
    root = Path.cwd()
    b = json.loads((root / "data/s28-execution-binding-v1/binding.json").read_text())
    sw = b["software"]
    with TemporaryDirectory(prefix="aries-s29-reopen-s28-") as d:
        t = Path(d)
        subprocess.run(
            ["git", "clone", "--shared", "--no-checkout", str(root), d],
            check=True,
            capture_output=True,
        )
        subprocess.run(
            ["git", "checkout", "--detach", sw["commit"]], cwd=t, check=True, capture_output=True
        )
        for n, h in {**sw["files"], **sw["scripts"]}.items():
            with (root / n).open("rb") as f:
                assert stream_digest(f, "sha256").hexdigest() == h
            out = t / n
            out.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(root / n, out)
        for n in [
            "docs/classification-task-v1.md",
            "docs/classification-annotation-protocol-v1.md",
        ]:
            shutil.copyfile(root / n, t / n)
        subprocess.run(
            ["cp", "-a", "--reflink=auto", str(root / "data") + "/.", str(t / "data")], check=True
        )
        r = subprocess.run(
            [
                sys.executable,
                "scripts/run_s28_benchmark.py",
                "verify",
                "--confirm-local-synthetic-only",
            ],
            cwd=t,
            env={"PATH": os.defpath, "PYTHONPATH": str(t / "src"), "PYTHONDONTWRITEBYTECODE": "1"},
            capture_output=True,
            text=True,
        )
        print(r.stdout, r.stderr, flush=True)
        assert r.returncode == 0
    software = json.loads((root / "data/s26-procedure-v1/software.json").read_text())
    with TemporaryDirectory(prefix="aries-s29-reopen-s26-") as d:
        t = Path(d)
        for n, h in software["files"].items():
            with (root / n).open("rb") as f:
                assert stream_digest(f, "sha256").hexdigest() == h
            out = t / n
            out.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(root / n, out)
        for n in [
            "docs/classification-task-v1.md",
            "docs/classification-annotation-protocol-v1.md",
        ]:
            out = t / n
            out.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(root / n, out)
        code = (
            'import json;from pathlib import Path;from aries.machine_executor.workflow import inspect_plan;print(json.dumps([inspect_plan(Path(p),"cb7ea360b29590ffd71e35fdc524f9d56b44f58818afafdab5a25bb316a36fb2") for p in '
            + repr(
                [str(root / "data/s26-procedure-v1"), str(root / "data/s26-procedure-replay-v1")]
            )
            + "]))"
        )
        r = subprocess.run(
            [sys.executable, "-c", code],
            cwd=t,
            env={"PATH": os.defpath, "PYTHONPATH": str(t / "src"), "PYTHONDONTWRITEBYTECODE": "1"},
            capture_output=True,
            text=True,
        )
        print(r.stdout, r.stderr, flush=True)
        assert r.returncode == 0


if __name__ == "__main__":
    reopen_early()
    subprocess.run([sys.executable, "scripts/reopen_s28_predecessor.py"], check=True)
    reopen_later()
