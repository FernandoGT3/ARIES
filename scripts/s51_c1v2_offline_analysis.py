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


# --- CLI -----------------------------------------------------------------------------


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    commands = parser.add_subparsers(dest="command", required=True)
    for name in ("compare", "f0", "q-prepare", "q-reveal"):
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
        if name.startswith("q-"):
            command.add_argument(
                "--output", type=Path, required=True, help="private, git-ignored directory"
            )
        if name == "q-prepare":
            command.add_argument("--protocol", type=Path, required=True)
            command.add_argument("--protocol-sha256", required=True)
            command.add_argument("--include-a05", action="store_true")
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
        else:
            assert c0 is not None
            print(_dump(q_reveal(corpus, c1, c0, args.output)))
    except AnalysisError as error:
        print(f"refused: {error}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
