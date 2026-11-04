"""Offline integration tests for the concrete no-generation rehearsal entrypoint."""

from __future__ import annotations

import copy
import json
import shutil
import subprocess
import sys
from dataclasses import asdict
from datetime import datetime, timedelta, timezone
from pathlib import Path
from types import SimpleNamespace
from typing import Any
from unittest.mock import Mock

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "extensions"))
sys.path.insert(0, str(ROOT / "experimental"))

from s37_gcp.config import MODEL_SHA256, RUNTIME_COMMIT  # noqa: E402
from s37_gcp.transport import HttpTransport, Reply  # noqa: E402
from s39_p import storage  # noqa: E402
from s41_p.contracts import BINARY_SHA256  # noqa: E402
from s42_p import cloud as cloud_module  # noqa: E402
from s42_p import control  # noqa: E402
from s42_p import watchdog as watchdog_module  # noqa: E402
from s43_p import rehearsal, rehearsal_operational, safety  # noqa: E402
from test_s41_p import build, seal_again  # noqa: E402
from test_s41_p import env as env  # noqa: E402

from aries.classification.contracts import instant_from_json  # noqa: E402
from aries.contracts import ContractError  # noqa: E402
from aries.extraction.workflow import file_hash  # noqa: E402
from aries.preprocessing.contracts import fingerprint  # noqa: E402

START = datetime(2030, 1, 1, 12, 0, tzinfo=timezone.utc)
SESSION = "s43-p-no-generation-test"
FIREWALL_RULES = [
    {"name": "allow-iap-ssh", "priority": 1000},
    {"name": "deny-other-ingress", "priority": 2000},
    {"name": "default-allow-icmp", "priority": 65534},
    {"name": "default-allow-internal", "priority": 65534},
    {"name": "default-allow-rdp", "priority": 65534},
    {"name": "default-allow-ssh", "priority": 65534},
]


def instance(state: str = "TERMINATED") -> dict[str, Any]:
    return {
        "name": cloud_module.INSTANCE,
        "id": cloud_module.INSTANCE_ID,
        "selfLink": cloud_module.RESOURCE,
        "zone": f"{cloud_module.BASE}/zones/{cloud_module.ZONE}",
        "status": state,
        "machineType": f"{cloud_module.BASE}/zones/{cloud_module.ZONE}/machineTypes/e2-standard-8",
        "disks": [{"type": "PERSISTENT"}],
        "serviceAccounts": [],
        "metadata": {"items": [{"key": "enable-oslogin", "value": "TRUE"}]},
        "scheduling": {
            "automaticRestart": True,
            "onHostMaintenance": "MIGRATE",
            "preemptible": False,
            "provisioningModel": "STANDARD",
        },
    }


class FakeCommands:
    def __init__(self, owner: "FakeCloud") -> None:
        self.owner = owner
        self.calls: list[list[str]] = []
        self.uncertain = False

    def run(self, args: list[str], timeout: float) -> dict[str, Any]:
        assert timeout > 0
        self.calls.append(list(args))
        if "--clear-termination-time" in args:
            for key in ("terminationTime", "instanceTerminationAction", "maxRunDuration"):
                self.owner.value["scheduling"].pop(key, None)
        elif "set-scheduling" in args:
            termination = next(
                value.split("=", 1)[1] for value in args if value.startswith("--termination-time=")
            )
            self.owner.value["scheduling"].update(
                terminationTime=termination,
                instanceTerminationAction="STOP",
            )
        elif any(value.startswith("--command=") for value in args):
            return {
                "safe": True,
                "guest_timer": True,
                "guest_timer_contract_version": "s43-guest-timer-v1",
                "guest_timer_on_boot_seconds": 3300,
                "guest_timer_sha256": safety.guest_timer_expectation().timer_sha256,
                "guest_service_sha256": safety.guest_timer_expectation().service_sha256,
                "guest_timer_deadline_monotonic_usec": 3_300_000_000,
                "model_size": 12109566624,
                "available_bytes": 8 * 1024**3,
                "witness": [42, 1, 2, 3, 4, 5, 6],
                "model_sha256": MODEL_SHA256,
                "runtime_commit": RUNTIME_COMMIT,
                "binary_sha256": BINARY_SHA256,
                "loaded_binary_sha256": BINARY_SHA256,
            }
        else:
            raise AssertionError(args)
        if self.uncertain:
            raise ContractError("CLOUD_COMMAND_FAILED")
        return {"items": [copy.deepcopy(self.owner.value)]}

    def tunnel(self, args: list[str]) -> Mock:
        self.calls.append(list(args))
        process = Mock()
        process.poll.return_value = None
        return process


class FakeCloud(cloud_module.GCloud):
    provenance = "GCP_ADMINISTRATIVE"

    def __init__(self, value: dict[str, Any]) -> None:
        self.value = copy.deepcopy(value)
        self.commands = FakeCommands(self)  # type: ignore[assignment]

    def describe(self, timeout: float) -> dict[str, Any]:
        assert timeout > 0
        return copy.deepcopy(self.value)

    def operations(self, timeout: float) -> list[dict[str, Any]]:
        assert timeout > 0
        return []

    def firewall(self, timeout: float) -> dict[str, Any]:
        assert timeout > 0
        return {"items": copy.deepcopy(FIREWALL_RULES)}

    def change(self, action: str, timeout: float) -> dict[str, Any]:
        assert action in {"start", "stop"} and timeout > 0
        self.commands.calls.append([action])
        self.value["status"] = "RUNNING" if action == "start" else "TERMINATED"
        if action == "start":
            self.value["resourceStatus"] = {
                "scheduling": {"terminationTimestamp": self.value["scheduling"]["terminationTime"]}
            }
        else:
            self.value.pop("resourceStatus", None)
        return {"name": f"test-{action}", "status": "DONE"}


