"""Authorial fixtures only; no gcloud process, network or inference in control tests."""

import copy
import io
import json
import os
import subprocess
import sys
import threading
import time
from dataclasses import asdict, replace
from datetime import timedelta
from pathlib import Path
from unittest.mock import Mock

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "extensions"))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "experimental"))

from s37_gcp.config import MODEL_SHA256, RUNTIME_COMMIT, InferenceError
from s39_p import storage
from s41_p import plan as s41_plan
from s41_p.contracts import BINARY_SHA256
from s42_p import cloud, control, watchdog
from test_s41_p import build, seal_again
from test_s41_p import env as env

from aries.contracts import ContractError
from aries.preprocessing.contracts import fingerprint


def instance(state="TERMINATED"):
    return {
        "name": cloud.INSTANCE,
        "id": cloud.INSTANCE_ID,
        "selfLink": cloud.RESOURCE,
        "zone": f"{cloud.BASE}/zones/{cloud.ZONE}",
        "status": state,
        "machineType": f"{cloud.BASE}/zones/{cloud.ZONE}/machineTypes/e2-standard-8",
        "disks": [{"type": "PERSISTENT"}],
        "serviceAccounts": [],
        "metadata": {"items": [{"key": "enable-oslogin", "value": "TRUE"}]},
    }


class FakeCloud(cloud.GCloud):
    provenance = "SIMULATED"

    def __init__(self):
        self.value = instance()
        self.actions = []
        self.rules = {"items": [{"TEST_ONLY_FIREWALL": True}]}
        self.describe_error = self.stop_error = self.start_error = False
        self.stuck = False

    def describe(self, timeout):
        assert timeout > 0
        if self.describe_error:
            raise ContractError("ADMIN_QUERY_FAILED")
        value = copy.deepcopy(self.value)
        cloud.identity(value)
        return value

    def firewall(self, timeout):
        return copy.deepcopy(self.rules)

    def change(self, action, timeout):
        self.describe(timeout)
        self.actions.append(action)
        if (action == "start" and self.start_error) or (action == "stop" and self.stop_error):
            raise ContractError("CLOUD_COMMAND_FAILED")
        self.value["status"] = "RUNNING" if action == "start" or self.stuck else "TERMINATED"
        return {"name": "test-operation", "status": "DONE"}


class FakeControl(control.GcpSessionControl):
    def arm(self):
        storage.save(self.audit / "lease.json", self.lease)
        self.watchdog = Mock()
        self.watchdog.poll.return_value = None

    def open_tunnel(self, boot_until):
        self.tunnel = Mock()
        self.tunnel.poll.return_value = None

    def probe(self, full):
        return {
            "safe": True,
            "guest_timer": True,
            "model_size": 12109566624,
            "available_bytes": 8 * 1024**3,
            "witness": [42, 1, 2, 3, 4, 5, 6],
            "model_sha256": MODEL_SHA256,
            "runtime_commit": RUNTIME_COMMIT,
            "binary_sha256": BINARY_SHA256,
            "loaded_binary_sha256": BINARY_SHA256,
        }

    def health(self, deadline=None):
        return None


class FakeClock:
    def __init__(self):
        self.now = 0.0

    def monotonic(self):
        return self.now

    def sleep(self, seconds):
        self.now += seconds


class FakeTunnel:
    def __init__(self, clock, *, duration=None, stderr=b""):
        self.clock = clock
        self.exit_at = None if duration is None else clock.now + duration
        self.stderr = stderr
        self.returncode = None
        setattr(self, cloud._CAPTURE_ATTRIBUTE, cloud.StderrCapture(io.BytesIO(stderr)))

    def poll(self):
        if self.exit_at is not None and self.clock.now >= self.exit_at:
            self.returncode = 255
        return self.returncode

    def communicate(self, timeout=None):
        return None, self.stderr


class FakeTunnelCommands:
    def __init__(self, clock, outcomes):
        self.clock = clock
        self.outcomes = list(outcomes)
        self.attempts = []
        self.processes = []

    def tunnel(self, args):
        self.attempts.append(list(args))
        duration, stderr = self.outcomes.pop(0)
        process = FakeTunnel(self.clock, duration=duration, stderr=stderr)
        self.processes.append(process)
        return process


class ReadinessControl(FakeControl):
    open_tunnel = control.GcpSessionControl.open_tunnel


class AdministrativeGateControl(FakeControl):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.administrative_observations = 0
        self.tunnel_opened_after_observation = 0

    def running_gate(self, value):
        cloud.identity(value)
        self.administrative_observations += 1
        return self.administrative_observations >= 2

    def open_tunnel(self, boot_until):
        self.tunnel_opened_after_observation = self.administrative_observations
        super().open_tunnel(boot_until)


