"""Offline integration tests for the concrete S43-P maintenance adapter."""

from __future__ import annotations

import copy
import shutil
import subprocess
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any
from unittest.mock import Mock

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "extensions"))
sys.path.insert(0, str(ROOT / "experimental"))

from s37_gcp.config import MODEL_SHA256, RUNTIME_COMMIT  # noqa: E402
from s39_p import storage  # noqa: E402
from s41_p.contracts import BINARY_SHA256  # noqa: E402
from s42_p import cloud as cloud_module  # noqa: E402
from s43_p import operational, safety  # noqa: E402

from aries.contracts import ContractError  # noqa: E402
from aries.extraction.workflow import file_hash  # noqa: E402
from aries.preprocessing.contracts import fingerprint  # noqa: E402

SESSION = "s43-p-maintenance-operational-test"
START = datetime(2030, 1, 1, 12, 0, tzinfo=timezone.utc)
FIREWALL = {"items": [{"name": "test-iap-ssh"}]}


def instance(state: str = "TERMINATED") -> dict[str, Any]:
    return {
        "name": cloud_module.INSTANCE,
        "id": cloud_module.INSTANCE_ID,
        "selfLink": cloud_module.RESOURCE,
        "zone": f"{cloud_module.BASE}/zones/{cloud_module.ZONE}",
        "status": state,
        "scheduling": {
            "automaticRestart": True,
            "onHostMaintenance": "MIGRATE",
            "preemptible": False,
            "provisioningModel": "STANDARD",
        },
    }


class FakeWatchdog:
    def __init__(self, *, alive: bool = True) -> None:
        self.is_alive = alive
        self.lease: dict[str, Any] | None = None
        self.claims = 0
        self.completions = 0
        self.prestart_closes = 0

    def arm(self, lease: dict[str, Any]) -> None:
        self.lease = dict(lease)

    def alive(self) -> bool:
        return self.is_alive

    def claim_start(self) -> None:
        self.claims += 1

    def complete(self) -> None:
        self.completions += 1
        self.is_alive = False

    def close_prestart(self) -> None:
        self.prestart_closes += 1
        self.is_alive = False


class FakeCommands:
    def __init__(self, owner: "FakeCloud") -> None:
        self.owner = owner
        self.run_calls: list[list[str]] = []
        self.status_calls: list[list[str]] = []
        self.status_failure: str | None = None
        self.attestation_changes: dict[str, Any] = {}
        self.uncertain_scheduling = False

    def run(self, args: list[str], timeout: float) -> dict[str, Any]:
        assert timeout > 0
        self.run_calls.append(list(args))
        if "set-scheduling" in args:
            termination = next(
                arg.split("=", 1)[1] for arg in args if arg.startswith("--termination-time=")
            )
            self.owner.value["scheduling"].update(
                terminationTime=termination,
                instanceTerminationAction="STOP",
            )
            if self.uncertain_scheduling:
                raise ContractError("CLOUD_COMMAND_FAILED")
            return {"items": [copy.deepcopy(self.owner.value)]}
        if any("sudo -n python3 -c" in arg for arg in args):
            expected = safety.guest_timer_expectation()
            result = {
                "safe": True,
                "model_size": 12_109_566_624,
                "model_sha256": MODEL_SHA256,
                "runtime_commit": RUNTIME_COMMIT,
                "binary_sha256": BINARY_SHA256,
                "loaded_binary_sha256": BINARY_SHA256,
                "guest_timer": True,
                "guest_timer_contract_version": expected.contract_version,
                "guest_timer_on_boot_seconds": expected.on_boot_seconds,
                "guest_timer_sha256": expected.timer_sha256,
                "guest_service_sha256": expected.service_sha256,
                "guest_timer_deadline_monotonic_usec": 3_300_000_000,
            }
            result.update(self.attestation_changes)
            return result
        raise AssertionError(f"unexpected JSON command: {args}")

    def status(self, args: list[str], timeout: float) -> tuple[bool, str, bool]:
        assert timeout > 0
        self.status_calls.append(list(args))
        if self.status_failure is not None:
            return False, self.status_failure, False
        return True, "READY", False


