"""Offline analysis script: authored fixtures only; no private data, model or network."""

import json
import re
import sys
from datetime import timedelta
from pathlib import Path
from types import SimpleNamespace

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "extensions"))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "experimental"))

import s51_c1v2_offline_analysis as analysis
from s39_p import storage
from s51_b.adapter import execute_deterministic
from s51_b_c1.gcp_resumability import reopen_gcp_live_resumable
from s51_b_c1_diagnostic import authorization as f_authorization
from s51_b_c1_diagnostic.registry import Registry as FRegistry
from test_s51_a import request_data as request_data
from test_s51_a_v2 import v2 as v2
from test_s51_b import _auth as c0_authorization
from test_s51_b_c1 import FixedPreflight, _authorization, _gcp_authorization, _gcp_rights
from test_s51_b_c1 import authored_corpus as authored_corpus
from test_s51_b_c1_diagnostic import InjectedExecutor, _seal_c1_batch
from test_s51_b_c1_gcp_resumability import _finalize, _run

from aries.contracts import ContractError
from aries.preprocessing import PreparedDocument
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


def test_a05_agreement_keeps_uncertain_abstention_and_error_apart():
    assert analysis.a05_agreement("RELEVANT", "relevant", "relevant") == "ALL_THREE_AGREE"
    assert analysis.a05_agreement("RELEVANT", "relevant", "irrelevant") == (
        "JUDGE_AGREES_ONLY_WITH_C0"
    )
    assert analysis.a05_agreement("IRRELEVANT", "abstained", "irrelevant") == (
        "JUDGE_AGREES_ONLY_WITH_C1V2"
    )
    assert analysis.a05_agreement("RELEVANT", "abstained", "error") == "JUDGE_DIFFERS_FROM_BOTH"
    assert analysis.a05_agreement("UNCERTAIN", "relevant", "relevant") == "JUDGE_UNCERTAIN"


def test_citability_is_conservative():
    from types import SimpleNamespace

    doc = SimpleNamespace(
        normalized_title="Gamma report", prepared_text="Alpha resists. Beta grows. Beta again."
    )

    def cls(term, quote, sentence=1):
        value = analysis.omission_citability(doc, term, quote, sentence)
        return value["classification"], value["reason"]

    assert cls("Alpha", "Alpha resists") == (
        "POTENTIAL_MODEL_OMISSION",
        "UNIQUE_OCCURRENCE_AVAILABLE",
    )
    assert cls("Beta", "Beta grows") == ("NEEDS_REVIEW", "ONLY_LONGER_SPAN_IS_UNIQUE")
    assert cls("Beta", "Beta") == ("POTENTIAL_CONTRACT_LIMITATION", "TERM_REPEATED_IN_EVERY_FIELD")
    assert cls("beta", "beta") == ("NEEDS_REVIEW", "TERM_NOT_LITERAL")
    titled = SimpleNamespace(normalized_title="Beta report", prepared_text=doc.prepared_text)
    assert analysis.omission_citability(titled, "Beta", "Beta", 2)["classification"] == (
        "POTENTIAL_MODEL_OMISSION"  # unique in the title field, repeated in the text
    )

    def event(quote):
        value = {"event_type": "surveillance", "sentence": 1, "quote": quote}
        return analysis.event_linkability(doc, value, ["Alpha", "Beta"])["classification"]

    assert event("Alpha resists") == "POTENTIAL_MODEL_OMISSION"
    assert event("Beta grows") == "POTENTIAL_CONTRACT_LIMITATION"
    assert event("Beta") == "NEEDS_REVIEW"


