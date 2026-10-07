"""Transport CPU S28; arguments S27 inchangés, aucune réparation ni retry."""

import json
import os
import signal
import subprocess
from datetime import datetime, timezone
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any

from aries.candidate_provisioning.local import sandbox_command
from aries.machine_executor.contracts import require

RUNNER = 'import errno,json,pathlib,resource,socket,subprocess,sys,time\ninterfaces=[line.split(":")[0].strip() for line in pathlib.Path("/proc/net/dev").read_text().splitlines()[2:]]\nassert interfaces == ["lo"]\nassert not pathlib.Path("/home").exists()\nassert not pathlib.Path("/workspace").exists()\nwith socket.socket() as sock:\n    sock.settimeout(1)\n    try:\n        sock.connect(("192.0.2.1",9))\n    except OSError as error:\n        assert error.errno == errno.ENETUNREACH\n    else:\n        raise RuntimeError("NETWORK_NOT_BLOCKED")\nprint("ARIES_ISOLATION="+json.dumps({"interfaces":interfaces,"external_connect":"ENETUNREACH","private_workspace_visible":False}),file=sys.stderr,flush=True)\nstart=time.monotonic()\nrun=subprocess.run(sys.argv[1:])\nusage=resource.getrusage(resource.RUSAGE_CHILDREN)\nprint("ARIES_RESOURCES="+json.dumps({"cpu_user_seconds":usage.ru_utime,"cpu_system_seconds":usage.ru_stime,"peak_vram_bytes":None,"vram_measurement":"UNKNOWN","exit_code":run.returncode,"peak_ram_bytes":resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss*1024,"wall_time_ms":(time.monotonic()-start)*1000}),file=sys.stderr,flush=True)\nsys.exit(run.returncode)\n'
ISOLATION = {
    "interfaces": ["lo"],
    "external_connect": "ENETUNREACH",
    "private_workspace_visible": False,
}


def command_arguments(seed: int) -> list[str]:
    require(type(seed) is int and seed in (11, 29, 47), "S28_SEED")
    return [
        "--model",
        "/model.gguf",
        "--file",
        "/probe/prompt.txt",
        "--no-conversation",
        "--no-display-prompt",
        "--simple-io",
        "--color",
        "off",
        "--log-colors",
        "off",
        "--offline",
        "--no-context-shift",
        "--no-warmup",
        "--ctx-size",
        "8192",
        "--n-predict",
        "512",
        "--threads",
        "8",
        "--threads-batch",
        "8",
        "--batch-size",
        "512",
        "--ubatch-size",
        "512",
        "--n-gpu-layers",
        "0",
        "--temp",
        "0.2",
        "--top-p",
        "0.9",
        "--top-k",
        "40",
        "--min-p",
        "0",
        "--repeat-penalty",
        "1",
        "--samplers",
        "top_k;top_p;temperature",
        "--seed",
        str(seed),
        "--cache-type-k",
        "f16",
        "--cache-type-v",
        "f16",
        "--json-schema-file",
        "/probe/schema.json",
    ]


def run_process(
    runtime: Path, model: Path, prompt: str, schema: dict[str, Any], seed: int
) -> dict[str, Any]:
    started = datetime.now(timezone.utc)
    error = None
    code = None
    stdout = stderr = ""
    with TemporaryDirectory(prefix="aries-s28-input-") as d:
        directory = Path(d)
        for name, contents in {
            "prompt.txt": prompt,
            "schema.json": json.dumps(
                schema, sort_keys=True, ensure_ascii=True, separators=(",", ":")
            ),
            "runner.py": RUNNER,
        }.items():
            with os.fdopen(
                os.open(directory / name, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "w"
            ) as stream:
                stream.write(contents)
        try:
            process = subprocess.Popen(
                sandbox_command(runtime, model, directory, command_arguments(seed)),
                stdin=subprocess.DEVNULL,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
                start_new_session=True,
                env={"PATH": "/usr/bin:/bin"},
            )
        except OSError:
            error = "EXECUTOR_UNAVAILABLE"
        else:
            try:
                stdout, stderr = process.communicate(timeout=300)
            except subprocess.TimeoutExpired:
                os.killpg(process.pid, signal.SIGKILL)
                stdout, stderr = process.communicate()
                error = "TIMEOUT"
            except BaseException:
                os.killpg(process.pid, signal.SIGKILL)
                process.communicate()
                raise
            code = process.returncode
    finished = datetime.now(timezone.utc)
    return {
        "started_at": started.isoformat(),
        "finished_at": finished.isoformat(),
        "wall_time_ms": (finished - started).total_seconds() * 1000,
        "stdout": stdout,
        "stderr": stderr,
        "exit_code": code,
        "error_code": error,
        "argv": command_arguments(seed),
    }


def observations(
    process: dict[str, Any],
) -> tuple[str | None, str | None, dict[str, Any], dict[str, Any]]:
    markers: dict[str, Any] = {}
    for line in process["stderr"].splitlines():
        for name in ("ARIES_ISOLATION", "ARIES_RESOURCES"):
            if line.startswith(name + "="):
                require(name not in markers, "S28_DUPLICATE_PROCESS_MARKER")
                markers[name] = json.loads(line.split("=", 1)[1])
    isolation = markers.get("ARIES_ISOLATION", {})
    resources = markers.get("ARIES_RESOURCES", {})
    # Fail closed on containment failure; never proceed to another case.
    require(isolation == ISOLATION, "S28_ISOLATION_FAILED_STOP")
    error = process["error_code"]
    if error is None and process["exit_code"] != 0:
        error = "BACKEND_FAILURE"
    suffix = " [end of text]\n"
    trimmed = process["stdout"].rstrip("\n") + "\n"
    if error is None and not trimmed.endswith(suffix):
        error = "BACKEND_FAILURE"
    if error is None:
        require(
            resources.get("exit_code") == 0 and resources.get("peak_ram_bytes", 0) > 0,
            "S28_RESOURCE_MARKER_REQUIRED",
        )
        require(
            resources.get("vram_measurement") == "UNKNOWN"
            and resources.get("peak_vram_bytes") is None
        )
    raw = trimmed[: -len(suffix)].strip() if error is None else None
    return raw, error, isolation, resources
