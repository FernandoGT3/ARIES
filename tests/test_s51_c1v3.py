"""C1-v3 producer (E2): E1 binding, H1/H3 prompts, V1/V2 variants, phases and dedup.

Offline and synthetic only: authored documents and authored model replies, the
unchanged C1-v2 parsers as the acceptance authority, no network, model or GCP.
"""

from __future__ import annotations

import json
import shutil
import stat
import subprocess
import sys
from copy import deepcopy
from dataclasses import replace
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import pytest

ROOT = Path(__file__).resolve().parents[1]
for _path in ("extensions", "experimental"):
    if str(ROOT / _path) not in sys.path:
        sys.path.insert(0, str(ROOT / _path))

from s37_p import synthetic  # noqa: E402
from s49.executor import Generation  # noqa: E402
from s51_b_c1.c1v2_protocol import parse as c1v2_parse  # noqa: E402
from s51_b_c1.c1v2_protocol import request as c1v2_request  # noqa: E402
from s51_b_c1.runner import runner_implementation  # noqa: E402
from s51_b_c1_diagnostic import binding as f_binding  # noqa: E402
from s51_b_c1_diagnostic.registry import Registry  # noqa: E402
from s51_b_c1_operational import driver  # noqa: E402
from s51_b_c1v3 import binding, phases, prompts, validation  # noqa: E402
from test_s51_a import request_data as request_data  # noqa: E402
from test_s51_a_v2 import v2 as v2  # noqa: E402
from test_s51_b_c1 import authored_corpus as authored_corpus  # noqa: E402

from aries.classification.contracts import PreparedReference  # noqa: E402
from aries.contracts import ContractError  # noqa: E402
from aries.extraction.contracts import CATEGORIES  # noqa: E402
from aries.preprocessing import Preprocessor  # noqa: E402
from aries.preprocessing.contracts import fingerprint  # noqa: E402

NOW = datetime(2026, 11, 14, 12, tzinfo=timezone.utc)
NO_CONTEXT: dict[str, Any] = {"chunks": []}
NBH = "‑"  # non-breaking hyphen, the F3 typographic variant (M9)
# Signatures recorded by the last C1-v2 LIVE session (pack r16-r23-v2) and by F3.
C1_SESSION_SHA256 = "4ace3c45dbfab9d7896022138f55cac5bf43a2aff9a0b754fe4c992054c95df2"
F_SHA256 = "db2b775a787d96203459aea0e4ae1994eb606028d7a9b1ff79bfcc3b71b50867"
TEXT = (
    f"Antimicrobial resistance was detected in Organism{NBH}X isolates from Region Z in 2030. "
    "Drug Y resistance was not observed in farm animals."
)


def make(text: str = TEXT, title: str | None = None, index: int = 1) -> tuple[Any, dict]:
    """An authored document and its relevant A05 upstream, parsed by the C1-v2 parser."""
    raw = synthetic.document(index, text)
    if title is not None:
        raw = replace(raw, title=title)
    doc = Preprocessor().prepare(raw)
    ref = PreparedReference.of(doc)
    reply = {
        "prepared_id": ref.prepared_id,
        "snapshot_sha256": ref.snapshot_sha256,
        "decision": "classified",
        "label": "relevant",
        "reason_code": "TOPIC_AMR",
        "evidence": [{"field": "prepared_text", "quote": doc.prepared_text}],
    }
    a05, _ = c1v2_parse("classification", json.dumps(reply), doc, NO_CONTEXT, {}, NOW)
    return doc, {"classification": a05}


def ident(doc: Any) -> dict[str, str]:
    ref = PreparedReference.of(doc)
    return {"prepared_id": ref.prepared_id, "snapshot_sha256": ref.snapshot_sha256}


def m(category: str, quote: str, field: str = "prepared_text") -> dict[str, str]:
    return {"category": category, "field": field, "quote": quote}


def ev(quote: str, indices: list[int], **extra: Any) -> dict[str, Any]:
    value = {
        "event_type": "resistance_detection",
        "field": "prepared_text",
        "quote": quote,
        "mention_indices": indices,
        "location_index": None,
        "date_index": None,
        "negation": "not_detected",
        "uncertainty": "not_detected",
    }
    value.update(extra)
    return value


def a06_wire(doc: Any, mentions: list, events: list) -> str:
    result = {**ident(doc), "mentions": mentions, "events": events}
    return json.dumps({"result": result, "context_references": []}, ensure_ascii=False)


def a08_wire(doc: Any, evidence: list, status: str = "SUMMARIZED") -> str:
    result = {**ident(doc), "status": status, "evidence": evidence}
    return json.dumps({"result": result, "context_references": []}, ensure_ascii=False)


FIRST = f"Antimicrobial resistance was detected in Organism{NBH}X isolates from Region Z in 2030."
SECOND = "Drug Y resistance was not observed in farm animals."


def all_variants(wire: str, doc: Any, upstream: dict) -> dict[str, tuple[Any, dict]]:
    return validation.evaluate_all_a06(wire, doc, upstream, NOW)


# --- E2-A: isolation and integrity ----------------------------------------------------


def test_frozen_e1_is_bound_and_any_change_is_refused(tmp_path):
    assert binding.verify_preregistration() == binding.E1_SHA256
    copy = tmp_path / "e1.md"
    shutil.copyfile(ROOT / binding.E1_PATH, copy)
    assert binding.verify_preregistration(copy) == binding.E1_SHA256
    copy.write_bytes(copy.read_bytes() + b"\n")
    with pytest.raises(ContractError, match="C1V3_PREREGISTRATION_CHANGED"):
        binding.verify_preregistration(copy)


