"""Two-phase admission and independently pinned, private operator decisions."""

import json
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime, timezone
from functools import wraps
from pathlib import Path
from typing import Any

from functional_batch.admission import CATEGORIES
from s39_p.storage import unseal
from s48.governance import PURPOSE as S48_PURPOSE

from aries.annotation.rights import RightsRecord
from aries.classification.contracts import digest, instant_from_json, object_fields
from aries.contracts import ContractError, RawDocument
from aries.preprocessing.contracts import fingerprint, raw_fingerprint

from .editorial import validate_editorial_provenance

PURPOSE = "P0_TECHNICAL_PILOT_LOCAL"
OPERATIONS = {
    "ACQUIRE",
    "USE_SNAPSHOT",
    "PREPARE",
    "EMBED",
    "PROCESS_SIMULATED",
    "DISPLAY",
    "TRANSMIT",
}
ORIGINS = {"NEW_AUTHOR_FIXTURE", "REAL_DOCUMENT"}


def boundary[**P, T](function: Callable[P, T]) -> Callable[P, T]:
    @wraps(function)
    def call(*args: P.args, **kwargs: P.kwargs) -> T:
        try:
            return function(*args, **kwargs)
        except ContractError:
            raise
        except (OSError, KeyError, TypeError, ValueError, AttributeError) as error:
            raise ContractError("PROSPECTIVE_INPUT_OR_STORAGE_INVALID") from error

    return call


def text(value: Any) -> None:
    if not isinstance(value, str) or not value.strip():
        raise ContractError("NONEMPTY_REFERENCE_REQUIRED")


def validate_candidate(value: dict[str, Any], *, revoked: bool = False) -> RawDocument:
    """No prepared hash is required here; source admission contains only raw/rights."""
    try:
        fields = {
            "grant",
            "origin",
            "category",
            "duplicate_group",
            "decision",
            "reason",
            "content_scope",
            "event_date",
            "policy_reference",
            "purpose",
            "permissions",
            "allowed_fields",
            "display_fields",
            "rag_policy",
            "settings",
        }
        if isinstance(value, dict) and value.get("content_scope") == "editorial_excerpt":
            fields.add("editorial_provenance")
        object_fields(value, fields)
        grant = object_fields(value["grant"], {"admission", "purpose", "authorization"})
        admission = object_fields(
            grant["admission"], {"raw", "rights", "authorization", "purpose", "valid_until"}
        )
        raw = RawDocument.from_mapping(admission["raw"])
        rights = RightsRecord.from_mapping(admission["rights"])
        text(grant["authorization"])
        text(admission["authorization"])
        if (
            grant["purpose"] != S48_PURPOSE
            or admission["purpose"] != "S47_OFFLINE_LOCAL"
            or rights.artifact_sha256 != raw_fingerprint(raw)
            or rights.may_store_internal is not True
            or revoked
            or instant_from_json(admission["valid_until"]) <= datetime.now(timezone.utc)
        ):
            raise ContractError("RAW_RIGHTS_OR_SCOPE_INVALID")
        if value["origin"] not in ORIGINS or value["category"] not in CATEGORIES:
            raise ContractError("CANDIDATE_ORIGIN_OR_CATEGORY")
        if value["purpose"] != PURPOSE or value["decision"] not in {"INCLUDE", "EXCLUDE"}:
            raise ContractError("CANDIDATE_PURPOSE_OR_DECISION")
        for name in ("duplicate_group", "reason", "policy_reference"):
            text(value[name])
        scope = value["content_scope"]
        if scope not in {
            "abstract",
            "feed_summary",
            "full_text",
            "title_only",
            "metadata_only",
            "editorial_excerpt",
        }:
            raise ContractError("CONTENT_SCOPE_REQUIRED")
        metadata = json.loads(raw.metadata_json) if raw.metadata_json else {}
        if metadata.get("content_scope", scope) != scope:
            raise ContractError("SOURCE_CONTENT_SCOPE_MISMATCH")
        if (scope in {"title_only", "metadata_only"} and raw.original_text) or (
            scope == "metadata_only" and raw.title
        ):
            raise ContractError("CONTENT_SCOPE_MISMATCH")
        # Publication strings retain their original precision; collection is never event time.
        event = value["event_date"]
        if event is not None:
            object_fields(event, {"value", "quote"})
            text(event["value"])
            text(event["quote"])
            if event["value"] not in event["quote"] or event["quote"] not in (
                raw.original_text or ""
            ):
                raise ContractError("EVENT_DATE_EVIDENCE_REQUIRED")
        permissions = object_fields(value["permissions"], OPERATIONS)
        if any(v is not None and type(v) is not bool for v in permissions.values()):
            raise ContractError("PERMISSION_MUST_BE_BOOLEAN_OR_UNKNOWN")
        for key in ("allowed_fields", "display_fields"):
            fields = value[key]
            if not isinstance(fields, list) or any(not isinstance(f, str) for f in fields):
                raise ContractError("INVALID_FIELD_POLICY")
            if len(fields) != len(set(fields)) or not set(fields) <= {
                "normalized_title",
                "prepared_text",
            }:
                raise ContractError("INVALID_FIELD_POLICY")
        required = {
            k
            for k, v in (("normalized_title", raw.title), ("prepared_text", raw.original_text))
            if v
        }
        if not required <= set(value["allowed_fields"]) or not set(value["display_fields"]) <= set(
            value["allowed_fields"]
        ):
            raise ContractError("INPUT_FIELD_NOT_AUTHORIZED")
        if value["display_fields"] and (
            permissions["DISPLAY"] is not True or rights.may_display_internal is not True
        ):
            raise ContractError("DISPLAY_NOT_AUTHORIZED")
        if scope == "editorial_excerpt":
            if permissions["USE_SNAPSHOT"] is not True or permissions["PREPARE"] is not True:
                raise ContractError("EDITORIAL_PREPARATION_PERMISSION_REQUIRED")
            validate_editorial_provenance(value["editorial_provenance"], raw, metadata)
        if value["rag_policy"] not in {"QUERY_ONLY", "CONTEXT_AUTHORIZED"}:
            raise ContractError("RAG_POLICY_INVALID")
        from s48.graph import validate_config

        validate_config(value["settings"])
        if value["settings"]["mode"] != "SIMULATED":
            raise ContractError("LIVE_NOT_SUPPORTED")
        return raw
    except ContractError:
        raise
    except (KeyError, TypeError, ValueError, AttributeError) as error:
        raise ContractError("INVALID_PROSPECTIVE_CANDIDATE") from error


