"""Concrete, fail-closed S43-P maintenance adapter and entrypoint core."""

from __future__ import annotations

import argparse
import json
import os
import shlex
import subprocess
import sys
import time
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable, Protocol, cast

from s37_gcp.config import MODEL_SHA256, RUNTIME_COMMIT
from s39_p import storage
from s41_p.contracts import BINARY_SHA256, require
from s42_p.cloud import (
    INSTANCE_ID,
    RESOURCE,
    GCloud,
    firewall_fingerprint,
    identity,
    stop_confirm,
    terminate,
    utc,
)
from s42_p.control import guest_probe_command

from aries.classification.contracts import digest, instant_from_json
from aries.contracts import ContractError
from aries.extraction.workflow import file_hash
from aries.preprocessing.contracts import fingerprint

from .maintenance import AppendOnlyEventLog, MaintenanceOrchestrator
from .safety import (
    AdministrativeShutdownGuard,
    ShutdownPlan,
    guest_timer_expectation,
    termination_timestamp_present,
    validate_authorization,
    validate_maintenance_window,
)

MIN_EXECUTION_SECONDS = 300
COMMAND_SECONDS = 15.0
PROBE_SECONDS = 180.0
WATCHDOG_READY_SECONDS = 5.0
SUPPORTED_DOSSIERS = {
    "s43-protected-maintenance-advance-dossier-v1",
    "s43-protected-maintenance-recovery-dossier-v2",
}
REQUIRED_SOFTWARE = {
    "extensions/s42_p/cloud.py",
    "extensions/s42_p/control.py",
    "extensions/s42_p/guest.py",
    "extensions/s42_p/watchdog.py",
    "extensions/s41_p/contracts.py",
    "extensions/s43_p/maintenance.py",
    "extensions/s43_p/operational.py",
    "extensions/s43_p/safety.py",
    "experimental/s37_gcp/config.py",
    "aries-gcp-endpoint/guest/install_s43_safety.sh",
    "aries-gcp-endpoint/guest/systemd/aries-session-stop.service",
    "aries-gcp-endpoint/guest/systemd/aries-session-stop.timer",
}


class WatchdogBoundary(Protocol):
    def arm(self, lease: dict[str, Any]) -> None: ...

    def alive(self) -> bool: ...

    def claim_start(self) -> None: ...

    def complete(self) -> None: ...

    def close_prestart(self) -> None: ...


class LocalWatchdog:
    """Run the existing detached S42 watchdog for one maintenance session."""

    def __init__(self, directory: Path) -> None:
        self.directory = storage.private(directory / "watchdog")
        self.process: subprocess.Popen[bytes] | None = None
        self.lease_sha256: str | None = None

    def arm(self, lease: dict[str, Any]) -> None:
        require(self.process is None and self.lease_sha256 is None, "WATCHDOG_ALREADY_ARMED")
        storage.create(self.directory)
        storage.save(self.directory / "lease.json", lease)
        self.lease_sha256 = fingerprint(lease)
        root = Path(__file__).resolve().parents[2]
        environment = dict(os.environ)
        environment["PYTHONPATH"] = os.pathsep.join(
            str(root / name) for name in ("src", "extensions", "experimental")
        )
        self.process = subprocess.Popen(
            [sys.executable, "-m", "s42_p.watchdog", str(self.directory), self.lease_sha256],
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            start_new_session=True,
            env=environment,
        )
        limit = time.monotonic() + WATCHDOG_READY_SECONDS
        while time.monotonic() < limit and self.process.poll() is None:
            ready = self.directory / "watchdog-ready.json"
            if ready.exists():
                value = storage.unseal(ready)
                require(value.get("lease_sha256") == self.lease_sha256, "WATCHDOG_ACK_INVALID")
                return
            time.sleep(0.05)
        self.close_prestart()
        raise ContractError("WATCHDOG_NOT_ARMED")

    def alive(self) -> bool:
        return self.process is not None and self.process.poll() is None

    def claim_start(self) -> None:
        require(self.lease_sha256 is not None, "WATCHDOG_NOT_ARMED")
        storage.save(
            self.directory / "start-intent.json",
            {"lease_sha256": self.lease_sha256, "at": utc().isoformat()},
        )

    def complete(self) -> None:
        require(self.lease_sha256 is not None, "WATCHDOG_NOT_ARMED")
        target = self.directory / "done.json"
        if not target.exists():
            storage.save(
                target,
                {"lease_sha256": self.lease_sha256, "confirmed_at": utc().isoformat()},
            )
        self._finish()

    def close_prestart(self) -> None:
        self._finish()

    def _finish(self) -> None:
        if self.process is not None:
            try:
                self.process.wait(timeout=1)
            except subprocess.TimeoutExpired:
                terminate(self.process)
            self.process = None


