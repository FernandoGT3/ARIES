"""S20: margens prospectivas e diagnóstico offline, separado da seleção científica."""

from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

from aries.annotation.audited import AuditedSamplerInput
from aries.annotation.publication import ELIGIBILITY_VERSION
from aries.annotation.selection import END, SOURCES, START, STRATA, analyze_pool, validate_plan
from aries.calibration_capacity.solver import ALGORITHM, ORDERING, solve
from aries.classification.contracts import object_fields
from aries.contracts import ContractError
from aries.ecdc_capacity.workflow import audited_capacity_view, capacity_report
from aries.preprocessing.contracts import fingerprint

HISTORICAL_PLAN_SHA256 = "7016ec57a72f97a0bfa46a757563bf0ea4234a17845853eca71e40eef3eedb61"


def validate_design(data: object, historical_plan: object) -> dict[str, Any]:
    """Only the explicitly authorized S20 design; old plan remains a lineage input."""
    plan = validate_plan(historical_plan)
    expected = {
        "schema_version": "calibration-design-v2",
        "target_n": 60,
        "source_margins": dict(zip(SOURCES, (36, 24), strict=True)),
        "acquisition_stratum_margins": dict(zip(STRATA, (21, 18, 15, 6), strict=True)),
        "seed": "aries-calibration-v1",
        "ranking_version": "sha256-seed-reference-v1",
        "historical_selection_plan_sha256": HISTORICAL_PLAN_SHA256,
        "publication_start": START.isoformat(),
        "publication_end": END.isoformat(),
        "language": "en",
        "geographic_filter": None,
        "grouping_policy_version": "known-transitive-components-v1",
        "acquisition_precedence_version": "acquisition-precedence-v1",
        "acquisition_precedence": list(STRATA),
        "eligibility_policy_version": ELIGIBILITY_VERSION,
        "audited_view_version": "audited-sampler-input-v1",
        "feasibility_algorithm_version": ALGORITHM,
        "solver_ordering_version": ORDERING,
    }
    design = object_fields(data, set(expected))
    # Fingerprints distinguish e.g. int 60 from float 60.0 / bool from int.
    if fingerprint(design) != fingerprint(expected) or fingerprint(plan) != HISTORICAL_PLAN_SHA256:
        raise ContractError("feasibility: desenho/linhagem incompatível com decisão S20")
    return expected


def _matrix(counts: tuple[int, ...]) -> dict[str, dict[str, int]]:
    return {
        source: {stratum: counts[i * 4 + j] for j, stratum in enumerate(STRATA)}
        for i, source in enumerate(SOURCES)
    }


def _margins(counts: tuple[int, ...]) -> dict[str, dict[str, int]]:
    return {
        "source": {s: sum(counts[i * 4 : i * 4 + 4]) for i, s in enumerate(SOURCES)},
        "acquisition_stratum": {s: counts[j] + counts[j + 4] for j, s in enumerate(STRATA)},
    }


def diagnose(view: AuditedSamplerInput, design: object, historical_plan: object) -> dict[str, Any]:
    """In-memory validated view → aggregate proof; use report() to validate disk lineage."""
    policy = validate_design(design, historical_plan)
    eligible, metadata, roots, excluded = analyze_pool(
        view.candidates, view.documents, view.raws, publication_gates=view.publication_gates
    )
    options: dict[int, set[int]] = defaultdict(set)
    cells: Counter[int] = Counter()
    for i in eligible:
        cell = SOURCES.index(view.candidates[i].source_id) * 4 + STRATA.index(
            metadata[i]["sampling_stratum"]
        )
        cells[cell] += 1
        options[roots[i]].add(cell)
    components = tuple(frozenset(c) for c in options.values())
    sources = tuple(policy["source_margins"][s] for s in SOURCES)
    strata = tuple(policy["acquisition_stratum_margins"][s] for s in STRATA)
    proof = solve(components, sources, strata)
    witness = proof.witness_counts
    feasible = witness is not None
    margins = _margins(witness) if witness is not None else None
    if margins is not None and (
        margins["source"] != policy["source_margins"]
        or margins["acquisition_stratum"] != policy["acquisition_stratum_margins"]
    ):
        raise ContractError("feasibility: testemunho diverge das margens")
    component_margins = {
        "source": {
            s: sum(any(c // 4 == i for c in g) for g in components) for i, s in enumerate(SOURCES)
        },
        "acquisition_stratum": {
            s: sum(any(c % 4 == j for c in g) for g in components) for j, s in enumerate(STRATA)
        },
    }
    reasons = []
    if not feasible:
        if len(components) < policy["target_n"]:
            reasons.append(
                {
                    "code": "TOTAL_COMPONENT_SHORTFALL",
                    "required": policy["target_n"],
                    "available": len(components),
                }
            )
        for family, required in (
            ("source", policy["source_margins"]),
            ("acquisition_stratum", policy["acquisition_stratum_margins"]),
        ):
            for name, count in required.items():
                available = component_margins[family][name]
                if available < count:
                    reasons.append(
                        {
                            "code": "MARGIN_COMPONENT_SHORTFALL",
                            "family": family,
                            "margin": name,
                            "required": count,
                            "available": available,
                        }
                    )
        if not reasons:
            reasons.append(
                {
                    "code": "NO_JOINT_MARGIN_ASSIGNMENT_UNDER_GROUPING",
                    "evidence": "EXACT_SEARCH_EXHAUSTED",
                }
            )
    return {
        "schema_version": "calibration-feasibility-report-v1",
        "design": policy,
        "design_sha256": fingerprint(policy),
        "audited_view_sha256": view.view_sha256,
        "status": "complete",
        "verdict": "CALIBRATION_CAPACITY_FEASIBLE"
        if feasible
        else "CALIBRATION_CAPACITY_INFEASIBLE",
        "feasible": feasible,
        "pool_materialized": len(view.candidates),
        "pool_eligible": len(eligible),
        "eligible_by_cell": _matrix(tuple(cells[i] for i in range(8))),
        "eligible_margins": _margins(tuple(cells[i] for i in range(8))),
        "excluded_first_reason": dict(sorted(excluded.items())),
        "group_constraints": {
            "max_per_component": 1,
            "known_components_all": len(set(roots)),
            "eligible_components": len(components),
            "multicell_components": sum(len(c) > 1 for c in components),
            "component_margin_upper_bounds": component_margins,
        },
        "states_examined": proof.states_examined,
        "witness_cell_counts": _matrix(witness) if witness is not None else None,
        "witness_margins": margins,
        "infeasibility_reasons": reasons,
        "ready_to_select_n60": "YES" if feasible else "NO",
        "readiness_scope": "DESIGN_CAPACITY_ONLY",
        "calibration_sample": "NOT_CREATED",
        "selected_count": 0,
        "human_checkpoint_required": True,
    }


def report(
    base: Path, audits: list[Path], run: Path, design: object, historical_plan: object
) -> dict[str, Any]:
    validate_design(design, historical_plan)
    view, frame, summary = audited_capacity_view(base, audits, run, historical_plan)
    previous = capacity_report(view, frame, summary, historical_plan)
    result = diagnose(view, design, historical_plan)
    result["s19_diagnostic"] = {
        "verdict": previous["verdict"],
        "frame_sha256": previous["frame_sha256"],
        "ready_to_select": previous["ready_to_select"],
        "capacity_under_sampler": previous["sampler_diagnostic"]["capacity_under_sampler"],
        "quota_deficits": previous["sampler_diagnostic"]["quota_deficits"],
    }
    return result
