"""Explicit reviewed excerpts; offsets are Unicode positions in v1 extracted text."""

from hashlib import sha256
from typing import Any
from urllib.parse import urlsplit

from aries.contracts import ContractError

from .editorial import Page, extract

VERSION = "reviewed-editorial-ranges-v2"


def digest(text: str) -> str:
    return sha256(text.encode("utf-8")).hexdigest()


def excerpt(payload: bytes, rule: dict[str, Any]) -> dict[str, Any]:
    """No selection inference, rights decision, network, or snapshot persistence."""
    try:
        return _excerpt(payload, rule)
    except ContractError:
        raise
    except (KeyError, TypeError, ValueError, AttributeError, UnicodeError) as exc:
        raise ContractError("EDITORIAL_RULE_INVALID") from exc


def _excerpt(payload: bytes, rule: dict[str, Any]) -> dict[str, Any]:
    if (
        set(rule)
        != {
            "version",
            "page_url",
            "response_sha256",
            "selector",
            "source_text_sha256",
            "scope",
            "ranges",
        }
        or rule["version"] != VERSION
        or rule["scope"] != "editorial_excerpt"
    ):
        raise ContractError("EDITORIAL_RULE_INVALID")
    url = urlsplit(rule["page_url"])
    if url.scheme != "https" or not url.hostname or url.username or url.password or url.fragment:
        raise ContractError("EDITORIAL_PAGE_IDENTITY")
    if sha256(payload).hexdigest() != rule["response_sha256"]:
        raise ContractError("EDITORIAL_RESPONSE_CHANGED")
    canonicals = [
        n["attrs"].get("href")
        for n in Page(payload).nodes()
        if n["tag"] == "link" and "canonical" in (n["attrs"].get("rel") or "").split()
    ]
    if canonicals != [rule["page_url"]]:
        raise ContractError("EDITORIAL_PAGE_IDENTITY")
    selector = rule["selector"]
    if not isinstance(selector, dict) or len(selector) != 1:
        raise ContractError("EDITORIAL_RULE_INVALID")
    attribute, value = next(iter(selector.items()))
    if attribute not in {"class", "id"} or not isinstance(value, str) or not value.strip():
        raise ContractError("EDITORIAL_RULE_INVALID")
    source = extract(payload, attribute, value)
    text = source["text"]
    if digest(text) != rule["source_text_sha256"]:
        raise ContractError("EDITORIAL_SOURCE_CHANGED")
    ranges = rule["ranges"]
    if not isinstance(ranges, list) or not 2 <= len(ranges) <= 128:
        raise ContractError("EDITORIAL_RANGES_INVALID")
    cursor = 0
    output = ""
    proofs = []
    actions = set()
    for item in ranges:
        if not isinstance(item, dict) or set(item) != {
            "action",
            "start",
            "end",
            "sha256",
            "reason",
        }:
            raise ContractError("EDITORIAL_RANGES_INVALID")
        start, end = item["start"], item["end"]
        if (
            type(start) is not int
            or type(end) is not int
            or start != cursor
            or not start < end <= len(text)
            or (start > 0 and text[start - 1] != "\n")
            or (end < len(text) and text[end - 1] != "\n")
            or item["action"] not in {"INCLUDE", "EXCLUDE"}
            or not isinstance(item["reason"], str)
            or not item["reason"].strip()
            or len(item["reason"]) > 1000
            or digest(text[start:end]) != item["sha256"]
        ):
            raise ContractError("EDITORIAL_RANGES_INVALID")
        proof = dict(item)
        actions.add(item["action"])
        if item["action"] == "INCLUDE":
            if output:
                output += "\n\n"
            proof["output_start"] = len(output)
            output += text[start:end]
            proof["output_end"] = len(output)
        proofs.append(proof)
        cursor = end
    if cursor != len(text) or actions != {"INCLUDE", "EXCLUDE"} or not output.strip():
        raise ContractError("EDITORIAL_RANGES_INVALID")
    return {
        "rule": rule,
        "source_rule": source["rule"],
        "offset_unit": "unicode_codepoints_in_v1_extracted_text",
        "scope": "editorial_excerpt",
        "transformations": source["transformations"]
        + ["explicit ranges; included slices joined by two LF"],
        "ranges": proofs,
        "text": output,
        "output_sha256": digest(output),
    }


def verify(payload: bytes, rule: dict[str, Any], result: dict[str, Any]) -> None:
    if excerpt(payload, rule) != result:
        raise ContractError("EDITORIAL_EXCERPT_MISMATCH")
