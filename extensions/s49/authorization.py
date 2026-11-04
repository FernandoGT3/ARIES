"""Exact, non-consumptive validation of the S49 LIVE authorization bundle."""

from dataclasses import asdict
from datetime import datetime
from pathlib import Path
from typing import Any

from s39_p import storage
from s41_p.contracts import require
from s42_p.control import Config
from s43_p.safety import APPROVAL_SCHEMA, ShutdownPlan, validate_authorization

from aries.classification.contracts import instant_from_json
from aries.contracts import ContractError
from aries.preprocessing.contracts import fingerprint

from .session import PURPOSE, GraphApproval

SESSION_AUTHORIZATION_SCHEMA = "s49-live-session-authorization-v1"
SESSION_AUTHORIZATION_SCHEMA_V2 = "s49-live-session-authorization-v2"
SESSION_AUTHORIZATION_FIELDS = {
    "schema",
    "session_id",
    "dossier_sha256",
    "shutdown_plan_sha256",
    "config_sha256",
    "graph_plan_sha256",
    "watchdog_lease_sha256",
    "diagnostics_configuration_sha256",
    "software_sha256",
    "input_sha256",
    "grant_context_sha256",
    "index_sha256",
    "purpose",
    "limits",
    "approved_by",
    "reference",
    "expires_at",
    "revoked",
}
SESSION_AUTHORIZATION_FIELDS_V2 = SESSION_AUTHORIZATION_FIELDS | {"grant_artifacts"}


def _grant_contract(graph_plan: dict[str, Any]) -> tuple[str, list[str]]:
    """Return the only two grant compositions admitted by the LIVE boundary."""
    try:
        grant = graph_plan["grant"]
        sources = graph_plan["index"]["sources"]
        expected = [
            fingerprint(graph_plan["snapshot"]),
            *[fingerprint(source) for source in sources],
        ]
    except (KeyError, TypeError) as error:
        raise ContractError("S49_GRANT_MISMATCH") from error
    require(
        grant.get("purpose") == PURPOSE
        and grant.get("requires_explicit_adoption") is True
        and isinstance(grant.get("artifacts"), list),
        "S49_GRANT_MISMATCH",
    )
    optional = ("retrieval_strategy", "live_projection", "token_preflight")
    present = tuple(key for key in optional if key in graph_plan)
    if not present:
        require(
            len(sources) == 1 and grant["artifacts"] == expected and len(expected) == 2,
            "S49_GRANT_MISMATCH",
        )
        return SESSION_AUTHORIZATION_SCHEMA, expected
    require(
        present == optional and graph_plan.get("mode") == "LIVE" and len(sources) == 3,
        "S49_GRANT_MISMATCH",
    )
    try:
        expected.extend(graph_plan[key]["sha256"] for key in optional)
    except (KeyError, TypeError) as error:
        raise ContractError("S49_GRANT_MISMATCH") from error
    require(
        grant["artifacts"] == expected and len(expected) == 7,
        "S49_GRANT_MISMATCH",
    )
    return SESSION_AUTHORIZATION_SCHEMA_V2, expected


def prospective_reference(session_id: str) -> str:
    """Return a neutral immutable binding for a newly prepared S49 B plan."""
    require(isinstance(session_id, str) and bool(session_id.strip()), "SESSION_ID_INVALID")
    return f"{session_id}:B:AUTHORIZATION_BINDING_V1"


def shutdown_authorization_receipt(
    plan: ShutdownPlan,
    *,
    approved_by: str,
    expires_at: str,
    maximum_cost_usd: float,
    now: datetime,
) -> dict[str, Any]:
    """Build a receipt after human approval by copying the plan reference verbatim."""
    value = {
        "schema": APPROVAL_SCHEMA,
        "plan_sha256": plan.sha256,
        "approved_by": approved_by,
        "reference": plan.authorization_reference,
        "expires_at": expires_at,
        "revoked": False,
        "allow_set_scheduling": True,
        "allow_start": True,
        "allow_stop": True,
        "maximum_cost_usd": maximum_cost_usd,
    }
    validate_authorization(value, plan, now)
    return value


def _load(path: Path) -> dict[str, Any]:
    try:
        value = storage.unseal(path)
    except (FileNotFoundError, KeyError, TypeError, ValueError) as error:
        raise ContractError("S49_AUTHORIZATION_BUNDLE_INCOMPLETE") from error
    require(isinstance(value, dict), "S49_AUTHORIZATION_BUNDLE_INCOMPLETE")
    return value


