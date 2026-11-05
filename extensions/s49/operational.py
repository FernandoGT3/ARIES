"""S49 plan gates over the already verified S42/S43 control; no cloud CLI."""

import sys
from dataclasses import asdict, replace
from pathlib import Path
from typing import Any

from s39_p import storage
from s41_p.contracts import Limits, Observation, require
from s41_p.workflow import run as supervised_run
from s42_p.cloud import GCloud, utc
from s42_p.control import Config, validate_live_credentials
from s42_p.watchdog import validate_lease
from s43_p.rehearsal import (
    GovernedRehearsalControl,
    RehearsalWindow,
    validate_temporal_projection,
)
from s43_p.safety import AdministrativeShutdownGuard, ShutdownPlan
from s48.embedding import Encoder

from aries.classification.contracts import instant_from_json
from aries.preprocessing.contracts import fingerprint

from .authorization import validate_bundle
from .observer import Observer
from .recovery_evidence import validate as validate_recovery_evidence
from .session import GraphWorkload, approve, reopen
from .token_preflight import Preflight
from .verification import inspect

VERSIONED_LIVE_ENTRYPOINT = "s49.operational_driver"


def bind_temporal_limits(
    template: Limits,
    shutdown: ShutdownPlan,
    hard_success_deadline: str,
) -> Limits:
    """Derive S41 limits from one explicit S43 window; never inherit its times."""
    start = instant_from_json(shutdown.start_not_before_utc)
    stop = instant_from_json(shutdown.planned_stop_utc)
    termination = instant_from_json(shutdown.termination_time_utc)
    derived = replace(
        template,
        session_seconds=(termination - start).total_seconds(),
        shutdown_reserve_seconds=(termination - stop).total_seconds(),
        deadline_utc=shutdown.termination_time_utc,
    )
    validate_temporal_projection(
        derived,
        shutdown,
        instant_from_json(hard_success_deadline),
    )
    return derived


def validate_prepared_temporal_projection(
    dossier: dict[str, Any],
    plan: dict[str, Any],
    shutdown: ShutdownPlan,
    watchdog_lease: dict[str, Any],
) -> RehearsalWindow:
    """Reopen-time temporal binding for P0-B2 preparation, without time admission."""
    window = validate_temporal_projection(
        Limits(**plan["limits"]),
        shutdown,
        instant_from_json(dossier["hard_success_deadline_utc"]),
    )
    start = instant_from_json(shutdown.start_not_before_utc)
    finish = instant_from_json(dossier["hard_success_deadline_utc"])
    require(
        dossier.get("start_not_before_utc") == shutdown.start_not_before_utc
        and dossier.get("planned_stop_utc") == shutdown.planned_stop_utc
        and dossier.get("termination_time_utc") == shutdown.termination_time_utc
        and dossier.get("graph_plan_sha256") == fingerprint(plan)
        and dossier.get("shutdown_plan_sha256") == shutdown.sha256
        and dossier.get("max_seconds") == int((finish - start).total_seconds()),
        "S49_TEMPORAL_DOSSIER_MISMATCH",
    )
    lease_hash = dossier.get("watchdog_lease_sha256")
    require(isinstance(lease_hash, str), "S49_WATCHDOG_DOSSIER_MISMATCH")
    stop_at, finish_at = validate_lease(
        watchdog_lease,
        lease_hash,
        require_real_cloud=True,
    )
    require(
        watchdog_lease.get("config_sha256") == dossier.get("config_sha256")
        and watchdog_lease.get("plan_sha256") == fingerprint(plan)
        and stop_at == window.termination_at
        and finish_at == window.finish_at,
        "S49_WATCHDOG_DOSSIER_MISMATCH",
    )
    return window


