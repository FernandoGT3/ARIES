"""Pool sem labels: snapshots governados, direitos exatos e cobertura objetiva S16."""

import json
import re
from collections import Counter
from dataclasses import asdict, dataclass, fields, replace
from datetime import datetime
from typing import Any, Mapping

from aries.annotation.contracts import CandidateExample, choice
from aries.annotation.rights import RightsRecord
from aries.annotation.selection import (
    END,
    SOURCES,
    START,
    candidate_from_snapshot,
    publication_interval,
)
from aries.classification.contracts import (
    PreparedReference,
    digest,
    instant_from_json,
    object_fields,
)
from aries.contracts import ContractError, RawDocument, _instant, _text
from aries.preprocessing import PreparedDocument
from aries.preprocessing.contracts import fingerprint, raw_fingerprint

POOL_VERSION = "historical-candidate-pool-v1"
PROJECTION_VERSION = "governed-reference-v1"


def observed_fingerprint(raw: RawDocument) -> str:
    """Hash da evidência observada, sem identidade interna ou instante de coleta."""
    return fingerprint(
        {
            k: v
            for k, v in asdict(raw).items()
            if k not in {"document_id", "document_version", "collected_at"}
        }
    )


@dataclass(frozen=True, kw_only=True)
class ContentPermission:
    """Declaração do curador, vinculada ao conteúdo da fonte antes da persistência."""

    source_id: str
    external_id: str
    observed_sha256: str
    internal_storage: bool | None
    internal_display: bool | None
    annotation_display: bool | None
    redistribution: bool | None
    license_id: str | None
    terms_reference: str | None
    evidence: str | None
    checked_at: datetime | None
    notes: str | None
    attribution: str | None

    def __post_init__(self) -> None:
        _text("source_id", self.source_id)
        _text("external_id", self.external_id)
        digest(self.observed_sha256)
        for value in (
            self.internal_storage,
            self.internal_display,
            self.annotation_display,
            self.redistribution,
        ):
            if value is not None and type(value) is not bool:
                raise ContractError("permission: bool/null obrigatório")
        for text_value in (
            self.license_id,
            self.terms_reference,
            self.evidence,
            self.notes,
            self.attribution,
        ):
            _text("permission_text", text_value, optional=True)
        if self.checked_at is not None:
            _instant("checked_at", self.checked_at)
        if any(
            value is True
            for value in (
                self.internal_storage,
                self.internal_display,
                self.annotation_display,
                self.redistribution,
            )
        ):
            _text("evidence", self.evidence)
            _instant("checked_at", self.checked_at)
        if self.redistribution is True:
            _text("attribution", self.attribution)

    def to_mapping(self) -> dict[str, Any]:
        return {
            **asdict(self),
            "checked_at": self.checked_at.isoformat() if self.checked_at else None,
        }

    @classmethod
    def from_mapping(cls, data: object) -> "ContentPermission":
        values = object_fields(data, {field.name for field in fields(cls)})
        if values["checked_at"] is not None:
            values["checked_at"] = instant_from_json(values["checked_at"])
        return cls(**values)


def govern(raw: RawDocument, permission: ContentPermission | None) -> RawDocument:
    """Nunca persiste abstract/título/metadata textual sem storage permitido por item."""
    observed = observed_fingerprint(raw)
    if permission is not None and (
        permission.source_id,
        permission.external_id,
        permission.observed_sha256,
    ) != (raw.source_id, raw.external_id, observed):
        raise ContractError("permission: fonte/identidade/conteúdo divergentes")
    if permission is not None and permission.internal_storage is True:
        return raw
    return replace(
        raw,
        title=None,
        original_text=None,
        metadata_json=json.dumps(
            {
                "content_scope": "reference_only",
                "projection_version": PROJECTION_VERSION,
                "observed_sha256": observed,
                "source_text_available": bool(raw.original_text),
                "source_title_available": bool(raw.title),
            }
        ),
    )


