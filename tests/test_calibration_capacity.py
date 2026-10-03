"""S20 SYNTHETIC / ENGINEERING ONLY. Sem dados, labels ou seleção humanos."""

import itertools
import json
import random
from dataclasses import replace
from pathlib import Path

import pytest
import test_ecdc_capacity as historical_capacity_tests
from test_annotation import NOW
from test_ecdc_capacity import CONFIG, send_source
from test_governed_expansion import synthetic_view
from test_scientific_calibration import PLAN, rights

from aries.annotation.publication import PublicationGate
from aries.annotation.selection import SOURCES, STRATA, candidate_from_snapshot, selection_metadata
from aries.calibration_capacity import diagnose, report, validate_design
from aries.calibration_capacity.__main__ import main
from aries.calibration_capacity.solver import solve
from aries.classification.contracts import PreparedReference
from aries.classification.corpus import read_json
from aries.contracts import ContractError
from aries.ecdc_capacity.workflow import acquire, audited_capacity_view
from aries.preprocessing import Preprocessor
from aries.preprocessing.contracts import fingerprint, raw_fingerprint
from aries.reaudit.http import OfficialClient

baseline = historical_capacity_tests.baseline

DESIGN = read_json(Path(__file__).parents[1] / "config/calibration-design-v2.json")


def marginal_view():
    view = synthetic_view()
    # Different from S15, intentionally not the real pool's observed composition.
    counts = {"pubmed": (21, 3, 6, 6), "ecdc_news": (0, 15, 9, 0)}
    labels = {
        source: iter(s for s, n in zip(STRATA, ns, strict=True) for _ in range(n))
        for source, ns in counts.items()
    }
    return replace(
        view,
        candidates=tuple(
            replace(
                c,
                selection_metadata=json.dumps(
                    {**selection_metadata(c), "sampling_stratum": next(labels[c.source_id])}
                ),
            )
            for c in view.candidates
        ),
    )


def brute_witnesses(components, sources, strata):
    witnesses = set()
    for choices in itertools.product(*(tuple(sorted(c)) + (None,) for c in components)):
        counts = tuple(choices.count(i) for i in range(8))
        if (
            tuple(sum(counts[i * 4 : i * 4 + 4]) for i in range(2)) == sources
            and tuple(counts[j] + counts[j + 4] for j in range(4)) == strata
        ):
            witnesses.add(counts)
    return witnesses


def test_exact_against_exhaustive_small_instances():
    cells = (0, 1, 4, 5)
    options = [frozenset(cells[i] for i in range(4) if mask & (1 << i)) for mask in range(1, 16)]
    for components in itertools.combinations_with_replacement(options, 2):
        for p, a in itertools.product(range(3), repeat=2):
            sources, strata = (p, 2 - p), (a, 2 - a, 0, 0)
            witnesses = brute_witnesses(components, sources, strata)
            proof = solve(components, sources, strata)
            assert (proof.witness_counts is not None) == bool(witnesses)
            if witnesses:
                assert proof.witness_counts in witnesses


def test_exact_against_seeded_bruteforce_and_permutations():
    rng = random.Random(2020)
    for _ in range(160):
        components = [
            frozenset(rng.sample(range(8), rng.randint(1, 3))) for _ in range(rng.randint(0, 6))
        ]
        target = rng.randint(0, 5)
        p = rng.randint(0, target)
        strata = [0] * 4
        for _ in range(target):
            strata[rng.randrange(4)] += 1
        witnesses = brute_witnesses(components, (p, target - p), tuple(strata))
        proof = solve(components, (p, target - p), tuple(strata))
        assert (proof.witness_counts is not None) == bool(witnesses)
        if witnesses:
            assert proof.witness_counts in witnesses
        rng.shuffle(components)
        assert solve(components, (p, target - p), tuple(strata)) == proof


def test_joint_group_constraints_not_marginal_shortfall():
    # Every marginal bound passes, but compatible pairs are inside a single group.
    components = [frozenset((0, 5)), frozenset((1, 4))]
    assert solve(components, (1, 1), (1, 1, 0, 0)).witness_counts is None
    # A greedy first choice (cell 0) blocks a solution; exact search must try cell 5.
    proof = solve([frozenset((0, 5)), frozenset((0,))], (1, 1), (1, 1, 0, 0))
    assert proof.witness_counts == (1, 0, 0, 0, 0, 1, 0, 0)


@pytest.mark.parametrize(
    "components,sources,strata",
    [
        ([frozenset()], (1, 0), (1, 0, 0, 0)),
        ([frozenset((8,))], (1, 0), (1, 0, 0, 0)),
        ([], (True, 0), (1, 0, 0, 0)),
        ([], (1, 0), (0, 0, 0, 0)),
        ([], (1, -1), (0, 0, 0, 0)),
    ],
)
def test_invalid_solver_input_is_error_not_infeasible(components, sources, strata):
    with pytest.raises(ContractError):
        solve(components, sources, strata)