def test_judge_reveal_requires_intact_seal_and_is_write_once(sealed, tmp_path):
    corpus_dir, digest, batch, ledger, c0_dir = sealed
    corpus, c1, c0 = analysis.reopen_inputs(corpus_dir, digest, batch, ledger, c0_dir)
    protocol, instructions = tmp_path / "protocol.md", tmp_path / "instructions.md"
    protocol.write_text("authored protocol fixture\n", encoding="utf-8")
    instructions.write_text("# Authored judge instructions fixture\n", encoding="utf-8")
    root = tmp_path / "judge"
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
    items = {item["code"]: item for item in analysis.judge_items(corpus, c1)}

    def uncertain_first(value):
        if value["batch_id"] == "A05-B1":
            value["items"][0] |= {
                "label": "UNCERTAIN",
                "criteria": [],
                "uncertainties": ["evidência ambígua"],
            }

    for b in manifest["batches"]:
        _write_output(root, b, items, mutate=uncertain_first)
    with pytest.raises(analysis.AnalysisError, match="NOT_SEALED"):
        analysis.judge_reveal(corpus, c1, c0, root, tmp_path / "reveal-early")
    assert not (tmp_path / "reveal-early").exists()
    analysis.judge_seal(corpus, c1, root)
    outputs_before = {p.name: p.read_bytes() for p in (root / "outputs").iterdir()}
    with pytest.raises(analysis.AnalysisError, match="OUTPUT_NOT_GIT_IGNORED"):
        analysis.judge_reveal(corpus, c1, c0, root, ROOT / "docs" / "reveal-test")
    first = analysis.judge_reveal(corpus, c1, c0, root, tmp_path / "reveal-1")
    second = analysis.judge_reveal(corpus, c1, c0, root, tmp_path / "reveal-2")
    assert first == second  # deterministic, byte for byte
    for name in first["files"]:
        assert (tmp_path / "reveal-1" / name).read_bytes() == (
            tmp_path / "reveal-2" / name
        ).read_bytes()
    with pytest.raises(analysis.AnalysisError, match="REVEAL_OUTPUT_EXISTS"):
        analysis.judge_reveal(corpus, c1, c0, root, tmp_path / "reveal-1")
    compiled = json.loads((tmp_path / "reveal-1" / "compiled.json").read_text(encoding="utf-8"))
    assert compiled["classification"] == "EXPLORATORY_AUTOMATED_JUDGE"
    assert len(compiled["a05"]) == 23
    # Judgments are carried verbatim: same content and the same canonical hash.
    sealed_items = {}
    for path in (root / "outputs").iterdir():
        for item in json.loads(path.read_text(encoding="utf-8"))["items"]:
            sealed_items[item["code"]] = item
    for entry in compiled["a05"] + compiled["a06"] + compiled["a08"]:
        assert entry["judge"] == sealed_items[entry["code"]]
        assert entry["judgment_sha256"] == fingerprint(sealed_items[entry["code"]])
    assert len(compiled["provenance"]["judgments"]) == len(sealed_items)
    # Pairing by the private manifest only: code -> rank -> the same candidate in C0 and C1.
    for entry in compiled["a05"]:
        link = manifest["items"][entry["code"]]
        assert entry["candidate_id"] == link["candidate_id"]
        assert c0["results"]["rows"][link["rank"] - 1]["candidate_id"] == link["candidate_id"]
        assert c1["checkpoints"][link["rank"] - 1]["result"]["candidate_id"] == link["candidate_id"]
    uncertain = [e for e in compiled["a05"] if e["judge"]["label"] == "UNCERTAIN"]
    assert len(uncertain) == 1 and uncertain[0]["agreement"] == "JUDGE_UNCERTAIN"
    abstained = sum(
        analysis.a05_outcome(r["stages"]["A05"])[0] == "abstained" for r in c0["results"]["rows"]
    )
    assert compiled["summary"]["a05"]["c0_abstentions"] == abstained
    assert {h["category"] for h in compiled["backlog"]} <= set(analysis.BACKLOG_CATEGORIES)
    assert all(h["status"] == "HYPOTHESIS_NOT_VERIFIED" for h in compiled["backlog"])
    assert {p.name: p.read_bytes() for p in (root / "outputs").iterdir()} == outputs_before
    sealed_output = root / "outputs" / f"{manifest['batches'][2]['batch_id']}.json"
    original = sealed_output.read_text(encoding="utf-8")
    sealed_output.write_text(original.replace('"confidence": "medium"', '"confidence": "high"', 1))
    with pytest.raises(analysis.AnalysisError, match="SEALED_JUDGMENTS_CHANGED"):
        analysis.judge_reveal(corpus, c1, c0, root, tmp_path / "reveal-tampered")
    sealed_output.write_text(original)
    seal = root / "seal.json"
    seal_text = seal.read_text(encoding="utf-8")
    seal.chmod(0o600)
    seal.write_text(seal_text.replace('"VALID"', '"INVALID"', 1))
    with pytest.raises(analysis.AnalysisError, match="SEALED_JUDGMENTS_CHANGED"):
        analysis.judge_reveal(corpus, c1, c0, root, tmp_path / "reveal-bad-seal")
    assert not (tmp_path / "reveal-tampered").exists()
    assert not (tmp_path / "reveal-bad-seal").exists()


# --- F4 ----------------------------------------------------------------------------


