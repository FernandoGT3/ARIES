"""Bounded independent process observer; never a lifecycle owner or cloud client."""

import multiprocessing
import os
import time
from datetime import datetime, timezone
from multiprocessing.connection import Connection
from pathlib import Path
from typing import Any

from s39_p import storage

from aries.contracts import ContractError

SCHEMA = "s49-supervisor-observation-v1"


def identity() -> dict[str, int]:
    return {"pid": os.getpid(), "ppid": os.getppid(), "pgid": os.getpgrp(), "sid": os.getsid(0)}


def watch(
    channel: Connection, directory: Path, binding: dict[str, Any], deadline: datetime
) -> None:
    """A child cannot reap its parent: EOF is not proof of a particular exit signal."""
    names: list[str] = []
    seconds = (deadline - datetime.now(timezone.utc)).total_seconds()
    if not 0 < seconds <= 2700:
        raise ContractError("OBSERVER_WINDOW_INVALID")
    end = time.monotonic() + seconds

    def record(state: str, **extra: Any) -> None:
        name = f"{len(names):06d}.json"
        storage.save(
            directory / name,
            {
                "schema": SCHEMA,
                **binding,
                "observer": identity(),
                "at": datetime.now(timezone.utc).isoformat(),
                "state": state,
                **extra,
            },
        )
        names.append(name)

    try:
        record("OBSERVING", exit_code=None, termination_signal=None)
        channel.send("READY")
        while time.monotonic() < end:
            if channel.poll(min(5.0, max(0.0, end - time.monotonic()))):
                try:
                    message = channel.recv()
                except EOFError:
                    record("SUPERVISOR_CHANNEL_LOST", cause="INCONCLUSIVE")
                    break
                if message in {"TERMINATED", "UNCONFIRMED"}:
                    record("SUPERVISOR_REPORTED_FINISH", shutdown=message)
                    break
            try:
                os.kill(binding["supervisor"]["pid"], 0)
                present = True
            except ProcessLookupError:
                present = False
            record("CHANNEL_OPEN", process_present=present, exit_code=None, termination_signal=None)
        else:
            record("OBSERVATION_DEADLINE", cause="INCONCLUSIVE")
        storage.save(
            directory / "receipt.json",
            {
                "schema": SCHEMA,
                "files": storage.hashes(directory, tuple(names)),
            },
        )
    finally:
        channel.close()


class Observer:
    """Parent gates detect observer loss; no detachment, restart or signal interception."""

    def __init__(self, directory: Path, session: str, plan: str, deadline: datetime) -> None:
        remaining = (deadline - datetime.now(timezone.utc)).total_seconds()
        if not 0 < remaining <= 2700:
            raise ContractError("OBSERVER_WINDOW_INVALID")
        self.launcher_pid = os.getppid()
        storage.create(directory)
        context = multiprocessing.get_context("spawn")
        self.channel, child = context.Pipe()
        self.process = context.Process(
            target=watch,
            args=(
                child,
                directory,
                {
                    "session_id": session,
                    "plan_sha256": plan,
                    "supervisor": identity(),
                },
                deadline,
            ),
        )
        try:
            self.process.start()
        except BaseException:
            self.channel.close()
            child.close()
            raise
        child.close()
        try:
            if not self.channel.poll(5) or self.channel.recv() != "READY":
                raise ContractError("OBSERVER_NOT_READY")
        except BaseException:
            self.channel.close()
            self.process.join(1)
            if self.process.is_alive():
                self.process.terminate()
                self.process.join(1)
            if self.process.is_alive():
                self.process.kill()
                self.process.join(1)
            raise ContractError("OBSERVER_NOT_READY") from None

    def check(self) -> None:
        if os.getppid() != self.launcher_pid:
            raise ContractError("LAUNCHER_LOST")
        if not self.process.is_alive():
            raise ContractError("OBSERVER_LOST")

    def close(self, shutdown: str = "UNCONFIRMED") -> None:
        try:
            # Loss of the launcher vetoes work, not reporting completed cleanup.
            if not self.process.is_alive():
                raise ContractError("OBSERVER_LOST")
            self.channel.send(shutdown if shutdown == "TERMINATED" else "UNCONFIRMED")
        finally:
            self.channel.close()
            self.process.join(6)
            if self.process.is_alive():
                self.process.terminate()
                self.process.join(1)
            if self.process.is_alive():
                self.process.kill()
                self.process.join(1)
        if self.process.exitcode != 0:
            raise ContractError("OBSERVER_FAILED")


def verify(directory: Path, session: str, plan: str) -> dict[str, Any]:
    """An observer seal proves its records, not completion of S41 or cloud STOP."""
    receipt = storage.unseal(directory / "receipt.json")
    paths = sorted(directory.glob("[0-9]*.json"))
    names = tuple(p.name for p in paths)
    if (
        not 1 <= len(names) <= 543
        or names != tuple(f"{i:06d}.json" for i in range(len(names)))
        or receipt != {"schema": SCHEMA, "files": storage.hashes(directory, names)}
    ):
        raise ContractError("OBSERVER_RECEIPT_MISMATCH")
    values = [storage.unseal(p) for p in paths]
    for value in values:
        if (
            value.get("schema") != SCHEMA
            or value.get("session_id") != session
            or value.get("plan_sha256") != plan
            or value.get("state")
            not in {
                "OBSERVING",
                "CHANNEL_OPEN",
                "SUPERVISOR_CHANNEL_LOST",
                "SUPERVISOR_REPORTED_FINISH",
                "OBSERVATION_DEADLINE",
            }
        ):
            raise ContractError("OBSERVER_BINDING_MISMATCH")
    return {
        "integrity": "VERIFIED",
        "last_observation": values[-1],
        "operational_shutdown": "REQUIRES_INDEPENDENT_S41_AND_ADMINISTRATIVE_RECEIPTS",
    }
