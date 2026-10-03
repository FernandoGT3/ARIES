"""S21 SYNTHETIC / ENGINEERING ONLY: selection is neither annotation nor evaluation."""

import copy
import itertools
import json
import random
from dataclasses import asdict, replace

import pytest
import test_ecdc_capacity as historical_capacity_tests
from test_annotation import NOW
from test_calibration_capacity import DESIGN, marginal_view
from test_ecdc_capacity import CONFIG, send_source
from test_governed_expansion import synthetic_view
from test_scientific_calibration import PLAN, rights

from aries.annotation.contracts import CandidateManifest
from aries.annotation.selection import (
    as_reference,
    candidate_from_snapshot,
    ranking_key,
    selection_metadata,
)
from aries.annotation.workflow import write_artifact
from aries.calibration_capacity import report
from aries.calibration_selection import _result, prepare, select, verify
from aries.calibration_selection.__main__ import main
from aries.calibration_selection.selector import Option, choose, verify_preference
from aries.calibration_selection.workflow import create_bundle, load_inputs, verify_bundle
from aries.classification.contracts import PreparedReference
from aries.classification.corpus import read_json
from aries.contracts import ContractError
from aries.ecdc_capacity.workflow import acquire
from aries.historical_pool import ContentPermission, observed_fingerprint
from aries.preprocessing import Preprocessor
from aries.preprocessing.contracts import fingerprint, raw_fingerprint
from aries.reaudit.http import OfficialClient

baseline = historical_capacity_tests.baseline

LINEAGE = {
    "s19_frame_sha256": "a" * 64,
    "s19_verdict": "ECDC_CAPACITY_UNRESOLVED",
    "s20_report_sha256": "b" * 64,
    "s20_verdict": "CALIBRATION_CAPACITY_FEASIBLE",
}