def test_c1v2_c1_session_and_f_signatures_are_unchanged():
    assert binding.verify_c1v2_producer() == binding.C1V2_PRODUCER_SHA256
    assert fingerprint(driver.implementation()) == C1_SESSION_SHA256
    assert fingerprint(f_binding.implementation()) == F_SHA256
    for signature in (runner_implementation(), driver.implementation(), f_binding.implementation()):
        assert not any("s51_b_c1v3" in path for path in signature)
    bound = binding.implementation()
    assert all(bound[p] == h for p, h in f_binding.implementation().items())
    assert binding.E1_PATH in bound
    assert {"extensions/s51_b_c1v3/validation.py", "extensions/s51_b_c1v3/prompts.py"} <= set(bound)
    assert "scripts/s51_c1v2_offline_analysis.py" not in bound


# --- E2-B: H1/H3 prompts --------------------------------------------------------------


@pytest.mark.parametrize("agent", ["extraction", "summarization"])
def test_prompts_only_append_to_the_unchanged_c1v2_request(agent):
    doc, upstream = make()
    if agent == "summarization":
        result, _ = validation.evaluate_a06(
            a06_wire(doc, [m("date", "2030")], []), doc, upstream, NOW, "P"
        )
        upstream = {**upstream, "extraction": result}
    before = deepcopy(upstream)
    base = c1v2_request(agent, doc, NO_CONTEXT, upstream)
    value = prompts.request(agent, doc, upstream)
    assert upstream == before
    assert value["protocol"] == prompts.AGENT_PROMPTS[agent]
    assert value["messages"][1] == base["messages"][1]
    assert (
        value["messages"][0]["content"] == base["messages"][0]["content"] + prompts.ADDENDA[agent]
    )
    payload = prompts.payload(value, doc)
    assert sum(len(x["content"]) for x in payload["messages"]) <= 16000
    assert prompts.request_sha256(payload) == fingerprint(payload)
    with pytest.raises(ContractError, match="C1V3_AGENT_NOT_IN_SCOPE"):
        prompts.request("classification", doc, upstream)


def test_h1_names_exactly_the_current_categories_and_its_examples_are_valid():
    assert all(f"{category} =" in prompts.H1 for category in CATEGORIES)
    assert "disease" not in prompts.H1 and "disease" not in prompts.H3
    # The synthetic H1 example, on a document made of its own sentence, passes P.
    sentence = "Organism X resistant to Drug Y was detected in Region Z in 2030."
    doc, upstream = make(sentence)
    example = prompts.H1.split("gives ", 1)[1].split(". A document", 1)[0]
    wire = example.replace("<copy>", "{}")
    decoded = json.loads(wire)
    decoded["result"].update(ident(doc))
    result, audit = validation.evaluate_a06(json.dumps(decoded), doc, upstream, NOW, "P")
    assert audit["status"] == "ACCEPTED" and len(result["mentions"]) == 5
    assert len(result["events"]) == 1


def test_h3_example_is_one_complete_sentence_per_item():
    text = "Organism X was found in two hospitals. It may be resistant to Drug Y in some isolates."
    doc, upstream = make(text + " Resistance surveillance continues.")
    a06, _ = validation.evaluate_a06(
        a06_wire(doc, [m("microorganism", "Organism X")], []), doc, upstream, NOW, "P"
    )
    upstream = {**upstream, "extraction": a06}
    example = prompts.H3.split("gives ", 1)[1].rstrip(".")
    decoded = json.loads(example)
    decoded["result"].update(ident(doc))
    summary, audit = validation.evaluate_a08(json.dumps(decoded), doc, upstream, NOW, "original")
    assert audit["status"] == "ACCEPTED" and len(summary["evidence"]) == 2
    joined = [{"field": "prepared_text", "quote": text}]
    _, audit = validation.evaluate_a08(a08_wire(doc, joined), doc, upstream, NOW, "original")
    assert audit["reason"] == "SUMMARY_REQUIRES_COMPLETE_LITERAL_UNIT"


# --- E2-C: V2 -------------------------------------------------------------------------


def test_v2_maps_only_u2010_u2011_and_requires_a_unique_occurrence():
    doc, _ = make(f"Gene{NBH}A in Organism-B. Gene‐C and Gene–D.")
    match = validation.typographic_match(doc, "prepared_text", "Gene-A")
    assert match["verdict_after"] == validation.MATCH
    assert match["source_text"] == f"Gene{NBH}A" and match["model_quote"] == "Gene-A"
    assert (match["start"], match["end"]) == (0, 6) and match["source_positions"] == [4]
    assert match["differences"] == [{"offset": 4, "quote": "U+002D", "source": "U+2011"}]
    reverse = validation.typographic_match(doc, "prepared_text", f"Organism{NBH}B")
    assert reverse["verdict_after"] == validation.MATCH and reverse["quote_positions"] == [8]
    assert reverse["source_text"] == "Organism-B"
    assert validation.typographic_match(doc, "prepared_text", "Gene-C")["source_text"] == ("Gene‐C")
    # En dash and other characters are never mapped.
    assert validation.typographic_match(doc, "prepared_text", "Gene-D")["verdict_after"] == (
        "EVIDENCE_NOT_FOUND"
    )
    twice, _ = make(f"Gene{NBH}A here and Gene-A there.")
    assert validation.typographic_match(twice, "prepared_text", "Gene‐A")["verdict_after"] == (
        "AMBIGUOUS_AFTER_NORMALIZATION"
    )


