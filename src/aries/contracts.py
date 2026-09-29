"""Contratos v1/v2 em memória, independentes de fontes, modelos e persistência."""

import json
import re
from dataclasses import dataclass, fields
from datetime import datetime
from enum import StrEnum
from hashlib import sha256
from typing import Any, Mapping
from urllib.parse import urlsplit


class ContractError(ValueError):
    """Entrada incompatível com o contrato; mensagem não contém o valor recebido."""


def _text(name: str, value: object, *, optional: bool = False) -> None:
    if optional and value is None:
        return
    if not isinstance(value, str) or not value.strip():
        raise ContractError(f"{name}: texto não vazio obrigatório")
    try:
        value.encode("utf-8")
    except UnicodeEncodeError as error:
        raise ContractError(f"{name}: texto UTF-8 inválido") from error


def _instant(name: str, value: object) -> None:
    if not isinstance(value, datetime) or value.utcoffset() is None:
        raise ContractError(f"{name}: instante com timezone obrigatório")


def _metadata(value: str | None) -> str:
    """JSON objeto canônico e imutável; dados específicos não viram campos de domínio."""
    _text("metadata_json", value)
    if not isinstance(value, str) or len(value.encode("utf-8")) > 1_048_576:
        raise ContractError("metadata_json: excede 1 MiB")

    def unique(pairs: list[tuple[str, object]]) -> dict[str, object]:
        result: dict[str, object] = {}
        for key, item in pairs:
            if key in result:
                raise ContractError("metadata_json: chave duplicada")
            result[key] = item
        return result

    try:
        data = json.loads(value, object_pairs_hook=unique)
        if not isinstance(data, dict):
            raise ContractError("metadata_json: objeto obrigatório")
        encoded = json.dumps(data, ensure_ascii=False, sort_keys=True, allow_nan=False)
        encoded.encode("utf-8")
        return encoded
    except (ValueError, TypeError, RecursionError, UnicodeError) as error:
        raise ContractError("metadata_json: objeto JSON válido obrigatório") from error


@dataclass(frozen=True, kw_only=True)
class RawDocument:
    """Documento sem transformação; IDs são atribuídos pelo chamador.

    published_at_raw conserva exatamente a representação fornecida pela fonte.
    None significa desconhecido. original_text pode ser vazio ou desconhecido.
    O hash identifica somente o texto UTF-8, sem estabelecer deduplicação.
    """

    document_id: str
    document_version: str
    source_id: str
    source_name: str
    original_url: str
    collected_at: datetime
    original_text: str | None
    external_id: str | None = None
    title: str | None = None
    published_at_raw: str | None = None
    language: str | None = None
    schema_version: str = "1"
    metadata_json: str | None = None

    def __post_init__(self) -> None:
        for name in ("document_id", "document_version", "source_id", "source_name"):
            _text(name, getattr(self, name))
        for name in ("external_id", "title", "published_at_raw", "language"):
            _text(name, getattr(self, name), optional=True)
        if self.schema_version == "2":
            object.__setattr__(self, "metadata_json", _metadata(self.metadata_json))
        elif self.schema_version != "1" or self.metadata_json is not None:
            raise ContractError("schema_version: versão não suportada")
        _text("original_url", self.original_url)
        try:
            url = urlsplit(self.original_url)
            valid_url = (
                url.scheme in {"http", "https"}
                and bool(url.hostname)
                and url.username is None
                and url.password is None
                and not any(char.isspace() or ord(char) < 32 for char in self.original_url)
            )
            url.port  # Valida também portas malformadas.
        except ValueError:
            valid_url = False
        if not valid_url:
            raise ContractError("original_url: URL HTTP(S) sem credenciais obrigatória")
        _instant("collected_at", self.collected_at)
        if self.original_text is not None and not isinstance(self.original_text, str):
            raise ContractError("original_text: texto ou null obrigatório")
        if self.original_text is not None:
            try:
                self.original_text.encode("utf-8")
            except UnicodeEncodeError as error:
                raise ContractError("original_text: texto UTF-8 inválido") from error

    @property
    def content_sha256(self) -> str | None:
        if self.original_text is None:
            return None
        return sha256(self.original_text.encode("utf-8")).hexdigest()

    @classmethod
    def from_mapping(cls, data: Mapping[str, object]) -> "RawDocument":
        """Valida um objeto JSON; não ignora campos desconhecidos."""
        if not isinstance(data, Mapping):
            raise ContractError("document: objeto obrigatório")
        if set(data) - {field.name for field in fields(cls)}:
            raise ContractError("document: campos desconhecidos")
        # A fronteira dinâmica é validada integralmente por __post_init__.
        values: dict[str, Any] = dict(data)
        collected_at = values.get("collected_at")
        if not isinstance(collected_at, str):
            raise ContractError("collected_at: string ISO 8601 obrigatória")
        if re.search(r"[.,]\d{7,}", collected_at):
            raise ContractError("collected_at: precisão acima de microssegundos não suportada")
        try:
            values["collected_at"] = datetime.fromisoformat(collected_at)
        except ValueError as error:
            raise ContractError("collected_at: instante ISO 8601 inválido") from error
        try:
            return cls(**values)
        except TypeError as error:
            raise ContractError("document: campos obrigatórios ausentes") from error