def readiness(
    directory: Path,
    expected_dossier_sha256: str,
    *,
    token_preflight: Preflight | None = None,
) -> tuple[dict[str, Any], dict[str, Any], Config, ShutdownPlan, RehearsalWindow]:
    """Pure offline readiness: reopen persisted artifacts without B, cloud or time admission."""
    directory = storage.private(directory)
    dossier = storage.unseal(directory / "dossier.json")
    require(fingerprint(dossier) == expected_dossier_sha256, "DOSSIER_CHANGED")
    source = directory / "graph-plan"
    plan, _ = reopen(source)
    require(fingerprint(plan) == dossier["graph_plan_sha256"], "GRAPH_PLAN_CHANGED")

    p0_b2 = plan.get("live_projection") is not None
    recovery_evidence: dict[str, Any] | None = None
    if p0_b2:
        require(
            plan["live_projection"]["rights_kind"] == "HUMAN_DECISION"
            and plan.get("token_preflight", {}).get("test_only") is False,
            "P0_B2_LIVE_RIGHTS_OR_TOKEN_CONTRACT_PENDING",
        )
        require(token_preflight is not None, "P0_B2_EXACT_TOKENIZER_RUNTIME_PENDING")
        assert token_preflight is not None
        token_preflight.operational()
        require(
            token_preflight.specification == plan["token_preflight"],
            "S49_TOKEN_PREFLIGHT_CONTRACT_MISMATCH",
        )
        evidence = dossier.get("recovery_evidence")
        require(isinstance(evidence, dict), "RECOVERY_EVIDENCE_REQUIRED")
        assert isinstance(evidence, dict)
        recovery_evidence = evidence
        validate_recovery_evidence(recovery_evidence)

    config_value = storage.unseal(directory / "config.json")
    require(fingerprint(config_value) == dossier["config_sha256"], "CONFIG_CHANGED")
    config_value["prompt_tokens"] = tuple(config_value["prompt_tokens"])
    config = Config(**config_value)
    config.validate()
    shutdown = ShutdownPlan(**storage.unseal(directory / "shutdown-plan.json"))
    shutdown.validate()
    require(
        shutdown.sha256 == dossier["shutdown_plan_sha256"]
        and config.plan_sha256 == fingerprint(plan)
        and Path(config.plan_directory) == source
        and Path(config.authorization_path) == directory / "shutdown-authorization.json",
        "DOSSIER_BINDING_MISMATCH",
    )
    require(
        dossier["max_calls"] == 3
        and dossier["max_seconds"] == 2400
        and dossier["max_cost_usd"] == 1
        and plan["mode"] == config.mode == "LIVE",
        "S49_SCOPE_MISMATCH",
    )
    if recovery_evidence is not None:
        require(
            recovery_evidence["baseline_scheduling_sha256"]
            == shutdown.previous_scheduling_sha256
            == shutdown.baseline_scheduling_sha256
            and recovery_evidence["firewall_sha256"] == config.firewall_sha256,
            "RECOVERY_EVIDENCE_DOSSIER_MISMATCH",
        )

    if p0_b2:
        lease = storage.unseal(directory / "watchdog-lease.json")
        window = validate_prepared_temporal_projection(dossier, plan, shutdown, lease)
    else:
        window = validate_temporal_projection(
            Limits(**plan["limits"]),
            shutdown,
            instant_from_json(dossier["hard_success_deadline_utc"]),
        )

    output = storage.private(Path(dossier["output_directory"]))
    audit = storage.private(Path(dossier["audit_directory"]))
    require(
        output.parent == directory.parent == audit.parent
        and len({output, audit, directory}) == 3
        and not output.exists()
        and not audit.exists(),
        "OUTPUT_MUST_BE_NEW_AND_INDEPENDENT",
    )
    validate_live_credentials(config)
    return dossier, plan, config, shutdown, window


def require_versioned_live_entrypoint(name: str | None = None) -> None:
    """Reject unsafe ephemeral wrappers before any LIVE mutation."""
    if name is None:
        spec = getattr(sys.modules.get("__main__"), "__spec__", None)
        name = getattr(spec, "name", None)
    require(name == VERSIONED_LIVE_ENTRYPOINT, "VERSIONED_ENTRYPOINT_REQUIRED")


class GraphSessionControl(GovernedRehearsalControl):
    observer: Observer | None = None

    def observe(self) -> Observation:
        if self.observer is not None:
            self.observer.check()
        return super().observe()

    def __init__(self, *args: Any, graph_authorization: Path, **kwargs: Any) -> None:
        self.graph_authorization = graph_authorization
        super().__init__(*args, **kwargs)
        require(self.config.local_port == 8080, "S49_PORT_MISMATCH")

    def load_plan(self) -> tuple[dict[str, Any], list[Any]]:
        return reopen(Path(self.config.plan_directory))

    def plan_authorization_gate(self) -> None:
        self.shutdown_authorization_gate()
        approve(self.graph_authorization, self.config.plan_sha256, self.mode, utc())

    def execution_window_gate(self) -> None:
        """Read-only admission; no waiting, claims, scheduling or watchdog writes."""
        if self.observer is not None:
            self.observer.check()
        self.plan_authorization_gate()
        plan, _ = self.load_plan()
        stop_at, _ = self.session_window(Limits(**plan["limits"]))
        now = utc()
        require(
            now >= instant_from_json(self.shutdown_plan.start_not_before_utc),
            "SESSION_START_NOT_YET_AUTHORIZED",
        )
        require(now < stop_at, "SESSION_DEADLINE")
        require(
            (stop_at - now).total_seconds() >= self.config.boot_seconds,
            "SESSION_RESERVE_INSUFFICIENT",
        )

    def preflight(self) -> Observation:
        # S41 may also be called directly: reject before audit creation/arming.
        self.execution_window_gate()
        return super().preflight()

    def validate_before_scheduling(self) -> dict[str, Any]:
        # Unlike the no-generation trial, this gate adopts the exact input+context
        # grant for all three generative nodes before any scheduling mutation.
        self.plan_authorization_gate()
        return super().validate_before_scheduling()


