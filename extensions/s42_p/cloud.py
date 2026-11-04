"""Small bounded gcloud boundary; no shell, provisioning or generation commands."""

import base64
import binascii
import os
import signal
import stat
import subprocess
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path
from threading import Thread
from typing import Any, BinaryIO, cast

from s37_gcp.transport import strict_json
from s41_p.contracts import require

from aries.contracts import ContractError
from aries.preprocessing.contracts import fingerprint

PROJECT = "aries-llm"
ZONE = "us-central1-a"
INSTANCE = "aries-llm-dev"
INSTANCE_ID = "6304499999093095626"
BASE = f"https://www.googleapis.com/compute/v1/projects/{PROJECT}"
RESOURCE = f"{BASE}/zones/{ZONE}/instances/{INSTANCE}"

SSH_FAILURE_MARKERS = (
    (b"public key was not found", "SSH_PUBLIC_KEY_REQUIRED", False),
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

SSH_DIAGNOSTIC_LIMIT = 65536
SSH_MARKER_TAIL = max(len(marker) for marker, _, _ in SSH_FAILURE_MARKERS) - 1
_CAPTURE_ATTRIBUTE = "_aries_stderr_capture"
SSH_PRIVATE_KEY_MAX_BYTES = 65536
SSH_PUBLIC_KEY_MAX_BYTES = 16384
SSH_KEYGEN_TIMEOUT_SECONDS = 5.0


def _read_key_file(path: Path, *, public: bool) -> bytes:
    """Read one bounded regular key file without following symlinks."""
    code = "SSH_PUBLIC_KEY_REQUIRED" if public else "SSH_KEY_REQUIRED"
    maximum = SSH_PUBLIC_KEY_MAX_BYTES if public else SSH_PRIVATE_KEY_MAX_BYTES
    flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0)
    try:
        descriptor = os.open(path, flags)
    except OSError:
        raise ContractError(code) from None
    try:
        metadata = os.fstat(descriptor)
        require(stat.S_ISREG(metadata.st_mode), code)
        if public:
            require(metadata.st_mode & 0o022 == 0, code)
        else:
            require(metadata.st_mode & 0o077 == 0, code)
        require(0 < metadata.st_size <= maximum, code)
        with os.fdopen(descriptor, "rb", closefd=False) as stream:
            value = stream.read(maximum + 1)
        require(0 < len(value) <= maximum and len(value) == metadata.st_size, code)
        return value
    except OSError:
        raise ContractError(code) from None
    finally:
        os.close(descriptor)


def _public_key_identity(value: bytes) -> tuple[str, str]:
    """Return algorithm/material only; comments are deliberately excluded."""
    try:
        lines = [line for line in value.decode("ascii").splitlines() if line.strip()]
        require(len(lines) == 1, "SSH_KEYPAIR_MISMATCH")
        fields = lines[0].split()
        require(len(fields) >= 2, "SSH_KEYPAIR_MISMATCH")
        algorithm, material = fields[:2]
        decoded = base64.b64decode(material, validate=True)
        require(len(decoded) >= 4, "SSH_KEYPAIR_MISMATCH")
        size = int.from_bytes(decoded[:4], "big")
        require(0 < size <= len(decoded) - 4, "SSH_KEYPAIR_MISMATCH")
        embedded = decoded[4 : 4 + size].decode("ascii")
        require(embedded == algorithm, "SSH_KEYPAIR_MISMATCH")
        return algorithm, material
    except (UnicodeDecodeError, binascii.Error, ValueError):
        raise ContractError("SSH_KEYPAIR_MISMATCH") from None


def validate_ssh_keypair(private_key: Path) -> str:
    """Validate a complete non-interactive OpenSSH pair and return its public identity hash."""
    public_key = Path(str(private_key) + ".pub")
    private_before = _read_key_file(private_key, public=False)
    public_before = _read_key_file(public_key, public=True)
    expected = _public_key_identity(public_before)
    environment = dict(os.environ)
    environment["SSH_ASKPASS_REQUIRE"] = "never"
    try:
        process = subprocess.run(
            ["ssh-keygen", "-y", "-P", "", "-f", str(private_key)],
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            timeout=SSH_KEYGEN_TIMEOUT_SECONDS,
            check=False,
            env=environment,
        )
    except (OSError, subprocess.SubprocessError):
        raise ContractError("SSH_KEYPAIR_MISMATCH") from None
    require(
        process.returncode == 0 and len(process.stdout) <= SSH_PUBLIC_KEY_MAX_BYTES,
        "SSH_KEYPAIR_MISMATCH",
    )
    derived = _public_key_identity(process.stdout)
    require(derived == expected, "SSH_KEYPAIR_MISMATCH")
    # Detect local replacement while ssh-keygen was deriving the public identity.
    require(
        _read_key_file(private_key, public=False) == private_before
        and _read_key_file(public_key, public=True) == public_before,
        "SSH_KEYPAIR_MISMATCH",
    )
    return fingerprint({"algorithm": expected[0], "material": expected[1]})