def test_v2_recovers_hyphen_variants_without_counting_them_as_literal_copies():
    doc, upstream = make()
    wire = a06_wire(doc, [m("microorganism", "Organism-X"), m("date", "2030")], [])
    out = all_variants(wire, doc, upstream)
    assert out["P"][1]["status"] == "REJECTED"
    assert out["P"][1]["reason"] == "INVALID_LITERAL_EVIDENCE"
    result, audit = out["P+V2"]
    assert audit["status"] == "ACCEPTED" and audit["typographic_matches"] == 1
    assert audit["verdict_original"] == {"accepted": False, "reason": "INVALID_LITERAL_EVIDENCE"}
    assert audit["verdict_after_v2"] == {"accepted": True, "reason": None}
    record = audit["typographic"][0]
    assert record["verdict_before"] == "EVIDENCE_NOT_FOUND"
    assert record["verdict_after"] == validation.MATCH and record["model_quote"] == "Organism-X"
    mention = result["mentions"][0]
    assert mention["text"] == f"Organism{NBH}X" == record["source_text"]
    assert (
        doc.prepared_text[mention["evidence"]["start"] : mention["evidence"]["end"]]
        == (mention["text"])
    )
    # Condition 4: nothing about V2 lives in the result (not even `normalized`).
    assert all(x["normalized"] is None for x in result["mentions"])
    assert validation.MATCH not in json.dumps(result)
    literal = a06_wire(doc, [m("microorganism", f"Organism{NBH}X"), m("date", "2030")], [])
    direct, direct_audit = validation.evaluate_a06(literal, doc, upstream, NOW, "P")
    assert direct_audit["typographic_matches"] == 0
    assert direct["result_sha256"] == result["result_sha256"]


def test_exact_ambiguity_is_never_resolved_by_v2():
    doc, upstream = make("Region Z and Region Z resistance reports.")
    out = all_variants(a06_wire(doc, [m("location", "Region Z")], []), doc, upstream)
    assert out["P+V2"][1]["status"] == "REJECTED" and out["P+V2"][1]["typographic"] == []
    assert out["P+V1"][1]["discards"][0]["violations"] == ["MENTION_EVIDENCE:EVIDENCE_AMBIGUOUS"]
    assert out["P+V1+V2"][1]["status"] == "REJECTED_ALL_DISCARDED"


def test_v2_on_a08_uses_the_source_text_and_keeps_the_sentence_rule():
    doc, upstream = make(TEXT + " Surveillance continues in farms.")
    a06, _ = validation.evaluate_a06(
        a06_wire(doc, [m("date", "2030")], []), doc, upstream, NOW, "P"
    )
    upstream = {**upstream, "extraction": a06}
    wire = a08_wire(doc, [{"field": "prepared_text", "quote": FIRST.replace(NBH, "-")}])
    original, audit = validation.evaluate_a08(wire, doc, upstream, NOW, "original")
    assert original is None and audit["reason"] == "INVALID_LITERAL_EVIDENCE"
    summary, audit = validation.evaluate_a08(wire, doc, upstream, NOW, "V2")
    assert audit["status"] == "ACCEPTED" and audit["typographic_matches"] == 1
    assert summary["evidence"][0]["text"] == FIRST
    assert (summary["method"], summary["version"]) == (
        binding.A08_METHOD,
        binding.A08_VERSION,
    )
    both = a08_wire(doc, [{"field": "prepared_text", "quote": f"{FIRST} {SECOND}"}])
    for validator in ("original", "V2"):
        assert validation.evaluate_a08(both, doc, upstream, NOW, validator)[0] is None


# --- E2-C: ambiguous JSON and V1 -------------------------------------------------------


def _envelopes(doc: Any) -> list[str]:
    valid = json.loads(a06_wire(doc, [m("date", "2030")], []))
    duplicated = a06_wire(doc, [m("date", "2030")], []).replace(
        '"category": "date"', '"category": "date", "category": "date"'
    )
    nested = deepcopy(valid)
    nested["result"]["context_references"] = []
    del nested["context_references"]
    extra = deepcopy(valid)
    extra["reasoning"] = "x"
    wrong_id = deepcopy(valid)
    wrong_id["result"]["prepared_id"] = "0" * 64
    refs = deepcopy(valid)
    refs["context_references"] = [{"id": "0" * 64, "sha256": "0" * 64}]
    return [
        duplicated,
        json.dumps(valid) + " trailing",
        "```json\n" + json.dumps(valid) + "\n```",
        json.dumps(nested),
        json.dumps(extra),
        json.dumps(wrong_id),
        json.dumps(refs),
        json.dumps(valid["result"]),
    ]


def test_ambiguous_or_invalid_envelopes_are_rejected_in_every_variant_without_repair():
    doc, upstream = make()
    for wire in _envelopes(doc):
        for variant, (result, audit) in all_variants(wire, doc, upstream).items():
            assert result is None and audit["status"] == "REJECTED", (variant, wire[:40])
            assert audit["discards"] == [] and audit["typographic"] == []


def test_v1_never_brings_a_response_under_the_canonical_budget():
    doc, upstream = make()
    over = [m("date", "2030")] + [m("microorganism", f"Organism Q{i}") for i in range(100)]
    for variant, (result, audit) in all_variants(a06_wire(doc, over, []), doc, upstream).items():
        assert result is None and audit["status"] == "REJECTED", variant
        assert audit["reason"] == "EXTRACTION_BUDGET" and audit["discards"] == []


