"""Q-v2 (E4) engine: synthetic documents and synthetic evaluator outputs only.

No real E23 document, no evaluator session, no model. Outputs are written by the test
as an evaluator would, then checked, sealed and revealed by the engine.
"""

from __future__ import annotations

import hashlib
import json
import re
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest

ROOT = Path(__file__).resolve().parents[1]
for _path in ("extensions", "experimental", "scripts"):
    if str(ROOT / _path) not in sys.path:
        sys.path.insert(0, str(ROOT / _path))

import s51_c1v3_qv2 as qv2  # noqa: E402
from s51_b_c1v3 import validation  # noqa: E402
from test_s51_c1v3 import NOW, a06_wire, a08_wire, ev, m, make  # noqa: E402

TEXT_1 = (
    "Antimicrobial resistance was detected in Organism X isolates from Region Zeta. "
    "Organism X was not found in farm animals. "
    "Resistance to Drug Y may increase in 2030."
)
TITLE_1 = "Organism X surveillance in Region Zeta"
TEXT_2 = "Drug Y resistance was reported in Organism Q from River Wye. Surveillance continues."
INSTRUCTIONS = ROOT / "docs/s51-c1v3-q-v2-instructions-v1.md"


@pytest.fixture
def world(tmp_path):
    d1, up1 = make(TEXT_1, title=TITLE_1, index=1)
    d2, up2 = make(TEXT_2, index=2)
    documents = {
        "cand-01": {"rank": 1, "document": d1, "upstream": up1},
        "cand-02": {"rank": 2, "document": d2, "upstream": up2},
    }
    return {"root": tmp_path / "qv2-private", "documents": documents}


def plain(world: dict[str, Any]) -> dict[str, Any]:
    return {c: d["document"] for c, d in world["documents"].items()}


def item(n: int, category: str, forms: list[str], quotes: list[tuple[int, str]], **extra: Any):
    value = {
        "local_id": f"K{n:02d}",
        "category": category,
        "free_label": None,
        "concept": forms[0],
        "surface_forms": forms,
        "quotes": [{"sentence": s, "quote": q} for s, q in quotes],
        "centrality": "CENTRAL",
        "justification": "Achado central do texto sintético.",
    }
    value.update(extra)
    return value


def inventory_entry(code: str, rank: int) -> dict[str, Any]:
    if rank == 1:
        items = [
            item(1, "microorganism", ["Organism X"], [(0, "Organism X surveillance")]),
            item(2, "resistance", ["Antimicrobial resistance"], [(1, "Antimicrobial resistance")]),
            item(3, "location", ["Region Zeta"], [(1, "Region Zeta")]),
            item(
                4,
                qv2.OUTSIDE,
                ["farm animals"],
                [(2, "farm animals")],
                free_label="população animal",
                centrality="SECUNDARIO",
            ),
            item(5, "antimicrobial", ["Drug Y"], [(3, "Drug Y may increase")]),
        ]
        units = [
            {
                "local_id": "U01",
                "sentence": 1,
                "quote": "Antimicrobial resistance was detected in Organism X isolates",
                "justification": "Achado principal.",
            },
            {
                "local_id": "U02",
                "sentence": 2,
                "quote": "Organism X was not found in farm animals.",
                "justification": "Informação negativa relevante.",
            },
        ]
    else:
        items = [item(1, "microorganism", ["Organism Q"], [(1, "Organism Q")])]
        units = []
    return {
        "code": code,
        "items": items,
        "essential_units": units,
        "confidence": "high",
        "uncertainties": [],
    }


def answer(root: Path, stage: str, batch: dict[str, Any], items: list[Any], suffix: str = ""):
    value = {
        "schema": qv2.OUTPUT_SCHEMA,
        "stage": batch["stage"],
        "batch_id": batch["batch_id"],
        "package_sha256": batch["package_sha256"],
        "evaluator": {"model": "synthetic-fixture", "surface": "claude-code-session"},
        "items": items,
    }
    path = root / stage / "outputs" / f"{batch['batch_id']}{suffix}.json"
    path.write_text(json.dumps(value, ensure_ascii=False), encoding="utf-8")
    return path


def stage_a(world: dict[str, Any]) -> dict[str, Any]:
    docs = [
        {"candidate_id": c, "rank": d["rank"], "document": d["document"]}
        for c, d in world["documents"].items()
    ]
    manifest = qv2.prepare_a(world["root"], docs, INSTRUCTIONS.read_text(), {"test": True})
    for batch in manifest["batches"]:
        entries = [inventory_entry(c, manifest["items"][c]["rank"]) for c in batch["codes"]]
        answer(world["root"], "A", batch, entries)
    return manifest


# --- schemas ------------------------------------------------------------------------


