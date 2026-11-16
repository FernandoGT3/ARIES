"""Q-v2 (E4): automated exploratory reference for the C1-v3, offline engine.

Implements docs/s51-c1v3-q-v2-protocol-v1.md, which operationalizes section 9 of the
frozen E1. Stages, each prepared, checked and sealed write-once in its own private
directory (outside the repository):

  A       inventory of the P13 documents (only the documents are shown)
  B1      blind verdicts on the deduplicated union of accepted A06 elements, and the
          A08 rubric on unique summaries
  B2      semantic pairing of the non-exact candidate mentions to inventory items
  reveal  deterministic sets, coverage, A06 classes, A08 measures, C1-C3, selection

Every function is pure over its inputs; the evaluator sessions are never started here.
The Q v1 mechanism is reused by import (numbered sentences, balanced batches, exclusive
writes, launch prompt); the Q v1 documents, judgments and seal are never touched.
The reference is exploratory, never gold; no precision, recall or F1 is computed.
"""

from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
from typing import Any

import s51_c1v2_offline_analysis as c1v2

from aries.extraction.contracts import CATEGORIES
from aries.preprocessing.contracts import PreparedDocument, fingerprint
from aries.summarization.baseline import sentences

PROTOCOL = "s51-c1v3-q-v2"
# Frozen 14/11/2026; the hashes live here, never inside the frozen documents.
PROTOCOL_PATH = "docs/s51-c1v3-q-v2-protocol-v1.md"
INSTRUCTIONS_PATH = "docs/s51-c1v3-q-v2-instructions-v1.md"
PROTOCOL_SHA256 = "5527d212f31b89c490877235f505f22d1dbf87b48cf23d9314edc1a96885c14a"
INSTRUCTIONS_SHA256 = "4189acf09d65857ba8bbf4604b9b3abd118f54ad6b59be20fde88b2d2e0e90a8"
OUTPUT_SCHEMA = "s51-c1v3-q-v2-output-v1"
MANIFEST_SCHEMA = "s51-c1v3-q-v2-manifest-v1"
SEAL_SCHEMA = "s51-c1v3-q-v2-seal-v1"
BLOCKED_SCHEMA = "s51-c1v3-q-v2-blocked-v1"
INVENTORY_SCHEMA = "s51-c1v3-q-v2-inventory-v1"
COMPILED_SCHEMA = "s51-c1v3-q-v2-compiled-v1"
CLASSIFICATION = "EXPLORATORY_AUTOMATED_JUDGE_NOT_GOLD"
BATCH_SIZE = 5
ATTEMPTS = ("", ".r2")
OUTSIDE = "FORA_DO_CONTRATO"
CENTRALITY = ("CENTRAL", "SECUNDARIO")
MENTION_VERDICTS = ("CORRETA", "CATEGORIA_ERRADA", "FORA_DE_ESCOPO", "SEM_FUNDAMENTO")
EVENT_VERDICTS = ("SUSTENTADO", "SEM_FUNDAMENTO")
RUBRIC = ("fidelity_qualifiers", "coverage", "clarity", "concision", "triage_usefulness")
NONE_ITEM = "NENHUM"
ACCEPTED_A06 = ("ACCEPTED", "PARTIAL")
VARIANTS = ("P", "P+V2", "P+V1", "P+V1+V2")
REFERENCE = "C1-v2"


class QError(RuntimeError):
    """Protocol, integrity or immutability precondition not met; nothing is written."""


def _require(condition: bool, code: str) -> None:
    if not condition:
        raise QError(code)


def _text(value: Any) -> bool:
    return isinstance(value, str) and bool(value.strip())


def _sha(text: str) -> str:
    return hashlib.sha256(text.encode()).hexdigest()


def _order(salt: str, keys: list[str]) -> list[str]:
    return sorted(keys, key=lambda key: _sha(f"{PROTOCOL}|{salt}|{key}"))


# --- documents --------------------------------------------------------------------


def units(document: PreparedDocument) -> list[str]:
    """Citable units: 0 is the title, 1..n the sentence units of `prepared_text`."""
    text = document.prepared_text or ""
    return [document.normalized_title or ""] + [
        text[u.span.start : u.span.end] for u in sentences(text, "prepared_text")
    ]


def unit_spans(document: PreparedDocument) -> list[tuple[str, int, int]]:
    text = document.prepared_text or ""
    title = document.normalized_title or ""
    return [("normalized_title", 0, len(title))] + [
        ("prepared_text", u.span.start, u.span.end) for u in sentences(text, "prepared_text")
    ]


def fields(document: PreparedDocument) -> dict[str, str]:
    return {
        "normalized_title": document.normalized_title or "",
        "prepared_text": document.prepared_text or "",
    }


def occurrences(text: str, needle: str) -> list[int]:
    """Every start position, overlapping ones included (as the exact locator)."""
    found, start = [], text.find(needle) if needle else -1
    while start >= 0:
        found.append(start)
        start = text.find(needle, start + 1)
    return found


def quote_ok(document: PreparedDocument, value: Any) -> bool:
    found = units(document)
    return (
        isinstance(value, dict)
        and set(value) == {"sentence", "quote"}
        and type(value["sentence"]) is int
        and 0 <= value["sentence"] < len(found)
        and _text(value["quote"])
        and value["quote"] in found[value["sentence"]]
    )


def numbered(document: PreparedDocument) -> str:
    body, _ = c1v2.numbered_text(document.prepared_text or "")
    return f"[0] {document.normalized_title or '(sem título)'}\n{body}"


def sentence_of(document: PreparedDocument, field: str, start: int, end: int) -> str:
    if field != "prepared_text":
        return "0"
    hits = [
        str(n) for n, (_, s, e) in enumerate(unit_spans(document)) if n and s < end and start < e
    ]
    return ", ".join(hits) or "[—]"


# --- schemas (the same definitions the instructions show) -------------------------


def _common(entry: Any, keys: set[str]) -> list[str]:
    if not isinstance(entry, dict) or set(entry) != keys | {"code", "confidence", "uncertainties"}:
        return ["ITEM_KEYS"]
    errors = []
    if entry["confidence"] not in c1v2.CONFIDENCE:
        errors.append("CONFIDENCE")
    if not isinstance(entry["uncertainties"], list) or not all(
        _text(u) for u in entry["uncertainties"]
    ):
        errors.append("UNCERTAINTIES")
    return errors


