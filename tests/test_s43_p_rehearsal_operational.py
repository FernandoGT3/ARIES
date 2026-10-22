"""Offline integration tests for the concrete no-generation rehearsal entrypoint."""

from __future__ import annotations

import copy
import shutil
import sys
from dataclasses import asdict
from datetime import datetime, timedelta, timezone
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "extensions"))
sys.path.insert(0, str(ROOT / "experimental"))

from s39_p import storage  # noqa: E402
from s42_p import cloud as cloud_module  # noqa: E402
from s42_p import control  # noqa: E402
from s43_p import rehearsal_operational, safety  # noqa: E402
from test_s41_p import build  # noqa: E402
from test_s41_p import env as env  # noqa: E402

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
        else:
            raise AssertionError(args)
        if self.uncertain:
            raise ContractError("CLOUD_COMMAND_FAILED")
        return {"items": [copy.deepcopy(self.owner.value)]}


class FakeCloud(cloud_module.GCloud):
    provenance = "SIMULATED"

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


class FakeRehearsalControl:
    def __init__(self, *_args: Any, shutdown_plan: safety.ShutdownPlan, **_kwargs: Any) -> None:
        self.shutdown_plan = shutdown_plan
        self.loading_503_observed = False
        self.http_ready_verified = True
        self.model_discovery_verified = True
        self.calls: list[str] = []

    def preflight(self) -> SimpleNamespace:
        self.calls.append("preflight")
        return SimpleNamespace(evidence_reference="TEST_PREFLIGHT")

    def open(self, deadline: str) -> None:
        self.calls.append("open")
        assert deadline == self.shutdown_plan.planned_stop_utc

    def observe(self) -> SimpleNamespace:
        self.calls.append("observe")
        return SimpleNamespace(evidence_reference="TEST_OBSERVATION")

    def close(self, deadline: str) -> str:
        self.calls.append("close")
        assert deadline == self.shutdown_plan.termination_time_utc
        return "TERMINATED"


@pytest.fixture
def rehearsal_environment(env: Path) -> tuple[Path, FakeCloud]:
    plan_sha256 = build(
        env,
        mode="LIVE",
        session_seconds=1110,
        shutdown_reserve_seconds=300,
        deadline_utc=(START + timedelta(minutes=20)).isoformat(),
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
    for path in (ssh_key, api_key):
        path.write_text("0" * 64, encoding="ascii")
        path.chmod(0o600)
    config = control.Config(
        str(env / "plan"),
        plan_sha256,
        str(directory / "shutdown-authorization.json"),
        "LIVE",
        cloud_module.RESOURCE,
        cloud_module.INSTANCE_ID,
        cloud_module.firewall_fingerprint(FIREWALL_RULES),
        (1500, 1500, 1500),
        1.0,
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
    monkeypatch.setattr(rehearsal_operational, "utc", lambda: START)

    with pytest.raises(ContractError, match="FIREWALL_CHANGED"):
        rehearsal_operational.execute_rehearsal(
            directory,
            enable_live=True,
            cloud=fake,
            control_factory=FakeRehearsalControl,  # type: ignore[arg-type]
        )

    assert not any("set-scheduling" in call for call in fake.commands.calls)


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