@dataclass(frozen=True)
class OperationalInputs:
    directory: Path
    dossier: dict[str, Any]
    dossier_sha256: str
    plan: ShutdownPlan
    authorization_path: Path
    ssh_key_path: Path
    firewall_sha256: str
    success_deadline: datetime
    maximum_vm_seconds: int
    maximum_cost_usd: float


def _load_inputs(directory: Path, *, require_authorization: bool) -> OperationalInputs:
    directory = storage.private(directory)
    require(
        directory.is_dir() and directory.parent == (Path.cwd() / "data").resolve(),
        "MAINTENANCE_DIRECTORY_INVALID",
    )
    dossier = storage.unseal(directory / "dossier.json")
    require(
        dossier.get("schema") in SUPPORTED_DOSSIERS and dossier.get("session_id") == directory.name,
        "MAINTENANCE_DOSSIER_INVALID",
    )
    plan = ShutdownPlan(**storage.unseal(directory / "shutdown-plan.json"))
    plan_sha256 = dossier.get("shutdown_plan_sha256")
    if plan_sha256 is None:
        plan_sha256 = dossier.get("scheduling_transition", {}).get("new_shutdown_plan_sha256")
    require(plan_sha256 == plan.sha256, "SHUTDOWN_PLAN_HASH_MISMATCH")
    bounds = dossier.get("bounds")
    budget = dossier.get("budget")
    ssh = dossier.get("ssh_iap")
    software_container = dossier.get("software")
    software = software_container.get("files") if isinstance(software_container, dict) else None
    require(
        isinstance(bounds, dict)
        and isinstance(budget, dict)
        and isinstance(ssh, dict)
        and isinstance(software, dict),
        "MAINTENANCE_DOSSIER_INVALID",
    )
    bounds = cast(dict[str, Any], bounds)
    budget = cast(dict[str, Any], budget)
    ssh = cast(dict[str, Any], ssh)
    software = cast(dict[str, Any], software)
    require(REQUIRED_SOFTWARE.issubset(software), "OPERATIONAL_SOFTWARE_INCOMPLETE")
    require(
        all(
            isinstance(path, str)
            and isinstance(expected, str)
            and file_hash(Path(path)) == expected
            for path, expected in software.items()
        ),
        "OPERATIONAL_SOFTWARE_CHANGED",
    )
    maximum_vm_seconds = bounds.get("maximum_vm_seconds")
    maximum_cost_usd = budget.get("maximum_cost_usd")
    firewall_sha256 = ssh.get("firewall_sha256")
    require(type(maximum_vm_seconds) is int, "MAINTENANCE_WINDOW_INVALID")
    require(
        isinstance(maximum_cost_usd, (int, float))
        and not isinstance(maximum_cost_usd, bool)
        and maximum_cost_usd > 0,
        "MAINTENANCE_BUDGET_INVALID",
    )
    maximum_vm_seconds = cast(int, maximum_vm_seconds)
    maximum_cost_usd = cast(float, maximum_cost_usd)
    require(isinstance(firewall_sha256, str), "FIREWALL_EVIDENCE_REQUIRED")
    firewall_sha256 = cast(str, firewall_sha256)
    digest(firewall_sha256)
    validate_maintenance_window(plan, maximum_vm_seconds)
    success_deadline = instant_from_json(bounds["operational_ceiling_utc"])
    require(
        success_deadline > instant_from_json(plan.termination_time_utc),
        "MAINTENANCE_DEADLINE_INVALID",
    )
    authorization_path = directory / "shutdown-authorization.json"
    require(
        not require_authorization or authorization_path.is_file(),
        "MAINTENANCE_AUTHORIZATION_MISSING",
    )
    return OperationalInputs(
        directory,
        dossier,
        fingerprint(dossier),
        plan,
        authorization_path,
        Path(ssh["ssh_key_path"]),
        firewall_sha256,
        success_deadline,
        maximum_vm_seconds,
        float(maximum_cost_usd),
    )


