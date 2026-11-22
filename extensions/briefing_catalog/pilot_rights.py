"""E3-D2 — política privada de exibição dos documentos do piloto, consultada na leitura.

Arquivo JSON privado (``aries-pilot-display-rights-v1``) com decisões em ordem de registro;
a última decisão de cada documento vale, e as anteriores ficam como trilha de auditoria. Uma
decisão só torna o documento exibível se:

- está ``ACTIVE`` e dentro da janela (``valid_from`` ≤ agora < ``valid_until``, quando houver);
- aponta para o mesmo documento, versão e ``content_sha256`` da população;
- tem finalidade ``DISPLAY_INTERNAL`` e escopo dentro de título, resumo e metadados;
- repete o fundamento registrado na execução, que também autorizou ``DISPLAY_INTERNAL``.

O perfil histórico sozinho nunca torna um documento exibível: sem arquivo, sem decisão ou com
qualquer divergência, o estado é não exibível (falha fechada). Nenhuma permissão nova é criada.
"""

from __future__ import annotations

import json
from collections.abc import Mapping
from datetime import datetime
from pathlib import Path
from typing import Any

from s39_p.storage import private

from aries.contracts import ContractError

SCHEMA = "aries-pilot-display-rights-v1"
PURPOSE = "DISPLAY_INTERNAL"
SCOPE = frozenset({"title", "abstract", "metadata"})
STATUSES = ("ACTIVE", "REVOKED")
DISPLAYABLE = "DISPLAYABLE"
_DECISION = {
    "decision_id",
    "pilot_id",
    "document_id",
    "document_version",
    "content_sha256",
    "status",
    "purpose",
    "scope",
    "basis",
    "valid_from",
    "valid_until",
    "decided_by",
    "decided_on",
    "recorded_at",
    "reason",
}


def _time(value: Any, code: str) -> datetime:
    try:
        parsed = datetime.fromisoformat(value)
    except (TypeError, ValueError) as error:
        raise ContractError(code) from error
    if parsed.tzinfo is None:
        raise ContractError(code)
    return parsed


def load(path: Path | None) -> dict[str, Any]:
    """Lê e valida a forma do arquivo; qualquer defeito invalida a política inteira."""
    if path is None:
        raise ContractError("PILOT_RIGHTS_MISSING")
    path = private(path)
    try:
        if not path.is_file() or path.stat().st_size > 262_144:
            raise ContractError("PILOT_RIGHTS_MISSING")
        value = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as error:
        raise ContractError("PILOT_RIGHTS_INVALID") from error
    if (
        not isinstance(value, dict)
        or set(value) != {"schema", "population_sha256", "decisions"}
        or value["schema"] != SCHEMA
        or not isinstance(value["decisions"], list)
    ):
        raise ContractError("PILOT_RIGHTS_INVALID")
    seen, last = set(), None
    for item in value["decisions"]:
        if not isinstance(item, dict) or set(item) != _DECISION:
            raise ContractError("PILOT_RIGHTS_DECISION_FIELDS")
        if item["decision_id"] in seen or item["status"] not in STATUSES:
            raise ContractError("PILOT_RIGHTS_DECISION_VALUES")
        seen.add(item["decision_id"])
        recorded = _time(item["recorded_at"], "PILOT_RIGHTS_DECISION_TIME")
        _time(item["valid_from"], "PILOT_RIGHTS_DECISION_TIME")
        if item["valid_until"] is not None:
            _time(item["valid_until"], "PILOT_RIGHTS_DECISION_TIME")
        if last is not None and recorded < last:
            # Trilha de auditoria em ordem de registro: reordenar é adulteração.
            raise ContractError("PILOT_RIGHTS_ORDER")
        last = recorded
    return value


def latest(policy: Mapping[str, Any]) -> dict[str, dict[str, Any]]:
    current: dict[str, dict[str, Any]] = {}
    for item in policy["decisions"]:
        current[item["pilot_id"]] = item
    return current


def state(decision: Mapping[str, Any] | None, document: Mapping[str, Any], now: datetime) -> str:
    """Estado de exibição de um documento da população; só ``DISPLAYABLE`` exibe."""
    if decision is None:
        return "NO_DECISION"
    if decision["status"] == "REVOKED":
        return "REVOKED"
    if _time(decision["valid_from"], "PILOT_RIGHTS_DECISION_TIME") > now:
        return "NOT_YET_VALID"
    if decision["valid_until"] is not None and now >= _time(
        decision["valid_until"], "PILOT_RIGHTS_DECISION_TIME"
    ):
        return "EXPIRED"
    item = document["document"]
    if (
        decision["document_id"] != item["document_id"]
        or decision["document_version"] != item["document_version"]
        or decision["content_sha256"] != item["content_sha256"]
    ):
        return "IDENTITY_MISMATCH"
    rights = document["rights"]
    scope = set(decision["scope"]) if isinstance(decision["scope"], list) else None
    if (
        decision["purpose"] != PURPOSE
        or PURPOSE not in rights["purposes"]
        or scope is None
        or not scope
        or not scope <= SCOPE
        or not scope <= set(rights["material"])
        or rights["full_text"] is not False
        or rights["redistribute"] is not False
    ):
        return "SCOPE_INVALID"
    if decision["basis"] != rights["reference"]:
        return "BASIS_MISMATCH"
    return DISPLAYABLE


def initial(
    population: Mapping[str, Any], population_sha256: str, recorded_at: datetime
) -> dict[str, Any]:
    """Política inicial com a decisão de direitos já registrada na execução, sem ampliá-la.

    Cada documento recebe uma decisão ``ACTIVE`` com o fundamento, o escopo (título, resumo e
    metadados) e a data de decisão da própria execução, sem prazo, porque o fundamento não
    declara prazo. Documentos cuja execução não autorizou ``DISPLAY_INTERNAL`` ficam de fora.
    """
    decision = population["run"]["rights_decision"]
    decisions = []
    for d in population["documents"]:
        rights = d["rights"]
        if PURPOSE not in rights["purposes"]:
            continue
        decisions.append(
            {
                "decision_id": f"{d['pilot_id']}:display:1",
                "pilot_id": d["pilot_id"],
                **{
                    k: d["document"][k]
                    for k in ("document_id", "document_version", "content_sha256")
                },
                "status": "ACTIVE",
                "purpose": PURPOSE,
                "scope": sorted(SCOPE & set(rights["material"])),
                "basis": rights["reference"],
                "valid_from": f"{decision['decided_on']}T00:00:00+00:00",
                "valid_until": None,
                "decided_by": decision["decided_by"],
                "decided_on": decision["decided_on"],
                "recorded_at": recorded_at.isoformat(),
                "reason": "Exibição interna autorizada pela decisão de direitos do piloto E3-B",
            }
        )
    return {"schema": SCHEMA, "population_sha256": population_sha256, "decisions": decisions}