def firewall_fingerprint(value: object) -> str:
    """Fingerprint the complete, non-empty policy independent of response shape/order."""
    if isinstance(value, dict):
        require(set(value) == {"items"}, "FIREWALL_POLICY_INVALID")
        rules = value["items"]
    else:
        rules = value
    require(isinstance(rules, list) and bool(rules), "FIREWALL_POLICY_EMPTY")
    require(all(isinstance(rule, dict) for rule in rules), "FIREWALL_POLICY_INVALID")
    return fingerprint({"items": sorted(rules, key=fingerprint)})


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


class StderrCapture:
    """Continuously drain SSH stderr and retain only bounded marker state."""

    def __init__(self, stream: BinaryIO) -> None:
        self.stream = stream
        self.bytes_seen = 0
        self.overflow = False
        self.read_error = False
        self.matches: set[tuple[str, bool]] = set()
        self.tail = b""
        self.thread = Thread(target=self._drain, name="aries-ssh-stderr", daemon=True)
        self.thread.start()

    def _drain(self) -> None:
        try:
            while chunk := self.stream.read(4096):
                self.bytes_seen += len(chunk)
                if self.bytes_seen > SSH_DIAGNOSTIC_LIMIT:
                    self.overflow = True
                window = (self.tail + chunk).lower()
                for marker, code, transient in SSH_FAILURE_MARKERS:
                    if marker in window:
                        self.matches.add((code, transient))
                self.tail = window[-SSH_MARKER_TAIL:]
        except (OSError, ValueError):
            self.read_error = True
        finally:
            self.tail = b""
            try:
                self.stream.close()
            except OSError:
                self.read_error = True

    def finish(self) -> tuple[str, bool]:
        self.thread.join(timeout=1)
        if self.thread.is_alive():
            try:
                self.stream.close()
            except OSError:
                pass
            self.thread.join(timeout=1)
        if self.thread.is_alive() or self.read_error:
            return "SSH_DIAGNOSTIC_UNAVAILABLE", False
        if self.overflow:
            return "SSH_DIAGNOSTIC_INVALID", False
        for _, code, transient in SSH_FAILURE_MARKERS:
            if (code, transient) in self.matches:
                return code, transient
        return "SSH_FAILURE_UNCLASSIFIED", False


def close_tunnel(process: subprocess.Popen[bytes]) -> None:
    """Terminate an owned SSH process group and finish its diagnostic drain."""
    try:
        terminate(process)
    finally:
        capture = getattr(process, _CAPTURE_ATTRIBUTE, None)
        if isinstance(capture, StderrCapture):
            capture.finish()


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
            process = subprocess.Popen(
                args,
                stdin=subprocess.DEVNULL,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.PIPE,
                start_new_session=True,
            )
            assert process.stderr is not None
            setattr(process, _CAPTURE_ATTRIBUTE, StderrCapture(cast(BinaryIO, process.stderr)))
            return process
        except OSError:
            raise ContractError("TUNNEL_UNAVAILABLE") from None

    def status(self, args: list[str], timeout: float) -> tuple[bool, str, bool]:
        """Run one bounded SSH/SCP command and expose only sanitized status."""
        require(timeout > 0, "COMMAND_DEADLINE")
        try:
            process = subprocess.Popen(
                args,
                stdin=subprocess.DEVNULL,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.PIPE,
                start_new_session=True,
            )
            assert process.stderr is not None
            capture = StderrCapture(cast(BinaryIO, process.stderr))
            try:
                process.wait(timeout=timeout)
            except subprocess.TimeoutExpired:
                terminate(process)
                capture.finish()
                return False, "SSH_CONNECTION_TIMEOUT", True
            if process.returncode == 0:
                code, _ = capture.finish()
                del code
                return True, "READY", False
            code, transient = capture.finish()
            return False, code, transient
        except OSError:
            raise ContractError("CLOUD_COMMAND_UNAVAILABLE_OR_TIMEOUT") from None


