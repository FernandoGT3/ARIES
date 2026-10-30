"""Authored fixtures; real WordPiece and optional pinned local ONNX, never LIVE."""

import json
import os
import sys
from concurrent.futures import ThreadPoolExecutor
from copy import deepcopy
from dataclasses import replace
from pathlib import Path
from unittest.mock import patch

import pytest
from tokenizers import Tokenizer, models, normalizers, pre_tokenizers, processors

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "extensions"))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "experimental"))

import test_functional_batch as batch_tests
from multi_query.retrieval import MultiQuery, aggregate
from multi_query.segmentation import Policy, Segmenter
from multi_query.workflow import plan, reopen, run
from s39_p.storage import hashes, save, seal, unseal
from s48.demo import authored
from s48.embedding import Encoder
from s48.governance import verify_snapshot
from s48.graph import config
from s48.retrieval import SemanticRetriever, build_index, query_text
from test_functional_batch import entry

from aries.contracts import ContractError
from aries.extraction.workflow import file_hash
from aries.preprocessing.contracts import fingerprint

REAL_ENCODE = Encoder.encode


@pytest.fixture
def batch(tmp_path, monkeypatch):
    return batch_tests.batch.__wrapped__(tmp_path, monkeypatch)


ROOT = Path(__file__).resolve().parents[1]
MODEL = ROOT / "data/s48-model-minilm-1110a243"


@pytest.fixture
def tokenizer(tmp_path, monkeypatch):
    # Tiny authored vocabulary, real WordPiece/BERT machinery. Not model evidence.
    vocabulary = [
        "[PAD]",
        "[UNK]",
        "[CLS]",
        "[SEP]",
        "resistance",
        "not",
        "may",
        "possible",
        ".",
        "a",
    ]
    tokenizer = Tokenizer(
        models.WordPiece({word: i for i, word in enumerate(vocabulary)}, unk_token="[UNK]")
    )
    tokenizer.normalizer = normalizers.BertNormalizer(lowercase=True)
    tokenizer.pre_tokenizer = pre_tokenizers.BertPreTokenizer()
    tokenizer.post_processor = processors.TemplateProcessing(
        single="[CLS] $A [SEP]", special_tokens=[("[CLS]", 2), ("[SEP]", 3)]
    )
    path = tmp_path / "tokenizer.json"
    tokenizer.save(str(path))
    monkeypatch.setattr("multi_query.segmentation.ARTIFACTS", {"tokenizer.json": file_hash(path)})
    return path


def prepare(batch, text, settings=None):
    manifest, index, encoder, output = batch
    old = manifest["documents"][0]
    manifest["documents"][0] = entry(authored(text, "long-query"), old["category"])
    if settings is not None:
        manifest["documents"][0]["settings"] = settings
    return manifest, index, encoder, output


@pytest.mark.parametrize("count", [256, 257, 422, 1500, 3000])
@pytest.mark.parametrize("overlap", [0, 35])
def test_boundaries_coverage_versions_and_negation(tokenizer, count, overlap):
    words = ["resistance"] * (count - 2)
    words[0], words[209], words[-1] = "not", "may", "not"
    doc = verify_snapshot(authored(" ".join(words), "long"))
    segmenter = Segmenter(tokenizer)
    policy = Policy(overlap_tokens=overlap)
    assert len(segmenter.tokenizer.encode(query_text(doc)).ids) == count
    segments = segmenter.split(doc, policy)
    assert len(segments) == 1 if count == 256 else len(segments) > 1
    covered = set()
    for i, s in enumerate(segments):
        assert s["order"] == i
        assert s["text"] == doc.prepared_text[s["start"] : s["end"]]
        assert s["tokens_with_specials"] <= 256
        assert s["raw_sha256"] == doc.input_sha256
        assert s["document_version"] == doc.source_document_version
        assert s["segment_id"] == fingerprint({k: v for k, v in s.items() if k != "segment_id"})
        covered.update(range(s["start"], s["end"]))
        if i:
            assert s["start"] <= segments[i - 1]["end"]
    assert covered == set(range(len(doc.prepared_text)))
    assert segments == segmenter.split(doc, policy)


def test_unicode_title_sentence_fallback_and_whitespace(tokenizer):
    doc = verify_snapshot(
        authored("Não há resistência. " + "possible " * 400 + " 🦠\u0301 not.", "unicode")
    )
    doc = replace(doc, normalized_title="Título Ω 🦠")
    segments = Segmenter(tokenizer).split(doc, Policy())
    text = query_text(doc)
    covered = set()
    for s in segments:
        assert s["text"] == text[s["start"] : s["end"]]
        covered.update(range(s["start"], s["end"]))
        for span in s["field_spans"]:
            field = getattr(doc, span["field"])
            assert field[span["start"] : span["end"]] in s["text"]
    assert covered == set(range(len(text)))
    assert {f["field"] for s in segments for f in s["field_spans"]} == {
        "normalized_title",
        "prepared_text",
    }


