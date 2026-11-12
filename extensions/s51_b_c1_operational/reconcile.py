"""Exceptional completion of a partially finalized C1 document session.

`finalize_gcp_live_session` seals `supervision-evidence.json` before its independent
readback. If that readback fails (for example while the GCE STOP operation is still
running), the evidence stays written, the ledger stays `CHECKPOINTED`, and a second call
of the same finalizer stops at the exclusive write of that same file.

This module runs the canonical finalizer itself, unmodified. The only difference is
that the write of `supervision-evidence.json` is accepted if, and only if, the evidence
the finalizer rebuilds from the S42 audit is identical to the sealed file; the file is
then left untouched. Every other validation, the readback, the terminal receipt and the
ledger transition are the finalizer's own, and the canonical reopen judges the result.
It never starts, stops or reschedules the VM and never calls an executor.

    python -m s51_b_c1_operational.reconcile <dossier-dir> <dossier-sha256> <record-dir>
        [--execute]

Without `--execute` it only checks applicability and performs a read-only readback.
"""

from __future__ import annotations

import argparse
import json
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import timedelta
from pathlib import Path
from typing import Any

from s39_p import storage
from s41_p.contracts import require
from s42_p.cloud import firewall_fingerprint, identity, utc
from s51_a.corpus import reopen as reopen_corpus
from s51_b_c1 import gcp_resumability
from s51_b_c1.gcp_resumability import finalize_gcp_live_session, reopen_gcp_live_resumable

from aries.extraction.workflow import file_hash
from aries.preprocessing.contracts import fingerprint

from . import driver

RECORD_SCHEMA = "s51-c1-partial-finalization-reconciliation-v1"
EVIDENCE = "supervision-evidence.json"
SETTLE_SECONDS = 60


@contextmanager
def identical_evidence_tolerated(target: Path) -> Iterator[None]:
    """Accept the finalizer's write of `target` only if the content is identical."""
    original = gcp_resumability.save
    sealed = storage.unseal(target)

    def save(path: Path, value: dict[str, Any]) -> None:
        if storage.private(Path(path)) == target:
            require(value == sealed, "C1_RECONCILIATION_EVIDENCE_DIVERGENT")
            return
        original(path, value)

    gcp_resumability.save = save
    try:
        yield
    finally:
        gcp_resumability.save = original


def _files(directory: Path) -> dict[str, str]:
    return {path.name: file_hash(path) for path in sorted(directory.iterdir()) if path.is_file()}


def inspect(directory: Path, expected: str) -> dict[str, Any]:
    """Read-only applicability: CHECKPOINTED, AWAITING, evidence sealed, no readback/receipt."""
    dossier = storage.unseal(storage.private(directory) / "dossier.json")
    require(
        fingerprint(dossier) == expected
        and dossier.get("schema") in {driver.SCHEMA, driver.SLOT_SCHEMA},
        "C1_DOSSIER_CHANGED",
    )
    paths = {
        name: storage.private(Path(dossier["paths"][name]))
        for name in ("batch", "ledger", "corpus", "audit")
    }
    corpus = reopen_corpus(paths["corpus"])
    state = reopen_gcp_live_resumable(paths["batch"], paths["ledger"], corpus)
    session_id = dossier["session_id"]
    session_dir = paths["batch"] / "sessions" / session_id
    last = state["sessions"][-1]["ledger"] if state["sessions"] else {}
    require(
        state["status"] == "AWAITING_SHUTDOWN_CONFIRMATION"
        and last.get("session_id") == session_id
        and last.get("status") == "CHECKPOINTED"
        and (session_dir / EVIDENCE).is_file()
        and not (session_dir / "shutdown-readback.json").exists()
        and not (session_dir / "terminal-receipt.json").exists(),
        "C1_RECONCILIATION_NOT_APPLICABLE",
    )
    return {
        "dossier": dossier,
        "paths": paths,
        "corpus": corpus,
        "state": state,
        "session_id": session_id,
        "session_dir": session_dir,
    }


def readback() -> dict[str, Any]:
    """The same administrative boundary the finalizer uses; read-only."""
    cloud = gcp_resumability.GCloud()
    instance = cloud.describe(30)
    return {
        "observed_at_utc": utc().isoformat(),
        "state": identity(instance),
        "pending_operations": len(cloud.operations(30)),
        "firewall_sha256": firewall_fingerprint(cloud.firewall(30)),
    }


