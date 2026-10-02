"""Adapter da vista auditada para o sampler; diagnóstico sem manifesto selecionado."""

from collections import Counter
from dataclasses import dataclass, replace
from pathlib import Path
from typing import Any

from aries.annotation.contracts import CandidateExample, CandidateManifest
from aries.annotation.publication import ELIGIBILITY_VERSION, PublicationGate
from aries.annotation.selection import (
    STRATA,
    analyze_pool,
    rank_candidates,
    select_calibration,
    validate_plan,
)
from aries.classification.corpus import read_json
from aries.contracts import ContractError, RawDocument
from aries.historical_cli import load_pool
from aries.historical_pool import ContentPermission, make_candidate
from aries.preprocessing import PreparedDocument
from aries.preprocessing.contracts import fingerprint
from aries.reaudit.report import build_report, load_items


@dataclass(frozen=True)
class AuditedSamplerInput:
    candidates: tuple[CandidateExample, ...]
    documents: dict[str, PreparedDocument]
    raws: dict[tuple[str, str], RawDocument]
    publication_gates: dict[str, PublicationGate]
    source_artifacts: tuple[str, ...]
    base_pool_sha256: str
    rows: tuple[dict[str, Any], ...]

    def to_mapping(self) -> dict[str, Any]:
        payload = {
            "schema_version": "audited-sampler-input-v1",
            "eligibility_policy_version": ELIGIBILITY_VERSION,
            "base_pool_sha256": self.base_pool_sha256,
            "source_artifacts": sorted(self.source_artifacts),
            "candidate_sha256": [
                fingerprint(item.to_mapping())
                for item in sorted(self.candidates, key=lambda c: c.prepared.prepared_id)
            ],
            "evidence": {
                key: gate.evidence_sha256 for key, gate in sorted(self.publication_gates.items())
            },
            "calibration_sample": "NOT_CREATED",
        }
        return {**payload, "view_sha256": fingerprint(payload)}

    @property
    def view_sha256(self) -> str:
        return str(self.to_mapping()["view_sha256"])

    def diagnose(self, plan: object) -> dict[str, Any]:
        policy = validate_plan(plan)
        eligible, metadata, groups, excluded = analyze_pool(
            self.candidates, self.documents, self.raws, publication_gates=self.publication_gates
        )
        possible, deficits = rank_candidates(self.candidates, policy, eligible, metadata, groups)
        cells = Counter(
            self.candidates[i].source_id + "/" + metadata[i]["sampling_stratum"] for i in eligible
        )
        return {
            "schema_version": "audited-sampler-diagnostic-v1",
            "eligibility_policy_version": ELIGIBILITY_VERSION,
            "view_sha256": self.view_sha256,
            "selection_plan_sha256": fingerprint(policy),
            "sampler_algorithm": "calibration-sampler-v1.1",
            "pool_count": len(self.candidates),
            "eligible_count": len(eligible),
            "eligible_by_cell": dict(cells),
            "known_groups": len(set(groups)),
            "capacity_under_sampler": len(possible),
            "quota_deficits": deficits,
            "excluded_first_reason": excluded,
            "ready_to_select": not deficits and len(possible) == policy["target_sample_size"],
            "calibration_sample": "NOT_CREATED",
            "selected_count": 0,
        }

    def select(
        self, plan: object, **kwargs: Any
    ) -> tuple[CandidateManifest | None, dict[str, Any]]:
        """API para checkpoint futuro; S18 só a exercita com fixtures sintéticas."""
        return select_calibration(
            self.candidates,
            self.documents,
            plan,
            raw_documents=self.raws,
            publication_gates=self.publication_gates,
            eligibility_view_sha256=self.view_sha256,
            **kwargs,
        )


