"""Seleção determinística de pool curado; não coleta, rotula ou presume direitos."""

import calendar
import json
import re
from dataclasses import replace
from datetime import date, datetime
from email.utils import parsedate_to_datetime
from typing import Any, Mapping, Sequence

from aries.annotation.contracts import CandidateExample, CandidateManifest
from aries.annotation.publication import ELIGIBILITY_VERSION, PublicationGate
from aries.annotation.rights import RightsRecord
from aries.classification.contracts import PreparedReference, object_fields
from aries.contracts import ContractError, RawDocument, _instant, _text
from aries.preprocessing import PreparedDocument
from aries.preprocessing.contracts import fingerprint

STRATA = ("amr_enriched", "hard_negative", "random_source", "boundary")
SOURCES = ("pubmed", "ecdc_news")
START, END = date(2025, 1, 1), date(2026, 8, 31)


def publication_interval(value: str | None) -> tuple[date, date] | None:
    """Subset conservador: ISO dia, PubMed ano/mês/dia inglês e RSS RFC; sem preencher precisão."""
    if value is None:
        return None
    try:
        if re.fullmatch(r"\d{4}-\d{2}-\d{2}", value):
            instant = date.fromisoformat(value)
            return instant, instant
        match = re.fullmatch(r"(\d{4})(?: ([A-Za-z]{3}|\d{1,2})(?: (\d{1,2}))?)?", value)
        if match:
            year = int(match[1])
            if match[2] is None:
                return date(year, 1, 1), date(year, 12, 31)
            months = "Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split()
            month = int(match[2]) if match[2].isdigit() else months.index(match[2]) + 1
            if match[3]:
                instant = date(year, month, int(match[3]))
                return instant, instant
            return date(year, month, 1), date(year, month, calendar.monthrange(year, month)[1])
        parsed = parsedate_to_datetime(value)
        if parsed.tzinfo is None:
            return None
        return parsed.date(), parsed.date()  # Dia publicado no offset original, não data do evento.
    except (ValueError, TypeError, OverflowError):
        return None


def candidate_from_snapshot(
    raw: RawDocument,
    prepared: PreparedDocument,
    rights: RightsRecord,
    *,
    sampling_stratum: str,
    selection_reason: str,
    group_id: str | None = None,
    attribution: str | None = None,
) -> CandidateExample:
    if not prepared.matches_source(raw) or raw.external_id is None:
        raise ContractError("selection: lineage/identificador externo obrigatório")
    if sampling_stratum not in STRATA:
        raise ContractError("selection: estrato inválido")
    interval = publication_interval(raw.published_at_raw)
    metadata = {
        "external_id": raw.external_id,
        "canonical_url": raw.original_url,
        "publication_date": raw.published_at_raw,
        "publication_start": interval[0].isoformat() if interval else None,
        "publication_end": interval[1].isoformat() if interval else None,
        "sampling_stratum": sampling_stratum,
        "selection_order": None,
        "content_fingerprint": prepared.output_sha256,
    }
    return CandidateExample(
        example_id="item-" + prepared.prepared_id[:48],
        prepared=PreparedReference.of(prepared),
        source_id=raw.source_id,
        language=prepared.language,
        group_id=group_id,
        selection_reason=selection_reason,
        governance_status="redistributable"
        if rights.export_allowed
        else "allowed_internal"
        if rights.internal_allowed
        else "redistribution_unknown",
        governance_reference="item-rights-record" if rights.internal_allowed else None,
        attribution=attribution,
        rights=rights,
        selection_metadata=json.dumps(metadata),
    )


def selection_metadata(item: CandidateExample) -> dict[str, Any]:
    if item.selection_metadata is None:
        raise ContractError("selection: metadata obrigatória")
    data = object_fields(
        json.loads(item.selection_metadata),
        {
            "external_id",
            "canonical_url",
            "publication_date",
            "publication_start",
            "publication_end",
            "sampling_stratum",
            "selection_order",
            "content_fingerprint",
        },
    )
    _text("external_id", data["external_id"])
    _text("canonical_url", data["canonical_url"])
    if data["sampling_stratum"] not in STRATA:
        raise ContractError("selection: estrato inválido")
    interval = publication_interval(data["publication_date"])
    expected = (interval[0].isoformat(), interval[1].isoformat()) if interval else (None, None)
    if (data["publication_start"], data["publication_end"]) != expected:
        raise ContractError("selection: precisão/data divergente")
    return data


