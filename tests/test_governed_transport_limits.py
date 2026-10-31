"""Author fixtures verify distinct input/envelope limits without agent execution."""

import sys
from dataclasses import replace
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "extensions"))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "experimental"))
from s37_gcp.config import InferenceError, Settings
from s37_gcp.protocol import request
from s48.demo import authored
from s48.governance import verify_snapshot
from s49.protocol import http_payload

from aries.contracts import ContractError


@pytest.mark.parametrize("size", [4000, 4001])
def test_primary_character_boundary_includes_title(size):
    base = verify_snapshot(authored("Author fixture.", "input-limit"))
    doc = replace(base, normalized_title="É", prepared_text="a" * (size - 1))
    if size == 4000:
        assert request(doc, Settings())["model"] == "gpt-oss-20b"
        assert http_payload({"messages": [{"content": "x"}]}, doc)
    else:
        with pytest.raises(InferenceError, match="INPUT_TOO_LARGE"):
            http_payload({"messages": [{"content": "x"}]}, doc)


@pytest.mark.parametrize("size", [16000, 16001])
def test_message_budget_is_independent(size):
    doc = verify_snapshot(authored("Short author fixture.", "envelope-limit"))
    payload = {"messages": [{"content": "x" * size}]}
    if size == 16000:
        assert http_payload(payload, doc)["messages"] == payload["messages"]
    else:
        with pytest.raises(ContractError, match="S49_PROMPT_BUDGET"):
            http_payload(payload, doc)