def test_stage_a_schema_checks_literal_quotes_categories_and_forms(world):
    doc = world["documents"]["cand-01"]["document"]
    valid = inventory_entry("A01", 1)
    assert qv2.validate_a(valid, doc) == []

    def errors(**changes: Any) -> list[str]:
        entry = json.loads(json.dumps(valid))
        entry["items"][0].update(changes)
        return qv2.validate_a(entry, doc)

    assert "items[1]:QUOTE_NOT_LITERAL" in errors(
        quotes=[{"sentence": 2, "quote": "Organism X surveillance"}]
    )
    assert "items[1]:CATEGORY" in errors(category="disease")
    assert "items[1]:FREE_LABEL" in errors(category=qv2.OUTSIDE)
    assert "items[1]:FREE_LABEL" in errors(free_label="extra")
    assert "items[1]:SURFACE_FORM_NOT_LITERAL" in errors(surface_forms=["Organism-X"])
    assert "items[1]:SURFACE_FORMS" in errors(surface_forms=["Organism X", "Organism X"])
    assert "items[1]:LOCAL_ID" in errors(local_id="K09")
    assert "items[1]:QUOTE_WITHOUT_SURFACE_FORM" in errors(
        quotes=[{"sentence": 1, "quote": "was detected"}]
    )
    bad = {**valid, "confidence": "certain"}
    assert qv2.validate_a(bad, doc) == ["CONFIDENCE"]
    assert qv2.validate_a({**valid, "extra": 1}, doc) == ["ITEM_KEYS"]


def _examples(stage: str) -> list[dict[str, Any]]:
    text = INSTRUCTIONS.read_text(encoding="utf-8")
    blocks = re.findall(r"```json\n(.*?)\n```", text, re.S)
    found = [json.loads(b) for b in blocks]
    return [b for b in found if b.get("stage") == stage]


def test_instruction_examples_are_valid_under_the_validator(world):
    """The instructions and the validator share one definition per stage."""
    doc, _ = make(qv2_example_text(), title="Organism X in Region Zeta", index=9)
    (a,) = _examples("A")
    assert qv2.validate_a(a["items"][0], doc) == []
    (b1,) = _examples("B1-A06")
    elements = [
        {"kind": "mention", "category": "microorganism"},
        {"kind": "mention", "category": "microorganism"},  # shown wrongly; it is a place
        {"kind": "event"},
    ]
    assert qv2.validate_b1_a06(b1["items"][0], elements) == []
    (b8,) = _examples("B1-A08")
    summary = "Organism X resistant to Drug Y was detected in Region Zeta in 2030."
    assert qv2.validate_b1_a08(b8["items"][0], summary) == []
    (b2,) = _examples("B2")
    assert qv2.validate_b2(b2["items"][0], ["C1", "C2"]) == []
    for example in (a, b1, b8, b2):
        assert set(example) == {
            "schema",
            "stage",
            "batch_id",
            "package_sha256",
            "evaluator",
            "items",
        }
        assert example["schema"] == qv2.OUTPUT_SCHEMA


def qv2_example_text() -> str:
    text = INSTRUCTIONS.read_text(encoding="utf-8")
    return re.search(r"Texto sintético dos exemplos: “(.*?)”", text).group(1)  # type: ignore[union-attr]


def test_b1_schema_keeps_mentions_apart_from_event_polarity():
    elements = [
        {"kind": "mention", "category": "microorganism"},
        {"kind": "event"},
    ]
    entry = {
        "code": "E01",
        "elements": [
            # A literal, correctly categorized mention in a negative sentence is CORRETA.
            {
                "element": 1,
                "verdict": "CORRETA",
                "expected_category": None,
                "note": "Mencionado em frase negativa.",
            },
            # The extracted event claims a detection the sentence negates.
            {
                "element": 2,
                "verdict": "SEM_FUNDAMENTO",
                "expected_category": None,
                "note": "Polaridade invertida.",
            },
        ],
        "confidence": "high",
        "uncertainties": [],
    }
    assert qv2.validate_b1_a06(entry, elements) == []
    wrong = json.loads(json.dumps(entry))
    wrong["elements"][0].update(verdict="CATEGORIA_ERRADA", expected_category="microorganism")
    assert qv2.validate_b1_a06(wrong, elements) == ["elements[1]:EXPECTED_CATEGORY"]
    wrong["elements"][0].update(expected_category=None)
    assert qv2.validate_b1_a06(wrong, elements) == ["elements[1]:EXPECTED_CATEGORY"]
    wrong["elements"][1].update(verdict="CORRETA")
    assert "elements[2]:VERDICT" in qv2.validate_b1_a06(wrong, elements)
    assert qv2.validate_b1_a06({**entry, "elements": entry["elements"][:1]}, elements) == [
        "ELEMENTS_COUNT"
    ]
    a08 = {
        "code": "S01",
        "scores": {k: 2 for k in qv2.RUBRIC},
        "unsupported_claims": [{"summary_quote": "not in summary", "reason": "x"}],
        "justification": "ok",
        "confidence": "medium",
        "uncertainties": [],
    }
    assert qv2.validate_b1_a08(a08, "A summary.") == ["UNSUPPORTED_CLAIM"]
    assert qv2.validate_b2(
        {
            "code": "Q01",
            "item": "C3",
            "justification": "x",
            "confidence": "low",
            "uncertainties": [],
        },
        ["C1"],
    ) == ["ITEM_NOT_A_CANDIDATE"]