def validate_a(entry: Any, document: PreparedDocument) -> list[str]:
    errors = _common(entry, {"items", "essential_units"})
    if errors == ["ITEM_KEYS"]:
        return errors
    text = fields(document)
    items = entry["items"]
    if not isinstance(items, list):
        return [*errors, "ITEMS"]
    keys = {
        "local_id",
        "category",
        "free_label",
        "concept",
        "surface_forms",
        "quotes",
        "centrality",
        "justification",
    }
    for n, item in enumerate(items, 1):
        where = f"items[{n}]"
        if not isinstance(item, dict) or set(item) != keys:
            errors.append(f"{where}:KEYS")
            continue
        if item["local_id"] != f"K{n:02d}":
            errors.append(f"{where}:LOCAL_ID")
        category = item["category"]
        if category not in CATEGORIES and category != OUTSIDE:
            errors.append(f"{where}:CATEGORY")
        if (category == OUTSIDE) != _text(item["free_label"]) or (
            category != OUTSIDE and item["free_label"] is not None
        ):
            errors.append(f"{where}:FREE_LABEL")
        if not _text(item["concept"]) or not _text(item["justification"]):
            errors.append(f"{where}:TEXT")
        if item["centrality"] not in CENTRALITY:
            errors.append(f"{where}:CENTRALITY")
        forms = item["surface_forms"]
        if (
            not isinstance(forms, list)
            or not forms
            or not all(_text(f) for f in forms)
            or len(set(forms)) != len(forms)
        ):
            errors.append(f"{where}:SURFACE_FORMS")
            forms = []
        for form in forms:
            if not any(occurrences(t, form) for t in text.values()):
                errors.append(f"{where}:SURFACE_FORM_NOT_LITERAL")
        quotes = item["quotes"]
        if not isinstance(quotes, list) or not quotes:
            errors.append(f"{where}:QUOTES")
            continue
        for quote in quotes:
            if not quote_ok(document, quote):
                errors.append(f"{where}:QUOTE_NOT_LITERAL")
            elif not any(form in quote["quote"] for form in forms):
                errors.append(f"{where}:QUOTE_WITHOUT_SURFACE_FORM")
    units_ = entry["essential_units"]
    if not isinstance(units_, list):
        return [*errors, "ESSENTIAL_UNITS"]
    for n, unit in enumerate(units_, 1):
        where = f"essential_units[{n}]"
        if not isinstance(unit, dict) or set(unit) != {
            "local_id",
            "sentence",
            "quote",
            "justification",
        }:
            errors.append(f"{where}:KEYS")
            continue
        if unit["local_id"] != f"U{n:02d}":
            errors.append(f"{where}:LOCAL_ID")
        if not quote_ok(document, {"sentence": unit["sentence"], "quote": unit["quote"]}):
            errors.append(f"{where}:QUOTE_NOT_LITERAL")
        if not _text(unit["justification"]):
            errors.append(f"{where}:TEXT")
    return errors


def validate_b1_a06(entry: Any, elements: list[dict[str, Any]]) -> list[str]:
    errors = _common(entry, {"elements"})
    if errors == ["ITEM_KEYS"]:
        return errors
    judged = entry["elements"]
    if not isinstance(judged, list) or len(judged) != len(elements):
        return [*errors, "ELEMENTS_COUNT"]
    for n, (verdict, element) in enumerate(zip(judged, elements, strict=True), 1):
        where = f"elements[{n}]"
        if not isinstance(verdict, dict) or set(verdict) != {
            "element",
            "verdict",
            "expected_category",
            "note",
        }:
            errors.append(f"{where}:KEYS")
            continue
        if verdict["element"] != n:
            errors.append(f"{where}:ORDER")
        if not isinstance(verdict["note"], str):
            errors.append(f"{where}:NOTE")
        if element["kind"] == "mention":
            if verdict["verdict"] not in MENTION_VERDICTS:
                errors.append(f"{where}:VERDICT")
            wrong = verdict["verdict"] == "CATEGORIA_ERRADA"
            expected = verdict["expected_category"]
            if (wrong and (expected not in CATEGORIES or expected == element["category"])) or (
                not wrong and expected is not None
            ):
                errors.append(f"{where}:EXPECTED_CATEGORY")
        else:
            if verdict["verdict"] not in EVENT_VERDICTS or verdict["expected_category"] is not None:
                errors.append(f"{where}:VERDICT")
    return errors


def validate_b1_a08(entry: Any, summary: str) -> list[str]:
    errors = _common(entry, {"scores", "unsupported_claims", "justification"})
    if errors == ["ITEM_KEYS"]:
        return errors
    scores = entry["scores"]
    if (
        not isinstance(scores, dict)
        or set(scores) != set(RUBRIC)
        or not all(type(v) is int and 0 <= v <= 2 for v in scores.values())
    ):
        errors.append("SCORES")
    claims = entry["unsupported_claims"]
    if not isinstance(claims, list):
        errors.append("UNSUPPORTED_CLAIMS")
    else:
        for claim in claims:
            if (
                not isinstance(claim, dict)
                or set(claim) != {"summary_quote", "reason"}
                or not _text(claim["summary_quote"])
                or claim["summary_quote"] not in summary
                or not _text(claim["reason"])
            ):
                errors.append("UNSUPPORTED_CLAIM")
    if not _text(entry["justification"]):
        errors.append("JUSTIFICATION")
    return errors


def validate_b2(entry: Any, labels: list[str]) -> list[str]:
    errors = _common(entry, {"item", "justification"})
    if errors == ["ITEM_KEYS"]:
        return errors
    if entry["item"] not in [*labels, NONE_ITEM]:
        errors.append("ITEM_NOT_A_CANDIDATE")
    if not _text(entry["justification"]):
        errors.append("JUSTIFICATION")
    return errors