def make_candidate(
    raw: RawDocument,
    prepared: PreparedDocument,
    *,
    observed_sha256: str,
    permission: ContentPermission | None,
    stratum: str,
) -> CandidateExample:
    rights = RightsRecord(
        artifact_sha256=PreparedReference.of(prepared).snapshot_sha256,
        may_store_internal=permission.internal_storage if permission else None,
        may_display_internal=permission.internal_display if permission else None,
        may_redistribute=permission.redistribution if permission else None,
        license_id=permission.license_id if permission else None,
        terms_reference=permission.terms_reference if permission else None,
        rights_evidence=permission.evidence if permission else None,
        rights_checked_at=permission.checked_at if permission else None,
        rights_notes=permission.notes if permission else "UNKNOWN: reference projection only",
    )
    if permission and permission.observed_sha256 != observed_sha256:
        raise ContractError("permission: conteúdo divergente")
    candidate = candidate_from_snapshot(
        raw,
        prepared,
        rights,
        sampling_stratum=stratum,
        selection_reason="historical-acquisition-v1; query match is not a label",
        attribution=permission.attribution if permission else None,
    )
    if permission is None or permission.annotation_display is not True:
        candidate = replace(candidate, governance_status="restricted")
    return candidate


def eligibility(
    candidate: CandidateExample,
    raw: RawDocument,
    prepared: PreparedDocument,
    permission: ContentPermission | None,
) -> tuple[str, ...]:
    """Somente critérios objetivos; não usa título, keyword, baseline, query ou score."""
    candidate.prepared.validate(prepared)
    if not prepared.matches_source(raw) or candidate.source_id != raw.source_id:
        raise ContractError("pool: lineage divergente")
    reasons = []
    if raw.source_id not in SOURCES:
        reasons.append("SOURCE_OUT_OF_SCOPE")
    if (
        prepared.language is None
        or re.fullmatch(r"(?:en|eng)(?:-[A-Za-z]{2})?", prepared.language) is None
    ):
        reasons.append("LANGUAGE_OUT_OF_SCOPE")
    interval = publication_interval(raw.published_at_raw)
    if interval is None:
        reasons.append("PUBLICATION_UNKNOWN_OR_UNSUPPORTED")
    elif not START <= interval[0] <= interval[1] <= END:
        reasons.append("PUBLICATION_OUT_OF_SCOPE")
    if permission is None or permission.internal_storage is not True:
        reasons.append("INTERNAL_STORAGE_UNCONFIRMED")
    if (
        permission is None
        or permission.internal_display is not True
        or permission.annotation_display is not True
    ):
        reasons.append("ANNOTATION_DISPLAY_UNCONFIRMED")
    # Ausência original de corpo/título não é rótulo nem exclusão temática automática.
    # A projeção por falta de direitos já fica excluída pelos guards acima.
    return tuple(reasons)


@dataclass(frozen=True, kw_only=True)
class PoolEntry:
    candidate: CandidateExample
    observed_sha256: str
    raw_sha256: str
    source_text_available: bool
    origins: tuple[dict[str, str], ...]
    permission: ContentPermission | None
    exclusion_reasons: tuple[str, ...]

    def __post_init__(self) -> None:
        if not isinstance(self.candidate, CandidateExample):
            raise ContractError("pool: candidato obrigatório")
        digest(self.observed_sha256)
        digest(self.raw_sha256)
        if (
            type(self.source_text_available) is not bool
            or not isinstance(self.origins, tuple)
            or not self.origins
        ):
            raise ContractError("pool: origem/metadata inválida")
        if not isinstance(self.exclusion_reasons, tuple):
            raise ContractError("pool: motivos inválidos")
        for reason in self.exclusion_reasons:
            _text("reason", reason)
        for origin in self.origins:
            object_fields(origin, {"execution_id", "sampling_stratum", "partition"})
            for value in origin.values():
                _text("origin", value)
        if self.permission is not None and (
            not isinstance(self.permission, ContentPermission)
            or self.permission.observed_sha256 != self.observed_sha256
        ):
            raise ContractError("pool: permissão divergente")

    def to_mapping(self) -> dict[str, Any]:
        return {
            **asdict(self),
            "candidate": self.candidate.to_mapping(),
            "permission": self.permission.to_mapping() if self.permission else None,
        }

    @classmethod
    def from_mapping(cls, data: object) -> "PoolEntry":
        values = object_fields(data, {field.name for field in fields(cls)})
        values["candidate"] = CandidateExample.from_mapping(values["candidate"])
        if values["permission"] is not None:
            values["permission"] = ContentPermission.from_mapping(values["permission"])
        for field in ("origins", "exclusion_reasons"):
            if not isinstance(values[field], list):
                raise ContractError("pool: lista obrigatória")
            values[field] = tuple(values[field])
        return cls(**values)


