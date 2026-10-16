"""Execução independente por método, consulta verificadora e comparação descritiva."""

from dataclasses import asdict
from datetime import datetime, timezone
from pathlib import Path
from time import perf_counter
from typing import Any
from uuid import UUID, uuid4

from aries.classification.contracts import (
    ClassificationError,
    ClassificationResult,
    PreparedReference,
    instant_from_json,
    object_fields,
)
from aries.contracts import ContractError
from aries.preprocessing import PreparedDocument
from aries.preprocessing.contracts import fingerprint

from . import SCHEMA, history, plan
from .methods import Method, check_identity, instantiate
from .storage import create, hashes, private, save, software, unseal

STATES = {
    "SUCCEEDED",
    "INVALID_RESPONSE",
    "OPERATIONAL_ERROR",
    "NOT_EXECUTED",
    "BLOCKED_AUTHORIZATION",
}
INVALID_CODES = {
    "INVALID_JSON",
    "INVALID_RESPONSE_ENVELOPE",
    "EMPTY_COMPLETION",
    "INVALID_CLASSIFICATION_CONTRACT",
    "INVALID_EVIDENCE_SCHEMA",
    "EVIDENCE_NOT_FOUND",
    "EVIDENCE_AMBIGUOUS",
    "INCOMPLETE_COMPLETION",
    "INVALID_USAGE",
    "OUTPUT_TOKEN_LIMIT_EXCEEDED",
}
AUTH_CODES = {"INPUT_NOT_AUTHORIZED", "HTTP_UNAUTHORIZED", "HTTP_FORBIDDEN"}
OPERATIONAL_CODES = {
    "CLASSIFICATION_FAILED",
    "READ_TIMEOUT",
    "CONNECT_TIMEOUT",
    "TRANSPORT_FAILED",
    "HTTP_UNAVAILABLE",
    "HTTP_RATE_LIMIT",
    "HTTP_SERVER_ERROR",
    "MODEL_NOT_READY",
}


def failure_state(code: str) -> str:
    if code in AUTH_CODES:
        return "BLOCKED_AUTHORIZATION"
    if code in INVALID_CODES or code == "INVALID_OUTPUT_SCHEMA":
        return "INVALID_RESPONSE"
    if code in OPERATIONAL_CODES:
        return "OPERATIONAL_ERROR"
    raise ContractError("UNEXPECTED_METHOD_FAILURE_OR_IDENTITY_MISMATCH")


ROW_FIELDS = {
    "input",
    "method",
    "state",
    "result",
    "error_code",
    "started_at",
    "finished_at",
    "duration_seconds",
    "tokens",
    "model_runtime_observed",
    "historical_attempt",
}
RECEIPT_FIELDS = {
    "schema",
    "execution_id",
    "plan_directory",
    "plan_sha256",
    "plan_files",
    "software",
    "status",
    "started_at",
    "finished_at",
    "duration_seconds",
    "attempt_files",
    "logical_sha256",
}


def validate_result(
    value: object, document: PreparedDocument, method: Method
) -> ClassificationResult:
    result = ClassificationResult.from_mapping(value)
    result.validate(document)
    check_identity(result, method.descriptor())
    return result


def passive_row(
    document: PreparedDocument, method: Method, historical_attempt: dict[str, Any] | None = None
) -> dict[str, Any]:
    row: dict[str, Any] = {
        "input": asdict(PreparedReference.of(document)),
        "method": method.descriptor(),
        "state": "NOT_EXECUTED",
        "result": None,
        "error_code": None,
        "started_at": None,
        "finished_at": None,
        "duration_seconds": None,
        "tokens": None,
        "model_runtime_observed": None,
        "historical_attempt": None,
    }
    if method.mode == "LIVE_BLOCKED":
        row.update(state="BLOCKED_AUTHORIZATION", error_code="LIVE_NOT_AUTHORIZED")
        return row
    if method.mode == "NOT_EXECUTED":
        return row
    if method.mode == "HISTORICAL_REPLAY":
        if historical_attempt is None:
            raise ContractError("HISTORICAL_ATTEMPT_REQUIRED")
        validate_result(historical_attempt["result"], document, method)
        row.update(
            state="SUCCEEDED",
            result=historical_attempt["result"],
            tokens=historical_attempt["telemetry"].get("usage"),
            historical_attempt=historical_attempt,
        )
        # Duração desta consulta não se passa por duração da inferência anterior.
        return row
    return row


def execute(
    document: PreparedDocument, method: Method, historical_attempt: dict[str, Any] | None = None
) -> dict[str, Any]:
    row = passive_row(document, method, historical_attempt)
    if method.mode in {"LIVE_BLOCKED", "NOT_EXECUTED", "HISTORICAL_REPLAY"}:
        return row
    started, tick = datetime.now(timezone.utc), perf_counter()
    classifier = instantiate(method)
    try:
        candidate = classifier.classify(document)
    except ClassificationError as error:
        row.update(state=failure_state(error.code), error_code=error.code)
    except ContractError:
        row.update(state="INVALID_RESPONSE", error_code="INVALID_OUTPUT_SCHEMA")
    else:
        if not isinstance(candidate, ClassificationResult):
            row.update(state="INVALID_RESPONSE", error_code="INVALID_OUTPUT_SCHEMA")
        else:
            # Divergência de identidade/evidência é corrupção: invalida todo o lote.
            validate_result(candidate.to_mapping(), document, method)
            row.update(state="SUCCEEDED", result=candidate.to_mapping())
    row.update(
        started_at=started.isoformat(),
        finished_at=datetime.now(timezone.utc).isoformat(),
        duration_seconds=perf_counter() - tick,
    )
    return row