class FakeCloud(cloud_module.GCloud):
    provenance = "SIMULATED"

    def __init__(self, plan: safety.ShutdownPlan) -> None:
        self.plan = plan
        self.value = instance()
        self.fake_commands = FakeCommands(self)
        self.commands = self.fake_commands  # type: ignore[assignment]
        self.actions: list[str] = []
        self.pending_operations: list[dict[str, Any]] = []
        self.start_uncertain = False
        self.running_timestamps: list[object] = ["EXPECTED"] * 20

    def operations(self, timeout: float) -> list[dict[str, Any]]:
        assert timeout > 0
        return copy.deepcopy(self.pending_operations)

    def firewall(self, timeout: float) -> dict[str, Any]:
        assert timeout > 0
        return copy.deepcopy(FIREWALL)

    def describe(self, timeout: float) -> dict[str, Any]:
        assert timeout > 0
        value = copy.deepcopy(self.value)
        if value["status"] == "RUNNING":
            timestamp = self.running_timestamps.pop(0) if self.running_timestamps else "EXPECTED"
            if timestamp != "ABSENT":
                value["resourceStatus"] = {
                    "scheduling": {
                        "terminationTimestamp": (
                            self.plan.termination_time_utc if timestamp == "EXPECTED" else timestamp
                        )
                    }
                }
        cloud_module.identity(value)
        return value

    def change(self, action: str, timeout: float) -> dict[str, Any]:
        assert timeout > 0
        self.actions.append(action)
        if action == "start":
            self.value["status"] = "RUNNING"
            if self.start_uncertain:
                raise ContractError("CLOUD_COMMAND_FAILED")
        elif action == "stop":
            self.value["status"] = "TERMINATED"
        else:
            raise AssertionError(action)
        return {"name": "test-operation", "status": "DONE"}


def copy_required_software(tmp_path: Path) -> dict[str, str]:
    result: dict[str, str] = {}
    for relative in operational.REQUIRED_SOFTWARE:
        source = ROOT / relative
        target = tmp_path / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source, target)
        result[relative] = file_hash(target)
    return result


