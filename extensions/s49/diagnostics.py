"""Private append-only evidence, never exception messages, credentials or payloads."""

from datetime import date, datetime, timezone
from pathlib import Path
from typing import Any

from s39_p import storage

from aries.classification.contracts import instant_from_json
from aries.contracts import ContractError
from aries.preprocessing.contracts import fingerprint

from .generative_tokens import COUNTER_SCHEMA, validate_counter_identity

SCHEMA = "s49-executor-diagnostics-v1"
CODES = frozenset(
    "CONNECT_TIMEOUT READ_TIMEOUT TRANSPORT_FAILED HTTP_UNAUTHORIZED HTTP_FORBIDDEN "
    "HTTP_RATE_LIMIT HTTP_SERVER_ERROR HTTP_UNAVAILABLE HTTP_REJECTED INVALID_CONTENT_TYPE "
    "INVALID_JSON RESPONSE_TOO_LARGE EMPTY_RESPONSE PRIVATE_KEY_REQUIRED INVALID_OPERATION "
    "REQUEST_TOO_LARGE MODEL_IDENTITY_MISMATCH INVALID_RESPONSE_ENVELOPE INCOMPLETE_COMPLETION "
    "EMPTY_COMPLETION INVALID_USAGE OUTPUT_TOKEN_LIMIT_EXCEEDED WORKER_FAILED ATTEMPT_DEADLINE "
    "INVALID_WORKER_RESULT WORKER_CANCELLATION_UNCONFIRMED CANCELLED SESSION_DEADLINE "
    "COMMAND_FAILED COMMAND_TIMEOUT COMMAND_DEADLINE CLOUD_COMMAND_FAILED "
    "CLOUD_COMMAND_UNAVAILABLE_OR_TIMEOUT CLOUD_OUTPUT_TOO_LARGE CLOUD_RESPONSE_INVALID "
    "TUNNEL_LOST INSTANCE_NOT_RUNNING FIREWALL_CHANGED "
    "GUEST_SAFETY_MISMATCH GUEST_IDENTITY_MISMATCH GUEST_ARTIFACT_CHANGED WATCHDOG_NOT_ARMED "
    "S49_USAGE_REQUIRED S49_TOKEN_LIMIT INSUFFICIENT_TIME_FOR_ATTEMPT "
    "INVALID_LITERAL_EVIDENCE INVALID_EVIDENCE_SCHEMA EVIDENCE_NOT_FOUND EVIDENCE_AMBIGUOUS "
    "INVALID_EXTRACTION_QUALIFIER RESPONSE_IDENTITY_MISMATCH INVALID_CONTEXT_REFERENCE "
    "INVALID_JSON_RESPONSE INVALID_RESPONSE_SIZE INVALID_MENTION_INDEX QUALIFIER_OMITTED "
    "EXTRACTION_BUDGET RESPONSE_SCHEMA_MISMATCH INVALID_DIAGNOSTIC_STAGE "
    "INVALID_TOKEN_PREFLIGHT_EVIDENCE".split()
)
STAGES = frozenset(
    "token_preflight attempt_started worker_started transport_init connect connection_established request_sent "
    "response_headers response_body completion_parse worker_result ipc_send worker_exit "
    "supervisor_gate attempt_error executor_error parser_error persistence_error graph_error graph_persisted".split()
)
TYPES = frozenset(
    "ContractError InferenceError TimeoutError OSError ConnectionError ConnectionResetError "
    "BrokenPipeError EOFError ValueError TypeError KeyError RuntimeError FileExistsError "
    "PermissionError KeyboardInterrupt SystemExit".split()
)


