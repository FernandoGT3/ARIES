"""Respostas E-utilities: gravação (LIVE autorizado) e replay com hash, na interface do coletor.

Os dois clientes expõem ``request(operation, parameters) -> bytes``, a mesma interface que
``PubMedCollector`` usa de ``PubMedHttpClient``; o coletor e o parser não mudam. Cada
resposta é identificada pela operação e pelos parâmetros do coletor (sem e-mail, ferramenta
ou chave, que o transporte acrescenta) e guardada byte a byte com SHA-256.

LIVE só abre com autorização vinculada ao hash do perfil, dentro da janela declarada, com
teto de requisições e consumo atômico de uso único antes da primeira requisição.
"""

from __future__ import annotations

import json
import os
import re
from collections.abc import Callable, Mapping
from datetime import datetime
from hashlib import sha256
from pathlib import Path
from typing import Any

from s39_p.storage import private, read, unseal

from aries.collection import CollectionError
from aries.collection.pubmed_http import (
    MAX_RESPONSE_BYTES,
    PubMedConfig,
    PubMedHttpClient,
    Transport,
    urllib_transport,
)
from aries.contracts import ContractError
from aries.preprocessing.contracts import fingerprint

from . import ACQUISITION_SCHEMA, AUTHORIZATION_SCHEMA

OPERATIONS = ("esearch", "efetch")
_SHA = re.compile(r"[0-9a-f]{64}")
_FILE = re.compile(r"responses/[0-9]{3}-(esearch|efetch)\.xml")


def request_key(target_id: str, operation: str, parameters: Mapping[str, str]) -> str:
    """Respostas são por alvo: dois alvos que resolvem ao mesmo PMID têm EFetch próprias."""
    return json.dumps(
        [target_id, operation, dict(sorted(parameters.items()))], separators=(",", ":")
    )


def _write_new(path: Path, data: bytes) -> None:
    descriptor = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(descriptor, "wb") as handle:
        handle.write(data)


def read_response(base: Path, entry: Mapping[str, Any]) -> bytes:
    path = private(base / entry["file"])
    try:
        if path.is_symlink() or not path.is_file():
            raise ContractError("E3_RESPONSE_UNAVAILABLE")
        data: bytes = path.read_bytes()
    except OSError as error:
        raise ContractError("E3_RESPONSE_UNAVAILABLE") from error
    # Resposta prometida pelo manifesto e ausente ou alterada é falha de integridade: encerra
    # a execução, não vira falha de coleta de um documento.
    if len(data) > MAX_RESPONSE_BYTES or sha256(data).hexdigest() != entry["sha256"]:
        raise ContractError("E3_RESPONSE_HASH_MISMATCH")
    return data


def load_manifest(path: Path) -> tuple[dict[str, Any], str]:
    """Manifesto selado de respostas; devolve o valor e o SHA-256 do envelope."""
    value = unseal(path)
    if set(value) != {"schema", "origin", "responses", "attempts"} or (
        value["schema"] != ACQUISITION_SCHEMA or value["origin"] not in {"LIVE", "AUTHORED_FIXTURE"}
    ):
        raise ContractError("E3_ACQUISITION_SCHEMA")
    keys = set()
    for entry in value["responses"]:
        if (
            set(entry)
            != {"index", "target_id", "operation", "parameters", "file", "sha256", "bytes"}
            or entry["operation"] not in OPERATIONS
            or _FILE.fullmatch(str(entry["file"])) is None
            or _SHA.fullmatch(str(entry["sha256"])) is None
        ):
            raise ContractError("E3_ACQUISITION_ENTRY")
        key = request_key(str(entry["target_id"]), entry["operation"], entry["parameters"])
        if key in keys:
            raise ContractError("E3_ACQUISITION_DUPLICATE_REQUEST")
        keys.add(key)
    return value, str(fingerprint(value))


class ReplayPubMedClient:
    """Devolve só respostas gravadas; requisição sem gravação é falha de contrato, não rede."""

    mode = "REPLAY"

    def __init__(self, manifest: Path) -> None:
        self.base = private(manifest).parent
        self.manifest, self.manifest_sha256 = load_manifest(manifest)
        self._by_key = {
            request_key(e["target_id"], e["operation"], e["parameters"]): e
            for e in self.manifest["responses"]
        }
        self.served: list[dict[str, Any]] = []
        self.target_id = ""

    def request(self, operation: str, parameters: Mapping[str, str]) -> bytes:
        entry = self._by_key.get(request_key(self.target_id, operation, parameters))
        if entry is None:
            raise CollectionError("REPLAY_RESPONSE_MISSING")
        data = read_response(self.base, entry)
        self.served.append({"operation": operation, "sha256": entry["sha256"]})
        return data


