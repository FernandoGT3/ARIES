"""Detached local guard. No inference. Stops only the exact claimed resource.

Independent of supervisor/worker, but still depends on local host, credentials
and network. Existing guest four-hour timer is an additional, slower safeguard.
"""

import sys
import time
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any

from s37_gcp.config import InferenceError
from s39_p import storage
from s41_p.contracts import require

from aries.classification.contracts import instant_from_json
from aries.contracts import ContractError
from aries.preprocessing.contracts import fingerprint

from .cloud import INSTANCE_ID, RESOURCE, GCloud, stop_confirm, utc

MAX_CONFIRMATION_SECONDS = 300

WATCHDOG_ERROR_CODES = frozenset(
    {
        "ARTIFACT_HASH_MISMATCH",
        "ARTIFACT_MISSING_OR_TOO_LARGE",
        "ARTIFACT_UNAVAILABLE",
        "ARTIFACT_UNAVAILABLE_OR_INVALID",
        "ADMIN_QUERY_FAILED",
        "CLOUD_COMMAND_FAILED",
        "CLOUD_COMMAND_UNAVAILABLE_OR_TIMEOUT",
        "INVALID_JSON",
        "OBJECT_REQUIRED",
        "PRIVATE_DATA_PATH_REQUIRED",
        "REAL_WATCHDOG_REQUIRES_GCP_LEASE",
        "SHUTDOWN_UNCONFIRMED",
        "WATCHDOG_CLAIM_MISMATCH",
        "WATCHDOG_DEADLINE",
        "WATCHDOG_DONE_MISMATCH",
        "WATCHDOG_LEASE_MISMATCH",
    }
)
WATCHDOG_EXCEPTION_TYPES = frozenset(
    {
        "ContractError",
        "InferenceError",
        "KeyError",
        "OSError",
        "RuntimeError",
        "TimeoutError",
        "ValueError",
    }
)


def build_lease(
    *,
    provenance: str,
    config_sha256: str,
    stop_at: datetime,
    finish_at: datetime,
    plan_sha256: str | None = None,
) -> dict[str, Any]:
    """Build and validate the exact lease consumed by the detached watchdog."""
    lease: dict[str, Any] = {
        "resource": RESOURCE,
        "instance_id": INSTANCE_ID,
        "provenance": provenance,
        "config_sha256": config_sha256,
        "stop_at": stop_at.isoformat(),
        "finish_at": finish_at.isoformat(),
    }
    if plan_sha256 is not None:
        lease["plan_sha256"] = plan_sha256
    validate_lease(lease)
    return lease


def validate_lease(
    lease: dict[str, Any], expected_hash: str | None = None, *, require_real_cloud: bool = False
) -> tuple[datetime, datetime]:
    """Validate identity and timing before arming or accepting a watchdog lease."""
    require(
        expected_hash is None or fingerprint(lease) == expected_hash,
        "WATCHDOG_LEASE_MISMATCH",
    )
    require(
        lease.get("resource") == RESOURCE and lease.get("instance_id") == INSTANCE_ID,
        "WATCHDOG_LEASE_MISMATCH",
    )
    require(
        not require_real_cloud or lease.get("provenance") == "GCP_ADMINISTRATIVE",
        "REAL_WATCHDOG_REQUIRES_GCP_LEASE",
    )
    deadline = instant_from_json(lease.get("stop_at"))
    finish = instant_from_json(lease.get("finish_at"))
    require(
        deadline < finish <= deadline + timedelta(seconds=MAX_CONFIRMATION_SECONDS),
        "WATCHDOG_DEADLINE",
    )
    return deadline, finish


def _progress(progress: dict[str, str] | None, **values: str) -> None:
    if progress is not None:
        progress.update(values)


def _error(error: BaseException) -> dict[str, str]:
    observed = getattr(error, "code", None)
    code = str(error) if isinstance(error, ContractError) else observed
    return {
        "code": (
            code
            if isinstance(code, str) and code in WATCHDOG_ERROR_CODES
            else "WATCHDOG_INTERNAL_ERROR"
        ),
        "exception_type": (
            type(error).__name__
            if type(error).__name__ in WATCHDOG_EXCEPTION_TYPES
            else "OtherError"
        ),
    }


def _done_confirmed(directory: Path, expected_hash: str, progress: dict[str, str] | None) -> bool:
    target = directory / "done.json"
    if not target.exists():
        _progress(progress, done_status="ABSENT", done_error="NONE")
        return False
    try:
        done = storage.unseal(target)
    except (ContractError, InferenceError) as error:
        # Exclusive creation exposes the inode before the bounded JSON write is
        # complete. A transient partial read must not kill the independent STOP.
        _progress(progress, done_status="INVALID", done_error=_error(error)["code"])
        return False
    if done.get("lease_sha256") != expected_hash:
        _progress(
            progress,
            done_status="LEASE_MISMATCH",
            done_error="WATCHDOG_DONE_MISMATCH",
        )
        return False
    _progress(progress, done_status="VALID", done_error="NONE")
    return True