@dataclass(frozen=True, kw_only=True)
class HistoricalCandidatePool:
    pool_version: str
    provenance: str
    created_at: datetime
    strategy_sha256: str
    software_commit: str | None
    software_tree_sha256: str
    acquisition_sha256: str
    entries: tuple[PoolEntry, ...]
    schema_version: str = POOL_VERSION

    def __post_init__(self) -> None:
        _text("pool_version", self.pool_version)
        _instant("created_at", self.created_at)
        choice(self.provenance, {"human", "synthetic"})
        for value in (self.strategy_sha256, self.software_tree_sha256, self.acquisition_sha256):
            digest(value)
        if (
            self.software_commit is not None
            and re.fullmatch(r"[0-9a-f]{40}", self.software_commit) is None
        ):
            raise ContractError("pool: commit inválido")
        if (
            self.schema_version != POOL_VERSION
            or not isinstance(self.entries, tuple)
            or any(not isinstance(row, PoolEntry) for row in self.entries)
        ):
            raise ContractError("pool: schema/entradas inválidos")
        ids = [row.candidate.prepared.prepared_id for row in self.entries]
        if len(set(ids)) != len(ids):
            raise ContractError("pool: referência duplicada")

    def _payload(self) -> dict[str, Any]:
        return {
            **asdict(self),
            "created_at": self.created_at.isoformat(),
            "entries": [row.to_mapping() for row in self.entries],
        }

    @property
    def pool_sha256(self) -> str:
        return fingerprint(self._payload())

    def to_mapping(self) -> dict[str, Any]:
        return {**self._payload(), "pool_sha256": self.pool_sha256}

    @classmethod
    def from_mapping(cls, data: object) -> "HistoricalCandidatePool":
        values = object_fields(data, {field.name for field in fields(cls)} | {"pool_sha256"})
        checksum = values.pop("pool_sha256")
        values["created_at"] = instant_from_json(values["created_at"])
        if not isinstance(values["entries"], list):
            raise ContractError("pool: lista obrigatória")
        values["entries"] = tuple(PoolEntry.from_mapping(row) for row in values["entries"])
        result = cls(**values)
        if result.pool_sha256 != checksum:
            raise ContractError("pool: fingerprint divergente")
        return result

    def validate(
        self,
        raws: Mapping[tuple[str, str], RawDocument],
        documents: Mapping[str, PreparedDocument],
        acquisition: object,
    ) -> None:
        if (
            not isinstance(acquisition, dict)
            or acquisition.get("schema_version") != "historical-acquisition-receipt-v1"
            or not isinstance(acquisition.get("executions"), list)
        ):
            raise ContractError("pool: receipt inválido")
        if fingerprint(acquisition) != self.acquisition_sha256:
            raise ContractError("pool: aquisição divergente")
        execution_ids = {
            record.get("execution_id")
            for record in acquisition["executions"]
            if isinstance(record, dict)
        }
        for row in self.entries:
            if any(origin["execution_id"] not in execution_ids for origin in row.origins):
                raise ContractError("pool: origem não registrada")
            ref = row.candidate.prepared
            raw = raws.get((ref.source_document_id, ref.source_document_version))
            document = documents.get(ref.prepared_id)
            if raw is None or document is None or raw_fingerprint(raw) != row.raw_sha256:
                raise ContractError("pool: raw/prepared ausentes ou alterados")
            expected = make_candidate(
                raw,
                document,
                observed_sha256=row.observed_sha256,
                permission=row.permission,
                stratum=json.loads(row.candidate.selection_metadata or "{}").get(
                    "sampling_stratum"
                ),
            )
            if expected != row.candidate:
                raise ContractError("pool: candidato/permissão divergentes")
            if row.permission is not None and (
                row.permission.source_id,
                row.permission.external_id,
            ) != (raw.source_id, raw.external_id):
                raise ContractError("pool: permissão de outra identidade")
            if row.permission is not None and row.permission.internal_storage is True:
                if observed_fingerprint(raw) != row.observed_sha256:
                    raise ContractError("pool: conteúdo autorizado divergente")
            else:
                metadata = json.loads(raw.metadata_json or "{}")
                if (
                    raw.title is not None
                    or raw.original_text is not None
                    or metadata
                    != {
                        "content_scope": "reference_only",
                        "projection_version": PROJECTION_VERSION,
                        "observed_sha256": row.observed_sha256,
                        "source_text_available": row.source_text_available,
                        "source_title_available": metadata.get("source_title_available"),
                    }
                ):
                    raise ContractError("pool: projeção de referência inválida")
            if eligibility(row.candidate, raw, document, row.permission) != row.exclusion_reasons:
                raise ContractError("pool: elegibilidade divergente")