def reconcile(directory: Path, expected: str, record: Path) -> dict[str, Any]:
    """One canonical finalization of a partially finalized session; recorded, never repeated."""
    found = inspect(directory, expected)
    paths, state, session_dir = found["paths"], found["state"], found["session_dir"]
    evidence = storage.private(session_dir / EVIDENCE)
    record = storage.create(record, (paths["batch"],))
    before = {
        "session_files": _files(session_dir),
        "checkpoints": [fingerprint(checkpoint) for checkpoint in state["checkpoints"]],
        "ledger_attempts_sha256": fingerprint({"attempts": state["ledger"]["attempts"]}),
        "batch_status": state["status"],
        "next_rank": state["next_rank"],
    }
    storage.save(
        record / "claim.json",
        {
            "schema": RECORD_SCHEMA,
            "dossier_sha256": expected,
            "session_id": found["session_id"],
            "claimed_at_utc": utc().isoformat(),
            "historical_evidence": {
                "supervision_evidence_sha256": file_hash(evidence),
                "done_confirmed_at": storage.unseal(paths["audit"] / "done.json").get(
                    "confirmed_at"
                ),
            },
            "before": before,
            "mutations_gcp": 0,
            "executor_calls": 0,
        },
    )
    outcome: dict[str, Any] = {"schema": RECORD_SCHEMA, "session_id": found["session_id"]}
    try:
        driver.wait_operations_settled(
            gcp_resumability.GCloud(), utc() + timedelta(seconds=SETTLE_SECONDS)
        )
        with identical_evidence_tolerated(evidence):
            after = finalize_gcp_live_session(
                paths["batch"],
                paths["ledger"],
                found["corpus"],
                found["session_id"],
                paths["audit"],
            )
        sessions = {
            row["ledger"]["session_id"]: row["ledger"]["status"] for row in after["sessions"]
        }
        require(
            after["status"] in {"RESUMABLE", "COMPLETE"}
            and sessions[found["session_id"]] == "TERMINATED"
            and [fingerprint(c) for c in after["checkpoints"]] == before["checkpoints"]
            and fingerprint({"attempts": after["ledger"]["attempts"]})
            == before["ledger_attempts_sha256"]
            and file_hash(evidence) == before["session_files"][EVIDENCE]
            and all(
                _files(session_dir).get(name) == digest
                for name, digest in before["session_files"].items()
            ),
            "C1_RECONCILIATION_POSTCONDITION_FAILED",
        )
        readback_value = storage.unseal(session_dir / "shutdown-readback.json")
        outcome.update(
            status="RECONCILED",
            code=None,
            batch_status=after["status"],
            next_rank=after["next_rank"],
            reconciliation_readback_observed_at=readback_value["observed_at_utc"],
            added_files=sorted(set(_files(session_dir)) - set(before["session_files"])),
        )
    except Exception as error:
        try:
            current = reopen_gcp_live_resumable(paths["batch"], paths["ledger"], found["corpus"])
            batch_status, next_rank = current["status"], current["next_rank"]
        except Exception:
            batch_status, next_rank = "BATCH_REOPEN_REJECTED", None
        outcome.update(
            status="NOT_RECONCILED",
            code=driver.failure_code(error, "C1_RECONCILIATION_FAILED"),
            batch_status=batch_status,
            next_rank=next_rank,
            session_files_unchanged=_files(session_dir) == before["session_files"],
        )
    outcome["completed_at_utc"] = utc().isoformat()
    storage.save(record / "result.json", outcome)
    return outcome


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Complete a partially finalized C1 session")
    parser.add_argument("directory", type=Path)
    parser.add_argument("dossier_sha256")
    parser.add_argument("record", type=Path)
    parser.add_argument("--execute", action="store_true")
    a = parser.parse_args(argv)
    try:
        if a.execute:
            result = reconcile(a.directory, a.dossier_sha256, a.record)
        else:
            found = inspect(a.directory, a.dossier_sha256)
            result = {
                "status": "RECONCILIATION_APPLICABLE",
                "session_id": found["session_id"],
                "batch_status": found["state"]["status"],
                "readback": readback(),
                "writes": 0,
            }
    except Exception as error:
        print(
            json.dumps(
                {
                    "status": "FAIL",
                    "code": driver.failure_code(error, "C1_RECONCILIATION_GATE_FAILED"),
                }
            )
        )
        return 2
    print(json.dumps(result, sort_keys=True))
    return 0 if result["status"] in {"RECONCILED", "RECONCILIATION_APPLICABLE"} else 2


if __name__ == "__main__":
    raise SystemExit(main())
