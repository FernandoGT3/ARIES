"""S51-B C1-v3: offline, read-only checks and analysis helpers (E1 sections 10, 15, 16).

Subcommands (every private path is an argument; nothing private lives in Git):

  check          integrity: frozen E1, the C1-v2 producer, the C1 session and F software
                 signatures against the sealed dossiers, E23, C1-v2, C0 and the fixed
                 populations P13/P10/P7
  plan           the 13 A06 (H1) and 7 A08-iso (H3) requests, exact local token counts
                 (llama-tokenize, no generation) and the 4,096-token ceiling; prints only
  regression-f3  E2 regression over the responses retained by F3: H0 invariants of every
                 variant (P reproduces each sealed verdict). It reports invariant checks
                 only; the V-F results belong to the formal offline regression (E3)
  qv2-*          E4 Q-v2: a|b1|b2 x prepare|check|seal, and reveal (engine in
                 s51_c1v3_qv2.py); prepares packages and checks/seals outputs that
                 evaluator sessions write; never starts a session or judges anything
  e3             E3 V-F regression: every variant over the 6 A06 and 5 A08 F3 responses,
                 per element, V1/V2 interaction checks and the A08 requests the accepted
                 A06 outcomes would produce (exact tokens, never sent); write-once output

It imports the helpers of `scripts/s51_c1v2_offline_analysis.py`, whose bytes are bound
by the F4 and Q provenance and are never modified. No inference, network, GCP, claim or
write to a sealed artifact happens here. Structural validity is not scientific quality.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
for _path in ("src", "extensions", "experimental", "scripts"):
    if str(ROOT / _path) not in sys.path:
        sys.path.insert(0, str(ROOT / _path))

import s51_c1v2_offline_analysis as c1v2  # noqa: E402
from s37_gcp.config import Settings  # noqa: E402
from s37_gcp.protocol import request as base_request  # noqa: E402
from s39_p.storage import unseal  # noqa: E402
from s51_b_c1_diagnostic import authorization as f_authorization  # noqa: E402
from s51_b_c1_diagnostic import binding as f_binding  # noqa: E402
from s51_b_c1_operational import driver  # noqa: E402
from s51_b_c1v3 import binding, phases, prompts, validation  # noqa: E402

from aries.classification.contracts import ClassificationResult  # noqa: E402
from aries.contracts import ContractError  # noqa: E402
from aries.extraction.contracts import ExtractionResult  # noqa: E402
from aries.preprocessing.contracts import PreparedDocument, fingerprint  # noqa: E402
from aries.summarization.baseline import sentences  # noqa: E402
from aries.summarization.contracts import SummaryResult  # noqa: E402

C1V2_SCRIPT = "scripts/s51_c1v2_offline_analysis.py"
C1V2_SCRIPT_SHA256 = "5fc2d7999c2e658be15900d835ff00cd1d944732728406b6ce18c52d71354c28"
HYPHENS = {"‐", "‑", "-"}
A06_CLASSES = (
    "FALHA_OPERACIONAL",
    "REJEITADA",
    "VAZIA_JUSTIFICADA",
    "VAZIA_INJUSTIFICADA",
    "MENCOES_SEM_REFERENCIA_CENTRAL",
    "NAO_INFORMATIVA",
    "PARCIALMENTE_INFORMATIVA",
    "INFORMATIVA",
)
NO_RESPONSE = {phases.OPERATIONAL_FAILURE, phases.NOT_EVALUATED_BUDGET}
REJECTIONS = {validation.REJECTED, validation.ALL_DISCARDED}


class AnalysisError(RuntimeError):
    """Integrity or invariant precondition not met; nothing is written."""


def _require(condition: bool, code: str) -> None:
    if not condition:
        raise AnalysisError(code)


def file_sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


# --- E1 section 10: A06 classes (pure; C* comes from the sealed Q-v2 stage A) ----------


def a06_class(status: str, mentions: int, central: int, covered: int) -> str:
    """First matching rule of the E1 table; `covered` counts items of C* covered."""
    _require(0 <= covered <= central and mentions >= 0, "CLASS_INPUT_INVALID")
    if status in NO_RESPONSE:
        return A06_CLASSES[0]
    if status in REJECTIONS:
        return A06_CLASSES[1]
    _require(status in {validation.ACCEPTED, validation.PARTIAL}, "CLASS_STATUS_UNKNOWN")
    if mentions == 0:
        return A06_CLASSES[2] if central == 0 else A06_CLASSES[3]
    if central == 0:
        return A06_CLASSES[4]
    if covered == 0:
        return A06_CLASSES[5]
    return A06_CLASSES[6] if covered < central else A06_CLASSES[7]


def contractual_coverage(status: str, central: int, covered: int) -> float | None:
    """|I_rec|/|C*|, 0 for classes 0 and 1, undefined without central items."""
    if status in NO_RESPONSE | REJECTIONS:
        return 0.0
    return None if central == 0 else covered / central


# --- H0 invariants over one evaluated response -----------------------------------------


def _spans(result: dict[str, Any]) -> list[tuple[str, dict[str, Any]]]:
    if "mentions" in result:
        return [(m["text"], m["evidence"]) for m in result["mentions"]] + [
            (e["text"], e["evidence"]) for e in result["events"]
        ]
    return [(e["text"], e["span"]) for e in result["evidence"]]


def invariant_violations(
    document: PreparedDocument,
    result: dict[str, Any] | None,
    audit: dict[str, Any],
) -> list[str]:
    """E1 section 15 over one variant: exact spans, V2 limits, no leak, recorded discards."""
    found: list[str] = []
    for item in audit["typographic"]:
        if item["verdict_after"] != validation.MATCH:
            continue
        source, quote = item["source_text"], item["model_quote"]
        text = getattr(document, item["field"]) or ""
        if (
            len(source) != len(quote)
            or text[item["start"] : item["end"]] != source
            or any(a != b and not {a, b} <= HYPHENS for a, b in zip(source, quote, strict=True))
        ):
            found.append("V2_BEYOND_HYPHENS")
    if result is None:
        if audit["status"] not in REJECTIONS:
            found.append("STATUS_WITHOUT_RESULT")
        return found
    for text, span in _spans(result):
        field = getattr(document, span["field"]) or ""
        if field[span["start"] : span["end"]] != text:
            found.append("SPAN_NOT_EXACT")
    # No variant metadata: the result round-trips exactly through the existing contract.
    contract = ExtractionResult if "mentions" in result else SummaryResult
    try:
        clean = contract.from_mapping(result).to_mapping() == result
    except (ContractError, KeyError, TypeError):
        clean = False
    if not clean:
        found.append("VARIANT_METADATA_IN_RESULT")
    if "mentions" in result:
        if (result["method"], result["version"]) != (binding.A06_METHOD, binding.A06_VERSION):
            found.append("PRODUCER_IDENTITY")
        if any(m["normalized"] is not None for m in result["mentions"]):
            found.append("NORMALIZED_USED")
        counts = audit["counts"]
        if counts is not None:
            proposed = counts["mentions_proposed"] + counts["events_proposed"]
            kept = counts["mentions_kept"] + counts["events_kept"]
            if proposed - kept != len(audit["discards"]):
                found.append("DISCARD_NOT_RECORDED")
    elif (result["method"], result["version"]) != (binding.A08_METHOD, binding.A08_VERSION):
        found.append("PRODUCER_IDENTITY")
    return found


# --- subcommands ---------------------------------------------------------------------


def _reopen(args: argparse.Namespace) -> tuple[dict[str, Any], dict[str, Any], Any]:
    return c1v2.reopen_inputs(
        args.corpus, args.corpus_sha256, args.c1_batch, args.c1_ledger, args.c0
    )


def check(args: argparse.Namespace) -> dict[str, Any]:
    e1 = binding.verify_preregistration()
    producer = binding.verify_c1v2_producer()
    c1_session = unseal(args.c1_dossier)["software"]
    f_session = unseal(args.f_dossier)["software"]
    _require(c1_session == driver.implementation(), "C1_SESSION_SIGNATURE_CHANGED")
    _require(f_session == f_binding.implementation(), "F_SIGNATURE_CHANGED")
    script = file_sha256(ROOT / C1V2_SCRIPT)
    _require(script == C1V2_SCRIPT_SHA256, "C1V2_ANALYSIS_SCRIPT_CHANGED")
    corpus, c1, c0 = _reopen(args)
    populations = phases.verify_populations(c1, c0)
    return {
        "e1_sha256": e1,
        "c1v2_producer_sha256": producer,
        "c1_session_signature_sha256": fingerprint(c1_session),
        "f_signature_sha256": fingerprint(f_session),
        "c1v3_software_sha256": fingerprint(binding.implementation()),
        "c1v2_analysis_script_sha256": script,
        "corpus_sha256": fingerprint(corpus),
        "c1_batch": f_authorization.batch_binding(c1),
        "c0_documents": len(c0["results"]["rows"]),
        "populations": {name: list(ranks) for name, ranks in populations.items()},
        "status": "VERIFIED",
    }


def plan(args: argparse.Namespace) -> dict[str, Any]:
    from s49.generative_tokens import LlamaCppTokenCounter
    from s49.token_preflight import Preflight, contract

    binding.verify_preregistration()
    corpus, c1, c0 = _reopen(args)
    phases.verify_populations(c1, c0)
    counter = LlamaCppTokenCounter(args.tokenizer_runtime, args.model)
    preflight = Preflight(contract(counter.identity, exact=True), counter)
    report: dict[str, Any] = {"ceiling": phases.MAX_PROMPT_TOKENS}
    for name, items in (
        ("a06", phases.a06_items(corpus, c1)),
        ("a08_iso", phases.a08_iso_items(corpus, c1)),
    ):
        rows = []
        for item in items:
            prompt, reserve = phases.token_counts(item, preflight)
            rows.append(
                {
                    "key": item["key"],
                    "prompt": item["prompt"],
                    "request_sha256": item["request_sha256"],
                    "prompt_tokens": prompt,
                    "output_reserve_tokens": reserve,
                }
            )
        tokens = [r["prompt_tokens"] for r in rows]
        report[name] = {
            "items": rows,
            "groups": phases.groups_of([r["key"] for r in rows]),
            "prompt_tokens": {"min": min(tokens), "max": max(tokens), "sum": sum(tokens)},
            "reserved_total": sum(tokens) + sum(r["output_reserve_tokens"] for r in rows),
        }
    return report


def _tree(root: Path) -> dict[str, str]:
    return {
        str(p.relative_to(root)): file_sha256(p) for p in sorted(root.rglob("*")) if p.is_file()
    }


def regression_f3(args: argparse.Namespace) -> dict[str, Any]:
    binding.verify_preregistration()
    corpus, c1, _ = _reopen(args)
    inputs = c1v2.f4_integrity(
        corpus, c1, args.diagnostic_authorization, args.gcp_authorization, None, None
    )
    root = Path(inputs["authorization"]["registry_directory"])
    before = _tree(root)
    checks, violations, evaluated = 0, [], 0
    for item in inputs["items"]:
        key, rank, stage = item["key"], item["rank"], item["stage"]
        if stage == "A05" or inputs["states"][key] not in phases.OBSERVED:
            continue
        folder = root / "items" / key
        outcome, response = unseal(folder / "outcome.json"), unseal(folder / "response.json")
        _, document, _, upstream = f_authorization.rebuild(corpus, c1, rank, stage)
        instant = c1v2._instant(outcome["started_at"])
        final = response["final"]
        if stage == "A06":
            runs = {
                v: validation.evaluate_a06(final, document, upstream, instant, v)
                for v in validation.VARIANTS
            }
            again = validation.evaluate_all_a06(final, document, upstream, instant)
            original = runs["P"][1]
        else:
            runs = {
                v: validation.evaluate_a08(final, document, upstream, instant, v)
                for v in ("original", "V2")
            }
            again = {
                v: validation.evaluate_a08(final, document, upstream, instant, v)
                for v in ("original", "V2")
            }
            original = runs["original"][1]
        verdict = original["verdict_original"]
        reproduced = (
            "SUCCEEDED" if verdict["accepted"] else "INVALID_RESPONSE",
            verdict["reason"],
        ) == (outcome["status"], outcome["reason"])
        checks += 1
        if not reproduced:
            violations.append(f"{key}:P_DIVERGES_FROM_SEALED_OUTCOME")
        checks += 1
        if json.dumps(runs, sort_keys=True, default=str) != json.dumps(
            again, sort_keys=True, default=str
        ):
            violations.append(f"{key}:NOT_DETERMINISTIC")
        if stage == "A06":
            try:
                phases._dedup_invariant(
                    {
                        v: {"status": a["status"], "result": r, "audit": a}
                        for v, (r, a) in runs.items()
                    }
                )
            except ContractError:
                violations.append(f"{key}:DEDUP_INVARIANT")
            checks += 1
        for variant, (result, audit) in runs.items():
            evaluated += 1
            checks += 1
            violations += [
                f"{key}:{variant}:{v}" for v in invariant_violations(document, result, audit)
            ]
    checks += 1
    if _tree(root) != before:
        violations.append("F3_REGISTRY_CHANGED")
    _require(file_sha256(ROOT / C1V2_SCRIPT) == C1V2_SCRIPT_SHA256, "C1V2_ANALYSIS_SCRIPT_CHANGED")
    return {
        "scope": "E2_REGRESSION_INVARIANTS_ONLY",
        "f_authorization_sha256": inputs["authorization_sha256"],
        "responses": sum(1 for i in inputs["items"] if i["stage"] != "A05"),
        "variant_evaluations": evaluated,
        "checks": checks,
        "violations": violations,
        "status": "PASS" if not violations else "FAIL",
        "note": "V-F results are not reported here; they belong to the formal E3 regression",
    }


# --- E3: offline V-F regression over the F3 responses -------------------------------

E3_SCHEMA = "s51-c1v3-e3-vf-regression-v1"
E3_SCOPE = "E3_VF_REGRESSION_STRUCTURAL_ONLY_NOT_SCIENTIFIC_CORRECTNESS"
E1_CEILING = {"a06": 13, "a08": 39, "total": 52}
DERIVED_CEILING = {"a06": 13, "a08": 26, "total": 39}
A08_VALIDATORS = ("original", "V2")
RESPONSE_CLASS = {
    validation.ACCEPTED: "INTEGRALMENTE_ACEITA",
    validation.PARTIAL: "PARCIALMENTE_ACEITA",
    validation.REJECTED: "INTEGRALMENTE_REJEITADA",
    validation.ALL_DISCARDED: "INTEGRALMENTE_REJEITADA",
}


def _overlapping(text: str, needle: str) -> int:
    count, start = 0, text.find(needle)
    while start >= 0:
        count += 1
        start = text.find(needle, start + 1)
    return count


def _located(document: PreparedDocument, value: Any, typo: dict[str, Any] | None) -> Any:
    """The span an element would be accepted at: exact, else the V2 match, else None."""
    if not isinstance(value, dict):
        return None
    verdict, located = validation._exact(document, value.get("field"), value.get("quote"))
    if verdict == "OK":
        return (located["field"], located["start"], located["end"])
    if typo is not None and typo["verdict_after"] == validation.MATCH:
        return (typo["field"], typo["start"], typo["end"])
    return None


def _variant_row(result: dict[str, Any] | None, audit: dict[str, Any]) -> dict[str, Any]:
    rules: dict[str, int] = {}
    for discard in audit.get("discards") or []:
        for violation in discard["violations"]:
            rule = violation.split(":")[0] + (
                ":" + violation.split(":")[1]
                if violation.startswith(("MENTION_EVIDENCE", "EVENT_EVIDENCE"))
                else ""
            )
            rules[rule] = rules.get(rule, 0) + 1
    row = {
        "status": audit["status"],
        "response_class": RESPONSE_CLASS[audit["status"]],
        "reason": audit["reason"],
        "verdict_original": audit["verdict_original"],
        "verdict_after_v2": audit.get("verdict_after_v2"),
        "typographic_matches": audit["typographic_matches"],
        "typographic": audit["typographic"],
        "result_sha256": audit["result_sha256"],
    }
    if audit["stage"] == "A06":
        row.update(
            {
                "upstream_kind": audit["upstream_kind"],
                "mentions_accepted": len(result["mentions"]) if result else 0,
                "events_accepted": len(result["events"]) if result else 0,
                "discards": audit["discards"],
                "discards_by_rule": dict(sorted(rules.items())),
                "counts": audit["counts"],
                "v1_residual_rejection": audit["v1_residual_rejection"],
            }
        )
    else:
        row["evidence_accepted"] = len(result["evidence"]) if result else 0
        row["summary_status"] = audit["summary_status"]
    return row


def _a06_detail(
    document: PreparedDocument,
    classification: dict[str, Any],
    final: str,
    runs: dict[str, tuple[dict[str, Any] | None, dict[str, Any]]],
) -> dict[str, Any]:
    """Per element verdicts, recovery tags and the V1/V2 interaction checks (section 5)."""
    decoded = validation._envelope(final, "extraction")
    checks: dict[str, Any] = {}
    statuses = {v: a["status"] for v, (_, a) in runs.items()}
    if decoded is None:
        _, problems = c1v2._decode(final)
        checks["envelope_rejected_in_every_variant"] = all(
            s == validation.REJECTED for s in statuses.values()
        ) and all(not a["discards"] and not a["typographic"] for _, a in runs.values())
        return {"decoded": False, "envelope_problems": problems, "elements": [], "checks": checks}
    groups = {g: decoded["result"][g] for g in ("mentions", "events")}
    typo = {(t["group"], t["index"]): t for t in runs["P+V2"][1]["typographic"]}
    discarded = {
        v: {(d["group"], d["index"]): d["violations"] for d in runs[v][1]["discards"]}
        for v in ("P+V1", "P+V1+V2")
    }
    v2_accepted = statuses["P+V2"] == validation.ACCEPTED
    p_accepted = statuses["P"] == validation.ACCEPTED

    def matched(group: str, index: int) -> bool:
        record = typo.get((group, index))
        return record is not None and record["verdict_after"] == validation.MATCH

    def kept(variant: str, group: str, index: int) -> bool:
        if runs[variant][0] is None:
            return False
        return (group, index) not in discarded.get(variant, {})

    elements = []
    for group, values in groups.items():
        for index, value in enumerate(values):
            data = value if isinstance(value, dict) else {}
            verdict, _ = validation._exact(document, data.get("field"), data.get("quote"))
            needs_v2 = matched(group, index)
            if group == "events":
                links = [
                    i
                    for i in [
                        *(data.get("mention_indices") or []),
                        data.get("location_index"),
                        data.get("date_index"),
                    ]
                    if type(i) is int and 0 <= i < len(groups["mentions"])
                ]
                needs_v2 = needs_v2 or any(matched("mentions", i) for i in links)
            final_kept = kept("P+V1+V2", group, index)
            if not final_kept:
                tag = "NOT_RECOVERED"
            elif p_accepted:
                tag = "LITERAL_IN_RESPONSE_ACCEPTED_BY_P"
            elif v2_accepted:
                tag = "TYPOGRAPHIC_ONLY" if needs_v2 else "LITERAL_IN_RESPONSE_SAVED_BY_V2"
            else:
                tag = "PARTIAL_AND_TYPOGRAPHIC" if needs_v2 else "PARTIAL_ONLY"
            elements.append(
                {
                    "group": group,
                    "index": index,
                    "category": data.get("category") or data.get("event_type"),
                    "field": data.get("field"),
                    "model_quote": data.get("quote"),
                    "exact_verdict": verdict,
                    "v2": typo.get((group, index)),
                    "v1_violations": discarded["P+V1"].get((group, index), []),
                    "v1_v2_violations": discarded["P+V1+V2"].get((group, index), []),
                    "kept_in": [
                        v
                        for v in validation.VARIANTS
                        if (v in ("P", "P+V2") and runs[v][0] is not None)
                        or (v in ("P+V1", "P+V1+V2") and kept(v, group, index))
                    ],
                    "recovery": tag,
                }
            )
    # V2: every accepted typographic match is unique and returns the source text.
    unique = True
    for record in typo.values():
        if record["verdict_after"] != validation.MATCH:
            continue
        text = getattr(document, record["field"]) or ""
        plain = text.translate(validation.HYPHENS)
        unique &= _overlapping(plain, record["model_quote"].translate(validation.HYPHENS)) == 1
        unique &= text[record["start"] : record["end"]] == record["source_text"]
    unmatched = [(g, i) for (g, i), r in typo.items() if r["verdict_after"] != validation.MATCH]
    ambiguous_kept = any(kept(v, g, i) for g, i in unmatched for v in ("P+V1", "P+V1+V2")) or (
        runs["P+V2"][0] is not None and bool(unmatched)
    )
    checks["v2_unique_and_source_text"] = unique
    checks["v2_no_ambiguous_or_unmatched_kept"] = not ambiguous_kept
    # V1: kept elements in the original order, links kept whole.
    order_ok, links_ok, cascade_ok = True, True, True
    for variant in ("P+V1", "P+V1+V2"):
        result = runs[variant][0]
        if result is None:
            continue
        use_typo = typo if variant == "P+V1+V2" else {}
        spans = {
            i: _located(document, m, use_typo.get(("mentions", i)))
            for i, m in enumerate(groups["mentions"])
        }
        expected_m = [
            spans[i] for i in range(len(groups["mentions"])) if kept(variant, "mentions", i)
        ]
        got_m = [
            (m["evidence"]["field"], m["evidence"]["start"], m["evidence"]["end"])
            for m in result["mentions"]
        ]
        kept_events = [(i, e) for i, e in enumerate(groups["events"]) if kept(variant, "events", i)]
        expected_e = [_located(document, e, use_typo.get(("events", i))) for i, e in kept_events]
        got_e = [
            (e["evidence"]["field"], e["evidence"]["start"], e["evidence"]["end"])
            for e in result["events"]
        ]
        order_ok &= expected_m == got_m and expected_e == got_e
        by_id = {
            m["mention_id"]: (m["evidence"]["field"], m["evidence"]["start"], m["evidence"]["end"])
            for m in result["mentions"]
        }
        for (_, original), produced in zip(kept_events, result["events"], strict=True):
            links_ok &= [spans[i] for i in original["mention_indices"]] == [
                by_id[i] for i in produced["mention_ids"]
            ]
            for key, target in (("location_index", "location_id"), ("date_index", "date_id")):
                expect = None if original[key] is None else spans[original[key]]
                links_ok &= expect == (
                    None if produced[target] is None else by_id[produced[target]]
                )
        for (group, index), violations in discarded[variant].items():
            if group != "events" or not isinstance(groups["events"][index], dict):
                continue
            event = groups["events"][index]
            links = [
                i
                for i in [
                    *(event.get("mention_indices") or []),
                    event.get("location_index"),
                    event.get("date_index"),
                ]
                if type(i) is int and 0 <= i < len(groups["mentions"])
            ]
            depends = any(("mentions", i) in discarded[variant] for i in links)
            cascade_ok &= depends == ("EVENT_CASCADE_DISCARDED_MENTION" in violations)
    checks["v1_original_order"] = order_ok
    checks["v1_links_kept_whole"] = links_ok
    checks["v1_cascade_recorded"] = cascade_ok
    kept_v1 = {(e["group"], e["index"]) for e in elements if "P+V1" in e["kept_in"]}
    kept_both = {(e["group"], e["index"]) for e in elements if "P+V1+V2" in e["kept_in"]}
    sha = {v: runs[v][1]["result_sha256"] for v in validation.VARIANTS}
    combination = runs["P+V1+V2"][0] is None or kept_v1 <= kept_both
    if v2_accepted:
        combination &= sha["P+V1+V2"] == sha["P+V2"]
    if not typo or not any(r["verdict_after"] == validation.MATCH for r in typo.values()):
        combination &= statuses["P+V1+V2"] == statuses["P+V1"] and sha["P+V1+V2"] == sha["P+V1"]
    checks["v1_v2_combination_consistent"] = combination
    final_ok = True
    for result, audit in runs.values():
        if result is None:
            continue
        try:
            ExtractionResult.from_mapping(result).validate(
                document, ClassificationResult.from_mapping(classification)
            )
        except ContractError:
            final_ok = False
        final_ok &= not invariant_violations(document, result, audit)
    checks["accepted_results_pass_final_canonical_contract"] = final_ok
    return {"decoded": True, "elements": elements, "checks": checks}


def _a08_detail(
    document: PreparedDocument,
    upstream: dict[str, Any],
    final: str,
    runs: dict[str, tuple[dict[str, Any] | None, dict[str, Any]]],
) -> dict[str, Any]:

    decoded = validation._envelope(final, "summarization")
    checks: dict[str, Any] = {}
    if decoded is None:
        _, problems = c1v2._decode(final)
        checks["envelope_rejected_in_every_validator"] = all(
            a["status"] == validation.REJECTED for _, a in runs.values()
        )
        return {"decoded": False, "envelope_problems": problems, "elements": [], "checks": checks}
    typo = {t["index"]: t for t in runs["V2"][1]["typographic"]}
    elements = []
    for index, value in enumerate(decoded["result"]["evidence"]):
        data = value if isinstance(value, dict) else {}
        verdict, _ = validation._exact(document, data.get("field"), data.get("quote"))
        span = _located(document, data, typo.get(index))
        unit = None
        if span is not None:
            text = getattr(document, span[0]) or ""
            units = {(s.span.start, s.span.end) for s in sentences(text, span[0])}
            inside = sum(1 for s, e in units if span[1] <= s and e <= span[2])
            unit = (
                "ONE_SENTENCE_UNIT"
                if (span[1], span[2]) in units
                else "ENTIRE_FIELD"
                if (span[1], span[2]) == (0, len(text))
                else f"NOT_COMPLETE_UNIT:{inside}_UNITS_INSIDE"
            )
        elements.append(
            {
                "index": index,
                "field": data.get("field"),
                "model_quote": data.get("quote"),
                "exact_verdict": verdict,
                "v2": typo.get(index),
                "unit": unit,
                "recovery": "TYPOGRAPHIC_ONLY"
                if runs["V2"][0] is not None
                and runs["original"][0] is None
                and typo.get(index, {}).get("verdict_after") == validation.MATCH
                else None,
            }
        )
    unique = all(
        _overlapping(
            (getattr(document, r["field"]) or "").translate(validation.HYPHENS),
            r["model_quote"].translate(validation.HYPHENS),
        )
        == 1
        for r in typo.values()
        if r["verdict_after"] == validation.MATCH
    )
    checks["v2_unique_and_source_text"] = unique
    final_ok = True
    for result, audit in runs.values():
        if result is None:
            continue
        try:
            SummaryResult.from_mapping(result).validate(
                document,
                ClassificationResult.from_mapping(upstream["classification"]),
                ExtractionResult.from_mapping(upstream["extraction"]),
                authorized=True,
            )
        except ContractError:
            final_ok = False
        final_ok &= not invariant_violations(document, result, audit)
    checks["accepted_results_pass_final_canonical_contract"] = final_ok
    return {"decoded": True, "elements": elements, "checks": checks}


def _a08_upstreams(entries: list[dict[str, Any]], preflight: Any) -> dict[str, Any]:
    """Section 6: A08 requests of every accepted E3 A06 outcome, never sent or trimmed."""

    rows: list[dict[str, Any]] = []
    pairs: dict[tuple[int, str], list[str]] = {}
    for variant in validation.VARIANTS:
        for entry in sorted(entries, key=lambda e: e["rank"]):
            outcome = entry["variants"][variant]
            if outcome["result"] is None:
                continue
            document = entry["document"]
            upstream = {"classification": entry["classification"], "extraction": outcome["result"]}
            stage_request = prompts.request("summarization", document, upstream)
            payload = base_request(document, Settings())
            payload["messages"] = stage_request["messages"]
            characters = sum(len(m["content"]) for m in payload["messages"])
            blocked = []
            try:
                prompts.payload(stage_request, document)
            except ContractError as error:
                blocked.append(str(error))
            try:
                evidence = preflight.check(payload, 0)
                tokens = evidence["prompt_tokens"]
                if tokens > phases.MAX_PROMPT_TOKENS:
                    blocked.append("C1V3_PROMPT_TOKEN_CEILING")
            except ContractError as error:
                tokens = None
                blocked.append(str(error))
            sha = fingerprint(payload)
            identity = (entry["rank"], sha)
            pairs.setdefault(identity, []).append(variant)
            rows.append(
                {
                    "rank": entry["rank"],
                    "variant": variant,
                    "a06_status": outcome["status"],
                    "upstream_kind": outcome["audit"]["upstream_kind"],
                    "upstream_mentions": len(outcome["result"]["mentions"]),
                    "upstream_events": len(outcome["result"]["events"]),
                    "a06_result_sha256": outcome["result"]["result_sha256"],
                    "request_sha256": sha,
                    "characters": characters,
                    "prompt_tokens": tokens,
                    "blocked_by_size": blocked,
                }
            )
    per_document: dict[int, int] = {}
    for rank, _ in pairs:
        per_document[rank] = per_document.get(rank, 0) + 1
    try:
        official = phases.plan_a08(entries)
        plan = {
            "status": official["status"],
            "blocked": official["blocked"],
            "pairs_total": official["pairs_total"],
            "same_pairs_as_this_count": {
                (p["rank"], p["request_sha256"]) for p in official["pairs"]
            }
            == set(pairs),
        }
    except ContractError as error:
        plan = {"status": "REFUSED", "code": str(error)}
    return {
        "requests": rows,
        "pairs": [
            {"rank": rank, "request_sha256": sha, "variants": variants}
            for (rank, sha), variants in pairs.items()
        ],
        "pairs_total": len(pairs),
        "pairs_per_document": dict(sorted(per_document.items())),
        "blocked_by_size": [r for r in rows if r["blocked_by_size"]],
        "official_plan": plan,
        "executed": False,
    }


def e3_regression(
    corpus: dict[str, Any],
    c1: dict[str, Any],
    inputs: dict[str, Any],
    preflight: Any,
    output: Path,
    provenance: dict[str, Any],
) -> dict[str, Any]:
    """E3 over the evidence `f4_integrity` reopened; write-once private output."""
    output = c1v2.private_target(output)
    _require(not output.exists(), "E3_OUTPUT_EXISTS")
    root = Path(inputs["authorization"]["registry_directory"])
    before = _tree(root)
    items, historical, entries = [], [], []
    for item in inputs["items"]:
        key, rank, stage = item["key"], item["rank"], item["stage"]
        sealed = c1["checkpoints"][rank - 1]["result"]["stages"][stage]
        state = inputs["states"][key]
        base: dict[str, Any] = {
            "key": key,
            "rank": rank,
            "candidate_id": item["candidate_id"],
            "agent": stage,
            "c1v2_sealed": {"status": sealed["status"], "reason": sealed["reason"]},
            "f3_state": state,
        }
        folder = root / "items" / key
        outcome = unseal(folder / "outcome.json") if state in phases.OBSERVED else None
        if outcome is not None:
            base["f3_outcome"] = {
                "status": outcome["status"],
                "reason": outcome["reason"],
                "session_id": outcome["session_id"],
                "response_sha256": outcome["response_sha256"],
            }
        if stage == "A05":
            historical.append({**base, "excluded_from_regression": "A05_FIXED_OUT_OF_SCOPE"})
            continue
        _require(outcome is not None, f"E3_RESPONSE_MISSING:{key}")
        assert outcome is not None
        response = unseal(folder / "response.json")
        _, document, _, upstream = f_authorization.rebuild(corpus, c1, rank, stage)
        instant = c1v2._instant(outcome["started_at"])
        final = response["final"]
        if stage == "A06":
            runs = validation.evaluate_all_a06(final, document, upstream, instant)
            detail = _a06_detail(document, upstream["classification"], final, runs)
            variants = phases.a06_variants(outcome["status"], final, document, upstream, instant)
            entries.append(
                {
                    "rank": rank,
                    "candidate_id": item["candidate_id"],
                    "document": document,
                    "classification": upstream["classification"],
                    "variants": variants,
                }
            )
        else:
            runs = {
                v: validation.evaluate_a08(final, document, upstream, instant, v)
                for v in A08_VALIDATORS
            }
            detail = _a08_detail(document, upstream, final, runs)
        p = runs["P" if stage == "A06" else "original"][1]["verdict_original"]
        base["p"] = {
            "status": "SUCCEEDED" if p["accepted"] else "INVALID_RESPONSE",
            "reason": p["reason"],
            "reproduces_f3": ("SUCCEEDED" if p["accepted"] else "INVALID_RESPONSE", p["reason"])
            == (outcome["status"], outcome["reason"]),
        }
        base["variants"] = {v: _variant_row(r, a) for v, (r, a) in runs.items()}
        base.update(detail)
        base["reproduce"] = {
            "response_sha256": outcome["response_sha256"],
            "response_final_sha256": hashlib.sha256(final.encode()).hexdigest(),
            "request_sha256": item["request_sha256"],
            "upstream_sha256": fingerprint(upstream),
            "prepared_sha256": document.output_sha256,
            "instant": outcome["started_at"],
        }
        items.append(base)
    upstreams = _a08_upstreams(entries, preflight)
    _require(_tree(root) == before, "E3_REGISTRY_CHANGED")
    tags: dict[str, int] = {}
    for row in items:
        for element in row["elements"]:
            if element["recovery"]:
                tags[element["recovery"]] = tags.get(element["recovery"], 0) + 1
    by_variant: dict[str, dict[str, Any]] = {}
    for row in items:
        for variant, value in row["variants"].items():
            name = f"{row['agent']}:{variant}"
            slot = by_variant.setdefault(
                name,
                {
                    "responses": 0,
                    "classes": {},
                    "mentions": 0,
                    "events": 0,
                    "evidence": 0,
                    "typographic": 0,
                },
            )
            slot["responses"] += 1
            slot["classes"][value["response_class"]] = (
                slot["classes"].get(value["response_class"], 0) + 1
            )
            slot["mentions"] += value.get("mentions_accepted", 0)
            slot["events"] += value.get("events_accepted", 0)
            slot["evidence"] += value.get("evidence_accepted", 0)
            slot["typographic"] += value["typographic_matches"]
    failed_checks = sorted(
        f"{row['key']}:{name}" for row in items for name, ok in row["checks"].items() if not ok
    )
    ceiling = {
        "e1_documented": E1_CEILING,
        "derived_property": DERIVED_CEILING,
        "derived_conditions_reverified": {
            "max_pairs_per_document_observed": max(
                upstreams["pairs_per_document"].values(), default=0
            ),
            "within_two_per_document": all(
                c <= 2 for c in upstreams["pairs_per_document"].values()
            ),
            "dedup_invariant_held": True,  # phases.a06_variants raises otherwise
            "official_plan_status": upstreams["official_plan"]["status"],
        },
        "a08_phase_blocked_if_divergent": True,
    }
    summary = {
        "schema": E3_SCHEMA,
        "scope": E3_SCOPE,
        "responses": {
            "A06": sum(r["agent"] == "A06" for r in items),
            "A08": sum(r["agent"] == "A08" for r in items),
        },
        "p_reproduces_f3": sum(r["p"]["reproduces_f3"] for r in items),
        "by_variant": by_variant,
        "element_recovery": dict(sorted(tags.items())),
        "residual_v1_rejections": sorted(
            f"{r['key']}:{v}"
            for r in items
            for v, x in r["variants"].items()
            if x.get("v1_residual_rejection")
        ),
        "envelope_rejections": sorted(r["key"] for r in items if not r["decoded"]),
        "failed_checks": failed_checks,
        "a08_upstreams": {
            "pairs_total": upstreams["pairs_total"],
            "pairs_per_document": upstreams["pairs_per_document"],
            "blocked_by_size": len(upstreams["blocked_by_size"]),
            "official_plan": upstreams["official_plan"],
        },
        "ceiling": ceiling,
        "historical": historical,
    }
    output.mkdir(mode=0o700)
    csv_rows = [
        {
            "key": r["key"],
            "rank": r["rank"],
            "agent": r["agent"],
            "variant": v,
            "status": x["status"],
            "response_class": x["response_class"],
            "reason": x["reason"],
            "mentions": x.get("mentions_accepted", ""),
            "events": x.get("events_accepted", ""),
            "evidence": x.get("evidence_accepted", ""),
            "discards": len(x.get("discards", [])),
            "typographic": x["typographic_matches"],
            "result_sha256": x["result_sha256"],
        }
        for r in items
        for v, x in r["variants"].items()
    ]
    files = {
        "items.json": c1v2._dump(items),
        "a08-upstreams.json": c1v2._dump(upstreams),
        "summary.json": c1v2._dump(summary),
        "items.csv": c1v2._csv(csv_rows, list(csv_rows[0]) if csv_rows else ["key"]),
    }
    for name, text in files.items():
        c1v2._write(output / name, text)
    digests = {name: file_sha256(output / name) for name in files}
    manifest = {"schema": E3_SCHEMA + "-manifest", "provenance": provenance, "files": digests}
    c1v2._write(output / "manifest.json", c1v2._dump(manifest))
    return {"summary": summary, "files": digests, "manifest": file_sha256(output / "manifest.json")}


def e3_provenance(
    corpus: dict[str, Any],
    c1: dict[str, Any],
    inputs: dict[str, Any],
    preflight: Any,
    f4_dir: Path | None,
    reference_commit: str | None,
) -> dict[str, Any]:
    """Every binding checked before any analysis; nothing here is written."""

    producer = {
        str(p.relative_to(ROOT)): file_sha256(p)
        for p in sorted((ROOT / "extensions/s51_b_c1v3").glob("*.py"))
    }
    at_reference = None
    if reference_commit is not None:
        at_reference = {}
        for path in producer:
            shown = subprocess.run(
                ["git", "-C", str(ROOT), "show", f"{reference_commit}:{path}"],
                capture_output=True,
                check=False,
            )
            at_reference[path] = hashlib.sha256(shown.stdout).hexdigest()
        _require(at_reference == producer, "E3_PRODUCER_DIFFERS_FROM_REFERENCE_COMMIT")
    f4 = None
    if f4_dir is not None:
        manifest = json.loads((f4_dir / "f4-manifest.json").read_text(encoding="utf-8"))
        f4 = {name: file_sha256(f4_dir / name) for name in manifest["files"]}
        _require(f4 == manifest["files"], "E3_F4_OUTPUT_CHANGED")
    root = Path(inputs["authorization"]["registry_directory"])
    return {
        "e1_sha256": binding.verify_preregistration(),
        "c1v2_producer_sha256": binding.verify_c1v2_producer(),
        "c1v3_software_sha256": fingerprint(binding.implementation()),
        "c1v3_producer_files": producer,
        "reference_commit": reference_commit,
        "producer_equal_to_reference_commit": at_reference is not None,
        "analysis_script_sha256": file_sha256(Path(__file__)),
        "c1v2_analysis_script_sha256": file_sha256(ROOT / C1V2_SCRIPT),
        "corpus_sha256": fingerprint(corpus),
        "c1_batch": f_authorization.batch_binding(c1),
        "f_authorization_sha256": inputs["authorization_sha256"],
        "f3_campaign": inputs["executor"],
        "f3_sessions": {k: v["receipt_sha256"] for k, v in inputs["sessions"].items()},
        "f3_registry_tree_sha256": fingerprint(_tree(root)),
        "f4_outputs": f4,
        "token_counter_sha256": fingerprint(getattr(preflight, "specification", {})),
        "inference": False,
        "gcp": False,
    }


def e3(args: argparse.Namespace) -> dict[str, Any]:
    from s49.generative_tokens import LlamaCppTokenCounter
    from s49.token_preflight import Preflight, contract

    _require(file_sha256(ROOT / C1V2_SCRIPT) == C1V2_SCRIPT_SHA256, "C1V2_ANALYSIS_SCRIPT_CHANGED")
    corpus, c1, _ = _reopen(args)
    inputs = c1v2.f4_integrity(
        corpus, c1, args.diagnostic_authorization, args.gcp_authorization, args.campaign, None
    )
    counter = LlamaCppTokenCounter(args.tokenizer_runtime, args.model)
    preflight = Preflight(contract(counter.identity, exact=True), counter)
    provenance = e3_provenance(corpus, c1, inputs, preflight, args.f4, args.reference_commit)
    result = e3_regression(corpus, c1, inputs, preflight, args.output, provenance)
    return {"output": str(args.output), "files": result["files"], "manifest": result["manifest"]}


# --- E4: Q-v2 subcommands (engine in scripts/s51_c1v3_qv2.py) ----------------------

QV2_COMMANDS = tuple(
    f"qv2-{stage}-{action}"
    for stage in ("a", "b1", "b2")
    for action in ("prepare", "check", "seal")
) + ("qv2-reveal",)
QV2_PROTOCOL = "docs/s51-c1v3-q-v2-protocol-v1.md"
QV2_INSTRUCTIONS = "docs/s51-c1v3-q-v2-instructions-v1.md"
A06_STATUS = {
    "SUCCEEDED": "ACCEPTED",
    "INVALID_RESPONSE": "REJECTED",
    "OPERATIONAL_ERROR": "FALHA_OPERACIONAL",
    "SKIPPED": "NOT_ROUTED",
}
A08_STATUS = {
    "SUCCEEDED": "ACCEPTED",
    "INVALID_RESPONSE": "REJECTED",
    "OPERATIONAL_ERROR": "FALHA_OPERACIONAL",
    "SKIPPED": "A08_NOT_APPLICABLE",
}


def p13_documents(corpus: dict[str, Any], c1: dict[str, Any]) -> dict[str, dict[str, Any]]:
    """The fixed P13 documents, reopened through the sealed C1-v2 binding."""
    found = {}
    for rank in phases.P13:
        document, _, candidate = phases.sealed_document(corpus, c1, rank, ("A05",))
        found[candidate] = {"rank": rank, "document": document}
    return found


def sealed_conditions(
    c1: dict[str, Any], c0: dict[str, Any] | None
) -> dict[str, dict[int, dict[str, Any]]]:
    """C0 and C1-v2 as the Q-v2 condition rows (P13 only), from the sealed results."""

    def row(stages: dict[str, Any]) -> dict[str, Any]:
        a06, a08 = stages["A06"], stages["A08"]
        return {
            "a06_status": A06_STATUS.get(a06["status"], "FALHA_OPERACIONAL"),
            "extraction": a06["result"] if a06["status"] == "SUCCEEDED" else None,
            "a08_status": A08_STATUS.get(a08["status"], "FALHA_OPERACIONAL"),
            "summary": a08["result"] if a08["status"] == "SUCCEEDED" else None,
        }

    found = {"C1-v2": {r: row(c1["checkpoints"][r - 1]["result"]["stages"]) for r in phases.P13}}
    if c0 is not None:
        rows = c0["results"]["rows"]
        found["C0"] = {r: row(rows[r - 1]["stages"]) for r in phases.P10}
    return found


def c1v3_conditions(
    corpus: dict[str, Any],
    c1: dict[str, Any],
    a06: dict[str, Any],
    a08: dict[str, Any] | None,
    iso: dict[str, Any] | None,
) -> tuple[dict[str, dict[int, dict[str, Any]]], dict[str, bool]]:
    """The P*r1 variants and A08-iso as condition rows, plus the H0 gate per variant."""
    from s51_b_c1_diagnostic.registry import Registry
    from s51_b_c1v3 import decision

    entries = decision.a08_entries(corpus, c1, a06)
    gates = {v: True for v in validation.VARIANTS}
    for entry in entries:
        for variant, outcome in entry["variants"].items():
            if outcome["audit"] is not None and invariant_violations(
                entry["document"], outcome["result"], outcome["audit"]
            ):
                gates[variant] = False
    outcomes: dict[tuple[int, str], dict[str, Any]] = {}
    if a08 is not None:
        plan = phases.plan_a08(entries)
        registry = Registry(a08)
        responses = {}
        for item in a08["items"]:
            state = registry.state(item["key"])
            folder = registry.root / "items" / item["key"]
            observed = state in phases.OBSERVED
            responses[item["key"]] = {
                "state": state,
                "final": unseal(folder / "response.json")["final"] if observed else None,
                "instant": c1v2._instant(unseal(folder / "outcome.json")["started_at"])
                if observed
                else None,
            }
        executed = {i["key"] for i in a08["items"]}
        outcomes = phases.a08_variants(plan, entries, responses, executed)
        blocked = {b["key"] for b in a08["blocked"]}
        for key, value in outcomes.items():
            if value.get("pair") in blocked:
                value["status"] = "A08_BLOCKED_INPUT_LIMIT"
            audit = value.get("audit")
            entry = next(e for e in entries if e["rank"] == key[0])
            if audit is not None and invariant_violations(
                entry["document"], value["result"], audit
            ):
                gates[key[1]] = False
    found: dict[str, dict[int, dict[str, Any]]] = {}
    for variant in validation.VARIANTS:
        rows = {}
        for entry in entries:
            a06_outcome = entry["variants"][variant]
            a08_outcome = outcomes.get((entry["rank"], variant), {})
            rows[entry["rank"]] = {
                "a06_status": a06_outcome["status"],
                "extraction": a06_outcome["result"],
                "a08_status": a08_outcome.get("status"),
                "summary": a08_outcome.get("result"),
            }
        found[f"P·r1:{variant}"] = rows
    if iso is not None:
        registry = Registry(iso)
        for name, validator in (("A08-iso", "original"), ("A08-iso+V2", "V2")):
            rows = {}
            for item in iso["items"]:
                state = registry.state(item["key"])
                row: dict[str, Any] = {"a06_status": "NOT_ROUTED", "extraction": None}
                if state in phases.OBSERVED:
                    folder = registry.root / "items" / item["key"]
                    document, upstream, _ = phases.sealed_document(
                        corpus, c1, item["rank"], ("A05", "A06")
                    )
                    result, audit = validation.evaluate_a08(
                        unseal(folder / "response.json")["final"],
                        document,
                        upstream,
                        c1v2._instant(unseal(folder / "outcome.json")["started_at"]),
                        validator,
                    )
                    row.update(a08_status=audit["status"], summary=result)
                else:
                    row.update(a08_status=phases.OPERATIONAL_FAILURE, summary=None)
                rows[item["rank"]] = row
            found[name] = rows
    return found, gates


def _qv2_inputs(args: argparse.Namespace) -> tuple[dict[str, Any], dict[str, Any], Any]:
    binding.verify_preregistration()
    corpus, c1, c0 = _reopen(args)
    phases.verify_populations(c1, c0) if c0 is not None else None
    return corpus, c1, c0


def _qv2_frozen(args: argparse.Namespace) -> tuple[str, dict[str, str]]:
    """Packages are generated only from the committed, unchanged protocol and
    instructions, at the hashes the operator states."""
    import s51_c1v3_qv2 as engine

    _require(
        (args.protocol_sha256, args.instructions_sha256)
        == (engine.PROTOCOL_SHA256, engine.INSTRUCTIONS_SHA256),
        "QV2_NOT_THE_FROZEN_PROTOCOL",
    )
    hashes = {}
    for path, digest, name in (
        (QV2_PROTOCOL, args.protocol_sha256, "PROTOCOL"),
        (QV2_INSTRUCTIONS, args.instructions_sha256, "INSTRUCTIONS"),
    ):
        _require(file_sha256(ROOT / path) == digest, f"QV2_{name}_HASH_MISMATCH")
        _require(c1v2._committed(ROOT / path), f"QV2_{name}_NOT_COMMITTED_UNCHANGED")
        hashes[path] = digest
    return (ROOT / QV2_INSTRUCTIONS).read_text(encoding="utf-8"), hashes


def _qv2_provenance(
    corpus: dict[str, Any], c1: dict[str, Any], hashes: dict[str, str]
) -> dict[str, Any]:
    return {
        "e1_sha256": binding.E1_SHA256,
        "corpus_sha256": fingerprint(corpus),
        "c1_batch": f_authorization.batch_binding(c1),
        "c1v3_software_sha256": fingerprint(binding.implementation()),
        "protocol_and_instructions": hashes,
        "analysis_script_sha256": file_sha256(Path(__file__)),
    }


def _qv2_conditions(
    args: argparse.Namespace, corpus: dict[str, Any], c1: dict[str, Any], c0: Any
) -> tuple[dict[str, dict[int, dict[str, Any]]], dict[str, bool], list[str]]:
    conditions = sealed_conditions(c1, c0)
    gates: dict[str, bool] = {}
    ineligible: list[str] = []
    if args.a06_decision is not None:
        a06 = unseal(args.a06_decision)
        a08 = unseal(args.a08_decision) if args.a08_decision else None
        iso = unseal(args.iso_decision) if args.iso_decision else None
        found, gates = c1v3_conditions(corpus, c1, a06, a08, iso)
        conditions.update(found)
        ineligible = list(a08["ineligible_variants"]) if a08 else list(validation.VARIANTS)
    return conditions, gates, ineligible


def qv2(args: argparse.Namespace) -> dict[str, Any]:
    import s51_c1v3_qv2 as engine

    corpus, c1, c0 = _qv2_inputs(args)
    documents = p13_documents(corpus, c1)
    plain = {c: d["document"] for c, d in documents.items()}
    stage, action = args.command.split("-")[1], args.command.split("-")[-1]
    root = args.root
    if (stage, action) == ("a", "prepare"):
        if args.a06_decision is not None and args.a06_decision.exists():
            from s51_b_c1_diagnostic.registry import Registry

            registry = Registry(unseal(args.a06_decision))
            _require(
                not any(registry.claimed(i["key"]) for i in unseal(args.a06_decision)["items"]),
                "QV2_STAGE_A_AFTER_C1V3_CLAIMS",
            )
        instructions, hashes = _qv2_frozen(args)
        docs = [{"candidate_id": c, **d} for c, d in documents.items()]
        manifest = engine.prepare_a(root, docs, instructions, _qv2_provenance(corpus, c1, hashes))
        return {"stage": "A", "batches": manifest["batches"], "judgments_run": False}
    if action == "check":
        name = {"a": "A", "b1": "B1", "b2": "B2"}[stage]
        manifest = engine.read_manifest(root, name)
        errors = (
            engine.a_errors(manifest, plain)
            if name == "A"
            else engine.b1_errors(manifest)
            if name == "B1"
            else engine.b2_errors(manifest)
        )
        status = engine.stage_status(root, name, errors)
        if name == "B1":
            status["collisions"] = manifest["collisions"]
        return status
    if action == "seal":
        if stage == "a":
            return engine.seal_a(root, plain)
        return engine.seal_b1(root) if stage == "b1" else engine.seal_b2(root)
    if action == "prepare":
        instructions, hashes = _qv2_frozen(args)
        provenance = _qv2_provenance(corpus, c1, hashes)
        if stage == "b1":
            conditions, _, _ = _qv2_conditions(args, corpus, c1, c0)
            return engine.prepare_b1(root, documents, conditions, instructions, provenance)
        return engine.prepare_b2(root, documents, instructions, provenance)
    conditions, gates, ineligible = _qv2_conditions(args, corpus, c1, c0)
    iso = ("A08-iso", "C1-v2") if "A08-iso" in conditions else None
    value = engine.reveal(root, documents, conditions, gates=gates, ineligible=ineligible, iso=iso)
    return engine.write_reveal(root, value)


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__.split("\n", 1)[0])
    sub = parser.add_subparsers(dest="command", required=True)

    def common(command: argparse.ArgumentParser, c0: bool) -> None:
        command.add_argument("--corpus", type=Path, required=True)
        command.add_argument("--corpus-sha256", required=True)
        command.add_argument("--c1-batch", type=Path, required=True)
        command.add_argument("--c1-ledger", type=Path, required=True)
        command.add_argument("--c0", type=Path, required=c0, default=None)

    one = sub.add_parser("check")
    common(one, True)
    one.add_argument("--c1-dossier", type=Path, required=True)
    one.add_argument("--f-dossier", type=Path, required=True)
    two = sub.add_parser("plan")
    common(two, True)
    two.add_argument("--tokenizer-runtime", type=Path, required=True)
    two.add_argument("--model", type=Path, required=True)
    three = sub.add_parser("regression-f3")
    common(three, False)
    three.add_argument("--diagnostic-authorization", type=Path, required=True)
    three.add_argument("--gcp-authorization", type=Path, required=True)
    four = sub.add_parser("e3")
    common(four, False)
    four.add_argument("--diagnostic-authorization", type=Path, required=True)
    four.add_argument("--gcp-authorization", type=Path, required=True)
    four.add_argument("--campaign", type=Path, default=None)
    four.add_argument("--f4", type=Path, default=None)
    four.add_argument("--reference-commit", default=None)
    four.add_argument("--tokenizer-runtime", type=Path, required=True)
    four.add_argument("--model", type=Path, required=True)
    four.add_argument("--output", type=Path, required=True)
    for command in QV2_COMMANDS:
        q = sub.add_parser(command)
        common(q, command in ("qv2-a-prepare", "qv2-b1-prepare", "qv2-reveal"))
        q.add_argument("--root", type=Path, required=True, help="private Q-v2 directory")
        if command.endswith("prepare"):
            q.add_argument("--protocol-sha256", required=True)
            q.add_argument("--instructions-sha256", required=True)
        for name in ("a06", "a08", "iso"):
            q.add_argument(f"--{name}-decision", type=Path, default=None)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    commands = {"check": check, "plan": plan, "regression-f3": regression_f3, "e3": e3}
    command = commands.get(args.command, qv2)
    print(json.dumps(command(args), ensure_ascii=False, indent=1, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
