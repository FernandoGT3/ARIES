"""Contrato derivado de P3-01; fingerprints não são identidade de evento."""

import json
import re
from dataclasses import asdict, dataclass, fields
from datetime import datetime
from hashlib import sha256
from typing import Any, Mapping

from aries.contracts import ContractError, RawDocument, _instant, _text


def fingerprint(value: object) -> str:
    encoded = json.dumps(value, ensure_ascii=True, sort_keys=True, separators=(",", ":"))
    return sha256(encoded.encode("utf-8")).hexdigest()


def raw_fingerprint(document: RawDocument) -> str:
    values = asdict(document)
    values["collected_at"] = document.collected_at.isoformat()
    return fingerprint(values)


@dataclass(frozen=True, kw_only=True)
class PreparedDocument:
    source_document_id: str
    source_document_version: str
    input_sha256: str
    prepared_text: str | None
    normalized_title: str | None
    language: str | None
    language_original: str | None
    transformation_version: str
    configuration_version: str
    created_at: datetime
    operations: tuple[str, ...]
    warnings: tuple[str, ...]
    runtime_version: str
    unicode_version: str
    schema_version: str = "1"

    def __post_init__(self) -> None:
        for name in (
            "source_document_id",
            "source_document_version",
            "transformation_version",
            "configuration_version",
            "runtime_version",
            "unicode_version",
        ):
            _text(name, getattr(self, name))
        for name in ("language", "language_original"):
            _text(name, getattr(self, name), optional=True)
        for name in ("prepared_text", "normalized_title"):
            value = getattr(self, name)
            if value != "":
                _text(name, value, optional=True)
        if not isinstance(self.input_sha256, str) or not re.fullmatch(
            r"[0-9a-f]{64}", self.input_sha256
        ):
            raise ContractError("input_sha256: SHA-256 obrigatório")
        _instant("created_at", self.created_at)
        if self.schema_version != "1":
            raise ContractError("schema_version: versão preparada não suportada")
        for name in ("operations", "warnings"):
            values = getattr(self, name)
            if not isinstance(values, tuple) or (name == "operations" and not values):
                raise ContractError(f"{name}: tupla obrigatória")
            for value in values:
                _text(name, value)
            if len(set(values)) != len(values):
                raise ContractError(f"{name}: valores duplicados")

    @property
    def prepared_id(self) -> str:
        return fingerprint(
            [
                self.source_document_id,
                self.source_document_version,
                self.transformation_version,
                self.configuration_version,
            ]
        )

    @property
    def content_sha256(self) -> str | None:
        if self.prepared_text is None:
            return None
        return sha256(self.prepared_text.encode("utf-8")).hexdigest()

    @property
    def output_sha256(self) -> str:
        return fingerprint(
            {
                "normalized_title": self.normalized_title,
                "prepared_text": self.prepared_text,
                "language": self.language,
            }
        )

    def matches_source(self, document: RawDocument) -> bool:
        return (
            self.source_document_id == document.document_id
            and self.source_document_version == document.document_version
            and self.input_sha256 == raw_fingerprint(document)
        )

    def to_mapping(self) -> dict[str, Any]:
        values = asdict(self)
        values["created_at"] = self.created_at.isoformat()
        values.update(
            prepared_id=self.prepared_id,
            content_sha256=self.content_sha256,
            output_sha256=self.output_sha256,
        )
        return values

    @classmethod
    def from_mapping(cls, data: Mapping[str, object]) -> "PreparedDocument":
        if not isinstance(data, Mapping):
            raise ContractError("prepared: objeto obrigatório")
        computed = {"prepared_id", "content_sha256", "output_sha256"}
        if set(data) != {field.name for field in fields(cls)} | computed:
            raise ContractError("prepared: campos ausentes/desconhecidos")
        values: dict[str, Any] = {key: value for key, value in data.items() if key not in computed}
        instant = values["created_at"]
        if not isinstance(instant, str) or re.search(r"[.,]\d{7,}", instant):
            raise ContractError("created_at: ISO 8601 até microssegundos obrigatório")
        try:
            values["created_at"] = datetime.fromisoformat(instant)
            for name in ("operations", "warnings"):
                if not isinstance(values[name], (list, tuple)):
                    raise ContractError(f"{name}: lista obrigatória")
                values[name] = tuple(values[name])
            document = cls(**values)
        except (ValueError, TypeError) as error:
            raise ContractError("prepared: contrato inválido") from error
        if any(data[key] != getattr(document, key) for key in computed):
            raise ContractError("prepared: fingerprint/identidade divergente")
        return document
