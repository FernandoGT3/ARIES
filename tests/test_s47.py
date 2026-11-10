"""S47 is entirely offline; rights refer only to newly authored engineering text."""

import json
import os
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from dataclasses import asdict, replace
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import patch

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "extensions"))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "experimental"))

from s39_p.storage import save, unseal
from s47.normalization import normalize, resolve, validate
from s47.priority import route
from s47.workflow import admission, audit, reopen, run

from aries.annotation.rights import RightsRecord
from aries.classification import RuleBaselineClassifier
from aries.contracts import ContractError, RawDocument
from aries.extraction.rules import RuleExtractor
from aries.preprocessing import Preprocessor
from aries.preprocessing.contracts import fingerprint, raw_fingerprint


@pytest.fixture
def admitted(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    (tmp_path / "data").mkdir()
    now = datetime.now(timezone.utc)
    raw = RawDocument(
        document_id="s47-authored",
        document_version="1",
        source_id="s47-author",
        source_name="Authored engineering fixture",
        original_url="https://example.invalid/s47",
        collected_at=now,
        original_text="Antimicrobial resistance surveillance detected E. coli with blaKPC in Brazil. No outbreak was confirmed.",
        language="en",
    )
    rights = RightsRecord(
        artifact_sha256=raw_fingerprint(raw),
        may_display_internal=True,
        may_store_internal=True,
        may_redistribute=False,
        license_id=None,
        terms_reference="S47 authored test",
        rights_evidence="Created for this offline test",
        rights_checked_at=now,
        rights_notes="Engineering only",
    )
    value = admission(
        raw,
        rights,
        authorization="S47 authored offline demonstration",
        valid_until=now + timedelta(days=1),
    )
    return raw, value, tmp_path / "data" / "run"


def test_full_graph_and_read_only(admitted):
    raw, value, output = admitted
    result = run(value, output)
    assert result["state"]["trace"] == [
        "preparation",
        "retrieval",
        "classification",
        "extraction",
        "normalization",
        "summarization",
        "prioritization",
        "technical_validation",
    ]
    assert result["priority"]["state"] == "S34_COMPATIBLE"
    assert result["retrieval_consumed"] is False
    before = {p.name: p.read_bytes() for p in output.iterdir()}
    targets = [
        "s47.workflow.execute",
        "s47.workflow.normalize",
        "aries.preprocessing.Preprocessor.prepare",
        "aries.classification.RuleBaselineClassifier.classify",
        "aries.extraction.rules.RuleExtractor.extract",
        "aries.summarization.baseline.ExtractiveBaseline.summarize",
        "aries.prioritization.baseline.ConservativePrioritizer.assess",
        "s42_m.retrieval.Retriever.retrieve",
    ]
    from contextlib import ExitStack

    with ExitStack() as stack:
        for target in targets:
            stack.enter_context(patch(target, side_effect=AssertionError("reprocessing forbidden")))
        assert reopen(output) == result
        assert run(value, output) == result
    assert before == {p.name: p.read_bytes() for p in output.iterdir()}


def test_minimum_without_normalization(admitted):
    _, value, output = admitted
    result = run(value, output, normalization=False)
    assert "normalization" not in result["state"]


@pytest.mark.parametrize("change", ["rights", "text", "expired", "purpose"])
def test_admission_rejected(admitted, change):
    _, value, output = admitted
    if change == "rights":
        value["rights"]["may_store_internal"] = False
    if change == "text":
        value["raw"]["original_text"] += "changed"
    if change == "expired":
        value["valid_until"] = "2020-01-01T00:00:00+00:00"
    if change == "purpose":
        value["purpose"] = "LIVE"
    with pytest.raises(ContractError):
        run(value, output)
    assert not output.exists()


def test_incomplete_and_tampered(admitted):
    _, value, output = admitted
    output.mkdir()
    with pytest.raises(ContractError):
        run(value, output)
    output.rmdir()
    run(value, output)
    path = output / "result.json"
    payload = json.loads(path.read_text())
    payload["value"]["retrieval_consumed"] = True
    path.write_text(json.dumps(payload))
    with pytest.raises(ContractError):
        reopen(output)


def test_concurrent_exclusive(admitted):
    _, value, output = admitted

    def attempt():
        try:
            return run(value, output)
        except (ContractError, FileExistsError):
            return None

    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(lambda _: attempt(), range(2)))
    assert any(r is not None for r in results)
    assert reopen(output)


