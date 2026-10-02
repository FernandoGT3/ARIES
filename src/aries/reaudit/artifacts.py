"""Artefatos privados S17, versionados por criação exclusiva e verificáveis offline."""

from collections.abc import Callable
from dataclasses import asdict, replace
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from uuid import uuid4

from aries.annotation.workflow import write_artifact
from aries.contracts import ExecutionRecord, ExecutionStatus, RawDocument
from aries.historical_cli import software_snapshot
from aries.historical_pool import ContentPermission, govern, observed_fingerprint
from aries.persistence.prepared_sqlite import SQLitePreparedDocumentRepository
from aries.persistence.sqlite import SQLiteDocumentRepository
from aries.preprocessing import Preprocessor
from aries.preprocessing.contracts import fingerprint


def instant() -> str:
    return datetime.now(timezone.utc).isoformat()


class AuditStore:
    def __init__(
        self,
        directory: Path,
        *,
        rights_resolver: Callable[
            [RawDocument, dict[str, Any]], tuple[dict[str, Any], ContentPermission]
        ]
        | None = None,
    ) -> None:
        directory.mkdir(mode=0o700, exist_ok=False)
        self.directory = directory
        self.rights_resolver = rights_resolver
        (directory / "items").mkdir(mode=0o700)
        (directory / "receipts").mkdir(mode=0o700)
        write_artifact(directory / "software.json", software_snapshot())
        self.receipts: list[dict[str, Any]] = []

    def finish(self, index: dict[str, Any]) -> None:
        failures = index.get("failures", []) + index.get("limitations", [])
        execution = ExecutionRecord(
            execution_id=str(uuid4()),
            scope="source",
            schema_version="2",
            stage="reaudit_eligibility",
            component="aries.reaudit",
            component_version="s18-v1" if self.rights_resolver else "s17-v1",
            configuration_version="publication-evidence-v1",
            source_id=index["source_id"],
            metadata_json='{"purpose":"eligibility_audit","calibration_sample":"NOT_CREATED"}',
            started_at=datetime.fromisoformat(index["started_at"]),
            finished_at=datetime.fromisoformat(index["finished_at"]),
            status=ExecutionStatus.FAILED_TERMINAL if failures else ExecutionStatus.SUCCEEDED,
            processed_count=len(index["items"]),
            created_count=len(index["items"]),
            error_count=len(failures),
            error_code="PARTIAL_SOURCE_AUDIT" if failures else None,
        )
        write_artifact(
            self.directory / "execution.json",
            {
                **asdict(execution),
                "started_at": execution.started_at.isoformat(),
                "finished_at": execution.finished_at.isoformat(),
            },
        )
        index["receipts_sha256"] = fingerprint(self.receipts)
        write_artifact(self.directory / "index.json", index)

    def receipt(self, row: dict[str, Any]) -> None:
        row = {**row, "receipt_id": f"receipt-{len(self.receipts):04d}"}
        write_artifact(self.directory / "receipts" / (row["receipt_id"] + ".json"), row)
        self.receipts.append(row)

    def item(
        self,
        raw: RawDocument,
        *,
        previous: RawDocument | None,
        temporal: dict[str, Any],
        rights: dict[str, Any],
        origins: list[dict[str, str]],
        raw_repo: SQLiteDocumentRepository,
        prepared_repo: SQLitePreparedDocumentRepository,
    ) -> dict[str, Any]:
        if previous is not None:
            raw_repo.save(previous)
            raw = replace(raw, document_id=previous.document_id)
        observed = observed_fingerprint(raw)
        grant = rights.get("grant") is True
        checked = datetime.fromisoformat(rights["checked_at"])
        permission = ContentPermission(
            source_id=raw.source_id,
            external_id=raw.external_id or "unknown",
            observed_sha256=observed,
            internal_storage=True if grant else None,
            internal_display=True if grant else None,
            annotation_display=True if grant else None,
            redistribution=True
            if grant and rights["license_id"] in {"CC-BY-3.0", "CC-BY-4.0"}
            else None,
            license_id=rights.get("license_id"),
            terms_reference=rights.get("evidence_locator"),
            evidence="rights-evidence-sha256:" + fingerprint(rights) if grant else None,
            checked_at=checked,
            notes="S17: noncommercial academic internal annotation; text only",
            attribution=(
                f"{raw.source_name}; {raw.original_url}; {rights.get('license_id')}; NFC/whitespace prepared derivative"
            )
            if grant
            else None,
        )
        if self.rights_resolver is not None:
            rights, permission = self.rights_resolver(raw, rights)
        saved = raw_repo.save(govern(raw, permission)).document
        prepared = prepared_repo.save(
            Preprocessor().prepare(saved, created_at=saved.collected_at)
        ).document
        item = {
            "schema_version": "eligibility-audit-item-v2"
            if self.rights_resolver
            else "eligibility-audit-item-v1",
            "source_id": saved.source_id,
            "external_id": saved.external_id,
            "previous_reference": [previous.document_id, previous.document_version]
            if previous
            else None,
            "raw": {**asdict(saved), "collected_at": saved.collected_at.isoformat()},
            "prepared": prepared.to_mapping(),
            "temporal": temporal,
            "rights_evidence": rights,
            "permission": permission.to_mapping(),
            "origins": origins,
            "group_id": None,
        }
        item["item_sha256"] = fingerprint(item)
        name = fingerprint([saved.source_id, saved.external_id]) + ".json"
        write_artifact(self.directory / "items" / name, item)
        return {"file": "items/" + name, "item_sha256": item["item_sha256"]}
