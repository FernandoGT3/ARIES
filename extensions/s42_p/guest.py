"""Fixed read-only guest probe, sent over existing IAP/SSH; no user text or secrets."""

import hashlib
import json
import os
import subprocess
import sys
from pathlib import Path
from typing import Any

MODEL = Path("/opt/aries/models/gpt-oss-20b-MXFP4.gguf")
BINARY = Path("/opt/aries/llama.cpp/build/bin/llama-server")


def read_command(args: list[str]) -> str:
    return subprocess.check_output(args, stderr=subprocess.DEVNULL, timeout=10).decode().strip()


def checksum(path: Path) -> str:
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def collect(full: bool) -> dict[str, Any]:
    properties = read_command(
        [
            "systemctl",
            "show",
            "aries-llm",
            "-p",
            "MainPID",
            "-p",
            "ActiveState",
            "-p",
            "User",
            "-p",
            "Group",
            "-p",
            "NoNewPrivileges",
            "-p",
            "PrivateTmp",
            "-p",
            "ProtectHome",
            "-p",
            "ProtectSystem",
            "-p",
            "StandardOutput",
            "-p",
            "StandardError",
            "-p",
            "Restart",
        ]
    )
    service = dict(line.split("=", 1) for line in properties.splitlines())
    pid = int(service["MainPID"])
    if pid <= 0:
        raise ValueError("SERVICE_NOT_RUNNING")
    args = Path(f"/proc/{pid}/cmdline").read_bytes().decode().strip("\0").split("\0")
    expected = {
        "--host": "127.0.0.1",
        "--port": "8080",
        "--ctx-size": "32768",
        "--threads": "8",
        "--threads-batch": "8",
        "--n-gpu-layers": "0",
        "--parallel": "1",
        "--alias": "gpt-oss-20b",
        "--model": str(MODEL),
        "--api-key-file": "/etc/aries-llm/api-key",
    }
    flags_ok = (
        all(args.count(k) == 1 and args[args.index(k) + 1] == v for k, v in expected.items())
        and "--jinja" in args
    )
    allowed = {
        "ActiveState": "active",
        "User": "aries",
        "Group": "aries",
        "NoNewPrivileges": "yes",
        "PrivateTmp": "yes",
        "ProtectHome": "yes",
        "ProtectSystem": "strict",
        "StandardOutput": "null",
        "StandardError": "null",
        "Restart": "no",
    }
    listeners = read_command(["ss", "-H", "-lntp", "sport = :8080"])
    lines = listeners.splitlines()
    socket_ok = (
        len(lines) == 1 and lines[0].split()[3] == "127.0.0.1:8080" and f"pid={pid}," in lines[0]
    )
    key = Path("/etc/aries-llm/api-key").stat()
    model = MODEL.stat()
    binary = BINARY.stat()
    memory = dict(line.split(":", 1) for line in Path("/proc/meminfo").read_text().splitlines())
    timer = read_command(["systemctl", "is-active", "aries-auto-stop.timer"]) == "active"
    timer_definition = read_command(["systemctl", "cat", "aries-auto-stop.timer"])
    stop_definition = read_command(["systemctl", "cat", "aries-auto-stop.service"])
    result: dict[str, Any] = {
        "safe": flags_ok
        and socket_ok
        and all(service.get(k) == v for k, v in allowed.items())
        and key.st_uid == 0
        and (key.st_mode & 0o777) == 0o640,
        "guest_timer": timer
        and "OnBootSec=4h" in timer_definition
        and "ExecStart=/usr/bin/systemctl poweroff" in stop_definition,
        "available_bytes": int(memory["MemAvailable"].split()[0]) * 1024,
        "total_bytes": int(memory["MemTotal"].split()[0]) * 1024,
        "model_size": model.st_size,
        "witness": [
            pid,
            model.st_ino,
            model.st_size,
            model.st_mtime_ns,
            binary.st_ino,
            binary.st_size,
            binary.st_mtime_ns,
        ],
    }
    if full:
        result.update(
            model_sha256=checksum(MODEL),
            binary_sha256=checksum(BINARY),
            loaded_binary_sha256=checksum(Path(f"/proc/{pid}/exe")),
            runtime_commit=read_command(["git", "-C", "/opt/aries/llama.cpp", "rev-parse", "HEAD"]),
        )
    return result


if __name__ == "__main__":
    try:
        print(json.dumps(collect(sys.argv[1] == "full")))
    except Exception:
        # Never forward command output, paths from exceptions or key contents.
        print('{"error":"GUEST_CHECK_FAILED"}')
        os._exit(1)
