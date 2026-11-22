"""Perfil versionado do piloto e lista de exclusão (E23 e inventário S51-A).

O perfil é uma lista fechada: cada alvo declara PMID e/ou DOI, papel (primário ou
reserva), dimensão de Saúde Única pretendida e direitos por finalidade. Campos
desconhecidos são recusados. Direitos não são inferidos de DOI, PMID ou link público:
cada alvo precisa declarar o que pode ser guardado e para quê, e o registro PubMed
(título, resumo e metadados) precisa estar inteiramente coberto antes de qualquer
consulta. Texto integral não é suportado.
"""

from __future__ import annotations

from collections.abc import Mapping
from pathlib import Path
from typing import Any

from briefing_catalog.catalog import Catalog
from briefing_catalog.identity import identity_keys, normalize_doi, normalize_pmid
from s39_p.storage import private

from aries.contracts import ContractError
from aries.preprocessing.contracts import fingerprint

from . import EXCLUSIONS_SCHEMA, PROFILE_SCHEMA

MAX_DOCUMENTS = 5
MAX_TARGETS = 8
REQUESTS_PER_TARGET = 2  # uma ESearch e uma EFetch
ROLES = ("PRIMARY", "RESERVE")
DIMENSIONS = ("HUMAN", "ANIMAL", "ENVIRONMENT", "FOOD", "TO_CONFIRM")
PURPOSES = ("STORE", "PROCESS", "DISPLAY_INTERNAL")
FIELDS = ("title", "abstract", "metadata")
# Material que uma EFetch do PubMed devolve e que o ARIE/1 guarda no RawDocument.
PUBMED_RECORD_FIELDS = frozenset(FIELDS)
RESERVE_POLICY = "ON_PRIMARY_FAILURE"
E23_SIZE = 23  # corpus congelado
S51A_SIZE = 79  # inventário S51-A

_TOP = {"schema", "profile_id", "max_documents", "reserve_policy", "rights_decision", "targets"}
_DECISION = {"reference", "decided_by", "decided_on"}
_TARGET = {"target_id", "role", "pmid", "doi", "dimension", "rationale", "rights"}
_RIGHTS = {"fields", "purposes", "full_text", "redistribute"}


def _text(value: Any, code: str) -> str:
    if not isinstance(value, str) or not value.strip() or len(value) > 500:
        raise ContractError(code)
    return value


def _rights(value: Any) -> dict[str, Any]:
    if not isinstance(value, Mapping) or set(value) != _RIGHTS:
        raise ContractError("E3_PROFILE_RIGHTS_FIELDS")
    fields, purposes = value["fields"], value["purposes"]
    if (
        not isinstance(fields, list)
        or not isinstance(purposes, list)
        or not set(fields) <= set(FIELDS)
        or not set(purposes) <= set(PURPOSES)
        or len(set(fields)) != len(fields)
        or len(set(purposes)) != len(purposes)
    ):
        raise ContractError("E3_PROFILE_RIGHTS_VALUES")
    if value["full_text"] is not False:
        # Existir DOI, PMID ou link público não implica direito sobre o texto integral.
        raise ContractError("E3_FULL_TEXT_NOT_SUPPORTED")
    if value["redistribute"] is not False:
        raise ContractError("E3_REDISTRIBUTION_NOT_SUPPORTED")
    return {
        "fields": sorted(fields),
        "purposes": sorted(purposes),
        "full_text": False,
        "redistribute": False,
    }


def rights_gap(rights: Mapping[str, Any]) -> str | None:
    """Motivo de recusa antes de qualquer consulta, ou ``None`` se o registro está coberto."""
    if not {"STORE", "PROCESS"} <= set(rights["purposes"]):
        return "PURPOSE_NOT_AUTHORIZED"
    missing = PUBMED_RECORD_FIELDS - set(rights["fields"])
    if missing:
        return "FIELD_NOT_AUTHORIZED:" + ",".join(sorted(missing))
    return None


def target_keys(target: Mapping[str, Any]) -> set[str]:
    return set(identity_keys(dois=[target["doi"]], pmids=[target["pmid"]]))