def validate_output(value: Any, batch: dict[str, Any], stage: str, item_errors: Any) -> list[str]:
    """Envelope and every item, in the batch order; `item_errors(code, entry)`."""
    keys = {"schema", "stage", "batch_id", "package_sha256", "evaluator", "items"}
    if not isinstance(value, dict) or set(value) != keys:
        return ["OUTPUT_KEYS"]
    errors = []
    if (value["schema"], value["stage"], value["batch_id"], value["package_sha256"]) != (
        OUTPUT_SCHEMA,
        stage,
        batch["batch_id"],
        batch["package_sha256"],
    ):
        errors.append("OUTPUT_BINDING")
    evaluator = value["evaluator"]
    if (
        not isinstance(evaluator, dict)
        or set(evaluator) != {"model", "surface"}
        or not _text(evaluator["model"])
        or evaluator["surface"] not in c1v2.SURFACES
    ):
        errors.append("EVALUATOR")
    items = value["items"]
    if (
        not isinstance(items, list)
        or [i.get("code") if isinstance(i, dict) else None for i in items] != batch["codes"]
    ):
        return [*errors, "CODES"]
    for entry in items:
        errors += [f"{entry['code']}:{e}" for e in item_errors(entry["code"], entry)]
    return errors


# --- the generic stage engine (prepare, check, seal) -------------------------------


def _stage_dir(root: Path, stage: str) -> Path:
    return c1v2.private_target(root) / stage


def write_stage(
    root: Path,
    stage: str,
    batches: list[dict[str, Any]],
    packages: dict[str, str],
    manifest: dict[str, Any],
) -> dict[str, Any]:
    """Packages, launch prompts (attempts 1 and 2) and the manifest; never reused."""
    directory = _stage_dir(root, stage)
    _require(not directory.exists(), "QV2_STAGE_EXISTS")
    root = c1v2.private_target(root)
    root.mkdir(mode=0o700, exist_ok=True)
    directory.mkdir(mode=0o700)
    (directory / "batches").mkdir(mode=0o700)
    (directory / "outputs").mkdir(mode=0o700)
    written = []
    for batch in batches:
        folder = directory / "batches" / batch["batch_id"]
        folder.mkdir(mode=0o700)
        package = folder / "PACKAGE.md"
        c1v2._write(package, packages[batch["batch_id"]])
        digest = c1v2.file_sha256(package)
        for suffix in ATTEMPTS:
            c1v2._write(
                folder / f"LAUNCH{suffix.replace('.', '-')}.txt",
                c1v2.LAUNCH.format(
                    package=package,
                    output=directory / "outputs" / f"{batch['batch_id']}{suffix}.json",
                    batch_id=batch["batch_id"],
                    package_sha256=digest,
                ),
            )
        written.append({**batch, "package_sha256": digest})
    value = {
        "schema": MANIFEST_SCHEMA,
        "protocol": PROTOCOL,
        "stage": stage,
        "classification": CLASSIFICATION,
        **manifest,
        "batches": written,
    }
    c1v2._write(directory / "manifest.json", c1v2._dump(value) + "\n")
    return value


def read_manifest(root: Path, stage: str) -> dict[str, Any]:
    path = _stage_dir(root, stage) / "manifest.json"
    _require(path.is_file(), "QV2_STAGE_NOT_PREPARED")
    value: dict[str, Any] = json.loads(path.read_text(encoding="utf-8"))
    _require(value.get("schema") == MANIFEST_SCHEMA and value["stage"] == stage, "QV2_MANIFEST")
    directory = _stage_dir(root, stage)
    for batch in value["batches"]:
        package = directory / "batches" / batch["batch_id"] / "PACKAGE.md"
        _require(c1v2.file_sha256(package) == batch["package_sha256"], "QV2_PACKAGE_CHANGED")
    return value


def stage_status(root: Path, stage: str, item_errors: Any) -> dict[str, Any]:
    """Per batch: VALID (first valid attempt), PENDING or BLOCKED (two invalid)."""
    manifest = read_manifest(root, stage)
    outputs = _stage_dir(root, stage) / "outputs"
    report = {}
    for batch in manifest["batches"]:
        attempts = []
        for suffix in ATTEMPTS:
            path = outputs / f"{batch['batch_id']}{suffix}.json"
            if not path.exists():
                break
            try:
                value = json.loads(path.read_text(encoding="utf-8"))
                errors = validate_output(value, batch, batch["stage"], item_errors)
            except (json.JSONDecodeError, UnicodeDecodeError, AttributeError, KeyError):
                errors = ["OUTPUT_NOT_JSON"]
            attempts.append({"file": path.name, "sha256": c1v2.file_sha256(path), "errors": errors})
            if not errors:
                break
        valid = next((a for a in attempts if not a["errors"]), None)
        state = "VALID" if valid else "BLOCKED" if len(attempts) == len(ATTEMPTS) else "PENDING"
        report[batch["batch_id"]] = {"state": state, "attempts": attempts, "valid": valid}
    return {"manifest_sha256": fingerprint(manifest), "batches": report}


def seal_stage(root: Path, stage: str, item_errors: Any) -> dict[str, Any]:
    """Seal only when every batch has a valid attempt; two invalid attempts block it."""
    directory = _stage_dir(root, stage)
    _require(not (directory / "seal.json").exists(), "QV2_ALREADY_SEALED")
    status = stage_status(root, stage, item_errors)
    blocked = {k: v for k, v in status["batches"].items() if v["state"] == "BLOCKED"}
    if blocked:
        record = directory / "blocked.json"
        if not record.exists():  # the reasons are recorded once and preserved
            c1v2._write(
                record,
                c1v2._dump({"schema": BLOCKED_SCHEMA, "stage": stage, "batches": blocked}) + "\n",
            )
        raise QError("QV2_STAGE_BLOCKED")
    _require(all(v["state"] == "VALID" for v in status["batches"].values()), "QV2_STAGE_INCOMPLETE")
    files = sorted(p.name for p in (directory / "outputs").iterdir())
    seal = {
        "schema": SEAL_SCHEMA,
        "stage": stage,
        "manifest_sha256": c1v2.file_sha256(directory / "manifest.json"),
        "outputs": {k: v["valid"] for k, v in status["batches"].items()},
        "files": {name: c1v2.file_sha256(directory / "outputs" / name) for name in files},
    }
    c1v2._write(directory / "seal.json", c1v2._dump(seal) + "\n")
    return seal


