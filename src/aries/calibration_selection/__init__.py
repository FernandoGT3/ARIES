"""S21: resultado próprio de seleção marginal; nenhum pacote/anotação científica."""

from collections import Counter, defaultdict
from dataclasses import asdict, dataclass
from typing import Any

from aries.annotation.audited import AuditedSamplerInput
from aries.annotation.selection import SOURCES, STRATA, analyze_pool, as_reference, ranking_key
from aries.calibration_capacity import diagnose, validate_design
from aries.calibration_selection.selector import ALGORITHM, Option, choose, verify_preference
from aries.classification.contracts import digest, object_fields
from aries.contracts import ContractError
from aries.preprocessing.contracts import fingerprint

SCHEMA = "calibration-selection-result-v2"
CHECKPOINT = {
    "id": "S21-human-checkpoint",
    "authorization": "EXPLICIT_USER_INSTRUCTION",
    "scope": "PRIVATE_SELECTION_ONLY_NO_PACKAGES_OR_ANNOTATION",
}


@dataclass(frozen=True)
class Problem:
    order: tuple[int, ...]
    options: tuple[Option, ...]
    policy: dict[str, Any]

    @property
    def sources(self) -> tuple[int, ...]:
        return tuple(self.policy["source_margins"][s] for s in SOURCES)

    @property
    def strata(self) -> tuple[int, ...]:
        return tuple(self.policy["acquisition_stratum_margins"][s] for s in STRATA)


def prepare(view: AuditedSamplerInput, design: object, historical_plan: object) -> Problem:
    policy = validate_design(design, historical_plan)
    eligible, metadata, roots, _ = analyze_pool(
        view.candidates, view.documents, view.raws, publication_gates=view.publication_gates
    )
    members: dict[int, list[list[str]]] = defaultdict(list)
    for i, candidate in enumerate(view.candidates):
        members[roots[i]].append(as_reference(candidate))
    identities = {root: fingerprint(sorted(refs)) for root, refs in members.items()}
    cells = {
        i: SOURCES.index(view.candidates[i].source_id) * 4
        + STRATA.index(metadata[i]["sampling_stratum"])
        for i in eligible
    }
    order = tuple(
        sorted(eligible, key=lambda i: (cells[i], ranking_key(view.candidates[i], policy["seed"])))
    )
    return Problem(order, tuple(Option(cells[i], identities[roots[i]]) for i in order), policy)