def failure(error: BaseException) -> dict[str, str]:
    """Allowlisted codes only: even a plausible uppercase message can be a secret."""
    candidate = getattr(error, "code", None)
    if candidate is None and isinstance(error, ContractError):
        candidate = str(error)
        # Exact static validator messages only. Never persist arbitrary exception text.
        candidate = {
            "extraction: qualificador inválido": "INVALID_EXTRACTION_QUALIFIER",
            "classification: campos ausentes/desconhecidos": "RESPONSE_SCHEMA_MISMATCH",
        }.get(candidate, candidate)
        if candidate == "INVALID_LITERAL_EVIDENCE":
            cause_code = getattr(error.__cause__, "code", None)
            if isinstance(cause_code, str) and cause_code in {
                "INVALID_EVIDENCE_SCHEMA",
                "EVIDENCE_NOT_FOUND",
                "EVIDENCE_AMBIGUOUS",
            }:
                candidate = cause_code
    return {
        "code": candidate
        if isinstance(candidate, str) and candidate in CODES
        else "UNCLASSIFIED_ERROR",
        "exception_type": type(error).__name__ if type(error).__name__ in TYPES else "OtherError",
    }


TOKEN_FIELDS = {
    "schema",
    "payload_sha256",
    "prompt_tokens",
    "output_reserve_tokens",
    "context_tokens",
    "session_tokens_before",
    "counter",
    "counter_evidence",
    "status",
}
COUNTER_FIELDS = {
    "schema",
    "payload_sha256",
    "rendered_prompt_sha256",
    "template_date_utc",
    "prompt_tokens",
    "tokenization_only",
    "raw_streams_persisted",
    "reasoning_persisted",
}


def token_evidence(value: object) -> dict[str, Any]:
    """Validate a bounded, text-free token proof before persistence and on reopen."""
    code = "INVALID_TOKEN_PREFLIGHT_EVIDENCE"
    if not isinstance(value, dict) or set(value) != TOKEN_FIELDS:
        raise ContractError(code)
    counter = value["counter_evidence"]
    if not isinstance(counter, dict) or set(counter) != COUNTER_FIELDS:
        raise ContractError(code)
    validate_counter_identity(value["counter"])
    for digest in (value["payload_sha256"], counter["rendered_prompt_sha256"]):
        if (
            not isinstance(digest, str)
            or len(digest) != 64
            or any(c not in "0123456789abcdef" for c in digest)
        ):
            raise ContractError(code)
    try:
        day = counter["template_date_utc"]
        if not isinstance(day, str) or date.fromisoformat(day).isoformat() != day:
            raise ValueError
    except ValueError:
        raise ContractError(code) from None
    numeric = ("prompt_tokens", "output_reserve_tokens", "context_tokens", "session_tokens_before")
    if (
        any(type(value[k]) is not int for k in numeric)
        or value["schema"] != "s49-exact-token-preflight-v1"
        or value["status"] != "PASS"
        or value["output_reserve_tokens"] != 1024
        or value["context_tokens"] != 32768
        or not 0 < value["prompt_tokens"] <= 32768 - 1024
        or not 0 <= value["session_tokens_before"] <= 60000
        or value["prompt_tokens"] + 1024 + value["session_tokens_before"] > 60000
        or counter["schema"] != COUNTER_SCHEMA
        or counter["payload_sha256"] != value["payload_sha256"]
        or type(counter["prompt_tokens"]) is not int
        or counter["prompt_tokens"] != value["prompt_tokens"]
        or counter["tokenization_only"] is not True
        or counter["raw_streams_persisted"] is not False
        or counter["reasoning_persisted"] is not False
    ):
        raise ContractError(code)
    # All retained strings are static identities, validated hashes or an ISO date.
    return {**value, "counter": dict(value["counter"]), "counter_evidence": dict(counter)}


