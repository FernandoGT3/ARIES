"""P0-A engineering only: authored fixtures, TEST_ONLY decisions, no real admission."""

import sys
from concurrent.futures import ThreadPoolExecutor
from copy import deepcopy
from dataclasses import replace
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import patch

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "extensions"))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "experimental"))

import test_functional_batch as authored_fixtures
from functional_batch.workflow import run as legacy_run
from prospective_batch.admission import OPERATIONS, PURPOSE, Approval, validate_candidate
from prospective_batch.workflow import (
    build_context,
    context_plan,
    execution_plan,
    preparation_plan,
    prepare,
    reopen,
    reopen_preparation,
    run,
)
from s39_p.storage import save, unseal
from s48.embedding import Encoder

from aries.contracts import ContractError, ExecutionStatus
from aries.preprocessing.contracts import fingerprint
from aries.preprocessing.service import PreparationService

batch = authored_fixtures.batch


def candidate(entry):
    return {
        "grant": deepcopy(entry["snapshot"]["grant"]),
        "origin": entry["origin"],
        "category": entry["category"],
        "duplicate_group": entry["identity"]["duplicate_group"],
        "decision": entry["decision"],
        "reason": "P0 authored TEST ONLY",
        "content_scope": "abstract",
        "event_date": None,
        "policy_reference": "shared author fixture policy; not human operational approval",
        "purpose": PURPOSE,
        "permissions": {op: op not in {"TRANSMIT", "ACQUIRE"} for op in OPERATIONS},
        "allowed_fields": entry["allowed_fields"],
        "display_fields": entry["display_fields"],
        "rag_policy": entry["rag_policy"],
        "settings": entry["settings"],
    }


def approval(root, target, action, *, origins=None, changes=None):
    directory = root / "test-only-decisions"
    directory.mkdir(mode=0o700, exist_ok=True)
    now = datetime.now(timezone.utc)
    value = {
        "schema": "p0-local-approval-v1",
        "target_sha256": fingerprint(target),
        "action": action,
        "purpose": PURPOSE,
        "origins": origins or ["NEW_AUTHOR_FIXTURE"],
        "kind": "TEST_ONLY",
        "reviewer": "TEST_ONLY fixture author",
        "decision_reference": "TEST_ONLY local regression; no P0-B approval",
        "approved_at": (now - timedelta(minutes=1)).isoformat(),
        "valid_until": (now + timedelta(hours=1)).isoformat(),
        "revoked": False,
    }
    value.update(changes or {})
    path = directory / f"{action}-{fingerprint(value)}.json"
    if not path.exists():
        save(path, value)
    return Approval(path, fingerprint(value))


@pytest.fixture
def prospective(batch):
    manifest, _, encoder, output = batch
    candidates = [candidate(e) for e in manifest["documents"]]
    contexts = [candidate(e) for e in manifest["context"]]
    root = output.parent
    prep = root / "prepared"
    prep_context = root / "prepared-context"
    index = root / "index"
    prepare(candidates, approval(root, preparation_plan(candidates), "PREPARE"), prep)
    prepare(contexts, approval(root, preparation_plan(contexts), "PREPARE"), prep_context)
    build_context(prep_context, encoder, approval(root, context_plan(prep_context), "INDEX"), index)
    plan = execution_plan("p0-test", prep, index, manifest["reserved"])
    return plan, approval(root, plan, "EXECUTE_SIMULATED"), encoder, root / "execution"


def test_two_phases_graph_and_readonly_idempotency(prospective):
    plan, decision, encoder, output = prospective
    with patch("s49.executor.LiveExecutor.invoke", side_effect=AssertionError("LIVE")):
        result = run(*prospective)
    assert result["counts"] == {"COMPLETE": 6}
    assert result["provenance"] == "SIMULATED" and result["real_generation_calls"] == 0
    assert all(row["origin"] == "NEW_AUTHOR_FIXTURE" for row in result["documents"])
    assert result["documents"][0]["priority"]["state"] == "NEEDS_HUMAN_REVIEW"
    assert result["documents"][0]["priority"]["score"] is None
    assert result["documents"][0]["priority"]["alert_authorized"] is False
    assert result["documents"][4]["route"] == "STOP_ABSTAINED"
    assert result["documents"][5]["route"] == "STOP_IRRELEVANT"
    assert result["documents"][5]["agents"]["extraction"]["status"] == "SKIPPED"
    assert all(r["event_date"] is None for r in result["documents"])
    with (
        patch("prospective_batch.workflow.ingest", side_effect=AssertionError("INGEST")),
        patch.object(PreparationService, "prepare", side_effect=AssertionError("PREPARE")),
        patch.object(Encoder, "encode", side_effect=AssertionError("ENCODE")),
        patch("prospective_batch.workflow.run_graph", side_effect=AssertionError("GRAPH")),
    ):
        assert reopen(output) == result
        assert run(plan, decision, encoder, output) == result
        assert (
            reopen_preparation(Path(plan["preparation"]["directory"]))["records"] == plan["records"]
        )
    assert all(
        not r["retrieval_consumed"] and not r["sent"]
        for d in result["documents"]
        for r in d["rag"].values()
    )


