"""D3-F1 — URL original do documento no detalhe S51, fora da assinatura A09-P2.

As projeções ``presentation``/``c1v2``/``comparison`` integram a identidade de software
gravada nos manifestos A09-P2; alterá-las bloquearia a reabertura do registro histórico.
Este enriquecimento isolado atua depois da projeção, no servidor:

- só para detalhes já ``DISPLAYABLE``;
- reabre o corpus pelo validador canônico e confere o hash esperado;
- localiza o documento entre os selecionados e confere a identidade preparada
  (``candidate_id``, ``document_id``, versão, ``prepared_id`` e ``prepared_sha256``);
- reavalia o direito de exibição corrente pela mesma regra da projeção;
- acrescenta ``identity.original_url`` só quando o valor gravado no corpus é uma URL
  http(s) absoluta, sem credenciais nem caracteres de controle, e devolve o valor
  gravado sem completar, reconstruir ou consultar nada.

Em qualquer outro caso o detalhe volta inalterado (campo omitido).
"""

from __future__ import annotations

import importlib
from copy import deepcopy
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable
from urllib.parse import urlsplit

from demo.s51.presentation import _checked, display_state

from aries.contracts import ContractError
from aries.preprocessing.contracts import fingerprint

MAX_URL = 2048


def safe_url(value: Any) -> str | None:
    """URL http(s) absoluta e sem credenciais, exatamente como gravada; senão ``None``."""
    if not isinstance(value, str) or not value or len(value) > MAX_URL:
        return None
    if any(ord(char) <= 32 or ord(char) == 127 for char in value):
        return None
    try:
        parts = urlsplit(value)
        hostname = parts.hostname
    except ValueError:
        return None
    if parts.scheme not in {"http", "https"} or not hostname:
        return None
    if parts.username is not None or parts.password is not None:
        return None
    return value


class SourceLinks:
    """Enriquece detalhes S51 com a URL original, reabrindo o corpus a cada consulta."""

    def __init__(
        self,
        corpus: Path,
        corpus_sha256: str,
        *,
        clock: Callable[[], datetime] | None = None,
    ) -> None:
        self.corpus = _checked(corpus)
        self.expected = corpus_sha256
        self.clock = clock or (lambda: datetime.now(timezone.utc))

    def _source(self, identity: dict[str, Any]) -> dict[str, Any] | None:
        corpus = importlib.import_module("s51_a.corpus").reopen(self.corpus)
        if fingerprint(corpus) != self.expected:
            raise ContractError("S51_CORPUS_IDENTITY_MISMATCH")
        selected = set(corpus["report"]["selected"])
        rows = [
            row
            for row in corpus["request"]["candidates"]
            if row["candidate"]["example_id"] == identity.get("candidate_id")
            and row["candidate"]["example_id"] in selected
        ]
        if len(rows) != 1:
            return None
        from aries.preprocessing import PreparedDocument

        prepared = PreparedDocument.from_mapping(rows[0]["prepared"])
        binding = (
            prepared.source_document_id,
            prepared.source_document_version,
            prepared.prepared_id,
            prepared.output_sha256,
        )
        expected = (
            identity.get("document_id"),
            identity.get("document_version"),
            identity.get("prepared_id"),
            identity.get("prepared_sha256"),
        )
        return rows[0] if binding == expected else None

    def enrich(self, detail: dict[str, Any]) -> dict[str, Any]:
        document = detail.get("document")
        if not isinstance(document, dict):
            return detail
        identity, display = document.get("identity"), document.get("display")
        if not isinstance(identity, dict) or not isinstance(display, dict):
            return detail
        if display.get("state") != "DISPLAYABLE":
            return detail
        source = self._source(identity)
        if source is None:
            return detail
        state, _ = display_state(source, self.clock())
        url = safe_url(source["raw"].get("original_url"))
        if state != "DISPLAYABLE" or url is None:
            return detail
        enriched = deepcopy(detail)
        enriched["document"]["identity"]["original_url"] = url
        return enriched