def require(candidate: dict[str, Any], *operations: str) -> None:
    validate_candidate(candidate)
    if any(candidate["permissions"][op] is not True for op in operations):
        raise ContractError("OPERATION_PERMISSION_REQUIRED")


@dataclass(frozen=True)
class Approval:
    """A path plus an independently reviewed digest, not an approval field in a plan.

    Human authenticity is an operator responsibility, as in existing local contracts.
    No receipt is generated here; TEST_ONLY can never authorize REAL_DOCUMENT.
    """

    path: Path
    sha256: str

    @boundary
    def check(
        self, target: dict[str, Any], action: str, origins: set[str], *, active: bool = True
    ) -> dict[str, Any]:
        digest(self.sha256)
        value = unseal(self.path)
        object_fields(
            value,
            {
                "schema",
                "target_sha256",
                "action",
                "purpose",
                "origins",
                "kind",
                "reviewer",
                "decision_reference",
                "approved_at",
                "valid_until",
                "revoked",
            },
        )
        now = datetime.now(timezone.utc)
        if (
            fingerprint(value) != self.sha256
            or value["schema"] != "p0-local-approval-v1"
            or value["target_sha256"] != fingerprint(target)
            or value["action"] != action
            or action not in {"PREPARE", "INDEX", "EXECUTE_SIMULATED"}
            or value["purpose"] != PURPOSE
            or value["revoked"] is not False
            or instant_from_json(value["approved_at"]) > now
            or instant_from_json(value["valid_until"]) <= instant_from_json(value["approved_at"])
            or (active and instant_from_json(value["valid_until"]) <= now)
            or not isinstance(value["origins"], list)
            or set(value["origins"]) != origins
            or not origins <= ORIGINS
        ):
            raise ContractError("APPROVAL_BINDING_INVALID")
        text(value["reviewer"])
        text(value["decision_reference"])
        if value["kind"] not in {"TEST_ONLY", "HUMAN_DECISION"}:
            raise ContractError("APPROVAL_KIND_INVALID")
        if value["kind"] == "TEST_ONLY" and not origins <= {"NEW_AUTHOR_FIXTURE"}:
            raise ContractError("TEST_ONLY_CANNOT_AUTHORIZE_REAL_DOCUMENT")
        return value