@pytest.mark.parametrize(
    "change",
    [
        "rights",
        "expired",
        "revoked",
        "prepare",
        "use",
        "fields",
        "scope",
        "event",
        "mode",
        "unknown",
        "purpose",
        "version",
        "permission_type",
    ],
)
def test_candidate_negative_before_claim(batch, change):
    manifest, _, _, output = batch
    c = candidate(manifest["documents"][0])
    if change == "rights":
        c["grant"]["admission"]["rights"]["may_store_internal"] = None
    elif change == "expired":
        c["grant"]["admission"]["valid_until"] = "2000-01-01T00:00:00Z"
    elif change == "prepare":
        c["permissions"]["PREPARE"] = None
    elif change == "use":
        c["permissions"]["USE_SNAPSHOT"] = False
    elif change == "fields":
        c["allowed_fields"] = []
    elif change == "scope":
        c["content_scope"] = "metadata_only"
    elif change == "event":
        c["event_date"] = {"value": "2026-01-01", "quote": "2026-01-01"}
    elif change == "mode":
        c["settings"]["mode"] = "LIVE"
    elif change == "unknown":
        c["approved"] = True
    elif change == "purpose":
        c["purpose"] = "S51"
    elif change == "version":
        c["grant"]["admission"]["raw"]["document_version"] = "2"
    elif change == "permission_type":
        c["permissions"]["PREPARE"] = 1
    with pytest.raises(ContractError):
        if change == "revoked":
            validate_candidate(c, revoked=True)
        else:
            preparation_plan([c])
    assert not output.exists()


@pytest.mark.parametrize(
    "change", ["action", "hash", "expired", "revoked", "future", "unknown_kind", "real_test_only"]
)
def test_decision_is_independent_and_fails_before_writes(batch, change):
    manifest, _, _, output = batch
    candidates = [candidate(e) for e in manifest["documents"]]
    if change == "real_test_only":
        candidates[0]["origin"] = "REAL_DOCUMENT"  # synthetic content, negative scope test only
    plan = preparation_plan(candidates)
    changes = {
        "action": {"action": "EXECUTE_SIMULATED"},
        "hash": {"target_sha256": "0" * 64},
        "expired": {"valid_until": "2000-01-01T00:00:00Z"},
        "revoked": {"revoked": True},
        "future": {"approved_at": "2999-01-01T00:00:00Z"},
        "unknown_kind": {"kind": "APPROVED"},
        "real_test_only": {},
    }[change]
    a = approval(
        output.parent,
        plan,
        "PREPARE",
        origins=sorted({c["origin"] for c in candidates}),
        changes=changes,
    )
    with pytest.raises(ContractError):
        prepare(candidates, a, output)
    assert not output.exists()


def test_no_execution_authority_from_preparation(prospective):
    plan, _, enc, out = prospective
    prep = Path(plan["preparation"]["directory"])
    a = unseal(prep / "approval.json")
    with pytest.raises(ContractError, match="APPROVAL_BINDING"):
        run(plan, Approval(prep / "approval.json", fingerprint(a)), enc, out)
    assert not out.exists()


@pytest.mark.parametrize(
    "change", ["record", "reserved", "index", "related", "origin", "software", "live"]
)
def test_frozen_manifest_and_isolation(prospective, change):
    plan, a, enc, out = prospective
    plan = deepcopy(plan)
    if change == "record":
        plan["records"][0]["snapshot"]["prepared"]["prepared_text"] += "changed"
    elif change == "reserved":
        inventory = plan["reserved"]["S51"]
        from prospective_batch.workflow import entry

        inventory["members"] = [entry(plan["records"][0], "TECHNICAL_PILOT")["identity"]]
        inventory["sha256"] = fingerprint(inventory["members"])
    elif change == "index":
        plan["index"]["index_sha256"] = "0" * 64
    elif change == "related":
        plan["records"][1]["candidate"]["duplicate_group"] = plan["records"][0]["candidate"][
            "duplicate_group"
        ]
    elif change == "origin":
        plan["records"][0]["candidate"]["origin"] = "REAL_DOCUMENT"
    elif change == "software":
        plan["software"]["files"] = {}
    else:
        plan["mode"] = "LIVE"
    with pytest.raises(ContractError):
        run(plan, a, enc, out)
    assert not out.exists()


