"""Systemd cgroup + bubblewrap. Apenas resultados finais e telemetria por allowlist."""

import json
import os
import re
import resource
import subprocess
import time
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any
from uuid import uuid4

from aries.candidate_provisioning.local import sandbox_command
from aries.initial_model.control import require
from aries.initial_model.harmony import (
    PROBE_INPUT,
    PROBE_SCHEMA,
    PROBE_TASK,
    final_json,
    probe_response,
    render,
)
from aries.initial_model.semantics import (
    OUTPUT_CATEGORIES,
    OutputValidationError,
    resource_assessment,
)
from aries.initial_model.transport import ISOLATION, RUNNER
from aries.local_readiness.profiles import arguments, validate_profile

GUARD = """import json,pathlib,subprocess,sys
p=pathlib.Path("/sys/fs/cgroup")/pathlib.Path("/proc/self/cgroup").read_text().strip().split("::",1)[1].lstrip("/")
actual={k:(p/k).read_text().strip() for k in ("memory.max","memory.high","memory.swap.max")}
expected=json.loads(sys.argv[1])
assert actual == expected, "S30_CGROUP_NOT_ENFORCED"
print("S30_GUARD="+json.dumps(actual),file=sys.stderr,flush=True)
sys.exit(subprocess.run(sys.argv[2:]).returncode)
"""


def systemctl(*args: str) -> str:
    r = subprocess.run(
        ["/usr/bin/systemctl", "--user", *args],
        capture_output=True,
        text=True,
        timeout=20,
        check=False,
    )
    return r.stdout if r.returncode == 0 else ""


def stop(unit: str) -> None:
    systemctl("kill", "--signal=KILL", "--kill-whom=all", unit)
    systemctl("stop", unit)


def sample(unit: str, observed: dict[str, Any]) -> None:
    path = systemctl("show", "--property=ControlGroup", "--value", unit).strip()
    if not path.startswith("/user.slice/"):
        return
    root = Path("/sys/fs/cgroup") / path.lstrip("/")
    for key in ("memory.peak", "memory.events"):
        try:
            raw = (root / key).read_text()
        except FileNotFoundError:
            continue
        if key == "memory.peak":
            observed[key] = max(observed.get(key, 0), int(raw))
        else:
            for line in raw.splitlines():
                name, value = line.split()
                observed[name] = max(observed.get(name, 0), int(value))


def parse_result(
    stdout: str,
    stderr: str,
    exit_code: int,
    c: dict[str, Any],
    guard: dict[str, str],
    cgroup: dict[str, Any],
    error: str | None,
    elapsed: float,
    tokenize: bool,
) -> dict[str, Any]:
    markers: dict[str, Any] = {}
    for line in stderr.splitlines():
        for key in ("S29_ISOLATION", "S29_RESOURCES", "S30_GUARD"):
            if line.startswith(key + "="):
                require(key not in markers, "S30_DUPLICATE_MARKER")
                try:
                    markers[key] = json.loads(line.split("=", 1)[1])
                except ValueError:
                    require(False, "S30_INVALID_MARKER")
    isolation = markers.get("S29_ISOLATION") == ISOLATION and markers.get("S30_GUARD") == guard
    measured = markers.get("S29_RESOURCES", {})
    require(isinstance(measured, dict), "S30_INVALID_RESOURCES")
    failed = exit_code != 0 or error is not None or not isolation
    oom = cgroup.get("oom_kill", 0) > 0 or cgroup.get("systemd_result") == "oom-kill"
    resource = resource_assessment(
        c,
        measured,
        execution_status="FAILED" if failed else "SUCCEEDED",
        observed_limit_exceeded=oom or error == "TIMEOUT",
    )
    counts = dict.fromkeys(OUTPUT_CATEGORIES, 0)
    final = None
    token_count = None
    failure = error or (
        "OOM_KILLED"
        if oom
        else "BACKEND_FAILURE"
        if exit_code
        else "ISOLATION_FAILURE"
        if not isolation
        else None
    )
    if not failed:
        if tokenize:
            try:
                ids = json.loads(stdout)
                require(
                    isinstance(ids, list)
                    and bool(ids)
                    and all(type(i) is int and i >= 0 for i in ids),
                    "S30_TOKENIZER_OUTPUT",
                )
                token_count = len(ids)
            except ValueError:
                failure = "TOKENIZER_OUTPUT"
        else:
            try:
                final = final_json(stdout)
                probe_response(final)
            except OutputValidationError as e:
                counts = e.counts
                failure = str(e)
                final = None
    if resource["resource_gate"] != "PASS" and failure is None:
        failure = "RESOURCE_EVIDENCE_INCOMPLETE"
    # Never persist arbitrary log lines. These numeric fields are runtime diagnostics only.
    contexts = re.findall(r"(?:llama_context|common_init_from_params):\s+n_ctx\s+=\s+(\d+)", stderr)
    generations = re.findall(r"(?<!prompt )eval time\s*=.*?/\s*(\d+)\s+(?:runs|tokens)", stderr)
    return {
        "status": "PASS" if failure is None else "FAIL",
        "error": failure,
        "exit_code": exit_code,
        "final": final,
        "token_count": token_count,
        "output_validation": counts,
        "resource_semantics": resource,
        "cgroup": cgroup,
        "isolation_verified": isolation,
        "context_observed": int(contexts[-1]) if contexts else None,
        "generation_steps_observed": int(generations[-1]) if generations else None,
        "diagnostics": {
            "model_load_failure": bool(
                re.search(r"error loading model|failed to load model", stderr, re.I)
            ),
            "allocation_failure": bool(
                re.search(r"failed to allocate|cannot allocate memory|bad_alloc", stderr, re.I)
            ),
            "unsupported_argument": bool(
                re.search(r"unknown argument|invalid argument|unrecognized option", stderr, re.I)
            ),
            "analysis_channel_observed": not tokenize
            and stdout.startswith("<|channel|>analysis<|message|>"),
            "eog_observed": not tokenize and stdout.rstrip("\n").endswith(" [end of text]"),
        },
        "wall_seconds": elapsed,
        "tokenization_only": tokenize,
        "raw_streams_persisted": False,
        "reasoning_persisted": False,
    }


