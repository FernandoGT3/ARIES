"""Reabre S20–S29 e preservação S30, sem download, inferência ou regeneração."""

import json
import os
import sqlite3
import subprocess
import sys
from pathlib import Path

from aries.candidate_provisioning.local import file_digest
from aries.initial_model.control import digest, read

BASELINE = "5debb16a94ff03f1568007c95ae2d0c8ac76168e"


def main():
    root = Path.cwd()
    before = read(root / "data/s30-local-v1/history-before.json")
    assert before["baseline"] == BASELINE and before["files_sha256"] == digest(before["files"])
    databases = 0
    for name, checksum in before["files"].items():
        path = root / name
        assert file_digest(path) == checksum, "S30_HISTORICAL_CHANGE"
        with path.open("rb") as stream:
            header = stream.read(16)
        if header == b"SQLite format 3\0":
            with sqlite3.connect(path.as_uri() + "?mode=ro&immutable=1", uri=True) as db:
                assert db.execute("PRAGMA integrity_check").fetchall() == [("ok",)]
                assert db.execute("PRAGMA foreign_key_check").fetchall() == []
            databases += 1
    assert all(os.readlink(root / n) == v for n, v in before["symlinks"].items())
    assert subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip() == BASELINE
    assert not subprocess.check_output(["git", "diff", "--cached", "--name-only"])
    old = subprocess.check_output(
        ["git", "ls-tree", "-r", "--name-only", BASELINE, "src", "config", "scripts"], text=True
    ).splitlines()
    old = [name for name in old if Path(name).suffix in (".py", ".json")]
    for name in old:
        assert (root / name).read_bytes() == subprocess.check_output(
            ["git", "show", BASELINE + ":" + name]
        ), "S30_FROZEN_SOFTWARE_CHANGED"
    supplement = read(root / "data/s29-semantics-v2/complement.json")
    assert supplement["resource_schema"] == "resource-semantics-v2"
    code = (root / "scripts/reopen_s29_predecessors.py").read_text()
    code = code.replace(
        'BASELINE = "1f19270dad835ca606d35d5a0f0714f212277739"', f'BASELINE = "{BASELINE}"'
    )
    code = code.replace('"s28-", "s29-"', '"s28-", "s29-", "s30-"')
    code = code.replace(
        'str(root / "data") + "/.", str(t / "data")',
        '*[str(p) for p in (root / "data").iterdir() if not p.name.startswith("s30-")], str(t / "data")',
    )
    subprocess.run([sys.executable, "-c", code], check=True)
    code = (root / "scripts/verify_s29_readiness.py").read_text()
    code = code.replace('startswith("s29-")', 'startswith(("s29-", "s30-"))')
    code = code.replace("decode().strip() == BASELINE", f'decode().strip() == "{BASELINE}"')
    subprocess.run([sys.executable, "-c", code], check=True)
    assert subprocess.check_output(["git", "ls-files", "data"], text=True).splitlines() == [
        "data/README.md"
    ]
    for folder in (root / "data").glob("s30-*"):
        for path in [folder, *folder.rglob("*")]:
            assert not path.is_symlink()
            assert path.stat().st_mode & 0o777 == (0o700 if path.is_dir() else 0o600)
            assert (
                subprocess.run(["git", "check-ignore", "-q", str(path)], check=False).returncode
                == 0
            )
    print(
        json.dumps(
            {
                "historical_files_unchanged": len(before["files"]),
                "symlinks_unchanged": len(before["symlinks"]),
                "sqlite_integrity_ok": databases,
                "source_config_scripts_unchanged": len(old),
                "resource_semantics_v2_preserved": True,
                "commit_push_ci": False,
            }
        )
    )


if __name__ == "__main__":
    main()