# --- stage A: seal, inventory, ids --------------------------------------------------


def test_stage_a_is_blind_and_derives_the_e1_sets(world):
    manifest = stage_a(world)
    root = world["root"]
    package = (root / "A" / "batches" / "A-1" / "PACKAGE.md").read_text()
    assert "cand-0" not in package and "rank" not in package.lower().replace("ranking", "")
    assert sorted(manifest["items"]) == ["A01", "A02"]
    sealed = qv2.seal_a(root, plain(world))
    inv = qv2.load_inventory(root, plain(world))
    assert sealed["inventory_sha256"]
    doc = inv["documents"]["1"]
    by_id = {i["item_id"]: i for i in doc["items"]}
    # Organism X: twice in the text, once in the title -> citable through the title.
    organism = by_id["I-r01-01"]
    assert [(o["field"], o["unique_in_field"]) for o in organism["occurrences"]] == [
        ("normalized_title", True),
        ("prepared_text", False),
        ("prepared_text", False),
    ]
    assert organism["citable"]
    # Region Zeta: once in the title and once in the text -> unique in each field.
    assert by_id["I-r01-03"]["citable"]
    assert doc["I_c"] == ["I-r01-01", "I-r01-02", "I-r01-03", "I-r01-05"]
    assert doc["C_star"] == ["I-r01-01", "I-r01-02", "I-r01-03", "I-r01-05"]
    assert doc["I_nr"] == []  # the outside-contract item is SECUNDARIO here
    assert [u["unit_id"] for u in doc["essential_units"]] == ["U-r01-01", "U-r01-02"]
    unit = doc["essential_units"][1]
    text = world["documents"]["cand-01"]["document"].prepared_text
    assert text[unit["start"] : unit["end"]] == "Organism X was not found in farm animals."


def test_central_items_outside_the_contract_or_without_unique_occurrence(world):
    entry = inventory_entry("A01", 1)
    entry["items"][3]["centrality"] = "CENTRAL"
    # "was" occurs twice in the text and never in the title: no unique occurrence.
    repeated = item(6, "microorganism", ["was"], [(2, "Organism X was")])
    entry["items"].append(repeated)
    manifest = {"items": {"A01": {"rank": 1, "candidate_id": "cand-01"}}}
    inv = qv2.inventory(manifest, {"A01": entry}, plain(world))
    doc = inv["documents"]["1"]
    assert doc["I_nr"] == [
        {"item_id": "I-r01-04", "reason": "CATEGORIA_FORA_DO_CONTRATO"},
        {"item_id": "I-r01-06", "reason": "SEM_OCORRENCIA_UNICA"},
    ]
    assert set(doc["C_star"]) <= set(doc["I_c"])


def test_two_invalid_attempts_block_the_stage_and_keep_the_reasons(world):
    docs = [
        {"candidate_id": c, "rank": d["rank"], "document": d["document"]}
        for c, d in world["documents"].items()
    ]
    manifest = qv2.prepare_a(world["root"], docs, "instr", {"test": True})
    (batch,) = manifest["batches"]
    bad = inventory_entry(batch["codes"][0], manifest["items"][batch["codes"][0]]["rank"])
    bad["confidence"] = "certain"
    good_other = inventory_entry(batch["codes"][1], manifest["items"][batch["codes"][1]]["rank"])
    answer(world["root"], "A", batch, [bad, good_other])
    errors = qv2.a_errors(manifest, plain(world))
    status = qv2.stage_status(world["root"], "A", errors)
    assert status["batches"]["A-1"]["state"] == "PENDING"
    with pytest.raises(qv2.QError, match="QV2_STAGE_INCOMPLETE"):
        qv2.seal_a(world["root"], plain(world))
    answer(world["root"], "A", batch, [bad, good_other], suffix=".r2")
    with pytest.raises(qv2.QError, match="QV2_STAGE_BLOCKED"):
        qv2.seal_a(world["root"], plain(world))
    blocked = json.loads((world["root"] / "A" / "blocked.json").read_text())
    attempts = blocked["batches"]["A-1"]["attempts"]
    assert [a["file"] for a in attempts] == ["A-1.json", "A-1.r2.json"]
    assert all(any(e.endswith("CONFIDENCE") for e in a["errors"]) for a in attempts)
    assert not (world["root"] / "A" / "seal.json").exists()
    # Outputs are preserved, never corrected; the stage stays blocked.
    assert (world["root"] / "A" / "outputs" / "A-1.json").exists()
    with pytest.raises(qv2.QError, match="QV2_STAGE_BLOCKED"):
        qv2.seal_a(world["root"], plain(world))