class Journal:
    def __init__(self, directory: Path, plan_sha256: str) -> None:
        self.plan_sha256 = plan_sha256
        self.directory = directory
        storage.create(directory)
        self.names: list[str] = []
        self.attempt = 0
        self.agent = "session"

    def emit(self, event: dict[str, Any]) -> None:
        if len(self.names) >= 256:
            raise ContractError("DIAGNOSTIC_LIMIT")
        stage = event.get("stage")
        if stage not in STAGES:
            raise ContractError("INVALID_DIAGNOSTIC_STAGE")
        value: dict[str, Any] = {
            "schema": SCHEMA,
            "plan_sha256": self.plan_sha256,
            "at": datetime.now(timezone.utc).isoformat(),
            "attempt": self.attempt,
            "agent": self.agent,
            "stage": stage,
        }
        if stage == "token_preflight":
            value["evidence"] = token_evidence(event.get("evidence"))
            value["evidence_sha256"] = fingerprint(value["evidence"])
        for name in ("pid", "exitcode", "http_status"):
            item = event.get(name)
            if type(item) is int:
                value[name] = item
        for name in ("response_received", "request_sent", "cancelled_by_parent"):
            if type(event.get(name)) is bool:
                value[name] = event[name]
        if "code" in event:
            value["code"] = event["code"] if event["code"] in CODES else "UNCLASSIFIED_ERROR"
        if "exception_type" in event:
            value["exception_type"] = (
                event["exception_type"] if event["exception_type"] in TYPES else "OtherError"
            )
        if event.get("artifact") in {
            "plan.json",
            "index.json",
            "result.json",
            "receipt.json",
            "graph-reference.json",
        }:
            value["artifact"] = event["artifact"]
        usage = event.get("usage")
        if (
            isinstance(usage, dict)
            and all(
                type(usage.get(k)) is int and 0 <= usage[k] <= 1000000
                for k in ("prompt_tokens", "completion_tokens", "total_tokens")
            )
            and usage["total_tokens"] == usage["prompt_tokens"] + usage["completion_tokens"]
        ):
            value["usage"] = {
                k: usage[k] for k in ("prompt_tokens", "completion_tokens", "total_tokens")
            }
        name = f"{len(self.names):06d}.json"
        storage.save(self.directory / name, value)
        self.names.append(name)

    def save_artifact(self, path: Path, value: dict[str, Any]) -> None:
        """Delegate to existing exclusive storage, retaining only a fixed artifact role."""
        try:
            storage.save(path, value)
        except BaseException as error:
            self.emit({"stage": "persistence_error", "artifact": path.name, **failure(error)})
            raise

    def close(self) -> None:
        storage.save(
            self.directory / "receipt.json",
            {"schema": SCHEMA, "files": storage.hashes(self.directory, tuple(self.names))},
        )


def verify(directory: Path, expected_plan_sha256: str | None = None) -> dict[str, Any]:
    receipt = storage.unseal(directory / "receipt.json")
    names = tuple(sorted(p.name for p in directory.glob("[0-9]*.json")))
    if receipt != {"schema": SCHEMA, "files": storage.hashes(directory, names)}:
        raise ContractError("DIAGNOSTIC_HASH_MISMATCH")
    for name in names:
        event = storage.unseal(directory / name)
        instant_from_json(event["at"])
        if (
            event.get("schema") != SCHEMA
            or event.get("stage") not in STAGES
            or event.get("agent")
            not in {"session", "classification", "extraction", "summarization"}
            or type(event.get("attempt")) is not int
            or not 0 <= event["attempt"] <= 3
            or (
                expected_plan_sha256 is not None
                and event.get("plan_sha256") != expected_plan_sha256
            )
            or set(event)
            - {
                "schema",
                "at",
                "attempt",
                "agent",
                "stage",
                "plan_sha256",
                "pid",
                "exitcode",
                "http_status",
                "response_received",
                "request_sent",
                "cancelled_by_parent",
                "code",
                "exception_type",
                "usage",
                "artifact",
                "evidence",
                "evidence_sha256",
            }
        ):
            raise ContractError("INVALID_DIAGNOSTIC_EVENT")
        if event["stage"] == "token_preflight":
            evidence = token_evidence(event.get("evidence"))
            if event.get("evidence_sha256") != fingerprint(evidence):
                raise ContractError("INVALID_TOKEN_PREFLIGHT_EVIDENCE")
        elif "evidence" in event or "evidence_sha256" in event:
            raise ContractError("INVALID_DIAGNOSTIC_EVENT")
    return {"schema": SCHEMA, "events": len(names), "integrity": "VERIFIED"}
