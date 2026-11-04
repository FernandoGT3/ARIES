"""Concrete SessionControl using existing gcloud operations and S37 readiness."""

import json
import os
import shlex
import subprocess
import sys
import time
import uuid
from dataclasses import asdict, dataclass
from datetime import datetime, timedelta
from pathlib import Path
from threading import Event
from typing import Any

from s37_gcp.config import MODEL_SHA256, RUNTIME_COMMIT, InferenceError, Settings
from s37_gcp.transport import HttpTransport, readiness
from s37_gcp_v2.protocol import configuration_id
from s39_p import storage
from s41_p import plan
from s41_p.contracts import BINARY_SHA256, ENVIRONMENT, Limits, Observation, number, require
from s41_p.diagnostics import failure as safe_failure
from s41_p.workflow import approval

from aries.classification.contracts import digest, instant_from_json
from aries.contracts import ContractError
from aries.extraction.workflow import file_hash
from aries.preprocessing.contracts import fingerprint

from .cloud import (
    BASE,
    INSTANCE_ID,
    RESOURCE,
    ZONE,
    GCloud,
    close_tunnel,
    firewall_fingerprint,
    identity,
    stop_confirm,
    terminate,
    tunnel_diagnostic,
    utc,
    validate_ssh_keypair,
)
from .watchdog import build_lease, validate_lease


def guest_probe_command(full: bool, timer_expectation: dict[str, Any] | None = None) -> str:
    """Build the fixed read-only guest probe used by operational adapters."""
    code = Path(__file__).with_name("guest.py").read_text()
    arguments = ["full" if full else "quick"]
    if timer_expectation is not None:
        arguments.append(json.dumps(timer_expectation, sort_keys=True, separators=(",", ":")))
    return (
        "sudo -n python3 -c "
        + shlex.quote(code)
        + " "
        + " ".join(shlex.quote(value) for value in arguments)
    )


def software() -> dict[str, str]:
    return {p.name: file_hash(p) for p in sorted(Path(__file__).parent.glob("*.py"))}


def validate_live_credentials(config: "Config") -> str | None:
    """Validate only LIVE local credentials, before any administrative request."""
    if config.mode != "LIVE":
        return None
    HttpTransport(Settings(), Path(config.api_key_path))
    return validate_ssh_keypair(Path(config.ssh_key_path))


@dataclass(frozen=True)
class Config:
    """All operational choices are mandatory and bound to a separate approval."""

    plan_directory: str
    plan_sha256: str
    authorization_path: str
    mode: str
    resource: str
    instance_id: str
    firewall_sha256: str
    prompt_tokens: tuple[int, ...]
    cost_bound_usd: float
    cost_evidence: str
    permissions_evidence: str
    guest_history_evidence: str
    command_seconds: float
    boot_seconds: float
    probe_seconds: float
    minimum_available_bytes: int
    ssh_key_path: str
    api_key_path: str
    software: dict[str, str]
    local_port: int = 8080

    def validate(self) -> None:
        require(
            self.resource == RESOURCE and self.instance_id == INSTANCE_ID,
            "RESOURCE_IDENTITY_MISMATCH",
        )
        require(self.mode in {"LIVE", "SIMULATED"}, "MODE_MISMATCH")
        for sha in (self.plan_sha256, self.firewall_sha256):
            digest(sha)
        require(
            self.firewall_sha256 not in {fingerprint([]), fingerprint({"items": []})},
            "FIREWALL_BASELINE_EMPTY",
        )
        for n in (
            self.command_seconds,
            self.boot_seconds,
            self.probe_seconds,
            self.minimum_available_bytes,
            self.cost_bound_usd,
        ):
            number(n, positive=True)
        require(
            self.command_seconds <= 15 and self.boot_seconds <= 300 and self.probe_seconds <= 180,
            "OPERATION_TIMEOUT_LIMIT",
        )
        require(type(self.minimum_available_bytes) is int, "MEMORY_LIMIT")
        require(
            type(self.local_port) is int and 1024 <= self.local_port <= 65535,
            "LOCAL_PORT_INVALID",
        )
        require(self.software == software(), "OPERATIONAL_SOFTWARE_CHANGED")
        require(
            all(
                isinstance(s, str) and bool(s.strip())
                for s in (
                    self.cost_evidence,
                    self.permissions_evidence,
                    self.guest_history_evidence,
                )
            ),
            "OPERATIONAL_EVIDENCE_REQUIRED",
        )