@pytest.fixture
def setup(env, monkeypatch):
    sha = build(env, session_seconds=180, shutdown_reserve_seconds=60)
    fake = FakeCloud()
    ops = env / "ops"
    ops.mkdir()
    config = control.Config(
        str(env / "plan"),
        sha,
        str(env / "approval/authorization.json"),
        "SIMULATED",
        cloud.RESOURCE,
        cloud.INSTANCE_ID,
        fingerprint(fake.rules),
        (1500, 1500, 1500),
        0.2,
        "TEST_ESTIMATE",
        "TEST_PERMISSIONS_NOT_REAL",
        "TEST_GUEST_HISTORY",
        1,
        2,
        3,
        1024**3,
        "TEST_SSH_KEY",
        "TEST_API_KEY",
        control.software(),
    )
    storage.save(
        ops / "approval.json",
        {
            "config_sha256": fingerprint(asdict(config)),
            "approved_by": "TEST_ONLY",
            "reference": "TEST_ONLY",
            "expires_at": (cloud.utc() + timedelta(minutes=5)).isoformat(),
            "revoked": False,
            "allow_start_stop": True,
        },
    )
    monkeypatch.setattr(control, "terminate", Mock())
    monkeypatch.setattr(control, "close_tunnel", Mock())
    # Default command boundary is forbidden even if a fake is accidentally omitted.
    monkeypatch.setattr(cloud.Commands, "run", Mock(side_effect=AssertionError("NO GCLOUD")))
    monkeypatch.setattr(cloud.Commands, "tunnel", Mock(side_effect=AssertionError("NO SSH")))
    return config, ops / "approval.json", env / "audit", fake


def make(setup, **kwargs):
    config, ops, audit, fake = setup
    return FakeControl(config, ops, audit, enable_mutations=True, cloud=fake, **kwargs)


def make_readiness(setup, monkeypatch, outcomes, *, boot_seconds=60):
    config, ops, audit, fake = setup
    config = replace(config, boot_seconds=boot_seconds, software=control.software())
    operational = storage.unseal(ops)
    operational["config_sha256"] = fingerprint(asdict(config))
    seal_again(ops, operational)
    clock = FakeClock()
    commands = FakeTunnelCommands(clock, outcomes)
    fake.commands = commands
    monkeypatch.setattr(control.time, "monotonic", clock.monotonic)
    monkeypatch.setattr(control.time, "sleep", clock.sleep)
    c = ReadinessControl(config, ops, audit, enable_mutations=True, cloud=fake)

    def health(deadline=None):
        if deadline is not None and clock.now < 47:
            raise InferenceError("CONNECT_TIMEOUT")

    c.health = health
    return c, clock, commands


def test_complete_session_and_idempotent_close(setup):
    c = make(setup)
    before = storage.software(), s41_plan.software()
    initial = c.preflight()
    assert initial.mode == "SIMULATED" and c.cloud.actions == []
    c.open(c.stop_at.isoformat())
    assert c.observe().mode == "SIMULATED"
    assert c.close(c.finish_at.isoformat()) == "TERMINATED"
    assert c.close(c.finish_at.isoformat()) == "TERMINATED"
    assert c.cloud.actions == ["start", "stop"]
    assert before == (storage.software(), s41_plan.software())
    records = [storage.unseal(p) for p in c.audit.glob("shutdown-*.json")]
    assert records[0]["evidence"]["provenance"] == "SIMULATED"
    assert records[0]["evidence"]["observed_at"]


def test_running_administrative_gate_polls_before_opening_tunnel(
    setup, monkeypatch: pytest.MonkeyPatch
) -> None:
    config, ops, audit, fake = setup
    session = AdministrativeGateControl(config, ops, audit, enable_mutations=True, cloud=fake)
    session.preflight()
    monkeypatch.setattr(control.time, "sleep", lambda _seconds: None)
    session.open(session.stop_at.isoformat())
    assert session.administrative_observations == 2
    assert session.tunnel_opened_after_observation == 2
    assert fake.actions == ["start"]
    assert session.close(session.finish_at.isoformat()) == "TERMINATED"


def test_defaults_and_live_entry_blocked(setup):
    config, ops, audit, fake = setup
    with pytest.raises(ContractError, match="CLOUD_MUTATIONS_DISABLED"):
        FakeControl(config, ops, audit, cloud=fake).preflight()
    with pytest.raises(ContractError, match="LIVE_DISABLED"):
        control.run_session(config, ops, audit, audit.parent / "result")
    assert fake.actions == []