def validate_row(
    row: dict[str, Any], document: PreparedDocument, method: Method, old: dict[str, Any] | None
) -> None:
    object_fields(row, ROW_FIELDS)
    if (
        row["input"] != asdict(PreparedReference.of(document))
        or row["method"] != method.descriptor()
    ):
        raise ContractError("ATTEMPT_INPUT_OR_METHOD_MISMATCH")
    state = row["state"]
    if state not in STATES or row["model_runtime_observed"] is not None:
        raise ContractError("ATTEMPT_STATE_OR_OBSERVATION_INVALID")
    if state == "SUCCEEDED":
        validate_result(row["result"], document, method)
        if row["error_code"] is not None:
            raise ContractError("SUCCESS_WITH_ERROR")
    elif row["result"] is not None:
        raise ContractError("FAILURE_WITH_RESULT")
    if method.mode in {"LIVE_BLOCKED", "NOT_EXECUTED", "HISTORICAL_REPLAY"}:
        if row != passive_row(document, method, old):
            raise ContractError("PASSIVE_ATTEMPT_MISMATCH")
    else:
        if (
            state == "NOT_EXECUTED"
            or row["historical_attempt"] is not None
            or row["tokens"] is not None
        ):
            raise ContractError("EXECUTION_METADATA_MISMATCH")
        start, finish = (instant_from_json(row[n]) for n in ("started_at", "finished_at"))
        history.duration(row["duration_seconds"])
        if finish < start:
            raise ContractError("ATTEMPT_TIME_MISMATCH")
        if row["result"] is not None:
            created = instant_from_json(row["result"]["created_at"])
            if not start <= created <= finish:
                raise ContractError("RESULT_TIME_MISMATCH")
        elif not isinstance(row["error_code"], str) or not row["error_code"]:
            raise ContractError("ERROR_CODE_REQUIRED")
        elif state != failure_state(row["error_code"]):
            raise ContractError("ERROR_STATE_MISMATCH")


def logical(rows: list[dict[str, Any]], plan_value: dict[str, Any]) -> str:
    """Projeção separada: snapshot integral mantido; timestamps dos recibos intactos."""
    projection = []
    for row in rows:
        result = row["result"]
        projection.append(
            {
                "input": row["input"],
                "method": row["method"],
                "state": row["state"],
                "result_sha256": result["result_sha256"] if result else None,
                "error_code": row["error_code"],
                "historical_sha256": row["historical_attempt"]["sha256"]
                if row["historical_attempt"]
                else None,
            }
        )
    return fingerprint(
        {
            "schema": SCHEMA,
            "inputs": plan_value["inputs"],
            "policy": plan_value["policy"],
            "software": plan_value["software"],
            "input_files": plan_value["input_files"],
            "rows": projection,
        }
    )


def run(plan_directory: Path, output: Path, *, expected_plan_sha256: str) -> dict[str, Any]:
    value, documents = plan.reopen(plan_directory)
    if fingerprint(value) != expected_plan_sha256:
        raise ContractError("EXPECTED_PLAN_HASH_MISMATCH")
    plan_files = hashes(plan_directory, ("plan.json",))
    protected: tuple[Path, ...] = (plan_directory, Path(value["admission_directory"]))
    if value["historical"] is not None:
        protected += (Path(value["historical"]["directory"]),)
    output = create(output, protected)
    started, tick = datetime.now(timezone.utc), perf_counter()
    attempts, rows = [], []
    methods = [Method.from_mapping(v) for v in value["methods"]]
    old = (
        history.reopen(Path(value["historical"]["directory"]), documents)
        if value["historical"]
        else [None] * len(documents)
    )
    try:
        for i, (document, previous) in enumerate(zip(documents, old, strict=True)):
            for j, method in enumerate(methods):
                current, _ = plan.reopen(plan_directory)
                if current != value or hashes(plan_directory, ("plan.json",)) != plan_files:
                    raise ContractError("PLAN_CHANGED_DURING_RUN")
                row = execute(document, method, previous)
                validate_row(row, document, method, previous)
                name = f"attempt-{i + 1}-{j + 1}.json"
                save(output / name, row)
                attempts.append(name)
                rows.append(row)
        current, _ = plan.reopen(plan_directory)
        if current != value or hashes(plan_directory, ("plan.json",)) != plan_files:
            raise ContractError("PLAN_CHANGED_DURING_RUN")
    except Exception:
        # Propaga o erro; somente recibo inválido sanitizado, nunca sucesso parcial oculto.
        save(
            output / "invalid.json",
            {
                "schema": SCHEMA,
                "status": "INVALID_BATCH",
                "error_code": "INTEGRITY_OR_UNEXPECTED_FAILURE",
                "plan_sha256": fingerprint(value),
                "started_at": started.isoformat(),
                "finished_at": datetime.now(timezone.utc).isoformat(),
                "preserved_attempt_files": hashes(output, tuple(attempts)),
            },
        )
        raise
    receipt = {
        "schema": SCHEMA,
        "execution_id": str(uuid4()),
        "plan_directory": str(private(plan_directory)),
        "plan_sha256": fingerprint(value),
        "plan_files": plan_files,
        "software": software(),
        "status": "COMPLETE",
        "started_at": started.isoformat(),
        "finished_at": datetime.now(timezone.utc).isoformat(),
        "duration_seconds": perf_counter() - tick,
        "attempt_files": hashes(output, tuple(attempts)),
        "logical_sha256": logical(rows, value),
    }
    save(output / "receipt.json", receipt)
    return inspect(output)