def test_simultaneous_margins_and_zero_ecdc_amr_are_feasible_without_selection(
    monkeypatch, tmp_path
):
    def forbidden(*args, **kwargs):
        raise AssertionError("selection/export/classification invoked")

    for name in (
        "aries.annotation.audited.select_calibration",
        "aries.annotation.audited.AuditedSamplerInput.select",
        "aries.annotation.workflow.export_package",
        "aries.annotation.workflow.freeze_corpus",
        "aries.classification.baseline.RuleBaselineClassifier.classify",
    ):
        monkeypatch.setattr(name, forbidden)
    view = marginal_view()
    before = view.to_mapping()
    historical = view.diagnose(PLAN)
    result = diagnose(view, DESIGN, PLAN)
    assert historical["ready_to_select"] is False
    assert historical["quota_deficits"]["ecdc_news/amr_enriched"] == 8
    assert result["verdict"] == "CALIBRATION_CAPACITY_FEASIBLE"
    assert result["witness_margins"] == {
        "source": DESIGN["source_margins"],
        "acquisition_stratum": DESIGN["acquisition_stratum_margins"],
    }
    assert result["witness_cell_counts"] != PLAN["quotas"]
    assert result["witness_cell_counts"]["ecdc_news"]["amr_enriched"] == 0
    assert result["selected_count"] == 0 and result["calibration_sample"] == "NOT_CREATED"
    assert result["ready_to_select_n60"] == "YES" and result["human_checkpoint_required"]
    assert result == diagnose(
        replace(view, candidates=tuple(reversed(view.candidates))), DESIGN, PLAN
    )
    assert view.to_mapping() == before and view.diagnose(PLAN) == historical
    assert not list(tmp_path.iterdir())
    serialized = json.dumps(result)
    for item in view.candidates:
        assert item.example_id not in serialized and item.prepared.prepared_id not in serialized
    assert "selection_order" not in serialized and "corpus-manifest" not in serialized


def test_transitive_group_via_ineligible_bridge_breaks_gross_sufficiency():
    view = marginal_view()
    first, second = view.candidates[:2]
    ref = second.prepared
    raw = view.raws[(ref.source_document_id, ref.source_document_version)]
    bridge_raw = replace(raw, document_id="synthetic-bridge")
    gate = view.publication_gates[ref.prepared_id]
    receipt = json.loads(gate.receipt_json)
    # External ID/body link second; group_id links first through the excluded bridge.
    prepared = Preprocessor().prepare(bridge_raw, created_at=NOW)
    bridge = candidate_from_snapshot(
        bridge_raw,
        prepared,
        rights(PreparedReference.of(prepared)),
        sampling_stratum="amr_enriched",
        selection_reason="ENGINEERING ONLY",
        group_id="bridge",
        attribution="SYNTHETIC ENGINEERING ONLY",
    )
    view = replace(
        view,
        candidates=(
            replace(first, group_id="bridge"),
            *view.candidates[1:],
            replace(bridge, governance_status="excluded"),
        ),
        documents={**view.documents, prepared.prepared_id: prepared},
        raws={**view.raws, (bridge_raw.document_id, bridge_raw.document_version): bridge_raw},
        publication_gates={
            **view.publication_gates,
            prepared.prepared_id: PublicationGate(
                prepared=PreparedReference.of(prepared),
                raw_sha256=raw_fingerprint(bridge_raw),
                audit_item_sha256="c" * 64,
                temporal_json=gate.temporal_json,
                receipt_json=json.dumps(receipt),
            ),
        },
    )
    result = diagnose(view, DESIGN, PLAN)
    assert result["pool_eligible"] == 60
    assert result["eligible_margins"]["source"] == DESIGN["source_margins"]
    assert (
        result["eligible_margins"]["acquisition_stratum"] == DESIGN["acquisition_stratum_margins"]
    )
    assert result["group_constraints"]["eligible_components"] == 59
    assert result["verdict"] == "CALIBRATION_CAPACITY_INFEASIBLE"
    assert result["witness_cell_counts"] is None and result["selected_count"] == 0
    assert any(r["code"] == "TOTAL_COMPONENT_SHORTFALL" for r in result["infeasibility_reasons"])


@pytest.mark.parametrize(
    "change",
    [
        {"target_n": 61},
        {"target_n": 60.0},
        {"seed": "other"},
        {"source_margins": {"pubmed": 35, "ecdc_news": 25}},
        {"quotas": PLAN["quotas"]},
        {"acquisition_precedence": list(reversed(STRATA))},
        {"geographic_filter": "Europe"},
    ],
)
def test_design_is_explicit_version_not_silent_relaxation(change):
    with pytest.raises(ContractError):
        validate_design({**DESIGN, **change}, PLAN)


