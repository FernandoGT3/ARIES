"""Admissão sintética exata; reutiliza RightsRecord, Raw/Prepared e NFC históricos."""

import platform
from copy import deepcopy
from dataclasses import asdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from s37_gcp.synthetic import CASES, documents

from aries.annotation.rights import RightsRecord
from aries.classification.contracts import PreparedReference, object_fields
from aries.contracts import ContractError, RawDocument
from aries.preprocessing import PreparedDocument, Preprocessor
from aries.preprocessing.contracts import fingerprint, raw_fingerprint

from .storage import create, read, save, unseal, write

ADMISSION = "s39-synthetic-admission-v1"
INSTANT = datetime(2026, 10, 9, tzinfo=timezone.utc)
# Allowlist de conteúdo/estrutura, derivada das quatro fixtures autorais. Somente
# runtime_version usa o Python do host. O snapshot do plano NUNCA usa esta projeção.
FIXTURE_DIGESTS = frozenset(
    {
        "0290f3d347cfdf4ab07a23a49a636d9bd1dbdf2f3c671ddc868bcc8ef08446e3",
        "4e8ef6c62754a307964f319cf8db885374022294ba1e612e0bdf40793e3dbff5",
        "a35f3a6d99ed644b56073103364b866eea3b2eb3c5ced407ec8053c8b145d247",
        "0b2cbce35dcb95eb54ba5976875d0639de4cbe2cbd152eaa6ac0897d548688c3",
    }
)


def fixtures() -> tuple[tuple[RawDocument, PreparedDocument], ...]:
    """Mesmos raws autorais S37; igualdade integral conferida, nunca por similaridade."""
    raws = tuple(
        RawDocument(
            document_id=f"s37-synthetic-{i}",
            document_version="1",
            source_id="s37-synthetic-v1",
            source_name="SYNTHETIC ENGINEERING ONLY",
            original_url=f"https://example.invalid/s37/{i}",
            collected_at=INSTANT,
            original_text=text,
            title="Synthetic technical probe",
            language="en",
        )
        for i, text in enumerate(CASES, 1)
    )
    pairs = tuple(zip(raws, documents(), strict=True))
    if any(not prepared.matches_source(raw) for raw, prepared in pairs):
        raise ContractError("HISTORICAL_SYNTHETIC_LINEAGE_MISMATCH")
    # Um quarto caso autoral para baseline irrelevante; jamais admitido pelo adapter GCP.
    extra = RawDocument(
        document_id="s39-authored-4",
        document_version="1",
        source_id="s39-synthetic-v1",
        source_name="SYNTHETIC ENGINEERING ONLY",
        original_url="https://example.invalid/s39/4",
        collected_at=INSTANT,
        original_text="An authored story about a blue sky.",
        title="Synthetic engineering fixture",
        language="en",
    )
    return (*pairs, (extra, Preprocessor().prepare(extra, created_at=INSTANT)))


def raw_mapping(raw: RawDocument) -> dict[str, Any]:
    return {**asdict(raw), "collected_at": raw.collected_at.isoformat()}


def authorize(raw: RawDocument, prepared: PreparedDocument) -> list[dict[str, Any]]:
    now = datetime.now(timezone.utc)
    return [
        RightsRecord(
            artifact_sha256=digest,
            may_display_internal=True,
            may_store_internal=True,
            may_redistribute=False,
            license_id="AUTHOR_SYNTHETIC_FIXTURE",
            terms_reference="urn:aries:s39p:synthetic-engineering-only-v1",
            rights_evidence="Project-authored synthetic fixtures; internal engineering only.",
            rights_checked_at=now,
            rights_notes="No live inference, scientific or human study use.",
        ).to_mapping()
        for digest in (raw_fingerprint(raw), fingerprint(prepared.to_mapping()))
    ]


def admit(directory: Path, *, include_extra: bool = False) -> None:
    pairs = fixtures() if include_extra else fixtures()[:3]
    directory = create(directory)
    rows = [{"raw": raw_mapping(r), "prepared": p.to_mapping()} for r, p in pairs]
    save(directory / "inputs.json", {"schema": ADMISSION, "items": rows})
    # Arquivo independente, consultado novamente em cada execução/consulta; revogável.
    write(directory, "rights.json", {"items": [authorize(r, p) for r, p in pairs]})
    open_inputs(directory)


def open_inputs(directory: Path) -> tuple[list[dict[str, Any]], list[PreparedDocument]]:
    value = object_fields(unseal(directory / "inputs.json"), {"schema", "items"})
    rights = object_fields(read(directory / "rights.json"), {"items"})["items"]
    rows = value["items"]
    if value["schema"] != ADMISSION or not isinstance(rows, list) or not 1 <= len(rows) <= 4:
        raise ContractError("INVALID_ADMISSION")
    if not isinstance(rights, list) or len(rights) != len(rows):
        raise ContractError("RIGHTS_MISSING")
    prepared_items = []
    seen = set()
    for row, grants in zip(rows, rights, strict=True):
        object_fields(row, {"raw", "prepared"})
        raw = RawDocument.from_mapping(row["raw"])
        prepared = PreparedDocument.from_mapping(row["prepared"])
        reference = PreparedReference.of(prepared)
        if not prepared.matches_source(raw) or reference.prepared_id in seen:
            raise ContractError("INPUT_LINEAGE_OR_DUPLICATE")
        projected = deepcopy(row)
        projected["prepared"]["runtime_version"] = "HOST_PYTHON_VERSION"
        if (
            fingerprint(projected) not in FIXTURE_DIGESTS
            or prepared.runtime_version
            != f"{platform.python_implementation()} {platform.python_version()}"
        ):
            raise ContractError("INPUT_NOT_AUTHORIZED")
        seen.add(reference.prepared_id)
        if not isinstance(grants, list) or len(grants) != 2:
            raise ContractError("RIGHTS_MISSING")
        for grant, digest in zip(
            grants, (raw_fingerprint(raw), reference.snapshot_sha256), strict=True
        ):
            record = RightsRecord.from_mapping(grant)
            if record.artifact_sha256 != digest or not record.internal_allowed:
                raise ContractError("RIGHTS_MISSING_REVOKED_OR_MISMATCH")
        prepared_items.append(prepared)
    return rows, prepared_items