class GcpMaintenancePort:
    """Concrete adapter from MaintenancePort to existing S42/S43 boundaries."""

    def __init__(
        self,
        inputs: OperationalInputs,
        *,
        cloud: GCloud | None = None,
        watchdog: WatchdogBoundary | None = None,
        now: Callable[[], datetime] = utc,
        command_seconds: float = COMMAND_SECONDS,
        probe_seconds: float = PROBE_SECONDS,
    ) -> None:
        require(
            command_seconds > 0 and 0 < probe_seconds <= PROBE_SECONDS,
            "COMMAND_DEADLINE",
        )
        self.inputs = inputs
        self.plan = inputs.plan
        self.cloud = cloud or GCloud()
        self.guard = AdministrativeShutdownGuard(self.cloud)
        self.watchdog = watchdog or LocalWatchdog(inputs.directory)
        self.now = now
        self.command_seconds = command_seconds
        self.probe_seconds = probe_seconds
        self.prepared = False
        self.claimed = False
        self.active_seen = False

    def _authorization(self) -> dict[str, Any]:
        value = storage.unseal(self.inputs.authorization_path)
        validate_authorization(value, self.plan, self.now())
        require(
            float(value["maximum_cost_usd"]) == self.inputs.maximum_cost_usd,
            "MAINTENANCE_BUDGET_MISMATCH",
        )
        return value

    def authorization_valid(self) -> bool:
        try:
            self._authorization()
            return True
        except (ContractError, OSError, ValueError, TypeError):
            return False

    def pre_execution_gate(self) -> None:
        """Reject unsafe timing, concurrency or baseline before the first mutation."""
        require(self.authorization_valid(), "MAINTENANCE_AUTHORIZATION_INVALID")
        current = self.now().astimezone(timezone.utc)
        start = instant_from_json(self.plan.start_not_before_utc)
        stop = instant_from_json(self.plan.planned_stop_utc)
        require(current >= start, "SESSION_START_NOT_YET_AUTHORIZED")
        require(
            (stop - current).total_seconds() >= MIN_EXECUTION_SECONDS,
            "MAINTENANCE_RESERVE_INSUFFICIENT",
        )
        require(not self.cloud.operations(self.command_seconds), "CONCURRENT_OPERATION")
        require(
            firewall_fingerprint(self.cloud.firewall(self.command_seconds))
            == self.inputs.firewall_sha256,
            "FIREWALL_CHANGED",
        )
        authorization = self._authorization()
        current_value = self.cloud.describe(self.command_seconds)
        self.guard.application_command(current_value, self.plan, authorization, self.now())

    def apply_scheduling(self) -> None:
        authorization = self._authorization()
        require(not self.cloud.operations(self.command_seconds), "CONCURRENT_OPERATION")
        current = self.cloud.describe(self.command_seconds)
        command = self.guard.application_command(current, self.plan, authorization, self.now())
        try:
            self.cloud.commands.run(command, self.command_seconds)
        except ContractError:
            # A failed client response may still follow an accepted provider mutation.
            # The independent readback is authoritative; no blind mutation retry occurs.
            configured = self.cloud.describe(self.command_seconds)
            self.guard.verify_configured(configured, self.plan)
            return
        self.guard.verify_configured(self.cloud.describe(self.command_seconds), self.plan)

    def prepare(self) -> None:
        require(self.authorization_valid(), "MAINTENANCE_AUTHORIZATION_INVALID")
        current = self.now().astimezone(timezone.utc)
        require(
            current >= instant_from_json(self.plan.start_not_before_utc),
            "SESSION_START_NOT_YET_AUTHORIZED",
        )
        require(not self.cloud.operations(self.command_seconds), "CONCURRENT_OPERATION")
        self.guard.verify_configured(self.cloud.describe(self.command_seconds), self.plan)
        key = self.inputs.ssh_key_path
        require(
            key.is_file() and not key.is_symlink() and key.stat().st_mode & 0o077 == 0,
            "SSH_KEY_REQUIRED",
        )
        lease = {
            "resource": RESOURCE,
            "instance_id": INSTANCE_ID,
            "provenance": self.cloud.provenance,
            "config_sha256": fingerprint(
                {
                    "dossier_sha256": self.inputs.dossier_sha256,
                    "plan_sha256": self.plan.sha256,
                    "authorization_sha256": fingerprint(self._authorization()),
                }
            ),
            # The main orchestrator stops by planned_stop. The independent local
            # watchdog is the later fallback aligned with the GCE termination time.
            "stop_at": self.plan.termination_time_utc,
            "finish_at": self.inputs.success_deadline.isoformat(),
        }
        self.watchdog.arm(lease)
        self.prepared = True

    def watchdog_alive(self) -> bool:
        return self.prepared and self.watchdog.alive()

    def start(self) -> str:
        require(self.prepared and not self.claimed, "START_NOT_PREPARED")
        require(
            self.now() >= instant_from_json(self.plan.start_not_before_utc),
            "SESSION_START_NOT_YET_AUTHORIZED",
        )
        self.guard.verify_configured(self.cloud.describe(self.command_seconds), self.plan)
        self.watchdog.claim_start()
        self.claimed = True
        result = self.cloud.change("start", self.command_seconds)
        state = result.get("status")
        return state if isinstance(state, str) and state.isupper() else "ACCEPTED"

    def describe_state(self) -> str:
        state = identity(self.cloud.describe(self.command_seconds))
        if state != "TERMINATED":
            self.active_seen = True
        return state

    def administrative_readiness(self, observation: int) -> tuple[bool, bool, str]:
        require(observation > 0, "ADMINISTRATIVE_OBSERVATION_INVALID")
        value = self.cloud.describe(self.command_seconds)
        try:
            self.guard.verify_configured(value, self.plan, running=True)
        except ContractError as error:
            code = str(error)
            if code in {
                "TERMINATION_TIMESTAMP_NOT_OBSERVED",
                "TERMINATION_TIMESTAMP_INVALID",
                "TERMINATION_TIMESTAMP_MISMATCH",
            }:
                return False, termination_timestamp_present(value), code
            raise
        return True, True, "VERIFIED"

    def ssh_readiness(self, attempt: int) -> tuple[bool, str, bool]:
        require(attempt > 0, "SSH_ATTEMPT_INVALID")
        return self.cloud.commands.status(
            self.cloud.ssh(self.inputs.ssh_key_path)
            + ["--command=" + shlex.join(["sudo", "-n", "/usr/bin/true"])],
            self.command_seconds,
        )

    def _status(self, command: list[str], code: str) -> None:
        ready, _, _ = self.cloud.commands.status(command, self.command_seconds)
        require(ready, code)

    def install_and_attest_timer(self) -> dict[str, Any]:
        require(self.authorization_valid(), "MAINTENANCE_AUTHORIZATION_INVALID")
        require(self.watchdog_alive(), "WATCHDOG_LOST")
        expected = guest_timer_expectation()
        root = Path(__file__).resolve().parents[2]
        guest = root / "aries-gcp-endpoint" / "guest"
        script = guest / "install_s43_safety.sh"
        units = guest / "systemd"
        require(
            file_hash(units / expected.timer_name) == expected.timer_sha256
            and file_hash(units / expected.service_name) == expected.service_sha256,
            "GUEST_TIMER_ARTIFACT_MISMATCH",
        )
        remote = f"/tmp/aries-s43-maintenance-{self.plan.sha256[:16]}"
        ssh = self.cloud.ssh(self.inputs.ssh_key_path)
        self._status(
            ssh
            + [
                "--command="
                + shlex.join(
                    [
                        "/usr/bin/install",
                        "-d",
                        "-m",
                        "0700",
                        "--",
                        remote,
                        remote + "/systemd",
                    ]
                )
            ],
            "GUEST_STAGING_FAILED",
        )
        self._status(
            self.cloud.scp(
                self.inputs.ssh_key_path,
                [script],
                f"aries-llm-dev:{remote}/",
                recurse=False,
            ),
            "GUEST_TIMER_TRANSFER_FAILED",
        )
        self._status(
            self.cloud.scp(
                self.inputs.ssh_key_path,
                [units],
                f"aries-llm-dev:{remote}/",
                recurse=True,
            ),
            "GUEST_TIMER_TRANSFER_FAILED",
        )
        self._status(
            ssh
            + [
                "--command="
                + shlex.join(["sudo", "-n", "/bin/bash", "--", remote + "/install_s43_safety.sh"])
            ],
            "GUEST_TIMER_INSTALL_FAILED",
        )
        result = self.cloud.commands.run(
            ssh + ["--command=" + guest_probe_command(True, self.plan.guest_timer)],
            self.probe_seconds,
        )
        require(
            result.get("safe") is True
            and result.get("model_size") == 12_109_566_624
            and result.get("model_sha256") == MODEL_SHA256
            and result.get("runtime_commit") == RUNTIME_COMMIT
            and result.get("binary_sha256") == BINARY_SHA256
            and result.get("loaded_binary_sha256") == BINARY_SHA256,
            "GUEST_IDENTITY_MISMATCH",
        )
        return result

    def shutdown(self) -> str:
        if not self.claimed:
            self.watchdog.close_prestart()
            return "TERMINATED"
        state, _ = stop_confirm(
            self.cloud,
            self.inputs.success_deadline,
            timeout=self.command_seconds,
            allow_initial_terminated=self.active_seen,
        )
        if state == "TERMINATED":
            self.watchdog.complete()
        return state

    def close_prestart(self) -> None:
        if not self.claimed:
            self.watchdog.close_prestart()