class FakeRehearsalControl:
    def __init__(
        self,
        *_args: Any,
        shutdown_plan: safety.ShutdownPlan,
        success_deadline: datetime,
        **kwargs: Any,
    ) -> None:
        self.shutdown_plan = shutdown_plan
        self.success_deadline = success_deadline
        self.audit = Path(_args[2])
        self.cloud = kwargs["cloud"]
        self.loading_503_observed = False
        self.http_ready_verified = True
        self.model_discovery_verified = True
        self.calls: list[str] = []

    def validate_before_scheduling(self) -> dict[str, Any]:
        self.calls.append("validate_before_scheduling")
        assert not self.audit.exists()
        return self.cloud.describe(1)

    def confirm_watchdog_lease_before_scheduling(self) -> None:
        self.calls.append("confirm_watchdog_lease_before_scheduling")

    def preflight(self) -> SimpleNamespace:
        self.calls.append("preflight")
        storage.create(self.audit)
        return SimpleNamespace(evidence_reference="TEST_PREFLIGHT")

    def open(self, deadline: str) -> None:
        self.calls.append("open")
        assert deadline == self.shutdown_plan.planned_stop_utc

    def observe(self) -> SimpleNamespace:
        self.calls.append("observe")
        return SimpleNamespace(evidence_reference="TEST_OBSERVATION")

    def close(self, deadline: str) -> str:
        self.calls.append("close")
        assert deadline == self.success_deadline.isoformat()
        return "TERMINATED"


class OfflineGovernedRehearsalControl(rehearsal.GovernedRehearsalControl):
    """Real S43/S42 composition with only watchdog replaced by an offline boundary."""

    def arm(self) -> None:
        self.validate_watchdog_lease_for_arm()
        assert self.lease is not None
        storage.save(self.audit / "lease.json", self.lease)
        self.watchdog = Mock()
        self.watchdog.poll.return_value = None


class FailingAfterStartControl(OfflineGovernedRehearsalControl):
    def probe(self, full: bool) -> dict[str, Any]:
        del full
        raise ContractError("TEST_GUEST_FAILURE")


class LegacyWatchdogWindowControl(OfflineGovernedRehearsalControl):
    """Reproduce the 390-second lease rejected in the pre-scheduling gate."""

    def watchdog_window(self, stop_at: datetime, finish_at: datetime) -> tuple[datetime, datetime]:
        return stop_at, finish_at


class DivergentWatchdogLeaseControl(OfflineGovernedRehearsalControl):
    """Return a different valid lease when the pre-scheduling confirmation repeats."""

    lease_builds = 0

    def watchdog_lease(self, stop_at: datetime, finish_at: datetime) -> dict[str, Any]:
        lease = super().watchdog_lease(stop_at, finish_at)
        self.lease_builds += 1
        if self.lease_builds > 1:
            lease["config_sha256"] = "f" * 64
        return lease


class WatchdogNotReadyControl(OfflineGovernedRehearsalControl):
    def arm(self) -> None:
        self.validate_watchdog_lease_for_arm()
        self.watchdog = Mock()
        self.watchdog.poll.return_value = 1
        raise ContractError("WATCHDOG_NOT_ARMED")


class WatchdogLeaseChangesAtArmControl(OfflineGovernedRehearsalControl):
    """Change the effective lease after scheduling but before watchdog delivery."""

    def arm(self) -> None:
        assert self.lease is not None
        self.lease = {**self.lease, "config_sha256": "f" * 64}
        super().arm()


class WatchdogDiesBeforeStartControl(OfflineGovernedRehearsalControl):
    def arm(self) -> None:
        super().arm()
        assert self.watchdog is not None
        self.watchdog.poll.return_value = 1