@pytest.mark.parametrize("cut", [0, 1, 40, -2])
def test_concurrent_reader_during_receipt_write_fails_closed(admitted, cut):
    """Regression: a second run() must not leak a parser error from a partial receipt.

    The owning run is interleaved deterministically: receipt.json is created and only a
    prefix is written when the concurrent call observes the directory.
    """
    _, value, output = admitted
    observed: list[BaseException] = []

    def interleaved(path, payload):
        if path.name != "receipt.json":
            return save(path, payload)
        content = json.dumps(
            {"value": payload, "sha256": fingerprint(payload)}, ensure_ascii=True, indent=2
        ).encode("utf-8")
        content += b"\n"
        prefix = content[:cut] if cut >= 0 else content[: len(content) + cut]
        descriptor = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(descriptor, "wb") as handle:
            handle.write(prefix)
            handle.flush()
            try:
                run(value, output)
            except BaseException as error:  # noqa: BLE001 - the type is the assertion
                observed.append(error)
            handle.write(content[len(prefix) :])

    with patch("s47.workflow.save", side_effect=interleaved):
        result = run(value, output)
    assert len(observed) == 1
    assert type(observed[0]) is ContractError
    assert reopen(output) == result


def test_concurrent_directory_creation_fails_closed(admitted):
    _, value, output = admitted

    def lost_race(path, protected=()):
        output.mkdir(mode=0o700)
        return Path(os.fspath(path)).mkdir(mode=0o700, exist_ok=False)

    with patch("s47.workflow.create", side_effect=lost_race):
        with pytest.raises(ContractError):
            run(value, output)


@pytest.mark.parametrize(
    "text,category,status",
    [
        ("E. coli", "microorganism", "NORMALIZED"),
        ("ESCHERICHIA COLI", "microorganism", "NORMALIZED"),
        ("SA", "microorganism", "AMBIGUOUS"),
        ("unknown", "microorganism", "UNKNOWN"),
        ("Brazil", "location", "INCOMPATIBLE"),
        ("blaKPC2", "resistance", "UNKNOWN"),
        ("blaNDM", "resistance", "NORMALIZED"),
        ("é", "resistance", "UNKNOWN"),
        ("e\u0301", "resistance", "UNKNOWN"),
    ],
)
def test_lexical_decisions(text, category, status):
    assert resolve(text, category)[0] == status


def test_normalization_lineage(admitted):
    raw, _, _ = admitted
    doc = Preprocessor().prepare(raw)
    c = RuleBaselineClassifier().classify(doc)
    e = RuleExtractor().extract(doc, c)
    n = normalize(doc, c, e)
    validate(n, e)
    assert n["events"] == [asdict(x) for x in e.events]
    n["schema"] = "other"
    with pytest.raises(ContractError):
        validate(n, e)


def test_experimental_never_scores(admitted):
    raw, _, _ = admitted
    doc = Preprocessor().prepare(raw)
    c = RuleBaselineClassifier().classify(doc)
    # Valid empty experimental extraction, not a relabeled baseline result.
    e = replace(RuleExtractor().extract(doc, c), method="experimental", mentions=(), events=())
    with patch("s47.priority.ConservativePrioritizer.assess", side_effect=AssertionError):
        result = route(doc, c, e, None)
    assert result["state"] == "NEEDS_HUMAN_REVIEW"
    assert result["score"] is None and result["alert_authorized"] is False


def test_failure_and_stopped_paths(admitted):
    _, value, output = admitted
    with patch(
        "aries.extraction.rules.RuleExtractor.extract", side_effect=ContractError("failure")
    ):
        result = run(value, output)
    assert result["state"]["failed"]
    assert result["state"]["row"]["analysis"]["stages"]["summarization"]["status"] == "SKIPPED"


def test_resealed_provenance_rejected(admitted):
    _, value, output = admitted
    run(value, output)
    result = unseal(output / "result.json")
    result["state"]["row"]["classification_execution"]["provenance"] = "SIMULATED"
    (output / "result.json").unlink()
    save(output / "result.json", result)
    from s39_p.storage import hashes

    (output / "receipt.json").unlink()
    save(
        output / "receipt.json",
        {
            "schema": "s47-offline-v1",
            "complete": True,
            "files": hashes(output, ("plan.json", "result.json")),
        },
    )
    with pytest.raises(ContractError, match="PROVENANCE"):
        reopen(output)


