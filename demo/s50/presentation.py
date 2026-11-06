"""Safe S50-A projection over already persisted batch results."""

from __future__ import annotations

import importlib
import json
import re
from hashlib import sha256
from pathlib import Path
from typing import Any, cast

from aries.contracts import ContractError
from aries.preprocessing.contracts import fingerprint

KINDS = ("FUNCTIONAL_BATCH", "PROSPECTIVE_BATCH")
PRESENTATION_VERSION = "s50-a-presentation-v1"
_ERROR = re.compile(r"[A-Z][A-Z0-9_]{0,79}")
_IDENTITY = re.compile(r"[0-9a-f]{64}")


def implementation() -> dict[str, Any]:
    """Version the projection code without depending on private inputs."""
    root = Path(__file__).resolve().parents[2]
    return {
        "schema": "s50-a-software-v1",
        "files": {
            str(path.relative_to(root)): sha256(path.read_bytes()).hexdigest()
            for path in sorted(Path(__file__).parent.glob("*.py"))
        },
    }


def _copy(value: Any) -> Any:
    """Return detached JSON data and reject non-presentation values."""
    try:
        return json.loads(json.dumps(value))
    except (TypeError, ValueError) as error:
        raise ContractError("S50_PRESENTATION_VALUE_INVALID") from error


def _optional(source: dict[str, Any], names: tuple[str, ...]) -> dict[str, Any]:
    return {name: _copy(source[name]) for name in names if source.get(name) is not None}


def _error(value: Any) -> str | None:
    if value is None:
        return None
    return value if isinstance(value, str) and _ERROR.fullmatch(value) else "UPSTREAM_STAGE_FAILED"


def _span(value: Any) -> dict[str, Any] | None:
    if not isinstance(value, dict):
        return None
    if (
        value.get("field") not in {"normalized_title", "prepared_text"}
        or not isinstance(value.get("start"), int)
        or not isinstance(value.get("end"), int)
        or value["start"] < 0
        or value["end"] <= value["start"]
    ):
        return None
    return {"field": value["field"], "start": value["start"], "end": value["end"]}


def _evidence(agent: str, result: dict[str, Any]) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    if agent == "classification":
        for value in result.get("evidence", []):
            span = _span(value)
            if span:
                rows.append({"stage": agent, "kind": "literal_span", "span": span})
    elif agent == "extraction":
        for collection, kind in (("mentions", "mention"), ("events", "event_candidate")):
            for value in result.get(collection, []):
                if not isinstance(value, dict):
                    continue
                row: dict[str, Any] = {"stage": agent, "kind": kind}
                row.update(
                    _optional(
                        value,
                        (
                            "mention_id",
                            "event_id",
                            "rule_id",
                            "category",
                            "event_type",
                            "text",
                            "negation",
                            "uncertainty",
                            "state",
                        ),
                    )
                )
                span = _span(value.get("evidence"))
                if span:
                    row["span"] = span
                rows.append(row)
    elif agent == "summarization":
        limitations = result.get("limitations", [])
        if not isinstance(limitations, list) or not all(isinstance(x, str) for x in limitations):
            limitations = []
        for value in result.get("evidence", []):
            if not isinstance(value, dict):
                continue
            row = {
                "stage": agent,
                "kind": "summary_source",
                "limitations": limitations,
            }
            if isinstance(value.get("text"), str):
                row["text"] = value["text"]
            span = _span(value.get("span"))
            if span:
                row["span"] = span
            rows.append(row)
    return rows


def _agent(name: str, value: Any, redacted: bool) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    if not isinstance(value, dict):
        raise ContractError("S50_AGENT_INVALID")
    result = value.get("result")
    if redacted and result is not None:
        raise ContractError("S50_REDACTION_BYPASS")
    view: dict[str, Any] = {
        "status": str(value.get("status", "SKIPPED")),
        "error": _error(value.get("error")),
    }
    if value.get("result_sha256") is not None:
        view["result_sha256"] = value["result_sha256"]
    if result is None:
        view["result"] = None
        return view, []
    if not isinstance(result, dict):
        raise ContractError("S50_AGENT_RESULT_INVALID")
    allowed: dict[str, tuple[str, ...]] = {
        "classification": (
            "decision",
            "label",
            "reason_code",
            "classifier_id",
            "classifier_version",
            "result_id",
            "result_sha256",
        ),
        "extraction": (
            "state",
            "method",
            "version",
            "result_id",
            "result_sha256",
            "mentions",
            "events",
        ),
        "summarization": (
            "status",
            "summary",
            "method",
            "version",
            "result_id",
            "result_sha256",
            "limitations",
        ),
    }
    view["result"] = _optional(result, allowed[name])
    if name == "extraction":
        for collection in ("mentions", "events"):
            safe = []
            for item in result.get(collection, []):
                if isinstance(item, dict):
                    safe.append(
                        _optional(
                            item,
                            (
                                "mention_id",
                                "event_id",
                                "rule_id",
                                "category",
                                "event_type",
                                "text",
                                "negation",
                                "uncertainty",
                                "state",
                            ),
                        )
                    )
            view["result"][collection] = safe
    return view, _evidence(name, result)


