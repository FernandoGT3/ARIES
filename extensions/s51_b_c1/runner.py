"""Fail-closed runner boundary for the future S51-B C1 condition."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import asdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Protocol, cast

from s39_p.storage import create, hashes, private, save, unseal
from s49.executor import Executor, verify_generation
from s49.protocol import http_payload, parse, request
from s49.token_preflight import Preflight

from aries.classification.contracts import (
    ClassificationResult,
    Decision,
    Label,
    instant_from_json,
    object_fields,
)
from aries.contracts import ContractError
from aries.extraction.contracts import ExtractionResult
from aries.extraction.workflow import file_hash
from aries.preprocessing import PreparedDocument
from aries.preprocessing.contracts import fingerprint
from aries.summarization.contracts import SummaryResult

from .authorization import (
    AUTHORIZATION_SCHEMA,
    GCP_AUTHORIZATION_SCHEMA,
    GCP_EXECUTION_AUTHORIZATION_SCHEMA,
    _selected,
    validate_c1_authorization,
    validate_c1_execution_authorization,
    validate_gcp_authorization,
    validate_gcp_execution_authorization,
)
from .gcp_runtime import validate_gcp_runtime_evidence, verify_gcp_runtime
from .ledger import STAGES, BatchAttemptLedger
from .runtime_gate import validate_runtime_evidence, verify_local_runtime

RESULT_SCHEMA = "s51-protocol-a-c1-results-v1"
PLAN_SCHEMA = "s51-protocol-a-c1-plan-v1"
RECEIPT_SCHEMA = "s51-protocol-a-c1-receipt-v1"
AGENTS = {"A05": "classification", "A06": "extraction", "A08": "summarization"}


class TokenPreflight(Protocol):
    def check(self, payload: dict[str, Any], consumed_tokens: int) -> dict[str, Any]: ...


RequestBuilder = Callable[[str, PreparedDocument, dict[str, Any], dict[str, Any]], dict[str, Any]]
ResponseParser = Callable[
    [str, str, PreparedDocument, dict[str, Any], dict[str, Any], datetime],
    tuple[dict[str, Any], list[Any]],
]
PerformanceObserver = Callable[[dict[str, Any]], None]


def runner_implementation() -> dict[str, str]:
    root = Path(__file__).resolve().parents[2]
    paths = [
        *Path(__file__).parent.glob("*.py"),
        root / "extensions/s49/executor.py",
        root / "extensions/s49/protocol.py",
        root / "extensions/s49/token_preflight.py",
    ]
    return {str(path.relative_to(root)): file_hash(path) for path in sorted(paths)}


def _operational_preflight(preflight: TokenPreflight) -> None:
    if type(preflight) is not Preflight:
        raise ContractError("S51_C1_TRUSTED_TOKEN_PREFLIGHT_REQUIRED")
    trusted = cast(Any, preflight)
    trusted.__post_init__()
    trusted.operational()
    if "check" in vars(trusted) or "count" in vars(trusted.counter):
        raise ContractError("S51_C1_TRUSTED_TOKEN_PREFLIGHT_REQUIRED")


def _preflight_values(evidence: dict[str, Any]) -> tuple[int, int]:
    prompt = evidence.get("prompt_tokens")
    reserve = evidence.get("output_reserve_tokens")
    if type(prompt) is not int or prompt < 0 or type(reserve) is not int or reserve <= 0:
        raise ContractError("S51_C1_PREFLIGHT_EVIDENCE_INVALID")
    return prompt, reserve


def _stage(
    status: str,
    *,
    reason: str | None = None,
    request_sha256: str | None = None,
    preflight: dict[str, Any] | None = None,
    usage: dict[str, Any] | None = None,
    result: dict[str, Any] | None = None,
    references: list[Any] | None = None,
    runtime_evidence_sha256: str | None = None,
) -> dict[str, Any]:
    return {
        "status": status,
        "reason": reason,
        "request_sha256": request_sha256,
        "preflight": preflight,
        "usage": usage,
        "result": result,
        "references": references,
        "runtime_evidence_sha256": runtime_evidence_sha256,
    }


def _actual_tokens(usage: dict[str, Any] | None) -> int:
    if usage is None:
        return 0
    total = usage.get("total_tokens")
    if type(total) is not int or total < 0:
        raise ContractError("S51_C1_USAGE_INVALID")
    return total


def _run_document(
    source: dict[str, Any],
    *,
    rank: int,
    observed_at: datetime,
    ledger: BatchAttemptLedger,
    authorization: dict[str, Any],
    preflight: TokenPreflight,
    executor_factory: Callable[[str], Executor],
    expected_mode: str,
    execution_authorization: dict[str, Any] | None,
    initial_runtime_evidence: dict[str, Any] | None,
    execution_environment: str,
    gcp_session_path: Path | None,
    request_builder: RequestBuilder,
    response_parser: ResponseParser,
    performance_observer: PerformanceObserver | None = None,
) -> dict[str, Any]:
    document = PreparedDocument.from_mapping(source["prepared"])
    candidate_id = source["candidate"]["example_id"]
    context: dict[str, Any] = {"chunks": []}
    upstream: dict[str, Any] = {}
    session_reserved = 0
    result = {
        "rank": rank,
        "candidate_id": candidate_id,
        "document_id": document.source_document_id,
        "document_version": document.source_document_version,
        "prepared_id": document.prepared_id,
        "prepared_sha256": document.output_sha256,
        "content_sha256": document.content_sha256,
        "stages": {stage: _stage("SKIPPED", reason="UPSTREAM_NOT_REACHED") for stage in STAGES},
    }
    for index, stage in enumerate(STAGES):
        agent = AGENTS[stage]
        stage_request = request_builder(agent, document, context, upstream)
        payload = http_payload(stage_request, document)
        payload_sha256 = fingerprint(payload)
        try:
            if expected_mode == "LIVE":
                _operational_preflight(preflight)
            evidence = preflight.check(payload, session_reserved)
            prompt_tokens, output_reserve = _preflight_values(evidence)
            if (
                index >= authorization["max_calls_per_session"]
                or session_reserved + prompt_tokens + output_reserve
                > authorization["max_tokens_per_session"]
            ):
                raise ContractError("S51_C1_SESSION_RESERVE_EXCEEDED")
        except ContractError as error:
            result["stages"][stage] = _stage(
                "PREFLIGHT_FAILED", reason=str(error), request_sha256=payload_sha256
            )
            for successor in STAGES[index + 1 :]:
                result["stages"][successor] = _stage("SKIPPED", reason="UPSTREAM_PREFLIGHT_FAILED")
            break

        transport_runtime_sha256: str | None = None
        if expected_mode == "LIVE":
            if execution_authorization is None or initial_runtime_evidence is None:
                raise ContractError("S51_C1_EXECUTION_GATE_INVALID")
            if execution_environment == "LOCAL_PRIVATE_ACADEMIC":
                current_runtime = verify_local_runtime(
                    port=execution_authorization["runtime_port"],
                    expected_runtime_identity=execution_authorization["runtime_identity"],
                    expected_arguments_sha256=execution_authorization["runtime_arguments_sha256"],
                    expected_model_identity=execution_authorization["model_identity"],
                )
            else:
                if gcp_session_path is None:
                    raise ContractError("S51_C1_GCP_SESSION_EVIDENCE_REQUIRED")
                current_runtime = verify_gcp_runtime(
                    execution_authorization,
                    gcp_session_path,
                    expected_process_identity=initial_runtime_evidence["process_identity"],
                )
            if current_runtime["process_identity"] != initial_runtime_evidence["process_identity"]:
                raise ContractError("S51_C1_RUNTIME_CHANGED_BEFORE_TRANSPORT")
            # The per-transport recheck must preserve the initial process identity.
            # Results bind to the sealed initial evidence rather than a fresh timestamp.
            transport_runtime_sha256 = fingerprint(initial_runtime_evidence)

        executor = executor_factory(agent)
        if executor.mode != expected_mode:
            raise ContractError("S51_C1_EXECUTOR_MODE_MISMATCH")
        ledger.claim(
            candidate_id,
            stage,
            prompt_tokens=prompt_tokens,
            output_reserve_tokens=output_reserve,
        )
        session_reserved += prompt_tokens + output_reserve
        ledger.mark_transport_started(candidate_id, stage)
        try:
            generation = executor.invoke(stage_request, document)
        except Exception as error:
            ledger.finish(candidate_id, stage, "OPERATIONAL_ERROR", actual_total_tokens=None)
            result["stages"][stage] = _stage(
                "OPERATIONAL_ERROR",
                reason=type(error).__name__,
                request_sha256=payload_sha256,
                preflight=evidence,
                runtime_evidence_sha256=transport_runtime_sha256,
            )
            for successor in STAGES[index + 1 :]:
                result["stages"][successor] = _stage("SKIPPED", reason="UPSTREAM_OPERATIONAL_ERROR")
            if performance_observer is not None:
                performance_observer(
                    {
                        "schema": "s51-protocol-a-c1-performance-observation-v1",
                        "rank": rank,
                        "candidate_id": candidate_id,
                        "stage": stage,
                        "status": "OPERATIONAL_ERROR",
                        "duration_seconds": None,
                        "usage": None,
                        "retry": 0,
                    }
                )
            break
        try:
            generation = verify_generation(asdict(generation), payload, expected_mode)
            parsed, references = response_parser(
                agent, generation.final, document, context, upstream, observed_at
            )
            actual = _actual_tokens(generation.usage)
            ledger.finish(candidate_id, stage, "SUCCESS", actual_total_tokens=actual)
            result["stages"][stage] = _stage(
                "SUCCEEDED",
                request_sha256=generation.request_sha256,
                preflight=evidence,
                usage=generation.usage,
                result=parsed,
                references=references,
                runtime_evidence_sha256=transport_runtime_sha256,
            )
            if performance_observer is not None:
                performance_observer(
                    {
                        "schema": "s51-protocol-a-c1-performance-observation-v1",
                        "rank": rank,
                        "candidate_id": candidate_id,
                        "stage": stage,
                        "status": "SUCCEEDED",
                        "duration_seconds": generation.duration_seconds,
                        "usage": generation.usage,
                        "retry": 0,
                    }
                )
        except ContractError as error:
            ledger.finish(candidate_id, stage, "INVALID_RESPONSE", actual_total_tokens=None)
            result["stages"][stage] = _stage(
                "INVALID_RESPONSE",
                reason=str(error),
                request_sha256=payload_sha256,
                preflight=evidence,
                runtime_evidence_sha256=transport_runtime_sha256,
            )
            for successor in STAGES[index + 1 :]:
                result["stages"][successor] = _stage("SKIPPED", reason="UPSTREAM_INVALID_RESPONSE")
            if performance_observer is not None:
                performance_observer(
                    {
                        "schema": "s51-protocol-a-c1-performance-observation-v1",
                        "rank": rank,
                        "candidate_id": candidate_id,
                        "stage": stage,
                        "status": "INVALID_RESPONSE",
                        "duration_seconds": generation.duration_seconds,
                        "usage": generation.usage,
                        "retry": 0,
                    }
                )
            break
        if stage == "A05":
            classification = ClassificationResult.from_mapping(parsed)
            upstream["classification"] = parsed
            if (
                classification.decision != Decision.CLASSIFIED
                or classification.label != Label.RELEVANT
            ):
                result["stages"]["A06"] = _stage("SKIPPED", reason="A05_DID_NOT_FORWARD_RELEVANT")
                result["stages"]["A08"] = _stage("SKIPPED", reason="A05_DID_NOT_FORWARD_RELEVANT")
                break
        elif stage == "A06":
            upstream["extraction"] = parsed
    return result


def run_c1(
    corpus: dict[str, Any],
    authorization: dict[str, Any],
    output_dir: Path,
    ledger_path: Path,
    preflight: TokenPreflight,
    *,
    executor_factory: Callable[[str], Executor],
    test_only: bool = True,
    execution_authorization_path: Path | None = None,
    local_authorization_path: Path | None = None,
    gcp_rights_path: Path | None = None,
    gcp_session_path: Path | None = None,
    request_builder: RequestBuilder = request,
    response_parser: ResponseParser = parse,
    clock: Callable[[], datetime] = lambda: datetime.now(timezone.utc),
) -> dict[str, Any]:
    """Execute only through an injected Executor; never instantiate LiveExecutor."""
    observed_at = clock()
    authorization_schema = authorization.get("schema")
    local_authorization: dict[str, Any] | None = None
    gcp_rights: dict[str, Any] | None = None
    if authorization_schema == AUTHORIZATION_SCHEMA:
        validate_c1_authorization(corpus, authorization, observed_at)
        execution_environment = "LOCAL_PRIVATE_ACADEMIC"
    elif authorization_schema == GCP_AUTHORIZATION_SCHEMA:
        if local_authorization_path is None or gcp_rights_path is None:
            raise ContractError("S51_C1_GCP_PREREQUISITES_REQUIRED")
        local_authorization = unseal(private(local_authorization_path))
        gcp_rights = unseal(private(gcp_rights_path))
        validate_gcp_authorization(
            corpus,
            local_authorization,
            gcp_rights,
            authorization,
            observed_at,
            require_executable_scope=True,
        )
        execution_environment = "GCP_PRIVATE_VM_ACADEMIC"
    else:
        raise ContractError("S51_C1_AUTHORIZATION_SCHEMA_INVALID")
    expected_mode = "SIMULATED" if test_only else "LIVE"
    execution_authorization: dict[str, Any] | None = None
    runtime_evidence: dict[str, Any] | None = None
    execution_authorization_artifact_sha256: str | None = None
    if not test_only:
        if execution_authorization_path is None:
            raise ContractError("S51_C1_EXECUTION_DECISION_REQUIRED")
        execution_authorization_path = private(execution_authorization_path)
        execution_authorization = unseal(execution_authorization_path)
        if execution_authorization.get("schema") == GCP_EXECUTION_AUTHORIZATION_SCHEMA:
            if local_authorization is None or gcp_rights is None or gcp_session_path is None:
                raise ContractError("S51_C1_GCP_PREREQUISITES_REQUIRED")
            validate_gcp_execution_authorization(
                corpus,
                local_authorization,
                gcp_rights,
                authorization,
                execution_authorization,
                observed_at,
            )
        else:
            validate_c1_execution_authorization(
                corpus, authorization, execution_authorization, observed_at
            )
        _operational_preflight(preflight)
        execution_authorization_artifact_sha256 = file_hash(execution_authorization_path)
        if execution_environment == "LOCAL_PRIVATE_ACADEMIC":
            runtime_evidence = verify_local_runtime(
                port=execution_authorization["runtime_port"],
                expected_runtime_identity=execution_authorization["runtime_identity"],
                expected_arguments_sha256=execution_authorization["runtime_arguments_sha256"],
                expected_model_identity=execution_authorization["model_identity"],
            )
        else:
            assert gcp_session_path is not None
            runtime_evidence = verify_gcp_runtime(execution_authorization, gcp_session_path)

    output_dir = private(output_dir)
    create(output_dir)
    ledger = BatchAttemptLedger(
        ledger_path,
        corpus_sha256=authorization["corpus_sha256"],
        max_attempts=authorization["max_attempts_aggregated"],
        max_total_tokens=authorization["max_total_tokens"],
    )
    selected = _selected(corpus)
    save(output_dir / "authorization.json", authorization)
    if local_authorization is not None and gcp_rights is not None:
        save(output_dir / "local-authorization.json", local_authorization)
        save(output_dir / "gcp-rights.json", gcp_rights)
    if execution_authorization is not None and runtime_evidence is not None:
        save(output_dir / "execution-authorization.json", execution_authorization)
        save(output_dir / "runtime-evidence.json", runtime_evidence)
    plan = {
        "schema": PLAN_SCHEMA,
        "corpus_sha256": authorization["corpus_sha256"],
        "authorization_sha256": fingerprint(authorization),
        "execution_authorization_sha256": (
            fingerprint(execution_authorization) if execution_authorization is not None else None
        ),
        "execution_authorization_artifact_sha256": (execution_authorization_artifact_sha256),
        "runtime_evidence_sha256": (
            fingerprint(runtime_evidence) if runtime_evidence is not None else None
        ),
        "document_order": [row["candidate"]["example_id"] for row in selected],
        "executor_mode": expected_mode,
        "execution_environment": execution_environment,
        "test_only": test_only,
        "max_calls_per_session": authorization["max_calls_per_session"],
        "max_tokens_per_session": authorization["max_tokens_per_session"],
        "max_attempts_aggregated": authorization["max_attempts_aggregated"],
        "max_total_tokens": authorization["max_total_tokens"],
        "retry": 0,
        "fallback": False,
        "external_destinations": [],
    }
    save(output_dir / "plan.json", plan)
    rows = [
        _run_document(
            row,
            rank=rank,
            observed_at=observed_at,
            ledger=ledger,
            authorization=authorization,
            preflight=preflight,
            executor_factory=executor_factory,
            expected_mode=expected_mode,
            execution_authorization=execution_authorization,
            initial_runtime_evidence=runtime_evidence,
            execution_environment=execution_environment,
            gcp_session_path=gcp_session_path,
            request_builder=request_builder,
            response_parser=response_parser,
        )
        for rank, row in enumerate(selected, 1)
    ]
    ledger_snapshot = ledger.snapshot()
    save(output_dir / "ledger.json", ledger_snapshot)
    result = {
        "schema": RESULT_SCHEMA,
        "observed_at_utc": observed_at.isoformat(),
        "corpus_sha256": authorization["corpus_sha256"],
        "authorization_sha256": fingerprint(authorization),
        "execution_authorization_sha256": plan["execution_authorization_sha256"],
        "runtime_evidence_sha256": plan["runtime_evidence_sha256"],
        "plan_sha256": fingerprint(plan),
        "ledger_sha256": fingerprint(ledger_snapshot),
        "executor_mode": expected_mode,
        "execution_environment": execution_environment,
        "test_only": test_only,
        "rows": rows,
        "attempt_count": ledger_snapshot["attempt_count"],
        "reserved_tokens": ledger_snapshot["reserved_tokens"],
        "actual_tokens": ledger_snapshot["actual_tokens"],
        "retry": 0,
        "fallback": False,
    }
    save(output_dir / "results.json", result)
    producer = runner_implementation()
    artifact_names = ["authorization.json"]
    if local_authorization is not None:
        artifact_names.extend(("local-authorization.json", "gcp-rights.json"))
    if execution_authorization is not None:
        artifact_names.extend(("execution-authorization.json", "runtime-evidence.json"))
    artifact_names.extend(("plan.json", "ledger.json", "results.json"))
    receipt = {
        "schema": RECEIPT_SCHEMA,
        "complete": True,
        "producer": producer,
        "producer_sha256": fingerprint(producer),
        "files": hashes(output_dir, tuple(artifact_names)),
        "ledger_database_sha256": file_hash(ledger.db_path),
    }
    save(output_dir / "receipt.json", receipt)
    return reopen_c1(output_dir, ledger.db_path, corpus)


def _expected_ledger_status(stage: dict[str, Any]) -> str | None:
    status = stage.get("status")
    if not isinstance(status, str):
        return "INVALID"
    return {
        "SUCCEEDED": "SUCCESS",
        "INVALID_RESPONSE": "INVALID_RESPONSE",
        "OPERATIONAL_ERROR": "OPERATIONAL_ERROR",
        "PREFLIGHT_FAILED": None,
        "SKIPPED": None,
    }.get(status, "INVALID")


def _validate_success_result(
    stage: str,
    value: dict[str, Any],
    document: PreparedDocument,
    upstream: dict[str, Any],
) -> None:
    if stage == "A05":
        classification = ClassificationResult.from_mapping(value)
        classification.validate(document)
        upstream["classification"] = value
    elif stage == "A06":
        classification = ClassificationResult.from_mapping(upstream["classification"])
        extraction = ExtractionResult.from_mapping(value)
        extraction.validate(document, classification)
        upstream["extraction"] = value
    else:
        classification = ClassificationResult.from_mapping(upstream["classification"])
        extraction = ExtractionResult.from_mapping(upstream["extraction"])
        summary = SummaryResult.from_mapping(value)
        summary.validate(document, classification, extraction, authorized=True)


def reopen_c1(output_dir: Path, ledger_path: Path, corpus: dict[str, Any]) -> dict[str, Any]:
    """Reopen all sealed files and match every result to the durable ledger."""
    output_dir = private(output_dir)
    authorization = unseal(output_dir / "authorization.json")
    plan = unseal(output_dir / "plan.json")
    execution_environment = plan.get("execution_environment", "LOCAL_PRIVATE_ACADEMIC")
    local_authorization = (
        unseal(output_dir / "local-authorization.json")
        if execution_environment == "GCP_PRIVATE_VM_ACADEMIC"
        else None
    )
    gcp_rights = (
        unseal(output_dir / "gcp-rights.json")
        if execution_environment == "GCP_PRIVATE_VM_ACADEMIC"
        else None
    )
    execution_authorization = (
        unseal(output_dir / "execution-authorization.json")
        if plan.get("test_only") is False
        else None
    )
    runtime_evidence = (
        unseal(output_dir / "runtime-evidence.json") if plan.get("test_only") is False else None
    )
    ledger_snapshot = unseal(output_dir / "ledger.json")
    result = unseal(output_dir / "results.json")
    receipt = unseal(output_dir / "receipt.json")
    object_fields(
        receipt,
        {
            "schema",
            "complete",
            "producer",
            "producer_sha256",
            "files",
            "ledger_database_sha256",
        },
    )
    artifact_names = ["authorization.json"]
    if execution_environment == "GCP_PRIVATE_VM_ACADEMIC":
        artifact_names.extend(("local-authorization.json", "gcp-rights.json"))
    if plan.get("test_only") is False:
        artifact_names.extend(("execution-authorization.json", "runtime-evidence.json"))
    artifact_names.extend(("plan.json", "ledger.json", "results.json"))
    expected_files = hashes(output_dir, tuple(artifact_names))
    if (
        receipt["schema"] != RECEIPT_SCHEMA
        or receipt["complete"] is not True
        or receipt["producer_sha256"] != fingerprint(receipt["producer"])
        or receipt["producer"] != runner_implementation()
        or receipt["files"] != expected_files
        or receipt["ledger_database_sha256"] != file_hash(ledger_path)
        or plan.get("schema") != PLAN_SCHEMA
        or result.get("schema") != RESULT_SCHEMA
        or result.get("execution_environment", "LOCAL_PRIVATE_ACADEMIC") != execution_environment
        or result.get("authorization_sha256") != fingerprint(authorization)
        or result.get("execution_authorization_sha256")
        != plan.get("execution_authorization_sha256")
        or result.get("runtime_evidence_sha256") != plan.get("runtime_evidence_sha256")
        or result.get("plan_sha256") != fingerprint(plan)
        or result.get("ledger_sha256") != fingerprint(ledger_snapshot)
        or plan.get("authorization_sha256") != fingerprint(authorization)
        or fingerprint(corpus) != plan.get("corpus_sha256")
        or result.get("corpus_sha256") != plan.get("corpus_sha256")
    ):
        raise ContractError("S51_C1_RESULT_PACKAGE_INTEGRITY")
    observed_at = instant_from_json(result["observed_at_utc"])
    if execution_environment == "LOCAL_PRIVATE_ACADEMIC":
        validate_c1_authorization(corpus, authorization, observed_at)
    elif local_authorization is not None and gcp_rights is not None:
        validate_gcp_authorization(
            corpus,
            local_authorization,
            gcp_rights,
            authorization,
            observed_at,
            require_executable_scope=True,
        )
    else:
        raise ContractError("S51_C1_GCP_RESULT_PREREQUISITES_MISSING")
    if plan.get("test_only") is False:
        if execution_authorization is None or runtime_evidence is None:
            raise ContractError("S51_C1_RESULT_PACKAGE_INTEGRITY")
        if execution_environment == "GCP_PRIVATE_VM_ACADEMIC":
            assert local_authorization is not None and gcp_rights is not None
            validate_gcp_execution_authorization(
                corpus,
                local_authorization,
                gcp_rights,
                authorization,
                execution_authorization,
                observed_at,
            )
            validate_gcp_runtime_evidence(runtime_evidence, execution_authorization)
        else:
            validate_c1_execution_authorization(
                corpus, authorization, execution_authorization, observed_at
            )
            validate_runtime_evidence(
                runtime_evidence,
                port=execution_authorization["runtime_port"],
                expected_runtime_identity=execution_authorization["runtime_identity"],
                expected_arguments_sha256=execution_authorization["runtime_arguments_sha256"],
                expected_model_identity=execution_authorization["model_identity"],
            )
        if (
            plan.get("execution_authorization_sha256") != fingerprint(execution_authorization)
            or plan.get("runtime_evidence_sha256") != fingerprint(runtime_evidence)
            or not isinstance(plan.get("execution_authorization_artifact_sha256"), str)
            or len(plan["execution_authorization_artifact_sha256"]) != 64
            or any(
                character not in "0123456789abcdef"
                for character in plan["execution_authorization_artifact_sha256"]
            )
        ):
            raise ContractError("S51_C1_EXECUTION_EVIDENCE_MISMATCH")
    elif any(
        plan.get(key) is not None
        for key in (
            "execution_authorization_sha256",
            "execution_authorization_artifact_sha256",
            "runtime_evidence_sha256",
        )
    ):
        raise ContractError("S51_C1_TEST_ONLY_EXECUTION_EVIDENCE_INVALID")
    selected = _selected(corpus)
    if plan["document_order"] != [row["candidate"]["example_id"] for row in selected] or len(
        result.get("rows", [])
    ) != len(selected):
        raise ContractError("S51_C1_RESULT_SET_INVALID")
    ledger = BatchAttemptLedger(
        ledger_path,
        corpus_sha256=plan["corpus_sha256"],
        max_attempts=plan["max_attempts_aggregated"],
        max_total_tokens=plan["max_total_tokens"],
    )
    if ledger.snapshot() != ledger_snapshot:
        raise ContractError("S51_C1_LEDGER_SNAPSHOT_MISMATCH")
    claimed: set[tuple[str, str]] = set()
    for row, source in zip(result["rows"], selected, strict=True):
        document = PreparedDocument.from_mapping(source["prepared"])
        object_fields(
            row,
            {
                "rank",
                "candidate_id",
                "document_id",
                "document_version",
                "prepared_id",
                "prepared_sha256",
                "content_sha256",
                "stages",
            },
        )
        expected_identity = {
            "candidate_id": source["candidate"]["example_id"],
            "document_id": document.source_document_id,
            "document_version": document.source_document_version,
            "prepared_id": document.prepared_id,
            "prepared_sha256": document.output_sha256,
            "content_sha256": document.content_sha256,
        }
        if any(row.get(key) != value for key, value in expected_identity.items()) or set(
            row.get("stages", {})
        ) != set(STAGES):
            raise ContractError("S51_C1_RESULT_BINDING_INVALID")
        upstream: dict[str, Any] = {}
        for stage in STAGES:
            stage_result = row["stages"][stage]
            object_fields(
                stage_result,
                {
                    "status",
                    "reason",
                    "request_sha256",
                    "preflight",
                    "usage",
                    "result",
                    "references",
                    "runtime_evidence_sha256",
                },
            )
            expected_status = _expected_ledger_status(stage_result)
            if expected_status == "INVALID":
                raise ContractError("S51_C1_STAGE_STATE_INVALID")
            entry = ledger.get(row["candidate_id"], stage)
            if expected_status is None:
                if entry is not None:
                    raise ContractError("S51_C1_UNEXPECTED_CLAIM")
            elif entry is None or entry["status"] != expected_status:
                raise ContractError("S51_C1_CLAIM_MISMATCH")
            else:
                claimed.add((row["candidate_id"], stage))
            if expected_status is not None:
                expected_runtime_sha256 = (
                    plan["runtime_evidence_sha256"] if plan["test_only"] is False else None
                )
                if stage_result["runtime_evidence_sha256"] != expected_runtime_sha256:
                    raise ContractError("S51_C1_TRANSPORT_RUNTIME_EVIDENCE_MISMATCH")
            if stage_result["status"] == "SKIPPED":
                if any(
                    stage_result[key] is not None
                    for key in (
                        "request_sha256",
                        "preflight",
                        "usage",
                        "result",
                        "references",
                        "runtime_evidence_sha256",
                    )
                ):
                    raise ContractError("S51_C1_SKIPPED_STAGE_INVALID")
                continue
            stage_request = request(AGENTS[stage], document, {"chunks": []}, upstream)
            if stage_result["request_sha256"] != fingerprint(http_payload(stage_request, document)):
                raise ContractError("S51_C1_REQUEST_HASH_MISMATCH")
            if expected_status is not None:
                evidence = stage_result["preflight"]
                if not isinstance(evidence, dict) or entry is None:
                    raise ContractError("S51_C1_PREFLIGHT_EVIDENCE_INVALID")
                prompt_tokens, output_reserve = _preflight_values(evidence)
                if (
                    prompt_tokens != entry["prompt_tokens"]
                    or output_reserve != entry["output_reserve_tokens"]
                ):
                    raise ContractError("S51_C1_CLAIM_BUDGET_MISMATCH")
            if stage_result["status"] == "SUCCEEDED":
                if not isinstance(stage_result["result"], dict) or not isinstance(
                    stage_result["references"], list
                ):
                    raise ContractError("S51_C1_RESULT_VALUE_INVALID")
                _validate_success_result(stage, stage_result["result"], document, upstream)
    ledger_keys = {(entry["candidate_id"], entry["agent"]) for entry in ledger_snapshot["attempts"]}
    if claimed != ledger_keys or (
        result["attempt_count"] != ledger_snapshot["attempt_count"]
        or result["reserved_tokens"] != ledger_snapshot["reserved_tokens"]
        or result["actual_tokens"] != ledger_snapshot["actual_tokens"]
    ):
        raise ContractError("S51_C1_LEDGER_RESULT_MISMATCH")
    return {
        "authorization": authorization,
        "execution_authorization": execution_authorization,
        "runtime_evidence": runtime_evidence,
        "plan": plan,
        "ledger": ledger_snapshot,
        "results": result,
        "receipt": receipt,
    }