def test_v1_keeps_valid_elements_in_order_and_cascades_whole_events():
    doc, upstream = make()
    mentions = [
        m("resistance", "Antimicrobial resistance"),  # 0 kept
        m("microorganism", "Organism Q"),  # 1 not found -> discarded
        m("location", "Region Z"),  # 2 kept
        m("date", "2030"),  # 3 kept
        m("antimicrobial", "Drug Y", "normalized_title"),  # 4 field without text
        m("disease", "farm animals"),  # 5 category outside the contract
    ]
    events = [
        ev(FIRST, [0, 2, 3], location_index=2, date_index=3),  # kept
        ev(FIRST, [0, 1]),  # cascade: depends on mention 1
        ev(SECOND, [0]),  # mention 0 outside its clause (not local)
        ev(SECOND, []),  # no linked mention; also qualifier omitted
    ]
    wire = a06_wire(doc, mentions, events)
    result, audit = validation.evaluate_a06(wire, doc, upstream, NOW, "P+V1")
    assert audit["status"] == "PARTIAL" and audit["upstream_kind"] == "PARTIAL"
    assert [x["text"] for x in result["mentions"]] == [
        "Antimicrobial resistance",
        "Region Z",
        "2030",
    ]
    assert len(result["events"]) == 1
    kept = result["events"][0]
    ids = [x["mention_id"] for x in result["mentions"]]
    assert list(kept["mention_ids"]) == ids
    assert (kept["location_id"], kept["date_id"]) == (ids[1], ids[2])
    discards = {(d["group"], d["index"]): d for d in audit["discards"]}
    assert discards[("mentions", 1)]["violations"] == ["MENTION_EVIDENCE:EVIDENCE_NOT_FOUND"]
    assert discards[("mentions", 4)]["violations"] == ["MENTION_EVIDENCE:EVIDENCE_NOT_FOUND"]
    assert discards[("mentions", 5)]["violations"] == ["MENTION_CATEGORY"]
    assert discards[("events", 1)]["cascade_from_mentions"] == [1]
    assert "EVENT_CASCADE_DISCARDED_MENTION" in discards[("events", 1)]["violations"]
    assert "EVENT_LINK_NOT_LOCAL:0" in discards[("events", 2)]["violations"]
    assert {"EVENT_NO_LINKED_MENTION", "EVENT_QUALIFIER_OMITTED:negation"} <= set(
        discards[("events", 3)]["violations"]
    )
    assert audit["counts"] == {
        "mentions_proposed": 6,
        "events_proposed": 4,
        "mentions_kept": 3,
        "events_kept": 1,
    }
    # Conditions 2 and 3: PARTIAL lives only in the audit; the result is exactly the
    # canonical result of a response that had proposed only the kept elements.
    direct = a06_wire(
        doc,
        [mentions[0], mentions[2], mentions[3]],
        [ev(FIRST, [0, 1, 2], location_index=1, date_index=2)],
    )
    expected, _ = validation.evaluate_a06(direct, doc, upstream, NOW, "P")
    assert expected["result_sha256"] == result["result_sha256"]
    assert "PARTIAL" not in json.dumps(result) and "variant" not in json.dumps(result)
    assert set(result) == set(expected)


def test_v1_never_drops_a_link_alone_and_handles_duplicates_and_attributes():
    doc, upstream = make()
    mentions = [m("location", "Region Z"), m("location", "Region Z"), m("date", "2030")]
    events = [
        ev(FIRST, [0, 2], location_index=2),  # date mention as location: unsupported
        ev(FIRST, [1]),  # depends on the duplicate mention: cascade
        ev(FIRST, [0], date_index=2),  # attribute not in mention_indices
        ev(FIRST, [0, 0]),  # duplicate link
    ]
    result, audit = validation.evaluate_a06(
        a06_wire(doc, mentions, events), doc, upstream, NOW, "P+V1"
    )
    assert audit["status"] == "PARTIAL" and not result["events"]
    violations = {(d["group"], d["index"]): d["violations"] for d in audit["discards"]}
    assert violations[("mentions", 1)] == ["MENTION_DUPLICATE"]
    assert "EVENT_ATTRIBUTE_UNSUPPORTED:location_index" in violations[("events", 0)]
    assert violations[("events", 1)] == ["EVENT_CASCADE_DISCARDED_MENTION"]
    assert "EVENT_ATTRIBUTE_UNSUPPORTED:date_index" in violations[("events", 2)]
    assert violations[("events", 3)] == ["EVENT_DUPLICATE_LINK"]
    assert not audit["v1_residual_rejection"]


def test_v1_all_discarded_is_rejected_but_an_original_empty_answer_is_accepted():
    doc, upstream = make()
    wire = a06_wire(doc, [m("microorganism", "Organism Q")], [ev(FIRST, [0])])
    result, audit = validation.evaluate_a06(wire, doc, upstream, NOW, "P+V1")
    assert result is None and audit["status"] == "REJECTED_ALL_DISCARDED"
    for variant, (result, audit) in all_variants(a06_wire(doc, [], []), doc, upstream).items():
        assert audit["status"] == "ACCEPTED" and audit["upstream_kind"] == "EMPTY", variant
        assert not result["mentions"] and result["state"] == "NO_SUPPORTED_EXTRACTION"


def test_v1_plus_v2_recovers_then_discards_and_records_both():
    doc, upstream = make()
    mentions = [m("microorganism", "Organism-X"), m("microorganism", "Organism Q")]
    out = all_variants(a06_wire(doc, mentions, []), doc, upstream)
    assert [out[v][1]["status"] for v in validation.VARIANTS] == [
        "REJECTED",
        "REJECTED",
        "REJECTED_ALL_DISCARDED",
        "PARTIAL",
    ]
    result, audit = out["P+V1+V2"]
    assert [x["text"] for x in result["mentions"]] == [f"Organism{NBH}X"]
    assert audit["typographic_matches"] == 1 and len(audit["discards"]) == 1
    assert audit["verdict_after_v2"]["accepted"] is False


# --- E2-E: the four dedup conditions --------------------------------------------------