def test_v1_still_rejects_real(batch):
    batch[0]["documents"][0]["origin"] = "REAL_DOCUMENT"
    with pytest.raises(ContractError, match="REAL_DOCUMENT_EXECUTION_NOT_AUTHORIZED"):
        legacy_run(*batch)


def test_incomplete_tamper_and_concurrency(prospective):
    plan, a, enc, out = prospective
    with ThreadPoolExecutor(2) as pool:
        results = [pool.submit(run, plan, a, enc, out) for _ in range(2)]
        successes = []
        for future in results:
            try:
                successes.append(future.result())
            except (ContractError, FileExistsError):
                pass
    assert successes and all(r == successes[0] for r in successes)
    assert reopen(out) == successes[0]
    (out / "result.json").write_text("{}")
    with pytest.raises(ContractError):
        reopen(out)
    with pytest.raises(ContractError):
        run(plan, a, enc, out)


def test_missing_receipt_never_reexecutes(prospective):
    plan, a, enc, out = prospective
    out.mkdir()
    with patch("prospective_batch.workflow.run_graph", side_effect=AssertionError("GRAPH")):
        with pytest.raises(ContractError):
            run(plan, a, enc, out)


def test_preparation_failure_and_execution_routing(batch, monkeypatch):
    manifest, _, enc, out = batch
    candidates = [candidate(e) for e in manifest["documents"]]
    original = PreparationService.prepare

    def failed(self, doc_id, version):
        result = original(self, doc_id, version)
        if doc_id == "batch-0":
            result = replace(
                result,
                document=None,
                execution=replace(
                    result.execution,
                    status=ExecutionStatus.FAILED_TERMINAL,
                    error_count=1,
                    error_code="TEST_FAILURE",
                ),
            )
        return result

    prep = out.parent / "partial"
    with monkeypatch.context() as m:
        m.setattr(PreparationService, "prepare", failed)
        result = prepare(
            candidates, approval(out.parent, preparation_plan(candidates), "PREPARE"), prep
        )
    assert result["records"][0]["status"] == "PREPARATION_FAILED"
    assert all(r["status"] == "PREPARED" for r in result["records"][1:])
    contexts = [candidate(e) for e in manifest["context"]]
    cp = out.parent / "context-prep"
    prepare(contexts, approval(out.parent, preparation_plan(contexts), "PREPARE"), cp)
    ix = out.parent / "index"
    build_context(cp, enc, approval(out.parent, context_plan(cp), "INDEX"), ix)
    plan = execution_plan("partial", prep, ix, manifest["reserved"])
    result = run(plan, approval(out.parent, plan, "EXECUTE_SIMULATED"), enc, out)
    assert result["documents"][0]["status"] == "PREPARATION_FAILED"
    assert all(s["status"] == "SKIPPED" for s in result["documents"][0]["agents"].values())
    assert result["documents"][1]["status"] == "COMPLETE"


def with_raw(candidate_value, **changes):
    from dataclasses import asdict

    from aries.contracts import RawDocument
    from aries.preprocessing.contracts import raw_fingerprint

    c = deepcopy(candidate_value)
    a = c["grant"]["admission"]
    raw = replace(RawDocument.from_mapping(a["raw"]), **changes)
    a["raw"] = {**asdict(raw), "collected_at": raw.collected_at.isoformat()}
    a["rights"]["artifact_sha256"] = raw_fingerprint(raw)
    return c