def validate_plan(data: object) -> dict[str, Any]:
    plan = object_fields(
        data,
        {
            "selection_protocol_version",
            "seed",
            "publication_start",
            "publication_end",
            "language",
            "target_sample_size",
            "quotas",
        },
    )
    expected_quotas = {
        "pubmed": dict(zip(STRATA, (13, 11, 9, 3), strict=True)),
        "ecdc_news": dict(zip(STRATA, (8, 7, 6, 3), strict=True)),
    }
    if (
        plan["selection_protocol_version"] != "calibration-selection-v1"
        or plan["publication_start"] != START.isoformat()
        or plan["publication_end"] != END.isoformat()
        or plan["language"] != "en"
        or type(plan["target_sample_size"]) is not int
        or plan["target_sample_size"] != 60
        or plan["quotas"] != expected_quotas
        or any(
            type(count) is not int for cells in plan["quotas"].values() for count in cells.values()
        )
    ):
        raise ContractError("selection: plano incompatível com S15/v1")
    _text("seed", plan["seed"])
    return plan


def analyze_pool(
    pool: Sequence[CandidateExample],
    documents: Mapping[str, PreparedDocument],
    raw_documents: Mapping[tuple[str, str], RawDocument],
    *,
    publication_gates: Mapping[str, PublicationGate] | None = None,
) -> tuple[list[int], dict[int, dict[str, Any]], list[int], dict[str, int]]:
    """Mesmos filtros/grupos S15; retorna componentes conhecidos sem inferência semântica."""
    if publication_gates is not None and set(publication_gates) != {
        item.prepared.prepared_id for item in pool
    }:
        raise ContractError("selection: evidência auditada incompleta ou extra")
    eligible = []
    excluded: dict[str, int] = {}
    seen = set()
    metadata = {}
    # União de relações conhecidas, inclusive transitivas e via itens inelegíveis.
    parent = list(range(len(pool)))

    def root(index: int) -> int:
        while parent[index] != index:
            index = parent[index]
        return index

    owners: dict[tuple[str, str], int] = {}
    for index, item in enumerate(pool):
        if item.prepared.prepared_id in seen:
            raise ContractError("selection: snapshot duplicado no pool")
        seen.add(item.prepared.prepared_id)
        document = documents.get(item.prepared.prepared_id)
        if document is None:
            raise ContractError("selection: preparado ausente")
        item.prepared.validate(document)
        if document.language != item.language:
            raise ContractError("selection: idioma divergente")
        data = selection_metadata(item)
        raw = raw_documents.get((document.source_document_id, document.source_document_version))
        if (
            raw is None
            or not document.matches_source(raw)
            or item.source_id != raw.source_id
            or data["external_id"] != raw.external_id
            or data["canonical_url"] != raw.original_url
            or data["publication_date"] != raw.published_at_raw
        ):
            raise ContractError("selection: metadata não corresponde ao raw exato")
        if data["content_fingerprint"] != document.output_sha256:
            raise ContractError("selection: conteúdo divergente")
        metadata[index] = data
        keys = [
            ("identity", item.prepared.source_document_id),
            ("external", fingerprint([item.source_id, data["external_id"]])),
        ]
        if item.group_id:
            keys.append(("group", item.group_id))
        if document.prepared_text:
            keys.append(("body", document.content_sha256 or ""))
        for key in keys:
            if key in owners:
                parent[root(index)] = root(owners[key])
            owners[key] = index
        temporal_eligible = (
            publication_gates[item.prepared.prepared_id].validate(raw, document)
            if publication_gates is not None
            else bool(
                data["publication_start"]
                and START.isoformat()
                <= data["publication_start"]
                <= data["publication_end"]
                <= END.isoformat()
            )
        )
        reason = None
        if item.source_id not in SOURCES:
            reason = "SOURCE_OUT_OF_SCOPE"
        elif item.language is None or not re.fullmatch(
            r"(?:en|eng)(?:-[A-Za-z]{2})?", item.language
        ):
            reason = "LANGUAGE_OUT_OF_SCOPE"
        elif not temporal_eligible:
            reason = "PUBLICATION_OUT_OF_SCOPE_OR_UNKNOWN"
        elif (
            item.rights is None
            or not item.rights.internal_allowed
            or item.governance_status in {"restricted", "excluded"}
        ):
            reason = "INTERNAL_RIGHTS_UNCONFIRMED"
        if reason:
            excluded[reason] = excluded.get(reason, 0) + 1
        else:
            eligible.append(index)
    return eligible, metadata, [root(index) for index in range(len(pool))], excluded


