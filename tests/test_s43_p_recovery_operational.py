from __future__ import annotations

import copy
from dataclasses import asdict
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

import pytest
from s39_p import storage
from s42_p import cloud as cloud_module
from s43_p import recovery_operational, safety

from aries.contracts import ContractError
from aries.extraction.workflow import file_hash

NOW = datetime(2030, 1, 1, 14, 0, tzinfo=timezone.utc)
FIREWALL = [{"name": "allow-iap", "priority": 1000}]


def instance(*, state: str = "TERMINATED", residual: bool = True) -> dict[str, Any]:
    value: dict[str, Any] = {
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
    if residual:
        value["scheduling"].update(
            terminationTime="2030-01-01T13:00:00Z",
            instanceTerminationAction="STOP",
        )
    return value


class Commands:
    def __init__(self, owner: "Cloud") -> None:
        self.owner = owner
        self.calls: list[list[str]] = []

    def run(self, args: list[str], timeout: float) -> dict[str, Any]:
        assert timeout > 0
        self.calls.append(args)
        assert (self.owner.output / "claim.json").is_file()
        assert (self.owner.output / "intent.json").is_file()
        assert (self.owner.output / "consumption.json").is_file()
        if self.owner.apply_mutation:
            for key in ("terminationTime", "instanceTerminationAction", "maxRunDuration"):
                self.owner.value["scheduling"].pop(key, None)
        if self.owner.uncertain:
            raise ContractError("CLOUD_COMMAND_FAILED")
        return {"status": "DONE"}


class Cloud(cloud_module.GCloud):
    def __init__(
        self,
        value: dict[str, Any],
        output: Path,
        *,
        operations: bool = False,
        uncertain: bool = False,
        apply_mutation: bool = True,
        post_readback_unavailable: bool = False,
    ) -> None:
        self.value = copy.deepcopy(value)
        self.output = output
        self.has_operations = operations
        self.uncertain = uncertain
        self.apply_mutation = apply_mutation
        self.post_readback_unavailable = post_readback_unavailable
        self.describe_calls = 0
        self.commands = Commands(self)  # type: ignore[assignment]

    def describe(self, timeout: float) -> dict[str, Any]:
        assert timeout > 0
        self.describe_calls += 1
        if self.post_readback_unavailable and self.describe_calls >= 3:
            raise ContractError("CLOUD_COMMAND_UNAVAILABLE_OR_TIMEOUT")
        return copy.deepcopy(self.value)

    def operations(self, timeout: float) -> list[dict[str, Any]]:
        assert timeout > 0
        return [{"name": "pending"}] if self.has_operations else []

    def firewall(self, timeout: float) -> dict[str, Any]:
        assert timeout > 0
        return {"items": copy.deepcopy(FIREWALL)}


def package(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> tuple[Path, safety.SchedulingRecoveryPlan]:
    monkeypatch.chdir(tmp_path)
    (tmp_path / "data").mkdir()
    directory = storage.create(Path("data/review"))
    residual = instance()
    clean = instance(residual=False)
    observed = safety.scheduling_evidence(residual)
    baseline = safety.scheduling_evidence(clean)
    plan = safety.SchedulingRecoveryPlan(
        safety.RECOVERY_SCHEMA,
        cloud_module.RESOURCE,
        cloud_module.INSTANCE_ID,
        (NOW - timedelta(minutes=30)).isoformat(),
        "2030-01-01T13:00:00+00:00",
        "a" * 64,
        observed.scheduling_sha256,
        baseline.scheduling_sha256,
        "review:A:PENDING_HUMAN_REVIEW",
    )
    readback = {
        "instance_id": plan.instance_id,
        "status": "TERMINATED",
        "pending_operations": 0,
        "observed_scheduling_sha256": plan.observed_scheduling_sha256,
        "baseline_scheduling_sha256": plan.baseline_scheduling_sha256,
        "firewall_sha256": cloud_module.firewall_fingerprint(FIREWALL),
    }
    review = {
        "recovery_plan_sha256": plan.sha256,
        "authorization_reference": plan.authorization_reference,
    }
    storage.save(directory / "recovery-plan.json", asdict(plan))
    storage.save(directory / "readback.json", readback)
    storage.save(directory / "review.json", review)
    files = {
        name: {
            "logical_sha256": storage.read(directory / name)["sha256"],
            "physical_sha256": file_hash(directory / name),
        }
        for name in ("recovery-plan.json", "readback.json", "review.json")
    }
    storage.save(
        directory / "manifest.json",
        {
            "schema": "p0-b2-test-recovery-review-manifest-v1",
            "directory": str(directory),
            "authorization_reference": plan.authorization_reference,
            "authorization_status": "PENDING_HUMAN_REVIEW",
            "cloud_mutations": 0,
            "files": files,
        },
    )
    storage.save(
        directory / "recovery-authorization.json",
        {
            "schema": safety.RECOVERY_APPROVAL_SCHEMA,
            "recovery_plan_sha256": plan.sha256,
            "approved_by": "TEST_ONLY",
            "reference": plan.authorization_reference,
            "expires_at": (NOW + timedelta(hours=1)).isoformat(),
            "revoked": False,
            "allow_clear_expired_scheduling": True,
        },
    )
    return directory, plan


def execute(directory: Path, cloud: Cloud) -> dict[str, Any]:
    return recovery_operational.execute_recovery(
        directory, enable_mutation=True, cloud=cloud, now=lambda: NOW
    )


def test_independent_package_audits_without_cloud_or_output(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    directory, plan = package(tmp_path, monkeypatch)
    result = recovery_operational.audit_recovery(directory, now=lambda: NOW)
    assert result["status"] == "READY_FOR_SEPARATE_EXECUTION_DECISION"
    assert result["recovery_plan_sha256"] == plan.sha256
    assert not directory.with_name("review-execution").exists()


def test_valid_recovery_claims_and_consumes_before_one_mutation(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    directory, _ = package(tmp_path, monkeypatch)
    output = directory.with_name("review-execution")
    cloud = Cloud(instance(), output)
    result = execute(directory, cloud)
    assert result["status"] == "RECOVERED"
    assert result["mutations"] == 1
    assert len(cloud.commands.calls) == 1
    assert storage.unseal(output / "consumption.json")["status"] == "CONSUMED_BEFORE_MUTATION"
    assert (
        storage.unseal(output / "post-readback.json")["scheduling_sha256"]
        == storage.unseal(directory / "recovery-plan.json")["baseline_scheduling_sha256"]
    )


def test_second_invocation_is_rejected_without_second_mutation(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    directory, _ = package(tmp_path, monkeypatch)
    output = directory.with_name("review-execution")
    cloud = Cloud(instance(), output)
    execute(directory, cloud)
    with pytest.raises(ContractError, match="OUTPUT_MUST_BE_NEW_AND_INDEPENDENT"):
        execute(directory, cloud)
    assert len(cloud.commands.calls) == 1


def test_clean_baseline_is_durable_no_op(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    directory, _ = package(tmp_path, monkeypatch)
    output = directory.with_name("review-execution")
    cloud = Cloud(instance(residual=False), output)
    result = execute(directory, cloud)
    assert result["status"] == "NO_OP_CLEAN_BASELINE"
    assert result["mutations"] == 0
    assert cloud.commands.calls == []
    assert storage.unseal(output / "result.json") == result


@pytest.mark.parametrize(
    ("state", "operations", "expected"),
    [
        ("RUNNING", False, "RECOVERY_ACTIVE_INSTANCE_FORBIDDEN"),
        ("TERMINATED", True, "CONCURRENT_OPERATION"),
    ],
)
def test_active_instance_and_concurrent_operations_fail_before_claim(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    state: str,
    operations: bool,
    expected: str,
) -> None:
    directory, _ = package(tmp_path, monkeypatch)
    output = directory.with_name("review-execution")
    cloud = Cloud(instance(state=state), output, operations=operations)
    with pytest.raises(ContractError, match=expected):
        execute(directory, cloud)
    assert not output.exists()
    assert cloud.commands.calls == []


def test_unexpected_scheduling_fails_before_claim(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    directory, _ = package(tmp_path, monkeypatch)
    output = directory.with_name("review-execution")
    changed = instance()
    changed["scheduling"]["automaticRestart"] = False
    cloud = Cloud(changed, output)
    with pytest.raises(ContractError, match="RECOVERY_SCHEDULING_CONCURRENT_CHANGE"):
        execute(directory, cloud)
    assert not output.exists()


def test_wrong_instance_identity_fails_before_claim(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    directory, _ = package(tmp_path, monkeypatch)
    output = directory.with_name("review-execution")
    wrong = instance()
    wrong["id"] = "replacement-instance"
    cloud = Cloud(wrong, output)
    with pytest.raises(ContractError, match="RESOURCE_IDENTITY_MISMATCH"):
        execute(directory, cloud)
    assert not output.exists()
    assert cloud.commands.calls == []


def test_expired_authorization_is_rejected_offline(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    directory, _ = package(tmp_path, monkeypatch)
    with pytest.raises(ContractError, match="RECOVERY_AUTHORIZATION_INVALID"):
        recovery_operational.audit_recovery(directory, now=lambda: NOW + timedelta(hours=2))


@pytest.mark.parametrize("apply_mutation", [True, False])
def test_uncertain_command_is_never_retried_and_is_decided_by_readback(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, apply_mutation: bool
) -> None:
    directory, _ = package(tmp_path, monkeypatch)
    output = directory.with_name("review-execution")
    cloud = Cloud(instance(), output, uncertain=True, apply_mutation=apply_mutation)
    result = execute(directory, cloud)
    assert len(cloud.commands.calls) == 1
    assert result["client_result"] == "UNCERTAIN"
    assert result["status"] == ("RECOVERED" if apply_mutation else "RECOVERY_UNCONFIRMED")
    assert storage.unseal(output / "result.json") == result


def test_review_artifacts_remain_byte_identical(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    directory, _ = package(tmp_path, monkeypatch)
    before = {path.name: file_hash(path) for path in directory.iterdir()}
    output = directory.with_name("review-execution")
    execute(directory, Cloud(instance(), output))
    after = {path.name: file_hash(path) for path in directory.iterdir()}
    assert after == before


def test_unavailable_post_readback_persists_unconfirmed_and_blocks_retry(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    directory, _ = package(tmp_path, monkeypatch)
    output = directory.with_name("review-execution")
    cloud = Cloud(instance(), output, uncertain=True, post_readback_unavailable=True)
    result = execute(directory, cloud)
    assert result["status"] == "RECOVERY_UNCONFIRMED"
    assert result["diagnostic"] == "CLOUD_COMMAND_UNAVAILABLE_OR_TIMEOUT"
    assert len(cloud.commands.calls) == 1
    assert storage.unseal(output / "result.json") == result
    with pytest.raises(ContractError, match="CLOUD_COMMAND_UNAVAILABLE_OR_TIMEOUT"):
        execute(directory, cloud)
    assert len(cloud.commands.calls) == 1
