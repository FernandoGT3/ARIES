"""Offline analysis script: authored fixtures only; no private data, model or network."""

import json
import re
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "extensions"))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "experimental"))

import s51_c1v2_offline_analysis as analysis
from s51_b.adapter import execute_deterministic
from test_s51_a import request_data as request_data
from test_s51_a_v2 import v2 as v2
from test_s51_b import _auth as c0_authorization
from test_s51_b_c1 import authored_corpus as authored_corpus
from test_s51_b_c1_gcp_resumability import _finalize, _run

from aries.preprocessing.contracts import fingerprint

ROOT = Path(__file__).resolve().parents[1]


def test_kappa_is_agreement_and_undefined_without_variation():
    pairs = [("relevant", "relevant"), ("irrelevant", "irrelevant"), ("relevant", "irrelevant")]
    # po = 2/3; pe = (2*1 + 1*2) / 9 = 4/9; kappa = (2/3 - 4/9) / (5/9) = 0.4
    assert analysis.cohen_kappa(pairs) == 0.4
    assert analysis.cohen_kappa([]) is None
    assert analysis.cohen_kappa([("relevant", "relevant")] * 3) is None


def test_sets_spans_and_overlap_are_order_free():
    result = {
        "mentions": [
            {"category": "resistance", "text": "AMR"},
            {"category": "resistance", "text": "amr"},
        ]
    }
    assert analysis.mention_set(result) == [("resistance", "amr")]
    assert analysis.mention_set(None) is None
    left = [{"field": "prepared_text", "start": 0, "end": 10}]
    assert analysis.spans_overlap(left, [{"field": "prepared_text", "start": 9, "end": 12}])
    assert not analysis.spans_overlap(left, [{"field": "prepared_text", "start": 10, "end": 12}])
    assert not analysis.spans_overlap(left, [{"field": "normalized_title", "start": 0, "end": 5}])


def test_stage1_completeness_requires_judgments_but_not_optional_lines():
    form = (
        "## Respostas\n\n```\nC4.cobertura = 2\nnotas = \nC5.omissao.1 = {}\nC5.omissao.2 = \n```\n"
    )
    assert analysis.stage1_complete(form.format("nenhuma"))
    assert not analysis.stage1_complete(form.format(""))
    with pytest.raises(analysis.AnalysisError):
        analysis.parse_answers("sem bloco de respostas")


def test_private_output_inside_repository_must_be_git_ignored(tmp_path):
    with pytest.raises(analysis.AnalysisError, match="OUTPUT_NOT_GIT_IGNORED"):
        analysis.private_target(ROOT / "docs" / "q-forms")
    assert analysis.private_target(tmp_path / "forms") == (tmp_path / "forms").resolve()


@pytest.fixture
def sealed(authored_corpus):
    frozen, now, root = authored_corpus
    batch, ledger = root / "c1-batch", root / "c1-ledger.db"
    for index in range(1, 24):
        _, execution, paths = _run(frozen, now, root, batch, ledger, index)
        _finalize(frozen, batch, ledger, execution, paths, now)
    c0 = root / "c0"
    execute_deterministic(
        root / "corpus", fingerprint(frozen), c0_authorization(frozen, now), c0, clock=lambda: now
    )
    return root / "corpus", fingerprint(frozen), batch, ledger, c0


def test_compare_and_f0_reopen_canonically_and_are_deterministic(sealed):
    corpus_dir, digest, batch, ledger, c0_dir = sealed
    corpus, c1, c0 = analysis.reopen_inputs(corpus_dir, digest, batch, ledger, c0_dir)
    first = analysis.compare(c0, c1, batch)
    assert first == analysis.compare(c0, c1, batch)
    summary = first["summary"]
    assert summary["documents"] == 23
    assert summary["interpretation"] == "AGREEMENT_NOT_ACCURACY"
    assert sum(summary["A05"]["crosstab"].values()) == 23
    assert summary["cost"]["C1_money_cost"] == "NOT_MEASURED"
    f0 = analysis.reconstruct_requests(corpus, c1)
    assert f0["failed"] == [] and f0["controls"] > 0
    assert f0["controls_matched"] == f0["controls"]
    with pytest.raises(analysis.AnalysisError, match="CORPUS_IDENTITY_MISMATCH"):
        analysis.reopen_inputs(corpus_dir, "0" * 64, batch, ledger, c0_dir)


def test_cli_refuses_wrong_corpus_hash_without_writing(sealed, capsys):
    corpus_dir, _, batch, ledger, _ = sealed
    code = analysis.main(
        ["f0", "--corpus", str(corpus_dir), "--corpus-sha256", "0" * 64]
        + ["--c1-batch", str(batch), "--c1-ledger", str(ledger)]
    )
    assert code == 2
    assert "CORPUS_IDENTITY_MISMATCH" in capsys.readouterr().err