@pytest.fixture
def rehearsal_environment(env: Path) -> tuple[Path, FakeCloud]:
    plan_sha256 = build(
        env,
        mode="LIVE",
        session_seconds=1110,
        shutdown_reserve_seconds=300,
        deadline_utc=(START + timedelta(minutes=18, seconds=30)).isoformat(),
    )
    directory = storage.create(env / SESSION)
    clean = instance()
    consumed_plan = safety.prepare_shutdown_plan(
        clean,
        prepared_at_utc=(START - timedelta(hours=2)).isoformat(),
        start_not_before_utc=(START - timedelta(hours=1)).isoformat(),
        termination_time_utc=(START - timedelta(minutes=30)).isoformat(),
        shutdown_reserve_seconds=300,
        authorization_reference=f"{SESSION}:consumed",
    )
    consumed = instance()
    consumed["scheduling"].update(
        terminationTime=consumed_plan.termination_time_utc,
        instanceTerminationAction="STOP",
    )
    recovery_plan = safety.prepare_scheduling_recovery(
        consumed,
        consumed_plan,
        prepared_at_utc=(START - timedelta(minutes=10)).isoformat(),
        authorization_reference=f"{SESSION}:recovery",
    )
    plan = safety.prepare_shutdown_plan(
        clean,
        prepared_at_utc=(START - timedelta(minutes=10)).isoformat(),
        start_not_before_utc=START.isoformat(),
        termination_time_utc=(START + timedelta(minutes=18, seconds=30)).isoformat(),
        shutdown_reserve_seconds=300,
        authorization_reference=f"{SESSION}:rehearsal",
    )
    ssh_key = env / "ssh-key"
    api_key = env / "api-key"
    subprocess.run(
        ["ssh-keygen", "-q", "-t", "ed25519", "-N", "", "-f", str(ssh_key)],
        check=True,
        stdin=subprocess.DEVNULL,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    ssh_key.chmod(0o600)
    api_key.write_text("0" * 64, encoding="ascii")
    api_key.chmod(0o600)
    config = control.Config(
        str(env / "plan"),
        plan_sha256,
        str(directory / "shutdown-authorization.json"),
        "LIVE",
        cloud_module.RESOURCE,
        cloud_module.INSTANCE_ID,
        cloud_module.firewall_fingerprint(FIREWALL_RULES),
        (1500, 1500, 1500),
        0.7,
        "TEST_ESTIMATE",
        "TEST_PERMISSIONS",
        "TEST_GUEST_HISTORY",
        15,
        300,
        180,
        1024**3,
        str(ssh_key),
        str(api_key),
        control.software(),
        18080,
    )
    software: dict[str, str] = {}
    for relative in rehearsal_operational.REQUIRED_SOFTWARE:
        source = ROOT / relative
        target = env.parent / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source, target)
        software[relative] = file_hash(target)
    dossier = {
        "schema": rehearsal_operational.DOSSIER_SCHEMA,
        "session_id": SESSION,
        "baseline_git_sha": "0" * 40,
        "shutdown_plan_sha256": plan.sha256,
        "recovery_plan_sha256": recovery_plan.sha256,
        "config_sha256": fingerprint(asdict(config)),
        "execution": {"directory": str(env / f"{SESSION}-execution")},
        "bounds": {
            "maximum_vm_seconds": 1200,
            "operational_ceiling_utc": (START + timedelta(minutes=20)).isoformat(),
            "incident_deadline_utc": (START + timedelta(minutes=25)).isoformat(),
        },
        "budget": {"maximum_cost_usd": 1.0},
        "http": {
            "methods": ["GET"],
            "paths": ["/health", "/v1/models"],
            "maximum_generation_calls": 0,
        },
        "software": {"files": software},
    }
    storage.save(directory / "dossier.json", dossier)
    storage.save(directory / "shutdown-plan.json", asdict(plan))
    storage.save(directory / "recovery-plan.json", asdict(recovery_plan))
    storage.save(directory / "config.json", asdict(config))
    storage.save(
        directory / "recovery-authorization.json",
        {
            "schema": safety.RECOVERY_APPROVAL_SCHEMA,
            "recovery_plan_sha256": recovery_plan.sha256,
            "approved_by": "TEST_ONLY",
            "reference": recovery_plan.authorization_reference,
            "expires_at": (START + timedelta(minutes=30)).isoformat(),
            "revoked": False,
            "allow_clear_expired_scheduling": True,
        },
    )
    storage.save(
        directory / "shutdown-authorization.json",
        {
            "schema": safety.APPROVAL_SCHEMA,
            "plan_sha256": plan.sha256,
            "approved_by": "TEST_ONLY",
            "reference": plan.authorization_reference,
            "expires_at": (START + timedelta(minutes=25)).isoformat(),
            "revoked": False,
            "allow_set_scheduling": True,
            "allow_start": True,
            "allow_stop": True,
            "maximum_cost_usd": 1.0,
        },
    )
    storage.save(
        directory / "operations-approval.json",
        {
            "config_sha256": fingerprint(asdict(config)),
            "approved_by": "TEST_ONLY",
            "reference": plan.authorization_reference,
            "expires_at": (START + timedelta(minutes=25)).isoformat(),
            "revoked": False,
            "allow_start_stop": True,
        },
    )
    return directory, FakeCloud(consumed)


def test_prepare_is_offline_and_exposes_all_hashes(
    rehearsal_environment: tuple[Path, FakeCloud],
) -> None:
    directory, fake = rehearsal_environment
    result = rehearsal_operational.prepare_rehearsal(directory)
    assert result["status"] == "READY_FOR_HASH_BOUND_AUTHORIZATION"
    assert result["cloud_operations"] == result["generation_calls"] == 0
    assert result["dossier_sha256"] and result["recovery_plan_sha256"]
    assert fake.commands.calls == []


def test_recovery_then_rehearsal_use_separate_mutations_and_zero_generation(
    rehearsal_environment: tuple[Path, FakeCloud], monkeypatch: pytest.MonkeyPatch
) -> None:
    directory, fake = rehearsal_environment
    monkeypatch.setattr(rehearsal_operational, "utc", lambda: START)
    monkeypatch.setattr(rehearsal, "utc", lambda: START)
    recovered = rehearsal_operational.execute_recovery(
        directory, enable_live=True, cloud=fake, now=lambda: START
    )
    assert recovered["status"] == "RECOVERED"
    assert "terminationTime" not in fake.value["scheduling"]
    result = rehearsal_operational.execute_rehearsal(
        directory,
        enable_live=True,
        cloud=fake,
        control_factory=FakeRehearsalControl,  # type: ignore[arg-type]
    )
    assert result["status"] == "READY_NO_GENERATION"
    assert result["generation_calls"] == 0
    assert (
        fake.value["scheduling"]["terminationTime"]
        == (START + timedelta(minutes=18, seconds=30)).isoformat()
    )
    assert sum("set-scheduling" in call for call in fake.commands.calls) == 2


