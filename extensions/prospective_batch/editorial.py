"""Admission proof for a reviewed partial editorial snapshot; no extraction policy."""

import json
from pathlib import Path
from typing import Any

from governed_multi_query.editorial_ranges import VERSION, verify
from s39_p.storage import private

from aries.classification.contracts import digest, object_fields
from aries.contracts import ContractError, RawDocument
from aries.extraction.workflow import file_hash
from aries.preprocessing.contracts import fingerprint

SCHEMA = "p0-editorial-excerpt-admission-v1"


def validate_editorial_provenance(
    value: object, raw: RawDocument, metadata: dict[str, Any]
) -> None:
    """Recompose the excerpt from the exact acquired response and reviewed ranges."""
    proof = object_fields(
        value,
        {
            "schema",
            "source_document",
            "response",
            "rule",
            "result",
            "omissions",
            "partial",
        },
    )
    source = object_fields(
        proof["source_document"],
        {"document_id", "document_version", "source_id", "url"},
    )
    response = object_fields(proof["response"], {"path", "sha256", "version"})
    if (
        proof["schema"] != SCHEMA
        or proof["partial"] is not True
        or source
        != {
            "document_id": raw.document_id,
            "document_version": raw.document_version,
            "source_id": raw.source_id,
            "url": raw.original_url,
        }
    ):
        raise ContractError("EDITORIAL_PROVENANCE_INVALID")
    for name in ("path", "version"):
        if not isinstance(response[name], str) or not response[name].strip():
            raise ContractError("EDITORIAL_RESPONSE_REFERENCE_INVALID")
    digest(response["sha256"])
    if response["version"] != f"sha256:{response['sha256']}":
        raise ContractError("EDITORIAL_RESPONSE_REFERENCE_INVALID")
    path = private(Path(response["path"]))
    if (
        path.is_symlink()
        or not path.is_file()
        or path.stat().st_mode & 0o077
        or file_hash(path) != response["sha256"]
    ):
        raise ContractError("EDITORIAL_RESPONSE_CHANGED")
    payload = path.read_bytes()
    rule, result = proof["rule"], proof["result"]
    verify(payload, rule, result)
    omissions = proof["omissions"]
    expected_omissions = [dict(item) for item in rule["ranges"] if item["action"] == "EXCLUDE"]
    if (
        rule["version"] != VERSION
        or rule["page_url"] != raw.original_url
        or rule["response_sha256"] != response["sha256"]
        or raw.document_version != fingerprint(rule)
        or result["text"] != raw.original_text
        or result["output_sha256"] != raw.content_sha256
        or not isinstance(omissions, list)
        or omissions != expected_omissions
        or not omissions
    ):
        raise ContractError("EDITORIAL_PROVENANCE_INVALID")
    required_metadata = {
        "content_scope": "editorial_excerpt",
        "extraction_rule": VERSION,
        "response_sha256": response["sha256"],
        "rule_sha256": fingerprint(rule),
        "output_sha256": result["output_sha256"],
    }
    if any(metadata.get(key) != expected for key, expected in required_metadata.items()):
        raise ContractError("EDITORIAL_METADATA_MISMATCH")
    if (
        not isinstance(metadata.get("omissions"), str)
        or not metadata["omissions"].strip()
        or not isinstance(metadata.get("rights_limitation"), str)
        or not metadata["rights_limitation"].strip()
        or not isinstance(metadata.get("attribution"), dict)
        or not metadata["attribution"]
        or metadata.get("transformations") != result["transformations"]
    ):
        raise ContractError("EDITORIAL_LIMITATIONS_REQUIRED")
    # Reparse the canonical metadata to reject values relying on non-JSON types.
    if json.loads(raw.metadata_json or "{}") != metadata:
        raise ContractError("EDITORIAL_METADATA_MISMATCH")