class GcpSessionControl:
    def __init__(
        self,
        config: Config,
        operations_approval: Path,
        audit: Path,
        *,
        enable_mutations: bool = False,
        cloud: GCloud | None = None,
    ) -> None:
        config.validate()
        self.config, self.mode = config, config.mode
        self.ops_approval, self.audit = operations_approval, audit
        self.enabled, self.cloud = enable_mutations, cloud or GCloud()
        require(
            (self.mode == "LIVE") == (self.cloud.provenance == "GCP_ADMINISTRATIVE"),
            "CONTROL_PROVENANCE_MISMATCH",
        )
        self.tunnel: subprocess.Popen[bytes] | None = None
        self.watchdog: subprocess.Popen[bytes] | None = None
        self.lease: dict[str, Any] | None = None
        self.validated_watchdog_lease_sha256: str | None = None
        self.claimed = self.confirmed = False
        self.active_seen = False
        self.witness: list[int] | None = None
        self.stop_at = utc()
        self.finish_at = utc()
        self.monotonic_end = time.monotonic()
        self.checked_at = 0.0
        self.last_observation: Observation | None = None
        self.lifecycle_stage = "preflight"
        self.known_state = "UNKNOWN"
        self.lifecycle_events = 0
        self.first_failure: dict[str, Any] | None = None
        self.cleanup_failures: list[dict[str, str]] = []
        self.ssh_public_key_sha256: str | None = None

    def plan_authorization_gate(self) -> None:
        """Reopen the S41 authorization; diagnostic subclasses may narrow this gate."""
        approval(Path(self.config.authorization_path), self.config.plan_sha256, self.mode, utc())

    def gates(self) -> Limits:
        self.config.validate()
        value, docs = self.load_plan()
        require(
            fingerprint(value) == self.config.plan_sha256 and value["mode"] == self.mode,
            "PLAN_MISMATCH",
        )
        self.plan_authorization_gate()
        ops = storage.unseal(self.ops_approval)
        require(
            set(ops)
            == {
                "config_sha256",
                "approved_by",
                "reference",
                "expires_at",
                "revoked",
                "allow_start_stop",
            },
            "OPERATIONAL_APPROVAL_INVALID",
        )
        require(
            ops["config_sha256"] == fingerprint(asdict(self.config))
            and ops["revoked"] is False
            and ops["allow_start_stop"] is True
            and utc() < instant_from_json(ops["expires_at"])
            and all(
                isinstance(ops[k], str) and bool(ops[k].strip())
                for k in ("approved_by", "reference")
            ),
            "OPERATIONAL_APPROVAL_INVALID",
        )
        limits = Limits(**value["limits"])
        require(utc() < instant_from_json(limits.deadline_utc), "SESSION_DEADLINE")
        require(
            limits.session_seconds <= 3600 and 60 <= limits.shutdown_reserve_seconds <= 300,
            "OPERATIONAL_WINDOW_REQUIRED",
        )
        require(len(docs) == 3, "INPUT_COUNT")
        return limits

    def load_plan(self) -> tuple[dict[str, Any], list[Any]]:
        """Historical loader; prospective workloads explicitly narrow their own gate."""
        return plan.reopen(Path(self.config.plan_directory))

    def record(self, kind: str, value: dict[str, Any]) -> str:
        target = self.audit / f"{kind}-{uuid.uuid4().hex}.json"
        storage.save(
            target,
            {
                "at": utc().isoformat(),
                "resource": RESOURCE,
                "instance_id": INSTANCE_ID,
                "provenance": self.cloud.provenance,
                "config_sha256": fingerprint(asdict(self.config)),
                **value,
            },
        )
        return str(target)

    def observation(self, evidence: str, limits: Limits) -> Observation:
        result = Observation(
            self.mode,
            ENVIRONMENT,
            MODEL_SHA256,
            RUNTIME_COMMIT,
            BINARY_SHA256,
            configuration_id(Settings()),
            32768,
            self.config.prompt_tokens,
            self.config.cost_bound_usd,
            True,
            True,
            evidence,
        )
        result.validate(self.mode, 3, limits)
        return result

    def shape(self, value: dict[str, Any]) -> None:
        identity(value)
        require(
            value.get("machineType") == f"{BASE}/zones/{ZONE}/machineTypes/e2-standard-8"
            and not value.get("guestAccelerators")
            and not value.get("serviceAccounts")
            and isinstance(value.get("disks"), list)
            and bool(value["disks"])
            and all(d.get("type") == "PERSISTENT" for d in value["disks"]),
            "RESOURCE_CONFIGURATION_MISMATCH",
        )
        metadata = {x["key"]: x["value"] for x in value.get("metadata", {}).get("items", [])}
        require(metadata.get("enable-oslogin", "").upper() == "TRUE", "OSLOGIN_REQUIRED")

    def session_window(self, limits: Limits) -> tuple[datetime, datetime]:
        """Return the stop-request and final-confirmation instants.

        S42 keeps the historical S41 calculation by default. Prospective controls
        may override this hook when an independently approved outer plan is the
        source of truth for the absolute window.
        """
        finish_at = min(
            instant_from_json(limits.deadline_utc),
            utc() + timedelta(seconds=limits.session_seconds),
        )
        return finish_at - timedelta(seconds=limits.shutdown_reserve_seconds), finish_at

    def watchdog_window(self, stop_at: datetime, finish_at: datetime) -> tuple[datetime, datetime]:
        """Return the independent watchdog deadline and confirmation ceiling."""
        return stop_at, finish_at

    def watchdog_lease(self, stop_at: datetime, finish_at: datetime) -> dict[str, Any]:
        """Build the exact lease later persisted and passed to the watchdog."""
        watchdog_stop, watchdog_finish = self.watchdog_window(stop_at, finish_at)
        return build_lease(
            provenance=self.cloud.provenance,
            config_sha256=fingerprint(asdict(self.config)),
            plan_sha256=self.config.plan_sha256,
            stop_at=watchdog_stop,
            finish_at=watchdog_finish,
        )

    def _validate_audit_target(self) -> Path:
        """Validate a new private output without creating it or consuming a session."""
        target = storage.private(self.audit)
        protected = tuple(
            storage.private(path)
            for path in (Path(self.config.plan_directory), self.ops_approval.parent)
        )
        require(
            target.parent.is_dir()
            and not target.exists()
            and all(not target.is_relative_to(path) for path in protected),
            "OUTPUT_MUST_BE_NEW_AND_INDEPENDENT",
        )
        return target

    def _preflight_checks(
        self,
    ) -> tuple[Limits, dict[str, Any], datetime, datetime, dict[str, Any]]:
        """Run every deterministic/local/admin gate without writes or mutations."""
        require(self.enabled is True, "CLOUD_MUTATIONS_DISABLED")
        limits = self.gates()
        # Validate estimates before arming or opening; historical, not current guest observation.
        self.observation(self.config.guest_history_evidence, limits)
        self.ssh_public_key_sha256 = validate_live_credentials(self.config)
        value = self.cloud.describe(self.config.command_seconds)
        self.shape(value)
        require(identity(value) == "TERMINATED", "INSTANCE_MUST_BE_TERMINATED")
        require(
            firewall_fingerprint(self.cloud.firewall(self.config.command_seconds))
            == self.config.firewall_sha256,
            "FIREWALL_CHANGED",
        )
        self._validate_audit_target()
        stop_at, finish_at = self.session_window(limits)
        current = utc()
        require(current < stop_at < finish_at, "SESSION_DEADLINE")
        require(
            (stop_at - current).total_seconds() >= self.config.boot_seconds,
            "SESSION_RESERVE_INSUFFICIENT",
        )
        lease = self.watchdog_lease(stop_at, finish_at)
        return limits, value, stop_at, finish_at, lease

    def confirm_watchdog_lease_before_scheduling(self) -> None:
        """Rebuild and compare the frozen lease immediately before cloud mutation."""
        require(
            self.validated_watchdog_lease_sha256 is not None,
            "WATCHDOG_LEASE_NOT_PREFLIGHTED",
        )
        lease = self.watchdog_lease(self.stop_at, self.finish_at)
        require(
            self.validated_watchdog_lease_sha256 == fingerprint(lease),
            "WATCHDOG_LEASE_CHANGED_AFTER_PREFLIGHT",
        )

    def validate_watchdog_lease_for_arm(self) -> None:
        """Reject any divergence from the lease validated before scheduling."""
        assert self.lease is not None
        validate_lease(self.lease)
        require(
            self.validated_watchdog_lease_sha256 == fingerprint(self.lease),
            "WATCHDOG_LEASE_CHANGED_AFTER_PREFLIGHT",
        )

    def arm(self) -> None:
        self.validate_watchdog_lease_for_arm()
        assert self.lease is not None
        storage.save(self.audit / "lease.json", self.lease)
        root = Path(__file__).resolve().parents[2]
        env = dict(os.environ)
        env["PYTHONPATH"] = os.pathsep.join(
            str(root / p) for p in ("src", "extensions", "experimental")
        )
        self.watchdog = subprocess.Popen(
            [sys.executable, "-m", "s42_p.watchdog", str(self.audit), fingerprint(self.lease)],
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            start_new_session=True,
            env=env,
        )
        limit = time.monotonic() + 5
        while time.monotonic() < limit and self.watchdog.poll() is None:
            if (self.audit / "watchdog-ready.json").exists():
                value = storage.unseal(self.audit / "watchdog-ready.json")
                require(value["lease_sha256"] == fingerprint(self.lease), "WATCHDOG_ACK_INVALID")
                return
            time.sleep(0.05)
        raise ContractError("WATCHDOG_NOT_ARMED")

    def guard_alive(self) -> None:
        require(self.watchdog is not None and self.watchdog.poll() is None, "WATCHDOG_LOST")

    def preflight(self) -> Observation:
        limits, _, self.stop_at, self.finish_at, lease = self._preflight_checks()
        lease_sha256 = fingerprint(lease)
        if self.validated_watchdog_lease_sha256 is not None:
            require(
                self.validated_watchdog_lease_sha256 == lease_sha256,
                "WATCHDOG_LEASE_CHANGED_AFTER_PREFLIGHT",
            )
        self.validated_watchdog_lease_sha256 = lease_sha256
        self.audit = storage.create(
            self.audit, (Path(self.config.plan_directory), self.ops_approval.parent)
        )
        self.monotonic_end = time.monotonic() + max(0, (self.stop_at - utc()).total_seconds())
        self.lease = lease
        try:
            self.arm()
            evidence = self.record(
                "preflight",
                {
                    "state": "TERMINATED",
                    "guest_evidence": "HISTORICAL_ONLY",
                    "cost": "APPROVED_ESTIMATE_NOT_BILLING",
                    **(
                        {"ssh_public_key_sha256": self.ssh_public_key_sha256}
                        if self.ssh_public_key_sha256 is not None
                        else {}
                    ),
                },
            )
            return self.observation(evidence, limits)
        except BaseException:
            if self.watchdog is not None:
                terminate(self.watchdog)  # No start intent exists; nothing remote is owned.
            raise

    def remaining(self, maximum: float) -> float:
        seconds = min(
            maximum, (self.stop_at - utc()).total_seconds(), self.monotonic_end - time.monotonic()
        )
        require(seconds > 0, "SESSION_DEADLINE")
        return seconds

    def start_gate(self, value: dict[str, Any]) -> None:
        """Prospective subclasses may require additional verified pre-start controls."""
        identity(value)

    def observation_gate(self, value: dict[str, Any]) -> None:
        """Prospective subclasses may attest controls visible only while RUNNING."""
        identity(value)

    def running_gate(self, value: dict[str, Any]) -> bool:
        """Prospective subclasses may wait for derived administrative readiness."""
        return identity(value) == "RUNNING"

    def lifecycle(self, stage: str, outcome: str) -> None:
        """Use the existing private sealed audit; no raw exception or cloud payload."""
        require(self.lifecycle_events < 128, "LIFECYCLE_EVENT_LIMIT")
        self.lifecycle_stage = stage
        self.record(
            "lifecycle",
            {
                "sequence": self.lifecycle_events,
                "plan_sha256": self.config.plan_sha256,
                "stage": stage,
                "outcome": outcome,
                "start_claimed": self.claimed,
                "known_state": self.known_state,
            },
        )
        self.lifecycle_events += 1

    def open(self, stop_deadline_utc: str) -> None:
        require(self.enabled and self.lease is not None and not self.claimed, "OPEN_NOT_AUTHORIZED")
        self.gates()
        self.guard_alive()
        require(instant_from_json(stop_deadline_utc) >= self.stop_at, "DEADLINE_MISMATCH")
        value = self.cloud.describe(self.remaining(self.config.command_seconds))
        require(identity(value) == "TERMINATED", "INSTANCE_ALREADY_IN_USE")
        self.known_state = "TERMINATED"
        self.start_gate(value)
        storage.save(
            self.audit / "start-intent.json",
            {"lease_sha256": fingerprint(self.lease), "at": utc().isoformat()},
        )
        self.claimed = True
        try:
            self.lifecycle("start_request", "ENTERED")
            self.cloud.change("start", self.remaining(self.config.command_seconds))
            # Async command acceptance is not operation completion or RUNNING.
            self.lifecycle("start_request", "ACCEPTED")
            boot_until = time.monotonic() + self.remaining(self.config.boot_seconds)
            self.lifecycle("running_validation", "ENTERED")
            while time.monotonic() < boot_until:
                self.gates()
                self.guard_alive()
                remaining_boot = boot_until - time.monotonic()
                require(remaining_boot > 0, "BOOT_TIMEOUT")
                value = self.cloud.describe(
                    min(remaining_boot, self.remaining(self.config.command_seconds))
                )
                require(time.monotonic() < boot_until, "BOOT_TIMEOUT")
                state = identity(value)
                if state != self.known_state:
                    self.known_state = state
                    self.lifecycle("running_validation", "STATE_OBSERVED")
                if state != "TERMINATED" and not self.active_seen:
                    storage.save(
                        self.audit / "active-seen.json", {"lease_sha256": fingerprint(self.lease)}
                    )
                    self.active_seen = True
                if state == "RUNNING":
                    if self.running_gate(value):
                        self.lifecycle("running_validation", "VERIFIED")
                        break
                else:
                    require(state in {"TERMINATED", "PROVISIONING", "STAGING"}, "BOOT_FAILED")
                time.sleep(min(1, self.remaining(1), max(0, boot_until - time.monotonic())))
            else:
                raise ContractError("BOOT_TIMEOUT")
            self.lifecycle("ssh_readiness", "ENTERED")
            self.open_tunnel(boot_until)
            self.lifecycle("ssh_readiness", "VERIFIED")
            self.lifecycle("guest_observation", "ENTERED")
            self.observe()
            self.lifecycle("guest_observation", "VERIFIED")
        except BaseException as error:
            # Persist before potentially long cleanup; cleanup cannot replace this cause.
            self.first_failure = {
                "stage": self.lifecycle_stage,
                **safe_failure(error),
                "start_claimed": self.claimed,
                "known_state": self.known_state,
                "shutdown_trigger": "OPEN_FAILED",
                "plan_sha256": self.config.plan_sha256,
            }
            try:
                self.record("first-failure", self.first_failure)
            except BaseException as diagnostic_error:
                self.cleanup_failures.append(
                    {"stage": "failure_persistence", **safe_failure(diagnostic_error)}
                )
            try:
                self.close(self.finish_at.isoformat())
            except BaseException as cleanup_error:
                self.cleanup_failures.append(
                    {"stage": "open_cleanup", **safe_failure(cleanup_error)}
                )
            # Re-raise the original failure even if its persistence or cleanup failed.
            raise

    def open_tunnel(self, boot_until: float) -> None:
        """Wait for SSH/IAP and health within the boot budget; never retry generation."""
        delay = 1.0
        attempt = 0
        while time.monotonic() < boot_until:
            self.gates()
            self.guard_alive()
            self.remaining(1)
            attempt += 1
            self.lifecycle("ssh_readiness", "ATTEMPT_STARTED")
            self.tunnel = self.cloud.commands.tunnel(
                self.cloud.ssh(Path(self.config.ssh_key_path))
                + [
                    "--",
                    "-N",
                    "-o",
                    "ExitOnForwardFailure=yes",
                    "-o",
                    "ServerAliveInterval=5",
                    "-o",
                    "ServerAliveCountMax=2",
                    "-L",
                    f"127.0.0.1:{self.config.local_port}:127.0.0.1:8080",
                ]
            )
            health_entered = False
            while time.monotonic() < boot_until:
                # The subprocess boundary remains SSH/IAP until it is proven alive.
                self.lifecycle_stage = "ssh_readiness"
                self.gates()
                self.guard_alive()
                if self.tunnel.poll() is not None:
                    code, transient, returncode = tunnel_diagnostic(self.tunnel)
                    close_tunnel(self.tunnel)
                    self.tunnel = None
                    self.record(
                        "ssh-readiness",
                        {
                            "attempt": attempt,
                            "result": code,
                            "transient": transient,
                            "origin": "SSH_IAP",
                            "returncode": returncode,
                        },
                    )
                    if not transient:
                        raise ContractError(code)
                    break
                try:
                    if not health_entered:
                        self.lifecycle("http_readiness", "ENTERED")
                        health_entered = True
                    self.health(boot_until)
                    self.lifecycle("http_readiness", "VERIFIED")
                    self.record(
                        "ssh-readiness",
                        {"attempt": attempt, "result": "READY", "transient": False},
                    )
                    return
                except InferenceError as error:
                    if error.code not in {
                        "CONNECT_TIMEOUT",
                        "READ_TIMEOUT",
                        "TRANSPORT_FAILED",
                        "MODEL_LOADING",
                    }:
                        raise
                    time.sleep(min(1, self.remaining(1), max(0, boot_until - time.monotonic())))
            else:
                break
            pause = min(delay, self.remaining(delay), max(0, boot_until - time.monotonic()))
            if pause <= 0:
                break
            time.sleep(pause)
            delay = min(delay * 2, 5)
        if self.tunnel is not None:
            close_tunnel(self.tunnel)
            self.tunnel = None
        raise ContractError("SSH_READINESS_TIMEOUT")

    def health(self, deadline: float | None = None) -> None:
        seconds = self.remaining(6)
        if deadline is not None:
            seconds = min(seconds, deadline - time.monotonic())
        require(seconds >= 2, "HEALTH_DEADLINE")
        timeout = min(1, seconds / 4)
        settings = Settings(
            endpoint=f"http://127.0.0.1:{self.config.local_port}",
            connect_timeout=timeout,
            read_timeout=timeout,
        )
        readiness(HttpTransport(settings, Path(self.config.api_key_path)), settings)

    def guest_probe_command(
        self, full: bool, timer_expectation: dict[str, Any] | None = None
    ) -> str:
        return guest_probe_command(full, timer_expectation)

    def probe(self, full: bool) -> dict[str, Any]:
        command = self.guest_probe_command(full)
        return self.cloud.commands.run(
            self.cloud.ssh(Path(self.config.ssh_key_path)) + ["--command=" + command],
            self.remaining(self.config.probe_seconds if full else self.config.command_seconds),
        )

    def observe(self) -> Observation:
        limits = self.gates()
        self.guard_alive()
        self.remaining(1)
        require(self.claimed and not self.confirmed, "SESSION_NOT_OPEN")
        require(self.tunnel is not None and self.tunnel.poll() is None, "TUNNEL_LOST")
        # Avoid repeated full GGUF hashing on S41's polling path.
        if self.last_observation is not None and time.monotonic() - self.checked_at < 5:
            return self.last_observation
        value = self.cloud.describe(self.remaining(self.config.command_seconds))
        self.shape(value)
        require(identity(value) == "RUNNING", "INSTANCE_NOT_RUNNING")
        self.observation_gate(value)
        require(
            firewall_fingerprint(self.cloud.firewall(self.remaining(self.config.command_seconds)))
            == self.config.firewall_sha256,
            "FIREWALL_CHANGED",
        )
        measured = self.probe(self.witness is None)
        require(
            measured.get("safe") is True
            and measured.get("guest_timer") is True
            and measured.get("model_size") == 12109566624
            and measured.get("available_bytes", 0) >= self.config.minimum_available_bytes,
            "GUEST_SAFETY_MISMATCH",
        )
        if self.witness is None:
            require(
                measured.get("model_sha256") == MODEL_SHA256
                and measured.get("runtime_commit") == RUNTIME_COMMIT
                and measured.get("binary_sha256") == BINARY_SHA256
                and measured.get("loaded_binary_sha256") == BINARY_SHA256,
                "GUEST_IDENTITY_MISMATCH",
            )
            self.witness = measured["witness"]
        require(measured["witness"] == self.witness, "GUEST_ARTIFACT_CHANGED")
        self.health()
        evidence = self.record(
            "observed",
            {"state": "RUNNING", "guest": measured, "cost": "APPROVED_ESTIMATE_NOT_BILLING"},
        )
        self.last_observation = self.observation(evidence, limits)
        self.checked_at = time.monotonic()
        return self.last_observation

    def close(self, deadline_utc: str) -> str:
        tunnel_cleanup = "CLOSED_OR_ABSENT"
        if self.tunnel is not None:
            try:
                close_tunnel(self.tunnel)
            except (OSError, subprocess.SubprocessError):
                # Stopping the VM is still necessary if local tunnel cleanup fails.
                tunnel_cleanup = "LOCAL_CLEANUP_FAILED"
            self.tunnel = None
        if not self.claimed:
            if self.watchdog is not None:
                terminate(self.watchdog)
            return "NOT_OPENED"
        if self.confirmed:
            return "TERMINATED"  # Do not touch a new session after our confirmed stop.
        deadline = min(instant_from_json(deadline_utc), self.finish_at)
        # Cleanup uses original ownership, even if rights/approval have since been revoked.
        state, evidence = stop_confirm(
            self.cloud,
            deadline,
            timeout=self.config.command_seconds,
            allow_initial_terminated=self.active_seen,
        )
        self.record(
            "shutdown", {"state": state, "evidence": evidence, "tunnel_cleanup": tunnel_cleanup}
        )
        if state == "TERMINATED":
            assert self.lease is not None
            storage.save(
                self.audit / "done.json",
                {"lease_sha256": fingerprint(self.lease), "confirmed_at": utc().isoformat()},
            )
            self.confirmed = True
        return state


def run_session(
    config: Config,
    operations_approval: Path,
    audit: Path,
    output: Path,
    *,
    enable_live: bool = False,
    cancel: Event | None = None,
) -> dict[str, Any]:
    """Future explicit entry point: S41 inputs/key cannot diverge from control approval."""
    from s41_p.workflow import run

    require(enable_live is True and config.mode == "LIVE", "LIVE_DISABLED_BY_DEFAULT")
    control = GcpSessionControl(config, operations_approval, audit, enable_mutations=True)
    return run(
        Path(config.plan_directory),
        output,
        expected_plan_sha256=config.plan_sha256,
        authorization=Path(config.authorization_path),
        control=control,
        enable_live=True,
        key_file=Path(config.api_key_path),
        cancel=cancel,
    )