def test_q_forms_hide_contrast_until_stage1_is_sealed(sealed, tmp_path):
    corpus_dir, digest, batch, ledger, c0_dir = sealed
    corpus, c1, c0 = analysis.reopen_inputs(corpus_dir, digest, batch, ledger, c0_dir)
    protocol = tmp_path / "protocol.md"
    protocol.write_text("authored protocol fixture\n", encoding="utf-8")
    output = tmp_path / "forms"
    with pytest.raises(analysis.AnalysisError, match="PROTOCOL_HASH_MISMATCH"):
        analysis.q_prepare(corpus, c1, protocol, "0" * 64, output, True, require_committed=False)
    digest_protocol = analysis.file_sha256(protocol)
    manifest = analysis.q_prepare(
        corpus, c1, protocol, digest_protocol, output, True, require_committed=False
    )
    a05 = [f for f in manifest["forms"] if f["kind"] == "A05"]
    assert len(a05) == 23
    stage1 = sorted(output.glob("*stage1.md"))
    blind = [p.read_text() for p in stage1 if "-a05-" in p.name]
    assert all("Ocultos nesta etapa" in text for text in blind)
    # Stage 1 of A05 names neither the rank nor the document identifier.
    assert all("rank" not in text.splitlines()[0] for text in blind)
    assert not any(f["candidate_id"] in text for f in manifest["forms"] for text in blind)
    assert not list(output.glob("*stage2.md"))
    with pytest.raises(analysis.AnalysisError, match="STAGE1_INCOMPLETE"):
        analysis.q_reveal(corpus, c1, c0, output)
    for path in stage1:
        text = re.sub(r"^(\S+) = $", r"\1 = x", path.read_text(), flags=re.M)
        path.chmod(0o600)
        path.write_text(text)
    revealed = analysis.q_reveal(corpus, c1, c0, output)
    assert revealed == {"sealed": len(stage1), "stage2_written": len(stage1)}
    assert "Não é referência gold" in next(output.glob("q-a05-*stage2.md")).read_text()
    with pytest.raises(analysis.AnalysisError, match="ALREADY_REVEALED"):
        analysis.q_reveal(corpus, c1, c0, output)
    with pytest.raises(FileExistsError):
        analysis.q_prepare(
            corpus, c1, protocol, digest_protocol, output, True, require_committed=False
        )


def test_batches_are_few_and_balanced():
    sizes = [len(b) for b in analysis.balanced_batches([f"D{i:02d}" for i in range(1, 24)])]
    assert sizes == [5, 5, 5, 4, 4]
    assert [len(b) for b in analysis.balanced_batches(list("abcdefg"))] == [4, 3]
    assert analysis.balanced_batches(["S01", "S02"]) == [["S01", "S02"]]
    assert analysis.balanced_batches([]) == []


def _valid_entry(item):
    units = analysis.document_units(item["row"])
    quote = {"sentence": 1, "quote": units[1][:12]}
    common = {"code": item["code"], "justification": "j", "confidence": "medium"}
    if item["kind"] == "A05":
        return common | {
            "label": "RELEVANT",
            "criteria": ["R1"],
            "exclusions": [],
            "amr_one_health_relation": "r",
            "evidence": [quote],
            "uncertainties": [],
        }
    if item["kind"] == "A06":
        result = item["stages"]["A06"]["result"]
        produced = len(result["mentions"]) + len(result["events"])
        return common | {
            "mentions": [
                {"index": i, "verdict": "CORRECT", "expected_category": None, "note": ""}
                for i in range(1, len(result["mentions"]) + 1)
            ],
            "omissions": [],
            "events_expected": [],
            "coverage": 1,
            "empty_verdict": "NOT_EMPTY" if produced else "JUSTIFIED_EMPTY",
            "overall": "PARTIAL",
            "uncertainties": [],
        }
    spans = item["stages"]["A08"]["result"]["evidence"]
    return common | {
        "spans": [
            {
                "index": i,
                "fidelity": "FAITHFUL",
                "context_preserved": True,
                "grounded": True,
                "note": "",
            }
            for i in range(1, len(spans) + 1)
        ],
        "coverage": 1,
        "usefulness": 1,
        "redundancy": False,
        "omissions": [],
        "summary_quality": "PARTIAL",
        "uncertainties": [],
    }


def _write_output(root, batch, items, name=None, mutate=None):
    value = {
        "schema": analysis.JUDGE_OUTPUT_SCHEMA,
        "batch_id": batch["batch_id"],
        "package_sha256": batch["package_sha256"],
        "evaluator": {"model": "authored-fixture", "surface": "claude-code-subagent"},
        "items": [_valid_entry(items[code]) for code in batch["codes"]],
    }
    if mutate:
        mutate(value)
    path = root / "outputs" / (name or f"{batch['batch_id']}.json")
    path.write_text(json.dumps(value, ensure_ascii=False), encoding="utf-8")