def test_condition_1_an_accepted_response_is_identical_in_every_variant():
    doc, upstream = make()
    wire = a06_wire(
        doc,
        [m("resistance", "Antimicrobial resistance"), m("location", "Region Z")],
        [ev(FIRST, [0, 1], location_index=1)],
    )
    out = all_variants(wire, doc, upstream)
    hashes = {out[v][0]["result_sha256"] for v in validation.VARIANTS}
    assert len(hashes) == 1
    for result, audit in out.values():
        assert audit["status"] == "ACCEPTED" and audit["discards"] == []
        assert (result["method"], result["version"]) == (binding.A06_METHOD, binding.A06_VERSION)
    canonical, _ = c1v2_parse("extraction", wire, doc, NO_CONTEXT, upstream, NOW)
    assert canonical["method"] == "s49-llm-selection"  # P itself is the unchanged C1-v2
    assert canonical["mentions"][0]["mention_id"] != out["P"][0]["mentions"][0]["mention_id"]


def test_a08_request_hash_follows_the_a06_content_only():
    doc, upstream = make()
    wire = a06_wire(doc, [m("location", "Region Z"), m("date", "2030")], [])
    result, _ = validation.evaluate_a06(wire, doc, upstream, NOW, "P+V1+V2")

    def sha(extraction: dict) -> str:
        value = prompts.request("summarization", doc, {**upstream, "extraction": extraction})
        return prompts.request_sha256(prompts.payload(value, doc))

    reference = sha(result)
    assert sha(deepcopy(result)) == reference
    assert sha({**result, "created_at": NOW.isoformat()}) == reference
    assert sha({**result, "version": "other"}) != reference
    assert sha({**result, "mentions": result["mentions"][::-1]}) != reference
    assert sha({**result, "status": "PARTIAL"}) != reference
    assert sha({**result, "mentions": result["mentions"][:1]}) != reference


def _document(rank: int, wire_of: Any, text: str = TEXT) -> dict[str, Any]:
    doc, upstream = make(text, index=rank)
    variants = phases.a06_variants("SUCCEEDED", wire_of(doc), doc, upstream, NOW)
    return {
        "rank": rank,
        "candidate_id": f"c{rank:02d}",
        "document": doc,
        "classification": upstream["classification"],
        "variants": variants,
    }


def _accepted(doc: Any) -> str:
    return a06_wire(doc, [m("date", "2030")], [])


def _worst(doc: Any) -> str:
    """Rejected by P: a hyphen variant, a valid mention and an unfindable one."""
    mentions = [m("microorganism", "Organism-X"), m("date", "2030"), m("date", "2031")]
    return a06_wire(doc, mentions, [])


def test_ceiling_one_pair_when_p_accepts_and_two_at_most_when_it_rejects():
    accepted = phases.plan_a08([_document(r, _accepted) for r in phases.P13])
    assert accepted["status"] == "READY" and accepted["pairs_total"] == 13
    assert set(accepted["pairs_per_document"].values()) == {1}
    assert all(p["variants"] == list(validation.VARIANTS) for p in accepted["pairs"])
    worst = phases.plan_a08([_document(r, _worst) for r in phases.P13])
    # V1 alone and V1+V2 differ; P+V2 is rejected: 2 pairs per document, 26 in total.
    assert worst["status"] == "READY" and worst["pairs_total"] == 26
    assert set(worst["pairs_per_document"].values()) == {2}
    order = [(p["variants"][0], p["rank"]) for p in worst["pairs"]]
    assert order == sorted(order, key=lambda x: (validation.VARIANTS.index(x[0]), x[1]))
    # V2 alone suffices: P+V2 and P+V1+V2 share one call, P+V1 keeps its own.
    hyphen = phases.plan_a08(
        [_document(1, lambda d: a06_wire(d, [m("microorganism", "Organism-X")], []))]
    )
    assert [p["variants"] for p in hyphen["pairs"]] == [["P+V2", "P+V1+V2"]]
    links = {(x["rank"], x["variant"]): x for x in hyphen["links"]}
    assert links[(1, "P")]["pair"] is None
    assert links[(1, "P+V1")]["a06_status"] == "REJECTED_ALL_DISCARDED"
    assert links[(1, "P+V2")]["a08_validator"] == "V2"


def test_differences_are_never_suppressed_and_the_ceiling_blocks_before_any_call():
    def wire(doc: Any) -> str:
        return a06_wire(doc, [m("location", "Region Z"), m("date", "2031")], [])

    plan = phases.plan_a08([_document(1, wire)])
    assert plan["pairs_total"] == 1  # P+V1 and P+V1+V2: same partial content
    entry = _document(1, _accepted)
    defect = deepcopy(entry)
    for i, variant in enumerate(validation.VARIANTS):
        result = deepcopy(entry["variants"]["P"]["result"])
        result["mentions"][0]["rule_id"] = f"defect-{i}"
        defect["variants"][variant]["result"] = result
    blocked = phases.plan_a08([defect])
    assert blocked["status"] == "BLOCKED" and blocked["pairs_total"] == 4
    assert blocked["blocked"] == ["C1V3_A08_PAIRS_PER_DOCUMENT_ABOVE_CEILING"]
    many = []
    for rank in range(1, 14):
        copy = deepcopy(defect)
        copy["rank"] = rank
        for variant in ("P", "P+V2", "P+V1"):
            copy["variants"][variant]["result"]["mentions"][0]["rule_id"] = f"{variant}-{rank}"
        many.append(copy)
    assert "C1V3_A08_PAIRS_ABOVE_CEILING" in phases.plan_a08(many)["blocked"]
    with pytest.raises(ContractError, match="C1V3_A08_PHASE_BLOCKED"):
        phases.apply_budget(blocked, 10)


def test_broken_dedup_invariant_fails_closed(monkeypatch):
    doc, upstream = make()
    real = validation.evaluate_a06

    def drifting(wire, doc, upstream, instant, variant):
        result, audit = real(wire, doc, upstream, instant, variant)
        if variant == "P+V1" and result is not None:
            result = {**result, "result_sha256": "0" * 64}
        return result, audit

    monkeypatch.setattr(phases, "evaluate_a06", drifting)
    with pytest.raises(ContractError, match="C1V3_DEDUP_INVARIANT_BROKEN"):
        phases.a06_variants("SUCCEEDED", _accepted(doc), doc, upstream, NOW)


