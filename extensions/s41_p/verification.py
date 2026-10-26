"""Read-only reopening; no classifier, preparation, process or control port calls."""

from pathlib import Path
from typing import Any

from s37_gcp.config import InferenceError, Settings
from s37_gcp_v2.protocol import parse_final
from s39_p import storage
from s39_p.methods import Method, check_identity
from s39_p.workflow import AUTH_CODES, INVALID_CODES, OPERATIONAL_CODES, validate_row

from aries.classification.contracts import ClassificationResult, instant_from_json, object_fields
from aries.contracts import ContractError
from aries.preprocessing import PreparedDocument
from aries.preprocessing.contracts import fingerprint

from . import SCHEMA, plan
from .contracts import Approval, Limits, Observation, number, require

LLM_FIELDS = {
    "input",
    "method",
    "state",
    "error_code",
    "result",
    "final_content",
    "telemetry",
    "started_at",
    "finished_at",
    "duration_seconds",
}
RECEIPT_FIELDS = {
    "schema",
    "plan_directory",
    "plan_sha256",
    "authorization_path",
    "approval",
    "mode",
    "simulation_scenario",
    "status",
    "reason",
    "shutdown",
    "started_at",
    "finished_at",
    "duration_seconds",
    "calls",
    "attempt_files",
    "observations",
    "scientific_evaluation",
    "logical_sha256",
}


def validate_llm(row: dict[str, Any], doc: PreparedDocument, descriptor: dict[str, Any]) -> None:
    object_fields(row, LLM_FIELDS)
    require(row["method"] == descriptor, "RESULT_METHOD_MISMATCH")
    require(
        row["state"]
        in {"SUCCEEDED", "INVALID_RESPONSE", "OPERATIONAL_ERROR", "BLOCKED_AUTHORIZATION"},
        "INVALID_ATTEMPT_STATE",
    )
    start, finish = (instant_from_json(row[k]) for k in ("started_at", "finished_at"))
    require(start <= finish, "ATTEMPT_TIME_MISMATCH")
    number(row["duration_seconds"])
    require(row["final_content"] is None or isinstance(row["final_content"], str), "INVALID_FINAL")
    if descriptor["mode"] == "SIMULATED":
        require(row["telemetry"] is None, "SIMULATION_IS_NOT_TELEMETRY")
    elif row["telemetry"] is not None:
        telemetry = row["telemetry"]
        require(isinstance(telemetry, dict), "INVALID_TELEMETRY")
        require(
            set(telemetry) <= {"connect_seconds", "response_seconds", "usage"}, "INVALID_TELEMETRY"
        )
        for key in ("connect_seconds", "response_seconds"):
            if key in telemetry:
                number(telemetry[key])
        usage = telemetry.get("usage")
        if usage is not None:
            object_fields(usage, {"prompt_tokens", "completion_tokens", "total_tokens"})
            require(
                all(type(n) is int and n >= 0 for n in usage.values())
                and usage["total_tokens"] == usage["prompt_tokens"] + usage["completion_tokens"],
                "INVALID_TELEMETRY",
            )
    if row["state"] == "SUCCEEDED":
        require(
            row["error_code"] is None and isinstance(row["final_content"], str), "INVALID_SUCCESS"
        )
        result = ClassificationResult.from_mapping(row["result"])
        result.validate(doc)
        check_identity(result, descriptor)
        require(start <= result.created_at <= finish, "RESULT_TIME_MISMATCH")
        try:
            reparsed = parse_final(row["final_content"], doc, Settings(), result.created_at)
        except InferenceError as error:
            raise ContractError("FINAL_RESULT_MISMATCH") from error
        require(reparsed == result, "FINAL_RESULT_MISMATCH")
    else:
        require(row["result"] is None, "FAILURE_WITH_RESULT")
        codes = {
            "INVALID_RESPONSE": INVALID_CODES | {"INVALID_OUTPUT_SCHEMA"},
            "BLOCKED_AUTHORIZATION": AUTH_CODES,
            "OPERATIONAL_ERROR": OPERATIONAL_CODES
            | {
                "WORKER_FAILED",
                "ATTEMPT_DEADLINE",
                "SUPERVISION_BLOCKED",
            },
        }
        require(row["error_code"] in codes[row["state"]], "INVALID_ERROR_CODE")


def logical(receipt: dict[str, Any], rows: list[dict[str, Any]]) -> str:
    return fingerprint(
        {
            "plan_sha256": receipt["plan_sha256"],
            "mode": receipt["mode"],
            "status": receipt["status"],
            "reason": receipt["reason"],
            "shutdown": receipt["shutdown"],
            "rows": [
                {
                    "input": r["input"],
                    "method": r["method"],
                    "state": r["state"],
                    "error_code": r["error_code"],
                    "result_sha256": r["result"]["result_sha256"] if r["result"] else None,
                }
                for r in rows
            ],
        }
    )