def brute(rows, sources, strata):
    # Independent oracle: enumerate concrete subsets, not cell solver assignments.
    for subset in itertools.combinations(range(len(rows)), sum(sources)):
        picked = [rows[i] for i in subset]
        if (
            len({r.component for r in picked}) == len(picked)
            and tuple(sum(r.cell // 4 == s for r in picked) for s in range(2)) == sources
            and tuple(sum(r.cell % 4 == t for r in picked) for t in range(4)) == strata
        ):
            return subset
    return None


def test_exhaustive_lexicographic_oracle():
    for cells in itertools.product((0, 1, 4, 5), repeat=4):
        for groups in (("a", "b", "c", "d"), ("a", "b", "a", "b")):
            rows = tuple(Option(c, g) for c, g in zip(cells, groups, strict=True))
            for p, a in itertools.product(range(3), repeat=2):
                sources, strata = (p, 2 - p), (a, 2 - a, 0, 0)
                expected = brute(rows, sources, strata)
                assert choose(rows, sources, strata) == expected
                if expected is not None:
                    verify_preference(rows, expected, sources, strata)


def test_seeded_larger_small_instances():
    rng = random.Random(2121)
    for _ in range(250):
        rows = tuple(
            Option(rng.randrange(8), str(rng.randrange(6))) for _ in range(rng.randrange(9))
        )
        n = rng.randrange(5)
        p = rng.randrange(n + 1)
        strata = [0] * 4
        for _ in range(n):
            strata[rng.randrange(4)] += 1
        assert choose(rows, (p, n - p), tuple(strata)) == brute(rows, (p, n - p), tuple(strata))


def test_lookahead_rejects_earlier_but_retains_same_component_later():
    # Pure greedy takes 0 then cannot take final ECDC. (1,3) and (2,3) both feasible.
    rows = tuple(Option(c, g) for c, g in [(0, "a"), (0, "b"), (0, "c"), (5, "a")])
    assert choose(rows, (1, 1), (1, 1, 0, 0)) == (1, 3)
    verify_preference(rows, (1, 3), (1, 1), (1, 1, 0, 0))
    with pytest.raises(ContractError, match="anterior"):
        verify_preference(rows, (2, 3), (1, 1), (1, 1, 0, 0))
    with pytest.raises(ContractError):
        verify_preference(rows, (0, 3), (1, 1), (1, 1, 0, 0))
    assert choose((Option(0, "a"), Option(0, "a"), Option(5, "b")), (1, 1), (1, 1, 0, 0)) == (0, 2)


def specimen(extra=False):
    view = marginal_view()
    if extra:
        other = synthetic_view(extra=True)
        candidate = other.candidates[-1]
        view = replace(
            view,
            candidates=(*view.candidates, candidate),
            documents={**view.documents, **other.documents},
            raws={**view.raws, **other.raws},
            publication_gates={**view.publication_gates, **other.publication_gates},
        )
    # Synthetic permission records solely for exercising the disk boundary.
    rows = []
    for c in view.candidates:
        raw = view.raws[(c.prepared.source_document_id, c.prepared.source_document_version)]
        permission = ContentPermission(
            source_id=raw.source_id,
            external_id=raw.external_id,
            observed_sha256=observed_fingerprint(raw),
            internal_storage=True,
            internal_display=True,
            annotation_display=True,
            redistribution=False,
            license_id="SYNTHETIC",
            terms_reference="https://example.org/synthetic",
            evidence="SYNTHETIC ENGINEERING ONLY",
            checked_at=NOW,
            notes=None,
            attribution=None,
        )
        rows.append(
            {
                "prepared": asdict(c.prepared),
                "raw": {**asdict(raw), "collected_at": raw.collected_at.isoformat()},
                "permission": permission.to_mapping(),
                "item_sha256": view.publication_gates[c.prepared.prepared_id].audit_item_sha256,
            }
        )
    return replace(view, rows=tuple(rows))


def execute(view):
    return select(view, DESIGN, PLAN, LINEAGE, confirm_human_checkpoint=True)


def test_realistic_margins_permutation_replay_and_no_science(monkeypatch):
    def forbidden(*a, **k):
        raise AssertionError("forbidden scientific operation")

    for target in (
        "aries.annotation.audited.select_calibration",
        "aries.annotation.workflow.export_package",
        "aries.annotation.workflow.freeze_corpus",
        "aries.annotation.review.agreement",
        "aries.classification.baseline.RuleBaselineClassifier.classify",
        "aries.classification.evaluation.evaluate",
    ):
        monkeypatch.setattr(target, forbidden)
    view = specimen(extra=True)
    before = view.to_mapping()
    payload, diagnostic = execute(view)
    assert payload["selected_count"] == 60 and diagnostic["selected_count"] == 0
    assert payload["achieved_source_margins"] == DESIGN["source_margins"]
    assert payload["achieved_acquisition_stratum_margins"] == DESIGN["acquisition_stratum_margins"]
    assert payload["cell_diagnostic"] != PLAN["quotas"]
    assert payload["cell_diagnostic"] != {
        "pubmed": dict(
            zip(("amr_enriched", "hard_negative", "random_source", "boundary"), (21, 9, 0, 6))
        ),
        "ecdc_news": dict(
            zip(("amr_enriched", "hard_negative", "random_source", "boundary"), (0, 9, 15, 0))
        ),
    }
    assert execute(replace(view, candidates=tuple(reversed(view.candidates)))) == (
        payload,
        diagnostic,
    )
    assert view.to_mapping() == before
    # Independent verifier must work even when the selector is unavailable.
    monkeypatch.setattr("aries.calibration_selection.choose", forbidden)
    assert verify(payload, view, DESIGN, PLAN, LINEAGE)["selected_components"] == 60
    text = json.dumps(payload)
    for forbidden_key in (
        '"label"',
        '"prediction"',
        '"score"',
        '"metrics"',
        "prepared_text",
        "original_text",
    ):
        assert forbidden_key not in text


def test_well_hashed_feasible_but_lower_preference_manifest_rejected():
    view = specimen(extra=True)
    problem = prepare(view, DESIGN, PLAN)
    chosen = choose(problem.options, problem.sources, problem.strata)
    omitted = next(i for i in range(len(problem.order)) if i not in chosen)
    earlier = next(i for i in chosen if problem.options[i].cell == problem.options[omitted].cell)
    other = tuple(sorted((set(chosen) - {earlier}) | {omitted}))
    bad = _result(view, problem, other, LINEAGE)
    with pytest.raises(ContractError, match="anterior"):
        verify(bad, view, DESIGN, PLAN, LINEAGE)


@pytest.mark.parametrize(
    "key",
    [
        "design_sha256",
        "audited_view_sha256",
        "selection_sha256",
        "manifest_sha256",
        "selected_count",
        "lineage",
        "selected",
    ],
)
def test_contract_tampering_rejected(key):
    view = specimen()
    payload, _ = execute(view)
    bad = copy.deepcopy(payload)
    bad[key] = [] if key == "selected" else "corrupt"
    with pytest.raises(ContractError):
        verify(bad, view, DESIGN, PLAN, LINEAGE)


@pytest.mark.parametrize("field", ["raws", "documents", "publication_gates"])
def test_corrupt_view_is_error_not_infeasible(field):
    with pytest.raises(ContractError):
        execute(replace(specimen(), **{field: {}}))


def test_invalid_design_and_checkpoint():
    with pytest.raises(ContractError):
        select(specimen(), DESIGN, PLAN, LINEAGE)
    with pytest.raises(ContractError):
        select(
            specimen(), {**DESIGN, "seed": "changed"}, PLAN, LINEAGE, confirm_human_checkpoint=True
        )


def test_ineligible_bridge_preserved_and_infeasible_returns_zero():
    view = specimen()
    first, second = view.candidates[:2]
    raw = view.raws[(second.prepared.source_document_id, second.prepared.source_document_version)]
    bridge_raw = replace(raw, document_id="synthetic-bridge")
    doc = Preprocessor().prepare(bridge_raw, created_at=NOW)
    c = candidate_from_snapshot(
        bridge_raw,
        doc,
        rights(PreparedReference.of(doc)),
        sampling_stratum="amr_enriched",
        selection_reason="SYNTHETIC ONLY",
        group_id="bridge",
        attribution="SYNTHETIC ONLY",
    )
    gate = replace(
        view.publication_gates[second.prepared.prepared_id],
        prepared=PreparedReference.of(doc),
        raw_sha256=raw_fingerprint(bridge_raw),
    )
    view = replace(
        view,
        candidates=(
            replace(first, group_id="bridge"),
            *view.candidates[1:],
            replace(c, governance_status="excluded"),
        ),
        documents={**view.documents, doc.prepared_id: doc},
        raws={**view.raws, (bridge_raw.document_id, bridge_raw.document_version): bridge_raw},
        publication_gates={**view.publication_gates, doc.prepared_id: gate},
    )
    payload, diagnostic = execute(view)
    assert payload is None and diagnostic["selected_count"] == 0
    assert diagnostic["group_constraints"]["eligible_components"] == 59
    problem = prepare(view, DESIGN, PLAN)
    components = {
        view.candidates[i].prepared.prepared_id: problem.options[pos].component
        for pos, i in enumerate(problem.order)
    }
    assert components[first.prepared.prepared_id] == components[second.prepared.prepared_id]
    assert (
        fingerprint(sorted([as_reference(first), as_reference(second), as_reference(c)]))
        == components[first.prepared.prepared_id]
    )


def test_historical_ranking_and_true_hash_collision_tie(monkeypatch):
    view = synthetic_view()
    old = view.select(PLAN, created_at=NOW, provenance="synthetic")[0]
    assert CandidateManifest.from_mapping(old.to_mapping()) == old
    expected = []
    for source in ("pubmed", "ecdc_news"):
        for stratum in ("amr_enriched", "hard_negative", "random_source", "boundary"):
            expected.extend(
                sorted(
                    (
                        c
                        for c in view.candidates
                        if c.source_id == source
                        and selection_metadata(c)["sampling_stratum"] == stratum
                    ),
                    key=lambda c: (
                        fingerprint([PLAN["seed"], as_reference(c)]),
                        c.prepared.prepared_id,
                    ),
                )
            )
    assert [c.prepared for c in old.examples] == [c.prepared for c in expected]
    monkeypatch.setattr("aries.annotation.selection.fingerprint", lambda value: "0" * 64)
    assert [
        c.prepared.prepared_id
        for c in sorted(view.candidates, key=lambda c: ranking_key(c, PLAN["seed"]))
    ] == sorted(c.prepared.prepared_id for c in view.candidates)


def argv(output):
    return [
        "--base",
        "synthetic",
        "--audits",
        "synthetic",
        "--run",
        "synthetic",
        "--capacity-proof",
        "synthetic",
        "--output",
        str(output),
    ]


def test_cli_bundle_exclusive_private_replay_and_diagnose(tmp_path, monkeypatch, capsys):
    view = specimen(extra=True)
    _, diag = execute(view)
    monkeypatch.setattr(
        "aries.calibration_selection.__main__.load_inputs", lambda *a: (view, diag, LINEAGE)
    )
    output = tmp_path / "selection"
    with pytest.raises(SystemExit):
        main(["select", *argv(output)])
    assert not output.exists()
    diagnostic = tmp_path / "diagnostic.json"
    assert main(["diagnose", *argv(diagnostic)]) == 0
    assert read_json(diagnostic)["selected_count"] == 0
    assert main(["select", *argv(output), "--confirm-human-checkpoint"]) == 0
    assert set(p.name for p in output.iterdir()) == {
        "software.json",
        "manifest.json",
        "execution.json",
    }
    assert output.stat().st_mode & 0o777 == 0o700
    assert all(p.stat().st_mode & 0o777 == 0o600 for p in output.iterdir())
    original = {p.name: p.read_bytes() for p in output.iterdir()}
    assert main(["verify", *argv(output)]) == 0
    assert main(["select", *argv(output), "--confirm-human-checkpoint"]) == 1
    assert original == {p.name: p.read_bytes() for p in output.iterdir()}
    second = tmp_path / "replay"
    assert main(["select", *argv(second), "--confirm-human-checkpoint"]) == 0
    assert (second / "manifest.json").read_bytes() == original["manifest.json"]
    assert (second / "execution.json").read_bytes() != original["execution.json"]
    empty = tmp_path / "empty"
    empty.mkdir()
    assert main(["select", *argv(empty), "--confirm-human-checkpoint"]) == 1
    capsys.readouterr()


@pytest.mark.parametrize(
    "damage", ["receipt", "manifest", "software", "missing", "extra", "permission"]
)
def test_bundle_verifier_rejects_corruption(tmp_path, damage):
    view = specimen()
    output = tmp_path / "selection"
    create_bundle(output, view, DESIGN, PLAN, LINEAGE, confirm_human_checkpoint=True)
    if damage in {"receipt", "manifest", "software"}:
        name = {"receipt": "execution", "manifest": "manifest", "software": "software"}[damage]
        (output / f"{name}.json").write_text("{}")
    elif damage == "missing":
        (output / "execution.json").unlink()
    elif damage == "extra":
        (output / "extra.json").write_text("{}")
    else:
        rows = copy.deepcopy(view.rows)
        rows[0]["permission"]["annotation_display"] = False
        view = replace(view, rows=rows)
    with pytest.raises(ContractError):
        verify_bundle(output, view, DESIGN, PLAN, LINEAGE)


def test_partial_write_cannot_be_verified(tmp_path, monkeypatch):
    view = specimen()
    output = tmp_path / "partial"
    real_write = write_artifact

    def fail(path, payload):
        if path.name == "execution.json":
            raise OSError("SYNTHETIC disk failure")
        real_write(path, payload)

    monkeypatch.setattr("aries.calibration_selection.workflow.write_artifact", fail)
    with pytest.raises(OSError):
        create_bundle(output, view, DESIGN, PLAN, LINEAGE, confirm_human_checkpoint=True)
    with pytest.raises(ContractError):
        verify_bundle(output, view, DESIGN, PLAN, LINEAGE)


def test_actual_disk_loader_replays_s19_s20_and_rejects_altered_proof(baseline, tmp_path, capsys):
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
    proof = tmp_path / "proof.json"
    write_artifact(proof, report(base, audits, run, DESIGN, PLAN))
    view, diagnostic, lineage = load_inputs(base, list(reversed(audits)), run, DESIGN, PLAN, proof)
    assert diagnostic["selected_count"] == 0
    output = tmp_path / "infeasible"
    assert (
        create_bundle(output, view, DESIGN, PLAN, lineage, confirm_human_checkpoint=True)[
            "selected_count"
        ]
        == 0
    )
    assert list(p.name for p in output.iterdir()) == ["diagnostic.json"]
    proof.write_text("{}")
    with pytest.raises(ContractError):
        load_inputs(base, audits, run, DESIGN, PLAN, proof)
    assert main(["select", *argv(tmp_path / "missing"), "--confirm-human-checkpoint"]) == 1
    error = json.loads(capsys.readouterr().err)
    assert error["status"] == "incomplete" and error["feasible"] is None
    assert not (tmp_path / "missing").exists()


def test_diagnose_does_not_invoke_selector(tmp_path, monkeypatch):
    view = specimen()
    _, diagnostic = execute(view)
    monkeypatch.setattr(
        "aries.calibration_selection.__main__.load_inputs", lambda *a: (view, diagnostic, LINEAGE)
    )

    def forbidden(*a, **k):
        raise AssertionError("diagnostic invoked selection")

    monkeypatch.setattr("aries.calibration_selection.choose", forbidden)
    assert main(["diagnose", *argv(tmp_path / "diagnostic.json")]) == 0


@pytest.mark.parametrize("flag", ["--allow-network", "--annotate", "--export"])
def test_cli_rejects_other_scope(tmp_path, flag):
    with pytest.raises(SystemExit):
        main(["select", *argv(tmp_path / "selection"), "--confirm-human-checkpoint", flag])
    assert not list(tmp_path.iterdir())


def test_symlink_output_and_old_manifest_schema_are_not_repurposed(tmp_path):
    view = specimen()
    target = tmp_path / "existing"
    target.mkdir()
    link = tmp_path / "linked"
    link.symlink_to(target, target_is_directory=True)
    with pytest.raises(OSError):
        create_bundle(link, view, DESIGN, PLAN, LINEAGE, confirm_human_checkpoint=True)
    assert not list(target.iterdir())
    payload, _ = execute(view)
    with pytest.raises(ContractError):
        CandidateManifest.from_mapping(payload)