def _rag(row: dict[str, Any]) -> dict[str, Any]:
    def references(values: Any) -> list[Any]:
        if not isinstance(values, list):
            raise ContractError("S50_RAG_INVALID")
        result: list[Any] = []
        for reference in values:
            if isinstance(reference, str):
                result.append(reference)
            elif isinstance(reference, dict):
                projected = _optional(
                    reference,
                    (
                        "id",
                        "sha256",
                        "chunk_id",
                        "prepared_id",
                        "content_sha256",
                        "rank",
                        "score",
                    ),
                )
                if not projected:
                    raise ContractError("S50_RAG_REFERENCE_INVALID")
                result.append(projected)
            else:
                raise ContractError("S50_RAG_INVALID")
        return result

    hits = row.get("retrieved", [])
    if not isinstance(hits, list):
        raise ContractError("S50_RAG_INVALID")
    safe_hits = []
    for hit in hits:
        if not isinstance(hit, dict):
            raise ContractError("S50_RAG_INVALID")
        safe_hits.append(
            _optional(hit, ("chunk_id", "prepared_id", "content_sha256", "rank", "score"))
        )
    agents: dict[str, Any] = {}
    for name, value in row.get("rag", {}).items():
        if name not in {"classification", "extraction", "summarization"} or not isinstance(
            value, dict
        ):
            raise ContractError("S50_RAG_INVALID")
        agents[name] = _optional(
            value,
            ("accessed", "retrieval_consumed", "citation_provenance", "contract_validated"),
        )
        for field in ("included", "sent", "cited"):
            if field in value:
                agents[name][field] = references(value[field])
    projected: dict[str, Any] = {"hits": safe_hits, "agents": agents}
    projected.update(_optional(row, ("retrieval_status", "retrieval_sha256")))
    return projected


