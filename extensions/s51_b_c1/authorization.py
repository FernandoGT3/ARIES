"""Autorização operacional independente para S51-B C1."""

from datetime import datetime
from typing import Any

from aries.classification.contracts import instant_from_json, object_fields
from aries.contracts import ContractError
from aries.preprocessing import PreparedDocument
from aries.preprocessing.contracts import fingerprint

AUTHORIZATION_SCHEMA = "s51-protocol-a-c1-authorization-v1"
EXECUTION_AUTHORIZATION_SCHEMA = "s51-protocol-a-c1-execution-authorization-v1"
PURPOSE = "S51_PROTOCOL_A_EXPLORATORY_LOCAL_PRIVATE"
OPERATIONS = ["PROCESS_LOCAL_LLM", "STORE_PRIVATE_RESULTS"]
EXECUTION_ENVIRONMENT = "LOCAL_PRIVATE_ACADEMIC"
FORBIDDEN_OPERATIONS = {
    "PROCESS_LOCAL_DETERMINISTIC",
    "EMBED_LOCAL",
    "INDEX_LOCAL",
    "RAG",
    "TRANSMIT_EXTERNAL",
    "GCP",
    "LIVE",
    "PUBLISH_OR_REDISTRIBUTE",
}


def _selected(corpus: dict[str, Any]) -> list[dict[str, Any]]:
    rows = {row["candidate"]["example_id"]: row for row in corpus["request"]["candidates"]}
    try:
        selected = [rows[example_id] for example_id in corpus["report"]["selected"]]
    except KeyError as error:
        raise ContractError("S51_SELECTED_IDENTITY_MISSING") from error
    if len(selected) != 23 or len({row["candidate"]["example_id"] for row in selected}) != 23:
        raise ContractError("S51_SELECTED_SET_INVALID")
    return selected


def document_scope(corpus: dict[str, Any]) -> list[dict[str, Any]]:
    result = []
    for row in _selected(corpus):
        document = PreparedDocument.from_mapping(row["prepared"])
        result.append(
            {
                "candidate_id": row["candidate"]["example_id"],
                "document_id": document.source_document_id,
                "document_version": document.source_document_version,
                "prepared_sha256": document.output_sha256,
                "content_sha256": document.content_sha256,
                "fields": row["fields"],
                "valid_until": row["valid_until"],
            }
        )
    return result


def validate_c1_authorization(
    corpus: dict[str, Any], authorization: dict[str, Any], now: datetime
) -> None:
    object_fields(
        authorization,
        {
            "schema",
            "kind",
            "approved_by",
            "reference",
            "received_at",
            "expires_at",
            "revoked",
            "purpose",
            "corpus_sha256",
            "request_sha256",
            "report_sha256",
            "operations",
            "allow_process_local_deterministic",
            "allow_store_private_results",
            "allow_process_local_llm",
            "external_destinations",
            "document_scope",
            "provenance",
            "model_identity",
            "runtime_identity",
            "max_calls_per_session",
            "max_tokens_per_session",
            "max_total_tokens",
            "max_attempts_aggregated",
        },
    )
    if any(
        not isinstance(authorization[key], str) or not authorization[key].strip()
        for key in (
            "approved_by",
            "reference",
            "provenance",
            "model_identity",
            "runtime_identity",
        )
    ):
        raise ContractError("S51_C1_AUTHORIZATION_IDENTITY_INVALID")

    if any(
        not isinstance(authorization[key], int) or authorization[key] <= 0
        for key in (
            "max_calls_per_session",
            "max_tokens_per_session",
            "max_total_tokens",
            "max_attempts_aggregated",
        )
    ):
        raise ContractError("S51_C1_AUTHORIZATION_LIMITS_INVALID")
    if (
        authorization["max_calls_per_session"] > 3
        or authorization["max_attempts_aggregated"] > 69
        or authorization["max_tokens_per_session"] > authorization["max_total_tokens"]
    ):
        raise ContractError("S51_C1_AUTHORIZATION_LIMITS_INVALID")

    issued = instant_from_json(authorization["received_at"])
    expires = instant_from_json(authorization["expires_at"])

    if (
        authorization["schema"] != AUTHORIZATION_SCHEMA
        or authorization["kind"] != "HUMAN_DECISION"
        or authorization["purpose"] != PURPOSE
        or authorization["revoked"] is not False
        or authorization["operations"] != OPERATIONS
        or set(authorization["operations"]) & FORBIDDEN_OPERATIONS
        or authorization["allow_process_local_deterministic"] is not False
        or authorization["allow_store_private_results"] is not True
        or authorization["allow_process_local_llm"] is not True
        or authorization["external_destinations"] != []
        or issued > now
        or expires <= now
        or expires <= issued
        or authorization["corpus_sha256"] != fingerprint(corpus)
        or authorization["request_sha256"] != fingerprint(corpus["request"])
        or authorization["report_sha256"] != fingerprint(corpus["report"])
        or authorization["document_scope"] != document_scope(corpus)
    ):
        raise ContractError("S51_C1_PROCESSING_NOT_AUTHORIZED")

    for row in _selected(corpus):
        candidate = row["candidate"]
        document = PreparedDocument.from_mapping(row["prepared"])
        if (
            row["revoked"] is not False
            or instant_from_json(row["valid_until"]) <= now
            or candidate.get("rights") is None
            or candidate["rights"].get("may_store_internal") is not True
            or candidate["rights"].get("may_display_internal") is not True
            or not {
                field for field in ("normalized_title", "prepared_text") if getattr(document, field)
            }
            <= set(row["fields"])
        ):
            raise ContractError("S51_C1_DOCUMENT_PROCESSING_RIGHTS_INVALID")


