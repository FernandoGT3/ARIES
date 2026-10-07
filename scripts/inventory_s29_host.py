"""Inventário Linux privado por allowlist; não coleta hostname, usuário ou serial.

PYTHONPATH=src .venv/bin/python scripts/inventory_s29_host.py data/s29-host-v1.json
Saída exclusiva 0600. Não instala nada e não executa modelo.
"""

import json
import os
import platform
import shutil
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

from aries.initial_model.control import write as write_artifact


def command(args):
    try:
        r = subprocess.run(args, capture_output=True, text=True, timeout=15, check=False)
        return {"exit_code": r.returncode, "stdout": r.stdout.strip(), "stderr": r.stderr.strip()}
    except (FileNotFoundError, subprocess.TimeoutExpired):
        return {"status": "UNKNOWN"}


if __name__ == "__main__":
    if platform.system() != "Linux":
        raise SystemExit("S29 inventory supports Linux only; do not infer another host")
    release = platform.freedesktop_os_release()
    memory = {}
    for line in Path("/proc/meminfo").read_text().splitlines():
        name, value = line.split(":", 1)
        if name in {"MemTotal", "MemAvailable", "SwapTotal", "SwapFree"}:
            memory[name] = int(value.split()[0]) * 1024
    cpu = {}
    for line in Path("/proc/cpuinfo").read_text().splitlines():
        if ":" in line:
            k, v = map(str.strip, line.split(":", 1))
            if k in {"model name", "cpu cores", "siblings"}:
                cpu[k] = v
    gpu = []
    for device in sorted(Path("/sys/bus/pci/devices").glob("*")):
        cls = (device / "class").read_text().strip()
        if cls.startswith("0x03"):
            driver = device / "driver"
            gpu.append(
                {
                    "class": cls,
                    "vendor": (device / "vendor").read_text().strip(),
                    "device": (device / "device").read_text().strip(),
                    "driver": driver.resolve().name if driver.exists() else "UNKNOWN",
                    "vram_bytes": None,
                    "vram_status": "UNKNOWN",
                }
            )
    limits = {}
    for name in ["memory.max", "memory.high", "cpu.max", "cpuset.cpus.effective"]:
        file = Path("/sys/fs/cgroup") / name
        limits[name] = file.read_text().strip() if file.exists() else "UNKNOWN"
    tools = {}
    for name in [
        "gcc",
        "g++",
        "make",
        "cmake",
        "ninja",
        "unshare",
        "bwrap",
        "ollama",
        "llama-cli",
        "llama-server",
        "nvidia-smi",
        "rocminfo",
        "vulkaninfo",
    ]:
        tools[name] = {"available": shutil.which(name) is not None}
        if name in {"gcc", "g++", "make", "unshare", "bwrap"} and shutil.which(name):
            result = command([name, "--version"])
            tools[name]["version"] = result.get("stdout", "UNKNOWN").splitlines()[0]
    value = {
        "schema_version": "s29-host-inventory-v1",
        "observed_at": datetime.now(timezone.utc).isoformat(),
        "host_id": "S29-LOCAL-HOST",
        "os": {k: release.get(k) for k in ["ID", "VERSION_ID", "PRETTY_NAME"]},
        "kernel": platform.release(),
        "architecture": platform.machine(),
        "cpu": cpu,
        "logical_cpus": os.cpu_count(),
        "affinity_cpus": len(os.sched_getaffinity(0)),
        "memory_bytes": memory,
        "cgroup_limits": limits,
        "gpus": gpu,
        "gpu_detection_scope": "PCI display-class enumeration; not proof of API usability",
        "acceleration_api_status": "UNKNOWN_NOT_PROBED",
        "python": platform.python_version(),
        "disk_bytes": shutil.disk_usage(Path.cwd())._asdict(),
        "filesystem": command(["findmnt", "-n", "-o", "FSTYPE", "-T", "."]),
        "tools": tools,
    }
    current = Path("/sys/fs/cgroup/memory.current")
    maximum = limits["memory.max"]
    value["cgroup_available_bytes"] = (
        max(0, int(maximum) - int(current.read_text()))
        if maximum.isdecimal() and current.exists()
        else None
    )
    write_artifact(Path(sys.argv[1]), value)
    print(json.dumps(value, indent=2))
