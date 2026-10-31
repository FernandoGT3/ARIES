"""Author fixtures only; no source acquisition or rights decisions."""

import json
import sys
from copy import deepcopy
from hashlib import sha256
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "extensions"))
from governed_multi_query.editorial import extract
from governed_multi_query.editorial_ranges import VERSION, digest, excerpt, verify

from aries.contracts import ContractError


@pytest.fixture
def reviewed():
    payload = (
        '<link rel="canonical" href="https://example.org/author">'
        '<div id="article"><p>Não há confirmação: vigilância.</p>'
        "<blockquote>Fala externa fictícia.</blockquote>"
        "<p>Resultado não comprova evento.</p></div>"
    ).encode()
    text = extract(payload, "id", "article")["text"]
    ranges = []
    start = 0
    for i, line in enumerate(text.splitlines(keepends=True)):
        end = start + len(line)
        ranges.append(
            {
                "action": "EXCLUDE" if i == 1 else "INCLUDE",
                "start": start,
                "end": end,
                "sha256": digest(line),
                "reason": "Author fixture scope",
            }
        )
        start = end
    return payload, {
        "version": VERSION,
        "page_url": "https://example.org/author",
        "response_sha256": sha256(payload).hexdigest(),
        "selector": {"id": "article"},
        "source_text_sha256": digest(text),
        "scope": "editorial_excerpt",
        "ranges": ranges,
    }


def test_excerpt_and_serialized_independent_verification(reviewed, tmp_path):
    payload, rule = reviewed
    original = extract(payload, "id", "article")
    result = excerpt(payload, rule)
    assert "Fala externa" not in result["text"]
    assert "Não há confirmação" in result["text"]
    assert "não comprova" in result["text"]
    assert result["scope"] == "editorial_excerpt"
    for item in result["ranges"]:
        if item["action"] == "INCLUDE":
            assert (
                result["text"][item["output_start"] : item["output_end"]]
                == original["text"][item["start"] : item["end"]]
            )
    path = tmp_path / "fixture.json"
    path.write_text(json.dumps({"rule": rule, "result": result}))
    reopened = json.loads(path.read_text())
    verify(payload, reopened["rule"], reopened["result"])
    assert extract(payload, "id", "article") == original
    reopened["result"]["text"] += " altered"
    with pytest.raises(ContractError, match="MISMATCH"):
        verify(payload, rule, reopened["result"])


@pytest.mark.parametrize(
    "change",
    [
        "gap",
        "overlap",
        "hash",
        "order",
        "bool",
        "partial",
        "reason",
        "no_exclusion",
        "no_inclusion",
        "tail",
        "scope",
        "source",
        "selector",
        "version",
        "extra",
        "too_many",
    ],
)
def test_fail_closed_ranges(reviewed, change):
    payload, original = reviewed
    rule = deepcopy(original)
    rows = rule["ranges"]
    if change == "gap":
        rows[1]["start"] += 1
    elif change == "overlap":
        rows[1]["start"] -= 1
    elif change == "hash":
        rows[1]["sha256"] = "0" * 64
    elif change == "order":
        rows.reverse()
    elif change == "bool":
        rows[0]["start"] = False
    elif change == "partial":
        text = extract(payload, "id", "article")["text"]
        rows[0]["end"] -= 1
        rows[1]["start"] -= 1
        for row in rows:
            row["sha256"] = digest(text[row["start"] : row["end"]])
    elif change == "reason":
        rows[1]["reason"] = " "
    elif change == "no_exclusion":
        rows[1]["action"] = "INCLUDE"
    elif change == "no_inclusion":
        for row in rows:
            row["action"] = "EXCLUDE"
    elif change == "tail":
        rows.pop()
    elif change == "scope":
        rule["scope"] = "full_text"
    elif change == "source":
        rule["source_text_sha256"] = "0" * 64
    elif change == "selector":
        rule["selector"] = {"id": "missing"}
    elif change == "version":
        rule["version"] = "unknown"
    elif change == "extra":
        rule["implicit_exclusion"] = True
    elif change == "too_many":
        rule["ranges"] = rows * 50
    with pytest.raises(ContractError):
        excerpt(payload, rule)


def test_response_structure_and_identity_changes(reviewed):
    payload, rule = reviewed
    changed = payload.replace(b"<p>", b"<p class='changed'>", 1)
    with pytest.raises(ContractError, match="RESPONSE_CHANGED"):
        excerpt(changed, rule)
    for updated in (
        payload.replace(b"/author", b"/other"),
        payload + b'<link rel="canonical" href="https://example.org/author">',
    ):
        adjusted = deepcopy(rule)
        adjusted["response_sha256"] = sha256(updated).hexdigest()
        with pytest.raises(ContractError, match="PAGE_IDENTITY"):
            excerpt(updated, adjusted)