def test_a_valid_second_attempt_seals_and_later_changes_are_refused(world):
    manifest = stage_a(world)
    (batch,) = manifest["batches"]
    root = world["root"]
    path = root / "A" / "outputs" / "A-1.json"
    good = path.read_text()
    path.write_text(good.replace('"high"', '"certain"', 1))
    answer(root, "A", batch, json.loads(good)["items"], suffix=".r2")
    qv2.seal_a(root, plain(world))
    seal = json.loads((root / "A" / "seal.json").read_text())
    assert seal["outputs"]["A-1"]["file"] == "A-1.r2.json"
    assert set(seal["files"]) == {"A-1.json", "A-1.r2.json"}  # invalid attempt kept
    with pytest.raises(qv2.QError, match="QV2_ALREADY_SEALED"):
        qv2.seal_a(root, plain(world))
    (root / "A" / "outputs" / "A-1.r2.json").write_text(good + " ")
    with pytest.raises(qv2.QError, match="QV2_SEALED_JUDGMENTS_CHANGED"):
        qv2.sealed_outputs(root, "A")


def test_preparation_is_write_once(world):
    stage_a(world)
    with pytest.raises(qv2.QError, match="QV2_STAGE_EXISTS"):
        stage_a(world)
    package = world["root"] / "A" / "batches" / "A-1" / "PACKAGE.md"
    package.write_text(package.read_text() + "x")
    with pytest.raises(qv2.QError, match="QV2_PACKAGE_CHANGED"):
        qv2.read_manifest(world["root"], "A")


# --- B1, B2 and reveal ----------------------------------------------------------------


def extraction(world: dict[str, Any], rank: int, mentions: list, events: list) -> dict:
    cid = f"cand-{rank:02d}"
    doc, up = world["documents"][cid]["document"], world["documents"][cid]["upstream"]
    result, audit = validation.evaluate_a06(a06_wire(doc, mentions, events), doc, up, NOW, "P")
    assert result is not None, audit
    return result


def summary(world: dict[str, Any], rank: int, extracted: dict, quotes: list[str]) -> dict:
    cid = f"cand-{rank:02d}"
    doc, up = world["documents"][cid]["document"], world["documents"][cid]["upstream"]
    upstream = {**up, "extraction": extracted}
    wire = a08_wire(doc, [{"field": "prepared_text", "quote": q} for q in quotes])
    result, audit = validation.evaluate_a08(wire, doc, upstream, NOW, "original")
    assert result is not None, audit
    return result


FIRST = "Antimicrobial resistance was detected in Organism X isolates from Region Zeta."
SECOND = "Organism X was not found in farm animals."


def conditions(world: dict[str, Any]) -> dict[str, dict[int, dict[str, Any]]]:
    rich = extraction(
        world,
        1,
        [
            m("resistance", "Antimicrobial resistance"),
            m("location", "Region Zeta", "normalized_title"),
        ],
        [],
    )
    negated = extraction(
        world,
        1,
        [m("microorganism", "Organism X", "normalized_title"), m("one_health", "farm animals")],
        [],
    )
    sparse = extraction(world, 1, [m("resistance", "Antimicrobial resistance")], [])
    other = extraction(world, 2, [m("microorganism", "Organism Q")], [])
    good = summary(world, 1, rich, [FIRST, SECOND])
    poor = summary(world, 1, sparse, [SECOND])

    def row(a06: dict | None, status: str, a08: dict | None) -> dict[str, Any]:
        return {
            "a06_status": status,
            "extraction": a06,
            "a08_status": "ACCEPTED" if a08 else None,
            "summary": a08,
        }

    return {
        "C0": {1: row(sparse, "ACCEPTED", None), 2: row(None, "NOT_ROUTED", None)},
        "C1-v2": {1: row(sparse, "ACCEPTED", poor), 2: row(None, "REJECTED", None)},
        "P·r1:P": {1: row(None, "REJECTED", None), 2: row(other, "ACCEPTED", None)},
        "P·r1:P+V2": {1: row(None, "REJECTED", None), 2: row(other, "ACCEPTED", None)},
        "P·r1:P+V1": {1: row(rich, "PARTIAL", good), 2: row(other, "ACCEPTED", None)},
        "P·r1:P+V1+V2": {1: row(negated, "PARTIAL", good), 2: row(other, "ACCEPTED", None)},
    }