@pytest.mark.parametrize(
    "scope,title,body,published",
    [
        ("title_only", "Authored title", None, None),
        ("metadata_only", None, None, "2020"),
        ("abstract", None, "An authored abstract.", "2026-01"),
        ("feed_summary", None, "An authored RSS summary.", "Unknown original precision"),
        ("full_text", None, "Authored permitted body.", "2030-01-01"),
    ],
)
def test_scope_missing_fields_and_dates_preserved(batch, scope, title, body, published):
    import json

    c = candidate(batch[0]["documents"][0])
    c = with_raw(c, title=title, original_text=body, published_at_raw=published)
    c["content_scope"] = scope
    plan = preparation_plan([c])
    out = batch[3].parent / "scope"
    result = prepare([c], approval(out.parent, plan, "PREPARE"), out)
    raw = result["records"][0]["candidate"]["grant"]["admission"]["raw"]
    assert raw["published_at_raw"] == published
    assert raw["original_text"] == body
    assert result["records"][0]["candidate"]["event_date"] is None
    # Explicit metadata cannot be relabeled as full text.
    c = with_raw(c, schema_version="2", metadata_json=json.dumps({"content_scope": scope}))
    c["content_scope"] = "full_text" if scope != "full_text" else "abstract"
    with pytest.raises(ContractError, match="SOURCE_CONTENT_SCOPE"):
        validate_candidate(c)


def test_literal_event_date_separate_from_collection(batch):
    c = candidate(batch[0]["documents"][0])
    c = with_raw(c, original_text="Authored report: event on 2020-02-03.", published_at_raw="2021")
    c["event_date"] = {"value": "2020-02-03", "quote": "event on 2020-02-03."}
    assert validate_candidate(c).published_at_raw == "2021"
    assert c["event_date"]["value"] != c["grant"]["admission"]["raw"]["collected_at"]


def test_store_only_preparation_does_not_grant_display_or_index(batch):
    c = candidate(batch[0]["documents"][0])
    c["grant"]["admission"]["rights"]["may_display_internal"] = False
    c["permissions"]["DISPLAY"] = False
    c["display_fields"] = []
    out = batch[3].parent / "store-only"
    result = prepare([c], approval(out.parent, preparation_plan([c]), "PREPARE"), out)
    assert result["records"][0]["status"] == "PREPARED"
    from prospective_batch.workflow import entry

    # Historical S48 requires internal display rights. P0 does not forge them.
    with pytest.raises(ContractError):
        entry(result["records"][0], "TECHNICAL_PILOT")


@pytest.mark.parametrize("op", ["EMBED", "PROCESS_SIMULATED"])
@pytest.mark.parametrize("permission", [None, False])
def test_execution_permissions_not_preparation_permissions(batch, op, permission):
    manifest, _, enc, out = batch
    candidates = [candidate(e) for e in manifest["documents"]]
    candidates[0]["permissions"][op] = permission
    prep = out.parent / "prep"
    result = prepare(
        candidates, approval(out.parent, preparation_plan(candidates), "PREPARE"), prep
    )
    assert result["records"][0]["status"] == "PREPARED"
    from prospective_batch.admission import require

    with pytest.raises(ContractError, match="OPERATION_PERMISSION_REQUIRED"):
        require(candidates[0], op)


@pytest.mark.parametrize(
    "agent,failure",
    [
        ("classification", "invalid"),
        ("extraction", "invalid"),
        ("extraction", "timeout"),
        ("summarization", "invalid"),
    ],
)
def test_agent_failure_preserves_predecessors(batch, agent, failure):
    from s48.graph import config

    manifest, _, enc, out = batch
    candidates = [candidate(e) for e in manifest["documents"]]
    candidates[0]["settings"] = config(failure=failure, failure_agent=agent)
    prep = out.parent / "prep"
    prepare(candidates, approval(out.parent, preparation_plan(candidates), "PREPARE"), prep)
    contexts = [candidate(e) for e in manifest["context"]]
    cp = out.parent / "cp"
    prepare(contexts, approval(out.parent, preparation_plan(contexts), "PREPARE"), cp)
    ix = out.parent / "ix"
    build_context(cp, enc, approval(out.parent, context_plan(cp), "INDEX"), ix)
    plan = execution_plan("failure", prep, ix, manifest["reserved"])
    result = run(plan, approval(out.parent, plan, "EXECUTE_SIMULATED"), enc, out)
    stages = result["documents"][0]["agents"]
    assert stages[agent]["status"] not in {"SUCCEEDED", "SKIPPED"}
    names = ["classification", "extraction", "summarization"]
    assert all(stages[n]["status"] == "SUCCEEDED" for n in names[: names.index(agent)])
    assert all(stages[n]["status"] == "SKIPPED" for n in names[names.index(agent) + 1 :])
    assert result["documents"][1]["status"] == "COMPLETE"


