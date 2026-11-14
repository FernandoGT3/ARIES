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

It imports the helpers of `scripts/s51_c1v2_offline_analysis.py`, whose bytes are bound
by the F4 and Q provenance and are never modified. No inference, network, GCP, claim or
write to a sealed artifact happens here. Structural validity is not scientific quality.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
for _path in ("src", "extensions", "experimental", "scripts"):
    if str(ROOT / _path) not in sys.path:
        sys.path.insert(0, str(ROOT / _path))

import s51_c1v2_offline_analysis as c1v2  # noqa: E402
from s39_p.storage import unseal  # noqa: E402
from s51_b_c1_diagnostic import authorization as f_authorization  # noqa: E402
from s51_b_c1_diagnostic import binding as f_binding  # noqa: E402
from s51_b_c1_operational import driver  # noqa: E402
from s51_b_c1v3 import binding, phases, validation  # noqa: E402

from aries.contracts import ContractError  # noqa: E402
from aries.extraction.contracts import ExtractionResult  # noqa: E402
from aries.preprocessing.contracts import PreparedDocument, fingerprint  # noqa: E402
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
    return parser


def main(argv: list[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    command = {"check": check, "plan": plan, "regression-f3": regression_f3}[args.command]
    print(json.dumps(command(args), ensure_ascii=False, indent=1, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
