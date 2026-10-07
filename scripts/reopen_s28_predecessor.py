"""S28: reabre S27 em cópia temporária do software exato, sem regeneração."""

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

from aries.candidate_provisioning.local import file_digest


def reopen_s27():
    root = Path.cwd()
    p = json.loads((root / "data/s27-candidate-plan-v1/plan.json").read_text())
    sw = json.loads((root / "data/s27-candidate-plan-v1/software.json").read_text())
    assert all((file_digest(root / n) == h for n, h in sw["files"].items()))
    with TemporaryDirectory(prefix="aries-s28-reopen-s27-") as folder:
        t = Path(folder)
        subprocess.run(
            ["git", "clone", "--shared", "--no-checkout", str(root), str(t)],
            check=True,
            capture_output=True,
        )
        subprocess.run(
            ["git", "checkout", "--detach", sw["commit"]], cwd=t, check=True, capture_output=True
        )
        for n in sw["files"]:
            out = t / n
            out.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(root / n, out)
        for n in [
            "docs/classification-task-v1.md",
            "docs/classification-annotation-protocol-v1.md",
        ]:
            shutil.copyfile(root / n, t / n)
        names = list(p["evidence"]["files"]) + ["data/s27-freeze-anchor-v1.json"]
        for d in ["data/s27-candidate-plan-v1", "data/s27-candidate-plan-replay-v1"]:
            names += [str(x.relative_to(root)) for x in (root / d).iterdir() if x.is_file()]
        for n in names:
            out = t / n
            out.parent.mkdir(parents=True, exist_ok=True)
            for par in out.parents:
                if par == t:
                    break
                par.chmod(448)
            subprocess.run(
                ["cp", "--reflink=auto", "--preserve=mode", str(root / n), str(out)], check=True
            )
        runtime = p["evidence"]["runtime_directory"]
        shutil.copytree(root / runtime, t / runtime, symlinks=True)
        for par in (t / runtime).parents:
            if par == t:
                break
            par.chmod(448)
        code = 'import json,socket\nfrom pathlib import Path\nfrom aries.annotation.response_io import read_private\nimport aries.candidate_provisioning.plan as builder\nimport aries.candidate_provisioning.method as method\nimport aries.machine_executor.selection as legacy\nfrom aries.candidate_provisioning.verification import inspect_concrete_plan\ndef denied(*a,**kw):raise RuntimeError("FORBIDDEN")\nsocket.socket.connect=socket.create_connection=socket.getaddrinfo=denied\nbuilder.create_concrete_plan=method.select_method=method.accepts=legacy.create_plan=denied\nanchor=read_private(Path("data/s27-freeze-anchor-v1.json"))["plan_sha256"]\nprint(json.dumps([inspect_concrete_plan(Path(d),anchor) for d in ["data/s27-candidate-plan-v1","data/s27-candidate-plan-replay-v1"]]))\n'
        r = subprocess.run(
            [sys.executable, "-c", code],
            cwd=t,
            env={"PATH": os.defpath, "PYTHONPATH": str(t / "src"), "PYTHONDONTWRITEBYTECODE": "1"},
            capture_output=True,
            text=True,
        )
        print(r.stdout)
        print(r.stderr)
        assert r.returncode == 0
    print("S27_REOPENED_WITH_ORIGINAL_VERIFIERS_NO_REGENERATION")


if __name__ == "__main__":
    reopen_s27()