def sealed_outputs(root: Path, stage: str) -> dict[str, dict[str, Any]]:
    """Reopen a sealed stage: any edited, added or removed output refuses it."""
    directory = _stage_dir(root, stage)
    _require((directory / "seal.json").is_file(), "QV2_NOT_SEALED")
    seal = json.loads((directory / "seal.json").read_text(encoding="utf-8"))
    _require(
        seal["manifest_sha256"] == c1v2.file_sha256(directory / "manifest.json"),
        "QV2_SEALED_STAGE_CHANGED",
    )
    files = {p.name: c1v2.file_sha256(p) for p in sorted((directory / "outputs").iterdir())}
    _require(files == seal["files"], "QV2_SEALED_JUDGMENTS_CHANGED")
    read_manifest(root, stage)
    entries = {}
    for valid in seal["outputs"].values():
        value = json.loads((directory / "outputs" / valid["file"]).read_text(encoding="utf-8"))
        for entry in value["items"]:
            entries[entry["code"]] = {**entry, "_evaluator": value["evaluator"]}
    return entries


def _header(stage: str, batch_id: str, codes: list[str], instructions: str, digest: str) -> str:
    return (
        f"# Pacote Q-v2 {batch_id}\n\n"
        f"- Protocolo: `{PROTOCOL}`\n"
        f"- Instruções: `s51-c1v3-q-v2-instructions-v1`, SHA-256 `{digest}`\n"
        f"- Estágio: `{stage}`; esquema de saída `{OUTPUT_SCHEMA}`\n"
        f"- Itens, na ordem da saída: {', '.join(codes)}\n\n"
        "Frases numeradas `[n]` podem ser citadas como `sentence: n`; o título é `[0]`. "
        "Linhas `[—]` não pertencem a frases numeradas e não podem ser citadas.\n\n"
        "## Instruções congeladas\n\n"
        f"{instructions.rstrip()}\n\n## Itens\n\n"
    )


def _batches(stage: str, prefix: str, codes: list[str]) -> list[dict[str, Any]]:
    return [
        {"batch_id": f"{prefix}-{n}", "stage": stage, "codes": group}
        for n, group in enumerate(c1v2.balanced_batches(codes, BATCH_SIZE), 1)
    ]


# --- stage A: inventory -----------------------------------------------------------


def prepare_a(
    root: Path,
    documents: list[dict[str, Any]],
    instructions: str,
    provenance: dict[str, Any],
) -> dict[str, Any]:
    """`documents`: [{"candidate_id", "rank", "document"}] of P13. Only the text is shown."""
    by_id = {d["candidate_id"]: d for d in documents}
    order = _order("A", list(by_id))
    codes = {cid: f"A{n:02d}" for n, cid in enumerate(order, 1)}
    batches = _batches("A", "A", [codes[c] for c in order])
    digest = _sha(instructions)
    packages = {}
    for batch in batches:
        cid_of = {code: cid for cid, code in codes.items()}
        blocks = [
            f"### Item {code}\n\n{numbered(by_id[cid_of[code]]['document'])}\n"
            for code in batch["codes"]
        ]
        packages[batch["batch_id"]] = _header(
            "A", batch["batch_id"], batch["codes"], instructions, digest
        ) + "\n".join(blocks)
    items = {
        code: {
            "candidate_id": cid,
            "rank": by_id[cid]["rank"],
            "prepared_sha256": by_id[cid]["document"].output_sha256,
        }
        for cid, code in codes.items()
    }
    return write_stage(
        root,
        "A",
        batches,
        packages,
        {"instructions_sha256": digest, "provenance": provenance, "items": items},
    )


def a_errors(manifest: dict[str, Any], documents: dict[str, PreparedDocument]) -> Any:
    def errors(code: str, entry: Any) -> list[str]:
        cid = manifest["items"][code]["candidate_id"]
        return validate_a(entry, documents[cid])

    return errors


def inventory(
    manifest: dict[str, Any],
    entries: dict[str, dict[str, Any]],
    documents: dict[str, PreparedDocument],
) -> dict[str, Any]:
    """Deterministic expansion, citability and the E1 sets, per document."""
    result = {}
    for code, entry in sorted(entries.items()):
        meta = manifest["items"][code]
        rank, document = meta["rank"], documents[meta["candidate_id"]]
        text = fields(document)
        items = []
        for n, item in enumerate(entry["items"], 1):
            found = [
                {
                    "surface_form": form,
                    "field": name,
                    "start": start,
                    "end": start + len(form),
                    "unique_in_field": len(occurrences(value, form)) == 1,
                }
                for form in item["surface_forms"]
                for name, value in text.items()
                for start in occurrences(value, form)
            ]
            items.append(
                {
                    "item_id": f"I-r{rank:02d}-{n:02d}",
                    "category": item["category"],
                    "free_label": item["free_label"],
                    "concept": item["concept"],
                    "centrality": item["centrality"],
                    "surface_forms": item["surface_forms"],
                    "quotes": item["quotes"],
                    "occurrences": found,
                    "citable": any(o["unique_in_field"] for o in found),
                }
            )
        spans = unit_spans(document)
        essential = []
        for n, unit in enumerate(entry["essential_units"], 1):
            field, start, _ = spans[unit["sentence"]]
            offset = units(document)[unit["sentence"]].index(unit["quote"])
            essential.append(
                {
                    "unit_id": f"U-r{rank:02d}-{n:02d}",
                    "field": field,
                    "start": start + offset,
                    "end": start + offset + len(unit["quote"]),
                    "quote": unit["quote"],
                }
            )
        central = [i for i in items if i["centrality"] == "CENTRAL"]
        contract = [i for i in central if i["category"] in CATEGORIES and i["citable"]]
        result[str(rank)] = {
            "candidate_id": meta["candidate_id"],
            "items": items,
            "essential_units": essential,
            "I_c": [i["item_id"] for i in central],
            "C_star": [i["item_id"] for i in contract],
            "I_nr": [
                {
                    "item_id": i["item_id"],
                    "reason": "CATEGORIA_FORA_DO_CONTRATO"
                    if i["category"] == OUTSIDE
                    else "SEM_OCORRENCIA_UNICA",
                }
                for i in central
                if i not in contract
            ],
        }
    return {"schema": INVENTORY_SCHEMA, "documents": result}


def seal_a(root: Path, documents: dict[str, PreparedDocument]) -> dict[str, Any]:
    manifest = read_manifest(root, "A")
    seal = seal_stage(root, "A", a_errors(manifest, documents))
    value = inventory(manifest, sealed_outputs(root, "A"), documents)
    c1v2._write(_stage_dir(root, "A") / "inventory.json", c1v2._dump(value) + "\n")
    return {"seal": seal, "inventory_sha256": fingerprint(value)}


