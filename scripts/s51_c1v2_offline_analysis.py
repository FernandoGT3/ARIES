"""S51-B C1-v2: offline, read-only analyses of the sealed E23 results.

Subcommands (every private path is an argument; nothing private lives in Git):

  compare    paired C0 x C1-v2 comparison over the 23 E23 documents
  f0         F0: rebuild every failed C1-v2 request and compare its sealed hash
  q-prepare  Q review: write the stage-1 forms (no contrast) to a private directory
  q-reveal   Q review: seal the filled stage-1 forms, then write the stage-2 contrast

Both conditions are reopened only through their canonical validators
(`reopen_deterministic`, `reopen_gcp_live_resumable`). No inference, network, GCP,
ledger claim or write to a sealed artifact happens here. Agreement is never accuracy.
See docs/s51-b-c0-c1v2-comparison-v1.md, docs/s51-b-c1-c1v2-f0-request-reconstruction-v1.md
and docs/s51-b-c1-c1v2-q-review-protocol-v1.md.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import subprocess
import sys
from collections import Counter, defaultdict
from datetime import datetime
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
for _path in ("src", "extensions", "experimental"):
    if str(ROOT / _path) not in sys.path:
        sys.path.insert(0, str(ROOT / _path))

from s39_p.storage import unseal  # noqa: E402
from s49.protocol import http_payload  # noqa: E402
from s51_a.corpus import reopen as reopen_corpus  # noqa: E402
from s51_b.adapter import reopen_deterministic  # noqa: E402
from s51_b_c1.authorization import _selected  # noqa: E402
from s51_b_c1.c1v2_protocol import request  # noqa: E402
from s51_b_c1.gcp_resumability import reopen_gcp_live_resumable  # noqa: E402
from s51_b_c1.runner import runner_implementation  # noqa: E402

from aries.extraction.rules import VOCABULARY  # noqa: E402
from aries.preprocessing.contracts import PreparedDocument, fingerprint  # noqa: E402
from aries.summarization.baseline import sentences  # noqa: E402

AGENTS = {"A05": "classification", "A06": "extraction", "A08": "summarization"}
STAGES = ("A05", "A06", "A08")
STRATUM = {"NEWS": "NEWS", "OFFICIAL_COMMUNICATION": "OFFICIAL", "SCIENTIFIC_ARTICLE": "SCIENTIFIC"}
DECIDED = ("relevant", "irrelevant")
Q_SCHEMA = "s51-c1v2-q-review-forms-v1"
SEAL_SCHEMA = "s51-c1v2-q-stage1-seal-v1"


class AnalysisError(RuntimeError):
    """Integrity, privacy or protocol precondition not met; nothing is written."""


def _require(condition: bool, code: str) -> None:
    if not condition:
        raise AnalysisError(code)


def _instant(value: str) -> datetime:
    return datetime.fromisoformat(value)


def _dump(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, indent=1, sort_keys=True)


# --- canonical reopening -------------------------------------------------------------


def reopen_inputs(
    corpus_dir: Path,
    corpus_sha256: str,
    c1_batch: Path,
    c1_ledger: Path,
    c0_dir: Path | None = None,
) -> tuple[dict[str, Any], dict[str, Any], dict[str, Any] | None]:
    corpus = reopen_corpus(corpus_dir)
    _require(fingerprint(corpus) == corpus_sha256, "CORPUS_IDENTITY_MISMATCH")
    c1 = reopen_gcp_live_resumable(c1_batch, c1_ledger, corpus)
    selected = _selected(corpus)
    _require(c1["status"] == "COMPLETE", "C1_BATCH_NOT_COMPLETE")
    _require(len(c1["checkpoints"]) == len(selected), "C1_DOCUMENT_COUNT_MISMATCH")
    c0 = None
    if c0_dir is not None:
        c0 = reopen_deterministic(c0_dir)
        _require(c0["plan"]["corpus_sha256"] == corpus_sha256, "C0_CORPUS_MISMATCH")
        for r0, checkpoint in zip(c0["results"]["rows"], c1["checkpoints"], strict=True):
            r1 = checkpoint["result"]
            for key in ("candidate_id", "prepared_id", "prepared_sha256", "content_sha256"):
                _require(r0[key] == r1[key], "PAIRING_MISMATCH")
    return corpus, c1, c0


# --- paired comparison ---------------------------------------------------------------


def a05_outcome(stage: dict[str, Any]) -> tuple[str, str | None, list[dict[str, Any]]]:
    result = stage["result"]
    if stage["status"] == "SUCCEEDED" and result["decision"] == "classified":
        return result["label"], result["reason_code"], result["evidence"]
    if stage["status"] in ("SUCCEEDED", "ABSTAINED"):
        return "abstained", result["reason_code"], result["evidence"]
    return "error", stage["status"], []


def spans_overlap(left: list[dict[str, Any]], right: list[dict[str, Any]]) -> bool:
    return any(
        a["field"] == b["field"] and a["start"] < b["end"] and b["start"] < a["end"]
        for a in left
        for b in right
    )


def mention_set(result: dict[str, Any] | None) -> list[tuple[str, str]] | None:
    if result is None:
        return None
    return sorted({(m["category"], m["text"].lower()) for m in result["mentions"]})


def summary_spans(result: dict[str, Any] | None) -> list[list[Any]] | None:
    if result is None:
        return None
    return sorted(
        [e["span"]["field"], e["span"]["start"], e["span"]["end"]] for e in result["evidence"]
    )


def cohen_kappa(pairs: list[tuple[str, str]]) -> float | None:
    """Agreement between two conditions; never accuracy. None when undefined."""
    if not pairs:
        return None
    n = len(pairs)
    observed = sum(a == b for a, b in pairs) / n
    left, right = Counter(a for a, _ in pairs), Counter(b for _, b in pairs)
    expected = sum(left[k] * right[k] for k in set(left) | set(right)) / n**2
    return None if expected == 1 else round((observed - expected) / (1 - expected), 3)


def _span_range(values: list[float]) -> dict[str, Any]:
    return {
        "n": len(values),
        "min": round(min(values), 1) if values else None,
        "max": round(max(values), 1) if values else None,
        "sum": round(sum(values), 1),
    }


def compare(c0: dict[str, Any], c1: dict[str, Any], c1_batch: Path) -> dict[str, Any]:
    attempts: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for attempt in c1["ledger"]["attempts"]:
        attempts[attempt["candidate_id"]].append(attempt)
    sessions = {s["ledger"]["candidate_id"]: s["ledger"]["session_id"] for s in c1["sessions"]}
    rows = []
    for r0, checkpoint in zip(c0["results"]["rows"], c1["checkpoints"], strict=True):
        r1 = checkpoint["result"]
        s0, s1 = r0["stages"], r1["stages"]
        l0, why0, ev0 = a05_outcome(s0["A05"])
        l1, why1, ev1 = a05_outcome(s1["A05"])
        tries = attempts[r1["candidate_id"]]
        inference = {
            a["agent"]: round(
                (_instant(a["completed_at"]) - _instant(a["transport_started_at"])).total_seconds(),
                3,
            )
            for a in tries
            if a["completed_at"] and a["transport_started_at"]
        }
        evidence_path = (
            c1_batch / "sessions" / sessions[r1["candidate_id"]] / "supervision-evidence.json"
        )
        envelope = None
        if evidence_path.exists():
            evidence = unseal(evidence_path)
            envelope = round(
                (
                    _instant(evidence["done"]["confirmed_at"])
                    - _instant(evidence["start_intent"]["at"])
                ).total_seconds(),
                3,
            )
        rows.append(
            {
                "rank": r0["rank"],
                "candidate_id": r0["candidate_id"],
                "stratum": STRATUM[r0["category"]],
                "A05": {
                    "C0": l0,
                    "C0_reason": why0,
                    "C1": l1,
                    "C1_reason": why1,
                    "evidence_overlap": spans_overlap(ev0, ev1) if ev0 and ev1 else None,
                },
                "A06": {
                    "C0": s0["A06"]["status"],
                    "C1": s1["A06"]["status"],
                    "C1_reason": s1["A06"]["reason"],
                    "C0_set": mention_set(s0["A06"]["result"]),
                    "C1_set": mention_set(s1["A06"]["result"]),
                    "C0_events": len(s0["A06"]["result"]["events"])
                    if s0["A06"]["result"]
                    else None,
                    "C1_events": len(s1["A06"]["result"]["events"])
                    if s1["A06"]["result"]
                    else None,
                },
                "A08": {
                    "C0": s0["A08"]["status"],
                    "C1": s1["A08"]["status"],
                    "C1_reason": s1["A08"]["reason"],
                    "C0_spans": summary_spans(s0["A08"]["result"]),
                    "C1_spans": summary_spans(s1["A08"]["result"]),
                },
                "cost": {
                    "C0_seconds": round(sum(v for v in r0["duration_seconds"].values() if v), 6),
                    "C1_inference_seconds": inference,
                    "C1_envelope_seconds": envelope,
                    "C1_attempts": [
                        [
                            a["agent"],
                            a["status"],
                            a["prompt_tokens"],
                            a["actual_total_tokens"],
                            a["transport_started"],
                        ]
                        for a in tries
                    ],
                },
            }
        )
    return {"rows": rows, "summary": summarize(rows)}


def summarize(rows: list[dict[str, Any]]) -> dict[str, Any]:
    pairs = [(r["A05"]["C0"], r["A05"]["C1"]) for r in rows]
    decided = [(a, b) for a, b in pairs if a in DECIDED and b in DECIDED]
    by_stratum = {}
    for stratum in ("NEWS", "OFFICIAL", "SCIENTIFIC"):
        subset = [r for r in rows if r["stratum"] == stratum]
        both = [(r["A05"]["C0"], r["A05"]["C1"]) for r in subset]
        both = [(a, b) for a, b in both if a in DECIDED and b in DECIDED]
        by_stratum[stratum] = {
            "documents": len(subset),
            "C0": dict(Counter(r["A05"]["C0"] for r in subset)),
            "C1": dict(Counter(r["A05"]["C1"] for r in subset)),
            "decided_pairs": len(both),
            "decided_agreements": sum(a == b for a, b in both),
        }
    both_relevant = [r for r in rows if r["A05"]["C0"] == r["A05"]["C1"] == "relevant"]
    a06_both = [r for r in rows if r["A06"]["C0"] != "SKIPPED" and r["A06"]["C1"] != "SKIPPED"]
    a08_both_valid = [r for r in rows if r["A08"]["C0"] == r["A08"]["C1"] == "SUCCEEDED"]
    attempts = [(r["cost"], a) for r in rows for a in r["cost"]["C1_attempts"]]
    inference: dict[str, list[float]] = defaultdict(list)
    for cost, (agent, status, _, _, _) in attempts:
        seconds = cost["C1_inference_seconds"].get(agent)
        if seconds is not None:
            inference[f"{agent}:{status}"].append(seconds)
    envelopes = [
        r["cost"]["C1_envelope_seconds"]
        for r in rows
        if r["cost"]["C1_envelope_seconds"] is not None
    ]
    sent = [a for _, a in attempts if a[1] != "OPERATIONAL_ERROR"]
    accepted = [a for a in sent if a[1] == "SUCCESS"]
    return {
        "documents": len(rows),
        "A05": {
            "crosstab": {f"{a}|{b}": n for (a, b), n in sorted(Counter(pairs).items())},
            "exact_agreement_with_abstention_and_error": sum(a == b for a, b in pairs),
            "decided_pairs": len(decided),
            "decided_agreements": sum(a == b for a, b in decided),
            "cohen_kappa_decided": cohen_kappa(decided),
            "by_stratum": by_stratum,
            "both_relevant": len(both_relevant),
            "both_relevant_evidence_overlap": sum(
                bool(r["A05"]["evidence_overlap"]) for r in both_relevant
            ),
            "C0_reasons": {
                f"{a}|{b}": n
                for (a, b), n in sorted(
                    Counter((r["A05"]["C0"], r["A05"]["C0_reason"]) for r in rows).items()
                )
            },
            "C1_reasons": {
                f"{a}|{b}": n
                for (a, b), n in sorted(
                    Counter((r["A05"]["C1"], r["A05"]["C1_reason"]) for r in rows).items()
                )
            },
        },
        "A06": {
            "C0": dict(Counter(r["A06"]["C0"] for r in rows)),
            "C1": dict(Counter(r["A06"]["C1"] for r in rows)),
            "both_executed": len(a06_both),
            "both_executed_C1_valid": sum(r["A06"]["C1"] == "SUCCEEDED" for r in a06_both),
            "both_executed_set_intersections": sum(
                bool(
                    set(map(tuple, r["A06"]["C0_set"] or []))
                    & set(map(tuple, r["A06"]["C1_set"] or []))
                )
                for r in a06_both
            ),
            "C0_events": sum(r["A06"]["C0_events"] or 0 for r in rows),
            "C1_events": sum(r["A06"]["C1_events"] or 0 for r in rows),
        },
        "A08": {
            "C0": dict(Counter(r["A08"]["C0"] for r in rows)),
            "C1": dict(Counter(r["A08"]["C1"] for r in rows)),
            "both_valid": [
                {
                    "rank": r["rank"],
                    "shared_spans": len(
                        set(map(tuple, r["A08"]["C0_spans"]))
                        & set(map(tuple, r["A08"]["C1_spans"]))
                    ),
                }
                for r in a08_both_valid
            ],
        },
        "cost": {
            "C0_seconds_total": round(sum(r["cost"]["C0_seconds"] for r in rows), 3),
            "C1_inference_seconds": {k: _span_range(v) for k, v in sorted(inference.items())},
            "C1_inference_seconds_total": round(sum(sum(v) for v in inference.values()), 1),
            "C1_envelope_seconds": _span_range(envelopes),
            "C1_envelope_missing": len(rows) - len(envelopes),
            "C1_prompt_tokens_sent": sum(a[2] for a in sent),
            "C1_prompt_tokens_sent_accepted": sum(a[2] for a in accepted),
            "C1_prompt_tokens_sent_rejected": sum(a[2] for a in sent if a[1] != "SUCCESS"),
            "C1_prompt_tokens_not_sent": sum(
                a[2] for _, a in attempts if a[1] == "OPERATIONAL_ERROR"
            ),
            "C1_actual_total_tokens_accepted": sum(a[3] or 0 for a in accepted),
            "C1_output_tokens_accepted": sum((a[3] or 0) - a[2] for a in accepted),
            "C1_responses_without_usage": sum(a[3] is None for a in sent),
            "C1_money_cost": "NOT_MEASURED",
        },
        "interpretation": "AGREEMENT_NOT_ACCURACY",
    }


# --- F0 ------------------------------------------------------------------------------


def reconstruct_requests(corpus: dict[str, Any], c1: dict[str, Any]) -> dict[str, Any]:
    failed: list[dict[str, Any]] = []
    controls: list[dict[str, Any]] = []
    absent: list[dict[str, Any]] = []
    for rank, (row, checkpoint) in enumerate(
        zip(_selected(corpus), c1["checkpoints"], strict=True), 1
    ):
        result = checkpoint["result"]
        document = PreparedDocument.from_mapping(row["prepared"])
        _require(document.output_sha256 == result["prepared_sha256"], "PREPARED_DOCUMENT_MISMATCH")
        upstream: dict[str, Any] = {}
        stopped = False
        for stage in STAGES:
            sealed = result["stages"][stage]
            if stopped or sealed["status"] == "SKIPPED":
                # Downstream of an operational error there is no sealed upstream at all.
                if sealed["reason"] == "UPSTREAM_OPERATIONAL_ERROR":
                    absent.append(
                        {"rank": rank, "candidate_id": result["candidate_id"], "stage": stage}
                    )
                continue
            payload = http_payload(
                request(AGENTS[stage], document, {"chunks": []}, dict(upstream)), document
            )
            record = {
                "rank": rank,
                "candidate_id": result["candidate_id"],
                "stage": stage,
                "status": sealed["status"],
                "reason": sealed["reason"],
                "request_sha256": sealed["request_sha256"],
                "match": fingerprint(payload) == sealed["request_sha256"],
                "upstream": sorted(upstream),
                "class": {
                    "INVALID_RESPONSE": "EXACT_INPUT_ORIGINAL_FAILURE_OBSERVED",
                    "OPERATIONAL_ERROR": "EXACT_INPUT_NO_ORIGINAL_RESPONSE",
                }.get(sealed["status"], "CONTROL"),
            }
            (controls if sealed["status"] == "SUCCEEDED" else failed).append(record)
            if sealed["status"] != "SUCCEEDED":
                stopped = True
                continue
            upstream["classification" if stage == "A05" else "extraction"] = sealed["result"]
    parameters = {k: v for k, v in payload.items() if k != "messages"}
    return {
        "producer_sha256": fingerprint(runner_implementation()),
        "failed": failed,
        "failed_matched": sum(r["match"] for r in failed),
        "controls": len(controls),
        "controls_matched": sum(r["match"] for r in controls),
        "depends_on_absent_upstream": absent,
        "generation_parameters": parameters,
    }


# --- Q review forms ------------------------------------------------------------------


def private_target(path: Path) -> Path:
    """Refuse any output that Git could pick up: inside the repo it must be ignored."""
    path = path.resolve()
    if path == ROOT or ROOT in path.parents:
        ignored = subprocess.run(
            ["git", "-C", str(ROOT), "check-ignore", "-q", str(path)], check=False
        ).returncode
        _require(ignored == 0, "OUTPUT_NOT_GIT_IGNORED")
    return path


def file_sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _committed(path: Path) -> bool:
    tracked = subprocess.run(
        ["git", "-C", str(ROOT), "ls-files", "--error-unmatch", str(path)],
        capture_output=True,
        check=False,
    )
    clean = subprocess.run(
        ["git", "-C", str(ROOT), "diff", "--quiet", "HEAD", "--", str(path)], check=False
    )
    return tracked.returncode == 0 and clean.returncode == 0


def _write(path: Path, text: str) -> None:
    with open(path, "x", encoding="utf-8") as handle:  # exclusive: never overwrite
        handle.write(text)
    os.chmod(path, 0o600)


def numbered_text(text: str) -> tuple[str, list[tuple[int, int, int]]]:
    """Sentence units as numbered lines; uncovered text is shown, never hidden."""
    units = sentences(text, "prepared_text")
    lines, index, cursor = [], [], 0
    for number, unit in enumerate(units, 1):
        gap = text[cursor : unit.span.start]
        if gap.strip():
            lines.append(f"[—] {gap.strip()}")
        lines.append(f"[{number}] {text[unit.span.start : unit.span.end]}")
        index.append((unit.span.start, unit.span.end, number))
        cursor = unit.span.end
    if text[cursor:].strip():
        lines.append(f"[—] {text[cursor:].strip()}")
    return "\n".join(lines), index


def sentence_numbers(
    index: list[tuple[int, int, int]], start: int, end: int, field: str = "prepared_text"
) -> str:
    """Numbers of the sentence units a span touches; title spans are named as such."""
    if field != "prepared_text":
        return "título"
    hits = [str(n) for s, e, n in index if s < end and start < e]
    return ", ".join(hits) or "[—]"


def lexical_inventory(text: str) -> list[dict[str, Any]]:
    """S32 vocabulary hits with exact-substring occurrence counts. Contrast, never gold."""
    found: dict[tuple[str, str], int] = {}
    for category, vocabulary in VOCABULARY.items():
        for aliases in vocabulary.values():
            for alias in aliases:
                for match in re.finditer(
                    r"(?<![\w-])" + re.escape(alias) + r"(?![\w-])", text, re.I
                ):
                    found[(category, match[0])] = text.count(match[0])
    return [
        {"category": c, "term": t, "occurrences": n, "citable_under_contract": n == 1}
        for (c, t), n in sorted(found.items())
    ]


def _answers(keys: list[str]) -> str:
    return "\n".join(f"{key} = " for key in keys)


A06_DOC_KEYS = ["C4.cobertura", "C6.evento", "C6.evento_trecho", "C7.juizo", "confianca", "notas"]
A06_MENTION_KEYS = ["C1.correcao", "C2.fundamentacao", "C3.categoria_escopo"]
A08_DOC_KEYS = ["S3.cobertura", "S5.escopo", "S6.redundancia", "S7.juizo", "confianca", "notas"]
A08_SPAN_KEYS = ["S1.correcao", "S2.fundamentacao"]
A05_KEYS = ["A05.rotulo", "A05.motivo", "A05.frases", "confianca", "notas"]
OPTIONAL = {"notas", "C6.evento_trecho", "A05.frases", "A05.motivo"}


def _header(item: dict[str, Any], stage: int, protocol_sha256: str) -> str:
    if item["kind"] == "A05" and stage == 1:
        # Blind stage 1: neutral code only, no rank or identifier of the document.
        title = f"# Ficha Q — A05 — documento D{item['code']:02d}"
    else:
        candidate = item["row"]["candidate"]["example_id"]
        title = f"# Ficha Q — {item['kind']} — rank {item['rank']:02d} (`{candidate}`)"
    return (
        f"{title}\n\n"
        f"Protocolo `s51-c1v2-q-review-v1`, sha256 `{protocol_sha256}`. Etapa {stage}.\n"
        "Preencha somente depois de `=`, uma resposta por linha, com os valores do protocolo.\n"
        "Não edite o texto acima do bloco de respostas.\n"
    )


def q_items(corpus: dict[str, Any], c1: dict[str, Any], include_a05: bool) -> list[dict[str, Any]]:
    items = []
    for rank, (row, checkpoint) in enumerate(
        zip(_selected(corpus), c1["checkpoints"], strict=True), 1
    ):
        stages = checkpoint["result"]["stages"]
        for stage in ("A06", "A08"):
            if stages[stage]["status"] == "SUCCEEDED":
                items.append({"kind": stage, "rank": rank, "row": row, "stages": stages})
        if include_a05:
            items.append({"kind": "A05", "rank": rank, "row": row, "stages": stages})
    # A05 forms get neutral codes in a fixed pseudo-random order, unrelated to rank.
    blind = sorted(
        (i for i in items if i["kind"] == "A05"),
        key=lambda i: hashlib.sha256(
            ("s51-q-a05|" + i["row"]["candidate"]["example_id"]).encode()
        ).hexdigest(),
    )
    for code, item in enumerate(blind, 1):
        item["code"] = code
    return items


def stage1_form(item: dict[str, Any], protocol_sha256: str) -> str:
    document = PreparedDocument.from_mapping(item["row"]["prepared"])
    text = document.prepared_text or ""
    body, index = numbered_text(text)
    kind, stages = item["kind"], item["stages"]
    parts = [
        _header(item, 1, protocol_sha256),
        f"## Título\n\n{document.normalized_title or '(sem título)'}\n",
        f"## Texto (`prepared_text`, frases numeradas)\n\n{body}\n",
    ]
    keys: list[str]
    if kind == "A06":
        mentions = stages["A06"]["result"]["mentions"]
        listing = (
            "\n".join(
                f"- M{i}: `{m['category']}` — “{m['text']}”" for i, m in enumerate(mentions, 1)
            )
            or "- (nenhuma menção)"
        )
        events = len(stages["A06"]["result"]["events"])
        parts.append(f"## Saída selada do A06 (C1-v2)\n\n{listing}\n\nEventos: {events}\n")
        keys = [f"M{i}.{k}" for i in range(1, len(mentions) + 1) for k in A06_MENTION_KEYS]
        keys += A06_DOC_KEYS + ["C5.omissao.1", "C5.omissao.2", "C5.omissao.3"]
    elif kind == "A08":
        spans = stages["A08"]["result"]["evidence"]
        listing = "\n".join(
            f"- T{i} = frase [{sentence_numbers(index, e['span']['start'], e['span']['end'], e['span']['field'])}]: “{e['text']}”"
            for i, e in enumerate(spans, 1)
        )
        parts.append(f"## Saída selada do A08 (C1-v2)\n\n{listing}\n")
        keys = [f"T{i}.{k}" for i in range(1, len(spans) + 1) for k in A08_SPAN_KEYS]
        keys += A08_DOC_KEYS + ["S4.omissao.1", "S4.omissao.2", "S4.omissao.3"]
    else:
        parts.append("## Rótulos das condições\n\nOcultos nesta etapa.\n")
        keys = A05_KEYS
    parts.append(f"## Respostas\n\n```\n{_answers(keys)}\n```\n")
    return "\n".join(parts)


def stage2_form(item: dict[str, Any], c0_row: dict[str, Any], protocol_sha256: str) -> str:
    document = PreparedDocument.from_mapping(item["row"]["prepared"])
    text = document.prepared_text or ""
    _, index = numbered_text(text)
    kind, stages = item["kind"], item["stages"]
    parts = [
        _header(item, 2, protocol_sha256),
        "Contraste auxiliar. **Não é referência gold.**\n",
    ]
    if kind == "A05":
        lines = []
        for name, stage in (("C0", c0_row["stages"]["A05"]), ("C1-v2", stages["A05"])):
            label, reason, evidence = a05_outcome(stage)
            cited = (
                ", ".join(
                    sentence_numbers(index, e["start"], e["end"], e["field"]) for e in evidence
                )
                or "—"
            )
            lines.append(f"- {name}: `{label}` ({reason}); frases citadas: {cited}")
        parts.append("## Rótulos das condições\n\n" + "\n".join(lines) + "\n")
        keys = ["A05.pos_contraste", "notas"]
    else:
        inventory = lexical_inventory(text)
        listing = (
            "\n".join(
                f"- `{i['category']}` “{i['term']}”: {i['occurrences']}× "
                f"({'citável' if i['citable_under_contract'] else 'não citável: repetido'})"
                for i in inventory
            )
            or "- (nenhum termo do vocabulário S32)"
        )
        parts.append(f"## Inventário léxico S32 (ocorrências exatas no campo)\n\n{listing}\n")
        c0_stage = c0_row["stages"][kind]
        if c0_stage["result"] is None:
            c0_text = f"`{c0_stage['status']}`"
        elif kind == "A06":
            c0_text = (
                ", ".join(f"`{c}` “{t}”" for c, t in mention_set(c0_stage["result"]) or [])
                or "(vazio)"
            )
        else:
            c0_text = ", ".join(
                f"frase [{sentence_numbers(index, s[1], s[2], s[0])}]"
                for s in summary_spans(c0_stage["result"]) or []
            )
        parts.append(f"## Saída do C0 (`RULE_BASELINE`)\n\n{c0_text}\n")
        prefix = "C5" if kind == "A06" else "S4"
        keys = [f"{prefix}.omissao_apos_contraste.1", f"{prefix}.omissao_apos_contraste.2", "notas"]
    parts.append(
        "## Respostas da etapa 2 (só acréscimos; a etapa 1 está selada)\n\n"
        f"```\n{_answers(keys)}\n```\n"
    )
    return "\n".join(parts)


def parse_answers(text: str) -> dict[str, str]:
    block = re.search(r"## Respostas[^\n]*\n\n```\n(.*?)```", text, re.S)
    _require(block is not None, "ANSWER_BLOCK_MISSING")
    answers = {}
    assert block is not None
    for line in block.group(1).splitlines():
        if "=" in line:
            key, value = line.split("=", 1)
            answers[key.strip()] = value.strip()
    return answers


def optional_answer(key: str) -> bool:
    """Notes, event quote, A05 detail and extra omission lines may stay empty.

    The first omission line is required: write `nenhuma` when nothing is missing.
    """
    return key in OPTIONAL or re.search(r"omissao\.[2-9]$", key) is not None


def stage1_complete(text: str) -> bool:
    return all(value or optional_answer(key) for key, value in parse_answers(text).items())


def _form_name(item: dict[str, Any], stage: int) -> str:
    if item["kind"] == "A05":
        return f"q-a05-d{item['code']:02d}-stage{stage}.md"
    return f"q-{item['kind'].lower()}-r{item['rank']:02d}-stage{stage}.md"


def q_prepare(
    corpus: dict[str, Any],
    c1: dict[str, Any],
    protocol: Path,
    protocol_sha256: str,
    output: Path,
    include_a05: bool,
    require_committed: bool = True,
) -> dict[str, Any]:
    _require(file_sha256(protocol) == protocol_sha256, "PROTOCOL_HASH_MISMATCH")
    if require_committed:
        _require(_committed(protocol), "PROTOCOL_NOT_COMMITTED_UNCHANGED")
    output = private_target(output)
    output.mkdir(mode=0o700)  # must not exist: one preparation per protocol freeze
    items = q_items(corpus, c1, include_a05)
    forms = []
    for item in items:
        name = _form_name(item, 1)
        _write(output / name, stage1_form(item, protocol_sha256))
        forms.append(
            {
                "kind": item["kind"],
                "rank": item["rank"],
                "candidate_id": item["row"]["candidate"]["example_id"],
                "stage1": name,
            }
        )
    manifest = {
        "schema": Q_SCHEMA,
        "protocol_sha256": protocol_sha256,
        "corpus_sha256": fingerprint(corpus),
        "c1_checkpoint_sha256": [fingerprint(c) for c in c1["checkpoints"]],
        "include_a05": include_a05,
        "forms": forms,
        "classification": "EXPLORATORY_SINGLE_REVIEWER",
    }
    _write(output / "manifest.json", _dump(manifest) + "\n")
    return manifest


def q_reveal(
    corpus: dict[str, Any], c1: dict[str, Any], c0: dict[str, Any], output: Path
) -> dict[str, Any]:
    output = private_target(output)
    manifest = json.loads((output / "manifest.json").read_text(encoding="utf-8"))
    _require(manifest["schema"] == Q_SCHEMA, "MANIFEST_INVALID")
    _require(manifest["corpus_sha256"] == fingerprint(corpus), "CORPUS_IDENTITY_MISMATCH")
    _require(
        manifest["c1_checkpoint_sha256"] == [fingerprint(c) for c in c1["checkpoints"]],
        "C1_CHECKPOINTS_CHANGED",
    )
    _require(not (output / "stage1-seal.json").exists(), "ALREADY_REVEALED")
    seal = {}
    for form in manifest["forms"]:
        path = output / form["stage1"]
        _require(
            stage1_complete(path.read_text(encoding="utf-8")), f"STAGE1_INCOMPLETE:{form['stage1']}"
        )
        seal[form["stage1"]] = file_sha256(path)
    _write(
        output / "stage1-seal.json", _dump({"schema": SEAL_SCHEMA, "stage1_sha256": seal}) + "\n"
    )
    items = {(i["kind"], i["rank"]): i for i in q_items(corpus, c1, manifest["include_a05"])}
    for form in manifest["forms"]:
        item = items[(form["kind"], form["rank"])]
        c0_row = c0["results"]["rows"][form["rank"] - 1]
        _write(output / _form_name(item, 2), stage2_form(item, c0_row, manifest["protocol_sha256"]))
    return {"sealed": len(seal), "stage2_written": len(manifest["forms"])}


# --- Q review by Claude Code judges ------------------------------------------------
# The script only organizes packages and verifies results; the judge is a fresh
# Claude Code context (never a fork) that reads one package and writes one JSON.

JUDGE_PROTOCOL = "s51-c1v2-q-judge-v1"
JUDGE_MANIFEST_SCHEMA = "s51-c1v2-q-judge-manifest-v1"
JUDGE_OUTPUT_SCHEMA = "s51-c1v2-q-judge-output-v1"
JUDGE_SEAL_SCHEMA = "s51-c1v2-q-judge-seal-v1"
BATCH_SIZE = 5
CODE_PREFIX = {"A05": "D", "A06": "E", "A08": "S"}
CATEGORIES = ("microorganism", "antimicrobial", "resistance", "one_health", "location", "date")
EVENT_TYPES = ("outbreak", "resistance_detection", "surveillance")
CONFIDENCE = ("high", "medium", "low")
SURFACES = ("claude-code-subagent", "claude-code-session")
AGENT_LABEL = {
    "A05": "A05 — relevância do documento (nenhuma saída de agente é mostrada)",
    "A06": "A06 — extração de menções e eventos",
    "A08": "A08 — resumo extrativo",
}
LAUNCH = """Avalie o pacote do ARIES indicado abaixo, como avaliador independente.