def ranking_key(item: CandidateExample, seed: str) -> tuple[str, str]:
    """Chave S15 extraída sem mudar canonicalização ou desempate."""
    return fingerprint([seed, as_reference(item)]), item.prepared.prepared_id


def rank_candidates(
    pool: Sequence[CandidateExample],
    policy: dict[str, Any],
    eligible: list[int],
    metadata: dict[int, dict[str, Any]],
    group_roots: list[int],
) -> tuple[list[int], dict[str, int]]:
    """Algoritmo greedy S15 inalterado; compartilhado por diagnóstico e seleção futura."""
    selected, groups, deficits = [], set(), {}
    # Ordem fixa das células; déficit conservador, não busca otimização oculta de quotas.
    for source in SOURCES:
        for stratum in STRATA:
            candidates = sorted(
                (
                    i
                    for i in eligible
                    if pool[i].source_id == source and metadata[i]["sampling_stratum"] == stratum
                ),
                key=lambda i: ranking_key(pool[i], policy["seed"]),
            )
            count = 0
            for index in candidates:
                if group_roots[index] in groups:
                    continue
                selected.append(index)
                groups.add(group_roots[index])
                count += 1
                if count == policy["quotas"][source][stratum]:
                    break
            if count < policy["quotas"][source][stratum]:
                deficits[f"{source}/{stratum}"] = policy["quotas"][source][stratum] - count
    return selected, deficits


def select_calibration(
    pool: Sequence[CandidateExample],
    documents: Mapping[str, PreparedDocument],
    plan: object,
    *,
    created_at: datetime,
    provenance: str,
    raw_documents: Mapping[tuple[str, str], RawDocument],
    publication_gates: Mapping[str, PublicationGate] | None = None,
    eligibility_view_sha256: str | None = None,
) -> tuple[CandidateManifest | None, dict[str, Any]]:
    """Pool/seed idênticos → mesma ordem; déficit nunca relaxa quota ou inclui fixture."""
    policy = validate_plan(plan)
    _instant("created_at", created_at)
    if provenance not in {"human", "synthetic"}:
        raise ContractError("selection: procedência obrigatória")
    if (publication_gates is None) != (eligibility_view_sha256 is None):
        raise ContractError("selection: vista/evidência auditada devem acompanhar-se")
    eligible, metadata, group_roots, excluded = analyze_pool(
        pool, documents, raw_documents, publication_gates=publication_gates
    )
    selected, deficits = rank_candidates(pool, policy, eligible, metadata, group_roots)
    pool_hash = fingerprint(
        sorted(
            [item.to_mapping() for item in pool], key=lambda item: item["prepared"]["prepared_id"]
        )
    )
    diagnostic = {
        "pool_count": len(pool),
        "eligible_count": len(eligible),
        "selected_count": len(selected),
        "deficits": deficits,
        "excluded": excluded,
        "pool_sha256": pool_hash,
        "selection_plan_sha256": fingerprint(policy),
        "status": "NOT_CREATED" if deficits else "CANDIDATE_PREPARED",
    }
    if deficits:
        return None, diagnostic
    examples = tuple(
        replace(
            pool[index],
            selection_metadata=json.dumps(
                {
                    **metadata[index],
                    "selection_order": order,
                }
            ),
        )
        for order, index in enumerate(selected, 1)
    )
    manifest = CandidateManifest(
        corpus_id="calibration-corpus",
        corpus_version="calibration-corpus-v1-candidate",
        provenance=provenance,
        examples=examples,
        target_sample_size=60,
        sampling_rationale="S15: calibração independente; pool_sha256=" + pool_hash,
        class_balance_strategy="Sem quota de labels; estratos de aquisição 35/30/25/10",
        schema_version="corpus-manifest-v3"
        if publication_gates is not None
        else "corpus-manifest-v2",
        eligibility_policy_version=ELIGIBILITY_VERSION if publication_gates is not None else None,
        eligibility_view_sha256=eligibility_view_sha256,
        selection_protocol_version=policy["selection_protocol_version"],
        selection_plan_sha256=fingerprint(policy),
        created_at=created_at,
    )
    manifest.validate(documents)
    return manifest, diagnostic


def as_reference(item: CandidateExample) -> list[str]:
    return [
        item.source_id,
        item.prepared.source_document_id,
        item.prepared.source_document_version,
        item.prepared.prepared_id,
    ]