@pytest.mark.parametrize(
    "seconds,accepted", [(1200, True), (2400, True), (3600, True), (3601, False)]
)
def test_prospective_window_requires_matching_approvals(setup, seconds, accepted):
    config, ops, audit, fake = setup
    path = Path(config.plan_directory) / "plan.json"
    value = storage.unseal(path)
    value["limits"]["session_seconds"] = seconds
    seal_again(path, value)
    updated = replace(config, plan_sha256=fingerprint(value))
    c = FakeControl(updated, ops, audit, enable_mutations=True, cloud=fake)
    # An edited plan never inherits the approval for the previous window.
    with pytest.raises(ContractError):
        c.gates()
    auth_path = Path(config.authorization_path)
    authorization = storage.unseal(auth_path)
    authorization["plan_sha256"] = updated.plan_sha256
    seal_again(auth_path, authorization)
    operational = storage.unseal(ops)
    operational["config_sha256"] = fingerprint(asdict(updated))
    seal_again(ops, operational)
    if accepted:
        assert c.gates().session_seconds == seconds
    else:
        with pytest.raises(ContractError, match="OPERATIONAL_WINDOW_REQUIRED"):
            c.gates()
    assert fake.actions == []


@pytest.mark.parametrize(
    "field,value",
    [
        ("id", "1"),
        ("name", "other"),
        ("zone", "other"),
        ("selfLink", "other"),
        ("status", "SUSPENDED"),
        ("machineType", "gpu"),
        ("serviceAccounts", [{"email": "test"}]),
        ("disks", [{"type": "SCRATCH"}]),
        ("metadata", {}),
    ],
)
def test_resource_mismatch_before_mutation(setup, field, value):
    c = make(setup)
    c.cloud.value[field] = value
    with pytest.raises(ContractError):
        c.preflight()
    assert not c.cloud.actions


@pytest.mark.parametrize("failure", ["missing", "read", "running", "firewall"])
def test_unavailable_preflight(setup, failure):
    c = make(setup)
    if failure in {"missing", "read"}:
        c.cloud.describe_error = True
    elif failure == "running":
        c.cloud.value["status"] = "RUNNING"
    else:
        c.cloud.rules = {"items": []}
    with pytest.raises(ContractError):
        c.preflight()
    assert c.cloud.actions == []


@pytest.mark.parametrize("failure", ["rights", "plan", "auth", "ops", "budget", "config"])
def test_bound_gates_before_read_or_start(setup, failure):
    config, ops, audit, fake = setup
    if failure == "rights":
        path = audit.parent / "grant/grant.json"
        value = storage.unseal(path)
        value["processing_allowed"] = False
        seal_again(path, value)
    elif failure == "plan":
        config = replace(config, plan_sha256="0" * 64)
    elif failure == "auth":
        path = Path(config.authorization_path)
        value = storage.unseal(path)
        value["expires_at"] = "2000-01-01T00:00:00+00:00"
        seal_again(path, value)
    elif failure == "ops":
        ops.unlink()
    elif failure == "budget":
        config = replace(config, cost_bound_usd=float("nan"))
    else:
        config = replace(config, permissions_evidence="")
    with pytest.raises((ContractError, OSError)):
        FakeControl(config, ops, audit, cloud=fake, enable_mutations=True).preflight()
    assert fake.actions == []


@pytest.mark.parametrize(
    "failure", ["worker", "cancel", "supervisor", "health", "guest", "guard", "network"]
)
def test_failure_cleanup_preserves_original_control_contract(setup, failure):
    c = make(setup)
    c.preflight()
    if failure in {"health", "guest"}:
        setattr(
            c,
            failure if failure == "health" else "probe",
            Mock(side_effect=ContractError("TEST_FAILURE")),
        )
        with pytest.raises(ContractError):
            c.open(c.stop_at.isoformat())
    else:
        c.open(c.stop_at.isoformat())
        try:
            if failure == "guard":
                c.watchdog.poll.return_value = 1
                with pytest.raises(ContractError, match="WATCHDOG_LOST"):
                    c.observe()
            elif failure == "network":
                c.checked_at = 0
                c.cloud.describe_error = True
                with pytest.raises(ContractError):
                    c.observe()
                c.cloud.describe_error = False
            else:
                raise KeyboardInterrupt() if failure == "supervisor" else RuntimeError("TEST_ONLY")
        except (RuntimeError, KeyboardInterrupt):
            pass
        finally:
            c.close(c.finish_at.isoformat())
    assert c.confirmed and c.cloud.actions[-1] == "stop"