@pytest.mark.parametrize(
    "policy", [Policy(max_segments=1), Policy(max_characters=20), Policy(max_total_tokens=255)]
)
def test_resource_fail_closed_recorded(batch, tokenizer, policy):
    m, idx, enc, out = prepare(batch, "resistance " * 500)
    result = run(plan(m, idx, 0, policy), enc, tokenizer, out)
    assert result["processing_status"] == "FAILED"
    assert result["retrieval_failure"]["partial_results_used"] is False
    assert result["retrieval_failure"]["code"].startswith("QUERY_")
    assert result["retrieval_failure"]["phase"] == "SEGMENTATION"
    assert result["retrieval_failure"]["failed_segment_order"] is None
    assert all(s["status"] == "SKIPPED" for s in result["state"]["row"]["experimental"].values())


def test_graph_primary_unchanged_context_used_and_reopen(batch, tokenizer):
    text = "Antibiotic resistance was not detected in Escherichia coli in Brazil. " + "a " * 420
    m, idx, enc, out = prepare(batch, text)
    target = plan(m, idx, 0)
    result = run(target, enc, tokenizer, out)
    assert result["processing_status"] == "COMPLETE"
    state = result["state"]
    assert fingerprint(state["row"]["prepared"]) == fingerprint(
        m["documents"][0]["snapshot"]["prepared"]
    )
    assert state["trace"][-1] == "technical_validation"
    recovered = state["retrieval"]["result"]
    assert len(recovered["retrieved"]["queries"]) > 1
    assert recovered["included"]["version"] == "p0-multi-query-v1"
    for step in state["row"]["experimental"].values():
        attempt = step["attempt"]
        assert step["status"] == "SUCCEEDED"
        envelope = json.loads(attempt["request"]["messages"][1]["content"])
        assert envelope["untrusted_document"]["prepared_text"] == text.strip()
        assert envelope["retrieved_context"] == recovered["included"]
        assert not attempt["access"]["retrieval_consumed"]
        assert attempt["access"]["sent_to_endpoint"] == []
    assert state["row"]["priority"]["score"] is None
    assert not state["row"]["priority"]["alert_authorized"]
    before = hashes(out, ("plan.json", "result.json", "receipt.json"))
    with (
        patch.object(Encoder, "encode", side_effect=AssertionError("NO ENCODER")),
        patch.object(SemanticRetriever, "retrieve", side_effect=AssertionError("NO RETRIEVAL")),
        patch("multi_query.workflow.execute", side_effect=AssertionError("NO GRAPH")),
        patch("faiss.IndexFlatIP", side_effect=AssertionError("NO INDEX")),
    ):
        assert reopen(out, tokenizer) == result
        assert run(target, enc, tokenizer, out) == result
    assert before == hashes(out, tuple(before))


@pytest.mark.parametrize(
    "text,route", [("One Health", "STOP_ABSTAINED"), ("A football match ended.", "STOP_IRRELEVANT")]
)
def test_routing(batch, tokenizer, text, route):
    m, idx, enc, out = batch
    position = 4 if route == "STOP_ABSTAINED" else 5
    result = run(plan(m, idx, position), enc, tokenizer, out)
    assert result["state"]["row"]["route"] == route
    assert result["state"]["row"]["experimental"]["extraction"]["status"] == "SKIPPED"


@pytest.mark.parametrize("agent", ["classification", "extraction", "summarization"])
@pytest.mark.parametrize("failure", ["invalid", "timeout"])
def test_agent_failures(batch, tokenizer, agent, failure):
    m, idx, enc, out = prepare(
        batch,
        "Antibiotic resistance was not detected in Brazil.",
        config(failure=failure, failure_agent=agent),
    )
    result = run(plan(m, idx, 0), enc, tokenizer, out)
    assert result["processing_status"] == "FAILED"
    stages = result["state"]["row"]["experimental"]
    assert stages[agent]["status"] in {"INVALID_RESPONSE", "OPERATIONAL_ERROR"}
    for successor in ["classification", "extraction", "summarization"][
        ["classification", "extraction", "summarization"].index(agent) + 1 :
    ]:
        assert stages[successor]["status"] == "SKIPPED"


def test_partial_retrieval_failure_no_agents(batch, tokenizer):
    m, idx, enc, out = prepare(batch, "resistance " * 500)
    original = SemanticRetriever.retrieve
    calls = []

    def fail_second(self, doc):
        calls.append(doc)
        if len(calls) == 2:
            raise RuntimeError("PRIVATE TEXT MUST NOT LEAK")
        return original(self, doc)

    with patch.object(SemanticRetriever, "retrieve", fail_second):
        result = run(plan(m, idx, 0), enc, tokenizer, out)
    assert len(calls) == 2
    assert result["retrieval_failure"] == {
        "code": "SEGMENT_RETRIEVAL_FAILED",
        "phase": "RETRIEVAL",
        "completed_queries": 1,
        "failed_segment_order": 1,
        "partial_results_used": False,
    }
    assert "PRIVATE TEXT" not in json.dumps(result)