def judge_b1(world: dict[str, Any], manifest: dict[str, Any], verdict_of: Any) -> None:
    for batch in manifest["batches"]:
        entries = []
        for code in batch["codes"]:
            meta = manifest["items"][code]
            if meta["kind"] == "A06":
                entries.append(
                    {
                        "code": code,
                        "elements": [
                            {
                                "element": n,
                                "verdict": verdict_of(e),
                                "expected_category": None,
                                "note": "",
                            }
                            for n, e in enumerate(meta["elements"], 1)
                        ],
                        "confidence": "high",
                        "uncertainties": [],
                    }
                )
            else:
                entries.append(
                    {
                        "code": code,
                        "scores": {k: 2 for k in qv2.RUBRIC},
                        "unsupported_claims": [],
                        "justification": "Sintético.",
                        "confidence": "high",
                        "uncertainties": [],
                    }
                )
        answer(world["root"], "B1", batch, entries)


def test_b1_requires_a_sealed_inventory_and_is_blind_and_deduplicated(world):
    stage_a(world)
    with pytest.raises(qv2.QError, match="QV2_NOT_SEALED"):
        qv2.prepare_b1(world["root"], world["documents"], conditions(world), "instr", {})
    qv2.seal_a(world["root"], plain(world))
    conds = conditions(world)
    manifest = qv2.prepare_b1(world["root"], world["documents"], conds, "instr", {})
    a06 = {c: i for c, i in manifest["items"].items() if i["kind"] == "A06"}
    by_rank = {i["rank"]: i for i in a06.values()}
    # Document 1: union of the four distinct mentions; document 2: one shared mention.
    texts = sorted(e["text"] for e in by_rank[1]["elements"])
    assert texts == ["Antimicrobial resistance", "Organism X", "Region Zeta", "farm animals"]
    shared = next(e for e in by_rank[1]["elements"] if e["text"] == "Antimicrobial resistance")
    assert sorted(shared["conditions"]) == ["C0", "C1-v2", "P·r1:P+V1"]
    assert len(by_rank[2]["elements"]) == 1
    summaries = [i for i in manifest["items"].values() if i["kind"] == "A08"]
    assert len(summaries) == 2  # two distinct summaries, the repeated one judged once
    for batch in manifest["batches"]:
        package = (world["root"] / "B1" / "batches" / batch["batch_id"] / "PACKAGE.md").read_text()
        for name in conds:
            assert name not in package
        assert "cand-0" not in package


def test_pairs_b2_reveal_criteria_and_literal_a08_coverage(world):
    stage_a(world)
    qv2.seal_a(world["root"], plain(world))
    conds = conditions(world)
    manifest = qv2.prepare_b1(world["root"], world["documents"], conds, "instr", {})
    judge_b1(world, manifest, lambda e: "CORRETA")
    qv2.seal_b1(world["root"])
    b2 = qv2.prepare_b2(world["root"], world["documents"], "instr", {})
    # Every mention here matches an occurrence exactly and a single item: no B2 question.
    assert b2["items"] == {} and b2["batches"] == []
    qv2.seal_b2(world["root"])
    found = qv2.pairs(world["root"], plain(world))
    assert {p["basis"] for p in found.values()} == {"EXATO"}
    compiled = qv2.reveal(
        world["root"],
        world["documents"],
        conds,
        gates={v: True for v in qv2.VARIANTS},
        ineligible=[],
    )
    table = compiled["table"]
    d1 = table["P·r1:P+V1"]["documents"]["1"]
    assert d1["I_rec"] == ["I-r01-02", "I-r01-03"] and d1["C_star"] == 4
    assert d1["class"] == "PARCIALMENTE_INFORMATIVA"
    assert d1["contractual_coverage"] == 0.5
    assert d1["a08"]["essential_literal_coverage"] == 2 and d1["a08"]["usable"]
    assert table["C1-v2"]["documents"]["1"]["a08"]["essential_literal_coverage"] == 1
    assert table["P·r1:P"]["documents"]["1"]["class"] == "REJEITADA"
    assert table["P·r1:P"]["documents"]["1"]["contractual_coverage"] == 0.0
    assert table["C0"]["documents"]["2"]["class"] is None  # not routed: not compared
    criteria = compiled["criteria"]
    assert criteria["variants"]["P"]["C2"] is False  # rejected documents carry no information
    assert criteria["variants"]["P+V1"]["C2"] is True
    assert criteria["selected"] == "P+V1"  # the first variant, in order, meeting everything
    gated = qv2.reveal(
        world["root"],
        world["documents"],
        conds,
        gates={"P+V1": False, "P+V1+V2": True},
        ineligible=[],
    )
    assert gated["criteria"]["selected"] == "P+V1+V2"
    none = qv2.reveal(
        world["root"],
        world["documents"],
        conds,
        gates={v: True for v in qv2.VARIANTS},
        ineligible=list(qv2.VARIANTS),
    )
    assert none["criteria"]["outcome"] == "NONE_ELIGIBLE_AND_SATISFACTORY"
    qv2.write_reveal(world["root"], compiled)
    with pytest.raises(qv2.QError, match="QV2_REVEAL_EXISTS"):
        qv2.write_reveal(world["root"], compiled)


