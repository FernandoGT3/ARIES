"""S51 portal C1-v3: projeção read-only do fechamento r1 sobre artefatos autorais.

O lote C1-v2 autoral vem da fixture `packages`; os fechamentos C1-v3, a revelação Q-v2
e as decisões são autorais e ligados por SHA-256 como os reais. A reconstrução é
injetada: os resultados dos agentes vêm dos próprios checkpoints C1-v2 autorais, de
modo que os spans são literais. Nada é inferido, reprocessado ou escrito.
"""

import json
import sys
from hashlib import sha256
from pathlib import Path
from types import SimpleNamespace

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "extensions"))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "experimental"))

from demo.s51 import c1v3 as c1v3_module
from demo.s51.c1v3 import ISO, P7, P10, P13, PRESENTATION_VERSION, VARIANTS, C1V3Presentation
from s39_p.storage import save, unseal
from test_s51_a import request_data as request_data
from test_s51_a_v2 import v2 as v2
from test_s51_b_c1 import authored_corpus as authored_corpus
from test_s51_portal import forbid_processing, request
from test_s51_portal_c1v2 import c1, packages

from aries.contracts import ContractError

assert packages  # fixture re-exportada
INSTRUMENTS = {
    "producer_sha256": "a" * 64,
    "analysis_script": "b" * 64,
    "c1v2_offline_analysis": "c" * 64,
}
CRITERIA_KEYS = ("C1", "C2", "C3", "eligible", "evaluable", "gates_h0")


def _write(path: Path, value: dict) -> str:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, sort_keys=True))
    return sha256(path.read_bytes()).hexdigest()


def _rows(p):
    """Linhas reconstruídas autorais: resultados A06/A08 aceitos da C1-v2 autoral."""
    sealed = [unseal(path)["result"] for path in sorted((p.batch / "checkpoints").glob("*.json"))]
    rows: dict = {}
    for rank in P13:
        stages = sealed[rank - 1]["stages"]
        extraction = stages["A06"]["result"] if stages["A06"]["status"] == "SUCCEEDED" else None
        summary = stages["A08"]["result"] if stages["A08"]["status"] == "SUCCEEDED" else None
        for variant in VARIANTS:
            rows.setdefault(f"P·r1:{variant}", {})[rank] = {
                "a06_status": "ACCEPTED" if extraction else "REJECTED",
                "extraction": extraction,
                "a08_status": "ACCEPTED"
                if summary
                else ("REJECTED" if extraction else "A08_NOT_APPLICABLE_A06_NOT_ACCEPTED"),
                "summary": summary,
            }
        if rank in P7:
            for name in ISO:
                rows.setdefault(name, {})[rank] = {
                    "a06_status": "NOT_ROUTED",
                    "extraction": None,
                    "a08_status": "ACCEPTED" if summary else "REJECTED",
                    "summary": summary,
                }
    return rows