def test_second_process_query_does_not_execute(admitted):
    _, value, output = admitted
    run(value, output)
    before = {p.name: p.read_bytes() for p in output.iterdir()}
    root = Path(__file__).resolve().parents[1]
    script = """
from unittest.mock import patch
from contextlib import ExitStack
from pathlib import Path
import sys
from s47.workflow import reopen
targets = ["s47.workflow.execute", "s47.workflow.normalize",
"aries.preprocessing.Preprocessor.prepare", "aries.classification.RuleBaselineClassifier.classify",
"aries.extraction.rules.RuleExtractor.extract", "aries.summarization.baseline.ExtractiveBaseline.summarize",
"aries.prioritization.baseline.ConservativePrioritizer.assess", "s42_m.retrieval.Retriever.retrieve"]
with ExitStack() as stack:
    for target in targets:
        stack.enter_context(patch(target, side_effect=AssertionError("NO_REPROCESSING")))
    assert reopen(Path(sys.argv[1]))["processing_status"] == "COMPLETE"
"""
    environment = {
        **os.environ,
        "PYTHONPATH": os.pathsep.join(str(root / p) for p in ("src", "extensions", "experimental")),
    }
    subprocess.run(
        [sys.executable, "-c", script, str(output)], check=True, env=environment, timeout=30
    )
    assert before == {p.name: p.read_bytes() for p in output.iterdir()}


@pytest.mark.parametrize(
    "target",
    [
        "aries.preprocessing.Preprocessor.prepare",
        "aries.classification.RuleBaselineClassifier.classify",
        "aries.summarization.baseline.ExtractiveBaseline.summarize",
        "aries.prioritization.baseline.ConservativePrioritizer.assess",
    ],
)
def test_stage_failures_remain_failures(admitted, target):
    _, value, output = admitted
    with patch(target, side_effect=ContractError("expected")):
        result = run(value, output)
    assert result["processing_status"] == "FAILED"
    assert reopen(output) == result
    assert result["priority"]["score"] is None


def test_a07_failure_is_partial_without_erasing_extraction(admitted):
    _, value, output = admitted
    with patch("s47.workflow.normalize", side_effect=ContractError("vocabulary unavailable")):
        result = run(value, output)
    assert result["processing_status"] == "PARTIAL"
    assert result["state"]["row"]["analysis"]["stages"]["extraction"]["status"] == "SUCCEEDED"
    assert result["priority"]["state"] == "S34_COMPATIBLE"


@pytest.mark.parametrize(
    "language,text,state",
    [
        ("en", "A sports competition took place.", "NOT_RELEVANT"),
        (None, "Antimicrobial resistance", "ABSTAINED"),
    ],
)
def test_stopped_classifications(admitted, language, text, state):
    raw, value, output = admitted
    changed = replace(raw, language=language, original_text=text)
    rights = replace(
        RightsRecord.from_mapping(value["rights"]), artifact_sha256=raw_fingerprint(changed)
    )
    value = admission(
        changed,
        rights,
        authorization=value["authorization"],
        valid_until=datetime.fromisoformat(value["valid_until"]),
    )
    result = run(value, output)
    assert result["priority"]["state"] == state
    assert result["priority"]["score"] is None


def test_contract_and_identity_tampering(admitted):
    raw, _, _ = admitted
    doc = Preprocessor().prepare(raw)
    c = RuleBaselineClassifier().classify(doc)
    extraction = RuleExtractor().extract(doc, c)
    # Relabeling nonempty outputs without regenerating their method-bound IDs fails.
    with pytest.raises(ContractError):
        route(doc, c, replace(extraction, method="experimental"), None)
    broken = replace(extraction, classification_sha256="0" * 64)
    with pytest.raises(ContractError):
        route(doc, c, broken, None)


def test_plan_conflict_and_no_live(admitted):
    _, value, output = admitted
    run(value, output)
    with pytest.raises(ContractError, match="CONFLICT"):
        run(value, output, normalization=False)
    from s44_m.graph import execute
    from s47.workflow import reference, validate_admission

    with pytest.raises(ContractError, match="OFFLINE"):
        execute(
            validate_admission(value), reference(value), RuleBaselineClassifier(), provenance="LIVE"
        )


def test_unicode_spans_and_real_qualifiers_preserved(admitted):
    raw, _, _ = admitted
    doc = Preprocessor().prepare(
        replace(
            raw,
            original_text="Água 🧪. Antimicrobial resistance was not detected in Escherichia coli. Possible outbreak of Escherichia coli was reported.",
        )
    )
    c = RuleBaselineClassifier().classify(doc)
    e = RuleExtractor().extract(doc, c)
    assert len(e.events) == 2
    assert any(x.negation == "explicit" for x in e.events)
    assert any(x.uncertainty == "explicit" for x in e.events)
    n = normalize(doc, c, e)
    validate(n, e)
    for item, mention in zip(n["mentions"], e.mentions, strict=True):
        assert item["original"] == asdict(mention)
        field = getattr(doc, mention.evidence.field)
        assert field[mention.evidence.start : mention.evidence.end] == mention.text
    assert n["events"] == [asdict(x) for x in e.events]
    with patch("s47.normalization.TERMS", ()):
        with pytest.raises(ContractError, match="LINEAGE"):
            validate(n, e)