def test_open_race_does_not_take_over_existing_session(setup):
    c = make(setup)
    c.preflight()
    c.cloud.value["status"] = "RUNNING"
    with pytest.raises(ContractError, match="INSTANCE_ALREADY_IN_USE"):
        c.open(c.stop_at.isoformat())
    assert c.close(c.finish_at.isoformat()) == "NOT_OPENED"
    assert c.cloud.actions == []


def test_revocation_after_open_still_shuts_down(setup):
    c = make(setup)
    c.preflight()
    c.open(c.stop_at.isoformat())
    value = storage.unseal(c.ops_approval)
    value["revoked"] = True
    seal_again(c.ops_approval, value)
    with pytest.raises(ContractError):
        c.observe()
    assert c.close(c.finish_at.isoformat()) == "TERMINATED"


@pytest.mark.parametrize("failure", ["stop_error", "stuck", "describe_error", "replacement"])
def test_shutdown_uncertainty_and_retry(setup, failure):
    c = make(setup)
    c.preflight()
    c.open(c.stop_at.isoformat())
    if failure == "replacement":
        c.cloud.value["id"] = "999"
    else:
        setattr(c.cloud, failure, True)
    assert c.close((cloud.utc() + timedelta(seconds=0.03)).isoformat()) == "SHUTDOWN_UNCONFIRMED"
    if failure == "replacement":
        assert c.cloud.actions == ["start"]
    c.cloud.value["id"] = cloud.INSTANCE_ID
    c.cloud.stop_error = c.cloud.stuck = c.cloud.describe_error = False
    assert c.close(c.finish_at.isoformat()) == "TERMINATED"


def test_uncertain_start_is_not_false_termination(setup):
    c = make(setup)
    c.preflight()
    c.cloud.start_error = True
    c.finish_at = cloud.utc() + timedelta(seconds=0.04)
    with pytest.raises(ContractError):
        c.open(c.stop_at.isoformat())
    assert not c.confirmed
    assert c.close(c.finish_at.isoformat()) == "SHUTDOWN_UNCONFIRMED"


def test_deadline_blocks_open(setup):
    c = make(setup)
    c.preflight()
    c.monotonic_end = time.monotonic() - 1
    with pytest.raises(ContractError, match="SESSION_DEADLINE"):
        c.open(c.stop_at.isoformat())
    assert c.cloud.actions == []


def test_ssh_readiness_recovers_without_second_start(setup, monkeypatch):
    outcomes = [
        (0, b"Connection refused"),
        (0, b"Connection timed out"),
        (None, b""),
    ]
    c, clock, commands = make_readiness(setup, monkeypatch, outcomes)
    c.preflight()
    c.health = lambda deadline=None: None
    c.open(c.stop_at.isoformat())
    assert c.cloud.actions == ["start"]
    assert len(commands.attempts) == 3 and clock.now == 3
    records = sorted(
        (storage.unseal(p) for p in c.audit.glob("ssh-readiness-*.json")),
        key=lambda record: record["attempt"],
    )
    assert [record["result"] for record in records] == [
        "SSH_CONNECTION_REFUSED",
        "SSH_CONNECTION_TIMEOUT",
        "READY",
    ]
    assert c.close(c.finish_at.isoformat()) == "TERMINATED"


def test_slow_ssh_readiness_uses_boot_budget(setup, monkeypatch):
    outcomes = [
        (10, b"Timed out during banner exchange"),
        (10, b"Connection timed out"),
        (10, b"Connection timed out"),
        (None, b""),
    ]
    c, clock, commands = make_readiness(setup, monkeypatch, outcomes)
    c.preflight()
    c.open(c.stop_at.isoformat())
    assert clock.now == 47 and len(commands.attempts) == 4
    assert c.cloud.actions == ["start"]
    assert c.close(c.finish_at.isoformat()) == "TERMINATED"


def test_persistent_transient_ssh_failure_aborts_and_stops(setup, monkeypatch):
    c, _, commands = make_readiness(
        setup, monkeypatch, [(0, b"Connection refused")] * 20, boot_seconds=20
    )
    c.preflight()
    with pytest.raises(ContractError, match="SSH_READINESS_TIMEOUT"):
        c.open(c.stop_at.isoformat())
    assert len(commands.attempts) > 1
    assert c.cloud.actions == ["start", "stop"] and c.confirmed


