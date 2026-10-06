"""Adapter tests are offline and synthetic; no real binary or model invoked."""

import subprocess
from dataclasses import replace
from pathlib import Path
from unittest.mock import patch

import pytest
from test_machine_executor import candidate, rehash

from aries.candidate_provisioning.local import (
    PROBE_INPUT,
    PROBE_PROMPT,
    LocalCPUPreflightExecutor,
    file_digest,
    runtime_files,
    sandbox_command,
    validate_probe_output,
)
from aries.candidate_provisioning.profile import configuration
from aries.contracts import ContractError
from aries.machine_executor.executor import MachineInferenceRequest
from aries.preprocessing.contracts import fingerprint


@pytest.mark.parametrize(
    "raw,valid",
    [
        ('{"status":"ok","count":2}', True),
        ('{"status":"ready","count":1}', True),
        ('{"status":"ok","count":true}', False),
        ('{"status":"ok","count":4}', False),
        ('{"status":"ok","count":2,"extra":0}', False),
        ("{}", False),
        ("[]", False),
        ('{"status":"ok","count":2,"count":1}', False),
        ("not json", False),
    ],
)
def test_schema_strict(raw, valid):
    assert validate_probe_output(raw) is valid


@pytest.mark.parametrize(
    "field,value",
    [
        ("purpose", "BENCHMARK"),
        ("purpose", "MACHINE_PASS_A"),
        ("input", {"text": "NON_PROBE"}),
        ("prompt", "NEW INSTRUCTIONS"),
        ("seed", 999),
        ("repetition", 2),
        ("case_id", "clear-amr"),
    ],
)
def test_real_or_benchmark_input_refused_before_files_or_process(field, value):
    c = candidate()
    adapter = LocalCPUPreflightExecutor(
        c["descriptor"], c["configuration"], Path("/absent"), Path("/absent"), {}
    )
    request = MachineInferenceRequest(
        "S27_PREFLIGHT_ONLY",
        "transport-probe-v1",
        PROBE_INPUT,
        fingerprint(PROBE_INPUT),
        PROBE_PROMPT,
        c["configuration"],
        {},
        11,
        0,
    )
    with (
        patch.object(adapter, "preflight", side_effect=AssertionError),
        patch("subprocess.Popen", side_effect=AssertionError),
    ):
        with pytest.raises(ContractError):
            adapter.infer(replace(request, **{field: value}))


def test_hash_and_symlinks(tmp_path):
    file = tmp_path / "weights"
    file.write_bytes(b"synthetic")
    before = file_digest(file)
    file.write_bytes(b"corrupt")
    assert file_digest(file) != before
    link = tmp_path / "link"
    link.symlink_to(file)
    with pytest.raises(ContractError):
        file_digest(link)
    link.unlink()
    link.symlink_to("/etc/passwd")
    with pytest.raises(ContractError):
        runtime_files(tmp_path)


def test_mounts_only_explicit_probe_model_runtime():
    cmd = sandbox_command(Path("/runtime-source"), Path("/model-source"), Path("/probe-source"), [])
    assert "--unshare-all" in cmd and "--clearenv" in cmd
    mounts = [cmd[i + 1 : i + 3] for i, x in enumerate(cmd) if x == "--ro-bind"]
    assert mounts == [
        ["/usr", "/usr"],
        ["/runtime-source", "/runtime"],
        ["/model-source", "/model.gguf"],
        ["/probe-source", "/probe"],
    ]
    assert not any("s21" in x or "s24" in x or "s25" in x for x in cmd)


@pytest.mark.parametrize("failure", ["timeout", "crash", "cancel"])
def test_subprocess_failure_no_retry_and_cancel(tmp_path, failure):
    c = candidate()
    config = configuration()
    c["descriptor"]["capabilities"] = {
        k: "SUPPORTED" if v is not None else "NOT_APPLICABLE" for k, v in config.items()
    }
    c["descriptor"]["context_window"] = 8192
    rehash(c["descriptor"], "descriptor_sha256")
    adapter = LocalCPUPreflightExecutor(c["descriptor"], config, tmp_path, tmp_path / "absent", {})
    req = MachineInferenceRequest(
        "S27_PREFLIGHT_ONLY",
        "transport-probe-v1",
        PROBE_INPUT,
        fingerprint(PROBE_INPUT),
        PROBE_PROMPT,
        config,
        {},
        11,
        0,
    )
    with (
        patch.object(adapter, "preflight"),
        patch(
            "aries.candidate_provisioning.local.software_snapshot", return_value={"synthetic": True}
        ),
        patch("aries.candidate_provisioning.local.os.killpg") as kill,
        patch("aries.candidate_provisioning.local.subprocess.Popen") as popen,
    ):
        proc = popen.return_value
        proc.pid = 123
        proc.returncode = 1
        if failure == "timeout":
            proc.communicate.side_effect = [subprocess.TimeoutExpired("SYNTHETIC", 300), ("", "")]
        elif failure == "cancel":
            proc.communicate.side_effect = [KeyboardInterrupt(), ("", "")]
        else:
            proc.communicate.return_value = ("", "SYNTHETIC CRASH")
        if failure == "cancel":
            with pytest.raises(KeyboardInterrupt):
                adapter.infer(req)
        else:
            result = adapter.infer(req)
            assert result.provenance["status"] == "FAIL"
            assert result.provenance["error_code"] == ("TIMEOUT" if failure == "timeout" else None)
        assert popen.call_count == 1
        assert kill.call_count == (0 if failure == "crash" else 1)
