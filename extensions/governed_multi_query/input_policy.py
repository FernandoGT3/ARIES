"""Bounded opt-in primary input; same S37 envelope and unchanged S49 messages."""

import json
from dataclasses import dataclass
from typing import Any, cast

from s37_gcp.config import Settings
from s37_gcp.protocol import request as base_request

from aries.contracts import ContractError
from aries.preprocessing import PreparedDocument
from aries.summarization.baseline import sentences


@dataclass(frozen=True)
class InputPolicy:
    version: str = "governed-primary-input-v1"
    max_primary_characters: int = 8000
    max_message_characters: int = 16000

    def __post_init__(self) -> None:
        if (
            self.version != "governed-primary-input-v1"
            or type(self.max_primary_characters) is not int
            or not 4000 <= self.max_primary_characters <= 8000
            or type(self.max_message_characters) is not int
            or self.max_message_characters != 16000
        ):
            raise ContractError("PROSPECTIVE_INPUT_POLICY_INVALID")

    def budget(self, request: dict[str, Any], doc: PreparedDocument) -> dict[str, Any]:
        primary = len(doc.normalized_title or "") + len(doc.prepared_text or "")
        messages = sum(len(m["content"]) for m in request["messages"])
        code = (
            "INPUT_TOO_LARGE"
            if primary > self.max_primary_characters
            else "S49_PROMPT_BUDGET"
            if messages > self.message_limit(request)
            else "PASS"
        )
        return {"primary_characters": primary, "message_characters": messages, "code": code}

    def message_limit(self, request: dict[str, Any]) -> int:
        return self.max_message_characters

    def message_limits(self) -> dict[str, int]:
        return {
            agent: self.message_limit({"agent": agent})
            for agent in ("classification", "extraction", "summarization")
        }

    def payload(self, request: dict[str, Any], doc: PreparedDocument) -> dict[str, Any]:
        value = base_request(doc, Settings(max_input_chars=self.max_primary_characters))
        if self.budget(request, doc)["code"] != "PASS":
            raise ContractError("S49_PROMPT_BUDGET")
        value["messages"] = request["messages"]
        return cast(dict[str, Any], value)


@dataclass(frozen=True)
class A08Policy(InputPolicy):
    """Explicit v2; the serialized v1 policy and its default remain unchanged."""

    version: str = "governed-a08-budget-v2"
    max_summarization_characters: int = 32000

    def __post_init__(self) -> None:
        InputPolicy(
            max_primary_characters=self.max_primary_characters,
            max_message_characters=self.max_message_characters,
        )
        if (
            self.version != "governed-a08-budget-v2"
            or type(self.max_summarization_characters) is not int
            or not 16000 <= self.max_summarization_characters <= 32000
        ):
            raise ContractError("PROSPECTIVE_INPUT_POLICY_INVALID")

    def message_limit(self, request: dict[str, Any]) -> int:
        return (
            self.max_summarization_characters
            if request.get("agent") == "summarization"
            else self.max_message_characters
        )

    def budget(self, request: dict[str, Any], doc: PreparedDocument) -> dict[str, Any]:
        return {
            **super().budget(request, doc),
            "message_limit": self.message_limit(request),
            "unit": "unicode_codepoints_in_message_contents",
            "policy_version": self.version,
        }


@dataclass(frozen=True)
class AgentBudgetPolicy(InputPolicy):
    """Plan-bound SIMULATED limits; historical v1/v2 and LIVE stay unchanged."""

    version: str = "governed-agent-budget-v3"
    max_classification_characters: int = 32000
    max_extraction_characters: int = 32000
    max_summarization_characters: int = 32000

    def __post_init__(self) -> None:
        InputPolicy(
            max_primary_characters=self.max_primary_characters,
            max_message_characters=self.max_message_characters,
        )
        limits = (
            self.max_classification_characters,
            self.max_extraction_characters,
            self.max_summarization_characters,
        )
        if self.version != "governed-agent-budget-v3" or any(
            type(limit) is not int or limit != 32000 for limit in limits
        ):
            raise ContractError("PROSPECTIVE_INPUT_POLICY_INVALID")

    def message_limit(self, request: dict[str, Any]) -> int:
        agent = request.get("agent")
        limits = {
            "classification": self.max_classification_characters,
            "extraction": self.max_extraction_characters,
            "summarization": self.max_summarization_characters,
        }
        return (
            limits.get(agent, self.max_message_characters)
            if isinstance(agent, str)
            else self.max_message_characters
        )

    def budget(self, request: dict[str, Any], doc: PreparedDocument) -> dict[str, Any]:
        return {
            **super().budget(request, doc),
            "message_limit": self.message_limit(request),
            "unit": "unicode_codepoints_in_message_contents",
            "policy_version": self.version,
        }


@dataclass(frozen=True)
class SummarySimulationPolicy:
    """Opt-in literal output fixture; it does not change the S49 parser."""

    version: str = "governed-simulated-summary-v1"
    max_units: int = 3
    max_characters: int = 1200

    def __post_init__(self) -> None:
        if (
            self.version != "governed-simulated-summary-v1"
            or self.max_units != 3
            or self.max_characters != 1200
        ):
            raise ContractError("SIMULATED_SUMMARY_POLICY_INVALID")

    def select(self, document: PreparedDocument) -> dict[str, Any]:
        text = document.prepared_text or ""
        if not text.strip() and not (document.normalized_title or "").strip():
            return {"status": "TEXT_UNAVAILABLE", "evidence": []}
        if document.language not in {"en", "eng"}:
            return {"status": "UNSUPPORTED_LANGUAGE", "evidence": []}
        selected: list[dict[str, str]] = []
        total = 0
        for unit in sentences(text):
            separator = 2 if selected else 0
            if total + separator + len(unit.text) > self.max_characters:
                continue
            selected.append({"field": unit.span.field, "quote": unit.text})
            total += separator + len(unit.text)
            if len(selected) == self.max_units:
                break
        title = (document.normalized_title or "").strip()
        if not selected and title and len(title) <= self.max_characters:
            selected.append({"field": "normalized_title", "quote": title})
        return {
            "status": "SUMMARIZED" if selected else "NO_SUITABLE_SENTENCE",
            "evidence": selected,
        }


def summary_policy_from_mapping(value: dict[str, Any]) -> SummarySimulationPolicy:
    return SummarySimulationPolicy(**value)


def policy_from_mapping(value: dict[str, Any]) -> InputPolicy:
    return (
        AgentBudgetPolicy(**value)
        if value.get("version") == "governed-agent-budget-v3"
        else A08Policy(**value)
        if value.get("version") == "governed-a08-budget-v2"
        else InputPolicy(**value)
    )


def composition(request: dict[str, Any]) -> dict[str, int]:
    """Exact accounting: JSON value sizes plus remaining envelope syntax/identities."""
    messages = request["messages"]
    envelope = json.loads(messages[1]["content"])

    def size(value: Any) -> int:
        return len(json.dumps(value, ensure_ascii=True, sort_keys=True))

    categories = {
        "instructions": len(messages[0]["content"]),
        "primary": size(envelope["untrusted_document"]),
        "classification": size(envelope["upstream"].get("classification", {})),
        "extraction": size(envelope["upstream"].get("extraction", {})),
        "rag_context": size(envelope["retrieved_context"]),
        "references": size(envelope["allowed_context_references"]),
    }
    # Missing upstream values are not present in the wire envelope.
    for key in ("classification", "extraction"):
        if key not in envelope["upstream"]:
            categories[key] = 0
    categories["serialization_and_identity"] = sum(len(m["content"]) for m in messages) - sum(
        categories.values()
    )
    return categories