def load_profile(value: Mapping[str, Any]) -> dict[str, Any]:
    """Valida e normaliza o perfil; a forma normalizada é a que o hash vincula."""
    if not isinstance(value, Mapping) or set(value) != _TOP:
        raise ContractError("E3_PROFILE_FIELDS")
    if value["schema"] != PROFILE_SCHEMA:
        raise ContractError("E3_PROFILE_SCHEMA")
    profile_id = _text(value["profile_id"], "E3_PROFILE_ID")
    maximum = value["max_documents"]
    if type(maximum) is not int or not 1 <= maximum <= MAX_DOCUMENTS:
        raise ContractError("E3_PROFILE_LIMIT")
    if value["reserve_policy"] != RESERVE_POLICY:
        raise ContractError("E3_PROFILE_RESERVE_POLICY")
    decision = value["rights_decision"]
    if not isinstance(decision, Mapping) or set(decision) != _DECISION:
        raise ContractError("E3_PROFILE_RIGHTS_DECISION")
    decision = {k: _text(decision[k], "E3_PROFILE_RIGHTS_DECISION") for k in sorted(_DECISION)}
    targets = value["targets"]
    if not isinstance(targets, list) or not 1 <= len(targets) <= MAX_TARGETS:
        raise ContractError("E3_PROFILE_TARGETS")
    normalized: list[dict[str, Any]] = []
    ids: set[str] = set()
    keys: set[str] = set()
    for item in targets:
        if not isinstance(item, Mapping) or set(item) != _TARGET:
            raise ContractError("E3_PROFILE_TARGET_FIELDS")
        target_id = _text(item["target_id"], "E3_PROFILE_TARGET_ID")
        if item["role"] not in ROLES or item["dimension"] not in DIMENSIONS:
            raise ContractError("E3_PROFILE_TARGET_VALUES")
        pmid = normalize_pmid(item["pmid"]) if item["pmid"] is not None else None
        doi = normalize_doi(item["doi"]) if item["doi"] is not None else None
        if (item["pmid"] is not None and pmid is None) or (item["doi"] is not None and doi is None):
            raise ContractError("E3_PROFILE_IDENTIFIER_INVALID")
        if pmid is None and doi is None:
            raise ContractError("E3_PROFILE_IDENTIFIER_REQUIRED")
        target = {
            "target_id": target_id,
            "role": item["role"],
            "pmid": pmid,
            "doi": doi,
            "dimension": item["dimension"],
            "rationale": _text(item["rationale"], "E3_PROFILE_RATIONALE"),
            "rights": _rights(item["rights"]),
        }
        own = target_keys(target)
        if target_id in ids or own & keys:
            # Deduplicação dentro do piloto já no perfil: identificador repetido é recusado.
            raise ContractError("E3_PROFILE_DUPLICATE_TARGET")
        ids.add(target_id)
        keys |= own
        normalized.append(target)
    if sum(t["role"] == "PRIMARY" for t in normalized) > maximum:
        raise ContractError("E3_PROFILE_LIMIT")
    return {
        "schema": PROFILE_SCHEMA,
        "profile_id": profile_id,
        "max_documents": maximum,
        "reserve_policy": RESERVE_POLICY,
        "rights_decision": decision,
        "targets": normalized,
    }


def profile_sha256(profile: Mapping[str, Any]) -> str:
    return str(fingerprint(dict(profile)))


def max_requests(profile: Mapping[str, Any]) -> int:
    return REQUESTS_PER_TARGET * len(profile["targets"])


# -- exclusões -------------------------------------------------------------------------------


def build_exclusions(catalog_dir: Path) -> dict[str, Any]:
    """Chaves de identidade do E23 e do inventário S51-A, lidas do catálogo E1."""
    catalog_dir = private(catalog_dir)
    path = catalog_dir / "catalog.sqlite3"
    if not path.is_file():
        raise ContractError("E3_CATALOG_UNAVAILABLE")
    catalog = Catalog(path)
    imports = catalog.imports()
    if not imports:
        raise ContractError("E3_CATALOG_EMPTY")
    groups = {
        "e23": catalog.entities("E23_DOCUMENT"),
        "s51a": catalog.entities("S51A_CANDIDATE"),
    }
    if len(groups["e23"]) != E23_SIZE:
        raise ContractError("E3_CATALOG_E23_SIZE")
    if len(groups["s51a"]) != S51A_SIZE:
        raise ContractError("E3_CATALOG_S51A_SIZE")
    return load_exclusions(
        {
            "schema": EXCLUSIONS_SCHEMA,
            "catalog_import_id": imports[-1]["import_id"],
            "e23": {k: sorted(v["keys"]) for k, v in sorted(groups["e23"].items())},
            "s51a": {k: sorted(v["keys"]) for k, v in sorted(groups["s51a"].items())},
        }
    )


def load_exclusions(value: Mapping[str, Any]) -> dict[str, Any]:
    if not isinstance(value, Mapping) or set(value) != {
        "schema",
        "catalog_import_id",
        "e23",
        "s51a",
    }:
        raise ContractError("E3_EXCLUSIONS_FIELDS")
    if value["schema"] != EXCLUSIONS_SCHEMA or not isinstance(value["catalog_import_id"], str):
        raise ContractError("E3_EXCLUSIONS_SCHEMA")
    for group in ("e23", "s51a"):
        entries = value[group]
        if not isinstance(entries, Mapping) or not all(
            isinstance(k, list) and all(isinstance(x, str) for x in k) for k in entries.values()
        ):
            raise ContractError("E3_EXCLUSIONS_VALUES")
    return {k: value[k] for k in sorted(value)}


def excluded_by(keys: set[str], exclusions: Mapping[str, Any]) -> tuple[str, list[str]] | None:
    """Primeira população que já contém o documento: E23 tem precedência sobre S51-A."""
    for group, decision in (("e23", "DUPLICATE_E23"), ("s51a", "DUPLICATE_S51A_CANDIDATE")):
        matched = sorted(k for k, values in exclusions[group].items() if keys & set(values))
        if matched:
            return decision, matched
    return None