def validate_bundle(
    directory: Path,
    dossier: dict[str, Any],
    graph_plan: dict[str, Any],
    config: Config,
    shutdown_plan: ShutdownPlan,
    now: datetime,
) -> dict[str, str]:
    """Validate all serialized approvals before cloud access or exclusive claims."""
    directory = directory.resolve()
    session = _load(directory / "session-b-authorization.json")
    graph_value = _load(directory / "graph-authorization.json")
    operations = _load(directory / "operations-approval.json")
    shutdown = _load(directory / "shutdown-authorization.json")

    session_schema, grant_artifacts = _grant_contract(graph_plan)
    session_fields = (
        SESSION_AUTHORIZATION_FIELDS
        if session_schema == SESSION_AUTHORIZATION_SCHEMA
        else SESSION_AUTHORIZATION_FIELDS_V2
    )
    require(set(session) == session_fields, "S49_SESSION_AUTHORIZATION_INVALID")
    expected_limits = {
        "maximum_starts": 1,
        "maximum_calls": dossier["max_calls"],
        "maximum_seconds": dossier["max_seconds"],
        "maximum_cost_usd": dossier["max_cost_usd"],
        "maximum_total_tokens": graph_plan["limits"]["max_total_tokens"],
        "http_timeout_seconds": dossier["generation"]["settings"]["read_timeout"],
        "worker_timeout_seconds": graph_plan["limits"]["attempt_seconds"],
        "retries": graph_plan["policy"]["retries"],
        "fallback": graph_plan["policy"]["fallback"],
    }
    require(
        session["schema"] == session_schema
        and session["session_id"] == dossier["session_id"]
        and session["dossier_sha256"] == fingerprint(dossier)
        and session["shutdown_plan_sha256"] == shutdown_plan.sha256
        and session["config_sha256"] == fingerprint(asdict(config))
        and session["graph_plan_sha256"] == fingerprint(graph_plan)
        and session["watchdog_lease_sha256"] == dossier["watchdog_lease_sha256"]
        and session["diagnostics_configuration_sha256"] == dossier["diagnostics_config_sha256"]
        and session["software_sha256"] == dossier["software_sha256"]
        and session["input_sha256"] == grant_artifacts[0]
        and session["grant_context_sha256"] == grant_artifacts[1]
        and (
            session_schema == SESSION_AUTHORIZATION_SCHEMA
            or session["grant_artifacts"] == grant_artifacts
        )
        and session["index_sha256"] == fingerprint(graph_plan["index"])
        and session["purpose"] == dossier["grant_purpose"] == PURPOSE
        and session["limits"] == expected_limits
        and session["revoked"] is False
        and now < instant_from_json(session["expires_at"])
        and all(
            isinstance(session[key], str) and bool(session[key].strip())
            for key in ("approved_by", "reference")
        ),
        "S49_SESSION_AUTHORIZATION_INVALID",
    )

    try:
        graph = GraphApproval(**graph_value)
    except (TypeError, KeyError) as error:
        raise ContractError("S49_AUTHORIZATION_REQUIRED") from error
    graph.validate(fingerprint(graph_plan), config.mode, now)

    require(
        set(operations)
        == {
            "config_sha256",
            "approved_by",
            "reference",
            "expires_at",
            "revoked",
            "allow_start_stop",
        }
        and operations["config_sha256"] == fingerprint(asdict(config))
        and operations["revoked"] is False
        and operations["allow_start_stop"] is True
        and now < instant_from_json(operations["expires_at"])
        and all(
            isinstance(operations[key], str) and bool(operations[key].strip())
            for key in ("approved_by", "reference")
        ),
        "OPERATIONAL_APPROVAL_INVALID",
    )
    validate_authorization(shutdown, shutdown_plan, now)
    require(
        len(
            {
                session["approved_by"],
                graph.approved_by,
                operations["approved_by"],
                shutdown["approved_by"],
            }
        )
        == 1
        and len(
            {
                session["expires_at"],
                graph.expires_at,
                operations["expires_at"],
                shutdown["expires_at"],
            }
        )
        == 1,
        "S49_AUTHORIZATION_PRINCIPAL_MISMATCH",
    )
    used = directory / f"used-{fingerprint(asdict(graph))}.json"
    require(not used.exists(), "S49_AUTHORIZATION_ALREADY_CONSUMED")
    return {
        "session": fingerprint(session),
        "graph": fingerprint(graph_value),
        "operations": fingerprint(operations),
        "shutdown": fingerprint(shutdown),
    }
