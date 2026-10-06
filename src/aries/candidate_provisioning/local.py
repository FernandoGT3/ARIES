"""Adapter CPU restrito a um probe técnico; nunca aceita benchmark ou corpus S21."""

import json
import os
import signal
import subprocess
import time
from copy import deepcopy
from datetime import datetime, timezone
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any

from aries.annotation.response_io import no_symlinks
from aries.candidate_provisioning.profile import configuration
from aries.historical_cli import software_snapshot
from aries.machine_executor.contracts import require, validate_configuration, validate_descriptor
from aries.machine_executor.executor import MachineInferenceRequest, RawMachineResponse
from aries.preprocessing.contracts import fingerprint

PROBE_INPUT = {"text": "A wooden cube rests beside a blue sphere."}
PROBE_PROMPT = (
    "<|im_start|>system\nReturn only the requested JSON object.<|im_end|>\n"
    "<|im_start|>user\nTechnical transport probe, not classification. "
    'A wooden cube rests beside a blue sphere. Emit an object with status "ok" '
    "and integer count 2.<|im_end|>\n<|im_start|>assistant\n"
)
PROBE_SCHEMA = {
    "type": "object",
    "properties": {
        "status": {"type": "string", "enum": ["ok", "ready"]},
        "count": {"type": "integer", "minimum": 1, "maximum": 3},
    },
    "required": ["status", "count"],
    "additionalProperties": False,
}

# Runs inside bwrap. Only this finite technical input is mounted, never repository/data.
RUNNER = """import errno,json,pathlib,resource,socket,subprocess,sys,time
interfaces=[line.split(":")[0].strip() for line in pathlib.Path("/proc/net/dev").read_text().splitlines()[2:]]
assert interfaces == ["lo"]
assert not pathlib.Path("/home").exists()
assert not pathlib.Path("/workspace").exists()
with socket.socket() as sock:
    sock.settimeout(1)
    try:
        sock.connect(("192.0.2.1",9))
    except OSError as error:
        assert error.errno == errno.ENETUNREACH
    else:
        raise RuntimeError("NETWORK_NOT_BLOCKED")
print("ARIES_ISOLATION="+json.dumps({"interfaces":interfaces,"external_connect":"ENETUNREACH","private_workspace_visible":False}),file=sys.stderr,flush=True)
start=time.monotonic()
run=subprocess.run(sys.argv[1:])
print("ARIES_RESOURCES="+json.dumps({"exit_code":run.returncode,"peak_ram_bytes":resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss*1024,"wall_time_ms":(time.monotonic()-start)*1000}),file=sys.stderr,flush=True)
sys.exit(run.returncode)
"""


def file_digest(path: Path) -> str:
    require(path.is_file() and not path.is_symlink(), "S27_REGULAR_FILE_REQUIRED")
    h = sha256()
    with path.open("rb") as stream:
        while block := stream.read(1024 * 1024):
            h.update(block)
    return h.hexdigest()


def runtime_files(directory: Path) -> dict[str, str]:
    require(directory.is_dir() and not directory.is_symlink(), "S27_RUNTIME_DIRECTORY_REQUIRED")
    result = {}
    for p in sorted(directory.rglob("*")):
        require(p.resolve().is_relative_to(directory.resolve()), "S27_RUNTIME_SYMLINK_ESCAPE")
        if p.is_symlink():
            result[str(p.relative_to(directory))] = "symlink:" + os.readlink(p)
        elif p.is_file():
            result[str(p.relative_to(directory))] = file_digest(p)
    return result


def sandbox_command(runtime: Path, model: Path, probe: Path, args: list[str]) -> list[str]:
    return [
        "/usr/bin/bwrap",
        "--unshare-all",
        "--die-with-parent",
        "--new-session",
        "--clearenv",
        "--ro-bind",
        "/usr",
        "/usr",
        "--symlink",
        "usr/lib",
        "/lib",
        "--symlink",
        "usr/lib64",
        "/lib64",
        "--ro-bind",
        str(runtime),
        "/runtime",
        "--ro-bind",
        str(model),
        "/model.gguf",
        "--ro-bind",
        str(probe),
        "/probe",
        "--proc",
        "/proc",
        "--dev",
        "/dev",
        "--tmpfs",
        "/tmp",
        "--chdir",
        "/tmp",
        "--setenv",
        "LD_LIBRARY_PATH",
        "/runtime",
        "--setenv",
        "LC_ALL",
        "C.UTF-8",
        "/usr/bin/python3",
        "-I",
        "/probe/runner.py",
        "/runtime/llama-completion",
        *args,
    ]


def validate_probe_output(raw: str) -> bool:
    def pairs(items: list[tuple[str, Any]]) -> dict[str, Any]:
        require(len(items) == len({k for k, _ in items}), "S27_DUPLICATE_JSON_KEY")
        return dict(items)

    try:
        value = json.loads(raw, object_pairs_hook=pairs)
    except (ValueError, TypeError):
        return False
    return (
        isinstance(value, dict)
        and set(value) == {"status", "count"}
        and value["status"] in ("ok", "ready")
        and type(value["count"]) is int
        and 1 <= value["count"] <= 3
    )