def test_legacy_seed_ranking_precedence_and_contract_remain_compatible():
    assert fingerprint(PLAN) == DESIGN["historical_selection_plan_sha256"]
    assert PLAN["seed"] == DESIGN["seed"] == "aries-calibration-v1"
    assert list(STRATA) == DESIGN["acquisition_precedence"]
    assert SOURCES == ("pubmed", "ecdc_news")
    changed = {**PLAN, "seed": "other"}
    with pytest.raises(ContractError):
        validate_design(DESIGN, changed)
    view = synthetic_view()
    old = view.diagnose(PLAN)
    assert (
        old["capacity_under_sampler"] == 60
        and old["sampler_algorithm"] == "calibration-sampler-v1.1"
    )
    assert diagnose(view, DESIGN, PLAN)["feasible"]
    assert view.diagnose(PLAN) == old


def test_solver_receives_only_cell_options_and_margins(monkeypatch):
    import aries.calibration_capacity as module

    observed = []
    original = module.solve

    def spy(components, sources, strata):
        assert all(type(c) is frozenset and all(type(i) is int for i in c) for c in components)
        assert all(type(n) is int for n in (*sources, *strata))
        observed.append((components, sources, strata))
        return original(components, sources, strata)

    monkeypatch.setattr(module, "solve", spy)
    view = marginal_view()
    expected = diagnose(view, DESIGN, PLAN)
    noisy = replace(
        view,
        candidates=tuple(
            replace(c, selection_reason="label=relevant score=1 baseline prediction: irrelevant")
            for c in view.candidates
        ),
    )
    actual = diagnose(noisy, DESIGN, PLAN)
    assert observed[0] == observed[1]
    assert actual["audited_view_sha256"] != expected["audited_view_sha256"]
    assert actual["witness_cell_counts"] == expected["witness_cell_counts"]


@pytest.mark.parametrize("damage", ["gate", "raw", "prepared"])
def test_incomplete_view_raises_instead_of_false_infeasibility(damage):
    view = synthetic_view()
    changes = {
        "gate": {"publication_gates": {}},
        "raw": {"raws": {}},
        "prepared": {"documents": {}},
    }
    with pytest.raises(ContractError):
        diagnose(replace(view, **changes[damage]), DESIGN, PLAN)


def test_real_disk_contract_synthetic_replay_and_corruption(baseline, tmp_path, capsys):
    base, audits = baseline
    run = tmp_path / "s19"
    acquire(
        base,
        audits,
        run,
        PLAN,
        CONFIG,
        client=OfficialClient(budget=300, send=send_source([]), sleep=lambda _: None),
    )
    before = {p: p.read_bytes() for p in tmp_path.rglob("*") if p.is_file()}
    expected = report(base, audits, run, DESIGN, PLAN)
    view, _, _ = audited_capacity_view(base, audits, run, PLAN)
    assert expected["audited_view_sha256"] == view.view_sha256
    output = tmp_path / "proof.json"
    argv = [
        "--base",
        str(base),
        "--audits",
        *(str(d) for d in audits),
        "--run",
        str(run),
        "--output",
        str(output),
    ]
    assert main(argv) == 0
    assert read_json(output) == expected
    assert output.stat().st_mode & 0o777 == 0o600
    assert all(p.read_bytes() == content for p, content in before.items())
    assert main(argv) == 1  # Exclusive write, never overwrite even an identical report.
    capsys.readouterr()
    (run / "listing-0000.json").write_text("{}")
    argv[-1] = str(tmp_path / "corrupt.json")
    assert main(argv) == 1
    error = json.loads(capsys.readouterr().err)
    assert error["status"] == "incomplete" and error["feasible"] is None
    assert "INFEASIBLE" not in json.dumps(error)
    assert not Path(argv[-1]).exists()
    assert not list(tmp_path.rglob("*manifest*")) and not list(tmp_path.rglob("*reviewer*"))


@pytest.mark.parametrize("option", ["--allow-network", "select", "export"])
def test_cli_does_not_offer_network_or_selection(option):
    with pytest.raises(SystemExit) as exc:
        main([option])
    assert exc.value.code == 2


def test_missing_artifacts_are_incomplete(tmp_path, capsys):
    missing = str(tmp_path / "missing")
    assert (
        main(
            [
                "--base",
                missing,
                "--audits",
                missing,
                "--run",
                missing,
                "--output",
                str(tmp_path / "proof.json"),
            ]
        )
        == 1
    )
    assert json.loads(capsys.readouterr().err)["feasible"] is None
    assert not (tmp_path / "proof.json").exists()