def tunnel_failure(process: subprocess.Popen[bytes]) -> tuple[str, bool]:
    """Classify a finished SSH attempt without persisting or returning raw stderr."""
    code, transient, _ = tunnel_diagnostic(process)
    return code, transient


def tunnel_diagnostic(process: subprocess.Popen[bytes]) -> tuple[str, bool, int | None]:
    """Return a sanitized category and numeric exit status, never stderr."""
    require(process.poll() is not None, "TUNNEL_STILL_RUNNING")
    returncode = process.returncode if type(process.returncode) is int else None
    capture = getattr(process, _CAPTURE_ATTRIBUTE, None)
    if not isinstance(capture, StderrCapture):
        return "SSH_DIAGNOSTIC_UNAVAILABLE", False, returncode
    code, transient = capture.finish()
    return code, transient, returncode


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

    def scp(self, key: Path, sources: list[Path], destination: str, *, recurse: bool) -> list[str]:
        """Build a strict IAP SCP command for fixed, locally verified artifacts."""
        require(
            bool(sources) and all(path.is_file() or path.is_dir() for path in sources),
            "SCP_SOURCE_INVALID",
        )
        require(
            destination.startswith(f"{INSTANCE}:/tmp/aries-s43-maintenance-"),
            "SCP_DESTINATION_INVALID",
        )
        command = [
            "gcloud",
            "compute",
            "scp",
            *(str(path) for path in sources),
            destination,
            f"--project={PROJECT}",
            f"--zone={ZONE}",
            "--tunnel-through-iap",
            "--quiet",
            f"--ssh-key-file={key}",
            "--strict-host-key-checking=yes",
            "--scp-flag=-oBatchMode=yes",
            "--scp-flag=-oConnectTimeout=10",
        ]
        if recurse:
            command.append("--recurse")
        return command

    def operations(self, timeout: float) -> list[dict[str, Any]]:
        """Return unfinished zonal operations for the fixed project and zone."""
        value = self.commands.run(
            [
                "gcloud",
                "compute",
                "operations",
                "list",
                f"--project={PROJECT}",
                f"--filter=zone:({ZONE}) AND status!=DONE",
                "--quiet",
                "--format=json",
            ],
            timeout,
        )
        items = value.get("items", [])
        require(
            isinstance(items, list) and all(isinstance(item, dict) for item in items),
            "CLOUD_RESPONSE_INVALID",
        )
        return [dict(item) for item in items]

    def scheduling_command(self, termination_time_utc: str, action: str) -> list[str]:
        """Return the only allowed prospective scheduling mutation; do not execute it."""
        require(action == "STOP", "TERMINATION_ACTION_FORBIDDEN")
        try:
            deadline = datetime.fromisoformat(termination_time_utc.replace("Z", "+00:00"))
        except ValueError:
            raise ContractError("TERMINATION_TIME_INVALID") from None
        require(deadline.utcoffset() == timedelta(0), "UTC_REQUIRED")
        return self.command("instances", "set-scheduling", INSTANCE) + [
            f"--termination-time={deadline.astimezone(timezone.utc).isoformat()}",
            "--instance-termination-action=STOP",
        ]

    def clear_scheduling_command(self) -> list[str]:
        """Return rollback command; caller must first prove TERMINATED and ownership."""
        return self.command("instances", "set-scheduling", INSTANCE) + [
            "--clear-termination-time",
            "--clear-instance-termination-action",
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
            if utc() >= deadline or time.monotonic() >= end:
                evidence["late_observation"] = True
                break
            if state == "TERMINATED" and active_seen:
                return "TERMINATED", evidence
            if state != "TERMINATED":
                active_seen = True
            if not requested and state not in {"STOPPING", "TERMINATED"}:
                requested = True
                try:
                    evidence["stop_requested_at"] = utc().isoformat()
                    cloud.change("stop", min(timeout, max(0.01, end - time.monotonic())))
                    evidence["stop_response"] = "ACCEPTED_NOT_TERMINATED"
                except Exception:
                    # Ambiguous stop response: independently query state, never infer success.
                    evidence["stop_response"] = "UNCONFIRMED"
        except Exception:
            evidence["read_error"] = "ADMIN_QUERY_FAILED"
        time.sleep(min(poll_seconds, max(0, end - time.monotonic())))
    evidence["checked_at"] = utc().isoformat()
    return "SHUTDOWN_UNCONFIRMED", evidence