@pytest.fixture
def c1v3(packages):
    rows = _rows(packages)
    data = packages.root
    per_variant = []
    for variant in VARIANTS:
        for rank in P13:
            row = rows[f"P·r1:{variant}"][rank]
            per_variant.append(
                {
                    "rank": rank,
                    "variant": variant,
                    "a06_status": row["a06_status"],
                    "a06_result_sha256": row["extraction"]["result_sha256"]
                    if row["extraction"]
                    else None,
                    "a08_status": row["a08_status"],
                    "a08_result_sha256": row["summary"]["result_sha256"]
                    if row["summary"]
                    else None,
                    "reason": None if row["extraction"] else "INVALID_LITERAL_EVIDENCE",
                    "upstream_kind": "COMPLETE" if row["extraction"] else None,
                    "summary_status": row["summary"]["status"] if row["summary"] else None,
                    "evidence_items": len(row["summary"]["evidence"]) if row["summary"] else 0,
                    "v2_typographic_matches": 0,
                }
            )
    p_r1 = _write(data / "s51-c1v3-p-r1-closure-x" / "closure.json", {"per_variant": per_variant})
    iso_items = []
    for rank in P7:
        row = rows["A08-iso"][rank]
        seal = {
            "status": row["a08_status"],
            "reason": None if row["summary"] else "SUMMARY_REQUIRES_COMPLETE_LITERAL_UNIT",
            "result_sha256": row["summary"]["result_sha256"] if row["summary"] else None,
            "summary_status": row["summary"]["status"] if row["summary"] else None,
            "evidence_items": len(row["summary"]["evidence"]) if row["summary"] else 0,
        }
        iso_items.append({"rank": rank, "a08iso": {"original": seal, "V2": seal}})
    iso = _write(data / "s51-c1v3-a08iso-closure-x" / "closure.json", {"items": iso_items})
    decisions = []
    for name in ("a06", "a08", "iso"):
        path = data / "decisions" / f"{name}.json"
        path.parent.mkdir(exist_ok=True)
        save(path, {"authored": name})
        decisions.append(path)
    variants = {
        "P": dict.fromkeys(CRITERIA_KEYS, True) | {"C2": False, "C3": False},
        "P+V2": dict.fromkeys(CRITERIA_KEYS, True) | {"C2": False, "C3": False},
        "P+V1": dict.fromkeys(CRITERIA_KEYS, True) | {"C1": False, "C3": False},
        "P+V1+V2": dict.fromkeys(CRITERIA_KEYS, True) | {"C1": False, "C3": False},
    }
    for value in variants.values():
        value.update(
            informative_documents=1, usable_summaries=2, n_mentions=3, unsupported_claims=0
        )
    criteria = {
        "a08_iso_no_paired_worsening": False,
        "outcome": "NONE_ELIGIBLE_AND_SATISFACTORY",
        "reference": {"informative_documents": 1, "usable_summaries": 2},
        "selected": None,
        "variants": variants,
    }
    table = {}
    for name, members in (
        ("C0", P10),
        ("C1-v2", P13),
        *((f"P·r1:{v}", P13) for v in VARIANTS),
        *((n, P7) for n in ISO),
    ):
        table[name] = {
            "not_evaluable": False,
            "documents": {
                str(r): {
                    "class": "PARCIALMENTE_INFORMATIVA",
                    "mentions": 2,
                    "verdicts": {"CORRETA": 2},
                    "event_verdicts": {"SUSTENTADO": 0, "SEM_FUNDAMENTO": 0},
                    "C_star": 3,
                    "I_rec": ["I-1"],
                    "contractual_coverage": 1 / 3,
                    "essential_units": 2,
                    "a08": {
                        "usable": True,
                        "unsupported_claims": 0,
                        "scores": {"fidelity_qualifiers": 2},
                        "essential_literal_coverage": 1,
                    },
                }
                for r in members
            },
        }
    reveal = data / "qv2" / "reveal"
    files = {
        "compiled.json": _write(
            reveal / "compiled.json",
            {
                "schema": "s51-c1v3-q-v2-compiled-v1",
                "classification": "EXPLORATORY_AUTOMATED_JUDGE_NOT_GOLD",
                "criteria": criteria,
                "table": table,
            },
        ),
        "manifest.json": _write(reveal / "manifest.json", {"authored": True}),
    }
    (reveal / "items.csv").write_text("authored\n")
    files["items.csv"] = sha256((reveal / "items.csv").read_bytes()).hexdigest()
    closure = {
        "schema": "s51-c1v3-r1-closure-v1",
        "classification": "EXPLORATORY_AUTOMATED_JUDGE_NOT_GOLD",
        "outcome": "NONE_ELIGIBLE_AND_SATISFACTORY",
        "selected": None,
        "selection_order": list(VARIANTS),
        "criteria": criteria,
        "corpus": {"name": "E23", "sha256": packages.sha},
        "c1v2_batch": {"manifest_sha256": packages.manifest, "status": "COMPLETE"},
        "prior_closures": {"s51-c1v3-p-r1-closure-x": p_r1, "s51-c1v3-a08iso-closure-x": iso},
        "reveal": {"files": files},
        "instruments": {
            **INSTRUMENTS,
            "decision_a06_v4": sha256(decisions[0].read_bytes()).hexdigest(),
            "decision_a08_v2": sha256(decisions[1].read_bytes()).hexdigest(),
            "decision_a08iso_v2": sha256(decisions[2].read_bytes()).hexdigest(),
            "model": "gpt-oss-20b",
            "prompts": ["h1", "h3"],
        },
        "ledger": {
            "calls": 31,
            "phase_calls": {"A06": 13, "A08": 11, "A08_ISO": 7, "R2": 0},
            "reserved_tokens": 1,
            "session_slots": 1,
        },
        "evaluator": {"model": "judge", "surface": "session", "batches": {"A": 1}},
        "incidents": [{"campaign": "x", "reason": "READ_TIMEOUT", "where": "/home/private"}],
        "r2": {"status": "NOT_EXECUTABLE_UNDER_E1_V1", "unused_calls": 54, "unused_slots": 10},
    }
    closure_sha = _write(data / "r1-closure" / "closure.json", closure)
    return SimpleNamespace(
        p=packages,
        rows=rows,
        closure=data / "r1-closure",
        closure_sha=closure_sha,
        decisions=tuple(decisions),
        reveal=reveal,
        data=data,
    )