def inspect(directory: Path) -> dict[str, Any]:
    receipt_file = storage.hashes(directory, ("receipt.json",))
    receipt = object_fields(storage.unseal(directory / "receipt.json"), RECEIPT_FIELDS)
    require(
        receipt["schema"] == SCHEMA and receipt["scientific_evaluation"] == "NOT_PERFORMED",
        "INVALID_RECEIPT_SCHEMA",
    )
    value, docs = plan.reopen(Path(receipt["plan_directory"]))
    require(
        fingerprint(value) == receipt["plan_sha256"] and receipt["mode"] == value["mode"],
        "RECEIPT_PLAN_MISMATCH",
    )
    require(
        (receipt["mode"] == "LIVE" and receipt["simulation_scenario"] is None)
        or (
            receipt["mode"] == "SIMULATED"
            and receipt["simulation_scenario"]
            in {"standard", "invalid", "timeout", "unexpected", "hang"}
        ),
        "PROVENANCE_MISMATCH",
    )
    start, finish = (instant_from_json(receipt[k]) for k in ("started_at", "finished_at"))
    require(instant_from_json(value["created_at"]) <= start <= finish, "RECEIPT_TIME_MISMATCH")
    number(receipt["duration_seconds"])
    limits = Limits(**value["limits"])
    approved = Approval(**receipt["approval"])
    approved.validate(receipt["plan_sha256"], receipt["mode"], start)
    require(
        storage.unseal(Path(receipt["authorization_path"])) == receipt["approval"],
        "AUTHORIZATION_CHANGED_OR_REVOKED",
    )
    status = receipt["status"]
    require(status in {"COMPLETE", "ABORTED", "SHUTDOWN_UNCONFIRMED"}, "INVALID_SESSION_STATE")
    require(receipt["shutdown"] in {"NOT_OPENED", "TERMINATED", "UNCONFIRMED"}, "BAD_SHUTDOWN")
    require(
        (status == "SHUTDOWN_UNCONFIRMED") == (receipt["shutdown"] == "UNCONFIRMED"),
        "SHUTDOWN_STATE_MISMATCH",
    )
    require((status == "COMPLETE") == (receipt["reason"] is None), "SESSION_REASON_MISMATCH")
    if receipt["shutdown"] == "NOT_OPENED":
        require(status == "ABORTED" and receipt["calls"] == 0, "SESSION_NOT_OPENED_MISMATCH")
    if status == "COMPLETE":
        require(
            receipt["shutdown"] == "TERMINATED"
            and receipt["calls"] == len(docs)
            and receipt["duration_seconds"] <= limits.session_seconds
            and finish <= instant_from_json(limits.deadline_utc),
            "INCOMPLETE_SESSION",
        )
    require(
        type(receipt["calls"]) is int and 0 <= receipt["calls"] <= limits.max_calls, "CALL_LIMIT"
    )
    require(isinstance(receipt["attempt_files"], dict), "INVALID_MEMBERSHIP")
    names = list(receipt["attempt_files"])
    baseline_names = [f"baseline-{i}.json" for i in range(len(docs))]
    llm_names = [f"llm-{i}.json" for i in range(receipt["calls"])]
    # JSON canonical ordering is lexical; completeness is checked as sets/prefixes.
    actual_base = sorted(n for n in names if n.startswith("baseline-"))
    actual_llm = sorted(n for n in names if n.startswith("llm-"))
    require(
        actual_base == baseline_names[: len(actual_base)]
        and actual_llm == llm_names[: len(actual_llm)]
        and set(names) == set(actual_base + actual_llm)
        and (not actual_llm or actual_base == baseline_names),
        "INVALID_MEMBERSHIP",
    )
    if status == "COMPLETE":
        require(set(names) == set(baseline_names + llm_names), "INCOMPLETE_MEMBERSHIP")
    require({p.name for p in directory.iterdir()} == {*names, "receipt.json"}, "EXTRA_ARTIFACT")
    require(
        storage.hashes(directory, tuple(names)) == receipt["attempt_files"], "ATTEMPT_HASH_MISMATCH"
    )
    rows = []
    by_name = {}
    for name in actual_base + actual_llm:
        row = storage.unseal(directory / name)
        index = int(name.split("-")[1].split(".")[0])
        require(row["input"] == value["inputs"][index], "ATTEMPT_INPUT_MISMATCH")
        if name.startswith("baseline-"):
            validate_row(row, docs[index], Method("RULE_BASELINE", "EXECUTE"), None)
        else:
            validate_llm(row, docs[index], value["methods"][1])
        require(
            start
            <= instant_from_json(row["started_at"])
            <= instant_from_json(row["finished_at"])
            <= finish,
            "ATTEMPT_OUTSIDE_SESSION",
        )
        rows.append(row)
        by_name[name] = row
    require(logical(receipt, rows) == receipt["logical_sha256"], "LOGICAL_HASH_MISMATCH")
    require(
        isinstance(receipt["observations"], list) and bool(receipt["observations"]),
        "OBSERVATION_REQUIRED",
    )
    for observation in receipt["observations"]:
        Observation(**observation).validate(receipt["mode"], len(docs), limits)
    if receipt["mode"] == "LIVE" and status == "COMPLETE":
        for index, name in enumerate(actual_llm):
            usage = (by_name[name]["telemetry"] or {}).get("usage")
            require(
                isinstance(usage, dict)
                and usage["prompt_tokens"] <= receipt["observations"][0]["prompt_tokens"][index]
                and usage["completion_tokens"] <= 1024,
                "TOKEN_LIMIT_OR_UNKNOWN_USAGE",
            )
    require(
        plan.reopen(Path(receipt["plan_directory"]))[0] == value
        and storage.hashes(directory, tuple(names)) == receipt["attempt_files"]
        and storage.hashes(directory, ("receipt.json",)) == receipt_file,
        "CHANGED_DURING_QUERY",
    )
    comparisons = []
    for index in range(len(docs)):
        results = [
            by_name.get(f"{method}-{index}.json", {}).get("result")
            for method in ("baseline", "llm")
        ]
        comparison = "NOT_COMPARABLE"
        if all(r is not None for r in results):
            states = [(r["decision"], r["label"]) for r in results if r is not None]
            comparison = "AGREE" if states[0] == states[1] else "DISAGREE"
        comparisons.append(comparison)
    return {"receipt": receipt, "comparison": comparisons, "rows": rows}