# --- E2-D: budget, A08 traceability, operational states --------------------------------


def test_budget_below_the_ceiling_marks_pairs_and_variants():
    documents = [_document(r, _worst) for r in (1, 3)]
    plan = phases.plan_a08(documents)
    cut = phases.apply_budget(plan, 3)
    assert cut["executed"] == [p["key"] for p in plan["pairs"][:3]]
    assert cut["ineligible_variants"] == ["P+V1+V2"]
    outcomes = phases.a08_variants(plan, documents, {}, set(cut["executed"]))
    assert outcomes[(3, "P+V1+V2")]["status"] == phases.NOT_EVALUATED_BUDGET
    assert outcomes[(1, "P")]["status"] == phases.NOT_APPLICABLE
    assert outcomes[(1, "P+V1")]["status"] == phases.OPERATIONAL_FAILURE


def test_a08_outcomes_use_each_variants_pair_and_validator():
    documents = [_document(1, lambda d: a06_wire(d, [m("microorganism", "Organism-X")], []))]
    plan = phases.plan_a08(documents)
    (pair,) = plan["pairs"]
    doc = documents[0]["document"]
    hyphenated = a08_wire(doc, [{"field": "prepared_text", "quote": FIRST.replace(NBH, "-")}])
    responses = {pair["key"]: {"state": "INVALID_RESPONSE", "final": hyphenated, "instant": NOW}}
    outcomes = phases.a08_variants(plan, documents, responses)
    assert outcomes[(1, "P+V2")]["status"] == "ACCEPTED"
    assert outcomes[(1, "P+V2")]["upstream_kind"] == "COMPLETE"
    assert outcomes[(1, "P+V1+V2")]["result"] == outcomes[(1, "P+V2")]["result"]
    assert outcomes[(1, "P+V1")]["status"] == phases.NOT_APPLICABLE
    tampered = deepcopy(plan)
    tampered["pairs"][0]["request_sha256"] = "0" * 64
    with pytest.raises(ContractError, match="C1V3_A08_PAIR_MISMATCH"):
        phases.a08_variants(tampered, documents, responses)


@pytest.mark.parametrize(
    "state", ["NOT_CLAIMED", "CLAIMED", "UNCERTAIN", "RESPONSE_RETAINED", "OPERATIONAL_ERROR"]
)
def test_states_without_an_outcome_are_operational_failures(state):
    doc, upstream = make()
    final = None if state != "RESPONSE_RETAINED" else _accepted(doc)
    outcomes = phases.a06_variants(state, final, doc, upstream, NOW)
    assert {o["status"] for o in outcomes.values()} == {phases.OPERATIONAL_FAILURE}
    failed = {r: outcomes for r in (1, 3, 4)}
    assert phases.incomplete(failed, 0) and not phases.incomplete({1: outcomes}, 2)
    assert phases.incomplete({}, 3)


def test_populations_are_derived_from_the_sealed_shapes():
    def checkpoint(a05: str, label: str | None, a06: str) -> dict:
        return {
            "result": {
                "stages": {
                    "A05": {"status": a05, "result": {"label": label} if label else None},
                    "A06": {"status": a06},
                }
            }
        }

    c1, c0 = {"checkpoints": []}, {"results": {"rows": []}}
    for rank in range(1, 24):
        if rank == 2:
            c1["checkpoints"].append(checkpoint("OPERATIONAL_ERROR", None, "SKIPPED"))
        elif rank in phases.P13:
            c1["checkpoints"].append(
                checkpoint("SUCCEEDED", "relevant", "SUCCEEDED" if rank in phases.P7 else "INVALID")
            )
        else:
            c1["checkpoints"].append(checkpoint("SUCCEEDED", "irrelevant", "SKIPPED"))
        c0_a06 = "SUCCEEDED" if rank in phases.P10 or rank == 2 else "SKIPPED"
        c0["results"]["rows"].append({"stages": {"A06": {"status": c0_a06}}})
    assert phases.verify_populations(c1, c0)["P13"] == phases.P13
    c0["results"]["rows"][0]["stages"]["A06"]["status"] = "SUCCEEDED"
    with pytest.raises(ContractError, match="C1V3_POPULATIONS_CHANGED"):
        phases.verify_populations(c1, c0)


# --- E2-F: tokens, registry reuse, immutability ---------------------------------------


class Counted:
    def __init__(self, prompt: int, reserve: int = 1024, failure: bool = False) -> None:
        self.prompt, self.reserve, self.failure = prompt, reserve, failure

    def check(self, payload: dict, consumed: int) -> dict:
        del payload, consumed
        if self.failure:
            raise ContractError("S49_CONTEXT_WINDOW_EXCEEDED")
        return {"prompt_tokens": self.prompt, "output_reserve_tokens": self.reserve}


def test_exact_token_ceiling_per_call():
    doc, upstream = make()
    item = {"payload": prompts.payload(prompts.request("extraction", doc, upstream), doc)}
    assert phases.token_counts(item, Counted(4096)) == (4096, 1024)
    for preflight, code in (
        (Counted(4097), "C1V3_PROMPT_TOKEN_CEILING"),
        (Counted(10, 512), "C1V3_OUTPUT_RESERVE_MISMATCH"),
        (Counted(0), "C1V3_TOKEN_COUNT_INVALID"),
        (Counted(10, failure=True), "C1V3_TOKEN_PREFLIGHT_FAILED"),
    ):
        with pytest.raises(ContractError, match=code):
            phases.token_counts(item, preflight)


