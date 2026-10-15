"""Fixtures autorais: codificam fontes suportadas, mas NÃO são documentos dessas fontes."""

import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from aries.contracts import RawDocument
from aries.functional_classification import admit, identities, open_workspace
from aries.historical_pool import ContentPermission, observed_fingerprint
from aries.persistence.sqlite import SQLiteDocumentRepository
from aries.reaudit.policy import resolve_rights

from .storage import new_directory

NOW = datetime(2026, 10, 15, tzinfo=timezone.utc)
CASES = (
    ("Antibiotic resistance was not detected in Escherichia coli in Brazil.", "en"),
    ("An authored example describes a sunny afternoon and a blue sky.", "en"),
    ("One Health", "en"),
    (None, "en"),
    ("Texte artificiel sans données scientifiques.", "fr"),
    (
        "An outbreak of Salmonella in France on 2026-01-02. Antimicrobial resistance was investigated.",
        "en",
    ),
)


def document(
    index: int, text: str | None = "Synthetic sentinel.", language: str = "en"
) -> RawDocument:
    return RawDocument.from_mapping(
        {
            "schema_version": "2",
            "document_id": f"s37p-authored-{index:03d}",
            "document_version": "authored-v1",
            "source_id": "ecdc_news" if index % 2 else "pubmed",
            "source_name": "S37-P authored fixture (NOT external content)",
            "external_id": f"s37p-authored-{index:03d}",
            "original_url": f"https://example.invalid/s37p/authored-{index:03d}",
            "title": None,
            "collected_at": NOW.isoformat(),
            "published_at_raw": None,
            "language": language,
            "original_text": text,
            "metadata_json": '{"content_scope":"authored_synthetic_fixture"}',
        }
    )


def rights(
    raw: RawDocument, allowed: bool | None = True
) -> tuple[dict[str, Any], ContentPermission]:
    """Override autoral explícito; não fabrica observação de licença PMC/ECDC."""
    assert raw.external_id is not None
    permission = ContentPermission(
        source_id=raw.source_id,
        external_id=raw.external_id,
        observed_sha256=observed_fingerprint(raw),
        internal_storage=allowed,
        internal_display=allowed,
        annotation_display=False,
        redistribution=False,
        license_id="AUTHOR_TEST_FIXTURE",
        terms_reference="urn:aries:s37p:authored-fixtures-v1",
        evidence="Authored synthetic text; internal engineering tests only; not collected externally.",
        checked_at=NOW,
        notes="Fixture authorization only; no scientific use.",
        attribution="ARIES synthetic engineering fixture",
    )
    return resolve_rights(
        raw,
        {"checked_at": NOW.isoformat(), "status": "AUTHOR_SYNTHETIC_FIXTURE"},
        override=permission,
    )


def create(root: Path) -> tuple[Path, Path]:
    root = new_directory(root)
    history = new_directory(root / "history")
    sentinel = document(999)
    with SQLiteDocumentRepository(history / "raw.sqlite3") as repo:
        repo.save(sentinel)
    (history / "raw.sqlite3").chmod(0o600)
    workspace = root / "workspace"
    open_workspace(workspace, create=True)
    for index, (text, language) in enumerate(CASES, 1):
        raw = document(index, text, language)
        assert admit(workspace, raw, *rights(raw), identities(sentinel)) == "created"
    assert not list((workspace / "runs").iterdir())
    assert not (workspace / "prepared.sqlite3").exists()
    return workspace, history


if __name__ == "__main__":
    create(Path(sys.argv[1]))
    print("Six authored fixtures admitted; no S31 run or prepared database created.")