def load_audited_input(base: Path, directories: list[Path], plan: object) -> AuditedSamplerInput:
    # Validação conjunta preserva identidades S16 e rejeita versões correntes ambíguas.
    build_report(base, directories, plan)
    pool, base_raws, _, _ = load_pool(base)
    legacy_groups = {
        (
            base_raws[
                (
                    e.candidate.prepared.source_document_id,
                    e.candidate.prepared.source_document_version,
                )
            ].source_id,
            base_raws[
                (
                    e.candidate.prepared.source_document_id,
                    e.candidate.prepared.source_document_version,
                )
            ].external_id,
        ): e.candidate.group_id
        for e in pool.entries
    }
    indexes = {fingerprint(read_json(d / "index.json")): d for d in directories}
    for directory in directories:
        if "expansion_plan_sha256" in read_json(directory / "index.json"):
            expansion = read_json(directory / "expansion-plan.json")
            keys = expansion["baseline_source_artifacts"]
            if (
                not keys
                or len(set(keys)) != len(keys)
                or not set(keys) <= set(indexes)
                or directory in [indexes[k] for k in keys]
            ):
                raise ContractError("audited: baseline da expansão ausente/cíclico")
            # Subconjunto estritamente menor: verifica a evidência da priorização prospectiva.
            baseline = load_audited_input(base, [indexes[k] for k in keys], plan)
            if (
                expansion["baseline_view_sha256"] != baseline.view_sha256
                or expansion["baseline_diagnostic"] != baseline.diagnose(plan)
                or expansion["materialized_pubmed_ids"]
                != sorted(r["external_id"] for r in baseline.rows if r["source_id"] == "pubmed")
            ):
                raise ContractError("audited: baseline/deficits da expansão divergentes")
    candidates, rows, source_artifacts = [], [], []
    documents: dict[str, PreparedDocument] = {}
    raws: dict[tuple[str, str], RawDocument] = {}
    gates = {}
    for directory in directories:
        loaded, index = load_items(directory, pool.pool_sha256)
        source_artifacts.append(fingerprint(index))
        for row in loaded:
            raw = RawDocument.from_mapping(row["raw"])
            prepared = PreparedDocument.from_mapping(row["prepared"])
            permission = ContentPermission.from_mapping(row["permission"])
            strata = {origin["sampling_stratum"] for origin in row["origins"]}
            stratum = next(s for s in STRATA if s in strata)
            candidate = make_candidate(
                raw,
                prepared,
                observed_sha256=permission.observed_sha256,
                permission=permission,
                stratum=stratum,
            )
            old_group = legacy_groups.get((raw.source_id, raw.external_id))
            if old_group and row["group_id"] and old_group != row["group_id"]:
                raise ContractError("audited: mudança de grupo requer reconciliação explícita")
            candidate = replace(
                candidate,
                group_id=old_group or row["group_id"],
                selection_reason="audited-eligibility-v1; acquisition stratum is not a label",
            )
            receipt_id = row["temporal"].get("receipt_id")
            receipt = (
                read_json(directory / "receipts" / (receipt_id + ".json")) if receipt_id else {}
            )
            gate = PublicationGate.from_audit(row, receipt)
            gate.validate(raw, prepared)
            rows.append(row)
            candidates.append(candidate)
            documents[prepared.prepared_id] = prepared
            raws[(raw.document_id, raw.document_version)] = raw
            gates[prepared.prepared_id] = gate
    return AuditedSamplerInput(
        tuple(sorted(candidates, key=lambda c: c.prepared.prepared_id)),
        documents,
        raws,
        gates,
        tuple(sorted(source_artifacts)),
        pool.pool_sha256,
        tuple(sorted(rows, key=lambda row: (row["source_id"], row["external_id"]))),
    )


def validate_audited_input(
    payload: object, base: Path, directories: list[Path], plan: object
) -> AuditedSamplerInput:
    result = load_audited_input(base, directories, plan)
    if payload != result.to_mapping():
        raise ContractError("audited: vista/artefatos alterados")
    return result


def audited_report(
    base: Path, directories: list[Path], plan: object
) -> tuple[dict[str, Any], AuditedSamplerInput]:
    view = load_audited_input(base, directories, plan)
    report = build_report(base, directories, plan)
    diagnostic = view.diagnose(plan)
    if report["population"]["ELIGIBLE"]["total"] != diagnostic["eligible_count"]:
        raise ContractError("audited: gates divergentes entre funil e sampler")
    report.update(
        schema_version="eligibility-funnel-v2",
        eligibility_policy_version=ELIGIBILITY_VERSION,
        sampler_diagnostic=diagnostic,
        quota_deficits=diagnostic["quota_deficits"],
        ready_to_select=diagnostic["ready_to_select"],
    )
    return report, view