def watch(
    directory: Path,
    expected_hash: str,
    cloud: GCloud | None = None,
    *,
    progress: dict[str, str] | None = None,
) -> str:
    _progress(progress, stage="lease_read", done_status="ABSENT", done_error="NONE")
    lease = storage.unseal(directory / "lease.json")
    _progress(progress, stage="lease_validation")
    deadline, finish = validate_lease(lease, expected_hash, require_real_cloud=cloud is None)
    until = time.monotonic() + max(0, (deadline - utc()).total_seconds())
    _progress(progress, stage="ready_persistence")
    storage.save(
        directory / "watchdog-ready.json",
        {"lease_sha256": expected_hash, "armed_at": utc().isoformat()},
    )
    _progress(progress, stage="deadline_wait")
    while utc() < deadline and time.monotonic() < until:
        if _done_confirmed(directory, expected_hash, progress):
            _progress(progress, stage="complete")
            return "ALREADY_CONFIRMED"
        time.sleep(min(0.2, max(0, until - time.monotonic())))
    _progress(progress, stage="deadline_reached")
    claim = directory / "start-intent.json"
    if _done_confirmed(directory, expected_hash, progress):
        _progress(progress, stage="complete")
        return "ALREADY_CONFIRMED"
    if not claim.exists():
        require(
            progress is None or progress.get("done_status") == "ABSENT",
            progress.get("done_error", "WATCHDOG_DONE_MISMATCH")
            if progress is not None
            else "WATCHDOG_DONE_MISMATCH",
        )
        _progress(progress, stage="complete")
        return "NOT_STARTED"
    _progress(progress, stage="claim_validation")
    value = storage.unseal(claim)
    require(value["lease_sha256"] == expected_hash, "WATCHDOG_CLAIM_MISMATCH")
    active = directory / "active-seen.json"
    seen = active.exists() and storage.unseal(active)["lease_sha256"] == expected_hash
    _progress(progress, stage="shutdown_confirmation")
    state, evidence = stop_confirm(cloud or GCloud(), finish, allow_initial_terminated=seen)
    _progress(progress, stage="result_persistence")
    storage.save(
        directory / "watchdog-result.json",
        {
            "lease_sha256": expected_hash,
            "state": state,
            "evidence": evidence,
        },
    )
    _progress(progress, stage="complete")
    return state


def execute(directory: Path, expected_hash: str, cloud: GCloud | None = None) -> int:
    """Run once and persist a bounded terminal diagnostic without raw exception text."""
    progress: dict[str, str] = {}
    try:
        result = watch(directory, expected_hash, cloud, progress=progress)
        if result == "SHUTDOWN_UNCONFIRMED":
            storage.save(
                directory / "watchdog-terminal.json",
                {
                    "schema": "s42-watchdog-terminal-v1",
                    "lease_sha256": expected_hash,
                    "status": "SHUTDOWN_UNCONFIRMED",
                    "result": result,
                    **progress,
                    "code": "SHUTDOWN_UNCONFIRMED",
                    "exception_type": None,
                },
            )
            return 2
        if progress.get("done_status") not in {"ABSENT", "VALID"}:
            # A malformed or foreign completion must never be accepted as a
            # successful watchdog finalization. `watch` already preserved the
            # independent STOP path for a claimed session before reaching here.
            storage.save(
                directory / "watchdog-terminal.json",
                {
                    "schema": "s42-watchdog-terminal-v1",
                    "lease_sha256": expected_hash,
                    "status": "INTERNAL_ERROR",
                    "result": result,
                    **progress,
                    "code": progress["done_error"],
                    "exception_type": None,
                },
            )
            return 2
        storage.save(
            directory / "watchdog-terminal.json",
            {
                "schema": "s42-watchdog-terminal-v1",
                "lease_sha256": expected_hash,
                "status": "COMPLETED",
                "result": result,
                **progress,
                "code": None,
                "exception_type": None,
            },
        )
        return 0
    except Exception as error:
        try:
            storage.save(
                directory / "watchdog-terminal.json",
                {
                    "schema": "s42-watchdog-terminal-v1",
                    "lease_sha256": expected_hash,
                    "status": "INTERNAL_ERROR",
                    "result": None,
                    **progress,
                    **_error(error),
                },
            )
        except Exception:
            pass
        return 2


def main() -> None:
    code = execute(Path(sys.argv[1]), sys.argv[2])
    if code:
        raise SystemExit(code)


if __name__ == "__main__":
    main()