def view(t, *, rows=None, instruments=None, closure_sha=None, at=None):
    return C1V3Presentation(
        c1(t.p, at=at),
        t.closure,
        closure_sha or t.closure_sha,
        t.decisions,
        t.reveal,
        reconstruct=lambda *args: rows if rows is not None else t.rows,
        instruments=lambda: instruments or dict(INSTRUMENTS),
    )


def test_c1v3_overview_detail_and_server(c1v3, monkeypatch):
    forbid_processing(monkeypatch)
    ledger_before = c1v3.p.ledger.read_bytes()
    presentation = view(c1v3)
    overview = presentation.overview()
    assert overview["presentation_version"] == PRESENTATION_VERSION
    assert overview["condition"] == "C1-v3"
    conclusion = overview["conclusion"]
    assert conclusion["outcome"] == "NONE_ELIGIBLE_AND_SATISFACTORY"
    assert conclusion["selected"] is None
    assert conclusion["evaluation_classification"] == "EXPLORATORY_AUTOMATED_JUDGE_NOT_GOLD"
    assert overview["design"]["populations"] == {"P13": list(P13), "P10": list(P10), "P7": list(P7)}
    assert (overview["design"]["a06_calls"], overview["design"]["a08_pairs"]) == (13, 11)
    assert overview["design"]["a08_iso_calls"] == 7
    assert overview["criteria"]["P+V1"]["C1"] is False
    assert overview["verification"]["content_verified"] == 13 * 4 + 7 * 2
    assert overview["incidents"] == [{"reason": "READ_TIMEOUT", "scope": "x"}]
    items = overview["items"]
    assert [i["rank"] for i in items] == list(P13)
    for item in items:
        assert set(item["conditions"]) == {f"P·r1:{v}" for v in VARIANTS} | (
            set(ISO) if item["rank"] in P7 else set()
        )
        assert ("P7" in item["populations"]) == (item["rank"] in P7)
    first = items[0]
    detail = presentation.document(first["query_identity"])
    document = detail["document"]
    assert document["identity"]["populations"] == first["populations"]
    condition = document["conditions"]["P·r1:P"]
    assert condition["content_verified"] is True
    assert condition["A06"] is not None and condition["qv2"]["a06_class"]
    for evidence in condition["evidence"]:
        span = evidence["span"]
        assert evidence["text"] == document["content"][span["field"]][span["start"] : span["end"]]
    assert set(document["c1v2"]["qv2"]) == ({"C0", "C1-v2"} if 1 in P10 else {"C1-v2"})
    text = json.dumps(overview) + json.dumps(detail)
    for forbidden in (str(c1v3.data), "/home/private", "approved_by", "request_sha256"):
        assert forbidden not in text
    adapters = {"C1-v2": c1(c1v3.p), "C1-v3": presentation}
    status, headers, body = request(adapters, "/api/s51/overview?condition=C1-v3")
    assert status == 200 and headers["Cache-Control"] == "no-store"
    status, _, body = request(
        adapters, f"/api/s51/document?condition=C1-v3&id={first['query_identity']}"
    )
    assert status == 200 and json.loads(body)["query_identity"] == first["query_identity"]
    status, _, _ = request(
        adapters, f"/api/s51/document?condition=C1-v2&id={first['query_identity']}"
    )
    assert status == 404
    assert c1v3.p.ledger.read_bytes() == ledger_before