class Presentation:
    """Reopen an origin bundle for every query and return only allowlisted data."""

    def __init__(self, kind: str, output: Path) -> None:
        if kind not in KINDS:
            raise ContractError("S50_SOURCE_KIND_INVALID")
        self.kind = kind
        self.output = self._checked(output)

    @staticmethod
    def _checked(path: Path) -> Path:
        if path.is_symlink() or any(part == ".." for part in path.parts):
            raise ContractError("S50_PATH_INVALID")
        resolved = path.resolve(strict=False)
        if resolved != path.absolute():
            raise ContractError("S50_PATH_INVALID")
        return resolved

    def _reopen(self) -> dict[str, Any]:
        module_name = (
            "functional_batch.workflow"
            if self.kind == "FUNCTIONAL_BATCH"
            else "prospective_batch.workflow"
        )
        module = importlib.import_module(module_name)
        value = module.reopen(self.output)
        expected = (
            "functional-batch-query-v1"
            if self.kind == "FUNCTIONAL_BATCH"
            else "prospective-batch-query-v1"
        )
        if not isinstance(value, dict) or value.get("schema") != expected:
            raise ContractError("S50_ORIGIN_SCHEMA_INVALID")
        return cast(dict[str, Any], value)

    def _rows(self, origin: dict[str, Any]) -> list[tuple[str, dict[str, Any]]]:
        documents = origin.get("documents")
        if not isinstance(documents, list):
            raise ContractError("S50_DOCUMENTS_INVALID")
        rows = []
        for position, row in enumerate(documents):
            if not isinstance(row, dict):
                raise ContractError("S50_DOCUMENT_IDENTITY_INVALID")
            identity = row.get("identity")
            if not isinstance(identity, dict):
                identity = _optional(row, ("document_id", "document_version", "source_id"))
            if not isinstance(identity.get("document_id"), str) or not isinstance(
                identity.get("document_version"), str
            ):
                raise ContractError("S50_DOCUMENT_IDENTITY_INVALID")
            query_id = fingerprint(
                {
                    "source_kind": self.kind,
                    "batch_id": origin["batch_id"],
                    "position": position,
                    "identity": identity,
                }
            )
            rows.append((query_id, {**row, "identity": identity}))
        return rows

    @staticmethod
    def _a09(row: dict[str, Any]) -> dict[str, Any]:
        value = row.get("priority")
        if value is None:
            return {"score": None, "alert_authorized": False}
        if not isinstance(value, dict) or value.get("alert_authorized") is not False:
            raise ContractError("S50_A09_NOT_CONSULTATIVE")
        score = value.get("score")
        if score is not None and (
            type(score) is not int
            or score not in range(3)
            or value.get("state") != "S34_COMPATIBLE"
        ):
            raise ContractError("S50_A09_SCORE_NOT_ELIGIBLE")
        result = {"score": score, "alert_authorized": False}
        result.update(
            _optional(
                value,
                (
                    "state",
                    "method",
                    "version",
                    "requires_human_review",
                    "reason",
                    "limitations",
                ),
            )
        )
        return result

    def overview(self) -> dict[str, Any]:
        origin = self._reopen()
        items = []
        redacted = 0
        for query_id, row in self._rows(origin):
            identity = row["identity"]
            is_redacted = row.get("content_redacted") is not False
            redacted += int(is_redacted)
            item = {
                "query_identity": query_id,
                "document_id": identity.get("document_id", row.get("document_id")),
                "document_version": identity.get("document_version", row.get("document_version")),
                "status": row.get("status"),
                "provenance": row.get("provenance"),
                "content_redacted": is_redacted,
                "classification": _optional(
                    row.get("agents", {}).get("classification", {}), ("status",)
                ),
                "a09": self._a09(row),
            }
            classification = row.get("agents", {}).get("classification", {}).get("result")
            if isinstance(classification, dict):
                item["classification"].update(
                    _optional(classification, ("decision", "label", "reason_code"))
                )
            if not isinstance(item["document_id"], str) or not isinstance(
                item["document_version"], str
            ):
                raise ContractError("S50_DOCUMENT_IDENTITY_INVALID")
            items.append(item)
        return {
            "presentation_version": PRESENTATION_VERSION,
            "presentation_sha256": fingerprint(implementation()),
            "source_kind": self.kind,
            "source_schema": origin["schema"],
            "query_identity": None,
            "batch": {
                "batch_id": origin["batch_id"],
                "plan_sha256": origin["plan_sha256"],
                "provenance": origin["provenance"],
                "real_generation_calls": origin["real_generation_calls"],
                "scientific_evaluation": origin["scientific_evaluation"],
                "projection_access": origin["projection_access"],
                "counts": _copy(origin["counts"]),
                "documents": len(items),
                "redacted_documents": redacted,
                "alert_authorized": False,
            },
            "items": items,
        }

    def document(self, query_identity: str) -> dict[str, Any]:
        if _IDENTITY.fullmatch(query_identity) is None:
            raise ContractError("S50_QUERY_ID_INVALID")
        origin = self._reopen()
        match = next((row for key, row in self._rows(origin) if key == query_identity), None)
        if match is None:
            raise ContractError("S50_DOCUMENT_NOT_FOUND")
        row = match
        identity = _copy(row["identity"])
        identity.update(
            _optional(
                row,
                (
                    "document_id",
                    "document_version",
                    "source_id",
                    "collected_at",
                    "published_at_raw",
                    "event_date",
                    "language",
                    "origin",
                    "content_scope",
                ),
            )
        )
        redacted = row.get("content_redacted") is not False
        agents: dict[str, Any] = {}
        evidence: list[dict[str, Any]] = []
        raw_agents = row.get("agents", {})
        for name in ("classification", "extraction", "summarization"):
            agents[name], found = _agent(name, raw_agents.get(name, {}), redacted)
            for candidate in found:
                candidate["evidence_id"] = fingerprint(
                    {"query_identity": query_identity, "evidence": candidate}
                )
            evidence.extend(found)
        normalization = None if redacted else _copy(row.get("normalization"))
        result = {
            "presentation_version": PRESENTATION_VERSION,
            "presentation_sha256": fingerprint(implementation()),
            "source_kind": self.kind,
            "source_schema": origin["schema"],
            "query_identity": query_identity,
            "batch": {"batch_id": origin["batch_id"], "plan_sha256": origin["plan_sha256"]},
            "document": {
                "identity": identity,
                "processing": {
                    "status": row.get("status"),
                    "error": _error(row.get("error")),
                    **_optional(row, ("route", "category", "decision")),
                    "agents": agents,
                    "normalization": normalization,
                    "a09": self._a09(row),
                },
                "evidence": evidence,
                "rag": _rag(row),
                "validity": {
                    "provenance": row.get("provenance", origin["provenance"]),
                    "real_generation_calls": origin["real_generation_calls"],
                    "scientific_evaluation": origin["scientific_evaluation"],
                    "content_redacted": redacted,
                    "alert_authorized": False,
                    "contract_validated": True,
                },
                "limitations": [
                    "Consulta somente leitura de resultado persistido.",
                    "Validade contratual não constitui validação científica.",
                    "A09 é consultivo e não autoriza alertas.",
                ],
            },
        }
        return result
