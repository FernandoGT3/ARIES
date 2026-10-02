"""Ampliação determinística de prefixos dos frames S16, sem inspeção de conteúdo."""

from typing import Any

from aries.annotation.selection import STRATA
from aries.classification.contracts import object_fields
from aries.contracts import ContractError
from aries.historical_acquisition import acquisition_plan, query_for, windows
from aries.preprocessing.contracts import fingerprint


def expansion_config(data: object) -> dict[str, Any]:
    config = object_fields(data, {"strategy_version", "records_per_cell", "request_budget"})
    if config["strategy_version"] != "historical-expansion-v1":
        raise ContractError("expansion: versão desconhecida")
    if type(config["records_per_cell"]) is not int or not 4 <= config["records_per_cell"] <= 100:
        raise ContractError("expansion: prefixo inválido")
    if type(config["request_budget"]) is not int or not 1 <= config["request_budget"] <= 100:
        raise ContractError("expansion: orçamento inválido")
    return config


def expanded_origins(
    acquisition: dict[str, Any],
    config_data: object,
    deficits: dict[str, int],
    materialized: list[str],
) -> dict[str, list[dict[str, str]]]:
    config = expansion_config(config_data)
    strategy = acquisition_plan(acquisition["strategy"])
    if acquisition["strategy_sha256"] != fingerprint(strategy):
        raise ContractError("expansion: estratégia alterada")
    limit = config["records_per_cell"]
    if not strategy["pubmed"]["records_per_cell"] < limit <= strategy["pubmed"]["frame_limit"]:
        raise ContractError("expansion: aumento fora do frame histórico")
    selected: dict[str, list[dict[str, str]]] = {}
    seen = set()
    for frame in acquisition["executions"]:
        if frame["source_id"] != "pubmed" or frame["operation"] != "esearch":
            continue
        stratum = frame["sampling_stratum"]
        start, end = frame["requested_interval"]
        cell = (stratum, start, end)
        if (
            stratum not in STRATA
            or (start, end) not in windows(strategy)
            or cell in seen
            or frame["query"] != query_for(strategy, stratum, start, end)
            or frame["retstart"] != 0
            or frame["retmax"] != strategy["pubmed"]["frame_limit"]
            or frame["sort"] != strategy["pubmed"]["sort"]
        ):
            raise ContractError("expansion: frame incompatível")
        seen.add(cell)
        if frame["status"] != "succeeded":
            continue
        ids = frame["observed_ids"]
        if len(set(ids)) != len(ids) or any(
            not isinstance(i, str) or not i.isascii() or not i.isdigit() for i in ids
        ):
            raise ContractError("expansion: identidades inválidas")
        ranked = sorted(ids, key=lambda i: (fingerprint([strategy["seed"], stratum, start, i]), i))
        if frame["selected_ids"] != ranked[: strategy["pubmed"]["records_per_cell"]]:
            raise ContractError("expansion: prefixo histórico alterado")
        if deficits.get("pubmed/" + stratum, 0) <= 0:
            continue
        for pmid in ranked[:limit]:
            if pmid not in materialized:
                selected.setdefault(pmid, []).append(
                    {
                        "execution_id": frame["execution_id"],
                        "sampling_stratum": stratum,
                        "partition": start[:7],
                    }
                )
    return {
        key: sorted(value, key=lambda r: (STRATA.index(r["sampling_stratum"]), r["partition"]))
        for key, value in sorted(selected.items())
    }


def validate_expansion_record(payload: dict[str, Any], acquisition: dict[str, Any]) -> None:
    body = {k: v for k, v in payload.items() if k != "plan_sha256"}
    if (
        payload.get("schema_version") != "materialization-expansion-plan-v1"
        or payload.get("plan_sha256") != fingerprint(body)
        or payload.get("acquisition_sha256") != fingerprint(acquisition)
        or payload.get("calibration_sample") != "NOT_CREATED"
        or payload.get("origins")
        != expanded_origins(
            acquisition,
            payload["config"],
            payload["baseline_diagnostic"]["quota_deficits"],
            payload["materialized_pubmed_ids"],
        )
    ):
        raise ContractError("expansion: plano/origens alterados")