class LocalCPUPreflightExecutor:
    """Implements MachineExecutor; infer is deliberately S27_PREFLIGHT_ONLY."""

    def __init__(
        self,
        descriptor: dict[str, Any],
        configuration: dict[str, Any],
        runtime: Path,
        model: Path,
        expected_runtime_files: dict[str, str],
    ) -> None:
        self.descriptor = deepcopy(validate_descriptor(descriptor))
        self.configuration = deepcopy(validate_configuration(configuration, descriptor))
        self.runtime = runtime.absolute()
        self.model = model.absolute()
        self.expected_runtime_files = deepcopy(expected_runtime_files)

    def describe(self) -> dict[str, Any]:
        return deepcopy(self.descriptor)

    def preflight(self) -> dict[str, Any]:
        no_symlinks(self.model)
        no_symlinks(self.runtime)
        require(file_digest(self.model) == self.descriptor["model"]["sha256"], "S27_MODEL_CHANGED")
        require(runtime_files(self.runtime) == self.expected_runtime_files, "S27_RUNTIME_CHANGED")
        require(
            fingerprint(self.expected_runtime_files)
            == self.descriptor["backend"]["artifact_sha256"],
            "S27_RUNTIME_BINDING_CHANGED",
        )
        return {"status": "ARTIFACTS_VERIFIED_ONLY", "inference_executed": False}

    def infer(self, request: MachineInferenceRequest) -> RawMachineResponse:
        require(
            request.purpose == "S27_PREFLIGHT_ONLY"
            and request.case_id == "transport-probe-v1"
            and request.input == PROBE_INPUT
            and request.input_sha256 == fingerprint(PROBE_INPUT)
            and request.prompt == PROBE_PROMPT
            and request.seed in (11, 29, 47)
            and request.repetition in (0, 1)
            and request.configuration == self.configuration,
            "S27_ONLY_FIXED_TECHNICAL_PROBE_ALLOWED",
        )
        self.preflight()
        c = self.configuration
        require(c == configuration(), "S27_FIXED_PROFILE_REQUIRED")
        require(c["device"] == "CPU" and c["gpu_layers"] == 0 and c["context_tokens"] == 8192)
        require(c["max_output_tokens"] == 512 and c["threads"] == 8 and c["batch"] == 512)
        require(c["temperature"] == 0.2 and c["top_p"] == 0.9 and c["top_k"] == 40)
        args = [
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
            str(request.seed),
            "--cache-type-k",
            "f16",
            "--cache-type-v",
            "f16",
            "--json-schema-file",
            "/probe/schema.json",
        ]
        started = datetime.now(timezone.utc).isoformat()
        software = software_snapshot()
        start = time.monotonic()
        with TemporaryDirectory(prefix="aries-s27-probe-") as d:
            probe = Path(d)
            for name, contents in {
                "prompt.txt": PROBE_PROMPT,
                "schema.json": json.dumps(PROBE_SCHEMA),
                "runner.py": RUNNER,
            }.items():
                file = probe / name
                with os.fdopen(
                    os.open(file, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "w"
                ) as f:
                    f.write(contents)
            process = subprocess.Popen(
                sandbox_command(self.runtime, self.model, probe, args),
                stdin=subprocess.DEVNULL,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
                start_new_session=True,
                env={"PATH": "/usr/bin:/bin"},
            )
            error = None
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
        # Exact CLI terminator from pinned completion.cpp, not repair of model output.
        suffix = " [end of text]\n"
        trimmed = stdout.rstrip("\n") + "\n"
        eog = trimmed.endswith(suffix)
        raw = trimmed[: -len(suffix)].strip() if eog else stdout.strip()
        markers: dict[str, Any] = {}
        for line in stderr.splitlines():
            for name in ("ARIES_ISOLATION", "ARIES_RESOURCES"):
                if line.startswith(name + "="):
                    markers[name] = json.loads(line.split("=", 1)[1])
        conformant = validate_probe_output(raw)
        passed = (
            process.returncode == 0
            and error is None
            and eog
            and conformant
            and (
                markers.get("ARIES_ISOLATION")
                == {
                    "interfaces": ["lo"],
                    "external_connect": "ENETUNREACH",
                    "private_workspace_visible": False,
                }
            )
            and markers.get("ARIES_RESOURCES", {}).get("exit_code") == 0
        )
        return RawMachineResponse(
            raw,
            {
                "schema_version": "s27-technical-probe-v2",
                "software": software,
                "status": "PASS" if passed else "FAIL",
                "binding": deepcopy(request.run_binding),
                "descriptor_sha256": self.descriptor["descriptor_sha256"],
                "configuration_sha256": fingerprint(c),
                "configuration": deepcopy(c),
                "seed": request.seed,
                "repeat": request.repetition,
                "argv": args,
                "input_sha256": fingerprint(PROBE_INPUT),
                "prompt_sha256": sha256(PROBE_PROMPT.encode()).hexdigest(),
                "schema_sha256": fingerprint(PROBE_SCHEMA),
                "runner_sha256": sha256(RUNNER.encode()).hexdigest(),
                "started_at": started,
                "finished_at": datetime.now(timezone.utc).isoformat(),
                "elapsed_ms": (time.monotonic() - start) * 1000,
                "exit_code": process.returncode,
                "error_code": error,
                "eog_observed": eog,
                "schema_conformant": conformant,
                "isolation": markers.get("ARIES_ISOLATION"),
                "resources": markers.get("ARIES_RESOURCES"),
                "stdout": stdout,
                "stderr": stderr,
                "output_sha256": sha256(raw.encode()).hexdigest(),
                "benchmark_executed": False,
                "s21_access": False,
                "human_data_seen": False,
                "gpu_used": False,
                "gpu_memory_measurement": "NOT_APPLICABLE_CPU_ONLY",
            },
        )