def test_fusion_duplicates_ties_and_order(batch, tokenizer):
    m, idx, enc, out = batch
    sources = [authored(f"Context resistance {n}.", f"context-{n}") for n in range(3)]
    idx = build_index(sources, enc)
    doc = verify_snapshot(authored("resistance " * 500, "query"))
    strategy = MultiQuery.online_local(Segmenter(tokenizer), Policy(overlap_tokens=0), idx, enc)
    result = strategy.retrieve(doc)
    strategy.verify(result, idx, doc)
    assert len(result["hits"]) == 3
    assert len({h["chunk_id"] for h in result["hits"]}) == 3
    queries = result["queries"]
    assert aggregate(queries, strategy.policy) == aggregate(deepcopy(queries), strategy.policy)
    assert [h["fusion_score"] for h in aggregate(queries[:1], strategy.policy)] == [
        h["fusion_score"] for h in aggregate(queries[:1] * 2, strategy.policy)
    ]
    assert all(h["origins"] for h in result["hits"])


@pytest.mark.parametrize(
    "change", ["segment", "offset", "hit", "vector", "policy", "result", "plan", "receipt"]
)
def test_tampering_even_resealed(batch, tokenizer, change):
    m, idx, enc, out = prepare(batch, "Antibiotic resistance was not detected. " + "a " * 300)
    run(plan(m, idx, 0), enc, tokenizer, out)
    result = unseal(out / "result.json")
    r = result["state"]["retrieval"]["result"]["retrieved"]
    if change == "segment":
        r["queries"][0]["segment"]["text"] += "x"
    elif change == "offset":
        r["queries"][0]["segment"]["start"] += 1
    elif change == "hit":
        r["hits"][0]["origins"] = []
    elif change == "vector":
        r["queries"][0]["retrieval"]["query_vector"] = [0] * 384
    elif change == "policy":
        r["policy"]["overlap_tokens"] = 0
    elif change == "result":
        result["real_generation_calls"] = 1
    elif change == "plan":
        value = unseal(out / "plan.json")
        value["position"] = 1
        (out / "plan.json").write_text(json.dumps(seal(value)))
    else:
        (out / "receipt.json").unlink()
    r["sha256"] = fingerprint({k: v for k, v in r.items() if k != "sha256"})
    (out / "result.json").write_text(json.dumps(seal(result)))
    if change != "receipt":
        (out / "receipt.json").write_text(
            json.dumps(
                seal(
                    {
                        "schema": "p0-multi-query-v1",
                        "files": hashes(out, ("plan.json", "result.json")),
                    }
                )
            )
        )
    with pytest.raises(ContractError):
        reopen(out, tokenizer)


@pytest.mark.parametrize("change", ["real", "rights", "related", "reserved", "context", "live"])
def test_admission_and_isolation(batch, change):
    m, idx, enc, out = batch
    if change == "real":
        m["documents"][0]["origin"] = "REAL_DOCUMENT"
    elif change == "rights":
        m["context"][0]["snapshot"]["grant"]["admission"]["rights"]["may_display_internal"] = False
    elif change == "related":
        m["documents"][0]["identity"]["duplicate_group"] = m["context"][0]["identity"][
            "duplicate_group"
        ]
    elif change == "reserved":
        inv = m["reserved"]["S51"]
        inv["members"] = [m["documents"][0]["identity"]]
        inv["sha256"] = fingerprint(inv["members"])
    elif change == "context":
        m["context"][0]["rag_policy"] = "QUERY_ONLY"
    else:
        m["documents"][0]["settings"]["mode"] = "LIVE"
    with pytest.raises(ContractError):
        plan(m, idx, 0)
    assert not out.exists()


def test_empty_context_and_short_legacy_ranking(batch, tokenizer):
    m, idx, enc, out = batch
    doc = verify_snapshot(m["documents"][0]["snapshot"])
    strategy = MultiQuery.online_local(Segmenter(tokenizer), Policy(), idx, enc)
    old = SemanticRetriever(idx, enc).retrieve(doc)
    new = strategy.retrieve(doc)
    assert new["queries"][0]["retrieval"]["query_vector"] == old["query_vector"]
    assert [h["chunk_id"] for h in new["hits"]] == [h["chunk_id"] for h in old["hits"]]
    m["context"] = []
    idx = build_index([], enc)
    m["index_sha256"] = idx["index_sha256"]
    result = run(plan(m, idx, 0), enc, tokenizer, out)
    assert result["processing_status"] == "COMPLETE"
    assert result["state"]["retrieval"]["result"]["included"]["chunks"] == []