def run(
    runtime: Path,
    model: Path,
    prompt: str,
    c: dict[str, Any],
    budget: dict[str, int],
    *,
    tokenize: bool = False,
) -> dict[str, Any]:
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    validate_profile(c)
    require(
        tokenize or prompt == render(PROBE_TASK, PROBE_INPUT, PROBE_SCHEMA),
        "S30_REAL_INFERENCE_FORBIDDEN",
    )
    require(
        budget["swap_max"] == 0 and 0 < budget["memory_high"] <= budget["memory_max"],
        "S30_UNSAFE_LIMITS",
    )
    unit = "aries-s30-" + uuid4().hex + ".scope"
    guard = {
        "memory.max": str(budget["memory_max"]),
        "memory.high": str(budget["memory_high"]),
        "memory.swap.max": "0",
    }
    timeout = 120 if tokenize else c["timeout_seconds"]
    start = time.monotonic()
    observed: dict[str, Any] = {}
    error = None
    with TemporaryDirectory(prefix="aries-s30-input-") as folder:
        directory = Path(folder)
        for name, content in {"prompt.txt": prompt, "runner.py": RUNNER}.items():
            with os.fdopen(
                os.open(directory / name, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600), "w"
            ) as f:
                f.write(content)
        args = arguments(c)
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
        inner = sandbox_command(runtime.absolute(), model.absolute(), directory, args)
        if tokenize:
            inner[inner.index("/runtime/llama-completion")] = "/runtime/llama-tokenize"
        cmd = [
            "/usr/bin/systemd-run",
            "--user",
            "--quiet",
            "--scope",
            "--unit=" + unit,
            "--property=MemoryAccounting=yes",
            f"--property=MemoryMax={budget['memory_max']}",
            f"--property=MemoryHigh={budget['memory_high']}",
            "--property=MemorySwapMax=0",
            f"--property=RuntimeMaxSec={timeout + 15}",
            "--property=CPUQuota=600%",
            "/usr/bin/nice",
            "-n",
            "10",
            "/usr/bin/python3",
            "-I",
            "-c",
            GUARD,
            json.dumps(guard),
            *inner,
        ]
        try:
            process = subprocess.Popen(
                cmd,
                stdin=subprocess.DEVNULL,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
            )
            while True:
                available = (
                    int(
                        next(
                            line.split()[1]
                            for line in Path("/proc/meminfo").read_text().splitlines()
                            if line.startswith("MemAvailable:")
                        )
                    )
                    * 1024
                )
                if available < 1024**3:
                    error = "HOST_RESERVE_LOW"
                    stop(unit)
                    stdout, stderr = process.communicate(timeout=20)
                    break
                sample(unit, observed)
                try:
                    stdout, stderr = process.communicate(timeout=1)
                    break
                except subprocess.TimeoutExpired:
                    if time.monotonic() - start > timeout:
                        error = "TIMEOUT"
                        stop(unit)
                        stdout, stderr = process.communicate(timeout=20)
                        break
            sample(unit, observed)
            if systemctl("show", "--property=Result", "--value", unit).strip() == "oom-kill":
                observed["systemd_result"] = "oom-kill"
        except OSError:
            stop(unit)
            return parse_result(
                "",
                "",
                -1,
                c,
                guard,
                observed,
                "EXECUTOR_UNAVAILABLE",
                time.monotonic() - start,
                tokenize,
            )
        except KeyboardInterrupt:
            error = "CANCELLED"
            stop(unit)
            stdout, stderr = process.communicate(timeout=20)
        except BaseException:
            stop(unit)
            raise
        finally:
            systemctl("stop", unit)
            systemctl("reset-failed", unit)
    return parse_result(
        stdout,
        stderr,
        process.returncode,
        c,
        guard,
        observed,
        error,
        time.monotonic() - start,
        tokenize,
    )