class ExecutionStatus(StrEnum):
    FAILED_RETRYABLE = "failed_retryable"
    SUCCEEDED = "succeeded"
    FAILED_TERMINAL = "failed_terminal"


@dataclass(frozen=True, kw_only=True)
class ExecutionRecord:
    """Registro de uma tentativa finalizada; não é scheduler ou histórico durável."""

    execution_id: str
    stage: str
    component_version: str
    configuration_version: str
    started_at: datetime
    finished_at: datetime
    status: ExecutionStatus
    attempt: int = 1
    document_id: str | None = None
    document_version: str | None = None
    source_id: str | None = None
    error_code: str | None = None
    component: str | None = None
    processed_count: int | None = None
    created_count: int | None = None
    duplicate_count: int | None = None
    error_count: int | None = None
    schema_version: str = "1"
    scope: str = "document"
    metadata_json: str | None = None

    def __post_init__(self) -> None:
        for name in ("execution_id", "stage", "component_version", "configuration_version"):
            _text(name, getattr(self, name))
        if self.schema_version == "2" and self.scope == "source":
            _text("source_id", self.source_id)
            if self.document_id is not None or self.document_version is not None:
                raise ContractError("scope: lote não referencia um único documento")
            object.__setattr__(self, "metadata_json", _metadata(self.metadata_json))
        elif (
            self.schema_version != "1" or self.scope != "document" or self.metadata_json is not None
        ):
            raise ContractError("schema_version: versão/escopo não suportado")
        for name in ("started_at", "finished_at"):
            _instant(name, getattr(self, name))
        if self.finished_at < self.started_at:
            raise ContractError("finished_at: anterior ao início")
        if type(self.attempt) is not int or self.attempt < 1:
            raise ContractError("attempt: inteiro positivo obrigatório")
        if not isinstance(self.status, ExecutionStatus):
            raise ContractError("status: ExecutionStatus obrigatório")
        _text("component", self.component, optional=True)
        for name in ("processed_count", "created_count", "duplicate_count", "error_count"):
            value = getattr(self, name)
            if value is not None and (type(value) is not int or value < 0):
                raise ContractError(f"{name}: inteiro não negativo ou null obrigatório")
        if self.status == ExecutionStatus.SUCCEEDED and self.error_count not in (None, 0):
            raise ContractError("error_count: incompatível com sucesso")
        references = (self.document_id, self.document_version, self.source_id)
        if self.scope == "document" and (
            any(value is not None for value in references)
            or self.status == ExecutionStatus.SUCCEEDED
        ):
            for name in ("document_id", "document_version", "source_id"):
                _text(name, getattr(self, name))
        if self.status == ExecutionStatus.SUCCEEDED:
            if self.error_code is not None:
                raise ContractError("error_code: incompatível com sucesso")
        else:
            _text("error_code", self.error_code)
