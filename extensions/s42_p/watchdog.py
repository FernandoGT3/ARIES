"""Detached local guard. No inference. Stops only the exact claimed resource.

Independent of supervisor/worker, but still depends on local host, credentials
and network. Existing guest four-hour timer is an additional, slower safeguard.
"""

import sys
import time
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any

from s39_p import storage
from s41_p.contracts import require

from aries.classification.contracts import instant_from_json
from aries.preprocessing.contracts import fingerprint

from .cloud import INSTANCE_ID, RESOURCE, GCloud, stop_confirm, utc

MAX_CONFIRMATION_SECONDS = 300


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


def watch(directory: Path, expected_hash: str, cloud: GCloud | None = None) -> str:
    lease = storage.unseal(directory / "lease.json")
    deadline, finish = validate_lease(lease, expected_hash, require_real_cloud=cloud is None)
    until = time.monotonic() + max(0, (deadline - utc()).total_seconds())
    storage.save(
        directory / "watchdog-ready.json",
        {"lease_sha256": expected_hash, "armed_at": utc().isoformat()},
    )
    while utc() < deadline and time.monotonic() < until:
        if (directory / "done.json").exists():
            done = storage.unseal(directory / "done.json")
            require(done["lease_sha256"] == expected_hash, "WATCHDOG_DONE_MISMATCH")
            return "ALREADY_CONFIRMED"
        time.sleep(min(0.2, max(0, until - time.monotonic())))
    claim = directory / "start-intent.json"
    if (directory / "done.json").exists():
        done = storage.unseal(directory / "done.json")
        require(done["lease_sha256"] == expected_hash, "WATCHDOG_DONE_MISMATCH")
        return "ALREADY_CONFIRMED"
    if not claim.exists():
        return "NOT_STARTED"
    value = storage.unseal(claim)
    require(value["lease_sha256"] == expected_hash, "WATCHDOG_CLAIM_MISMATCH")
    active = directory / "active-seen.json"
    seen = active.exists() and storage.unseal(active)["lease_sha256"] == expected_hash
    state, evidence = stop_confirm(cloud or GCloud(), finish, allow_initial_terminated=seen)
    storage.save(
        directory / "watchdog-result.json",
        {
            "lease_sha256": expected_hash,
            "state": state,
            "evidence": evidence,
        },
    )
    return state


def main() -> None:
    try:
        result = watch(Path(sys.argv[1]), sys.argv[2])
        if result == "SHUTDOWN_UNCONFIRMED":
            raise SystemExit(2)
    except Exception:
        # Parent treats dead guard as failure. Original exception never leaves host.
        raise SystemExit(2) from None


if __name__ == "__main__":
    main()