def coverage(
    pool: HistoricalCandidatePool,
    raws: Mapping[tuple[str, str], RawDocument],
    documents: Mapping[str, PreparedDocument],
    acquisition: dict[str, Any],
) -> dict[str, Any]:
    pool.validate(raws, documents, acquisition)
    by_source: Counter[str] = Counter()
    languages: Counter[str] = Counter()
    periods: Counter[str] = Counter()
    reasons: Counter[str] = Counter()
    for row in pool.entries:
        item = row.candidate
        raw = raws[(item.prepared.source_document_id, item.prepared.source_document_version)]
        interval = publication_interval(raw.published_at_raw)
        period = (
            "unknown"
            if interval is None
            else interval[0].strftime("%Y-%m")
            if interval[0].month == interval[1].month and interval[0].year == interval[1].year
            else "partial-multiple-months"
        )
        periods[period] += 1
        by_source[item.source_id] += 1
        languages[item.language or "unknown"] += 1
        reasons.update(row.exclusion_reasons)
    eligible = sum(not row.exclusion_reasons for row in pool.entries)
    return {
        "schema_version": "historical-coverage-v1",
        "pool_sha256": pool.pool_sha256,
        "observed_id_occurrences": acquisition["observed_id_occurrences"],
        "acquired_unique": len(pool.entries),
        "eligible": eligible,
        "ineligible": len(pool.entries) - eligible,
        "by_source": dict(by_source),
        "by_publication_period": dict(periods),
        "by_declared_language": dict(languages),
        "exclusion_reasons": dict(reasons),
        "source_text_available": sum(row.source_text_available for row in pool.entries),
        "stored_text_available": sum(
            bool(documents[row.candidate.prepared.prepared_id].prepared_text)
            for row in pool.entries
        ),
        "reference_only": sum(
            row.permission is None or row.permission.internal_storage is not True
            for row in pool.entries
        ),
        "annotation_rights_confirmed": sum(
            row.permission is not None
            and row.permission.internal_storage is True
            and row.permission.internal_display is True
            and row.permission.annotation_display is True
            for row in pool.entries
        ),
        "technical_errors": acquisition["technical_errors"],
        "duplicate_acquisition_hits": acquisition["duplicate_acquisition_hits"],
        "scope_status": "PARTIAL",
        "scientific_labels": "NOT_CREATED",
    }