def load_inventory(root: Path, documents: dict[str, PreparedDocument]) -> dict[str, Any]:
    """The inventory is re-derived from the sealed stage and must equal the written one."""
    manifest = read_manifest(root, "A")
    value = inventory(manifest, sealed_outputs(root, "A"), documents)
    written = json.loads((_stage_dir(root, "A") / "inventory.json").read_text(encoding="utf-8"))
    _require(written == json.loads(json.dumps(value)), "QV2_INVENTORY_CHANGED")
    return value


# --- condition outputs and element identities -------------------------------------


def mention_identity(m: dict[str, Any]) -> list[Any]:
    e = m["evidence"]
    return [e["field"], e["start"], e["end"], m["category"]]


def event_identity(e: dict[str, Any], mentions: dict[str, list[Any]]) -> list[Any]:
    """The E1 identity, frozen: (field, start, end, type, linked identities). Negation
    and uncertainty are not part of it; they travel as the event's representation."""
    v = e["evidence"]
    linked = sorted(mentions[i] for i in e["mention_ids"])
    return [v["field"], v["start"], v["end"], e["event_type"], linked]


def elements_of(extraction: dict[str, Any]) -> list[dict[str, Any]]:
    mentions = {m["mention_id"]: mention_identity(m) for m in extraction["mentions"]}
    found = [
        {
            "kind": "mention",
            "identity": mention_identity(m),
            "category": m["category"],
            "text": m["text"],
            "field": m["evidence"]["field"],
            "start": m["evidence"]["start"],
            "end": m["evidence"]["end"],
        }
        for m in extraction["mentions"]
    ]
    texts = {m["mention_id"]: (m["text"], m["category"]) for m in extraction["mentions"]}
    found += [
        {
            "kind": "event",
            "identity": event_identity(e, mentions),
            "event_type": e["event_type"],
            "text": e["text"],
            "field": e["evidence"]["field"],
            "start": e["evidence"]["start"],
            "end": e["evidence"]["end"],
            "linked": [texts[i] for i in e["mention_ids"]],
            "negation": e["negation"],
            "uncertainty": e["uncertainty"],
        }
        for e in extraction["events"]
    ]
    return found


def summary_key(summary: dict[str, Any]) -> list[list[Any]]:
    return [[e["span"]["field"], e["span"]["start"], e["span"]["end"]] for e in summary["evidence"]]


def summary_text(summary: dict[str, Any]) -> str:
    return "\n\n".join(e["text"] for e in summary["evidence"])


# --- stage B1 ---------------------------------------------------------------------


def prepare_b1(
    root: Path,
    documents: dict[str, dict[str, Any]],
    conditions: dict[str, dict[int, dict[str, Any]]],
    instructions: str,
    provenance: dict[str, Any],
) -> dict[str, Any]:
    """Blind union: elements and summaries deduplicated across conditions, no origin.

    `documents`: candidate_id -> {"rank", "document"}; `conditions`: name -> rank ->
    {"a06_status", "extraction", "a08_status", "summary"} (see `reveal`)."""
    sealed_outputs(root, "A")  # E1: the inventory is sealed before anything else
    by_rank = {d["rank"]: (cid, d["document"]) for cid, d in documents.items()}
    docs: dict[str, dict[str, Any]] = {}
    summaries: dict[str, dict[str, Any]] = {}
    for name, outputs in sorted(conditions.items()):
        for rank, out in sorted(outputs.items()):
            cid, _ = by_rank[rank]
            if out.get("a06_status") in ACCEPTED_A06 and out.get("extraction"):
                slot = docs.setdefault(cid, {"rank": rank, "elements": {}})
                for element in elements_of(out["extraction"]):
                    key = json.dumps(element["identity"])
                    if element["kind"] == "mention":
                        found = slot["elements"].setdefault(key, {**element, "conditions": []})
                        found["conditions"].append(name)
                        continue
                    # Same E1 identity: one element, but every distinct polarity/certainty
                    # representation is kept; more than one is a collision (never merged).
                    qualifiers = {
                        "negation": element["negation"],
                        "uncertainty": element["uncertainty"],
                    }
                    base = {k: v for k, v in element.items() if k not in qualifiers}
                    found = slot["elements"].setdefault(
                        key, {**base, "conditions": [], "representations": []}
                    )
                    found["conditions"].append(name)
                    rep = next(
                        (r for r in found["representations"] if r["qualifiers"] == qualifiers), None
                    )
                    if rep is None:
                        rep = {"qualifiers": qualifiers, "conditions": []}
                        found["representations"].append(rep)
                    rep["conditions"].append(name)
            if out.get("a08_status") == "ACCEPTED" and out.get("summary"):
                key = json.dumps([cid, summary_key(out["summary"])])
                found = summaries.setdefault(
                    key,
                    {
                        "candidate_id": cid,
                        "rank": rank,
                        "spans": summary_key(out["summary"]),
                        "text": summary_text(out["summary"]),
                        "conditions": [],
                    },
                )
                found["conditions"].append(name)
    # Protocol section 5: a document with no accepted element in any condition is not
    # judged (it stays in the E1 classes through the conditions, not through B1).
    docs = {cid: slot for cid, slot in docs.items() if slot["elements"]}
    a06_codes: dict[str, str] = {}
    items: dict[str, Any] = {}
    for n, cid in enumerate(_order("B1-A06", list(docs)), 1):
        code = f"E{n:02d}"
        a06_codes[code] = cid
        ordered = _order(f"B1-A06|{cid}", list(docs[cid]["elements"]))
        items[code] = {
            "kind": "A06",
            "candidate_id": cid,
            "rank": docs[cid]["rank"],
            "elements": [docs[cid]["elements"][k] for k in ordered],
        }
    for n, key in enumerate(_order("B1-A08", list(summaries)), 1):
        items[f"S{n:02d}"] = {"kind": "A08", **summaries[key]}
    batches = _batches("B1-A06", "B1-A06", [c for c in items if c.startswith("E")])
    batches += _batches("B1-A08", "B1-A08", [c for c in items if c.startswith("S")])
    digest = _sha(instructions)
    packages = {}
    for batch in batches:
        blocks = []
        for code in batch["codes"]:
            item = items[code]
            _, document = by_rank[item["rank"]]
            if item["kind"] == "A06":
                lines = []
                for n, e in enumerate(item["elements"], 1):
                    where = sentence_of(document, e["field"], e["start"], e["end"])
                    if e["kind"] == "mention":
                        lines.append(
                            f"- {n}. menção `{e['category']}` — “{e['text']}” (frase {where})"
                        )
                    else:
                        linked = "; ".join(f"“{t}” `{c}`" for t, c in e["linked"])
                        shown = " | ".join(
                            f"negation `{r['qualifiers']['negation']}`, "
                            f"uncertainty `{r['qualifiers']['uncertainty']}`"
                            for r in e["representations"]
                        )
                        if len(e["representations"]) > 1:
                            shown = f"COLISÃO de representações: {shown}"
                        lines.append(
                            f"- {n}. evento `{e['event_type']}` — “{e['text']}” (frase {where}); "
                            f"menções ligadas: {linked}; {shown}"
                        )
                body = "\n".join(lines)
                blocks.append(f"### Item {code}\n\n{numbered(document)}\n\nElementos:\n\n{body}\n")
            else:
                spans = "\n".join(
                    f"- T{n}: “{t}”" for n, t in enumerate(item["text"].split("\n\n"), 1)
                )
                blocks.append(f"### Item {code}\n\n{numbered(document)}\n\nResumo:\n\n{spans}\n")
        packages[batch["batch_id"]] = _header(
            batch["stage"], batch["batch_id"], batch["codes"], instructions, digest
        ) + "\n".join(blocks)
    collisions = [
        {
            "code": code,
            "batch_id": next(b["batch_id"] for b in batches if code in b["codes"]),
            "element": n,
            "identity": e["identity"],
            "representations": e["representations"],
        }
        for code, item in items.items()
        if item["kind"] == "A06"
        for n, e in enumerate(item["elements"], 1)
        if e["kind"] == "event" and len(e["representations"]) > 1
    ]
    return write_stage(
        root,
        "B1",
        batches,
        packages,
        {
            "instructions_sha256": digest,
            "provenance": provenance,
            "items": items,
            "collisions": collisions,
        },
    )


