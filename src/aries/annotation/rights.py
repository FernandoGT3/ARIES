"""Permissões declaradas por artefato; não infere direitos pelo nome da fonte."""

from dataclasses import asdict, dataclass, fields
from datetime import datetime
from typing import Any

from aries.classification.contracts import digest, instant_from_json, object_fields
from aries.contracts import ContractError, _instant, _text


@dataclass(frozen=True, kw_only=True)
class RightsRecord:
    artifact_sha256: str
    may_display_internal: bool | None
    may_store_internal: bool | None
    may_redistribute: bool | None
    license_id: str | None
    terms_reference: str | None
    rights_evidence: str | None
    rights_checked_at: datetime | None
    rights_notes: str | None

    def __post_init__(self) -> None:
        digest(self.artifact_sha256)
        for value in (self.may_display_internal, self.may_store_internal, self.may_redistribute):
            if value is not None and type(value) is not bool:
                raise ContractError("rights: permissão deve ser bool ou desconhecida")
        for name in ("license_id", "terms_reference", "rights_evidence", "rights_notes"):
            _text(name, getattr(self, name), optional=True)
        if self.rights_checked_at is not None:
            _instant("rights_checked_at", self.rights_checked_at)
        if any(
            value is True
            for value in (self.may_display_internal, self.may_store_internal, self.may_redistribute)
        ):
            _text("rights_evidence", self.rights_evidence)
            _instant("rights_checked_at", self.rights_checked_at)

    @property
    def internal_allowed(self) -> bool:
        return self.may_store_internal is True and self.may_display_internal is True

    @property
    def export_allowed(self) -> bool:
        return self.internal_allowed and self.may_redistribute is True

    def to_mapping(self) -> dict[str, Any]:
        return {
            **asdict(self),
            "rights_checked_at": self.rights_checked_at.isoformat()
            if self.rights_checked_at
            else None,
        }

    @classmethod
    def from_mapping(cls, data: object) -> "RightsRecord":
        values = object_fields(data, {field.name for field in fields(cls)})
        if values["rights_checked_at"] is not None:
            values["rights_checked_at"] = instant_from_json(values["rights_checked_at"])
        return cls(**values)