def prepare_maintenance(directory: Path) -> dict[str, Any]:
    inputs = _load_inputs(directory, require_authorization=False)
    return {
        "schema": "s43-maintenance-preparation-v1",
        "status": "READY_FOR_HASH_BOUND_AUTHORIZATION",
        "session_id": inputs.directory.name,
        "dossier_sha256": inputs.dossier_sha256,
        "shutdown_plan_sha256": inputs.plan.sha256,
        "cloud_operations": 0,
        "generation_calls": 0,
    }


def execute_maintenance(
    directory: Path,
    *,
    enable_live: bool = False,
    cloud: GCloud | None = None,
    watchdog: WatchdogBoundary | None = None,
    now: Callable[[], datetime] = utc,
    sleep: Callable[[float], None] = time.sleep,
) -> dict[str, Any]:
    require(enable_live is True, "LIVE_MAINTENANCE_DISABLED_BY_DEFAULT")
    inputs = _load_inputs(directory, require_authorization=True)
    port = GcpMaintenancePort(inputs, cloud=cloud, watchdog=watchdog, now=now)
    try:
        port.pre_execution_gate()
        port.apply_scheduling()
        port.prepare()
        result = MaintenanceOrchestrator(
            port,
            AppendOnlyEventLog(inputs.directory, inputs.directory.name),
            deadline_utc=instant_from_json(inputs.plan.planned_stop_utc),
            timer_expectation=guest_timer_expectation(),
            now=now,
            sleep=sleep,
        ).run()
        storage.save(inputs.directory / "maintenance-result.json", result)
        return result
    finally:
        port.close_prestart()


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="Governed S43-P protected maintenance")
    parser.add_argument("session_directory", type=Path)
    parser.add_argument("--execute-live", action="store_true")
    arguments = parser.parse_args(argv)
    try:
        result = (
            execute_maintenance(arguments.session_directory, enable_live=True)
            if arguments.execute_live
            else prepare_maintenance(arguments.session_directory)
        )
        print(json.dumps(result, sort_keys=True))
    except Exception as error:
        code = str(error)
        if not code.isupper() or any(character.isspace() for character in code):
            code = "MAINTENANCE_FAILED"
        print(json.dumps({"status": "FAILED", "code": code}, sort_keys=True))
        raise SystemExit(1) from None