def b1_errors(manifest: dict[str, Any]) -> Any:
    def errors(code: str, entry: Any) -> list[str]:
        item = manifest["items"][code]
        if item["kind"] == "A06":
            return validate_b1_a06(entry, item["elements"])
        return validate_b1_a08(entry, item["text"])

    return errors


def seal_b1(root: Path) -> dict[str, Any]:
    """Event identity collisions block the stage before any seal: one verdict would
    cover incompatible polarity or certainty. A specific human decision is required."""
    sealed_outputs(root, "A")
    manifest = read_manifest(root, "B1")
    directory = _stage_dir(root, "B1")
    if manifest["collisions"]:
        record = directory / "blocked.json"
        if not record.exists():
            c1v2._write(
                record,
                c1v2._dump(
                    {
                        "schema": BLOCKED_SCHEMA,
                        "stage": "B1",
                        "reason": "QV2_EVENT_IDENTITY_COLLISION",
                        "decision_required": True,
                        "collisions": manifest["collisions"],
                    }
                )
                + "\n",
            )
        raise QError("QV2_EVENT_IDENTITY_COLLISION")
    return seal_stage(root, "B1", b1_errors(manifest))


def verdicts(root: Path) -> tuple[dict[str, str], dict[str, dict[str, Any]]]:
    """Mention/event identity -> verdict; summary key -> rubric and claims."""
    manifest = read_manifest(root, "B1")
    _require(not manifest["collisions"], "QV2_EVENT_IDENTITY_COLLISION")
    entries = sealed_outputs(root, "B1")
    elements, summaries = {}, {}
    for code, item in manifest["items"].items():
        entry = entries[code]
        if item["kind"] == "A06":
            for element, judged in zip(item["elements"], entry["elements"], strict=True):
                key = json.dumps([item["candidate_id"], element["identity"]])
                elements[key] = judged["verdict"]
        else:
            key = json.dumps([item["candidate_id"], item["spans"]])
            summaries[key] = {
                "scores": entry["scores"],
                "unsupported_claims": len(entry["unsupported_claims"]),
            }
    return elements, summaries


# --- stage B2 and the matching rule -------------------------------------------------


def candidates(
    inv: dict[str, Any], rank: int, mention: dict[str, Any]
) -> tuple[list[str], str | None]:
    """E1 rule: same category and overlap with an expanded occurrence in the same field.
    Returns the candidate item ids and, when exact, the only item it matches."""
    found, exact = [], set()
    for item in inv["documents"][str(rank)]["items"]:
        if item["category"] != mention["category"]:
            continue
        for occ in item["occurrences"]:
            if (
                occ["field"] == mention["field"]
                and occ["start"] < mention["end"]
                and mention["start"] < occ["end"]
            ):
                found.append(item["item_id"])
                if (occ["start"], occ["end"]) == (mention["start"], mention["end"]):
                    exact.add(item["item_id"])
                break
    only = found[0] if len(found) == 1 and found[0] in exact else None
    return found, only


