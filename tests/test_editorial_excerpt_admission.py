"""Prospective editorial admission; authored HTML only, no acquisition or agents."""

import json
import sys
from copy import deepcopy
from datetime import datetime, timedelta, timezone
from hashlib import sha256
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "extensions"))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "experimental"))

import test_functional_batch as functional
import test_prospective_batch as prospective
from governed_multi_query.editorial import extract
from governed_multi_query.editorial_ranges import VERSION, digest, excerpt
from prospective_batch.admission import OPERATIONS, PURPOSE, Approval, validate_candidate
from prospective_batch.workflow import preparation_plan, prepare, reopen_preparation
from s39_p.storage import save
from s48.demo import authored

from aries.contracts import ContractError
from aries.preprocessing import PreparedDocument
from aries.preprocessing.contracts import fingerprint


@pytest.fixture
def editorial(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    data = tmp_path / "data"
    data.mkdir()
    url = "https://example.org/authored-editorial"
    payload = (
        f'<link rel="canonical" href="{url}">'
        '<div id="article"><p>AMR evidence was not confirmed.</p>'
        "<blockquote>Authored external quotation.</blockquote>"
        "<p>Surveillance remains necessary.</p></div>"
    ).encode()
    response = data / "authored-response.html"
    response.write_bytes(payload)
    response.chmod(0o600)
    source = extract(payload, "id", "article")["text"]
    ranges = []
    start = 0
    for index, line in enumerate(source.splitlines(keepends=True)):
        end = start + len(line)
        ranges.append(
            {
                "action": "EXCLUDE" if index == 1 else "INCLUDE",
                "start": start,
                "end": end,
                "sha256": digest(line),
                "reason": "Authored third-party quotation omitted"
                if index == 1
                else "Authored institutional narrative retained",
            }
        )
        start = end
    rule = {
        "version": VERSION,
        "page_url": url,
        "response_sha256": sha256(payload).hexdigest(),
        "selector": {"id": "article"},
        "source_text_sha256": digest(source),
        "scope": "editorial_excerpt",
        "ranges": ranges,
    }
    result = excerpt(payload, rule)
    base = prospective.candidate(functional.entry(authored("Author fixture.", "editorial"), "NEWS"))
    metadata = {
        "attribution": {"title": "Authored editorial", "url": url},
        "content_scope": "editorial_excerpt",
        "extraction_rule": VERSION,
        "omissions": "Authored quotation omitted; the result is partial.",
        "output_sha256": result["output_sha256"],
        "response_sha256": rule["response_sha256"],
        "rights_limitation": "Authored test content only.",
        "rule_sha256": fingerprint(rule),
        "transformations": result["transformations"],
    }
    candidate = prospective.with_raw(
        base,
        document_id="editorial-excerpt",
        document_version=fingerprint(rule),
        source_id="author-fixture",
        source_name="Author fixture",
        original_url=url,
        original_text=result["text"],
        title="Authored editorial",
        schema_version="2",
        metadata_json=json.dumps(metadata),
    )
    candidate.update(
        category="NEWS",
        content_scope="editorial_excerpt",
        duplicate_group="authored-editorial",
        permissions={op: op not in {"ACQUIRE", "TRANSMIT"} for op in OPERATIONS},
        display_fields=["normalized_title", "prepared_text"],
        editorial_provenance={
            "schema": "p0-editorial-excerpt-admission-v1",
            "source_document": {
                "document_id": "editorial-excerpt",
                "document_version": fingerprint(rule),
                "source_id": "author-fixture",
                "url": url,
            },
            "response": {
                "path": str(response),
                "sha256": rule["response_sha256"],
                "version": f"sha256:{rule['response_sha256']}",
            },
            "rule": rule,
            "result": result,
            "omissions": [dict(row) for row in ranges if row["action"] == "EXCLUDE"],
            "partial": True,
        },
    )
    return candidate, response


def approval(root: Path, plan: dict) -> Approval:
    now = datetime.now(timezone.utc)
    value = {
        "schema": "p0-local-approval-v1",
        "target_sha256": fingerprint(plan),
        "action": "PREPARE",
        "purpose": PURPOSE,
        "origins": ["NEW_AUTHOR_FIXTURE"],
        "kind": "TEST_ONLY",
        "reviewer": "Author fixture",
        "decision_reference": "Author-only editorial admission regression",
        "approved_at": (now - timedelta(minutes=1)).isoformat(),
        "valid_until": (now + timedelta(hours=1)).isoformat(),
        "revoked": False,
    }
    decisions = root / "data" / "decisions"
    decisions.mkdir(mode=0o700)
    path = decisions / "approval.json"
    save(path, value)
    return Approval(path, fingerprint(value))


@pytest.mark.parametrize("category", ["NEWS", "OFFICIAL_COMMUNICATION"])
def test_editorial_excerpt_prepares_and_reopens(editorial, tmp_path, category):
    candidate, _ = editorial
    candidate["category"] = category
    raw = validate_candidate(candidate)
    assert raw.content_sha256 == candidate["editorial_provenance"]["result"]["output_sha256"]
    plan = preparation_plan([candidate])
    output = tmp_path / "data" / f"prepared-{category.lower()}"
    result = prepare([candidate], approval(tmp_path, plan), output)
    assert result["records"][0]["status"] == "PREPARED"
    prepared = result["records"][0]["snapshot"]["prepared"]
    assert PreparedDocument.from_mapping(prepared).matches_source(raw)
    assert "AMR evidence was not confirmed." in prepared["prepared_text"]
    assert "Surveillance remains necessary." in prepared["prepared_text"]
    assert prepared["source_document_version"] == raw.document_version
    assert reopen_preparation(output) == result


@pytest.mark.parametrize(
    "change",
    [
        "missing_provenance",
        "response_hash",
        "gap",
        "overlap",
        "incomplete",
        "excerpt",
        "reason",
        "changed_response",
        "public_response_mode",
        "rights",
        "prepare_permission",
    ],
)
def test_editorial_excerpt_provenance_and_rights_fail_closed(editorial, change):
    original, response = editorial
    candidate = deepcopy(original)
    proof = candidate["editorial_provenance"]
    if change == "missing_provenance":
        del candidate["editorial_provenance"]
    elif change == "response_hash":
        proof["response"]["sha256"] = "0" * 64
        proof["response"]["version"] = f"sha256:{'0' * 64}"
    elif change == "gap":
        proof["rule"]["ranges"][1]["start"] += 1
    elif change == "overlap":
        proof["rule"]["ranges"][1]["start"] -= 1
    elif change == "incomplete":
        proof["rule"]["ranges"].pop()
    elif change == "excerpt":
        proof["result"]["text"] += " altered"
    elif change == "reason":
        proof["rule"]["ranges"][1]["reason"] = " "
    elif change == "changed_response":
        response.write_bytes(response.read_bytes() + b"<!-- changed -->")
    elif change == "public_response_mode":
        response.chmod(0o644)
    elif change == "rights":
        candidate["grant"]["admission"]["rights"]["may_store_internal"] = False
    else:
        candidate["permissions"]["PREPARE"] = False
    with pytest.raises(ContractError):
        validate_candidate(candidate)


def test_unknown_scope_remains_rejected(editorial):
    candidate, _ = editorial
    candidate["content_scope"] = "abridged"
    del candidate["editorial_provenance"]
    with pytest.raises(ContractError, match="CONTENT_SCOPE_REQUIRED"):
        validate_candidate(candidate)
