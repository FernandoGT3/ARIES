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
from aries.contracts import ContractError
from aries.preprocessing import PreparedDocument
from aries.preprocessing.contracts import fingerprint

from . import SCHEMA
from .diagnostics import Journal, failure
from .executor import LiveExecutor, SimulatedExecutor, SpawnSimulatedExecutor
from .graph import GraphPorts
from .live_projection import validate as validate_live_projection
from .protocol import configuration
from .retrieval_strategy import validate as validate_retrieval_strategy
from .token_preflight import Preflight
from .token_preflight import validate as validate_token_preflight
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
    *,
    retrieval_strategy: dict[str, Any] | None = None,
    live_projection: dict[str, Any] | None = None,
    token_preflight: dict[str, Any] | None = None,
) -> str:
    doc = verify_snapshot(snapshot)
    verify_index(index)
    GraphPorts(doc, settings["mode"]).validate_config(settings)
    if (
        any(item is not None for item in (live_projection, token_preflight))
        and retrieval_strategy is None
    ):
        raise ContractError("P0_B2_RETRIEVAL_STRATEGY_REQUIRED")
    if live_projection is not None and (token_preflight is None or settings["mode"] != "LIVE"):
        raise ContractError("P0_B2_LIVE_PROJECTION_CONTRACT_REQUIRED")
    if retrieval_strategy is not None:
        validate_retrieval_strategy(retrieval_strategy, index)
    if live_projection is not None:
        assert retrieval_strategy is not None
        validate_live_projection(live_projection, snapshot, index, retrieval_strategy)
    if token_preflight is not None:
        validate_token_preflight(token_preflight)
    require(
        limits.max_calls == 3
        and limits.attempt_seconds <= 185
        and limits.continue_invalid is False,
        "S49_LIMITS_REQUIRED",
    )
    # Three task slots on ONE exact document, not three synthetic documents falsely
    # admitted through the historical S41 classification-only grant.
    refs = [asdict(PreparedReference.of(doc)) for _ in AGENTS]
    artifacts = [fingerprint(snapshot), *[fingerprint(s) for s in index["sources"]]]
    if retrieval_strategy is not None:
        artifacts.append(retrieval_strategy["sha256"])
    if live_projection is not None:
        artifacts.append(live_projection["sha256"])
    if token_preflight is not None:
        artifacts.append(token_preflight["sha256"])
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
            "artifacts": artifacts,
            "external_processing": "PENDING_SESSION_APPROVAL",
        },
        "policy": {"retries": 0, "fallback": False, "scientific_evaluation": "NOT_PERFORMED"},
    }
    if retrieval_strategy is not None:
        value["retrieval_strategy"] = retrieval_strategy
    if live_projection is not None:
        value["live_projection"] = live_projection
    if token_preflight is not None:
        value["token_preflight"] = token_preflight
    storage.create(source)
    storage.save(source / "plan.json", value)
    reopen(source)
    return cast(str, fingerprint(value))


def reopen(source: Path) -> tuple[dict[str, Any], list[PreparedDocument]]:
    value = storage.unseal(source / "plan.json")
    fields = {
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
    }
    optional = {"retrieval_strategy", "live_projection", "token_preflight"}
    require(set(value) - fields <= optional and fields <= set(value), "S49_PLAN_FIELDS")
    doc = verify_snapshot(value["snapshot"])
    verify_index(value["index"])
    GraphPorts(doc, value["mode"]).validate_config(value["config"])
    strategy = value.get("retrieval_strategy")
    if strategy is not None:
        validate_retrieval_strategy(strategy, value["index"])
    projection = value.get("live_projection")
    if projection is not None:
        require(
            strategy is not None
            and value.get("token_preflight") is not None
            and value["mode"] == "LIVE",
            "P0_B2_LIVE_PROJECTION_CONTRACT_REQUIRED",
        )
        assert strategy is not None
        validate_live_projection(projection, value["snapshot"], value["index"], strategy)
    token_contract = value.get("token_preflight")
    if token_contract is not None:
        require(strategy is not None, "P0_B2_RETRIEVAL_STRATEGY_REQUIRED")
        validate_token_preflight(token_contract)
    artifacts = [
        fingerprint(value["snapshot"]),
        *[fingerprint(s) for s in value["index"]["sources"]],
    ]
    for key in ("retrieval_strategy", "live_projection", "token_preflight"):
        if key in value:
            artifacts.append(value[key]["sha256"])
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
            "artifacts": artifacts,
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
        token_preflight: Preflight | None = None,
    ) -> None:
        self.encoder = encoder
        self.authorization = authorization
        self.spawn_simulated = spawn_simulated
        self.token_preflight = token_preflight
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
            if plan.get("live_projection") is not None:
                require(
                    plan["live_projection"]["rights_kind"] == "HUMAN_DECISION",
                    "P0_B2_TEST_ONLY_CANNOT_AUTHORIZE_LIVE",
                )
            if plan.get("token_preflight") is not None:
                require(self.token_preflight is not None, "S49_EXACT_TOKEN_PREFLIGHT_PENDING")
                assert self.token_preflight is not None
                require(
                    self.token_preflight.specification == plan["token_preflight"],
                    "S49_TOKEN_PREFLIGHT_CONTRACT_MISMATCH",
                )
            assert key_file is not None
            journal = Journal(output / "diagnostics", fingerprint(plan))
            executor: Any = LiveExecutor(
                key_file,
                before_call,
                timeout=limits.attempt_seconds,
                max_calls=3,
                max_total_tokens=limits.max_total_tokens,
                diagnostics=journal,
                token_preflight=self.token_preflight,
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
                retrieval_strategy=plan.get("retrieval_strategy"),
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