@pytest.mark.parametrize(
    "message,code",
    [
        (b"Permission denied (publickey)", "SSH_ACCESS_DENIED"),
        (b"Host key verification failed", "SSH_HOST_KEY_REJECTED"),
        (b"Address already in use", "SSH_LOCAL_PORT_IN_USE"),
        (b"Unexpected SSH wrapper failure", "SSH_FAILURE_UNCLASSIFIED"),
    ],
)
def test_permanent_ssh_failure_does_not_retry(setup, monkeypatch, message, code):
    c, _, commands = make_readiness(setup, monkeypatch, [(0, message)])
    c.preflight()
    with pytest.raises(ContractError, match=code):
        c.open(c.stop_at.isoformat())
    assert len(commands.attempts) == 1
    assert c.cloud.actions == ["start", "stop"] and c.confirmed


def test_public_key_wrapper_failure_is_sanitized_and_not_retried(setup, monkeypatch):
    c, _, commands = make_readiness(
        setup,
        monkeypatch,
        [(0, b"A public key was not found for the selected private key")],
    )
    c.preflight()
    with pytest.raises(ContractError, match="SSH_PUBLIC_KEY_REQUIRED"):
        c.open(c.stop_at.isoformat())
    record = storage.unseal(next(c.audit.glob("ssh-readiness-*.json")))
    assert {
        key: record[key] for key in ("attempt", "origin", "result", "returncode", "transient")
    } == {
        "attempt": 1,
        "origin": "SSH_IAP",
        "result": "SSH_PUBLIC_KEY_REQUIRED",
        "returncode": 255,
        "transient": False,
    }
    assert len(commands.attempts) == 1
    assert c.cloud.actions == ["start", "stop"] and c.confirmed


@pytest.mark.parametrize("code", ["HTTP_UNAUTHORIZED", "HTTP_FORBIDDEN"])
def test_health_authentication_failure_does_not_retry_tunnel(setup, monkeypatch, code):
    c, _, commands = make_readiness(setup, monkeypatch, [(None, b"")])
    c.preflight()
    c.health = Mock(side_effect=InferenceError(code))
    with pytest.raises(InferenceError) as error:
        c.open(c.stop_at.isoformat())
    assert error.value.code == code
    assert len(commands.attempts) == 1
    assert c.cloud.actions == ["start", "stop"] and c.confirmed


def test_health_loading_retries_readiness_without_reopening_tunnel(setup, monkeypatch):
    c, clock, commands = make_readiness(setup, monkeypatch, [(None, b"")])
    c.preflight()
    c.health = Mock(side_effect=[InferenceError("MODEL_LOADING"), None, None])
    c.open(c.stop_at.isoformat())
    assert c.health.call_count == 3 and clock.now == 1
    assert len(commands.attempts) == 1 and c.cloud.actions == ["start"]
    assert c.close(c.finish_at.isoformat()) == "TERMINATED"


def test_health_loading_until_boot_deadline_stops_without_generation(setup, monkeypatch):
    c, _, commands = make_readiness(setup, monkeypatch, [(None, b"")], boot_seconds=2)
    c.preflight()
    c.health = Mock(side_effect=InferenceError("MODEL_LOADING"))
    with pytest.raises(ContractError, match="SSH_READINESS_TIMEOUT"):
        c.open(c.stop_at.isoformat())
    assert c.health.call_count >= 1
    assert len(commands.attempts) == 1
    assert c.cloud.actions == ["start", "stop"] and c.confirmed


@pytest.mark.parametrize(
    "code",
    ["HTTP_UNAVAILABLE", "HTTP_SERVER_ERROR", "MODEL_NOT_READY", "MODEL_IDENTITY_MISMATCH"],
)
def test_unknown_health_failure_does_not_retry(setup, monkeypatch, code):
    c, _, commands = make_readiness(setup, monkeypatch, [(None, b"")])
    c.preflight()
    c.health = Mock(side_effect=InferenceError(code))
    with pytest.raises(InferenceError) as error:
        c.open(c.stop_at.isoformat())
    assert error.value.code == code
    assert len(commands.attempts) == 1
    assert c.cloud.actions == ["start", "stop"] and c.confirmed


def test_watchdog_loss_during_ssh_wait_stops_session(setup, monkeypatch):
    c, clock, commands = make_readiness(setup, monkeypatch, [(None, b"")])
    c.preflight()
    c.watchdog.poll.side_effect = lambda: None if clock.now < 1 else 1
    with pytest.raises(ContractError, match="WATCHDOG_LOST"):
        c.open(c.stop_at.isoformat())
    assert len(commands.attempts) == 1
    assert c.cloud.actions == ["start", "stop"] and c.confirmed


def test_boot_deadline_stops_live_tunnel_and_prevents_retry(setup, monkeypatch):
    c, _, commands = make_readiness(setup, monkeypatch, [(None, b"")], boot_seconds=2)
    c.preflight()
    with pytest.raises(ContractError, match="SSH_READINESS_TIMEOUT"):
        c.open(c.stop_at.isoformat())
    assert len(commands.attempts) == 1
    assert c.cloud.actions == ["start", "stop"] and c.confirmed


