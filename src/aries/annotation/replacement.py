"""Reposição pré-anotação humana; preserva selecionados restantes e estrato, sem labels."""

from dataclasses import replace
from datetime import datetime
from typing import Any, Mapping, Sequence

from aries.annotation.contracts import (
    CandidateExample,
    CandidateManifest,
    HumanAnnotation,
    identifier,
)
from aries.annotation.publication import PublicationGate
from aries.annotation.selection import analyze_pool, as_reference, selection_metadata, validate_plan
from aries.contracts import ContractError, RawDocument, _instant
from aries.preprocessing import PreparedDocument
from aries.preprocessing.contracts import fingerprint

REASONS = {
    "INSUFFICIENT_RIGHTS",
    "INACCESSIBLE",
    "CORRUPT_ARTIFACT",
    "LANGUAGE_OUT_OF_SCOPE",
    "PUBLICATION_OUT_OF_SCOPE",
    "INVALID_IDENTITY",
    "PREPARATION_ERROR",
    "CONFIRMED_DUPLICATE",
}


def replace_candidates(
    manifest: CandidateManifest,
    pool: Sequence[CandidateExample],
    documents: Mapping[str, PreparedDocument],
    raws: Mapping[tuple[str, str], RawDocument],
    plan: object,
    *,
    exclusions: Mapping[str, str],
    annotations: Sequence[HumanAnnotation],
    created_at: datetime,
    corpus_version: str,
    publication_gates: Mapping[str, PublicationGate] | None = None,
    eligibility_view_sha256: str | None = None,
) -> tuple[CandidateManifest | None, dict[str, Any]]:
    policy = validate_plan(plan)
    manifest.validate(documents)
    _instant("created_at", created_at)
    identifier(corpus_version)
    if (
        manifest.schema_version not in {"corpus-manifest-v2", "corpus-manifest-v3"}
        or manifest.selection_plan_sha256 != fingerprint(policy)
        or len(manifest.examples) != 60
        or not exclusions
        or corpus_version == manifest.corpus_version
    ):
        raise ContractError("replacement: manifesto/plano/versão inválido")
    if manifest.created_at is None or created_at < manifest.created_at:
        raise ContractError("replacement: instante anterior à seleção")
    if any(row.provenance == "human" for row in annotations):
        raise ContractError("replacement: uso humano impede reposição pré-anotação")
    selected_by_id = {row.example_id: row for row in manifest.examples}
    if not set(exclusions) <= set(selected_by_id) or any(
        reason not in REASONS for reason in exclusions.values()
    ):
        raise ContractError("replacement: motivo/identidade não autorizado; label não é motivo")
    if (manifest.schema_version == "corpus-manifest-v3") != (publication_gates is not None) or (
        publication_gates is None
    ) != (eligibility_view_sha256 is None):
        raise ContractError("replacement: evidência/vista compatível obrigatória")
    eligible, metadata, components, _ = analyze_pool(
        pool, documents, raws, publication_gates=publication_gates
    )
    pool_index = {row.prepared.prepared_id: index for index, row in enumerate(pool)}
    if any(row.prepared.prepared_id not in pool_index for row in manifest.examples):
        raise ContractError("replacement: preservar referências originais no pool")
    # Excluídos permanecem no pool para preservar relações transitivas.
    blocked = {
        components[pool_index[row.prepared.prepared_id]]
        for row in manifest.examples
        if row.example_id not in exclusions
    }
    for row in manifest.examples:
        if (
            row.example_id not in exclusions
            and pool_index[row.prepared.prepared_id] not in eligible
        ):
            raise ContractError("replacement: outro selecionado também inelegível")
    excluded_refs = {selected_by_id[key].prepared.prepared_id for key in exclusions}
    if len(blocked) != len(manifest.examples) - len(exclusions):
        raise ContractError("replacement: selecionados restantes compartilham grupo")
    result, changes, deficits = [], [], []
    for original in manifest.examples:
        if original.example_id not in exclusions:
            result.append(original)
            continue
        stratum = selection_metadata(original)["sampling_stratum"]
        candidates = sorted(
            (
                index
                for index in eligible
                if pool[index].source_id == original.source_id
                and metadata[index]["sampling_stratum"] == stratum
                and pool[index].prepared.prepared_id not in excluded_refs
                and components[index] not in blocked
            ),
            key=lambda index: (
                fingerprint([policy["seed"], as_reference(pool[index])]),
                pool[index].prepared.prepared_id,
            ),
        )
        replacement = None
        if candidates:
            index = candidates[0]
            replacement = pool[index]
            blocked.add(components[index])
            import json

            replacement = replace(
                replacement,
                selection_metadata=json.dumps(
                    {
                        **metadata[index],
                        "selection_order": selection_metadata(original)["selection_order"],
                    }
                ),
            )
            result.append(replacement)
        else:
            deficits.append(original.example_id)
        changes.append(
            {
                "original_candidate": original.example_id,
                "reason": exclusions[original.example_id],
                "replacement_candidate": replacement.example_id if replacement else None,
                "source_id": original.source_id,
                "sampling_stratum": stratum,
            }
        )
    receipt = {
        "schema_version": "calibration-replacement-v1",
        "original_manifest_sha256": manifest.manifest_sha256,
        "pool_sha256": fingerprint(
            sorted(
                [row.to_mapping() for row in pool], key=lambda row: row["prepared"]["prepared_id"]
            )
        ),
        "selection_plan_sha256": fingerprint(policy),
        "selection_protocol_version": policy["selection_protocol_version"],
        "sampler_version": "calibration-sampler-v1.1",
        "created_at": created_at.isoformat(),
        "changes": changes,
        "deficits": deficits,
        "status": "NOT_CREATED" if deficits else "REPLACED",
    }
    if publication_gates is not None:
        receipt.update(
            schema_version="calibration-replacement-v2",
            eligibility_policy_version=manifest.eligibility_policy_version,
            original_eligibility_view_sha256=manifest.eligibility_view_sha256,
            eligibility_view_sha256=eligibility_view_sha256,
        )
    if deficits:
        return None, receipt
    changed = replace(
        manifest,
        corpus_version=corpus_version,
        eligibility_view_sha256=eligibility_view_sha256,
        examples=tuple(result),
        created_at=created_at,
        sampling_rationale="replacement of "
        + manifest.manifest_sha256
        + "; pool="
        + receipt["pool_sha256"],
    )
    receipt["new_manifest_sha256"] = changed.manifest_sha256
    return changed, receipt
