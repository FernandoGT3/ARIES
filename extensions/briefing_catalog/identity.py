"""Normalização conservadora de identificadores bibliográficos.

Só identificadores exatos ligam registros: DOI e PMID normalizados, URL com mudanças
mínimas (esquema e host em minúsculas, porta padrão, fragmento e barra final removidos;
consulta preservada; ``http`` e ``https`` continuam distintos). Título semelhante nunca une
registros.
"""

from __future__ import annotations

import re
from collections.abc import Iterable
from urllib.parse import urlsplit, urlunsplit

_DOI = re.compile(r"10\.\d{4,9}/\S+")
_PMID = re.compile(r"[1-9]\d{0,8}")
_DOI_PREFIXES = (
    "https://doi.org/",
    "http://doi.org/",
    "https://dx.doi.org/",
    "http://dx.doi.org/",
    "doi:",
)
_DEFAULT_PORTS = {"http": 80, "https": 443}


def normalize_doi(value: object) -> str | None:
    if not isinstance(value, str):
        return None
    text = value.strip().lower()
    for prefix in _DOI_PREFIXES:
        if text.startswith(prefix):
            text = text[len(prefix) :]
    return text if _DOI.fullmatch(text) else None


def normalize_pmid(value: object) -> str | None:
    text = (
        str(value).strip() if isinstance(value, (str, int)) and not isinstance(value, bool) else ""
    )
    return text if _PMID.fullmatch(text) else None


def normalize_url(value: object) -> str | None:
    if not isinstance(value, str) or not value.strip() or any(c.isspace() for c in value.strip()):
        return None
    try:
        parts = urlsplit(value.strip())
        port = parts.port
    except ValueError:
        return None
    scheme = parts.scheme.lower()
    if scheme not in _DEFAULT_PORTS or not parts.hostname or parts.username or parts.password:
        return None
    host = parts.hostname.lower()
    netloc = host if port in (None, _DEFAULT_PORTS[scheme]) else f"{host}:{port}"
    path = parts.path or "/"
    if len(path) > 1:
        path = path.rstrip("/") or "/"
    return urlunsplit((scheme, netloc, path, parts.query, ""))


def identity_keys(
    *, dois: Iterable[object] = (), pmids: Iterable[object] = (), urls: Iterable[object] = ()
) -> set[str]:
    """Chaves ``doi:``, ``pmid:`` e ``url:`` normalizadas; valores inválidos são ignorados."""
    keys = {f"doi:{d}" for d in map(normalize_doi, dois) if d}
    keys |= {f"pmid:{p}" for p in map(normalize_pmid, pmids) if p}
    keys |= {f"url:{u}" for u in map(normalize_url, urls) if u}
    return keys


def alias_keys(aliases: Iterable[object]) -> set[str]:
    """Converte aliases ``tipo:valor`` (formato do E23 e do inventário) em chaves normalizadas."""
    dois: list[str] = []
    pmids: list[str] = []
    urls: list[str] = []
    for alias in aliases:
        if not isinstance(alias, str) or ":" not in alias:
            continue
        kind, value = alias.split(":", 1)
        {"doi": dois, "pmid": pmids, "url": urls}.get(kind, []).append(value)
    return identity_keys(dois=dois, pmids=pmids, urls=urls)
