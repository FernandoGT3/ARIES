"""Prospective S48 grant on exact S47 admission; no historical rights rewritten."""

from typing import Any

from s47.workflow import reference, validate_admission

from aries.contracts import ContractError, RawDocument
from aries.preprocessing import PreparedDocument, Preprocessor
from aries.preprocessing.contracts import fingerprint

PURPOSE = "S48_LOCAL_EMBEDDING_RETRIEVAL_CONTEXT_DISPLAY"


def grant(admission: dict[str, Any], authorization: str) -> dict[str, Any]:
    value = {"admission": admission, "purpose": PURPOSE, "authorization": authorization}
    validate(value)
    return value


def validate(value: dict[str, Any], *, active: bool = True, revoked: bool = False) -> RawDocument:
    if (
        set(value) != {"admission", "purpose", "authorization"}
        or value["purpose"] != PURPOSE
        or not isinstance(value["authorization"], str)
        or not value["authorization"].strip()
    ):
        raise ContractError("S48_GRANT_REQUIRED")
    return validate_admission(value["admission"], require_active=active, revoked=revoked)


def snapshot(value: dict[str, Any]) -> dict[str, Any]:
    raw = validate(value)
    prepared = Preprocessor().prepare(raw)
    return {"grant": value, "prepared": prepared.to_mapping()}


def verify_snapshot(
    value: dict[str, Any], *, active: bool = True, revoked: bool = False
) -> PreparedDocument:
    if set(value) != {"grant", "prepared"}:
        raise ContractError("SNAPSHOT_FIELDS")
    raw = validate(value["grant"], active=active, revoked=revoked)
    doc = PreparedDocument.from_mapping(value["prepared"])
    if not doc.matches_source(raw):
        raise ContractError("PREPARED_LINEAGE_MISMATCH")
    return doc


def source_reference(value: dict[str, Any]) -> dict[str, Any]:
    ref = reference(value["grant"]["admission"], require_active=False)
    return {
        "document_id": ref["document_id"],
        "source": ref["source"],
        "rights_reference": fingerprint(value["grant"]),
    }