def reopen(directory: Path) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    directory = private(directory)
    if (directory / "invalid.json").exists():
        raise ContractError("INVALID_BATCH")
    receipt_hash = hashes(directory, ("receipt.json",))
    receipt = object_fields(unseal(directory / "receipt.json"), RECEIPT_FIELDS)
    if (
        receipt["schema"] != SCHEMA
        or receipt["status"] != "COMPLETE"
        or receipt["software"] != software()
    ):
        raise ContractError("RESULT_SOFTWARE_OR_SCHEMA_MISMATCH")
    try:
        if str(UUID(receipt["execution_id"])) != receipt["execution_id"]:
            raise ValueError
    except (ValueError, TypeError, AttributeError) as error:
        raise ContractError("INVALID_EXECUTION_ID") from error
    source = private(Path(receipt["plan_directory"]))
    value, documents = plan.reopen(source)
    if (
        fingerprint(value) != receipt["plan_sha256"]
        or hashes(source, ("plan.json",)) != receipt["plan_files"]
    ):
        raise ContractError("RESULT_PLAN_MISMATCH")
    start, finish = (instant_from_json(receipt[n]) for n in ("started_at", "finished_at"))
    if finish < start or start < instant_from_json(value["created_at"]):
        raise ContractError("RECEIPT_TIME_MISMATCH")
    history.duration(receipt["duration_seconds"])
    methods = [Method.from_mapping(v) for v in value["methods"]]
    names = tuple(
        f"attempt-{i + 1}-{j + 1}.json" for i in range(len(documents)) for j in range(len(methods))
    )
    if {p.name for p in directory.iterdir()} != {*names, "receipt.json"}:
        raise ContractError("RESULT_MEMBERSHIP_MISMATCH")
    expected = hashes(directory, names)
    if receipt["attempt_files"] != expected:
        raise ContractError("RESULT_FILE_HASH_MISMATCH")
    old = (
        history.reopen(Path(value["historical"]["directory"]), documents)
        if value["historical"]
        else [None] * len(documents)
    )
    rows = []
    for i, (document, previous) in enumerate(zip(documents, old, strict=True)):
        for j, method in enumerate(methods):
            row = unseal(directory / f"attempt-{i + 1}-{j + 1}.json")
            validate_row(row, document, method, previous)
            if row["started_at"] is not None and not (
                start
                <= instant_from_json(row["started_at"])
                <= instant_from_json(row["finished_at"])
                <= finish
            ):
                raise ContractError("ATTEMPT_OUTSIDE_RECEIPT")
            rows.append(row)
    if receipt["logical_sha256"] != logical(rows, value):
        raise ContractError("LOGICAL_HASH_MISMATCH")
    current, _ = plan.reopen(source)
    if (
        current != value
        or hashes(directory, names) != expected
        or hashes(directory, ("receipt.json",)) != receipt_hash
        or hashes(source, ("plan.json",)) != receipt["plan_files"]
    ):
        raise ContractError("INPUT_OR_OUTPUT_CHANGED_DURING_QUERY")
    return rows, receipt


def inspect(directory: Path) -> dict[str, Any]:
    rows, receipt = reopen(directory)
    grouped: dict[str, list[dict[str, Any]]] = {}
    for row in rows:
        grouped.setdefault(row["input"]["snapshot_sha256"], []).append(row)
    pairs = []
    for snapshot, attempts in grouped.items():
        states = [r["result"]["label"] or "abstained" for r in attempts if r["result"] is not None]
        comparison = (
            "NOT_COMPARABLE"
            if len(attempts) != 2 or len(states) != 2
            else "AGREE"
            if states[0] == states[1]
            else "DISAGREE"
        )
        pairs.append({"snapshot_sha256": snapshot, "comparison": comparison, "methods": attempts})
    return {
        "schema": SCHEMA,
        "purpose": "SYNTHETIC_ENGINEERING_ONLY",
        "scientific_evaluation": "NOT_PERFORMED",
        "provenance": {
            key: receipt[key] for key in ("execution_id", "plan_directory", "plan_sha256")
        },
        "logical_sha256": receipt["logical_sha256"],
        "documents": len(grouped),
        "items": pairs,
    }