def test_unverifiable_pairs_fall_back_to_structure(c1v3):
    rows = json.loads(json.dumps(c1v3.rows))
    rows = {name: {int(k): v for k, v in value.items()} for name, value in rows.items()}
    target = next(r for r in P13 if rows["P·r1:P+V1"][r]["extraction"])
    rows["P·r1:P+V1"][target]["extraction"]["result_sha256"] = "0" * 64
    presentation = view(c1v3, rows=rows)
    overview = presentation.overview()
    assert overview["verification"]["content_verified"] == 13 * 4 + 7 * 2 - 1
    item = next(i for i in overview["items"] if i["rank"] == target)
    detail = presentation.document(item["query_identity"])["document"]["conditions"]
    assert detail["P·r1:P+V1"]["content_verified"] is False
    assert detail["P·r1:P+V1"]["A06"] is None and detail["P·r1:P+V1"]["evidence"] == []
    assert detail["P·r1:P+V1"]["a06_status"] == "ACCEPTED"  # estrutura selada preservada
    assert detail["P·r1:P"]["content_verified"] is True


def test_software_mismatch_shows_structure_only(c1v3):
    changed = dict(INSTRUMENTS, analysis_script="d" * 64)
    presentation = view(c1v3, instruments=changed)
    overview = presentation.overview()
    assert overview["verification"]["software"] is False
    assert overview["verification"]["reconstruction_reason"] == "SOFTWARE_IDENTITY_MISMATCH"
    assert overview["verification"]["content_verified"] == 0
    detail = presentation.document(overview["items"][0]["query_identity"])["document"]
    assert all(c["A06"] is None and c["A08"] is None for c in detail["conditions"].values())
    assert overview["conclusion"]["outcome"] == "NONE_ELIGIBLE_AND_SATISFACTORY"


def test_integrity_failures_block_the_condition(c1v3):
    prior = c1v3.data / "s51-c1v3-p-r1-closure-x" / "closure.json"
    items = c1v3.reveal / "items.csv"
    closure_path = c1v3.closure / "closure.json"
    pristine = {path: path.read_bytes() for path in (prior, items, closure_path)}
    for failure in ("closure", "prior", "qv2", "selected", "corpus"):
        closure_sha = None
        if failure == "closure":
            closure_sha = "1" * 64
        elif failure == "prior":
            prior.write_bytes(pristine[prior] + b" ")
        elif failure == "qv2":
            items.write_text("tampered\n")
        else:
            value = json.loads(pristine[closure_path])
            if failure == "selected":
                value["selected"] = "P+V1"
            else:
                value["corpus"]["sha256"] = "2" * 64
            closure_sha = _write(closure_path, value)
        presentation = view(c1v3, closure_sha=closure_sha)
        with pytest.raises(ContractError):
            presentation.overview()
        status, _, body = request({"C1-v3": presentation}, "/api/s51/overview?condition=C1-v3")
        assert status == 409 and set(json.loads(body)) == {"state", "message"}, failure
        for path, content in pristine.items():
            path.write_bytes(content)
    assert view(c1v3).overview()["conclusion"]["selected"] is None


def test_redacted_document_hides_content_qv2_and_official_counts(c1v3, monkeypatch):
    original = c1v3_module.C1V2Presentation._reopen

    def redact(self):
        origin = original(self)
        rows = list(origin["rows"])
        first = rows[0]
        rows[0] = (*first[:3], "REDACTED", "RIGHTS_EXPIRED", first[5])
        return {**origin, "rows": rows}

    monkeypatch.setattr(c1v3_module.C1V2Presentation, "_reopen", redact)
    presentation = view(c1v3)
    overview = presentation.overview()
    item = overview["items"][0]
    assert item["display_state"] == "REDACTED" and item["title"] is None and item["qv2"] == {}
    assert all("summary_status" not in c for c in item["conditions"].values())
    assert overview["reference"] is None
    assert all(set(v) <= set(CRITERIA_KEYS) for v in overview["criteria"].values())  # só booleanos
    detail = presentation.document(item["query_identity"])["document"]
    assert detail["content"] is None and detail["c1v2"]["qv2"] == {}
    assert all(
        c["A06"] is None and c["evidence"] == [] and c["qv2"] is None
        for c in detail["conditions"].values()
    )


def test_construction_requires_identities(c1v3):
    with pytest.raises(ContractError):
        view(c1v3, closure_sha="short")
