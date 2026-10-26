"""Prospective graph workload for S41; no second lifecycle supervisor."""

from collections.abc import Callable
from dataclasses import asdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, cast

from s39_p import storage
from s41_p.contracts import Approval, Limits, require
from s43_m.agents import AGENTS
from s48.embedding import Encoder
from s48.governance import verify_snapshot
from s48.retrieval import verify_index

from aries.classification.contracts import PreparedReference, instant_from_json
from aries.preprocessing import PreparedDocument
from aries.preprocessing.contracts import fingerprint

from . import SCHEMA
from .diagnostics import Journal, failure
from .executor import LiveExecutor, SimulatedExecutor, SpawnSimulatedExecutor
from .graph import GraphPorts
from .protocol import configuration
from .workflow import implementation, run

PURPOSE = "S49_AUTHOR_GRAPH_CLASSIFICATION_EXTRACTION_EVIDENCE_SUMMARY"


class GraphApproval(Approval):
    def validate(self, plan_hash: str, mode: str, now: datetime) -> None:
        require(
            self.purpose == PURPOSE
            and self.plan_sha256 == plan_hash
            and self.mode == mode
            and self.revoked is False
            and now < instant_from_json(self.expires_at)
            and all(
                isinstance(v, str) and bool(v.strip()) for v in (self.reference, self.approved_by)
            ),
            "S49_AUTHORIZATION_REQUIRED",
        )


def approve(path: Path | None, sha: str, mode: str, now: datetime) -> Approval:
    require(path is not None, "S49_AUTHORIZATION_REQUIRED")
    assert path is not None
    value = GraphApproval(**storage.unseal(path))
    value.validate(sha, mode, now)
    return value


def prepare(
    source: Path,
    snapshot: dict[str, Any],
    index: dict[str, Any],
    settings: dict[str, Any],
    limits: Limits,
) -> str:
    doc = verify_snapshot(snapshot)
    verify_index(index)
    GraphPorts(doc, settings["mode"]).validate_config(settings)
    require(
        limits.max_calls == 3
        and limits.attempt_seconds <= 185
        and limits.continue_invalid is False,
        "S49_LIMITS_REQUIRED",
    )
    # Three task slots on ONE exact document, not three synthetic documents falsely
    # admitted through the historical S41 classification-only grant.
    refs = [asdict(PreparedReference.of(doc)) for _ in AGENTS]
    value = {
        "schema": SCHEMA,
        "mode": settings["mode"],
        "snapshot": snapshot,
        "index": index,
        "config": settings,
        "inputs": refs,
        "agents": list(AGENTS),
        "limits": asdict(limits),
        "software": implementation(),
        "generation": configuration(),
        "grant": {
            "purpose": PURPOSE,
            "requires_explicit_adoption": True,
            "artifacts": [fingerprint(snapshot), *[fingerprint(s) for s in index["sources"]]],
            "external_processing": "PENDING_SESSION_APPROVAL",
        },
        "policy": {"retries": 0, "fallback": False, "scientific_evaluation": "NOT_PERFORMED"},
    }
    storage.create(source)
    storage.save(source / "plan.json", value)
    reopen(source)
    return cast(str, fingerprint(value))


def reopen(source: Path) -> tuple[dict[str, Any], list[PreparedDocument]]:
    value = storage.unseal(source / "plan.json")
    require(
        set(value)
        == {
            "schema",
            "mode",
            "snapshot",
            "index",
            "config",
            "inputs",
            "agents",
            "limits",
            "software",
            "generation",
            "grant",
            "policy",
        },
        "S49_PLAN_FIELDS",
    )
    doc = verify_snapshot(value["snapshot"])
    verify_index(value["index"])
    GraphPorts(doc, value["mode"]).validate_config(value["config"])
    limits = Limits(**value["limits"])
    require(
        value["schema"] == SCHEMA
        and value["software"] == implementation()
        and value["generation"] == configuration()
        and value["mode"] == value["config"]["mode"]
        and value["agents"] == list(AGENTS)
        and limits.max_calls == 3
        and limits.attempt_seconds <= 185
        and not limits.continue_invalid
        and value["inputs"] == [asdict(PreparedReference.of(doc)) for _ in AGENTS]
        and value["grant"]
        == {
            "purpose": PURPOSE,
            "requires_explicit_adoption": True,
            "artifacts": [
                fingerprint(value["snapshot"]),
                *[fingerprint(s) for s in value["index"]["sources"]],
            ],
            "external_processing": "PENDING_SESSION_APPROVAL",
        }
        and value["policy"]
        == {"retries": 0, "fallback": False, "scientific_evaluation": "NOT_PERFORMED"},
        "S49_PLAN_MISMATCH",
    )
    return value, [doc] * 3