def validate_c1_execution_authorization(
    corpus: dict[str, Any],
    authorization: dict[str, Any],
    execution_authorization: dict[str, Any],
    now: datetime,
) -> None:
    """Validate the separate human decision that admits one C1 execution.

    The processing authorization defines the prospective C1 scope.  This
    second, independently referenced decision admits execution of exactly that
    scope and cannot be replaced by a caller-produced runtime evidence object.
    """
    validate_c1_authorization(corpus, authorization, now)
    object_fields(
        execution_authorization,
        {
            "schema",
            "kind",
            "approved_by",
            "reference",
            "received_at",
            "expires_at",
            "revoked",
            "provenance",
            "authorization_sha256",
            "corpus_sha256",
            "request_sha256",
            "report_sha256",
            "document_scope",
            "operations",
            "allow_process_local_llm",
            "allow_store_private_results",
            "environment",
            "external_destinations",
            "runtime_port",
            "runtime_identity",
            "runtime_arguments_sha256",
            "model_identity",
            "max_calls_per_session",
            "max_tokens_per_session",
            "max_total_tokens",
            "max_attempts_aggregated",
        },
    )
    if any(
        not isinstance(execution_authorization[key], str)
        or not execution_authorization[key].strip()
        for key in ("approved_by", "reference", "provenance")
    ):
        raise ContractError("S51_C1_EXECUTION_AUTHORIZATION_IDENTITY_INVALID")
    if any(
        not isinstance(execution_authorization[key], str)
        or len(execution_authorization[key]) != 64
        or any(character not in "0123456789abcdef" for character in execution_authorization[key])
        for key in ("runtime_identity", "runtime_arguments_sha256", "model_identity")
    ):
        raise ContractError("S51_C1_EXECUTION_RUNTIME_IDENTITY_INVALID")
    if (
        type(execution_authorization["runtime_port"]) is not int
        or not 1 <= execution_authorization["runtime_port"] <= 65535
    ):
        raise ContractError("S51_C1_EXECUTION_RUNTIME_PORT_INVALID")

    received = instant_from_json(execution_authorization["received_at"])
    expires = instant_from_json(execution_authorization["expires_at"])
    limit_fields = (
        "max_calls_per_session",
        "max_tokens_per_session",
        "max_total_tokens",
        "max_attempts_aggregated",
    )
    if (
        execution_authorization["schema"] != EXECUTION_AUTHORIZATION_SCHEMA
        or execution_authorization["kind"] != "HUMAN_DECISION"
        or execution_authorization["reference"] == authorization["reference"]
        or execution_authorization["revoked"] is not False
        or received > now
        or expires <= now
        or expires <= received
        or execution_authorization["authorization_sha256"] != fingerprint(authorization)
        or execution_authorization["corpus_sha256"] != fingerprint(corpus)
        or execution_authorization["request_sha256"] != fingerprint(corpus["request"])
        or execution_authorization["report_sha256"] != fingerprint(corpus["report"])
        or execution_authorization["document_scope"] != document_scope(corpus)
        or execution_authorization["operations"] != OPERATIONS
        or execution_authorization["allow_process_local_llm"] is not True
        or execution_authorization["allow_store_private_results"] is not True
        or execution_authorization["environment"] != EXECUTION_ENVIRONMENT
        or execution_authorization["external_destinations"] != []
        or execution_authorization["runtime_identity"] != authorization["runtime_identity"]
        or execution_authorization["model_identity"] != authorization["model_identity"]
        or any(execution_authorization[field] != authorization[field] for field in limit_fields)
    ):
        raise ContractError("S51_C1_EXECUTION_NOT_AUTHORIZED")