def prepare_b2(
    root: Path,
    documents: dict[str, dict[str, Any]],
    instructions: str,
    provenance: dict[str, Any],
) -> dict[str, Any]:
    inv = load_inventory(root, {c: d["document"] for c, d in documents.items()})
    manifest_b1 = read_manifest(root, "B1")
    judged, _ = verdicts(root)
    by_rank = {d["rank"]: (cid, d["document"]) for cid, d in documents.items()}
    questions: dict[str, Any] = {}
    pending = []
    for item in manifest_b1["items"].values():
        if item["kind"] != "A06":
            continue
        for element in item["elements"]:
            key = json.dumps([item["candidate_id"], element["identity"]])
            if element["kind"] != "mention" or judged[key] != "CORRETA":
                continue
            found, only = candidates(inv, item["rank"], element)
            if found and only is None:
                pending.append((item, element, found, key))
    ordered = _order("B2", [p[3] for p in pending])
    by_key = {p[3]: p for p in pending}
    for n, key in enumerate(ordered, 1):
        item, element, found, _ = by_key[key]
        labels = {f"C{k}": item_id for k, item_id in enumerate(found, 1)}
        questions[f"Q{n:02d}"] = {
            "candidate_id": item["candidate_id"],
            "rank": item["rank"],
            "mention": element,
            "identity_key": key,
            "labels": labels,
        }
    batches = _batches("B2", "B2", list(questions))
    digest = _sha(instructions)
    items_by_id = {i["item_id"]: i for d in inv["documents"].values() for i in d["items"]}
    packages = {}
    for batch in batches:
        blocks = []
        for code in batch["codes"]:
            q = questions[code]
            _, document = by_rank[q["rank"]]
            m = q["mention"]
            where = sentence_of(document, m["field"], m["start"], m["end"])
            options = "\n".join(
                f"- {label}: {items_by_id[i]['concept']} (`{items_by_id[i]['category']}`); "
                f"formas: {', '.join('“' + f + '”' for f in items_by_id[i]['surface_forms'])}"
                for label, i in q["labels"].items()
            )
            blocks.append(
                f"### Item {code}\n\n{numbered(document)}\n\nMenção: `{m['category']}` — "
                f"“{m['text']}” (frase {where})\n\nCandidatos:\n\n{options}\n"
            )
        packages[batch["batch_id"]] = _header(
            "B2", batch["batch_id"], batch["codes"], instructions, digest
        ) + "\n".join(blocks)
    return write_stage(
        root,
        "B2",
        batches,
        packages,
        {"instructions_sha256": digest, "provenance": provenance, "items": questions},
    )


def b2_errors(manifest: dict[str, Any]) -> Any:
    def errors(code: str, entry: Any) -> list[str]:
        return validate_b2(entry, list(manifest["items"][code]["labels"]))

    return errors


def seal_b2(root: Path) -> dict[str, Any]:
    sealed_outputs(root, "B1")
    return seal_stage(root, "B2", b2_errors(read_manifest(root, "B2")))


def pairs(root: Path, documents: dict[str, PreparedDocument]) -> dict[str, dict[str, Any]]:
    """Mention identity -> (item, base EXATO or CONFIRMADO_B2); at most one item each."""
    inv = load_inventory(root, documents)
    judged, _ = verdicts(root)
    manifest_b1 = read_manifest(root, "B1")
    manifest_b2 = read_manifest(root, "B2")
    answers = sealed_outputs(root, "B2")
    confirmed = {
        q["identity_key"]: q["labels"].get(answers[code]["item"])
        for code, q in manifest_b2["items"].items()
    }
    result = {}
    for item in manifest_b1["items"].values():
        if item["kind"] != "A06":
            continue
        for element in item["elements"]:
            key = json.dumps([item["candidate_id"], element["identity"]])
            if element["kind"] != "mention" or judged[key] != "CORRETA":
                continue
            found, only = candidates(inv, item["rank"], element)
            if only is not None:
                result[key] = {"item_id": only, "basis": "EXATO"}
            elif confirmed.get(key):
                result[key] = {"item_id": confirmed[key], "basis": "CONFIRMADO_B2"}
    return result


# --- reveal ---------------------------------------------------------------------


def a06_class(status: str | None, mentions: int, central: int, covered: int) -> str | None:
    """E1 section 10, first matching rule (same as `s51_c1v3_analysis.a06_class`)."""
    if status is None or status == "NOT_ROUTED":
        return None
    if status not in ACCEPTED_A06 and status not in ("REJECTED", "REJECTED_ALL_DISCARDED"):
        return "FALHA_OPERACIONAL"
    if status not in ACCEPTED_A06:
        return "REJEITADA"
    if mentions == 0:
        return "VAZIA_JUSTIFICADA" if central == 0 else "VAZIA_INJUSTIFICADA"
    if central == 0:
        return "MENCOES_SEM_REFERENCIA_CENTRAL"
    if covered == 0:
        return "NAO_INFORMATIVA"
    return "PARCIALMENTE_INFORMATIVA" if covered < central else "INFORMATIVA"


def essential_literal_coverage(units_: list[dict[str, Any]], summary: dict[str, Any] | None) -> int:
    """Literal coverage of the evidence (E1): a summary span contains the unit's quote
    span. It is not semantic coverage nor synthesis quality (those are the B1 rubric)."""
    if not summary:
        return 0
    spans = [e["span"] for e in summary["evidence"]]
    return sum(
        any(
            s["field"] == u["field"] and s["start"] <= u["start"] and u["end"] <= s["end"]
            for s in spans
        )
        for u in units_
    )


def reveal(
    root: Path,
    documents: dict[str, dict[str, Any]],
    conditions: dict[str, dict[int, dict[str, Any]]],
    *,
    gates: dict[str, bool],
    ineligible: list[str],
    iso: tuple[str, str] | None = None,
) -> dict[str, Any]:
    """Per condition and document: sets, coverage, A06 class, A08 measures; C1-C3 and
    the selection order for the P*r1 variants. Missing judgments make a variant not
    evaluable (never approved by omission)."""
    plain = {c: d["document"] for c, d in documents.items()}
    inv = load_inventory(root, plain)
    judged, rubric = verdicts(root)
    paired = pairs(root, plain)
    sealed_outputs(root, "B2")
    by_rank = {d["rank"]: cid for cid, d in documents.items()}
    table: dict[str, dict[str, Any]] = {}
    for name, outputs in sorted(conditions.items()):
        rows, missing = {}, False
        for rank, out in sorted(outputs.items()):
            cid = by_rank[rank]
            doc = inv["documents"][str(rank)]
            status = out.get("a06_status")
            counts = {v: 0 for v in MENTION_VERDICTS}
            events = {v: 0 for v in EVENT_VERDICTS}
            covered: set[str] = set()
            mentions = 0
            if status in ACCEPTED_A06 and out.get("extraction"):
                for element in elements_of(out["extraction"]):
                    key = json.dumps([cid, element["identity"]])
                    verdict = judged.get(key)
                    if verdict is None:
                        missing = True
                        continue
                    if element["kind"] == "mention":
                        mentions += 1
                        counts[verdict] += 1
                        if key in paired and paired[key]["item_id"] in doc["C_star"]:
                            covered.add(paired[key]["item_id"])
                    else:
                        events[verdict] += 1
            central = len(doc["C_star"])
            klass = a06_class(status, mentions, central, len(covered))
            summary = out.get("summary") if out.get("a08_status") == "ACCEPTED" else None
            a08 = None
            if summary:
                judged_summary = rubric.get(json.dumps([cid, summary_key(summary)]))
                if judged_summary is None:
                    missing = True
                else:
                    scores = judged_summary["scores"]
                    a08 = {
                        **judged_summary,
                        "usable": scores["fidelity_qualifiers"] == 2
                        and judged_summary["unsupported_claims"] == 0
                        and scores["triage_usefulness"] >= 1,
                        "essential_literal_coverage": essential_literal_coverage(
                            doc["essential_units"], summary
                        ),
                    }
            rows[str(rank)] = {
                "a06_status": status,
                "class": klass,
                "mentions": mentions,
                "verdicts": counts,
                "event_verdicts": events,
                "I_c": len(doc["I_c"]),
                "C_star": central,
                "I_rec": sorted(covered),
                "I_nr": len(doc["I_nr"]),
                "contractual_coverage": 0.0
                if klass in ("FALHA_OPERACIONAL", "REJEITADA")
                else (len(covered) / central if central else None),
                "semantic_coverage": len(covered) / len(doc["I_c"]) if doc["I_c"] else None,
                "a08_status": out.get("a08_status"),
                "a08": a08,
                "essential_units": len(doc["essential_units"]),
            }
        table[name] = {"documents": rows, "not_evaluable": missing}
    return {
        "schema": COMPILED_SCHEMA,
        "classification": CLASSIFICATION,
        "table": table,
        "criteria": criteria(table, gates, ineligible, iso),
    }


