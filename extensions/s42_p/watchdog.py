"""Detached local guard. No inference. Stops only the exact claimed resource.

Independent of supervisor/worker, but still depends on local host, credentials
and network. Existing guest four-hour timer is an additional, slower safeguard.
"""

import sys
import time
from datetime import timedelta
from pathlib import Path

from s39_p import storage
from s41_p.contracts import require

from aries.classification.contracts import instant_from_json
from aries.preprocessing.contracts import fingerprint

from .cloud import INSTANCE_ID, RESOURCE, GCloud, stop_confirm, utc


def watch(directory: Path, expected_hash: str, cloud: GCloud | None = None) -> str:
    lease = storage.unseal(directory / "lease.json")
    require(
        fingerprint(lease) == expected_hash
        and lease["resource"] == RESOURCE
        and lease["instance_id"] == INSTANCE_ID,
        "WATCHDOG_LEASE_MISMATCH",
    )
    require(
        cloud is not None or lease["provenance"] == "GCP_ADMINISTRATIVE",
        "REAL_WATCHDOG_REQUIRES_GCP_LEASE",
    )
    deadline = instant_from_json(lease["stop_at"])
    finish = instant_from_json(lease["finish_at"])
    require(deadline < finish <= deadline + timedelta(minutes=5), "WATCHDOG_DEADLINE")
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