def test_uncertain_recovery_response_uses_readback_without_retry(
    rehearsal_environment: tuple[Path, FakeCloud],
) -> None:
    directory, fake = rehearsal_environment
    fake.commands.uncertain = True
    result = rehearsal_operational.execute_recovery(
        directory, enable_live=True, cloud=fake, now=lambda: START
    )
    assert result["status"] == "RECOVERED"
    assert len(fake.commands.calls) == 1


def test_live_actions_are_disabled_by_default(
    rehearsal_environment: tuple[Path, FakeCloud],
) -> None:
    directory, fake = rehearsal_environment
    with pytest.raises(ContractError, match="LIVE_RECOVERY_DISABLED_BY_DEFAULT"):
        rehearsal_operational.execute_recovery(directory, cloud=fake)
    with pytest.raises(ContractError, match="LIVE_REHEARSAL_DISABLED_BY_DEFAULT"):
        rehearsal_operational.execute_rehearsal(directory, cloud=fake)
    assert fake.commands.calls == []


def test_rehearsal_requires_dedicated_local_port(
    rehearsal_environment: tuple[Path, FakeCloud],
) -> None:
    directory, _ = rehearsal_environment
    value = storage.unseal(directory / "config.json")
    value["local_port"] = 8080
    (directory / "config.json").unlink()
    storage.save(directory / "config.json", value)
    with pytest.raises(ContractError, match="REHEARSAL_ARTIFACT_HASH_MISMATCH"):
        rehearsal_operational.prepare_rehearsal(directory)


def test_firewall_fingerprint_normalizes_array_wrapper_and_order() -> None:
    reversed_rules = list(reversed(FIREWALL_RULES))
    expected = cloud_module.firewall_fingerprint(FIREWALL_RULES)
    assert cloud_module.firewall_fingerprint({"items": reversed_rules}) == expected


@pytest.mark.parametrize("value", [[], {"items": []}])
def test_firewall_fingerprint_rejects_empty_policy(value: object) -> None:
    with pytest.raises(ContractError, match="FIREWALL_POLICY_EMPTY"):
        cloud_module.firewall_fingerprint(value)


def test_firewall_fingerprint_detects_add_remove_and_change() -> None:
    original = cloud_module.firewall_fingerprint(FIREWALL_RULES)
    assert cloud_module.firewall_fingerprint(FIREWALL_RULES[:1]) != original
    assert (
        cloud_module.firewall_fingerprint(
            [FIREWALL_RULES[0], {**FIREWALL_RULES[1], "priority": 2001}]
        )
        != original
    )
    assert (
        cloud_module.firewall_fingerprint([*FIREWALL_RULES, {"name": "new-rule", "priority": 3000}])
        != original
    )


def test_wrong_firewall_is_rejected_before_set_scheduling(
    rehearsal_environment: tuple[Path, FakeCloud], monkeypatch: pytest.MonkeyPatch
) -> None:
    directory, fake = rehearsal_environment
    monkeypatch.setattr(rehearsal_operational, "utc", lambda: START)
    monkeypatch.setattr(rehearsal, "utc", lambda: START)
    rehearsal_operational.execute_recovery(
        directory, enable_live=True, cloud=fake, now=lambda: START
    )
    mutation_count = len(fake.commands.calls)
    config = storage.unseal(directory / "config.json")
    config["firewall_sha256"] = cloud_module.firewall_fingerprint(
        [{"name": "stale-policy", "priority": 1000}]
    )
    storage.save(directory / "config-bad.json", config)
    dossier = storage.unseal(directory / "dossier.json")
    dossier["config_sha256"] = fingerprint(config)
    storage.save(directory / "dossier-bad.json", dossier)
    (directory / "config.json").unlink()
    (directory / "dossier.json").unlink()
    (directory / "config-bad.json").rename(directory / "config.json")
    (directory / "dossier-bad.json").rename(directory / "dossier.json")
    approval = storage.unseal(directory / "operations-approval.json")
    approval["config_sha256"] = fingerprint(config)
    (directory / "operations-approval.json").unlink()
    storage.save(directory / "operations-approval.json", approval)
    for key in ("terminationTime", "instanceTerminationAction", "maxRunDuration"):
        fake.value["scheduling"].pop(key, None)
    with pytest.raises(ContractError, match="FIREWALL_CHANGED"):
        rehearsal_operational.execute_rehearsal(
            directory,
            enable_live=True,
            cloud=fake,
        )

    assert len(fake.commands.calls) == mutation_count


def test_empty_firewall_baseline_is_rejected_as_invalid_config(
    rehearsal_environment: tuple[Path, FakeCloud],
) -> None:
    directory, _ = rehearsal_environment
    config = storage.unseal(directory / "config.json")
    config["firewall_sha256"] = fingerprint([])
    storage.save(directory / "config-empty.json", config)
    dossier = storage.unseal(directory / "dossier.json")
    dossier["config_sha256"] = fingerprint(config)
    storage.save(directory / "dossier-empty.json", dossier)
    (directory / "config.json").unlink()
    (directory / "dossier.json").unlink()
    (directory / "config-empty.json").rename(directory / "config.json")
    (directory / "dossier-empty.json").rename(directory / "dossier.json")

    with pytest.raises(ContractError, match="FIREWALL_BASELINE_EMPTY"):
        rehearsal_operational.prepare_rehearsal(directory)