def preflight(
    directory: Path,
    expected_dossier_sha256: str,
    *,
    cloud: GCloud | None = None,
    token_preflight: Preflight | None = None,
) -> tuple[dict[str, Any], GraphSessionControl]:
    """Read-only deterministic/admin gates. Requires real approvals; creates nothing."""
    directory = storage.private(directory)
    dossier, plan, config, shutdown, _ = readiness(
        directory,
        expected_dossier_sha256,
        token_preflight=token_preflight,
    )
    # Validate the actual serialized B approval bundle before cloud reads, output
    # creation, exclusive claims, scheduling or START. TEST ONLY in-memory
    # approvals cannot substitute this check.
    validate_bundle(directory, dossier, plan, config, shutdown, utc())
    audit = storage.private(Path(dossier["audit_directory"]))
    backend = cloud or GCloud()
    require(not backend.operations(15), "CONCURRENT_OPERATION")
    control = GraphSessionControl(
        config,
        directory / "operations-approval.json",
        audit,
        graph_authorization=directory / "graph-authorization.json",
        shutdown_plan=shutdown,
        shutdown_authorization=directory / "shutdown-authorization.json",
        success_deadline=instant_from_json(dossier["hard_success_deadline_utc"]),
        enable_mutations=True,
        cloud=backend,
    )
    current = control.validate_before_scheduling()
    # The historical Recovery A proves how the previous scheduling was cleared.
    # This fresh readback independently proves the new session still starts from
    # the same clean baseline before an execution intent or cloud mutation.
    AdministrativeShutdownGuard(backend).application_command(
        current,
        shutdown,
        storage.unseal(directory / "shutdown-authorization.json"),
        utc(),
    )
    control.confirm_watchdog_lease_before_scheduling()
    require(fingerprint(asdict(config)) == dossier["config_sha256"], "CONFIG_CHANGED")
    return dossier, control


def execute(
    directory: Path,
    expected_dossier_sha256: str,
    *,
    enable_live: bool = False,
    token_preflight: Preflight | None = None,
) -> dict[str, Any]:
    """Explicit future operation, never called by demo, query or preparation.

    Recovery remains a separate S43 guard operation and authorization. This method
    requires its verified clean baseline before applying the new protected window.
    """
    require(enable_live is True, "LIVE_DISABLED_BY_DEFAULT")
    require_versioned_live_entrypoint()
    if token_preflight is None:
        dossier, control = preflight(directory, expected_dossier_sha256)
    else:
        dossier, control = preflight(
            directory, expected_dossier_sha256, token_preflight=token_preflight
        )
    control.execution_window_gate()
    observer = Observer(
        Path(dossier["audit_directory"] + "-observer"),
        dossier["session_id"],
        control.config.plan_sha256,
        instant_from_json(dossier["hard_success_deadline_utc"]),
    )
    control.observer = observer
    shutdown_state = "UNCONFIRMED"
    primary: BaseException | None = None
    try:
        # Atomic local ownership BEFORE scheduling: concurrent invocations cannot
        # both mutate cloud, even while the experimental approval is still unclaimed.
        # This is append-only, not a retry lease; uncertain mutation stays consumed.
        storage.save(
            directory / "execution-intent.json",
            {"dossier_sha256": expected_dossier_sha256, "at": utc().isoformat()},
        )
        control.execution_window_gate()
        backend = control.cloud
        shutdown = control.shutdown_plan
        authorization = storage.unseal(directory / "shutdown-authorization.json")
        guard = AdministrativeShutdownGuard(backend)
        command = guard.application_command(backend.describe(15), shutdown, authorization, utc())
        # A timeout is uncertain: do not retry blindly. Independent readback decides.
        from aries.contracts import ContractError

        try:
            backend.commands.run(command, 15)
        except ContractError:
            guard.verify_configured(backend.describe(15), shutdown)
        guard.verify_configured(backend.describe(15), shutdown)
        result = supervised_run(
            Path(control.config.plan_directory),
            Path(dossier["output_directory"]),
            expected_plan_sha256=control.config.plan_sha256,
            authorization=directory / "graph-authorization.json",
            control=control,
            enable_live=True,
            key_file=Path(control.config.api_key_path),
            before_claim=control.execution_window_gate,
            diagnostics=True,
            workload=GraphWorkload(
                Encoder(Path(dossier["embedding_model_directory"])),
                directory / "graph-authorization.json",
                token_preflight=token_preflight,
            ),
        )
        inspect(Path(dossier["output_directory"]))
        shutdown_state = result.get("shutdown", "UNCONFIRMED")
        return result
    except BaseException as error:
        primary = error
        raise
    finally:
        try:
            observer.close(shutdown_state)
        except BaseException:
            if primary is None:
                raise
            primary.add_note("OBSERVER_FINALIZATION_FAILED")
