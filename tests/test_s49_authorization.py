"""Exact S49 authorization binding before cloud access or consumption."""

from copy import deepcopy
from dataclasses import asdict
from pathlib import Path
from unittest.mock import Mock

import pytest
from s39_p import storage
from s42_p.control import Config
from s49 import operational
from s49.authorization import (
    SESSION_AUTHORIZATION_SCHEMA_V2,
    prospective_reference,
    shutdown_authorization_receipt,
    validate_bundle,
)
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


def p0_b2_bundle(operational_env):
    """Upgrade the fixture bundle without invoking plan execution or cloud."""
    root, dossier, _, shutdown, now = operational_env
    plan = storage.unseal(root / "graph-plan" / "plan.json")
    first = plan["index"]["sources"][0]
    plan["index"]["sources"] = [
        first,
        {**deepcopy(first), "source_id": "p0-b2-context-2"},
        {**deepcopy(first), "source_id": "p0-b2-context-3"},
    ]
    plan["retrieval_strategy"] = {"sha256": "7" * 64}
    plan["live_projection"] = {"sha256": "8" * 64}
    plan["token_preflight"] = {"sha256": "9" * 64}
    artifacts = [
        fingerprint(plan["snapshot"]),
        *[fingerprint(source) for source in plan["index"]["sources"]],
        plan["retrieval_strategy"]["sha256"],
        plan["live_projection"]["sha256"],
        plan["token_preflight"]["sha256"],
    ]
    plan["grant"]["artifacts"] = artifacts
    plan_sha = fingerprint(plan)

    rewrite(root / "graph-authorization.json", lambda value: value.update(plan_sha256=plan_sha))
    config_value = storage.unseal(root / "config.json")
    config_value["plan_sha256"] = plan_sha
    (root / "config.json").unlink()
    storage.save(root / "config.json", config_value)
    config_input = deepcopy(config_value)
    config_input["prompt_tokens"] = tuple(config_input["prompt_tokens"])
    config = Config(**config_input)
    config_sha = fingerprint(asdict(config))
    rewrite(root / "operations-approval.json", lambda value: value.update(config_sha256=config_sha))

    dossier.update(graph_plan_sha256=plan_sha, config_sha256=config_sha)
    (root / "dossier.json").unlink()
    storage.save(root / "dossier.json", dossier)
    session = storage.unseal(root / "session-b-authorization.json")
    session.update(
        schema=SESSION_AUTHORIZATION_SCHEMA_V2,
        dossier_sha256=fingerprint(dossier),
        graph_plan_sha256=plan_sha,
        config_sha256=config_sha,
        input_sha256=artifacts[0],
        grant_context_sha256=artifacts[1],
        index_sha256=fingerprint(plan["index"]),
        grant_artifacts=artifacts,
    )
    (root / "session-b-authorization.json").unlink()
    storage.save(root / "session-b-authorization.json", session)
    return root, dossier, plan, config, shutdown, now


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


def test_p0_b2_complete_ordered_grant_is_accepted(operational_env):
    root, dossier, plan, config, shutdown, now = p0_b2_bundle(operational_env)
    value = validate_bundle(root, dossier, plan, config, shutdown, now)
    assert set(value) == {"session", "graph", "operations", "shutdown"}


@pytest.mark.parametrize("change", ["missing", "extra", "altered", "reordered"])
def test_p0_b2_inexact_graph_grant_is_rejected(operational_env, change):
    root, dossier, plan, config, shutdown, now = p0_b2_bundle(operational_env)
    if change == "missing":
        plan["grant"]["artifacts"].pop()
    elif change == "extra":
        plan["grant"]["artifacts"].append("f" * 64)
    elif change == "altered":
        plan["grant"]["artifacts"][4] = "f" * 64
    else:
        plan["grant"]["artifacts"][1:3] = reversed(plan["grant"]["artifacts"][1:3])
    with pytest.raises(ContractError, match="S49_GRANT_MISMATCH"):
        validate_bundle(root, dossier, plan, config, shutdown, now)


@pytest.mark.parametrize("change", ["full_grant", "compatibility_context"])
def test_p0_b2_session_must_adopt_the_exact_graph_grant(operational_env, change):
    root, dossier, plan, config, shutdown, now = p0_b2_bundle(operational_env)
    if change == "full_grant":
        rewrite(
            root / "session-b-authorization.json",
            lambda value: value["grant_artifacts"].__setitem__(5, "f" * 64),
        )
    else:
        rewrite(
            root / "session-b-authorization.json",
            lambda value: value.update(grant_context_sha256="f" * 64),
        )
    with pytest.raises(ContractError, match="S49_SESSION_AUTHORIZATION_INVALID"):
        validate_bundle(root, dossier, plan, config, shutdown, now)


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
