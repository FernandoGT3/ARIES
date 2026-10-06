"""Reabertura histórica S20–S26 e preservação S27, offline, sem builders/modelos.

PYTHONPATH=src .venv/bin/python scripts/verify_s27_history.py data/s27-final-audit-v1.json
Adapta apenas HEAD e exclusão dos novos caminhos na invocação do auditor S26.
O arquivo histórico original permanece intacto.
"""

import json
import os
import subprocess
import sys
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory

from aries.annotation.response_io import read_private
from aries.annotation.workflow import write_artifact
from aries.candidate_provisioning.verification import inspect_concrete_plan
from aries.preprocessing.contracts import fingerprint

ROOT = Path.cwd()
output = Path(sys.argv[1])
legacy = (ROOT / "scripts/verify_s26_history.py").read_text()
legacy = legacy.replace(
    "1273cc41225cb56c43c9c6d2863630792148e3f4", "643ce6ac0f44b52b0e14990b694a6c23f762520e"
)
legacy = legacy.replace('startswith("s26-")', 'startswith(("s26-", "s27-"))')
sys.argv = ["historical-readonly"]
scope = {"__name__": "__main__"}
exec(compile(legacy, "historical-readonly", "exec"), scope)

before = read_private(Path("data/s27-history-before-v1.json"))
assert fingerprint(before["files"]) == before["sha256"]
for name, digest in before["files"].items():
    assert sha256(Path(name).read_bytes()).hexdigest() == digest, "HISTORICAL_FILE_CHANGED"
software = read_private(Path("data/s26-procedure-v1/software.json"))
for name, digest in software["files"].items():
    assert sha256(Path(name).read_bytes()).hexdigest() == digest, "PREDECESSOR_CODE_CHANGED"
anchor = "cb7ea360b29590ffd71e35fdc524f9d56b44f58818afafdab5a25bb316a36fb2"
with TemporaryDirectory(prefix="aries-s27-historical-snapshot-") as directory:
    root = Path(directory)
    for name in [
        *software["files"],
        "docs/classification-task-v1.md",
        "docs/classification-annotation-protocol-v1.md",
    ]:
        target = root / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes((ROOT / name).read_bytes())
    code = "import sys,json;from pathlib import Path;from aries.machine_executor.workflow import inspect_plan;print(json.dumps([inspect_plan(Path(p),sys.argv[1]) for p in sys.argv[2:]]))"
    result = subprocess.run(
        [
            sys.executable,
            "-c",
            code,
            anchor,
            str(ROOT / "data/s26-procedure-v1"),
            str(ROOT / "data/s26-procedure-replay-v1"),
        ],
        cwd=root,
        env={"PATH": os.defpath, "PYTHONPATH": str(root / "src"), "PYTHONDONTWRITEBYTECODE": "1"},
        capture_output=True,
        text=True,
        check=True,
    )
    s26 = json.loads(result.stdout)
assert all(r["status"] == "PLAN_VERIFIED" and r["candidate_count"] == 0 for r in s26)

s27_anchor = read_private(Path("data/s27-freeze-anchor-v1.json"))["plan_sha256"]
plans = [
    inspect_concrete_plan(Path(p), s27_anchor)
    for p in ["data/s27-candidate-plan-v1", "data/s27-candidate-plan-replay-v1"]
]
assert read_private(Path("data/s27-candidate-plan-v1/plan.json")) == read_private(
    Path("data/s27-candidate-plan-replay-v1/plan.json")
)
for path in Path("data").glob("s27-*"):
    assert subprocess.run(["git", "check-ignore", "-q", str(path)], check=False).returncode == 0
    for item in [path] if path.is_file() else [path, *path.rglob("*")]:
        if item.is_symlink():
            assert item.resolve().is_relative_to(
                (ROOT / "data/s27-provisioned-v1/runtime").resolve()
            )
        elif item.is_dir():
            assert item.stat().st_mode & 0o777 == 0o700
        else:
            assert item.stat().st_mode & 0o777 == (0o700 if os.access(item, os.X_OK) else 0o600)
assert not list(Path("data").glob("s27-*/runs.json"))
assert not list(Path("data").glob("s27-*/response.json"))
report = {
    **scope["report"],
    "status": "S27_FINAL_AUDIT_VERIFIED",
    "historical_files_unchanged": len(before["files"]),
    "s26_source_config_unchanged": len(software["files"]),
    "s26_plans_reopened": len(s26),
    "s27_plans_reopened": len(plans),
    "s27_plan_sha256": s27_anchor,
    "s27_candidate_count": 2,
    "logical_replay_identical": True,
    "serialized_plan_bytes_equal": Path("data/s27-candidate-plan-v1/plan.json").read_bytes()
    == Path("data/s27-candidate-plan-replay-v1/plan.json").read_bytes(),
    "s27_commit_push_ci": False,
}
write_artifact(output, report)
print(json.dumps(report))
