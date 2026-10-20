"""Small bounded gcloud boundary; no shell, provisioning or generation commands."""

import os
import signal
import subprocess
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from s37_gcp.transport import strict_json
from s41_p.contracts import require

from aries.contracts import ContractError

PROJECT = "aries-llm"
ZONE = "us-central1-a"
INSTANCE = "aries-llm-dev"
INSTANCE_ID = "6304499999093095626"
BASE = f"https://www.googleapis.com/compute/v1/projects/{PROJECT}"
RESOURCE = f"{BASE}/zones/{ZONE}/instances/{INSTANCE}"

SSH_FAILURE_MARKERS = (
    (b"permission denied", "SSH_ACCESS_DENIED", False),
    (b"host key verification failed", "SSH_HOST_KEY_REJECTED", False),
    (b"remote host identification has changed", "SSH_HOST_KEY_CHANGED", False),
    (b"address already in use", "SSH_LOCAL_PORT_IN_USE", False),
    (b"could not request local forwarding", "SSH_FORWARDING_FAILED", False),
    (b"not authorized", "SSH_AUTHORIZATION_REJECTED", False),
    (b"timed out during banner exchange", "SSH_BANNER_TIMEOUT", True),
    (b"connection timed out", "SSH_CONNECTION_TIMEOUT", True),
    (b"connection timeout", "SSH_CONNECTION_TIMEOUT", True),
    (b"connection refused", "SSH_CONNECTION_REFUSED", True),
    (b"failed to connect to backend", "SSH_IAP_BACKEND_UNAVAILABLE", True),
)


def utc() -> datetime:
    return datetime.now(timezone.utc)


def terminate(process: subprocess.Popen[bytes]) -> None:
    """Only groups created/owned by this boundary, never a discovered tunnel PID."""
    if process.poll() is None:
        try:
            os.killpg(process.pid, signal.SIGTERM)
            process.wait(timeout=1)
        except subprocess.TimeoutExpired:
            os.killpg(process.pid, signal.SIGKILL)
            process.wait(timeout=1)
        except ProcessLookupError:
            process.wait(timeout=1)


class Commands:
    def run(self, args: list[str], timeout: float) -> dict[str, Any]:
        require(timeout > 0, "COMMAND_DEADLINE")
        try:
            process = subprocess.Popen(
                args,
                stdin=subprocess.DEVNULL,
                stdout=subprocess.PIPE,
                stderr=subprocess.DEVNULL,
                start_new_session=True,
            )
            try:
                output, _ = process.communicate(timeout=timeout)
            finally:
                terminate(process)
            require(process.returncode == 0, "CLOUD_COMMAND_FAILED")
            require(len(output) <= 262144, "CLOUD_OUTPUT_TOO_LARGE")
            result = strict_json(output)
            if isinstance(result, list):
                result = {"items": result}
            require(isinstance(result, dict), "CLOUD_RESPONSE_INVALID")
            return dict(result)
        except (OSError, subprocess.SubprocessError):
            raise ContractError("CLOUD_COMMAND_UNAVAILABLE_OR_TIMEOUT") from None

    def tunnel(self, args: list[str]) -> subprocess.Popen[bytes]:
        try:
            return subprocess.Popen(
                args,
                stdin=subprocess.DEVNULL,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.PIPE,
                start_new_session=True,
            )
        except OSError:
            raise ContractError("TUNNEL_UNAVAILABLE") from None


def tunnel_failure(process: subprocess.Popen[bytes]) -> tuple[str, bool]:
    """Classify a finished SSH attempt without persisting or returning raw stderr."""
    require(process.poll() is not None, "TUNNEL_STILL_RUNNING")
    try:
        _, stderr = process.communicate(timeout=1)
    except (OSError, subprocess.SubprocessError):
        return "SSH_DIAGNOSTIC_UNAVAILABLE", False
    if not isinstance(stderr, bytes) or len(stderr) > 65536:
        return "SSH_DIAGNOSTIC_INVALID", False
    lowered = stderr.lower()
    for marker, code, transient in SSH_FAILURE_MARKERS:
        if marker in lowered:
            return code, transient
    return "SSH_FAILURE_UNCLASSIFIED", False