def test_the_unchanged_f_registry_claims_each_c1v3_item_once(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    (tmp_path / "data").mkdir()
    items = []
    for rank in (1, 3, 4, 6):
        doc, upstream = make(index=rank)
        stage_request = prompts.request("extraction", doc, upstream)
        payload = prompts.payload(stage_request, doc)
        items.append(
            {
                "key": f"r{rank:02d}-A06",
                "rank": rank,
                "stage": "A06",
                "request_sha256": prompts.request_sha256(payload),
                "payload": payload,
            }
        )
    counts = {i["key"]: (1500, 1024) for i in items}
    with pytest.raises(ContractError, match="C1V3_TOKEN_BUDGET_EXCEEDED"):
        phases.registry_manifest(items, counts, tmp_path / "data" / "a06", 10_000)
    manifest = phases.registry_manifest(items, counts, tmp_path / "data" / "a06", 10_096)
    assert manifest["groups"] == [["r01-A06", "r03-A06", "r04-A06"], ["r06-A06"]]
    registry = Registry(manifest)
    first = items[0]
    registry.claim(
        first["key"],
        session_id="s1",
        request_sha256=first["request_sha256"],
        prompt_tokens=1500,
        output_reserve_tokens=1024,
    )
    with pytest.raises(ContractError, match="F_ITEM_ALREADY_CLAIMED"):
        registry.claim(
            first["key"],
            session_id="s2",
            request_sha256=first["request_sha256"],
            prompt_tokens=1500,
            output_reserve_tokens=1024,
        )
    assert registry.state(first["key"]) == "CLAIMED"
    registry.transport_started(first["key"], "s1")
    assert registry.state(first["key"]) == "UNCERTAIN"
    generation = Generation(
        final="{}",
        usage={"prompt_tokens": 1500, "completion_tokens": 3},
        provenance="LIVE",
        request_sha256=first["request_sha256"],
        endpoint_sent=True,
        duration_seconds=1.0,
    )
    digest = registry.retain(first["key"], generation)
    path = tmp_path / "data" / "a06" / "items" / first["key"] / "response.json"
    assert stat.S_IMODE(path.stat().st_mode) == 0o600 and len(digest) == 64
    assert registry.state(first["key"]) == "RESPONSE_RETAINED"
    with pytest.raises(ContractError):
        registry.retain(first["key"], generation)
    with pytest.raises(ContractError, match="F_TOKEN_BUDGET_EXCEEDED"):
        Registry({**manifest, "max_total_tokens": 3000}).claim(
            "r03-A06",
            session_id="s1",
            request_sha256=items[1]["request_sha256"],
            prompt_tokens=1500,
            output_reserve_tokens=1024,
        )


def test_evaluation_is_pure_deterministic_and_leaves_its_inputs_untouched():
    doc, upstream = make()
    wire = a06_wire(doc, [m("microorganism", "Organism-X"), m("date", "2031")], [])
    before = (wire, deepcopy(upstream), doc.to_mapping())
    first = all_variants(wire, doc, upstream)
    second = all_variants(wire, doc, upstream)
    assert json.dumps(first, sort_keys=True, default=str) == json.dumps(
        second, sort_keys=True, default=str
    )
    assert (wire, upstream, doc.to_mapping()) == before
    for _, audit in first.values():
        assert audit["response_sha256"] == fingerprint(wire)
    with pytest.raises(ContractError, match="C1V3_UNKNOWN_VARIANT"):
        validation.evaluate_a06(wire, doc, upstream, NOW, "V3")
    with pytest.raises(ContractError, match="C1V3_UNKNOWN_A08_VALIDATOR"):
        validation.evaluate_a08(wire, doc, upstream, NOW, "V1")


def test_items_rebuild_sealed_upstreams_without_writing(monkeypatch):
    doc, upstream = make()
    sealed = {
        "prepared_sha256": doc.output_sha256,
        "candidate_id": "c01",
        "stages": {"A05": {"status": "SUCCEEDED", "result": upstream["classification"]}},
    }
    row = {"prepared": doc.to_mapping(), "candidate": {"example_id": "c01"}}
    monkeypatch.setattr(phases, "_selected", lambda corpus: [row] * 23)
    c1 = {"checkpoints": [{"result": sealed}] * 23}
    items = phases.a06_items({}, c1)
    assert [i["rank"] for i in items] == list(phases.P13)
    assert all(i["prompt"] == prompts.H1_PROMPT_ID for i in items)
    expected = prompts.request_sha256(
        prompts.payload(prompts.request("extraction", doc, upstream), doc)
    )
    assert {i["request_sha256"] for i in items} == {expected}
    with pytest.raises(ContractError, match="C1V3_UPSTREAM_NOT_SEALED"):
        phases.a08_iso_items({}, c1)
    bad = {**sealed, "prepared_sha256": "0" * 64}
    with pytest.raises(ContractError, match="C1V3_PREPARED_DOCUMENT_MISMATCH"):
        phases.a06_items({}, {"checkpoints": [{"result": bad}] * 23})


# --- analysis script: classes, H0 invariants, provenance --------------------------------


def _script() -> Any:
    sys.path.insert(0, str(ROOT / "scripts"))
    import s51_c1v3_analysis

    return s51_c1v3_analysis


def test_a06_classes_follow_the_first_matching_e1_rule():
    script = _script()
    cases = [
        (("FALHA_OPERACIONAL", 0, 3, 0), "FALHA_OPERACIONAL"),
        (("A08_NOT_EVALUATED_BUDGET", 0, 3, 0), "FALHA_OPERACIONAL"),
        (("REJECTED_ALL_DISCARDED", 0, 3, 0), "REJEITADA"),
        (("ACCEPTED", 0, 0, 0), "VAZIA_JUSTIFICADA"),
        (("ACCEPTED", 0, 2, 0), "VAZIA_INJUSTIFICADA"),
        (("PARTIAL", 2, 0, 0), "MENCOES_SEM_REFERENCIA_CENTRAL"),
        (("ACCEPTED", 2, 3, 0), "NAO_INFORMATIVA"),
        (("PARTIAL", 2, 3, 2), "PARCIALMENTE_INFORMATIVA"),
        (("ACCEPTED", 4, 3, 3), "INFORMATIVA"),
    ]
    for arguments, expected in cases:
        assert script.a06_class(*arguments) == expected
    assert script.contractual_coverage("REJECTED", 3, 0) == 0.0
    assert script.contractual_coverage("ACCEPTED", 0, 0) is None
    assert script.contractual_coverage("PARTIAL", 4, 1) == 0.25
    with pytest.raises(script.AnalysisError, match="CLASS_INPUT_INVALID"):
        script.a06_class("ACCEPTED", 1, 1, 2)


def test_h0_invariants_catch_leaks_inexact_spans_and_wide_normalization():
    script = _script()
    doc, upstream = make()
    wire = a06_wire(doc, [m("microorganism", "Organism-X"), m("date", "2031")], [])
    out = all_variants(wire, doc, upstream)
    for result, audit in out.values():
        assert script.invariant_violations(doc, result, audit) == []
    result, audit = deepcopy(out["P+V1+V2"])
    assert script.invariant_violations(doc, {**result, "variant": "P+V1+V2"}, audit) == [
        "VARIANT_METADATA_IN_RESULT"
    ]
    moved = deepcopy(result)
    moved["mentions"][0]["evidence"]["start"] += 1
    assert "SPAN_NOT_EXACT" in script.invariant_violations(doc, moved, audit)
    wide = deepcopy(audit)
    wide["typographic"][0]["model_quote"] = "Organism X"
    assert "V2_BEYOND_HYPHENS" in script.invariant_violations(doc, result, wide)
    hidden = deepcopy(audit)
    hidden["discards"] = []
    assert "DISCARD_NOT_RECORDED" in script.invariant_violations(doc, result, hidden)


def test_the_c1v2_analysis_script_bound_by_f4_and_q_is_untouched():
    script = _script()
    assert script.file_sha256(ROOT / script.C1V2_SCRIPT) == script.C1V2_SCRIPT_SHA256


# --- E3 ----------------------------------------------------------------------------


def test_e3_is_write_once_deterministic_and_bound_to_its_evidence(authored_corpus):
    from test_s51_c1v2_offline_analysis import _f4_fixture

    script = _script()
    f = _f4_fixture(authored_corpus, {1: "INVALID"})
    inputs = script.c1v2.f4_integrity(f.frozen, f.c1, *f.paths, None, None)
    preflight = Counted(1800)
    # The producer must equal the reference commit byte for byte: with uncommitted
    # producer files the check refuses, as it must.
    dirty = subprocess.run(
        ["git", "-C", str(ROOT), "status", "--porcelain", "--", "extensions/s51_b_c1v3"],
        capture_output=True,
        text=True,
        check=True,
    ).stdout.strip()
    if dirty:
        with pytest.raises(script.AnalysisError, match="E3_PRODUCER_DIFFERS_FROM_REFERENCE"):
            script.e3_provenance(f.frozen, f.c1, inputs, preflight, None, "HEAD")
    else:
        checked = script.e3_provenance(f.frozen, f.c1, inputs, preflight, None, "HEAD")
        assert checked["producer_equal_to_reference_commit"]
    provenance = script.e3_provenance(f.frozen, f.c1, inputs, preflight, None, None)
    result = script.e3_regression(f.frozen, f.c1, inputs, preflight, f.root / "e3", provenance)
    summary = result["summary"]
    assert summary["responses"] == {"A06": 2, "A08": 3}
    assert summary["p_reproduces_f3"] == 5 and summary["failed_checks"] == []
    assert summary["envelope_rejections"] == [f.keys[1]]
    assert [h["agent"] for h in summary["historical"]] == ["A05"]
    # The accepted A06 answer is identical in every variant: one A08 pair, never sent.
    assert summary["a08_upstreams"]["pairs_total"] == 1
    assert summary["a08_upstreams"]["official_plan"]["status"] == "READY"
    upstreams = json.loads((f.root / "e3" / "a08-upstreams.json").read_text())
    assert upstreams["executed"] is False and len(upstreams["requests"]) == 4
    manifest = json.loads((f.root / "e3" / "manifest.json").read_text())
    assert manifest["files"] == result["files"]
    for name in [*result["files"], "manifest.json"]:
        assert stat.S_IMODE((f.root / "e3" / name).stat().st_mode) == 0o600
    again = script.e3_regression(f.frozen, f.c1, inputs, preflight, f.root / "e3-2", provenance)
    assert again["files"] == result["files"]
    with pytest.raises(script.AnalysisError, match="E3_OUTPUT_EXISTS"):
        script.e3_regression(f.frozen, f.c1, inputs, preflight, f.root / "e3", provenance)
    f4 = f.root / "f4"
    f4.mkdir()
    (f4 / "compiled.json").write_text("{}")
    digest = script.file_sha256(f4 / "compiled.json")
    (f4 / "f4-manifest.json").write_text(json.dumps({"files": {"compiled.json": digest}}))
    assert script.e3_provenance(f.frozen, f.c1, inputs, preflight, f4, None)["f4_outputs"]
    (f4 / "compiled.json").write_text("{ }")
    with pytest.raises(script.AnalysisError, match="E3_F4_OUTPUT_CHANGED"):
        script.e3_provenance(f.frozen, f.c1, inputs, preflight, f4, None)