1. Leia somente o arquivo: {package}
2. Siga exatamente as instruções contidas nele.
3. Grave o resultado, um único objeto JSON, como arquivo novo em: {output}
   Use "batch_id": "{batch_id}" e "package_sha256": "{package_sha256}".
4. Não leia outros arquivos, não pesquise o repositório, não execute comandos e não
   acesse a web.
5. Ao terminar, responda apenas "concluído" ou descreva o impedimento.
"""


def judge_items(corpus: dict[str, Any], c1: dict[str, Any]) -> list[dict[str, Any]]:
    """A05 for all 23 documents plus every valid A06/A08 output, under neutral codes."""
    items = []
    for rank, (row, checkpoint) in enumerate(
        zip(_selected(corpus), c1["checkpoints"], strict=True), 1
    ):
        stages = checkpoint["result"]["stages"]
        for kind in STAGES:
            if kind == "A05" or stages[kind]["status"] == "SUCCEEDED":
                items.append({"kind": kind, "rank": rank, "row": row, "stages": stages})
    for kind in STAGES:
        group = sorted(
            (i for i in items if i["kind"] == kind),
            key=lambda i: hashlib.sha256(
                f"s51-q-judge|{i['kind']}|{i['row']['candidate']['example_id']}".encode()
            ).hexdigest(),
        )
        for number, item in enumerate(group, 1):
            item["code"] = f"{CODE_PREFIX[kind]}{number:02d}"
    return sorted(items, key=lambda i: i["code"])


def balanced_batches(codes: list[str], size: int = BATCH_SIZE) -> list[list[str]]:
    """Fewest batches of at most `size`, as even as possible (23 -> 5,5,5,4,4)."""
    if not codes:
        return []
    count = -(-len(codes) // size)
    base, extra = divmod(len(codes), count)
    batches, start = [], 0
    for index in range(count):
        end = start + base + (1 if index < extra else 0)
        batches.append(codes[start:end])
        start = end
    return batches


def document_units(row: dict[str, Any]) -> list[str]:
    """Citable units: 0 is the title, 1..n the `sentences()` units of `prepared_text`."""
    document = PreparedDocument.from_mapping(row["prepared"])
    text = document.prepared_text or ""
    units = sentences(text, "prepared_text")
    return [document.normalized_title or ""] + [text[u.span.start : u.span.end] for u in units]


def judge_item_block(item: dict[str, Any]) -> str:
    document = PreparedDocument.from_mapping(item["row"]["prepared"])
    body, index = numbered_text(document.prepared_text or "")
    parts = [
        f"### Item {item['code']}\n",
        f"[0] {document.normalized_title or '(sem título)'}\n{body}\n",
    ]
    if item["kind"] == "A06":
        result = item["stages"]["A06"]["result"]
        mentions = "\n".join(
            f"- M{i}: `{m['category']}` — “{m['text']}” (frase "
            f"{sentence_numbers(index, m['evidence']['start'], m['evidence']['end'], m['evidence']['field'])})"
            for i, m in enumerate(result["mentions"], 1)
        )
        events = "\n".join(
            f"- V{i}: `{e['event_type']}` — “{e['text']}”"
            for i, e in enumerate(result["events"], 1)
        )
        parts.append(
            "Saída do agente avaliado (A06):\n\n"
            f"Menções:\n{mentions or '- (nenhuma)'}\n\nEventos:\n{events or '- (nenhum)'}\n"
        )
    elif item["kind"] == "A08":
        spans = "\n".join(
            f"- T{i} (frase "
            f"{sentence_numbers(index, e['span']['start'], e['span']['end'], e['span']['field'])}"
            f"): “{e['text']}”"
            for i, e in enumerate(item["stages"]["A08"]["result"]["evidence"], 1)
        )
        parts.append(f"Saída do agente avaliado (A08), trechos selecionados:\n\n{spans}\n")
    return "\n".join(parts)


def judge_package(
    batch_id: str, kind: str, items: list[dict[str, Any]], instructions: str, digest: str
) -> str:
    header = (
        f"# Pacote de avaliação {batch_id}\n\n"
        f"- Protocolo: `{JUDGE_PROTOCOL}`\n"
        f"- Instruções: `s51-c1v2-q-judge-instructions-v1`, SHA-256 `{digest}`\n"
        f"- Agente avaliado: {AGENT_LABEL[kind]}\n"
        f"- Itens, na ordem da saída: {', '.join(i['code'] for i in items)}\n\n"
        "Frases numeradas `[n]` podem ser citadas como `sentence: n`; o título é `[0]`. "
        "Linhas `[—]` não pertencem a frases numeradas e não podem ser citadas.\n\n"
        "## Instruções congeladas\n\n"
    )
    blocks = "\n".join(judge_item_block(item) for item in items)
    return f"{header}{instructions.rstrip()}\n\n## Itens\n\n{blocks}"


def judge_prepare(
    corpus: dict[str, Any],
    c1: dict[str, Any],
    protocol: Path,
    protocol_sha256: str,
    instructions: Path,
    instructions_sha256: str,
    root: Path,
    require_committed: bool = True,
) -> dict[str, Any]:
    for path, digest, name in (
        (protocol, protocol_sha256, "PROTOCOL"),
        (instructions, instructions_sha256, "INSTRUCTIONS"),
    ):
        _require(file_sha256(path) == digest, f"{name}_HASH_MISMATCH")
        if require_committed:
            _require(_committed(path), f"{name}_NOT_COMMITTED_UNCHANGED")
    root = private_target(root)
    root.mkdir(mode=0o700)  # one preparation per freeze; never reused
    (root / "batches").mkdir(mode=0o700)
    (root / "outputs").mkdir(mode=0o700)
    items = judge_items(corpus, c1)
    by_code = {item["code"]: item for item in items}
    text = instructions.read_text(encoding="utf-8")
    batches = []
    for kind in STAGES:
        codes = [item["code"] for item in items if item["kind"] == kind]
        for number, group in enumerate(balanced_batches(codes), 1):
            batch_id = f"{kind}-B{number}"
            directory = root / "batches" / batch_id
            directory.mkdir(mode=0o700)
            package = directory / "PACKAGE.md"
            _write(
                package,
                judge_package(
                    batch_id, kind, [by_code[c] for c in group], text, instructions_sha256
                ),
            )
            digest = file_sha256(package)
            for suffix in ("", ".r2"):
                launch = LAUNCH.format(
                    package=package,
                    output=root / "outputs" / f"{batch_id}{suffix}.json",
                    batch_id=batch_id,
                    package_sha256=digest,
                )
                _write(directory / f"LAUNCH{suffix.replace('.', '-')}.txt", launch)
            batches.append(
                {"batch_id": batch_id, "kind": kind, "codes": group, "package_sha256": digest}
            )
    manifest = {
        "schema": JUDGE_MANIFEST_SCHEMA,
        "protocol": JUDGE_PROTOCOL,
        "protocol_sha256": protocol_sha256,
        "instructions_sha256": instructions_sha256,
        "corpus_sha256": fingerprint(corpus),
        "c1_checkpoint_sha256": [fingerprint(c) for c in c1["checkpoints"]],
        "batches": batches,
        "items": {
            item["code"]: {
                "kind": item["kind"],
                "rank": item["rank"],
                "candidate_id": item["row"]["candidate"]["example_id"],
                "prepared_sha256": PreparedDocument.from_mapping(
                    item["row"]["prepared"]
                ).output_sha256,
            }
            for item in items
        },
        "classification": "EXPLORATORY_AUTOMATED_JUDGE",
    }
    _write(root / "manifest.json", _dump(manifest) + "\n")
    return manifest


def _quote_ok(units: list[str], evidence: Any, keys: set[str]) -> bool:
    return (
        isinstance(evidence, dict)
        and set(evidence) == keys
        and type(evidence["sentence"]) is int
        and 0 <= evidence["sentence"] < len(units)
        and isinstance(evidence["quote"], str)
        and bool(evidence["quote"].strip())
        and evidence["quote"] in units[evidence["sentence"]]
    )


def _common_errors(entry: dict[str, Any], keys: set[str]) -> list[str]:
    expected = keys | {"code", "justification", "confidence", "uncertainties"}
    if set(entry) != expected:
        return ["KEYS"]
    errors = []
    if not isinstance(entry["justification"], str) or not entry["justification"].strip():
        errors.append("JUSTIFICATION")
    if entry["confidence"] not in CONFIDENCE:
        errors.append("CONFIDENCE")
    if not isinstance(entry["uncertainties"], list) or not all(
        isinstance(u, str) for u in entry["uncertainties"]
    ):
        errors.append("UNCERTAINTIES")
    return errors


def _a05_errors(entry: dict[str, Any], item: dict[str, Any]) -> list[str]:
    keys = {"label", "criteria", "exclusions", "amr_one_health_relation", "evidence"}
    errors = _common_errors(entry, keys)
    if errors[:1] == ["KEYS"]:
        return errors
    units = document_units(item["row"])
    label, criteria, exclusions = entry["label"], entry["criteria"], entry["exclusions"]
    if label not in ("RELEVANT", "IRRELEVANT", "UNCERTAIN"):
        errors.append("LABEL")
    if (
        not isinstance(criteria, list)
        or len(set(criteria)) != len(criteria)
        or not set(criteria) <= {"R1", "R2", "R3", "R4", "R5"}
    ):
        errors.append("CRITERIA")
    if (
        not isinstance(exclusions, list)
        or len(set(exclusions)) != len(exclusions)
        or not set(exclusions) <= {"E1", "E2", "E3"}
    ):
        errors.append("EXCLUSIONS")
    relation = entry["amr_one_health_relation"]
    if not isinstance(relation, str) or not relation.strip():
        errors.append("AMR_ONE_HEALTH_RELATION")
    evidence = entry["evidence"]
    if not isinstance(evidence, list) or not all(
        _quote_ok(units, e, {"sentence", "quote"}) for e in evidence
    ):
        errors.append("EVIDENCE_NOT_LITERAL")
    elif label in ("RELEVANT", "IRRELEVANT") and not evidence:
        errors.append("EVIDENCE_MISSING")
    if label == "RELEVANT" and not criteria:
        errors.append("RELEVANT_WITHOUT_CRITERIA")
    if label == "IRRELEVANT" and (criteria or not exclusions):
        errors.append("IRRELEVANT_CRITERIA_INCOHERENT")
    if label == "UNCERTAIN" and not entry["uncertainties"]:
        errors.append("UNCERTAIN_WITHOUT_UNCERTAINTIES")
    return errors


def _a06_errors(entry: dict[str, Any], item: dict[str, Any]) -> list[str]:
    keys = {"mentions", "omissions", "events_expected", "coverage", "empty_verdict", "overall"}
    errors = _common_errors(entry, keys)
    if errors[:1] == ["KEYS"]:
        return errors
    units = document_units(item["row"])
    result = item["stages"]["A06"]["result"]
    mentions = entry["mentions"]
    verdicts = ("CORRECT", "WRONG_CATEGORY", "INSUFFICIENT_EVIDENCE", "NOT_PERTINENT")
    if not isinstance(mentions, list) or len(mentions) != len(result["mentions"]):
        errors.append("MENTIONS_COUNT")
    else:
        for position, judged in enumerate(mentions, 1):
            if (
                not isinstance(judged, dict)
                or set(judged) != {"index", "verdict", "expected_category", "note"}
                or judged["index"] != position
                or judged["verdict"] not in verdicts
                or judged["expected_category"] not in (None, *CATEGORIES)
                or (judged["verdict"] == "WRONG_CATEGORY" and judged["expected_category"] is None)
                or not isinstance(judged["note"], str)
            ):
                errors.append(f"MENTION_{position}")
    omissions = entry["omissions"]
    keys_omission = {"term", "category", "sentence", "quote", "importance"}
    if not isinstance(omissions, list) or not all(
        _quote_ok(units, {k: o[k] for k in ("sentence", "quote")}, {"sentence", "quote"})
        if isinstance(o, dict) and set(o) == keys_omission
        else False
        for o in omissions
    ):
        errors.append("OMISSION_NOT_LITERAL")
    elif not all(
        o["category"] in CATEGORIES
        and o["importance"] in ("high", "medium")
        and isinstance(o["term"], str)
        and bool(o["term"].strip())
        and o["term"] in o["quote"]
        for o in omissions
    ):
        errors.append("OMISSION_FIELDS")
    events = entry["events_expected"]
    if not isinstance(events, list) or not all(
        _quote_ok(units, {k: e[k] for k in ("sentence", "quote")}, {"sentence", "quote"})
        and e["event_type"] in EVENT_TYPES
        if isinstance(e, dict) and set(e) == {"event_type", "sentence", "quote"}
        else False
        for e in events
    ):
        errors.append("EVENTS_EXPECTED")
    if type(entry["coverage"]) is not int or entry["coverage"] not in (0, 1, 2):
        errors.append("COVERAGE")
    produced = len(result["mentions"]) + len(result["events"])
    allowed = ("NOT_EMPTY",) if produced else ("JUSTIFIED_EMPTY", "UNJUSTIFIED_EMPTY")
    if entry["empty_verdict"] not in allowed:
        errors.append("EMPTY_VERDICT")
    if entry["overall"] not in ("ADEQUATE", "PARTIAL", "INADEQUATE"):
        errors.append("OVERALL")
    return errors


def _a08_errors(entry: dict[str, Any], item: dict[str, Any]) -> list[str]:
    keys = {"spans", "coverage", "usefulness", "redundancy", "omissions", "summary_quality"}
    errors = _common_errors(entry, keys)
    if errors[:1] == ["KEYS"]:
        return errors
    units = document_units(item["row"])
    sealed = item["stages"]["A08"]["result"]["evidence"]
    spans = entry["spans"]
    if not isinstance(spans, list) or len(spans) != len(sealed):
        errors.append("SPANS_COUNT")
    else:
        for position, judged in enumerate(spans, 1):
            if (
                not isinstance(judged, dict)
                or set(judged) != {"index", "fidelity", "context_preserved", "grounded", "note"}
                or judged["index"] != position
                or judged["fidelity"] not in ("FAITHFUL", "DISTORTED")
                or type(judged["context_preserved"]) is not bool
                or type(judged["grounded"]) is not bool
                or not isinstance(judged["note"], str)
            ):
                errors.append(f"SPAN_{position}")
    for name in ("coverage", "usefulness"):
        if type(entry[name]) is not int or entry[name] not in (0, 1, 2):
            errors.append(name.upper())
    if type(entry["redundancy"]) is not bool:
        errors.append("REDUNDANCY")
    omissions = entry["omissions"]
    if not isinstance(omissions, list) or not all(
        _quote_ok(units, {k: o[k] for k in ("sentence", "quote")}, {"sentence", "quote"})
        and o["importance"] in ("high", "medium")
        if isinstance(o, dict) and set(o) == {"sentence", "quote", "importance"}
        else False
        for o in omissions
    ):
        errors.append("OMISSION_NOT_LITERAL")
    if entry["summary_quality"] not in ("GOOD", "PARTIAL", "POOR"):
        errors.append("SUMMARY_QUALITY")
    return errors


ITEM_VALIDATORS = {"A05": _a05_errors, "A06": _a06_errors, "A08": _a08_errors}


def validate_judge_output(
    path: Path, batch: dict[str, Any], items: dict[str, dict[str, Any]]
) -> list[str]:
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError):
        return ["INVALID_JSON"]
    if not isinstance(value, dict) or set(value) != {
        "schema",
        "batch_id",
        "package_sha256",
        "evaluator",
        "items",
    }:
        return ["TOP_LEVEL_KEYS"]
    errors = []
    if value["schema"] != JUDGE_OUTPUT_SCHEMA:
        errors.append("SCHEMA")
    if value["batch_id"] != batch["batch_id"]:
        errors.append("BATCH_ID")
    if value["package_sha256"] != batch["package_sha256"]:
        errors.append("PACKAGE_SHA256")
    evaluator = value["evaluator"]
    if (
        not isinstance(evaluator, dict)
        or set(evaluator) != {"model", "surface"}
        or not isinstance(evaluator["model"], str)
        or not evaluator["model"].strip()
        or evaluator["surface"] not in SURFACES
    ):
        errors.append("EVALUATOR")
    entries = value["items"]
    codes = (
        [e.get("code") if isinstance(e, dict) else None for e in entries]
        if isinstance(entries, list)
        else None
    )
    if codes != batch["codes"]:
        return errors + ["ITEM_CODES"]
    for entry in entries:
        item = items[entry["code"]]
        errors += [f"{entry['code']}:{e}" for e in ITEM_VALIDATORS[item["kind"]](entry, item)]
    return errors


def _judge_manifest(corpus: dict[str, Any], c1: dict[str, Any], root: Path) -> dict[str, Any]:
    manifest: dict[str, Any] = json.loads((root / "manifest.json").read_text(encoding="utf-8"))
    _require(manifest["schema"] == JUDGE_MANIFEST_SCHEMA, "MANIFEST_INVALID")
    _require(manifest["corpus_sha256"] == fingerprint(corpus), "CORPUS_IDENTITY_MISMATCH")
    _require(
        manifest["c1_checkpoint_sha256"] == [fingerprint(c) for c in c1["checkpoints"]],
        "C1_CHECKPOINTS_CHANGED",
    )
    return manifest


def judge_check(corpus: dict[str, Any], c1: dict[str, Any], root: Path) -> dict[str, Any]:
    """Per batch: VALID (first valid attempt), INVALID or MISSING. Writes nothing."""
    root = private_target(root)
    manifest = _judge_manifest(corpus, c1, root)
    items = {item["code"]: item for item in judge_items(corpus, c1)}
    _require(set(items) == set(manifest["items"]), "ITEM_SET_CHANGED")
    report = {}
    for batch in manifest["batches"]:
        batch_id = batch["batch_id"]
        package = root / "batches" / batch_id / "PACKAGE.md"
        _require(file_sha256(package) == batch["package_sha256"], f"PACKAGE_CHANGED:{batch_id}")
        attempts = []
        for name in (f"{batch_id}.json", f"{batch_id}.r2.json"):
            path = root / "outputs" / name
            if path.exists():
                attempts.append(
                    {
                        "file": name,
                        "sha256": file_sha256(path),
                        "errors": validate_judge_output(path, batch, items),
                    }
                )
        valid = [a for a in attempts if not a["errors"]]
        report[batch_id] = {
            "status": "VALID" if valid else ("INVALID" if attempts else "MISSING"),
            "selected": valid[0]["file"] if valid else None,
            "attempts": attempts,
        }
    seal_path = root / "seal.json"
    if seal_path.exists():
        # After the freeze nothing may change: no edited, added or removed judgment.
        seal = json.loads(seal_path.read_text(encoding="utf-8"))
        _require(
            seal.get("schema") == JUDGE_SEAL_SCHEMA
            and seal.get("manifest_sha256") == file_sha256(root / "manifest.json")
            and seal.get("batches") == report,
            "SEALED_JUDGMENTS_CHANGED",
        )
    return report


def require_sealed(corpus: dict[str, Any], c1: dict[str, Any], root: Path) -> dict[str, Any]:
    """Gate for any reveal: the seal must exist and still match every judgment."""
    root = private_target(root)
    _require((root / "seal.json").exists(), "NOT_SEALED")
    return judge_check(corpus, c1, root)


def judge_seal(corpus: dict[str, Any], c1: dict[str, Any], root: Path) -> dict[str, Any]:
    """Freeze every judgment before any reveal: all batches valid, hashes recorded once."""
    root = private_target(root)
    _require(not (root / "seal.json").exists(), "ALREADY_SEALED")
    report = judge_check(corpus, c1, root)
    pending = sorted(k for k, v in report.items() if v["status"] != "VALID")
    _require(not pending, "BATCHES_NOT_VALID:" + ",".join(pending))
    seal = {
        "schema": JUDGE_SEAL_SCHEMA,
        "manifest_sha256": file_sha256(root / "manifest.json"),
        "batches": report,
    }
    _write(root / "seal.json", _dump(seal) + "\n")  # exclusive: a second seal is refused
    return {"sealed_batches": len(report)}


# --- CLI -----------------------------------------------------------------------------


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    commands = parser.add_subparsers(dest="command", required=True)
    for name in (
        "compare",
        "f0",
        "q-prepare",
        "q-reveal",
        "judge-prepare",
        "judge-check",
        "judge-seal",
    ):
        command = commands.add_parser(name)
        command.add_argument(
            "--corpus", type=Path, required=True, help="frozen E23 corpus directory"
        )
        command.add_argument("--corpus-sha256", required=True, help="expected logical corpus hash")
        command.add_argument("--c1-batch", type=Path, required=True)
        command.add_argument("--c1-ledger", type=Path, required=True)
        if name in ("compare", "q-reveal"):
            command.add_argument("--c0", type=Path, required=True, help="C0 result directory")
        if name == "compare":
            command.add_argument("--rows", type=Path, help="optional private per-document JSON")
        if name.startswith(("q-", "judge-")):
            command.add_argument(
                "--output", type=Path, required=True, help="private, git-ignored directory"
            )
        if name == "q-prepare":
            command.add_argument("--protocol", type=Path, required=True)
            command.add_argument("--protocol-sha256", required=True)
            command.add_argument("--include-a05", action="store_true")
        if name == "judge-prepare":
            command.add_argument("--protocol", type=Path, required=True)
            command.add_argument("--protocol-sha256", required=True)
            command.add_argument("--instructions", type=Path, required=True)
            command.add_argument("--instructions-sha256", required=True)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    try:
        c0_dir = getattr(args, "c0", None)
        corpus, c1, c0 = reopen_inputs(
            args.corpus, args.corpus_sha256, args.c1_batch, args.c1_ledger, c0_dir
        )
        if args.command == "compare":
            assert c0 is not None
            value = compare(c0, c1, args.c1_batch)
            if args.rows:
                _write(private_target(args.rows), _dump(value["rows"]) + "\n")
            print(_dump(value["summary"]))
        elif args.command == "f0":
            print(_dump(reconstruct_requests(corpus, c1)))
        elif args.command == "q-prepare":
            manifest = q_prepare(
                corpus, c1, args.protocol, args.protocol_sha256, args.output, args.include_a05
            )
            print(
                _dump(
                    {
                        "forms": len(manifest["forms"]),
                        "protocol_sha256": manifest["protocol_sha256"],
                    }
                )
            )
        elif args.command == "q-reveal":
            assert c0 is not None
            print(_dump(q_reveal(corpus, c1, c0, args.output)))
        elif args.command == "judge-prepare":
            manifest = judge_prepare(
                corpus,
                c1,
                args.protocol,
                args.protocol_sha256,
                args.instructions,
                args.instructions_sha256,
                args.output,
            )
            print(_dump({b["batch_id"]: b["codes"] for b in manifest["batches"]}))
        elif args.command == "judge-check":
            report = judge_check(corpus, c1, args.output)
            print(_dump(report))
            return 0 if all(v["status"] == "VALID" for v in report.values()) else 1
        else:
            print(_dump(judge_seal(corpus, c1, args.output)))
    except AnalysisError as error:
        print(f"refused: {error}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