def identity(value: dict[str, Any]) -> str:
    require(
        value.get("id") == INSTANCE_ID
        and value.get("name") == INSTANCE
        and value.get("zone") == f"{BASE}/zones/{ZONE}"
        and value.get("selfLink") == RESOURCE,
        "RESOURCE_IDENTITY_MISMATCH",
    )
    state = value.get("status")
    require(
        state in {"TERMINATED", "RUNNING", "PROVISIONING", "STAGING", "STOPPING"},
        "RESOURCE_STATE_UNKNOWN",
    )
    return str(state)


class GCloud:
    """Resource identifiers are constants, never supplied by document/config text."""

    provenance = "GCP_ADMINISTRATIVE"

    def __init__(self, commands: Commands | None = None) -> None:
        self.commands = commands or Commands()

    def command(self, group: str, action: str, name: str) -> list[str]:
        return [
            "gcloud",
            "compute",
            group,
            action,
            name,
            f"--project={PROJECT}",
            f"--zone={ZONE}",
            "--quiet",
            "--format=json",
        ]

    def describe(self, timeout: float) -> dict[str, Any]:
        value = self.commands.run(self.command("instances", "describe", INSTANCE), timeout)
        identity(value)
        return value

    def change(self, action: str, timeout: float) -> dict[str, Any]:
        require(action in {"start", "stop"}, "OPERATION_FORBIDDEN")
        # Recheck ID immediately before each mutation; never stop a replacement VM.
        self.describe(timeout / 2)
        result = self.commands.run(
            self.command("instances", action, INSTANCE) + ["--async"], timeout / 2
        )
        if "items" in result:
            require(len(result["items"]) == 1, "OPERATION_RESPONSE_INVALID")
            result = result["items"][0]
        require(
            result.get("targetLink") == RESOURCE and str(result.get("targetId")) == INSTANCE_ID,
            "OPERATION_TARGET_MISMATCH",
        )
        return {"name": result.get("name"), "status": result.get("status")}

    def firewall(self, timeout: float) -> dict[str, Any]:
        # Full project firewall policy is approved prospectively; no inferred rule coverage.
        return self.commands.run(
            [
                "gcloud",
                "compute",
                "firewall-rules",
                "list",
                f"--project={PROJECT}",
                "--format=json",
                "--quiet",
            ],
            timeout,
        )

    def ssh(self, key: Path) -> list[str]:
        return [
            "gcloud",
            "compute",
            "ssh",
            INSTANCE,
            f"--project={PROJECT}",
            f"--zone={ZONE}",
            "--tunnel-through-iap",
            "--quiet",
            f"--ssh-key-file={key}",
            "--strict-host-key-checking=yes",
            "--ssh-flag=-oBatchMode=yes",
            "--ssh-flag=-oConnectTimeout=10",
        ]


def stop_confirm(
    cloud: GCloud,
    deadline: datetime,
    *,
    timeout: float = 10,
    poll_seconds: float = 1,
    allow_initial_terminated: bool = True,
) -> tuple[str, dict[str, Any]]:
    """One stop per invocation; repeated invocations are safe after uncertain replies.

    Deadline is both wall-clock and monotonic. API acceptance alone is never success.
    """
    end = time.monotonic() + max(0, (deadline - utc()).total_seconds())
    requested = False
    active_seen = allow_initial_terminated
    evidence: dict[str, Any] = {
        "resource": RESOURCE,
        "id": INSTANCE_ID,
        "provenance": cloud.provenance,
        "state": "UNKNOWN",
    }
    while (remaining := min(end - time.monotonic(), (deadline - utc()).total_seconds())) > 0:
        try:
            value = cloud.describe(min(timeout, remaining))
            state = identity(value)
            evidence.update(state=state, observed_at=utc().isoformat())
            if state == "TERMINATED" and active_seen:
                return "TERMINATED", evidence
            if state != "TERMINATED":
                active_seen = True
            if not requested and state not in {"STOPPING", "TERMINATED"}:
                requested = True
                try:
                    cloud.change("stop", min(timeout, max(0.01, end - time.monotonic())))
                except Exception:
                    # Ambiguous stop response: independently query state, never infer success.
                    evidence["stop_response"] = "UNCONFIRMED"
        except Exception:
            evidence["read_error"] = "ADMIN_QUERY_FAILED"
        time.sleep(min(poll_seconds, max(0, end - time.monotonic())))
    evidence["checked_at"] = utc().isoformat()
    return "SHUTDOWN_UNCONFIRMED", evidence