def test_display_redaction_and_explicit_exclusion(batch):
    manifest, _, enc, out = batch
    candidates = [candidate(e) for e in manifest["documents"]]
    candidates[0]["display_fields"] = []
    candidates[0]["permissions"]["DISPLAY"] = False
    candidates[1]["decision"] = "EXCLUDE"
    prep = out.parent / "prep"
    prepare(candidates, approval(out.parent, preparation_plan(candidates), "PREPARE"), prep)
    contexts = [candidate(e) for e in manifest["context"]]
    cp = out.parent / "cp"
    prepare(contexts, approval(out.parent, preparation_plan(contexts), "PREPARE"), cp)
    ix = out.parent / "ix"
    build_context(cp, enc, approval(out.parent, context_plan(cp), "INDEX"), ix)
    plan = execution_plan("redaction", prep, ix, manifest["reserved"])
    result = run(plan, approval(out.parent, plan, "EXECUTE_SIMULATED"), enc, out)
    row = result["documents"][0]
    assert row["content_redacted"] and row["agents"]["classification"]["status"] == "SUCCEEDED"
    assert all(s["result"] is None for s in row["agents"].values())
    assert result["documents"][1]["status"] == "EXCLUDED"
    with pytest.raises(ContractError, match="RIGHTS_REVOKED"):
        reopen(out, revoked=True)


def test_persistence_failure_incomplete_not_retried(prospective):
    import prospective_batch.workflow as workflow

    plan, a, enc, out = prospective
    original = workflow.save

    def failed(path, value):
        if path == out / "result.json":
            raise OSError("synthetic storage failure")
        original(path, value)

    with patch.object(workflow, "save", failed):
        with pytest.raises(ContractError, match="STORAGE_INVALID"):
            run(plan, a, enc, out)
    assert not (out / "receipt.json").exists()
    with patch.object(workflow, "run_graph", side_effect=AssertionError("REEXECUTION")):
        with pytest.raises(ContractError):
            run(plan, a, enc, out)


@pytest.mark.parametrize("value", [None, {}, {"records": None}])
def test_malformed_manifest_is_contract_error(value):
    from prospective_batch.workflow import validate_plan

    with pytest.raises(ContractError):
        validate_plan(value)


def test_valid_related_records_require_selection_review(batch):
    manifest, _, enc, out = batch
    candidates = [candidate(e) for e in manifest["documents"]]
    candidates[1]["duplicate_group"] = candidates[0]["duplicate_group"]
    prep = out.parent / "prep"
    prepare(candidates, approval(out.parent, preparation_plan(candidates), "PREPARE"), prep)
    contexts = [candidate(e) for e in manifest["context"]]
    cp = out.parent / "cp"
    prepare(contexts, approval(out.parent, preparation_plan(contexts), "PREPARE"), cp)
    ix = out.parent / "ix"
    build_context(cp, enc, approval(out.parent, context_plan(cp), "INDEX"), ix)
    with pytest.raises(ContractError, match="SELECTION_REVIEW"):
        execution_plan("related", prep, ix, manifest["reserved"])
    assert len(reopen_preparation(prep)["records"]) == 6  # not silently discarded


def test_empty_context_is_supported_without_rag_requirement(batch):
    manifest, _, enc, out = batch
    prep = out.parent / "empty-context"
    target = preparation_plan([])
    a = approval(out.parent, target, "PREPARE", changes={"origins": []})
    prepare([], a, prep)
    ix = out.parent / "empty-index"
    result = build_context(
        prep, enc, approval(out.parent, context_plan(prep), "INDEX", changes={"origins": []}), ix
    )
    assert result["sources"] == [] and result["chunks"] == []


def test_output_cannot_modify_preparation_or_authorization(prospective):
    plan, a, enc, out = prospective
    from functional_batch.workflow import files
    from s39_p.storage import hashes

    context_index = Path(plan["context_receipt"]["directory"])
    cp = Path(unseal(context_index / "plan.json")["preparation"]["directory"])
    before = hashes(cp, files(cp))
    with pytest.raises(ContractError, match="INDEPENDENT"):
        run(plan, a, enc, cp / "execution")
    assert before == hashes(cp, files(cp))
    with pytest.raises(ContractError, match="INDEPENDENT"):
        run(plan, a, enc, a.path.parent / "execution")


def test_model_identity_invalid_before_claim(prospective):
    plan, a, enc, out = prospective
    enc.identity = {"invalid": True}
    with pytest.raises(ContractError, match="MODEL_IDENTITY"):
        run(plan, a, enc, out)
    assert not out.exists()