def _result(
    view: AuditedSamplerInput, problem: Problem, selected: tuple[int, ...], lineage: dict[str, Any]
) -> dict[str, Any]:
    object_fields(lineage, {"s19_frame_sha256", "s19_verdict", "s20_report_sha256", "s20_verdict"})
    digest(lineage["s19_frame_sha256"])
    digest(lineage["s20_report_sha256"])
    if lineage["s20_verdict"] != "CALIBRATION_CAPACITY_FEASIBLE" or lineage["s19_verdict"] not in {
        "ECDC_CAPACITY_UNRESOLVED",
        "ECDC_CAPACITY_SUFFICIENT",
        "ECDC_CAPACITY_INSUFFICIENT",
    }:
        raise ContractError("selection: lineage incompatível")
    rows = []
    for number, pos in enumerate(selected, 1):
        candidate = view.candidates[problem.order[pos]]
        gate = view.publication_gates[candidate.prepared.prepared_id]
        rows.append(
            {
                "selection_order": number,
                "historical_rank_position": pos + 1,
                "historical_rank_key": list(ranking_key(candidate, problem.policy["seed"])),
                "prepared": asdict(candidate.prepared),
                "source_id": candidate.source_id,
                "language": candidate.language,
                "acquisition_stratum": STRATA[problem.options[pos].cell % 4],
                "component_sha256": problem.options[pos].component,
                "candidate_sha256": fingerprint(candidate.to_mapping()),
                "raw_sha256": gate.raw_sha256,
                "publication_evidence_sha256": gate.evidence_sha256,
                "audit_item_sha256": gate.audit_item_sha256,
                "rights_sha256": fingerprint(candidate.rights.to_mapping())
                if candidate.rights is not None
                else None,
            }
        )
    counts = Counter(problem.options[p].cell for p in selected)
    matrix = {
        s: {t: counts[i * 4 + j] for j, t in enumerate(STRATA)} for i, s in enumerate(SOURCES)
    }
    payload = {
        "schema_version": SCHEMA,
        "selection_algorithm_version": ALGORITHM,
        "historical_traversal_version": "source-stratum-rank-s15-v1",
        "component_identity_version": "sha256-sorted-all-member-references-v1",
        "rights_audit_versions": ["eligibility-audit-item-v1", "eligibility-audit-item-v2"],
        "rights_policy_version": "artifact-rights-v2",
        "preserved_rights_evidence": "S17/ADR-025",
        "publication_policy_version": "publication-evidence-v1",
        "design": problem.policy,
        "design_sha256": fingerprint(problem.policy),
        "audited_view_sha256": view.view_sha256,
        "source_artifacts": sorted(view.source_artifacts),
        "base_pool_sha256": view.base_pool_sha256,
        "lineage": lineage,
        "human_checkpoint": CHECKPOINT,
        "status": "CREATED",
        "target_n": problem.policy["target_n"],
        "selected_count": len(rows),
        "calibration_sample": "CREATED",
        "achieved_source_margins": {s: sum(matrix[s].values()) for s in SOURCES},
        "achieved_acquisition_stratum_margins": {
            t: sum(matrix[s][t] for s in SOURCES) for t in STRATA
        },
        "cell_diagnostic": matrix,
        "selected_components": len({r["component_sha256"] for r in rows}),
        "selection_sha256": fingerprint(rows),
        "selected": rows,
    }
    return {**payload, "manifest_sha256": fingerprint(payload)}


def select(
    view: AuditedSamplerInput,
    design: object,
    historical_plan: object,
    lineage: dict[str, Any],
    *,
    confirm_human_checkpoint: bool = False,
) -> tuple[dict[str, Any] | None, dict[str, Any]]:
    if confirm_human_checkpoint is not True:
        raise ContractError("selection: checkpoint humano explícito obrigatório")
    problem = prepare(view, design, historical_plan)
    diagnostic = diagnose(view, design, historical_plan)  # Always selected_count=0.
    selected = choose(problem.options, problem.sources, problem.strata)
    if selected is None:
        return None, diagnostic
    result = _result(view, problem, selected, lineage)
    verify(result, view, design, historical_plan, lineage)
    return result, diagnostic


def verify(
    payload: object,
    view: AuditedSamplerInput,
    design: object,
    historical_plan: object,
    lineage: dict[str, Any],
) -> dict[str, Any]:
    """Revalidate view and submitted representatives, without invoking select/choose."""
    if not isinstance(payload, dict) or not isinstance(payload.get("selected"), list):
        raise ContractError("selection: manifesto inválido")
    problem = prepare(view, design, historical_plan)
    positions = {
        view.candidates[i].prepared.prepared_id: pos for pos, i in enumerate(problem.order)
    }
    try:
        selected = tuple(positions[row["prepared"]["prepared_id"]] for row in payload["selected"])
    except (KeyError, TypeError) as error:
        raise ContractError("selection: referência fora da vista elegível") from error
    verify_preference(problem.options, selected, problem.sources, problem.strata)
    expected = _result(view, problem, selected, lineage)
    object_fields(payload, set(expected))
    if fingerprint(payload) != fingerprint(expected):
        raise ContractError("selection: contrato/hash/evidência divergente")
    return {
        "status": "VERIFIED_LOCALLY",
        "manifest_sha256": expected["manifest_sha256"],
        "selected_count": len(selected),
        "selected_components": expected["selected_components"],
        "source_margins": expected["achieved_source_margins"],
        "acquisition_stratum_margins": expected["achieved_acquisition_stratum_margins"],
        "cell_diagnostic": expected["cell_diagnostic"],
    }
