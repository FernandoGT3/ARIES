"""Smokes sintéticos de cgroup OOM/timeout/cancelamento, sem pesos ou corpus."""

import resource
import subprocess
import time
from pathlib import Path
from uuid import uuid4

from aries.initial_model.control import write


def ctl(*args):
    r = subprocess.run(["systemctl", "--user", *args], text=True, capture_output=True, timeout=15)
    return r.stdout.strip()


if __name__ == "__main__":
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    results = []
    for kind, code in [
        ("OOM", "x=bytearray(256*1024*1024)"),
        ("TIMEOUT", "import time;time.sleep(20)"),
        ("CANCEL", "import time;time.sleep(20)"),
    ]:
        unit = "aries-s30-control-" + uuid4().hex + ".scope"
        cmd = [
            "systemd-run",
            "--user",
            "--quiet",
            "--scope",
            "--unit=" + unit,
            "--property=MemoryMax=64M",
            "--property=MemorySwapMax=0",
            "--property=RuntimeMaxSec=2",
            "/usr/bin/python3",
            "-I",
            "-c",
            code,
        ]
        start = time.monotonic()
        p = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        if kind == "CANCEL":
            time.sleep(0.5)
            ctl("kill", "--signal=KILL", "--kill-whom=all", unit)
        p.communicate(timeout=15)
        result = ctl("show", "--property=Result", "--value", unit)
        active = ctl("show", "--property=ActiveState", "--value", unit)
        results.append(
            {
                "case": kind,
                "exit_code": p.returncode,
                "result": result,
                "state": active,
                "wall_seconds": time.monotonic() - start,
            }
        )
        if kind == "CANCEL":
            assert p.returncode == -9 and active == "inactive"
        ctl("stop", unit)
        ctl("reset-failed", unit)
        assert p.returncode != 0
        assert result == {"OOM": "oom-kill", "TIMEOUT": "timeout", "CANCEL": "success"}[kind], (
            results[-1]
        )
    write(
        Path("data/s30-local-v1/process-controls-v2.json"),
        {
            "schema_version": "s30-process-controls-v2",
            "results": results,
            "model_executed": False,
            "network_access": False,
        },
    )
    print(results)
