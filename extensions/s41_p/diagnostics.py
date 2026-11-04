"""Bounded lifecycle evidence supplementary to the unchanged S41 receipt schema."""

from pathlib import Path
from types import SimpleNamespace
from typing import Any

from s39_p import storage

from aries.contracts import ContractError
from aries.preprocessing.contracts import fingerprint

CODES = frozenset(
    "BOOT_TIMEOUT BOOT_FAILED SSH_READINESS_TIMEOUT MODEL_NOT_READY MODEL_IDENTITY_MISMATCH "
    "CLOUD_COMMAND_FAILED CLOUD_COMMAND_UNAVAILABLE_OR_TIMEOUT ADMIN_QUERY_FAILED "
    "SESSION_DEADLINE DEADLINE_MISMATCH WATCHDOG_NOT_ARMED TUNNEL_LOST "
    "TERMINATION_TIMESTAMP_MISMATCH TERMINATION_TIMESTAMP_INVALID "
    "TERMINATION_TIMESTAMP_NOT_OBSERVED GUEST_SAFETY_MISMATCH GUEST_IDENTITY_MISMATCH "
    "HTTP_UNAUTHORIZED HTTP_FORBIDDEN CONNECT_TIMEOUT READ_TIMEOUT TRANSPORT_FAILED "
    "SSH_KEY_REQUIRED SSH_PUBLIC_KEY_REQUIRED SSH_KEYPAIR_MISMATCH "
    "SSH_ACCESS_DENIED SSH_HOST_KEY_REJECTED SSH_HOST_KEY_CHANGED "
    "SSH_LOCAL_PORT_IN_USE SSH_FORWARDING_FAILED SSH_AUTHORIZATION_REJECTED "
    "SSH_BANNER_TIMEOUT SSH_CONNECTION_TIMEOUT SSH_CONNECTION_REFUSED "
    "SSH_IAP_BACKEND_UNAVAILABLE SSH_DIAGNOSTIC_UNAVAILABLE SSH_DIAGNOSTIC_INVALID "
    "SSH_FAILURE_UNCLASSIFIED CANCELLED SESSION_START_NOT_YET_AUTHORIZED "
    "SESSION_RESERVE_INSUFFICIENT".split()
)
TYPES = frozenset(
    "ContractError InferenceError OSError TimeoutError PermissionError ValueError "
    "TypeError KeyError RuntimeError KeyboardInterrupt SystemExit".split()
)
STAGES = frozenset(
    "pre_open control_open workload preflight start_request running_validation "
    "ssh_readiness http_readiness guest_observation failure_persistence open_cleanup".split()
)
STATES = frozenset("UNKNOWN TERMINATED PROVISIONING STAGING RUNNING STOPPING".split())


def controller_evidence(control: object) -> dict[str, Any]:
    """Copy only the bounded vocabulary, never arbitrary controller payloads."""
    original = getattr(control, "first_failure", None)
    result: dict[str, Any] = {"first_failure": None, "cleanup_failures": []}
    if isinstance(original, dict):
        result["first_failure"] = _category(original) | {
            "start_claimed": original.get("start_claimed") is True,
            "known_state": _allowed(original.get("known_state"), STATES, "UNKNOWN"),
            "shutdown_trigger": "OPEN_FAILED",
        }
    cleanup = getattr(control, "cleanup_failures", None)
    if isinstance(cleanup, list):
        result["cleanup_failures"] = [
            _category(row) for row in cleanup[:2] if isinstance(row, dict)
        ]
    return result


def _category(value: dict[str, Any]) -> dict[str, str]:
    return {
        "stage": _allowed(value.get("stage"), STAGES, "UNKNOWN"),
        "code": _allowed(value.get("code"), CODES, "UNCLASSIFIED_ERROR"),
        "exception_type": _allowed(value.get("exception_type"), TYPES, "OtherError"),
    }


def _allowed(value: object, allowed: frozenset[str], default: str) -> str:
    return value if isinstance(value, str) and value in allowed else default


def failure(error: BaseException) -> dict[str, str]:
    code = getattr(error, "code", None)
    if code is None and isinstance(error, ContractError):
        code = str(error)
    return {
        "code": code if isinstance(code, str) and code in CODES else "UNCLASSIFIED_ERROR",
        "exception_type": type(error).__name__ if type(error).__name__ in TYPES else "OtherError",
    }


def verify(directory: Path, receipt: dict[str, Any]) -> dict[str, Any]:
    value = storage.unseal(directory / "lifecycle.json")
    if (
        set(value)
        != {
            "schema",
            "plan_sha256",
            "receipt_sha256",
            "first_failure",
            "controller",
            "reason_before_shutdown",
            "shutdown_failure",
            "shutdown",
            "open_entered",
        }
        or value.get("schema") != "s41-lifecycle-evidence-v1"
        or value.get("plan_sha256") != receipt["plan_sha256"]
        or value.get("receipt_sha256") != fingerprint(receipt)
        or value.get("shutdown") != receipt["shutdown"]
    ):
        raise ContractError("LIFECYCLE_LINEAGE_MISMATCH")
    primary = value["first_failure"]
    if primary is not None and (not isinstance(primary, dict) or primary != _category(primary)):
        raise ContractError("LIFECYCLE_FAILURE_SCHEMA")
    if type(value["open_entered"]) is not bool:
        raise ContractError("LIFECYCLE_FAILURE_SCHEMA")
    controller = value["controller"]
    if not isinstance(controller, dict) or controller != controller_evidence(
        SimpleNamespace(
            first_failure=controller.get("first_failure"),
            cleanup_failures=controller.get("cleanup_failures"),
        )
    ):
        raise ContractError("LIFECYCLE_FAILURE_SCHEMA")
    secondary = value["shutdown_failure"]
    if secondary is not None and (
        not isinstance(secondary, dict)
        or secondary != {k: v for k, v in _category(secondary).items() if k != "stage"}
    ):
        raise ContractError("LIFECYCLE_FAILURE_SCHEMA")
    return value
