"""Processo local isolado, sem servidor, SDK, rede ou persistência de stdout/stderr."""

import json
import os
import signal
import subprocess
import time
from datetime import datetime, timezone
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any

from aries.candidate_provisioning.local import sandbox_command
from aries.initial_model.control import InitialModelError, require, validate_configuration
from aries.initial_model.harmony import final_json
from aries.initial_model.semantics import ResourceAssessmentError, resource_assessment

ISOLATION = {
    "interfaces": ["lo"],
    "external_connect": "ENETUNREACH",
    "private_workspace_visible": False,
}
RUNNER = """import errno,json,pathlib,resource,socket,subprocess,sys,time
resource.setrlimit(resource.RLIMIT_CORE,(0,0))
interfaces=[line.split(":")[0].strip() for line in pathlib.Path("/proc/net/dev").read_text().splitlines()[2:]]
assert interfaces == ["lo"]
assert not pathlib.Path("/home").exists() and not pathlib.Path("/workspace").exists()
with socket.socket() as s:
    try:s.connect(("192.0.2.1",9))
    except OSError as e:assert e.errno == errno.ENETUNREACH
    else:raise RuntimeError("NETWORK_NOT_BLOCKED")
print("S29_ISOLATION="+json.dumps({"interfaces":interfaces,"external_connect":"ENETUNREACH","private_workspace_visible":False}),file=sys.stderr,flush=True)
r=subprocess.run(sys.argv[1:])
u=resource.getrusage(resource.RUSAGE_CHILDREN)
print("S29_RESOURCES="+json.dumps({"exit_code":r.returncode,"peak_ram_bytes":u.ru_maxrss*1024,"peak_vram_bytes":None,"cpu_user_seconds":u.ru_utime,"cpu_system_seconds":u.ru_stime}),file=sys.stderr,flush=True)
sys.exit(r.returncode)
"""


def arguments(c: dict[str, Any]) -> list[str]:
    validate_configuration(c)
    args = [
        "--model",
        "/model.gguf",
        "--file",
        "/probe/prompt.txt",
        "--no-conversation",
        "--no-display-prompt",
        "--simple-io",
        "--special",
        "--no-escape",
        "--offline",
        "--no-context-shift",
        "--no-warmup",
        "--color",
        "off",
        "--log-colors",
        "off",
    ]
    for flag, key in {
        "--ctx-size": "context_tokens",
        "--n-predict": "max_output_tokens",
        "--threads": "threads",
        "--threads-batch": "threads_batch",
        "--batch-size": "batch",
        "--ubatch-size": "ubatch",
        "--n-gpu-layers": "gpu_layers",
        "--temp": "temperature",
        "--top-p": "top_p",
        "--top-k": "top_k",
        "--seed": "seed",
        "--min-p": "min_p",
        "--repeat-penalty": "repeat_penalty",
        "--samplers": "samplers",
        "--cache-type-k": "cache_type_k",
        "--cache-type-v": "cache_type_v",
    }.items():
        args += [flag, str(c[key])]
    return args


def run(
    runtime: Path, model: Path, prompt: str, config: dict[str, Any], *, tokenize: bool = False
) -> tuple[dict[str, Any] | int, dict[str, Any]]:
    validate_configuration(config)
    started = datetime.now(timezone.utc)
    start = time.monotonic()
    with TemporaryDirectory(prefix="aries-s29-input-") as folder:
        directory = Path(folder)
        for name, content in {"prompt.txt": prompt, "runner.py": RUNNER}.items():
            with os.fdopen(
                os.open(directory / name, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600), "w"
            ) as f:
                f.write(content)
        args = arguments(config)
        if tokenize:
            args = [
                "--model",
                "/model.gguf",
                "--file",
                "/probe/prompt.txt",
                "--ids",
                "--offline",
                "--no-escape",
            ]
        cmd = sandbox_command(runtime, model, directory, args)
        if tokenize:
            cmd[cmd.index("/runtime/llama-completion")] = "/runtime/llama-tokenize"
        try:
            p = subprocess.Popen(
                cmd,
                stdin=subprocess.DEVNULL,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
                start_new_session=True,
                env={"PATH": "/usr/bin:/bin"},
            )
        except OSError:
            raise ResourceAssessmentError(
                "S29_EXECUTOR_UNAVAILABLE",
                resource_assessment(config, {}, execution_status="FAILED"),
            ) from None
        try:
            stdout, stderr = p.communicate(timeout=config["timeout_seconds"])
        except subprocess.TimeoutExpired:
            os.killpg(p.pid, signal.SIGKILL)
            p.communicate()  # Drain pipes in memory; no partial-output persistence.
            raise ResourceAssessmentError(
                "S29_TIMEOUT",
                resource_assessment(
                    config, {}, execution_status="FAILED", observed_limit_exceeded=True
                ),
            ) from None
        except BaseException:
            os.killpg(p.pid, signal.SIGKILL)
            p.communicate()
            raise
    markers = {}
    for line in stderr.splitlines():
        for key in ("S29_ISOLATION", "S29_RESOURCES"):
            if line.startswith(key + "="):
                require(key not in markers, "S29_DUPLICATE_MARKER")
                try:
                    markers[key] = json.loads(line.split("=", 1)[1])
                except ValueError:
                    raise InitialModelError("S29_INVALID_MARKER") from None
    resources = markers.get("S29_RESOURCES", {})
    require(isinstance(resources, dict), "S29_INVALID_RESOURCE_MARKER")
    assessment = resource_assessment(
        config, resources, execution_status="FAILED" if p.returncode else "SUCCEEDED"
    )
    if p.returncode != 0:
        raise ResourceAssessmentError("S29_BACKEND_FAILURE", assessment)
    require(markers.get("S29_ISOLATION") == ISOLATION, "S29_ISOLATION_FAILURE")
    if assessment["resource_gate"] != "PASS":
        raise ResourceAssessmentError("S29_RESOURCE_EVIDENCE_REQUIRED", assessment)
    require(resources.get("exit_code") == 0, "S29_RESOURCE_EXIT_MISMATCH")
    require(
        set(resources)
        <= {
            "exit_code",
            "peak_ram_bytes",
            "peak_vram_bytes",
            "cpu_user_seconds",
            "cpu_system_seconds",
        },
        "S29_RESOURCE_FIELDS",
    )
    if tokenize:
        try:
            ids = json.loads(stdout)
        except ValueError:
            raise InitialModelError("S29_TOKENIZER_OUTPUT") from None
        require(
            isinstance(ids, list) and bool(ids) and all(type(i) is int and i >= 0 for i in ids),
            "S29_TOKENIZER_OUTPUT",
        )
        value: dict[str, Any] | int = len(ids)
    else:
        value = final_json(stdout)
    # Only the allowlisted result/measurements leave this function. No raw-response hash.
    return value, {
        "isolation": ISOLATION.copy(),
        "resources": {"exit_code": 0, **{k: v["value"] for k, v in assessment["metrics"].items()}},
        "resource_semantics": assessment,
        "wall_time_ms": (time.monotonic() - start) * 1000,
        "started_at": started.isoformat(),
        "finished_at": datetime.now(timezone.utc).isoformat(),
        "raw_streams_persisted": False,
        "reasoning_persisted": False,
        "tokenization_only": tokenize,
        "retry_count": 0,
    }