def test_failed_tunnels_are_reaped_before_replacement(setup, monkeypatch):
    c, _, commands = make_readiness(
        setup,
        monkeypatch,
        [(0, b"Connection refused"), (0, b"Connection timed out"), (None, b"")],
    )
    c.preflight()
    c.health = lambda deadline=None: None
    c.open(c.stop_at.isoformat())
    reaped = [call.args[0] for call in control.close_tunnel.call_args_list]
    assert reaped[:2] == commands.processes[:2]
    assert c.close(c.finish_at.isoformat()) == "TERMINATED"


def test_tunnel_command_captures_stderr_only_in_memory(monkeypatch):
    process = Mock()
    process.stderr = io.BytesIO(b"")
    popen = Mock(return_value=process)
    monkeypatch.setattr(cloud.subprocess, "Popen", popen)
    assert cloud.Commands().tunnel(["ssh", "TEST_ONLY"]) is process
    assert popen.call_args.kwargs == {
        "stdin": subprocess.DEVNULL,
        "stdout": subprocess.DEVNULL,
        "stderr": subprocess.PIPE,
        "start_new_session": True,
    }
    assert isinstance(getattr(process, cloud._CAPTURE_ATTRIBUTE), cloud.StderrCapture)


def test_large_tunnel_stderr_is_continuously_drained_and_rejected():
    process = cloud.Commands().tunnel(
        [
            sys.executable,
            "-c",
            "import sys; sys.stderr.buffer.write(b'x' * 1000000); sys.stderr.flush()",
        ]
    )
    assert process.wait(timeout=5) == 0
    assert cloud.tunnel_failure(process) == ("SSH_DIAGNOSTIC_INVALID", False)
    cloud.close_tunnel(process)


def test_watchdog_stops_after_supervisor_loss(setup):
    c = make(setup)
    c.preflight()
    c.open(c.stop_at.isoformat())
    lease = dict(
        c.lease,
        stop_at=(cloud.utc() - timedelta(seconds=0.1)).isoformat(),
        finish_at=(cloud.utc() + timedelta(seconds=2)).isoformat(),
    )
    seal_again(c.audit / "lease.json", lease)
    sha = fingerprint(lease)
    seal_again(c.audit / "start-intent.json", {"lease_sha256": sha})
    seal_again(c.audit / "active-seen.json", {"lease_sha256": sha})
    assert watchdog.watch(c.audit, sha, c.cloud) == "TERMINATED"
    assert storage.unseal(c.audit / "watchdog-result.json")["evidence"]["state"] == "TERMINATED"


def test_detached_guard_acknowledges_without_cloud(env):
    # Actual subprocess/independent session, but no start-intent => zero cloud commands.
    directory = env / "detached"
    directory.mkdir()
    lease = {
        "resource": cloud.RESOURCE,
        "instance_id": cloud.INSTANCE_ID,
        "provenance": "GCP_ADMINISTRATIVE",
        "stop_at": (cloud.utc() + timedelta(seconds=1)).isoformat(),
        "finish_at": (cloud.utc() + timedelta(seconds=2)).isoformat(),
    }
    storage.save(directory / "lease.json", lease)
    root = Path(__file__).resolve().parents[1]
    environment = dict(
        os.environ,
        PYTHONPATH=os.pathsep.join(str(root / p) for p in ("src", "extensions", "experimental")),
    )
    process = subprocess.Popen(
        [sys.executable, "-m", "s42_p.watchdog", str(directory), fingerprint(lease)],
        env=environment,
        start_new_session=True,
    )
    try:
        assert os.getpgid(process.pid) == process.pid
        assert process.wait(timeout=5) == 0
        assert storage.unseal(directory / "watchdog-ready.json")["lease_sha256"] == fingerprint(
            lease
        )
        assert not (directory / "watchdog-result.json").exists()
    finally:
        cloud.terminate(process)


def watchdog_fixture(env, *, started=True, active=True, stop_delta=-0.05, finish_delta=0.3):
    directory = env / f"watchdog-{time.monotonic_ns()}"
    directory.mkdir()
    lease = watchdog.build_lease(
        provenance="SIMULATED",
        config_sha256="1" * 64,
        stop_at=cloud.utc() + timedelta(seconds=stop_delta),
        finish_at=cloud.utc() + timedelta(seconds=finish_delta),
    )
    sha = fingerprint(lease)
    storage.save(directory / "lease.json", lease)
    if started:
        storage.save(directory / "start-intent.json", {"lease_sha256": sha})
    if active:
        storage.save(directory / "active-seen.json", {"lease_sha256": sha})
    return directory, sha