def test_unfounded_verdicts_fail_c1_and_overlap_goes_to_b2(world):
    stage_a(world)
    qv2.seal_a(world["root"], plain(world))
    conds = conditions(world)
    # A mention overlapping an item without matching it exactly goes to B2.
    partial = extraction(world, 1, [m("resistance", "resistance was detected")], [])
    conds["P·r1:P+V1"][1]["extraction"] = partial
    manifest = qv2.prepare_b1(world["root"], world["documents"], conds, "instr", {})
    judge_b1(
        world,
        manifest,
        lambda e: "SEM_FUNDAMENTO" if e["text"] == "farm animals" else "CORRETA",
    )
    qv2.seal_b1(world["root"])
    b2 = qv2.prepare_b2(world["root"], world["documents"], "instr", {})
    (code,) = b2["items"]
    assert b2["items"][code]["labels"] == {"C1": "I-r01-02"}
    (batch,) = b2["batches"]
    answer(
        world["root"],
        "B2",
        batch,
        [
            {
                "code": code,
                "item": "C1",
                "justification": "Mesmo conceito.",
                "confidence": "high",
                "uncertainties": [],
            }
        ],
    )
    qv2.seal_b2(world["root"])
    found = qv2.pairs(world["root"], plain(world))
    assert "CONFIRMADO_B2" in {p["basis"] for p in found.values()}
    compiled = qv2.reveal(
        world["root"],
        world["documents"],
        conds,
        gates={v: True for v in qv2.VARIANTS},
        ineligible=[],
    )
    variants = compiled["criteria"]["variants"]
    assert variants["P+V1+V2"]["C1"] is False  # one SEM_FUNDAMENTO mention
    assert compiled["table"]["P·r1:P+V1"]["documents"]["1"]["I_rec"] == ["I-r01-02"]


def test_missing_judgments_make_a_variant_not_evaluable(world):
    stage_a(world)
    qv2.seal_a(world["root"], plain(world))
    conds = conditions(world)
    manifest = qv2.prepare_b1(world["root"], world["documents"], conds, "instr", {})
    judge_b1(world, manifest, lambda e: "CORRETA")
    qv2.seal_b1(world["root"])
    qv2.prepare_b2(world["root"], world["documents"], "instr", {})
    qv2.seal_b2(world["root"])
    late = extraction(world, 2, [m("location", "River Wye")], [])
    conds["P·r1:P+V1"][2] = {
        "a06_status": "ACCEPTED",
        "extraction": late,
        "a08_status": None,
        "summary": None,
    }
    compiled = qv2.reveal(
        world["root"],
        world["documents"],
        conds,
        gates={v: True for v in qv2.VARIANTS},
        ineligible=[],
    )
    assert compiled["table"]["P·r1:P+V1"]["not_evaluable"] is True
    assert compiled["criteria"]["variants"]["P+V1"]["eligible"] is False


def test_earlier_artifacts_keep_their_hashes():
    def sha(path: str) -> str:
        return hashlib.sha256((ROOT / path).read_bytes()).hexdigest()

    assert sha("docs/s51-c1v3-preregistration-e1-v1.md").startswith("dcd3087d")
    assert sha("scripts/s51_c1v2_offline_analysis.py").startswith("5fc2d799")
    shown = subprocess.run(
        ["git", "-C", str(ROOT), "show", "b5ade8c:scripts/s51_c1v3_analysis.py"],
        capture_output=True,
        check=False,
    )
    if shown.returncode != 0:
        pytest.skip("reference commit b5ade8c not in this clone (shallow checkout)")
    # E3 is reproduced from its reference commit, with the script its manifest records.
    assert hashlib.sha256(shown.stdout).hexdigest().startswith("3c91f114")


def _script() -> Any:
    import s51_c1v3_analysis

    return s51_c1v3_analysis