def test_prepare_cli_validates_independent_output_without_cloud(
    rehearsal_environment: tuple[Path, FakeCloud], capsys: pytest.CaptureFixture[str]
) -> None:
    directory, fake = rehearsal_environment
    rehearsal_operational.main([str(directory)])
    result = json.loads(capsys.readouterr().out)
    assert result["status"] == "READY_FOR_HASH_BOUND_AUTHORIZATION"
    assert result["execution_directory"].endswith(f"{SESSION}-execution")
    assert result["cloud_operations"] == result["generation_calls"] == 0
    assert fake.commands.calls == []


def test_legacy_dossier_is_readable_but_cannot_execute(
    rehearsal_environment: tuple[Path, FakeCloud],
) -> None:
    directory, fake = rehearsal_environment
    dossier = storage.unseal(directory / "dossier.json")
    dossier["schema"] = rehearsal_operational.LEGACY_DOSSIER_SCHEMA
    dossier.pop("execution")
    seal_again(directory / "dossier.json", dossier)
    prepared = rehearsal_operational.prepare_rehearsal(directory)
    assert prepared["status"] == "READY_FOR_HASH_BOUND_AUTHORIZATION"
    with pytest.raises(ContractError, match="REHEARSAL_DOSSIER_VERSION_REQUIRED"):
        rehearsal_operational.execute_rehearsal(directory, enable_live=True, cloud=fake)
    assert fake.commands.calls == []


def test_output_inside_dossier_fails_before_cloud(
    rehearsal_environment: tuple[Path, FakeCloud],
) -> None:
    directory, fake = rehearsal_environment
    dossier = storage.unseal(directory / "dossier.json")
    dossier["execution"] = {"directory": str(directory / "audit")}
    seal_again(directory / "dossier.json", dossier)
    with pytest.raises(ContractError, match="OUTPUT_MUST_BE_NEW_AND_INDEPENDENT"):
        rehearsal_operational.prepare_rehearsal(directory)
    assert fake.commands.calls == []


def test_invalid_execution_directory_type_fails_before_cloud(
    rehearsal_environment: tuple[Path, FakeCloud],
) -> None:
    directory, fake = rehearsal_environment
    dossier = storage.unseal(directory / "dossier.json")
    dossier["execution"] = {"directory": ["not", "a", "path"]}
    seal_again(directory / "dossier.json", dossier)
    with pytest.raises(ContractError, match="REHEARSAL_DOSSIER_INVALID"):
        rehearsal_operational.prepare_rehearsal(directory)
    assert fake.commands.calls == []


def test_existing_output_fails_before_cloud(rehearsal_environment: tuple[Path, FakeCloud]) -> None:
    directory, fake = rehearsal_environment
    execution = Path(storage.unseal(directory / "dossier.json")["execution"]["directory"])
    execution.mkdir(mode=0o700)
    with pytest.raises(ContractError, match="OUTPUT_MUST_BE_NEW_AND_INDEPENDENT"):
        rehearsal_operational.prepare_rehearsal(directory)
    assert fake.commands.calls == []


def test_temporal_mismatch_fails_before_set_scheduling(
    rehearsal_environment: tuple[Path, FakeCloud],
) -> None:
    directory, fake = rehearsal_environment
    config = storage.unseal(directory / "config.json")
    plan_path = Path(config["plan_directory"]) / "plan.json"
    value = storage.unseal(plan_path)
    value["limits"]["session_seconds"] = 1200
    seal_again(plan_path, value)
    config["plan_sha256"] = fingerprint(value)
    seal_again(directory / "config.json", config)
    dossier = storage.unseal(directory / "dossier.json")
    dossier["config_sha256"] = fingerprint(config)
    seal_again(directory / "dossier.json", dossier)
    with pytest.raises(ContractError, match="S41_S43_TEMPORAL_PROJECTION_MISMATCH"):
        rehearsal_operational.prepare_rehearsal(directory)
    assert fake.commands.calls == []


def test_legacy_390_second_watchdog_window_fails_before_set_scheduling(
    rehearsal_environment: tuple[Path, FakeCloud], monkeypatch: pytest.MonkeyPatch
) -> None:
    directory, fake = rehearsal_environment
    monkeypatch.setattr(rehearsal_operational, "utc", lambda: START)
    monkeypatch.setattr(rehearsal, "utc", lambda: START)
    monkeypatch.setattr(control, "utc", lambda: START)
    rehearsal_operational.execute_recovery(
        directory, enable_live=True, cloud=fake, now=lambda: START
    )
    mutation_count = len(fake.commands.calls)

    with pytest.raises(ContractError, match="WATCHDOG_DEADLINE"):
        rehearsal_operational.execute_rehearsal(
            directory,
            enable_live=True,
            cloud=fake,
            control_factory=LegacyWatchdogWindowControl,
        )

    assert len(fake.commands.calls) == mutation_count
    assert [call for call in fake.commands.calls if call in [["start"], ["stop"]]] == []
    assert not Path(storage.unseal(directory / "dossier.json")["execution"]["directory"]).exists()