def _f4_fixture(authored_corpus, kinds: dict[int, str]) -> SimpleNamespace:
    """Sealed synthetic batch with six failures (position 0 = rank-2 A05, 1-2 = A06,
    3-5 = A08), an F authorization and a registry filled through `Registry`, as F3
    leaves it. `kinds` sets per position: VALID (default), INVALID, CLAIMED, UNCERTAIN
    or NOT_CLAIMED."""
    frozen, now, root = authored_corpus
    batch, ledger, failures = _seal_c1_batch(frozen, now, root)
    c1 = reopen_gcp_live_resumable(batch, ledger, frozen)
    local, rights = _authorization(frozen, now), _gcp_rights(frozen)
    gcp = _gcp_authorization(frozen, local, rights, now)
    exact = FixedPreflight()
    exact.specification = {"test_only": True}  # type: ignore[attr-defined]
    keys = [f_authorization.item_key(rank, stage) for rank, stage in failures]
    authorization = f_authorization.build(
        frozen,
        c1,
        gcp,
        exact,  # type: ignore[arg-type]
        groups=[keys[:3], keys[3:]],
        registry=root / "f-registry",
        approved_by="TEST_ONLY",
        reference="S51-C1V2-F-TEST-ONLY",
        provenance="TEST_ONLY",
        expires_at=now + timedelta(minutes=50),
    )
    decisions = root / "f-decisions"
    decisions.mkdir()
    storage.save(decisions / "diagnostic.json", authorization)
    storage.save(decisions / "gcp.json", gcp)
    registry = FRegistry(authorization)
    items = {item["key"]: item for item in authorization["items"]}
    for number, group in enumerate(authorization["groups"]):
        session = f"TEST-ONLY-SESSION-{number}"
        for key in group:
            item, kind = items[key], kinds.get(keys.index(key), "VALID")
            if kind == "NOT_CLAIMED":
                continue
            stage_request, document, _, upstream = f_authorization.rebuild(
                frozen, c1, item["rank"], item["stage"]
            )
            registry.claim(
                key,
                session_id=session,
                request_sha256=item["request_sha256"],
                prompt_tokens=10,
                output_reserve_tokens=10,
            )
            if kind == "CLAIMED":
                continue
            registry.transport_started(key, session)
            if kind == "UNCERTAIN":
                continue
            agent = analysis.AGENTS[item["stage"]]
            injected = "INVALID" if kind == "INVALID" else None
            generation = InjectedExecutor(agent, injected).invoke(stage_request, document)
            digest = registry.retain(key, generation)
            try:
                analysis.c1v2_parse(
                    agent, generation.final, document, {"chunks": []}, upstream, now
                )
                status, reason = "SUCCEEDED", None
            except ContractError as error:
                status, reason = "INVALID_RESPONSE", str(error)
            registry.finish(
                key,
                session_id=session,
                status=status,
                reason=reason,
                usage=generation.usage,
                response_sha256=digest,
                started=now,
            )
        receipt = root / f"receipt-{number}.json"
        storage.save(receipt, {"status": "COMPLETE", "shutdown": "TERMINATED"})
        registry.close_session(
            session,
            {
                "status": "DIAGNOSTIC_SESSION_COMPLETED",
                "shutdown": "TERMINATED",
                "calls": 3,
                "group": group,
                "supervisor_receipt": str(receipt),
                "scheduling_cleanup": {"status": "CLEARED", "code": None},
            },
        )
    return SimpleNamespace(
        frozen=frozen,
        c1=c1,
        batch=batch,
        root=root,
        keys=keys,
        authorization=authorization,
        paths=(decisions / "diagnostic.json", decisions / "gcp.json"),
    )


def _run_f4(f: SimpleNamespace, output: Path) -> dict:
    inputs = analysis.f4_integrity(f.frozen, f.c1, *f.paths, None, None)
    return analysis.f4_diagnose(f.frozen, f.c1, f.batch, inputs, output)


def test_f4_reproduced_divergent_first_observation_and_write_once(authored_corpus):
    f = _f4_fixture(authored_corpus, {1: "INVALID"})
    result = _run_f4(f, f.root / "f4-out")
    compiled = json.loads((f.root / "f4-out" / "compiled.json").read_text())
    by_key = {r["key"]: r for r in compiled["items"]}
    first, reproduced, divergent = f.keys[0], f.keys[1], f.keys[2]
    assert by_key[first]["classification"] == "PRIMEIRA_OBSERVAÇÃO"
    # Same status AND the same specific reason as sealed: reproduction of the reason.
    assert by_key[reproduced]["classification"] == "REPRODUZIDO"
    assert by_key[reproduced]["reason_reproduced"] and by_key[reproduced]["status_reproduced"]
    # An accepted answer where C1-v2 had a rejection diverges in status and reason.
    assert by_key[divergent]["classification"] == "DIVERGENTE"
    assert not by_key[divergent]["status_reproduced"]
    assert by_key[reproduced]["diagnostic"]["raw_response"]["sha256"]
    assert result["summary"]["items"] == 6
    assert compiled["interpretation"] == "DIAGNOSTIC_ONLY_EXCLUDED_FROM_C1V2_DENOMINATORS"
    assert all(
        (f.root / "f4-out" / name).stat().st_mode & 0o777 == 0o600 for name in result["files"]
    )
    # Determinism: an independent second output is byte-identical.
    assert _run_f4(f, f.root / "f4-out-2")["files"] == result["files"]
    with pytest.raises(analysis.AnalysisError, match="F4_OUTPUT_EXISTS"):
        _run_f4(f, f.root / "f4-out")