def live_config() -> PubMedConfig:
    """Identificação NCBI obrigatória (``NCBI_EMAIL``), uma tentativa, 1 requisição/s.

    Construída e validada antes de consumir a autorização: sem identificação, nada é consumido.
    """
    return PubMedConfig(
        email=os.environ.get("NCBI_EMAIL", ""),
        api_key=os.environ.get("NCBI_API_KEY") or None,
        max_attempts=1,  # sem retry além do coletor; nada é reenviado automaticamente
        requests_per_second=1.0,
    )


class RecordingPubMedClient:
    """LIVE: delega ao ``PubMedHttpClient`` (uma tentativa) e grava cada resposta aceita."""

    mode = "LIVE"

    def __init__(
        self,
        output: Path,
        limit: int,
        config: PubMedConfig,
        *,
        transport: Transport | None = None,
        clock: Callable[[], datetime],
    ) -> None:
        self.output = private(output)
        (self.output / "responses").mkdir(mode=0o700)
        self.limit = limit
        self.clock = clock
        self.attempts: list[dict[str, Any]] = []
        self.responses: list[dict[str, Any]] = []
        self.served: list[dict[str, Any]] = []
        self.target_id = ""
        self.inner = PubMedHttpClient(
            config, transport=transport or urllib_transport, observer=self.attempts.append
        )

    def request(self, operation: str, parameters: Mapping[str, str]) -> bytes:
        if len(self.attempts) >= self.limit:
            raise ContractError("E3_REQUEST_LIMIT")
        data = self.inner.request(operation, parameters)
        index = len(self.responses) + 1
        name = f"responses/{index:03d}-{operation}.xml"
        _write_new(self.output / name, data)
        entry = {
            "index": index,
            "target_id": self.target_id,
            "operation": operation,
            "parameters": dict(sorted(parameters.items())),
            "file": name,
            "sha256": sha256(data).hexdigest(),
            "bytes": len(data),
        }
        self.responses.append(entry)
        self.served.append({"operation": operation, "sha256": entry["sha256"]})
        return data

    def manifest(self) -> dict[str, Any]:
        return {
            "schema": ACQUISITION_SCHEMA,
            "origin": "LIVE",
            "responses": self.responses,
            "attempts": [
                {k: v for k, v in a.items() if k != "duration_seconds"} for a in self.attempts
            ],
        }


# -- autorização LIVE -------------------------------------------------------------------------

_AUTH = {
    "schema",
    "mode",
    "profile_sha256",
    "max_requests",
    "not_before",
    "not_after",
    "decided_by",
    "reference",
}


def check_authorization(
    path: Path | None, profile_sha: str, ceiling: int, now: datetime
) -> tuple[dict[str, Any], str]:
    """Recusa LIVE sem autorização válida; nada de rede acontece antes desta verificação."""
    if path is None:
        raise ContractError("E3_LIVE_NOT_AUTHORIZED")
    value = read(path)
    if set(value) != _AUTH or value["schema"] != AUTHORIZATION_SCHEMA or value["mode"] != "LIVE":
        raise ContractError("E3_LIVE_AUTHORIZATION_INVALID")
    if value["profile_sha256"] != profile_sha:
        raise ContractError("E3_LIVE_AUTHORIZATION_PROFILE_MISMATCH")
    limit = value["max_requests"]
    if type(limit) is not int or not 1 <= limit <= ceiling:
        raise ContractError("E3_LIVE_AUTHORIZATION_LIMIT")
    try:
        start = datetime.fromisoformat(value["not_before"])
        end = datetime.fromisoformat(value["not_after"])
    except (TypeError, ValueError) as error:
        raise ContractError("E3_LIVE_AUTHORIZATION_WINDOW") from error
    if start.tzinfo is None or end.tzinfo is None or not start <= now <= end:
        raise ContractError("E3_LIVE_AUTHORIZATION_WINDOW")
    return value, str(fingerprint(value))


def consume_authorization(
    state_dir: Path, authorization_sha: str, record: Mapping[str, Any]
) -> Path:
    """Consumo atômico de uso único, antes da primeira requisição, com registro auditável.

    O registro privado (estado do piloto) diz quando, para qual perfil e para qual saída a
    autorização foi consumida; permanece mesmo se a execução for interrompida depois.
    """
    directory: Path = private(state_dir) / "live-authorizations"
    directory.mkdir(mode=0o700, exist_ok=True)
    path = directory / f"{authorization_sha}.consumed.json"
    body = {"schema": AUTHORIZATION_SCHEMA, "authorization_sha256": authorization_sha, **record}
    try:
        _write_new(path, json.dumps(body, sort_keys=True).encode() + b"\n")
    except FileExistsError as error:
        raise ContractError("E3_LIVE_AUTHORIZATION_CONSUMED") from error
    return path