def _informative(rows: dict[str, Any]) -> int:
    return sum(r["class"] in ("PARCIALMENTE_INFORMATIVA", "INFORMATIVA") for r in rows.values())


def _usable(rows: dict[str, Any]) -> int:
    return sum(bool(r["a08"] and r["a08"]["usable"]) for r in rows.values())


def criteria(
    table: dict[str, Any],
    gates: dict[str, bool],
    ineligible: list[str],
    iso: tuple[str, str] | None,
) -> dict[str, Any]:
    """E1 sections 11-12 for the variants, against C1-v2 under the same Q-v2."""
    reference = table[REFERENCE]["documents"]
    iso_ok = True
    if iso is not None:
        new, old = table[iso[0]]["documents"], table[iso[1]]["documents"]
        iso_ok = not any(
            bool(old[r]["a08"] and old[r]["a08"]["usable"])
            and not bool(new.get(r, {}).get("a08") and new[r]["a08"]["usable"])
            for r in old
        )
    result: dict[str, Any] = {}
    for variant in VARIANTS:
        name = f"P·r1:{variant}"
        if name not in table:
            continue
        rows = table[name]["documents"]
        n = sum(r["mentions"] for r in rows.values())
        total = {v: sum(r["verdicts"][v] for r in rows.values()) for v in MENTION_VERDICTS}
        unfounded_events = sum(r["event_verdicts"]["SEM_FUNDAMENTO"] for r in rows.values())
        c1 = (
            total["SEM_FUNDAMENTO"] == 0
            and unfounded_events == 0
            and total["FORA_DE_ESCOPO"] <= (n * 10) // 100
            and total["CATEGORIA_ERRADA"] <= (n * 20) // 100
            and all(
                r["verdicts"]["CATEGORIA_ERRADA"]
                + r["verdicts"]["FORA_DE_ESCOPO"]
                + r["verdicts"]["SEM_FUNDAMENTO"]
                <= r["verdicts"]["CORRETA"]
                for r in rows.values()
            )
        )
        c2 = _informative(rows) > _informative(reference)
        claims = sum(r["a08"]["unsupported_claims"] for r in rows.values() if r["a08"])
        c3 = claims == 0 and _usable(rows) >= _usable(reference) and iso_ok
        evaluable = not table[name]["not_evaluable"] and not table[REFERENCE]["not_evaluable"]
        result[variant] = {
            "eligible": variant not in ineligible and evaluable,
            "evaluable": evaluable,
            "gates_h0": bool(gates.get(variant)),
            "C1": c1,
            "C2": c2,
            "C3": c3,
            "n_mentions": n,
            "informative_documents": _informative(rows),
            "usable_summaries": _usable(rows),
            "unsupported_claims": claims,
        }
    chosen = next(
        (
            v
            for v in VARIANTS
            if v in result and all(result[v][k] for k in ("eligible", "gates_h0", "C1", "C2", "C3"))
        ),
        None,
    )
    return {
        "variants": result,
        "reference": {
            "informative_documents": _informative(reference),
            "usable_summaries": _usable(reference),
        },
        "a08_iso_no_paired_worsening": iso_ok,
        "selected": chosen,
        "outcome": "SELECTED" if chosen else "NONE_ELIGIBLE_AND_SATISFACTORY",
    }


def write_reveal(root: Path, value: dict[str, Any]) -> dict[str, Any]:
    directory = c1v2.private_target(root) / "reveal"
    _require(not directory.exists(), "QV2_REVEAL_EXISTS")
    directory.mkdir(mode=0o700)
    c1v2._write(directory / "compiled.json", c1v2._dump(value) + "\n")
    rows = [
        {
            "condition": name,
            "rank": rank,
            **{
                k: row[k]
                for k in (
                    "a06_status",
                    "class",
                    "mentions",
                    "I_c",
                    "C_star",
                    "I_nr",
                    "contractual_coverage",
                    "semantic_coverage",
                    "a08_status",
                )
            },
            "I_rec": len(row["I_rec"]),
        }
        for name, cond in value["table"].items()
        for rank, row in cond["documents"].items()
    ]
    c1v2._write(directory / "items.csv", c1v2._csv(rows, list(rows[0]) if rows else ["condition"]))
    files = {p.name: c1v2.file_sha256(p) for p in sorted(directory.iterdir())}
    manifest = {
        "schema": COMPILED_SCHEMA + "-manifest",
        "files": files,
        "seals": {
            s: c1v2.file_sha256(_stage_dir(root, s) / "seal.json") for s in ("A", "B1", "B2")
        },
    }
    c1v2._write(directory / "manifest.json", c1v2._dump(manifest) + "\n")
    os.chmod(directory, 0o700)
    return manifest