def test_watchdog_accepts_done_that_was_temporarily_partial(env):
    directory, sha = watchdog_fixture(env, started=False, active=False, stop_delta=0.2)
    content = (
        json.dumps(storage.seal({"lease_sha256": sha}), ensure_ascii=True, indent=2) + "\n"
    ).encode()
    visible = threading.Event()

    def publish_slowly():
        descriptor = os.open(directory / "done.json", os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        try:
            os.write(descriptor, content[:1])
            os.fsync(descriptor)
            visible.set()
            time.sleep(0.05)
            os.write(descriptor, content[1:])
        finally:
            os.close(descriptor)

    writer = threading.Thread(target=publish_slowly)
    writer.start()
    assert visible.wait(timeout=1)
    progress = {}
    fake = FakeCloud()
    assert watchdog.watch(directory, sha, fake, progress=progress) == "ALREADY_CONFIRMED"
    writer.join(timeout=1)
    assert progress == {"stage": "complete", "done_status": "VALID", "done_error": "NONE"}
    assert fake.actions == []


def test_watchdog_mismatched_done_fails_closed_after_independent_stop(env, monkeypatch):
    directory, sha = watchdog_fixture(env)
    storage.save(directory / "done.json", {"lease_sha256": "0" * 64})
    stop = Mock(return_value=("TERMINATED", {"state": "TERMINATED"}))
    monkeypatch.setattr(watchdog, "stop_confirm", stop)
    assert watchdog.execute(directory, sha, FakeCloud()) == 2
    stop.assert_called_once()
    assert storage.unseal(directory / "watchdog-result.json")["state"] == "TERMINATED"
    terminal = storage.unseal(directory / "watchdog-terminal.json")
    assert terminal["status"] == "INTERNAL_ERROR"
    assert terminal["code"] == "WATCHDOG_DONE_MISMATCH"
    assert terminal["result"] == "TERMINATED"


def test_watchdog_invalid_done_without_start_fails_closed_with_diagnostic(env):
    directory, sha = watchdog_fixture(env, started=False, active=False)
    (directory / "done.json").write_text("{")
    assert watchdog.execute(directory, sha, FakeCloud()) == 2
    terminal = storage.unseal(directory / "watchdog-terminal.json")
    assert terminal["status"] == "INTERNAL_ERROR"
    assert terminal["stage"] == "deadline_reached"
    assert terminal["code"] == "INVALID_JSON"
    assert terminal["done_status"] == "INVALID"


def test_watchdog_terminal_distinguishes_independent_completion(env):
    directory, sha = watchdog_fixture(env, stop_delta=0.2)
    storage.save(directory / "done.json", {"lease_sha256": sha})
    fake = FakeCloud()
    assert watchdog.execute(directory, sha, fake) == 0
    terminal = storage.unseal(directory / "watchdog-terminal.json")
    assert terminal["status"] == "COMPLETED"
    assert terminal["result"] == "ALREADY_CONFIRMED"
    assert terminal["done_status"] == "VALID"
    assert fake.actions == []


def test_watchdog_terminal_distinguishes_shutdown_unconfirmed(env):
    directory, sha = watchdog_fixture(env, finish_delta=0.08)
    fake = FakeCloud()
    fake.value["status"] = "RUNNING"
    fake.stuck = True
    assert watchdog.execute(directory, sha, fake) == 2
    terminal = storage.unseal(directory / "watchdog-terminal.json")
    assert terminal["status"] == "SHUTDOWN_UNCONFIRMED"
    assert terminal["stage"] == "complete"
    assert terminal["code"] == "SHUTDOWN_UNCONFIRMED"
    assert fake.actions == ["stop"]


def test_watchdog_terminal_records_administrative_shutdown_failure(env):
    directory, sha = watchdog_fixture(env)
    fake = FakeCloud()
    fake.describe_error = True
    assert watchdog.execute(directory, sha, fake) == 2
    terminal = storage.unseal(directory / "watchdog-terminal.json")
    assert terminal["status"] == "SHUTDOWN_UNCONFIRMED"
    assert terminal["stage"] == "complete"
    assert terminal["code"] == "SHUTDOWN_UNCONFIRMED"
    assert terminal["exception_type"] is None
    evidence = storage.unseal(directory / "watchdog-result.json")["evidence"]
    assert evidence["read_error"] == "ADMIN_QUERY_FAILED"
    assert "SECRET" not in str(terminal)


def test_watchdog_terminal_sanitizes_internal_error(env, monkeypatch):
    directory, sha = watchdog_fixture(env)
    monkeypatch.setattr(watchdog, "stop_confirm", Mock(side_effect=RuntimeError("SECRET")))
    assert watchdog.execute(directory, sha, FakeCloud()) == 2
    terminal = storage.unseal(directory / "watchdog-terminal.json")
    assert terminal["status"] == "INTERNAL_ERROR"
    assert terminal["stage"] == "shutdown_confirmation"
    assert terminal["code"] == "WATCHDOG_INTERNAL_ERROR"
    assert terminal["exception_type"] == "RuntimeError"
    assert "SECRET" not in str(terminal)


def test_watchdog_missing_done_and_unclaimed_session_completes_without_cloud(env):
    directory, sha = watchdog_fixture(env, started=False, active=False)
    fake = FakeCloud()
    assert watchdog.execute(directory, sha, fake) == 0
    terminal = storage.unseal(directory / "watchdog-terminal.json")
    assert terminal["result"] == "NOT_STARTED"
    assert terminal["done_status"] == "ABSENT"
    assert fake.actions == []


def test_commands_are_structured_and_resource_bound():
    commands = Mock(spec=cloud.Commands)
    commands.run.side_effect = [
        instance("RUNNING"),
        {
            "items": [
                {
                    "targetLink": cloud.RESOURCE,
                    "targetId": cloud.INSTANCE_ID,
                    "name": "op",
                    "status": "RUNNING",
                }
            ]
        },
    ]
    api = cloud.GCloud(commands)
    assert api.change("stop", 2)["name"] == "op"
    args = commands.run.call_args.args[0]
    assert args[:5] == ["gcloud", "compute", "instances", "stop", cloud.INSTANCE]
    assert "--async" in args and "--project=aries-llm" in args and "--zone=us-central1-a" in args
    with pytest.raises(ContractError, match="OPERATION_FORBIDDEN"):
        api.change("delete", 2)


def test_stop_acceptance_needs_later_administrative_confirmation():
    fake = FakeCloud()
    fake.value["status"] = "RUNNING"
    state, evidence = cloud.stop_confirm(
        fake, cloud.utc() + timedelta(seconds=1), poll_seconds=0.01
    )
    assert state == "TERMINATED" and evidence["provenance"] == "SIMULATED"
    assert fake.actions == ["stop"]


@pytest.mark.parametrize(
    "field", ["safe", "guest_timer", "model_sha256", "loaded_binary_sha256", "available_bytes"]
)
def test_guest_checks_are_enforced(setup, field):
    c = make(setup)
    c.preflight()
    value = c.probe(True)
    value[field] = 0 if field == "available_bytes" else False
    c.probe = Mock(return_value=value)
    with pytest.raises(ContractError):
        c.open(c.stop_at.isoformat())
    assert c.confirmed


def test_command_timeout_is_sanitized_and_process_reaped(monkeypatch):
    process = Mock()
    process.communicate.side_effect = subprocess.TimeoutExpired("SECRET", 1)
    monkeypatch.setattr(cloud.subprocess, "Popen", Mock(return_value=process))
    cleanup = Mock()
    monkeypatch.setattr(cloud, "terminate", cleanup)
    with pytest.raises(ContractError, match="CLOUD_COMMAND_UNAVAILABLE_OR_TIMEOUT") as error:
        cloud.Commands().run(["TEST_ONLY"], 1)
    assert "SECRET" not in str(error.value)
    cleanup.assert_called_once_with(process)


def test_tunnel_cleanup_error_does_not_hide_shutdown(setup, monkeypatch):
    c = make(setup)
    c.preflight()
    c.open(c.stop_at.isoformat())
    monkeypatch.setattr(control, "close_tunnel", Mock(side_effect=OSError("SECRET")))
    assert c.close(c.finish_at.isoformat()) == "TERMINATED"
    record = storage.unseal(next(c.audit.glob("shutdown-*.json")))
    assert record["tunnel_cleanup"] == "LOCAL_CLEANUP_FAILED"
    assert "SECRET" not in str(record)


def test_watchdog_rejects_tampered_lease_without_cloud(setup):
    c = make(setup)
    c.preflight()
    with pytest.raises(ContractError, match="WATCHDOG_LEASE_MISMATCH"):
        watchdog.watch(c.audit, "0" * 64, c.cloud)
    assert c.cloud.actions == []


def test_missing_rights_blocks_before_cloud(setup):
    c = make(setup)
    (c.audit.parent / "grant/grant.json").unlink()
    with pytest.raises((ContractError, OSError)):
        c.preflight()
    assert c.cloud.actions == []