def test_experimental_evidence_preserved_without_score(admitted):
    raw, _, _ = admitted
    doc = Preprocessor().prepare(
        replace(
            raw, original_text="Antimicrobial resistance was possibly detected in Escherichia coli."
        )
    )
    c = RuleBaselineClassifier().classify(doc)
    original = RuleExtractor().extract(doc, c)
    method = "authored-experimental-contract-fixture"
    mentions = tuple(
        replace(
            m,
            mention_id=fingerprint(
                [
                    original.prepared.snapshot_sha256,
                    method,
                    original.version,
                    m.category,
                    asdict(m.evidence),
                    m.rule_id,
                ]
            ),
        )
        for m in original.mentions
    )
    ids = {
        old.mention_id: new.mention_id for old, new in zip(original.mentions, mentions, strict=True)
    }
    events = tuple(
        replace(
            e,
            event_id=fingerprint(
                [
                    original.prepared.snapshot_sha256,
                    method,
                    original.version,
                    e.rule_id,
                    asdict(e.evidence),
                ]
            ),
            mention_ids=tuple(ids[x] for x in e.mention_ids),
        )
        for e in original.events
    )
    experimental = replace(original, method=method, mentions=mentions, events=events)
    experimental.validate(doc, c)
    with patch("s47.priority.ConservativePrioritizer.assess", side_effect=AssertionError):
        result = route(doc, c, experimental, None)
    assert result["score"] is None
    assert result["extraction"] == experimental.to_mapping()
    assert result["extraction"]["events"][0]["uncertainty"] == "explicit"


def test_normalization_requires_opt_in(admitted):
    from s44_m.graph import validate as historical_validate
    from s47.workflow import reference

    raw, value, output = admitted
    result = run(value, output)
    with pytest.raises(ContractError, match="NORMALIZATION_NOT_ENABLED"):
        historical_validate(result["state"], raw, reference(value))


def test_exact_baseline_type_required(admitted):
    from s44_m.graph import execute
    from s47.workflow import reference

    raw, value, _ = admitted

    class Impostor(RuleBaselineClassifier):
        pass

    with pytest.raises(ContractError, match="EXACT_BASELINE"):
        execute(raw, reference(value), Impostor(), provenance="RULE_BASELINE")


def test_expired_or_revoked_content_is_blocked_but_sanitized_audit_survives(admitted):
    _, value, output = admitted
    run(value, output)

    class FutureDateTime(datetime):
        @classmethod
        def now(cls, tz=None):
            return datetime.fromisoformat(value["valid_until"]) + timedelta(seconds=1)

    with patch("s47.workflow.datetime", FutureDateTime):
        with pytest.raises(ContractError, match="ADMISSION_NOT_AUTHORIZED"):
            reopen(output)
        record = audit(output)
    assert record["access_status"] == "EXPIRED"
    assert record["content_available"] is False
    assert record["contract_revalidation"] == "VERIFIED"
    assert not ({"raw", "state", "result", "prepared", "original_text"} & set(record))

    with pytest.raises(ContractError, match="ADMISSION_NOT_AUTHORIZED"):
        reopen(output, revoked=True)
    revoked = audit(output, revoked=True)
    assert revoked["access_status"] == "REVOKED"
    assert revoked["content_available"] is False


def test_historical_audit_does_not_claim_current_contract_for_old_software(admitted):
    _, value, output = admitted
    run(value, output)
    plan = unseal(output / "plan.json")
    plan["software"]["files"]["historical-version.py"] = "f" * 64
    (output / "plan.json").unlink()
    save(output / "plan.json", plan)
    result = unseal(output / "result.json")
    result["plan_sha256"] = fingerprint(plan)
    result["state"]["execution_id"] = fingerprint(plan)
    (output / "result.json").unlink()
    save(output / "result.json", result)
    from s39_p.storage import hashes

    (output / "receipt.json").unlink()
    save(
        output / "receipt.json",
        {
            "schema": "s47-offline-v1",
            "complete": True,
            "files": hashes(output, ("plan.json", "result.json")),
        },
    )
    with pytest.raises(ContractError, match="IDENTITY"):
        reopen(output)
    record = audit(output)
    assert record["software_current"] is False
    assert record["contract_revalidation"] == "ORIGINAL_SOFTWARE_REQUIRED"