def test_corrected_watchdog_window_is_90_seconds_and_keeps_early_main_stop(
    rehearsal_environment: tuple[Path, FakeCloud], monkeypatch: pytest.MonkeyPatch
) -> None:
    directory, fake = rehearsal_environment
    monkeypatch.setattr(rehearsal, "utc", lambda: START)
    monkeypatch.setattr(control, "utc", lambda: START)
    inputs = rehearsal_operational._load_inputs(  # noqa: SLF001 - contract regression
        directory, required_authorizations=frozenset({"shutdown"})
    )
    session = OfflineGovernedRehearsalControl(
        inputs.config,
        inputs.operations_approval,
        inputs.execution_directory,
        shutdown_plan=inputs.plan,
        shutdown_authorization=inputs.shutdown_authorization,
        success_deadline=inputs.success_deadline,
        enable_mutations=True,
        cloud=fake,
    )
    session.validate_before_scheduling()
    lease = session.watchdog_lease(session.stop_at, session.finish_at)

    assert session.stop_at == START + timedelta(minutes=13, seconds=30)
    assert instant_from_json(lease["stop_at"]) == START + timedelta(minutes=18, seconds=30)
    assert instant_from_json(lease["finish_at"]) == START + timedelta(minutes=20)
    assert (
        instant_from_json(lease["finish_at"]) - instant_from_json(lease["stop_at"])
    ).total_seconds() == 90
    assert fake.commands.calls == []


def test_watchdog_lease_divergence_fails_before_set_scheduling(
    rehearsal_environment: tuple[Path, FakeCloud], monkeypatch: pytest.MonkeyPatch
) -> None:
    directory, fake = rehearsal_environment
    DivergentWatchdogLeaseControl.lease_builds = 0
    monkeypatch.setattr(rehearsal_operational, "utc", lambda: START)
    monkeypatch.setattr(rehearsal, "utc", lambda: START)
    monkeypatch.setattr(control, "utc", lambda: START)
    rehearsal_operational.execute_recovery(
        directory, enable_live=True, cloud=fake, now=lambda: START
    )
    mutation_count = len(fake.commands.calls)

    with pytest.raises(ContractError, match="WATCHDOG_LEASE_CHANGED_AFTER_PREFLIGHT"):
        rehearsal_operational.execute_rehearsal(
            directory,
            enable_live=True,
            cloud=fake,
            control_factory=DivergentWatchdogLeaseControl,
        )

    assert len(fake.commands.calls) == mutation_count
    assert [call for call in fake.commands.calls if call in [["start"], ["stop"]]] == []


def test_watchdog_finish_beyond_confirmation_ceiling_is_rejected() -> None:
    with pytest.raises(ContractError, match="WATCHDOG_DEADLINE"):
        watchdog_module.build_lease(
            provenance="GCP_ADMINISTRATIVE",
            config_sha256="0" * 64,
            stop_at=START,
            finish_at=START + timedelta(seconds=301),
        )


def test_rehearsal_too_close_to_planned_stop_fails_before_set_scheduling(
    rehearsal_environment: tuple[Path, FakeCloud], monkeypatch: pytest.MonkeyPatch
) -> None:
    directory, fake = rehearsal_environment
    too_late = START + timedelta(minutes=8, seconds=31)
    monkeypatch.setattr(rehearsal_operational, "utc", lambda: too_late)
    monkeypatch.setattr(rehearsal, "utc", lambda: too_late)
    monkeypatch.setattr(control, "utc", lambda: too_late)
    rehearsal_operational.execute_recovery(
        directory, enable_live=True, cloud=fake, now=lambda: too_late
    )
    mutation_count = len(fake.commands.calls)

    with pytest.raises(ContractError, match="SESSION_RESERVE_INSUFFICIENT"):
        rehearsal_operational.execute_rehearsal(
            directory,
            enable_live=True,
            cloud=fake,
            control_factory=OfflineGovernedRehearsalControl,
        )

    assert len(fake.commands.calls) == mutation_count
    assert [call for call in fake.commands.calls if call in [["start"], ["stop"]]] == []


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("shutdown_reserve_seconds", 210),
        ("deadline_utc", (START + timedelta(minutes=20)).isoformat()),
    ],
)
def test_concrete_cli_rejects_independent_s41_deadlines_before_cloud(
    rehearsal_environment: tuple[Path, FakeCloud],
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    field: str,
    value: object,
) -> None:
    directory, fake = rehearsal_environment
    config = storage.unseal(directory / "config.json")
    plan_path = Path(config["plan_directory"]) / "plan.json"
    plan = storage.unseal(plan_path)
    plan["limits"][field] = value
    seal_again(plan_path, plan)
    config["plan_sha256"] = fingerprint(plan)
    seal_again(directory / "config.json", config)
    dossier = storage.unseal(directory / "dossier.json")
    dossier["config_sha256"] = fingerprint(config)
    seal_again(directory / "dossier.json", dossier)
    monkeypatch.setattr(rehearsal_operational, "GCloud", lambda: fake)
    with pytest.raises(SystemExit):
        rehearsal_operational.main([str(directory), "--execute-live"])
    result = json.loads(capsys.readouterr().out)
    assert result["code"] == "S41_S43_TEMPORAL_PROJECTION_MISMATCH"
    assert fake.commands.calls == []
    assert not Path(dossier["execution"]["directory"]).exists()


