"""Verificação offline independente S29: fingerprints, SQLite, replay e estado pendente."""

import json
import os
import sqlite3
import subprocess
import sys
from pathlib import Path
from unittest.mock import patch

from aries.candidate_provisioning.local import file_digest
from aries.initial_model.control import BASELINE, canonical
from aries.initial_model.verification import verify_readiness


def main():
    root = Path.cwd()
    folder = root / "data/s29-readiness-v1"
    before = json.loads((folder / "history-before.json").read_bytes())
    assert before["baseline"] == BASELINE
    databases = 0
    for name, checksum in before["files"].items():
        p = root / name
        assert file_digest(p) == checksum, "HISTORICAL_FILE_CHANGED"
        with p.open("rb") as stream:
            header = stream.read(16)
        if header == b"SQLite format 3\0":
            with sqlite3.connect(p.as_uri() + "?mode=ro&immutable=1", uri=True) as db:
                assert db.execute("PRAGMA integrity_check").fetchall() == [("ok",)]
                assert not db.execute("PRAGMA foreign_key_check").fetchall()
            databases += 1
    assert all(os.readlink(root / p) == link for p, link in before["symlinks"].items())
    current = {
        str(p.relative_to(root))
        for p in (root / "data").rglob("*")
        if p.is_file()
        and not p.is_symlink()
        and not p.relative_to(root / "data").parts[0].startswith("s29-")
    }
    assert current == set(before["files"]), "HISTORICAL_INVENTORY_CHANGED"
    old_names = (
        subprocess.check_output(
            ["git", "ls-tree", "-r", "--name-only", BASELINE, "src", "config", "scripts"]
        )
        .decode()
        .splitlines()
    )
    old_names = [n for n in old_names if Path(n).suffix in (".py", ".json")]
    for name in old_names:
        assert (root / name).read_bytes() == subprocess.check_output(
            ["git", "show", BASELINE + ":" + name]
        ), "FROZEN_CODE_CHANGED"
    assert subprocess.check_output(["git", "rev-parse", "HEAD"]).decode().strip() == BASELINE
    assert not subprocess.check_output(["git", "diff", "--cached", "--name-only"])
    assert subprocess.check_output(["git", "ls-files", "data"]).decode().splitlines() == [
        "data/README.md"
    ]
    for p in folder.rglob("*"):
        assert not p.is_symlink()
        assert p.stat().st_mode & 0o777 == (0o700 if p.is_dir() else 0o600)
        assert subprocess.run(["git", "check-ignore", "-q", str(p)], check=False).returncode == 0
    for name in ("response.json", "generation-receipt.json", "binding.json"):
        assert not list(folder.rglob(name)), "REAL_EXECUTION_ARTIFACT_FORBIDDEN"
    # Independent process and reversed nested keys; never rewrites predecessor files.
    r = json.loads((folder / "readiness.json").read_bytes())

    def reverse(v):
        if isinstance(v, dict):
            return {k: reverse(x) for k, x in reversed(list(v.items()))}
        return [reverse(x) for x in v] if isinstance(v, list) else v

    code = "import json,sys;from aries.initial_model.control import canonical;sys.stdout.buffer.write(canonical(json.load(sys.stdin)))"
    replay = subprocess.run(
        [sys.executable, "-c", code],
        input=json.dumps(reverse(r)).encode(),
        capture_output=True,
        check=True,
    )
    assert replay.stdout == canonical(r) == (folder / "readiness.json").read_bytes()
    with (
        patch("aries.initial_model.executor.GptOssExecutor.infer", side_effect=AssertionError),
        patch("aries.initial_model.transport.run", side_effect=AssertionError),
        patch("socket.socket", side_effect=AssertionError),
    ):
        result = verify_readiness(folder, root / "data/s27-provisioned-v1/runtime/llama-b11429")
    print(
        json.dumps(
            {
                **result,
                "historical_files_unchanged": len(before["files"]),
                "historical_symlinks_unchanged": len(before["symlinks"]),
                "sqlite_integrity_ok": databases,
                "old_source_config_scripts_unchanged": len(old_names),
            }
        )
    )


if __name__ == "__main__":
    main()
