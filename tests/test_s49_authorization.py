"""Exact S49 authorization binding before cloud access or consumption."""

from dataclasses import asdict
from pathlib import Path
from unittest.mock import Mock

import pytest
from s39_p import storage
from s49 import operational
from s49.authorization import prospective_reference, shutdown_authorization_receipt
from s49.session import GraphApproval
from test_s49 import env as env
from test_s49 import operational_env as operational_env

from aries.contracts import ContractError
from aries.preprocessing.contracts import fingerprint


def rewrite(path: Path, update) -> dict:
    value = storage.unseal(path)
    update(value)
    path.unlink()
    storage.save(path, value)
    return value


def assert_precloud_rejection(operational_env, code: str) -> None:
    root, dossier, cloud, _, _ = operational_env
    cloud.operations = Mock(return_value=[])
    with pytest.raises(ContractError, match=code):
        operational.preflight(root, fingerprint(dossier), cloud=cloud)
    cloud.operations.assert_not_called()
    assert not Path(dossier["output_directory"]).exists()
    assert not Path(dossier["audit_directory"]).exists()
    assert not (root / "execution-intent.json").exists()


def test_exact_plan_reference_and_complete_bundle_are_accepted(operational_env):
    root, dossier, cloud, plan, now = operational_env
    authorization = storage.unseal(root / "shutdown-authorization.json")
    assert authorization["reference"] == plan.authorization_reference
    assert (
        shutdown_authorization_receipt(
            plan,
            approved_by="TEST FIXTURE",
            expires_at=authorization["expires_at"],
            maximum_cost_usd=1,
            now=now,
        )
        == authorization
    )
    _, control = operational.preflight(root, fingerprint(dossier), cloud=cloud)
    assert control.config.plan_sha256 == dossier["graph_plan_sha256"]
    assert not cloud.actions


def test_prospective_reference_is_neutral_and_deterministic():
    assert prospective_reference("s49-v14") == "s49-v14:B:AUTHORIZATION_BINDING_V1"


@pytest.mark.parametrize(
    ("filename", "update", "code"),
    [
        (
            "shutdown-authorization.json",
            lambda value: value.update(reference="TEST ONLY:EXPLICIT_APPROVAL"),
            "SHUTDOWN_AUTHORIZATION_INVALID",
        ),
        (
            "shutdown-authorization.json",
            lambda value: value.update(reference="TAMPERED"),
            "SHUTDOWN_AUTHORIZATION_INVALID",
        ),
        (
            "session-b-authorization.json",
            lambda value: value.update(session_id="s49-previous-version"),
            "S49_SESSION_AUTHORIZATION_INVALID",
        ),
        (
            "session-b-authorization.json",
            lambda value: value.update(dossier_sha256="0" * 64),
            "S49_SESSION_AUTHORIZATION_INVALID",
        ),
        (
            "graph-authorization.json",
            lambda value: value.update(plan_sha256="0" * 64),
            "S49_AUTHORIZATION_REQUIRED",
        ),
    ],
)
def test_incompatible_bundle_is_rejected_before_cloud(operational_env, filename, update, code):
    root = operational_env[0]
    rewrite(root / filename, update)
    assert_precloud_rejection(operational_env, code)


def test_absent_effective_approval_is_rejected_before_cloud(operational_env):
    root = operational_env[0]
    (root / "shutdown-authorization.json").unlink()
    assert_precloud_rejection(operational_env, "S49_AUTHORIZATION_BUNDLE_INCOMPLETE")


def test_pending_checkpoint_does_not_substitute_effective_approval(operational_env):
    root = operational_env[0]
    storage.save(
        root / "authorization-checkpoint.json",
        {"status": "PENDING_EXPLICIT_B", "authorization_created": False},
    )
    (root / "session-b-authorization.json").unlink()
    assert_precloud_rejection(operational_env, "S49_AUTHORIZATION_BUNDLE_INCOMPLETE")


def test_consumed_graph_approval_is_rejected_before_cloud(operational_env):
    root = operational_env[0]
    approved = GraphApproval(**storage.unseal(root / "graph-authorization.json"))
    storage.save(root / f"used-{fingerprint(asdict(approved))}.json", {"used": True})
    assert_precloud_rejection(operational_env, "S49_AUTHORIZATION_ALREADY_CONSUMED")


def test_wrong_authorization_principal_is_rejected_before_cloud(operational_env):
    root = operational_env[0]
    rewrite(
        root / "operations-approval.json",
        lambda value: value.update(approved_by="ANOTHER RESPONSIBLE"),
    )
    assert_precloud_rejection(operational_env, "S49_AUTHORIZATION_PRINCIPAL_MISMATCH")