@pytest.fixture
def environment(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> tuple[Path, safety.ShutdownPlan]:
    monkeypatch.chdir(tmp_path)
    software = copy_required_software(tmp_path)
    (tmp_path / "data").mkdir()
    directory = storage.create(tmp_path / "data" / SESSION)
    key = tmp_path / "ssh-key"
    subprocess.run(
        ["ssh-keygen", "-q", "-t", "ed25519", "-N", "", "-f", str(key)],
        check=True,
        stdin=subprocess.DEVNULL,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    key.chmod(0o600)
    plan = safety.prepare_shutdown_plan(
        instance(),
        prepared_at_utc=(START - timedelta(minutes=1)).isoformat(),
        start_not_before_utc=START.isoformat(),
        termination_time_utc=(START + timedelta(minutes=18, seconds=30)).isoformat(),
        shutdown_reserve_seconds=300,
        authorization_reference=f"{SESSION}:test-approval",
    )
    storage.save(
        directory / "shutdown-plan.json",
        plan.to_mapping() if hasattr(plan, "to_mapping") else plan.__dict__,
    )
    dossier = {
        "schema": "s43-protected-maintenance-advance-dossier-v1",
        "session_id": SESSION,
        "shutdown_plan_sha256": plan.sha256,
        "bounds": {
            "maximum_vm_seconds": 1200,
            "operational_ceiling_utc": (START + timedelta(minutes=20)).isoformat(),
        },
        "budget": {"maximum_cost_usd": 1.0},
        "ssh_iap": {"ssh_key_path": str(key), "firewall_sha256": fingerprint(FIREWALL)},
        "software": {"files": software},
    }
    storage.save(directory / "dossier.json", dossier)
    storage.save(
        directory / "shutdown-authorization.json",
        {
            "schema": safety.APPROVAL_SCHEMA,
            "plan_sha256": plan.sha256,
            "approved_by": "TEST_ONLY",
            "reference": plan.authorization_reference,
            "expires_at": (START + timedelta(minutes=21)).isoformat(),
            "revoked": False,
            "allow_set_scheduling": True,
            "allow_start": True,
            "allow_stop": True,
            "maximum_cost_usd": 1.0,
        },
    )
    return directory, plan


def run(
    environment: tuple[Path, safety.ShutdownPlan],
    monkeypatch: pytest.MonkeyPatch,
    *,
    fake: FakeCloud | None = None,
    watchdog: FakeWatchdog | None = None,
    now: datetime = START,
) -> tuple[dict[str, Any], FakeCloud, FakeWatchdog]:
    directory, plan = environment
    fake = fake or FakeCloud(plan)
    watchdog = watchdog or FakeWatchdog()
    monkeypatch.setattr(cloud_module.time, "sleep", lambda _seconds: None)
    result = operational.execute_maintenance(
        directory,
        enable_live=True,
        cloud=fake,
        watchdog=watchdog,
        now=lambda: now,
        sleep=lambda _seconds: None,
    )
    return result, fake, watchdog


def test_dry_run_entrypoint_prepares_without_cloud_or_authorization(
    environment: tuple[Path, safety.ShutdownPlan],
) -> None:
    directory, _ = environment
    (directory / "shutdown-authorization.json").unlink()
    result = operational.prepare_maintenance(directory)
    assert result["status"] == "READY_FOR_HASH_BOUND_AUTHORIZATION"
    assert result["cloud_operations"] == result["generation_calls"] == 0


def test_cli_defaults_to_dry_run(
    environment: tuple[Path, safety.ShutdownPlan], capsys: pytest.CaptureFixture[str]
) -> None:
    operational.main([str(environment[0])])
    assert '"status": "READY_FOR_HASH_BOUND_AUTHORIZATION"' in capsys.readouterr().out


def test_live_execution_is_disabled_by_default(
    environment: tuple[Path, safety.ShutdownPlan],
) -> None:
    with pytest.raises(ContractError, match="LIVE_MAINTENANCE_DISABLED_BY_DEFAULT"):
        operational.execute_maintenance(environment[0])


def test_missing_public_key_is_rejected_before_s43_cloud_reads(
    environment: tuple[Path, safety.ShutdownPlan], monkeypatch: pytest.MonkeyPatch
) -> None:
    directory, plan = environment
    Path(str(directory.parent.parent / "ssh-key") + ".pub").unlink()
    fake = FakeCloud(plan)
    fake.operations = Mock(side_effect=AssertionError("NO CLOUD BEFORE KEYPAIR"))
    fake.describe = Mock(side_effect=AssertionError("NO CLOUD BEFORE KEYPAIR"))
    fake.firewall = Mock(side_effect=AssertionError("NO CLOUD BEFORE KEYPAIR"))
    with pytest.raises(ContractError, match="SSH_PUBLIC_KEY_REQUIRED"):
        run(environment, monkeypatch, fake=fake)
    fake.operations.assert_not_called()
    fake.describe.assert_not_called()
    fake.firewall.assert_not_called()


def test_concrete_adapter_end_to_end_success(
    environment: tuple[Path, safety.ShutdownPlan], monkeypatch: pytest.MonkeyPatch
) -> None:
    result, fake, watchdog = run(environment, monkeypatch)
    assert result["status"] == "MAINTENANCE_SUCCEEDED"
    assert result["generation_calls"] == 0
    assert fake.actions == ["start", "stop"]
    assert watchdog.claims == watchdog.completions == 1
    events = operational.AppendOnlyEventLog(environment[0], SESSION).events()
    assert events[0]["kind"] == "START_INTENT"
    assert events[-1]["kind"] == "SHUTDOWN"
    assert sum(event["kind"] == "START_ACCEPTED" for event in events) == 1
    assert any("compute" in call and "scp" in call for call in fake.fake_commands.status_calls)
    assert not any("generate" in " ".join(call).lower() for call in fake.fake_commands.status_calls)


def test_uncertain_scheduling_response_uses_readback_without_retry(
    environment: tuple[Path, safety.ShutdownPlan], monkeypatch: pytest.MonkeyPatch
) -> None:
    fake = FakeCloud(environment[1])
    fake.fake_commands.uncertain_scheduling = True
    result, fake, _ = run(environment, monkeypatch, fake=fake)
    assert result["status"] == "MAINTENANCE_SUCCEEDED"
    assert sum("set-scheduling" in call for call in fake.fake_commands.run_calls) == 1


def test_start_uncertainty_still_requests_stop_once(
    environment: tuple[Path, safety.ShutdownPlan], monkeypatch: pytest.MonkeyPatch
) -> None:
    fake = FakeCloud(environment[1])
    fake.start_uncertain = True
    with pytest.raises(ContractError, match="CLOUD_COMMAND_FAILED"):
        run(environment, monkeypatch, fake=fake)
    assert fake.actions == ["start", "stop"]
    assert operational.AppendOnlyEventLog(environment[0], SESSION).latest("SHUTDOWN") is not None


def test_missing_termination_timestamp_is_bounded_then_accepted(
    environment: tuple[Path, safety.ShutdownPlan], monkeypatch: pytest.MonkeyPatch
) -> None:
    fake = FakeCloud(environment[1])
    fake.running_timestamps = ["ABSENT", "ABSENT", "EXPECTED", "EXPECTED"]
    result, _, _ = run(environment, monkeypatch, fake=fake)
    assert result["status"] == "MAINTENANCE_SUCCEEDED"
    readiness = [
        event["payload"]
        for event in operational.AppendOnlyEventLog(environment[0], SESSION).events()
        if event["kind"] == "ADMIN_READINESS"
    ]
    assert [item["result"] for item in readiness] == [
        "TERMINATION_TIMESTAMP_NOT_OBSERVED",
        "VERIFIED",
    ]


@pytest.mark.parametrize("timestamp", ["not-a-time", "2030-01-01T12:19:30+00:00"])
def test_invalid_or_divergent_timestamp_stops(
    environment: tuple[Path, safety.ShutdownPlan],
    monkeypatch: pytest.MonkeyPatch,
    timestamp: str,
) -> None:
    fake = FakeCloud(environment[1])
    fake.running_timestamps = [timestamp, timestamp]
    code = (
        "TERMINATION_TIMESTAMP_INVALID"
        if timestamp == "not-a-time"
        else "TERMINATION_TIMESTAMP_MISMATCH"
    )
    with pytest.raises(ContractError, match=code):
        run(environment, monkeypatch, fake=fake)
    assert fake.actions == ["start", "stop"]


@pytest.mark.parametrize(
    ("code", "expected"),
    [
        ("SSH_ACCESS_DENIED", "SSH_ACCESS_DENIED"),
        ("SSH_HOST_KEY_REJECTED", "SSH_HOST_KEY_REJECTED"),
    ],
)
def test_permanent_ssh_failures_stop_before_install(
    environment: tuple[Path, safety.ShutdownPlan],
    monkeypatch: pytest.MonkeyPatch,
    code: str,
    expected: str,
) -> None:
    fake = FakeCloud(environment[1])
    fake.fake_commands.status_failure = code
    with pytest.raises(ContractError, match=expected):
        run(environment, monkeypatch, fake=fake)
    assert fake.actions == ["start", "stop"]
    assert not any("scp" in call for call in fake.fake_commands.status_calls)


def test_installer_failure_stops(
    environment: tuple[Path, safety.ShutdownPlan], monkeypatch: pytest.MonkeyPatch
) -> None:
    fake = FakeCloud(environment[1])
    original = fake.fake_commands.status

    def fail_installer(args: list[str], timeout: float) -> tuple[bool, str, bool]:
        if "ssh" in args and any("install_s43_safety.sh" in arg for arg in args):
            fake.fake_commands.status_calls.append(list(args))
            return False, "SSH_FAILURE_UNCLASSIFIED", False
        return original(args, timeout)

    fake.fake_commands.status = fail_installer  # type: ignore[method-assign]
    with pytest.raises(ContractError, match="GUEST_TIMER_INSTALL_FAILED"):
        run(environment, monkeypatch, fake=fake)
    assert fake.actions == ["start", "stop"]


def test_timer_hash_mismatch_stops_without_success_receipt(
    environment: tuple[Path, safety.ShutdownPlan], monkeypatch: pytest.MonkeyPatch
) -> None:
    fake = FakeCloud(environment[1])
    fake.fake_commands.attestation_changes = {"guest_timer_sha256": "0" * 64}
    with pytest.raises(ContractError, match="GUEST_TIMER_ATTESTATION_MISMATCH"):
        run(environment, monkeypatch, fake=fake)
    assert fake.actions == ["start", "stop"]
    assert not (environment[0] / "maintenance-result.json").exists()


def test_guest_identity_mismatch_stops(
    environment: tuple[Path, safety.ShutdownPlan], monkeypatch: pytest.MonkeyPatch
) -> None:
    fake = FakeCloud(environment[1])
    fake.fake_commands.attestation_changes = {"runtime_commit": "0" * 40}
    with pytest.raises(ContractError, match="GUEST_IDENTITY_MISMATCH"):
        run(environment, monkeypatch, fake=fake)
    assert fake.actions == ["start", "stop"]


def test_watchdog_loss_prevents_start(
    environment: tuple[Path, safety.ShutdownPlan], monkeypatch: pytest.MonkeyPatch
) -> None:
    fake = FakeCloud(environment[1])
    watchdog = FakeWatchdog(alive=False)
    with pytest.raises(ContractError, match="WATCHDOG_LOST"):
        run(environment, monkeypatch, fake=fake, watchdog=watchdog)
    assert fake.actions == []
    assert operational.AppendOnlyEventLog(environment[0], SESSION).latest("START_INTENT") is None


@pytest.mark.parametrize(
    ("now", "code"),
    [
        (START - timedelta(seconds=1), "SESSION_START_NOT_YET_AUTHORIZED"),
        (START + timedelta(minutes=9), "MAINTENANCE_RESERVE_INSUFFICIENT"),
    ],
)
def test_window_gates_fail_before_scheduling_or_start(
    environment: tuple[Path, safety.ShutdownPlan],
    monkeypatch: pytest.MonkeyPatch,
    now: datetime,
    code: str,
) -> None:
    fake = FakeCloud(environment[1])
    with pytest.raises(ContractError, match=code):
        run(environment, monkeypatch, fake=fake, now=now)
    assert fake.fake_commands.run_calls == []
    assert fake.actions == []


def test_revoked_authorization_and_concurrent_operation_fail_before_mutation(
    environment: tuple[Path, safety.ShutdownPlan], monkeypatch: pytest.MonkeyPatch
) -> None:
    authorization = storage.unseal(environment[0] / "shutdown-authorization.json")
    authorization["revoked"] = True
    (environment[0] / "shutdown-authorization.json").unlink()
    storage.save(environment[0] / "shutdown-authorization.json", authorization)
    fake = FakeCloud(environment[1])
    with pytest.raises(ContractError, match="MAINTENANCE_AUTHORIZATION_INVALID"):
        run(environment, monkeypatch, fake=fake)
    assert fake.fake_commands.run_calls == fake.actions == []


def test_concurrent_operation_fails_before_mutation(
    environment: tuple[Path, safety.ShutdownPlan], monkeypatch: pytest.MonkeyPatch
) -> None:
    fake = FakeCloud(environment[1])
    fake.pending_operations = [{"name": "other-operation"}]
    with pytest.raises(ContractError, match="CONCURRENT_OPERATION"):
        run(environment, monkeypatch, fake=fake)
    assert fake.fake_commands.run_calls == fake.actions == []


def test_dossier_or_software_hash_divergence_is_rejected(
    environment: tuple[Path, safety.ShutdownPlan], monkeypatch: pytest.MonkeyPatch
) -> None:
    path = Path(next(iter(operational.REQUIRED_SOFTWARE)))
    path.write_text(path.read_text(encoding="utf-8") + "\n# changed\n", encoding="utf-8")
    fake = FakeCloud(environment[1])
    with pytest.raises(ContractError, match="OPERATIONAL_SOFTWARE_CHANGED"):
        run(environment, monkeypatch, fake=fake)
    assert fake.actions == []


def test_wrong_instance_or_scheduling_is_rejected_before_mutation(
    environment: tuple[Path, safety.ShutdownPlan], monkeypatch: pytest.MonkeyPatch
) -> None:
    fake = FakeCloud(environment[1])
    fake.value["id"] = "wrong"
    with pytest.raises(ContractError, match="RESOURCE_IDENTITY_MISMATCH"):
        run(environment, monkeypatch, fake=fake)
    assert fake.actions == []

    fake = FakeCloud(environment[1])
    fake.value["scheduling"]["automaticRestart"] = False
    with pytest.raises(ContractError, match="SCHEDULING_CONCURRENT_CHANGE"):
        run(environment, monkeypatch, fake=fake)
    assert fake.actions == []


def test_scp_command_is_strict_iap_and_fixed_destination(
    environment: tuple[Path, safety.ShutdownPlan], monkeypatch: pytest.MonkeyPatch
) -> None:
    _, fake, _ = run(environment, monkeypatch)
    scp = next(call for call in fake.fake_commands.status_calls if "scp" in call)
    assert "--tunnel-through-iap" in scp
    assert "--strict-host-key-checking=yes" in scp
    assert "--scp-flag=-oBatchMode=yes" in scp
    assert any(arg.startswith("aries-llm-dev:/tmp/aries-s43-maintenance-") for arg in scp)


def test_structured_status_boundary_returns_only_sanitized_result() -> None:
    assert cloud_module.Commands().status(["/bin/true"], 1) == (True, "READY", False)
    assert cloud_module.Commands().status(["/bin/false"], 1) == (
        False,
        "SSH_FAILURE_UNCLASSIFIED",
        False,
    )