def test_missing_rehearsal_authorization_fails_before_mutation(
    rehearsal_environment: tuple[Path, FakeCloud],
) -> None:
    directory, fake = rehearsal_environment
    (directory / "shutdown-authorization.json").unlink()
    with pytest.raises(ContractError, match="REHEARSAL_AUTHORIZATION_MISSING"):
        rehearsal_operational.execute_rehearsal(directory, enable_live=True, cloud=fake)
    assert fake.commands.calls == []


def test_uncertain_scheduling_uses_readback_without_mutation_retry(
    rehearsal_environment: tuple[Path, FakeCloud], monkeypatch: pytest.MonkeyPatch
) -> None:
    directory, fake = rehearsal_environment
    monkeypatch.setattr(rehearsal_operational, "utc", lambda: START)
    rehearsal_operational.execute_recovery(
        directory, enable_live=True, cloud=fake, now=lambda: START
    )
    fake.commands.uncertain = True
    result = rehearsal_operational.execute_rehearsal(
        directory,
        enable_live=True,
        cloud=fake,
        control_factory=FakeRehearsalControl,  # type: ignore[arg-type]
    )
    assert result["status"] == "READY_NO_GENERATION"
    assert sum("set-scheduling" in call for call in fake.commands.calls) == 2


def test_concrete_cli_simulates_full_no_generation_flow(
    rehearsal_environment: tuple[Path, FakeCloud],
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    directory, fake = rehearsal_environment
    monkeypatch.setattr(rehearsal_operational, "utc", lambda: START)
    monkeypatch.setattr(rehearsal, "utc", lambda: START)
    monkeypatch.setattr(control, "utc", lambda: START)
    monkeypatch.setattr(cloud_module, "utc", lambda: START)
    rehearsal_operational.execute_recovery(
        directory, enable_live=True, cloud=fake, now=lambda: START
    )
    http_calls: list[tuple[str, str]] = []

    def request(
        _self: HttpTransport,
        method: str,
        path: str,
        payload: dict[str, Any] | None = None,
    ) -> Reply:
        assert payload is None
        http_calls.append((method, path))
        if path == "/health":
            return Reply({"status": "ok"}, 0.01, 0.01)
        assert path == "/v1/models"
        return Reply({"data": [{"id": "gpt-oss-20b"}]}, 0.01, 0.01)

    monkeypatch.setattr(HttpTransport, "request", request)
    monkeypatch.setattr(control, "close_tunnel", lambda _process: None)
    monkeypatch.setattr(rehearsal_operational, "GCloud", lambda: fake)
    monkeypatch.setattr(
        rehearsal_operational, "GovernedRehearsalControl", OfflineGovernedRehearsalControl
    )
    rehearsal_operational.main([str(directory), "--execute-live"])
    result = json.loads(capsys.readouterr().out)
    execution = Path(storage.unseal(directory / "dossier.json")["execution"]["directory"])
    assert result["status"] == "READY_NO_GENERATION"
    assert result["shutdown"] == "TERMINATED"
    assert result["generation_calls"] == 0
    assert {path for method, path in http_calls if method == "GET"} == {
        "/health",
        "/v1/models",
    }
    assert [call for call in fake.commands.calls if call in [["start"], ["stop"]]] == [
        ["start"],
        ["stop"],
    ]
    assert fake.value["status"] == "TERMINATED"
    assert (execution / "start-intent.json").is_file()
    assert (execution / "rehearsal-result.json").is_file()
    assert not (directory / "rehearsal-result.json").exists()
    lease = storage.unseal(execution / "lease.json")
    assert instant_from_json(lease["stop_at"]) == START + timedelta(minutes=18, seconds=30)
    assert instant_from_json(lease["finish_at"]) == START + timedelta(minutes=20)


def test_watchdog_not_ready_blocks_start_after_scheduling(
    rehearsal_environment: tuple[Path, FakeCloud], monkeypatch: pytest.MonkeyPatch
) -> None:
    directory, fake = rehearsal_environment
    monkeypatch.setattr(rehearsal_operational, "utc", lambda: START)
    monkeypatch.setattr(rehearsal, "utc", lambda: START)
    monkeypatch.setattr(control, "utc", lambda: START)
    rehearsal_operational.execute_recovery(
        directory, enable_live=True, cloud=fake, now=lambda: START
    )
    mutation_count = len(fake.commands.calls)

    with pytest.raises(ContractError, match="WATCHDOG_NOT_ARMED"):
        rehearsal_operational.execute_rehearsal(
            directory,
            enable_live=True,
            cloud=fake,
            control_factory=WatchdogNotReadyControl,
        )

    assert len(fake.commands.calls) == mutation_count + 1
    assert [call for call in fake.commands.calls if call in [["start"], ["stop"]]] == []
    execution = Path(storage.unseal(directory / "dossier.json")["execution"]["directory"])
    assert not (execution / "start-intent.json").exists()


def test_watchdog_lease_change_at_arm_is_rejected_before_delivery_or_start(
    rehearsal_environment: tuple[Path, FakeCloud], monkeypatch: pytest.MonkeyPatch
) -> None:
    directory, fake = rehearsal_environment
    monkeypatch.setattr(rehearsal_operational, "utc", lambda: START)
    monkeypatch.setattr(rehearsal, "utc", lambda: START)
    monkeypatch.setattr(control, "utc", lambda: START)
    rehearsal_operational.execute_recovery(
        directory, enable_live=True, cloud=fake, now=lambda: START
    )
    mutation_count = len(fake.commands.calls)

    with pytest.raises(ContractError, match="WATCHDOG_LEASE_CHANGED_AFTER_PREFLIGHT"):
        rehearsal_operational.execute_rehearsal(
            directory,
            enable_live=True,
            cloud=fake,
            control_factory=WatchdogLeaseChangesAtArmControl,
        )

    assert len(fake.commands.calls) == mutation_count + 1
    assert [call for call in fake.commands.calls if call in [["start"], ["stop"]]] == []
    execution = Path(storage.unseal(directory / "dossier.json")["execution"]["directory"])
    assert not (execution / "lease.json").exists()
    assert not (execution / "start-intent.json").exists()


def test_watchdog_death_before_start_blocks_start(
    rehearsal_environment: tuple[Path, FakeCloud], monkeypatch: pytest.MonkeyPatch
) -> None:
    directory, fake = rehearsal_environment
    monkeypatch.setattr(rehearsal_operational, "utc", lambda: START)
    monkeypatch.setattr(rehearsal, "utc", lambda: START)
    monkeypatch.setattr(control, "utc", lambda: START)
    rehearsal_operational.execute_recovery(
        directory, enable_live=True, cloud=fake, now=lambda: START
    )
    mutation_count = len(fake.commands.calls)

    with pytest.raises(ContractError, match="WATCHDOG_LOST"):
        rehearsal_operational.execute_rehearsal(
            directory,
            enable_live=True,
            cloud=fake,
            control_factory=WatchdogDiesBeforeStartControl,
        )

    assert len(fake.commands.calls) == mutation_count + 1
    assert [call for call in fake.commands.calls if call in [["start"], ["stop"]]] == []
    execution = Path(storage.unseal(directory / "dossier.json")["execution"]["directory"])
    assert not (execution / "start-intent.json").exists()


def test_failure_after_simulated_start_still_stops_and_confirms_terminated(
    rehearsal_environment: tuple[Path, FakeCloud], monkeypatch: pytest.MonkeyPatch
) -> None:
    directory, fake = rehearsal_environment
    monkeypatch.setattr(rehearsal_operational, "utc", lambda: START)
    monkeypatch.setattr(rehearsal, "utc", lambda: START)
    monkeypatch.setattr(control, "utc", lambda: START)
    monkeypatch.setattr(cloud_module, "utc", lambda: START)
    rehearsal_operational.execute_recovery(
        directory, enable_live=True, cloud=fake, now=lambda: START
    )
    monkeypatch.setattr(
        HttpTransport,
        "request",
        lambda _self, _method, path, _payload=None: Reply(
            {"status": "ok"} if path == "/health" else {"data": [{"id": "gpt-oss-20b"}]},
            0.01,
            0.01,
        ),
    )
    monkeypatch.setattr(control, "close_tunnel", lambda _process: None)
    with pytest.raises(ContractError, match="TEST_GUEST_FAILURE"):
        rehearsal_operational.execute_rehearsal(
            directory,
            enable_live=True,
            cloud=fake,
            control_factory=FailingAfterStartControl,
        )
    assert [call for call in fake.commands.calls if call in [["start"], ["stop"]]] == [
        ["start"],
        ["stop"],
    ]
    assert fake.value["status"] == "TERMINATED"
    execution = Path(storage.unseal(directory / "dossier.json")["execution"]["directory"])
    assert (execution / "start-intent.json").is_file()
    assert any(execution.glob("shutdown-*.json"))


def test_shutdown_failure_is_reported_after_simulated_start(
    rehearsal_environment: tuple[Path, FakeCloud], monkeypatch: pytest.MonkeyPatch
) -> None:
    directory, fake = rehearsal_environment
    monkeypatch.setattr(rehearsal_operational, "utc", lambda: START)
    monkeypatch.setattr(rehearsal, "utc", lambda: START)
    monkeypatch.setattr(control, "utc", lambda: START)
    rehearsal_operational.execute_recovery(
        directory, enable_live=True, cloud=fake, now=lambda: START
    )
    monkeypatch.setattr(
        HttpTransport,
        "request",
        lambda _self, _method, path, _payload=None: Reply(
            {"status": "ok"} if path == "/health" else {"data": [{"id": "gpt-oss-20b"}]},
            0.01,
            0.01,
        ),
    )
    monkeypatch.setattr(control, "close_tunnel", lambda _process: None)

    def unconfirmed_shutdown(
        _cloud: FakeCloud, _deadline: datetime, **_kwargs: Any
    ) -> tuple[str, dict[str, Any]]:
        fake.commands.calls.append(["stop"])
        return "SHUTDOWN_UNCONFIRMED", {"state": "RUNNING", "provenance": "SIMULATED"}

    monkeypatch.setattr(control, "stop_confirm", unconfirmed_shutdown)
    with pytest.raises(ContractError, match="REHEARSAL_SHUTDOWN_UNCONFIRMED"):
        rehearsal_operational.execute_rehearsal(
            directory,
            enable_live=True,
            cloud=fake,
            control_factory=OfflineGovernedRehearsalControl,
        )
    assert [call for call in fake.commands.calls if call in [["start"], ["stop"]]] == [
        ["start"],
        ["stop"],
    ]
    assert fake.value["status"] == "RUNNING"