def test_concurrent_claim_and_incomplete_bundle(batch, tokenizer):
    m, idx, enc, out = batch
    target = plan(m, idx, 0)

    def attempt():
        try:
            return run(target, enc, tokenizer, out)
        except ContractError:
            return None

    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(lambda _: attempt(), range(2)))
    assert any(r is not None for r in results)
    assert reopen(out, tokenizer)["processing_status"] == "COMPLETE"
    other = out.with_name("incomplete")
    other.mkdir(mode=0o700)
    save(other / "plan.json", target)
    with pytest.raises(ContractError):
        run(target, enc, tokenizer, other)


@pytest.mark.skipif(
    os.environ.get("ARIES_S48_MODEL_DIR") is None, reason="opt-in pinned local encoder"
)
def test_real_pinned_encoder_integrated(batch, monkeypatch):
    # Restore the original encoder method; the integrated proof uses real ONNX.
    monkeypatch.setattr(Encoder, "encode", REAL_ENCODE)
    m, _, _, out = batch
    # storage confinement uses cwd/data; restore the fixture workspace explicitly.
    monkeypatch.chdir(out.parent.parent)
    directory = Path(os.environ["ARIES_S48_MODEL_DIR"])
    with monkeypatch.context() as local:
        local.chdir(ROOT)
        enc = Encoder(directory)
    idx = build_index([e["snapshot"] for e in m["context"]], enc)
    m["index_sha256"] = idx["index_sha256"]
    text = "Antibiotic resistance was not detected in Escherichia coli in Brazil. " + "a " * 420
    m["documents"][0] = entry(
        authored(text, "real-encoder-author-fixture"), m["documents"][0]["category"]
    )
    result = run(plan(m, idx, 0), enc, directory / "tokenizer.json", out)
    assert result["processing_status"] == "COMPLETE"
    assert len(result["state"]["retrieval"]["result"]["retrieved"]["queries"]) > 1
    assert result["real_generation_calls"] == 0
    for count in (256, 257, 422, 1500, 3000):
        doc = verify_snapshot(
            authored(" ".join(["resistance"] * (count - 2)), f"real-tokens-{count}")
        )
        assert len(enc.tokenizer.encode(query_text(doc)).ids) == count
        strategy = MultiQuery.online_local(
            Segmenter(directory / "tokenizer.json"), Policy(), idx, enc
        )
        proof = strategy.retrieve(doc)
        strategy.verify(proof, idx, doc)


@pytest.mark.parametrize(
    "changes",
    [
        {"overlap_tokens": 106},
        {"useful_tokens": 255},
        {"max_segments": 33},
        {"max_hits": 4},
        {"max_total_tokens": True},
        {"rrf_k": 0},
    ],
)
def test_policy_rejects_unbounded_or_ambiguous_values(changes):
    with pytest.raises(ContractError):
        Policy(**changes)


@pytest.mark.parametrize("enabled", [False, True])
def test_empty_primary_and_disabled_context(batch, tokenizer, enabled):
    m, idx, enc, out = prepare(batch, "", config(enabled=enabled, normalization=False))
    result = run(plan(m, idx, 0), enc, tokenizer, out)
    assert result["state"]["row"]["route"] == "STOP_ABSTAINED"
    context = result["state"]["retrieval"]["result"]["included"]
    assert context["chunks"] == []


def test_tampered_tokenizer_rejected_before_claim(batch, tokenizer):
    tokenizer.write_text("{}")
    m, idx, enc, out = batch
    with pytest.raises(ContractError, match="TOKENIZER_ARTIFACT_MISMATCH"):
        run(plan(m, idx, 0), enc, tokenizer, out)
    assert not out.exists()


def test_long_primary_prompt_budget_remains_independent(batch, tokenizer):
    m, idx, enc, out = prepare(batch, "resistance " * 2998)
    result = run(plan(m, idx, 0), enc, tokenizer, out)
    assert result["state"]["retrieval"]["status"] == "SUCCEEDED"
    assert result["state"]["row"]["experimental"]["classification"]["status"] == "OPERATIONAL_ERROR"
    assert result["state"]["row"]["experimental"]["extraction"]["status"] == "SKIPPED"
    assert result["state"]["row"]["prepared"]["prepared_text"] == ("resistance " * 2998).strip()


def test_exact_tie_uses_chunk_id():
    policy = Policy()
    queries = [
        {
            "segment": {"text_sha256": "query", "segment_id": "segment"},
            "retrieval": {
                "hits": [{"chunk_id": key, "rank": 1, "score": 0.5} for key in ("b", "a")]
            },
        }
    ]
    assert [h["chunk_id"] for h in aggregate(queries, policy)] == ["a", "b"]