def test_f4_interrupted_states_and_tampered_evidence(authored_corpus):
    f = _f4_fixture(authored_corpus, {3: "CLAIMED", 4: "UNCERTAIN", 5: "NOT_CLAIMED"})
    _run_f4(f, f.root / "f4-out")
    compiled = json.loads((f.root / "f4-out" / "compiled.json").read_text())
    by_key = {r["key"]: r for r in compiled["items"]}
    assert [by_key[k]["diagnostic_state"] for k in f.keys[3:]] == [
        "CLAIMED",
        "UNCERTAIN",
        "NOT_CLAIMED",
    ]
    assert {by_key[k]["classification"] for k in f.keys[3:]} == {"SEM_OBSERVAÇÃO_DIAGNÓSTICA"}
    # Retained evidence is immutable: one changed byte refuses the whole diagnosis.
    response = Path(f.authorization["registry_directory"]) / "items" / f.keys[0] / "response.json"
    response.chmod(0o600)
    response.write_text(response.read_text().replace('"LIVE"', '"LIVF"', 1))
    with pytest.raises(analysis.AnalysisError, match="F4_EVIDENCE_REJECTED"):
        analysis.f4_integrity(f.frozen, f.c1, *f.paths, None, None)
    # A GCP authorization that is not the one the diagnosis was bound to is refused.
    with pytest.raises(analysis.AnalysisError, match="F4_EVIDENCE_REJECTED"):
        analysis.f4_integrity(f.frozen, f.c1, f.paths[0], f.paths[0], None, None)


def test_element_analysis_finds_usable_parts_and_unit_kinds(authored_corpus):
    frozen, _, _ = authored_corpus
    rows = analysis._selected(frozen)
    document = next(
        d
        for d in (PreparedDocument.from_mapping(r["prepared"]) for r in rows)
        if len(d.prepared_text or "") > 40
        and analysis.sentences(d.prepared_text or "", "prepared_text")
    )
    text = document.prepared_text or ""
    repeated = next(c for c in text if c.isalpha() and text.count(c) >= 2)
    unique = next(
        text[i : i + 24]
        for i in range(len(text) - 24)
        if len(analysis.occurrences(text, text[i : i + 24])) == 1
    )
    envelope = {
        "prepared_id": document.prepared_id,
        "snapshot_sha256": "x",
        "mentions": [
            {"category": "location", "field": "prepared_text", "quote": unique},
            {"category": "location", "field": "prepared_text", "quote": repeated},
        ],
        "events": [],
    }
    final = json.dumps({"result": envelope, "context_references": []})
    a06 = analysis.a06_structure(document, final)
    assert a06["mentions_individually_valid"] == 1 and a06["mentions_total"] == 2
    assert a06["first_violation"] == "mention[1]:LITERAL:EVIDENCE_AMBIGUOUS"
    units = analysis.sentences(text, "prepared_text")
    first_unit = units[0].span
    part = text[first_unit.start : first_unit.end - 1]
    summary = {
        "prepared_id": "x",
        "snapshot_sha256": "x",
        "status": "SUMMARIZED",
        "evidence": [{"field": "prepared_text", "quote": part}],
    }
    a08 = analysis.a08_structure(
        document, json.dumps({"result": summary, "context_references": []})
    )
    assert a08["evidence"][0]["unit"] in {"PART_OF_ONE_UNIT", "CROSSES_UNIT_BOUNDARY"}
    assert analysis.a08_structure(document, "not json")["decoded"] is False
    duplicated = '{"result": {"mentions": [], "mentions": []}, "context_references": []}'
    problem = analysis.a06_structure(document, duplicated)["envelope_problems"][0]
    assert problem == "JSON:INVALID_JSON:DUPLICATE_KEYS=['mentions']"
    hyphenated = next(
        (
            d
            for d in (PreparedDocument.from_mapping(r["prepared"]) for r in rows)
            if "-" in (d.prepared_text or "")
        ),
        None,
    )
    if hyphenated is not None:
        source = hyphenated.prepared_text or ""
        at = source.index("-")
        quote = source[max(0, at - 8) : at + 8].replace("-", "\u2011")
        check = analysis.evidence_check(hyphenated, "prepared_text", quote)
        assert check["locate"] == "EVIDENCE_NOT_FOUND" and check["typographic_variant_found"]