def test_sealed_conditions_map_c0_and_c1v2_on_the_fixed_populations(monkeypatch):
    script = _script()
    monkeypatch.setattr(script.phases, "P13", (1, 2))
    monkeypatch.setattr(script.phases, "P10", (2,))

    def stages(a06: str, a08: str) -> dict[str, Any]:
        return {
            "A06": {"status": a06, "result": {"r": a06} if a06 == "SUCCEEDED" else None},
            "A08": {"status": a08, "result": {"s": a08} if a08 == "SUCCEEDED" else None},
        }

    c1 = {
        "checkpoints": [
            {"result": {"stages": stages("SUCCEEDED", "INVALID_RESPONSE")}},
            {"result": {"stages": stages("INVALID_RESPONSE", "SKIPPED")}},
        ]
    }
    c0 = {
        "results": {
            "rows": [
                {"stages": stages("SKIPPED", "SKIPPED")},
                {"stages": stages("SUCCEEDED", "SUCCEEDED")},
            ]
        }
    }
    found = script.sealed_conditions(c1, c0)
    assert found["C1-v2"][1]["a06_status"] == "ACCEPTED"
    assert found["C1-v2"][1]["a08_status"] == "REJECTED"
    assert found["C1-v2"][2] == {
        "a06_status": "REJECTED",
        "extraction": None,
        "a08_status": "A08_NOT_APPLICABLE",
        "summary": None,
    }
    assert list(found["C0"]) == [2] and found["C0"][2]["summary"] == {"s": "SUCCEEDED"}


def test_packages_come_only_from_the_committed_unchanged_protocol():
    script = _script()
    from types import SimpleNamespace

    digest = {
        p: hashlib.sha256((ROOT / p).read_bytes()).hexdigest()
        for p in (script.QV2_PROTOCOL, script.QV2_INSTRUCTIONS)
    }
    # The implementation is bound to the frozen bytes of the published documents.
    assert digest == {
        qv2.PROTOCOL_PATH: qv2.PROTOCOL_SHA256,
        qv2.INSTRUCTIONS_PATH: qv2.INSTRUCTIONS_SHA256,
    }
    wrong = SimpleNamespace(protocol_sha256="0" * 64, instructions_sha256="0" * 64)
    with pytest.raises(script.AnalysisError, match="QV2_NOT_THE_FROZEN_PROTOCOL"):
        script._qv2_frozen(wrong)
    right = SimpleNamespace(
        protocol_sha256=digest[script.QV2_PROTOCOL],
        instructions_sha256=digest[script.QV2_INSTRUCTIONS],
    )
    dirty = subprocess.run(
        [
            "git",
            "-C",
            str(ROOT),
            "status",
            "--porcelain",
            "--",
            script.QV2_PROTOCOL,
            script.QV2_INSTRUCTIONS,
        ],
        capture_output=True,
        text=True,
        check=True,
    ).stdout.strip()
    if dirty:  # drafts are never packaged before the freeze commit
        with pytest.raises(script.AnalysisError, match="NOT_COMMITTED_UNCHANGED"):
            script._qv2_frozen(right)
    else:
        assert script._qv2_frozen(right)[1] == digest


# --- events: polarity, certainty and E1 identity collisions -------------------------

THIRD = "Resistance to Drug Y may increase in 2030."


def _events(world: dict[str, Any], uncertainty_of_first: str = "not_detected") -> dict:
    """Positive, negative and hypothetical events, each with literal local mentions."""
    return extraction(
        world,
        1,
        [
            m("resistance", "Antimicrobial resistance"),
            m("one_health", "farm animals"),
            m("antimicrobial", "Drug Y"),
        ],
        [
            ev(FIRST, [0], uncertainty=uncertainty_of_first),
            ev(SECOND, [1], negation="explicit"),
            ev(THIRD, [2], uncertainty="explicit"),
        ],
    )


def _row(result: dict) -> dict[str, Any]:
    return {"a06_status": "ACCEPTED", "extraction": result, "a08_status": None, "summary": None}


def test_positive_negative_and_hypothetical_events_keep_their_qualifiers(world):
    stage_a(world)
    qv2.seal_a(world["root"], plain(world))
    result = _events(world)
    conds = {"C1-v2": {1: _row(result)}, "P·r1:P": {1: _row(result)}}
    manifest = qv2.prepare_b1(world["root"], world["documents"], conds, "instr", {})
    assert manifest["collisions"] == []
    (item,) = [i for i in manifest["items"].values() if i["kind"] == "A06"]
    events = {e["text"]: e for e in item["elements"] if e["kind"] == "event"}
    assert [r["qualifiers"] for r in events[FIRST]["representations"]] == [
        {"negation": "not_detected", "uncertainty": "not_detected"}
    ]
    assert events[SECOND]["representations"][0]["qualifiers"]["negation"] == "explicit"
    assert events[THIRD]["representations"][0]["qualifiers"]["uncertainty"] == "explicit"
    assert sorted(events[FIRST]["representations"][0]["conditions"]) == ["C1-v2", "P·r1:P"]
    # The E1 identity carries no qualifier; they are shown to the evaluator instead.
    assert all(len(e["identity"]) == 5 for e in events.values())
    (batch,) = [b for b in manifest["batches"] if b["stage"] == "B1-A06"]
    package = (world["root"] / "B1" / "batches" / batch["batch_id"] / "PACKAGE.md").read_text()
    assert "negation `explicit`" in package and "uncertainty `explicit`" in package
    assert "COLISÃO" not in package

    def verdict(e: dict[str, Any]) -> str:
        # A mention in the negated sentence is still CORRETA (entity and category hold).
        return "CORRETA" if e["kind"] == "mention" else "SUSTENTADO"

    judge_b1(world, manifest, verdict)
    qv2.seal_b1(world["root"])
    judged, _ = qv2.verdicts(world["root"])
    assert set(judged.values()) == {"CORRETA", "SUSTENTADO"}


