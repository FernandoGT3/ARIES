"""Prospective binding of a completed Recovery A to a new P0-B2 session."""

from dataclasses import asdict
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

import pytest
from s39_p import storage
from s42_p.cloud import INSTANCE_ID, RESOURCE
from s43_p.safety import RECOVERY_SCHEMA, SchedulingRecoveryPlan
from s49 import operational
from s49.recovery_evidence import SCHEMA, bind, validate

from aries.contracts import ContractError
from aries.extraction.workflow import file_hash
from aries.preprocessing.contracts import fingerprint


def recovery_fixture(tmp_path, monkeypatch, *, post_instance=INSTANCE_ID, residual=False):
    monkeypatch.chdir(tmp_path)
    data = tmp_path / "data"
    data.mkdir()
    review = data / "review"
    execution = data / "execution"
    review.mkdir()
    execution.mkdir()
    baseline = "b" * 64
    firewall = "f" * 64
    plan = SchedulingRecoveryPlan(
        RECOVERY_SCHEMA,
        RESOURCE,
        INSTANCE_ID,
        "2026-11-04T23:00:00Z",
        "2026-11-04T20:21:00Z",
        "c" * 64,
        "a" * 64,
        baseline,
        "RECOVERY:A:PENDING_HUMAN_REVIEW",
    )
    storage.save(review / "recovery-plan.json", asdict(plan))
    authorization = {
        "schema": "s43-expired-scheduling-recovery-approval-v1",
        "recovery_plan_sha256": plan.sha256,
        "approved_by": "TEST FIXTURE",
        "reference": plan.authorization_reference,
        "expires_at": "2026-11-04T23:30:00Z",
        "revoked": False,
        "allow_clear_expired_scheduling": True,
    }
    before = {
        "status": "TERMINATED",
        "instance_id": INSTANCE_ID,
        "scheduling_sha256": plan.observed_scheduling_sha256,
        "baseline_scheduling_sha256": baseline,
        "termination_time": plan.expired_termination_time_utc,
        "termination_action": "STOP",
        "max_run_duration": None,
        "pending_operation_count": 0,
        "firewall_sha256": firewall,
    }
    after = {
        "status": "TERMINATED",
        "instance_id": post_instance,
        "scheduling_sha256": "d" * 64 if residual else baseline,
        "baseline_scheduling_sha256": baseline,
        "termination_time": plan.expired_termination_time_utc if residual else None,
        "termination_action": "STOP" if residual else None,
        "max_run_duration": None,
        "pending_operation_count": 0,
        "firewall_sha256": firewall,
    }
    result = {
        "schema": "p0-b2-test-recovery-result-v1",
        "status": "RECOVERED",
        "recovery_plan_sha256": plan.sha256,
        "authorization_sha256": fingerprint(authorization),
        "pre_readback_sha256": fingerprint(before),
        "post_readback_sha256": fingerprint(after),
        "baseline_scheduling_sha256": baseline,
        "firewall_sha256": firewall,
        "client_result": "ACCEPTED",
        "mutations": 1,
        "generation_calls": 0,
        "start_requests": 0,
        "completed_at_utc": "2026-11-04T23:01:00Z",
    }
    values = {
        "recovery-authorization.json": authorization,
        "recovery-result.json": result,
        "pre-readback.json": before,
        "post-readback.json": after,
    }
    for name, value in values.items():
        storage.save(execution / name, value)
    manifest = {
        "schema": "test-recovery-execution-manifest-v1",
        "files": {
            name: {
                "logical_sha256": fingerprint(value),
                "physical_sha256": file_hash(execution / name),
            }
            for name, value in values.items()
        },
    }
    storage.save(execution / "manifest.json", manifest)
    binding = {
        "schema": SCHEMA,
        "execution_directory": str(execution),
        "recovery_plan_path": str(review / "recovery-plan.json"),
        "recovery_plan_file_sha256": file_hash(review / "recovery-plan.json"),
        "manifest_sha256": fingerprint(manifest),
        "recovery_plan_sha256": plan.sha256,
        "authorization_sha256": fingerprint(authorization),
        "recovery_result_sha256": fingerprint(result),
        "pre_readback_sha256": fingerprint(before),
        "post_readback_sha256": fingerprint(after),
        "resource": RESOURCE,
        "instance_id": INSTANCE_ID,
        "baseline_scheduling_sha256": baseline,
        "firewall_sha256": firewall,
    }
    return binding, execution


def test_complete_historical_recovery_is_reopened_and_bound(tmp_path, monkeypatch):
    binding, execution = recovery_fixture(tmp_path, monkeypatch)
    prepared = bind(execution, Path(binding["recovery_plan_path"]))
    assert prepared == binding
    proof = validate(binding)
    assert proof["result"] == binding["recovery_result_sha256"]
    assert proof["post_readback"] == binding["post_readback_sha256"]


@pytest.mark.parametrize("case", ["absent", "hash", "plan"])
def test_missing_or_inexact_recovery_is_rejected(tmp_path, monkeypatch, case):
    binding, execution = recovery_fixture(tmp_path, monkeypatch)
    if case == "absent":
        (execution / "recovery-result.json").unlink()
    elif case == "hash":
        binding["recovery_result_sha256"] = "0" * 64
    else:
        binding["recovery_plan_sha256"] = "0" * 64
    with pytest.raises(ContractError, match="RECOVERY_EVIDENCE"):
        validate(binding)


def test_recovery_from_another_instance_is_rejected(tmp_path, monkeypatch):
    binding, _ = recovery_fixture(tmp_path, monkeypatch, post_instance="other-instance")
    with pytest.raises(ContractError, match="RECOVERY_EVIDENCE_POST_READBACK_MISMATCH"):
        validate(binding)


def test_recovery_with_residual_scheduling_is_rejected(tmp_path, monkeypatch):
    binding, _ = recovery_fixture(tmp_path, monkeypatch, residual=True)
    with pytest.raises(ContractError, match="RECOVERY_EVIDENCE_POST_READBACK_MISMATCH"):
        validate(binding)


def test_live_admission_uses_shared_preflight_before_intent(tmp_path):
    with (
        patch.object(operational, "require_versioned_live_entrypoint"),
        patch.object(
            operational,
            "preflight",
            side_effect=ContractError("RECOVERY_EVIDENCE_REQUIRED"),
        ) as gate,
        patch.object(operational.storage, "save") as persist,
        pytest.raises(ContractError, match="RECOVERY_EVIDENCE_REQUIRED"),
    ):
        operational.execute(tmp_path, "a" * 64, enable_live=True)
    gate.assert_called_once()
    persist.assert_not_called()


def test_p0_b2_preflight_requires_recovery_binding_before_cloud(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    root = tmp_path / "data/dossier"
    root.mkdir(parents=True)
    token = {"test_only": False, "sha256": "9" * 64}
    plan = {
        "live_projection": {"rights_kind": "HUMAN_DECISION"},
        "token_preflight": token,
    }
    dossier = {"graph_plan_sha256": fingerprint(plan)}
    storage.save(root / "dossier.json", dossier)
    exact = SimpleNamespace(specification=token, operational=Mock())
    cloud = Mock()
    cloud.operations = Mock(side_effect=AssertionError("cloud access forbidden"))
    with (
        patch.object(operational, "reopen", return_value=(plan, [])),
        pytest.raises(ContractError, match="RECOVERY_EVIDENCE_REQUIRED"),
    ):
        operational.preflight(
            root,
            fingerprint(dossier),
            cloud=cloud,
            token_preflight=exact,
        )
    exact.operational.assert_called_once()
    cloud.operations.assert_not_called()