def test_judge_packages_validation_and_seal(sealed, tmp_path):
    corpus_dir, digest, batch, ledger, _ = sealed
    corpus, c1, _ = analysis.reopen_inputs(corpus_dir, digest, batch, ledger)
    protocol, instructions = tmp_path / "protocol.md", tmp_path / "instructions.md"
    protocol.write_text("authored protocol fixture\n", encoding="utf-8")
    instructions.write_text("# Authored judge instructions fixture\n", encoding="utf-8")
    root = tmp_path / "judge"
    with pytest.raises(analysis.AnalysisError, match="INSTRUCTIONS_HASH_MISMATCH"):
        analysis.judge_prepare(
            corpus,
            c1,
            protocol,
            analysis.file_sha256(protocol),
            instructions,
            "0" * 64,
            root,
            require_committed=False,
        )
    manifest = analysis.judge_prepare(
        corpus,
        c1,
        protocol,
        analysis.file_sha256(protocol),
        instructions,
        analysis.file_sha256(instructions),
        root,
        require_committed=False,
    )
    a05 = [b for b in manifest["batches"] if b["kind"] == "A05"]
    assert [len(b["codes"]) for b in a05] == [5, 5, 5, 4, 4]
    identities = [v["candidate_id"] for v in manifest["items"].values()]
    for path in root.glob("batches/*/*"):
        text = path.read_text(encoding="utf-8")
        # Packages and launch prompts never name the document, its rank or any result.
        assert not any(identity in text for identity in identities)
    prior = (
        "TOPIC_AMR",
        "OUT_OF_SCOPE",
        "EXPLICIT_AMR_PHRASE",
        "NO_RULE_MATCH",
        "AMBIGUOUS_SCOPE",
        "TITLE_ONLY_SIGNAL",
        "SUCCEEDED",
        "INVALID_RESPONSE",
        "SKIPPED",
        "Saída do agente",
    )
    for path in root.glob("batches/A05-*/PACKAGE.md"):
        # A05 judges receive no prior classification, status or agent output at all.
        assert not any(marker in path.read_text(encoding="utf-8") for marker in prior)
    for path in root.glob("batches/A0[68]-*/PACKAGE.md"):
        assert "Saída do agente avaliado" in path.read_text(encoding="utf-8")
    assert "Authored judge instructions fixture" in (root / "batches/A05-B1/PACKAGE.md").read_text()
    items = {item["code"]: item for item in analysis.judge_items(corpus, c1)}
    report = analysis.judge_check(corpus, c1, root)
    assert {v["status"] for v in report.values()} == {"MISSING"}
    with pytest.raises(analysis.AnalysisError, match="NOT_SEALED"):
        analysis.require_sealed(corpus, c1, root)  # no reveal before the freeze
    first = manifest["batches"][0]
    units = analysis.document_units(items[first["codes"][0]]["row"])
    quote = units[1][:12]
    wrong = next(j for j in range(len(units)) if j != 1 and quote not in units[j])

    def wrong_sentence(value):
        value["items"][0]["evidence"] = [{"sentence": wrong, "quote": quote}]

    def missing_item(value):
        value["items"].pop()

    for mutate, code in ((wrong_sentence, "EVIDENCE_NOT_LITERAL"), (missing_item, "ITEM_CODES")):
        _write_output(root, first, items, mutate=mutate)
        errors = analysis.judge_check(corpus, c1, root)[first["batch_id"]]["attempts"][0]["errors"]
        assert any(code in error for error in errors)
        (root / "outputs" / f"{first['batch_id']}.json").unlink()

    def break_quote(value):
        value["items"][0]["evidence"] = [{"sentence": 1, "quote": "not in the text at all"}]

    _write_output(root, first, items, mutate=break_quote)
    assert analysis.judge_check(corpus, c1, root)[first["batch_id"]]["status"] == "INVALID"
    with pytest.raises(analysis.AnalysisError, match="BATCHES_NOT_VALID"):
        analysis.judge_seal(corpus, c1, root)
    _write_output(root, first, items, name=f"{first['batch_id']}.r2.json")
    for other in manifest["batches"][1:]:
        _write_output(root, other, items)
    report = analysis.judge_check(corpus, c1, root)
    assert {v["status"] for v in report.values()} == {"VALID"}
    assert report[first["batch_id"]]["selected"] == f"{first['batch_id']}.r2.json"
    assert analysis.judge_seal(corpus, c1, root) == {"sealed_batches": len(manifest["batches"])}
    with pytest.raises(analysis.AnalysisError, match="ALREADY_SEALED"):
        analysis.judge_seal(corpus, c1, root)
    assert analysis.require_sealed(corpus, c1, root) == report
    sealed_output = root / "outputs" / f"{manifest['batches'][1]['batch_id']}.json"
    original = sealed_output.read_text(encoding="utf-8")
    sealed_output.write_text(original.replace('"justification": "j"', '"justification": "k"', 1))
    with pytest.raises(analysis.AnalysisError, match="SEALED_JUDGMENTS_CHANGED"):
        analysis.judge_check(corpus, c1, root)  # a judgment edited after the seal
    with pytest.raises(analysis.AnalysisError, match="SEALED_JUDGMENTS_CHANGED"):
        analysis.require_sealed(corpus, c1, root)
    sealed_output.write_text(original)
    assert analysis.require_sealed(corpus, c1, root) == report
    package = root / "batches" / first["batch_id"] / "PACKAGE.md"
    package.chmod(0o600)
    package.write_text(package.read_text() + "tampered\n")
    with pytest.raises(analysis.AnalysisError, match="PACKAGE_CHANGED"):
        analysis.judge_check(corpus, c1, root)