class GraphWorkload:
    schema = "s49-supervised-session-v1"
    reopen = staticmethod(reopen)
    approval = staticmethod(approve)

    def __init__(
        self,
        encoder: Encoder,
        authorization: Path | None = None,
        *,
        spawn_simulated: bool = False,
    ) -> None:
        self.encoder = encoder
        self.authorization = authorization
        self.spawn_simulated = spawn_simulated
        self.executor: LiveExecutor | SimulatedExecutor | SpawnSimulatedExecutor | None = None

    @property
    def calls(self) -> int:
        return self.executor.calls if self.executor is not None else 0

    def execute(
        self,
        source: Path,
        output: Path,
        guard: Callable[[], None],
        stop_at: datetime,
        key_file: Path | None,
    ) -> tuple[list[str], int, str, str | None]:
        plan, _ = reopen(source)
        limits = Limits(**plan["limits"])

        def before_call() -> None:
            guard()
            require(
                (stop_at - datetime.now(timezone.utc)).total_seconds() > limits.attempt_seconds,
                "INSUFFICIENT_TIME_FOR_ATTEMPT",
            )

        journal = None
        if plan["mode"] == "LIVE":
            require(key_file is not None, "PRIVATE_KEY_REQUIRED")
            approve(self.authorization, fingerprint(plan), "LIVE", datetime.now(timezone.utc))
            assert key_file is not None
            journal = Journal(output / "diagnostics", fingerprint(plan))
            executor: Any = LiveExecutor(
                key_file,
                before_call,
                timeout=limits.attempt_seconds,
                max_calls=3,
                max_total_tokens=limits.max_total_tokens,
                diagnostics=journal,
            )
        else:
            executor = (
                SpawnSimulatedExecutor(
                    before_call,
                    timeout=limits.attempt_seconds,
                    failure=plan["config"]["failure"],
                    agent=plan["config"]["failure_agent"],
                )
                if self.spawn_simulated
                else SimulatedExecutor(plan["config"]["failure"], plan["config"]["failure_agent"])
            )
        self.executor = executor
        try:
            before_call()
            result = run(
                plan["snapshot"],
                plan["index"],
                self.encoder,
                output / "graph",
                settings=plan["config"],
                executor=executor,
                session={
                    "plan_sha256": fingerprint(plan),
                    "source": str(source),
                    "authorization": str(self.authorization) if self.authorization else None,
                    "lifecycle_owner": "s41_p.workflow.run",
                    "shutdown": "PENDING",
                },
                gate=before_call,
            )
            if journal is not None:
                journal.emit({"stage": "graph_persisted"})
            calls = self.calls
            failed = result["processing_status"] != "COMPLETE"
            # S41's existing logical receipt references one independently reopenable
            # graph envelope rather than pretending this is a classification attempt.
            persist = journal.save_artifact if journal is not None else storage.save
            persist(
                output / "graph-reference.json",
                {
                    "input": plan["inputs"][0],
                    "method": {"name": SCHEMA, "mode": plan["mode"]},
                    "state": "OPERATIONAL_ERROR" if failed else "SUCCEEDED",
                    "error_code": "GRAPH_INCOMPLETE" if failed else None,
                    "result": {"result_sha256": fingerprint(result)},
                },
            )
        except BaseException as error:
            if journal is not None:
                journal.emit({"stage": "graph_error", **failure(error)})
            raise
        finally:
            if journal is not None:
                journal.close()
        return (
            ["graph-reference.json"],
            calls,
            "ABORTED" if failed else "COMPLETE",
            ("GRAPH_INCOMPLETE" if failed else None),
        )
