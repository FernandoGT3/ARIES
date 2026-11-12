"""Normal clearing of a session's own scheduling after a confirmed STOP (offline).

Only the GCE boundary is synthetic (`FakeCloud`); the S43 guard, evidence checks,
claim, records and readbacks are the real code.
"""

from __future__ import annotations

import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "extensions"))
sys.path.insert(0, str(ROOT / "experimental"))

from s39_p import storage  # noqa: E402
from s42_p.cloud import firewall_fingerprint  # noqa: E402
from s43_p import safety, session_cleanup  # noqa: E402
from test_s43_p_rehearsal_operational import FakeCloud, instance  # noqa: E402

from aries.contracts import ContractError  # noqa: E402
from aries.preprocessing.contracts import fingerprint  # noqa: E402

LEASE = "a" * 64


class PendingOperationCloud(FakeCloud):
    def operations(self, timeout: float) -> list[dict[str, Any]]:
        return [{"name": "operation-in-flight"}]


@pytest.fixture
def env(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Any:
    monkeypatch.chdir(tmp_path)
    data = tmp_path / "data"
    data.mkdir()
    now = datetime.now(timezone.utc)
    plan = safety.prepare_shutdown_plan(
        instance(),
        prepared_at_utc=(now - timedelta(seconds=2)).isoformat(),
        start_not_before_utc=(now - timedelta(seconds=1)).isoformat(),
        termination_time_utc=(now + timedelta(minutes=20)).isoformat(),
        shutdown_reserve_seconds=300,
        authorization_reference="TEST_ONLY_SHUTDOWN",
    )
    configured = instance()
    configured["scheduling"].update(
        terminationTime=plan.termination_time_utc, instanceTerminationAction="STOP"
    )
    cloud = FakeCloud(configured)
    supervision = data / "audit"
    supervision.mkdir()
    storage.save(
        supervision / "done.json", {"lease_sha256": LEASE, "confirmed_at": now.isoformat()}
    )
    storage.save(
        supervision / "watchdog-terminal.json",
        {
            "schema": "s42-watchdog-terminal-v1",
            "lease_sha256": LEASE,
            "status": "COMPLETED",
            "result": "ALREADY_CONFIRMED",
            "code": None,
        },
    )
    authorization = {
        "schema": session_cleanup.APPROVAL_SCHEMA,
        "shutdown_plan_sha256": plan.sha256,
        "approved_by": "TEST_ONLY",
        "reference": "TEST_ONLY_CLEANUP",
        "expires_at": plan.termination_time_utc,
        "revoked": False,
        "allow_clear_own_scheduling_after_terminated": True,
        "maximum_mutations": 1,
    }
    firewall = firewall_fingerprint(cloud.firewall(1))

    def clear(**changes: Any) -> dict[str, Any]:
        arguments: dict[str, Any] = {
            "supervision": supervision,
            "lease_sha256": LEASE,
            "firewall_sha256": firewall,
            "output": data / "cleanup",
        }
        arguments.update(changes)
        return session_cleanup.clear_own_scheduling(
            arguments.pop("cloud", cloud),
            plan,
            arguments.pop("authorization", authorization),
            **arguments,
        )

    return type(
        "Env",
        (),
        {
            "plan": plan,
            "cloud": cloud,
            "authorization": authorization,
            "supervision": supervision,
            "data": data,
            "clear": staticmethod(clear),
            "now": now,
        },
    )


def _clears(cloud: FakeCloud) -> int:
    return sum(1 for call in cloud.commands.calls if "--clear-termination-time" in call)


def test_own_scheduling_is_cleared_once_after_confirmed_stop(env):
    result = env.clear()
    assert result["status"] == "CLEARED" and result["mutations"] == 1
    assert result["client_result"] == "ACCEPTED" and result["authorization_consumed"] is True
    assert _clears(env.cloud) == 1
    # Back to the exact pre-session scheduling: the next plan needs no Recovery A.
    after = env.cloud.describe(1)
    assert (
        safety.scheduling_evidence(after).scheduling_sha256 == env.plan.previous_scheduling_sha256
    )
    safety.prepare_shutdown_plan(
        after,
        prepared_at_utc=env.now.isoformat(),
        start_not_before_utc=(env.now + timedelta(minutes=1)).isoformat(),
        termination_time_utc=(env.now + timedelta(minutes=30)).isoformat(),
        shutdown_reserve_seconds=300,
        authorization_reference="TEST_ONLY_NEXT",
    )
    output = env.data / "cleanup"
    names = {path.name for path in output.iterdir()}
    assert names == {
        "claim.json",
        "pre-readback.json",
        "confirmed-readback.json",
        "intent.json",
        "consumption.json",
        "post-readback.json",
        "result.json",
        "manifest.json",
    }
    assert storage.unseal(output / "pre-readback.json")["termination_action"] == "STOP"
    assert storage.unseal(output / "post-readback.json")["termination_time"] is None


@pytest.mark.parametrize("state", ["RUNNING", "STOPPING", "STAGING"])
def test_never_clears_an_active_or_transitional_instance(env, state):
    env.cloud.value["status"] = state
    with pytest.raises(ContractError, match="CLEANUP_ACTIVE_INSTANCE_FORBIDDEN"):
        env.clear()
    assert _clears(env.cloud) == 0 and not (env.data / "cleanup").exists()


def test_unknown_instance_state_is_refused(env):
    env.cloud.value["status"] = "SUSPENDED"
    with pytest.raises(ContractError):
        env.clear()
    assert _clears(env.cloud) == 0 and not (env.data / "cleanup").exists()


@pytest.mark.parametrize(
    ("name", "change", "code"),
    [
        ("done.json", None, "CLEANUP_SHUTDOWN_EVIDENCE_MISSING"),
        ("watchdog-terminal.json", None, "CLEANUP_SHUTDOWN_EVIDENCE_MISSING"),
        ("done.json", {"lease_sha256": "b" * 64}, "CLEANUP_SHUTDOWN_EVIDENCE_INVALID"),
        ("watchdog-terminal.json", {"status": "FAILED"}, "CLEANUP_SHUTDOWN_EVIDENCE_INVALID"),
        (
            "watchdog-terminal.json",
            {"result": "STOP_REQUESTED"},
            "CLEANUP_SHUTDOWN_EVIDENCE_INVALID",
        ),
    ],
)
def test_requires_the_sessions_own_shutdown_and_watchdog_evidence(env, name, change, code):
    path = env.supervision / name
    value = storage.unseal(path)
    path.unlink()
    if change is not None:
        storage.save(path, {**value, **change})
    with pytest.raises(ContractError, match=code):
        env.clear()
    assert _clears(env.cloud) == 0 and not (env.data / "cleanup").exists()


@pytest.mark.parametrize(
    "change",
    [
        {"revoked": True},
        {"allow_clear_own_scheduling_after_terminated": False},
        {"maximum_mutations": 2},
        {"shutdown_plan_sha256": "c" * 64},
        {"approved_by": " "},
        {"schema": "s43-independent-shutdown-approval-v1"},
    ],
)
def test_authorization_must_be_explicit_and_bound_to_this_plan(env, change):
    with pytest.raises(ContractError, match="CLEANUP_AUTHORIZATION_INVALID"):
        env.clear(authorization={**env.authorization, **change})
    assert _clears(env.cloud) == 0


def test_authorization_cannot_outlive_the_protection(env):
    later = datetime.fromisoformat(env.plan.termination_time_utc) + timedelta(seconds=1)
    with pytest.raises(ContractError, match="CLEANUP_AUTHORIZATION_INVALID"):
        env.clear(authorization={**env.authorization, "expires_at": later.isoformat()})


def test_expired_scheduling_is_recovery_a_not_normal_cleanup(env):
    late = datetime.fromisoformat(env.plan.termination_time_utc) + timedelta(seconds=1)
    with pytest.raises(ContractError, match="CLEANUP_WINDOW_EXPIRED_USE_RECOVERY_A"):
        env.clear(now=lambda: late)
    assert _clears(env.cloud) == 0 and not (env.data / "cleanup").exists()


def test_concurrent_scheduling_change_or_operation_is_refused(env):
    env.cloud.value["scheduling"]["terminationTime"] = (env.now + timedelta(minutes=40)).isoformat()
    with pytest.raises(ContractError, match="SCHEDULING_PROTECTION_MISMATCH"):
        env.clear()
    pending = PendingOperationCloud(env.cloud.value)
    with pytest.raises(ContractError, match="CONCURRENT_OPERATION"):
        env.clear(cloud=pending)
    assert _clears(env.cloud) == 0 and _clears(pending) == 0


def test_second_invocation_is_refused_by_the_claim(env):
    assert env.clear()["status"] == "CLEARED"
    # Reinstate a protection identical to the plan: only the claim can stop a repeat.
    env.cloud.value["scheduling"].update(
        terminationTime=env.plan.termination_time_utc, instanceTerminationAction="STOP"
    )
    with pytest.raises(ContractError, match="OUTPUT_MUST_BE_NEW_AND_INDEPENDENT"):
        env.clear()
    assert _clears(env.cloud) == 1


def test_uncertain_reply_is_decided_by_readback_without_repeat(env):
    env.cloud.commands.uncertain = True
    result = env.clear()
    assert result["client_result"] == "UNCERTAIN" and result["status"] == "CLEARED"
    assert _clears(env.cloud) == 1


def test_ineffective_clear_stays_unconfirmed_and_keeps_the_next_plan_blocked(env, monkeypatch):
    original = env.cloud.commands.run

    def ignore_clear(args: list[str], timeout: float) -> dict[str, Any]:
        if "--clear-termination-time" in args:
            env.cloud.commands.calls.append(list(args))
            return {}
        return original(args, timeout)

    monkeypatch.setattr(env.cloud.commands, "run", ignore_clear)
    result = env.clear()
    assert result["status"] == "UNCONFIRMED" and result["code"] == "ROLLBACK_NOT_CONFIRMED"
    assert result["mutations"] == 1 and _clears(env.cloud) == 1
    with pytest.raises(ContractError, match="PREEXISTING_SCHEDULING_REVIEW_REQUIRED"):
        safety.prepare_shutdown_plan(
            env.cloud.describe(1),
            prepared_at_utc=env.now.isoformat(),
            start_not_before_utc=(env.now + timedelta(minutes=1)).isoformat(),
            termination_time_utc=(env.now + timedelta(minutes=30)).isoformat(),
            shutdown_reserve_seconds=300,
            authorization_reference="TEST_ONLY_NEXT",
        )


def test_post_readback_failure_is_unconfirmed_and_recorded(env, monkeypatch):
    calls = {"describe": 0}
    original = env.cloud.describe

    def describe(timeout: float) -> dict[str, Any]:
        calls["describe"] += 1
        if calls["describe"] >= 3:
            raise ContractError("CLOUD_COMMAND_UNAVAILABLE_OR_TIMEOUT")
        return original(timeout)

    monkeypatch.setattr(env.cloud, "describe", describe)
    result = env.clear()
    assert result["status"] == "UNCONFIRMED"
    assert result["code"] == "CLOUD_COMMAND_UNAVAILABLE_OR_TIMEOUT"
    assert storage.unseal(env.data / "cleanup" / "result.json") == result


def test_claim_records_are_sealed_and_bound_to_the_plan(env):
    env.clear()
    claim = storage.unseal(env.data / "cleanup" / "claim.json")
    assert claim["shutdown_plan_sha256"] == env.plan.sha256
    assert claim["authorization_sha256"] == fingerprint(env.authorization)
    assert claim["maximum_mutations"] == 1 and claim["lease_sha256"] == LEASE
    manifest = storage.unseal(env.data / "cleanup" / "manifest.json")
    assert set(manifest["files"]) == {
        "claim.json",
        "pre-readback.json",
        "confirmed-readback.json",
        "intent.json",
        "consumption.json",
        "post-readback.json",
        "result.json",
    }