def test_identity_collisions_are_recorded_and_block_the_stage_before_the_seal(world):
    stage_a(world)
    qv2.seal_a(world["root"], plain(world))
    certain, hedged = _events(world), _events(world, uncertainty_of_first="explicit")
    conds = {"C1-v2": {1: _row(certain)}, "P·r1:P+V1": {1: _row(hedged)}}
    manifest = qv2.prepare_b1(world["root"], world["documents"], conds, "instr", {})
    (collision,) = manifest["collisions"]
    assert [r["qualifiers"]["uncertainty"] for r in collision["representations"]] == [
        "not_detected",
        "explicit",
    ]
    assert [r["conditions"] for r in collision["representations"]] == [["C1-v2"], ["P·r1:P+V1"]]
    package = (world["root"] / "B1" / "batches" / collision["batch_id"] / "PACKAGE.md").read_text()
    assert "COLISÃO de representações" in package
    assert "C1-v2" not in package and "P·r1" not in package  # still blind
    judge_b1(world, manifest, lambda e: "CORRETA" if e["kind"] == "mention" else "SUSTENTADO")
    with pytest.raises(qv2.QError, match="QV2_EVENT_IDENTITY_COLLISION"):
        qv2.seal_b1(world["root"])
    record = json.loads((world["root"] / "B1" / "blocked.json").read_text())
    assert record["decision_required"] is True and record["collisions"] == [collision]
    assert not (world["root"] / "B1" / "seal.json").exists()
    with pytest.raises(qv2.QError, match="QV2_EVENT_IDENTITY_COLLISION"):
        qv2.verdicts(world["root"])  # no shared verdict for incompatible representations


def test_documents_without_accepted_elements_are_not_judged_in_b1(world, tmp_path):
    """Protocol section 5: zero accepted elements in every condition -> no B1-A06 item;
    the document stays in the conditions (denominators) and A08 is unaffected."""
    stage_a(world)
    qv2.seal_a(world["root"], plain(world))
    base = conditions(world)
    empty = extraction(world, 2, [], [])
    assert not empty["mentions"] and not empty["events"]
    conds = {
        name: {**rows, 2: {**rows[2], "a06_status": "ACCEPTED", "extraction": empty}}
        for name, rows in base.items()
    }
    manifest = qv2.prepare_b1(world["root"], world["documents"], conds, "instr", {})
    a06 = [i for i in manifest["items"].values() if i["kind"] == "A06"]
    assert [i["rank"] for i in a06] == [1]  # rank 2 has no element anywhere: excluded
    assert all(i["elements"] for i in a06)  # no empty A06 item is ever produced
    # Rank 1 keeps exactly the same deduplicated elements as with the original conditions.
    reference_root = tmp_path / "reference"
    reference = qv2.prepare_b1(
        _sealed_copy(world, reference_root), world["documents"], base, "instr", {}
    )
    rank1 = next(i for i in reference["items"].values() if i["kind"] == "A06" and i["rank"] == 1)
    assert a06[0]["elements"] == rank1["elements"]
    summaries = sorted(
        json.dumps(i["spans"]) for i in manifest["items"].values() if i["kind"] == "A08"
    )
    assert summaries == sorted(
        json.dumps(i["spans"]) for i in reference["items"].values() if i["kind"] == "A08"
    )
    assert all(2 in rows for rows in conds.values())  # denominators keep rank 2
    for batch in manifest["batches"]:
        package = (world["root"] / "B1" / "batches" / batch["batch_id"] / "PACKAGE.md").read_text()
        assert not any(name in package for name in conds) and "cand-0" not in package
    # Deterministic and blind: an independent preparation gives the same items and codes.
    again = qv2.prepare_b1(
        _sealed_copy(world, tmp_path / "again"), world["documents"], conds, "instr", {}
    )
    assert again["items"] == manifest["items"] and again["batches"] == manifest["batches"]
    # Check and seal still work on the reduced manifest.
    judge_b1(world, manifest, lambda element: "CORRETA")
    assert qv2.seal_b1(world["root"])["stage"] == "B1"


def _sealed_copy(world: dict[str, Any], root: Path) -> Path:
    """A second private root with the same sealed stage A (reproduces the inventory)."""
    import shutil

    shutil.copytree(world["root"] / "A", root / "A")
    return root
