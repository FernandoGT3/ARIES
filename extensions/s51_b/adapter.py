"""Adaptador mínimo do corpus S51 congelado para o Protocolo A exploratório.

O módulo consome PreparedDocuments já congelados. Ele nunca prepara novamente o
documento, não cria referência científica e não possui transporte generativo.
"""

from __future__ import annotations

from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from time import perf_counter
from typing import Any, Callable

from s37_gcp.config import Settings
from s39_p.storage import create, hashes, save, unseal
from s51_a.corpus import reopen as reopen_corpus

from aries.classification import RuleBaselineClassifier
from aries.classification.contracts import (
    ClassificationResult,
    Decision,
    Label,
    instant_from_json,
    object_fields,
)
from aries.contracts import ContractError
from aries.extraction.contracts import ExtractionResult
from aries.extraction.rules import RuleExtractor
from aries.extraction.workflow import file_hash
from aries.preprocessing import PreparedDocument
from aries.preprocessing.contracts import fingerprint
from aries.summarization.baseline import ExtractiveBaseline
from aries.summarization.contracts import SummaryResult

AUTHORIZATION_SCHEMA = "s51-protocol-a-local-processing-authorization-v1"
RESULT_SCHEMA = "s51-protocol-a-deterministic-results-v1"
RECEIPT_SCHEMA = "s51-protocol-a-deterministic-receipt-v1"
LLM_PREFLIGHT_SCHEMA = "s51-protocol-a-gpt-oss-preflight-v1"
PURPOSE = "S51_PROTOCOL_A_EXPLORATORY_LOCAL_PRIVATE"
OPERATIONS = ["PROCESS_LOCAL_DETERMINISTIC", "STORE_PRIVATE_RESULTS"]
FORBIDDEN_OPERATIONS = {
    "PROCESS_LOCAL_LLM",
    "EMBED_LOCAL",
    "INDEX_LOCAL",
    "RAG",
    "TRANSMIT_EXTERNAL",
    "GCP",
    "LIVE",
    "PUBLISH_OR_REDISTRIBUTE",
}
STAGES = ("A05", "A06", "A08")


class BatchAttemptLedger:
    """Controle prospectivo em memória; persistência deve preceder futura chamada."""

    maximum = 69

    def __init__(self) -> None:
        self.claimed: set[tuple[str, str]] = set()

    def claim(self, candidate_id: str, agent: str) -> dict[str, Any]:
        if not candidate_id or agent not in STAGES:
            raise ContractError("S51_ATTEMPT_IDENTITY_INVALID")
        key = (candidate_id, agent)
        if key in self.claimed:
            raise ContractError("S51_ATTEMPT_ALREADY_CLAIMED")
        if len(self.claimed) >= self.maximum:
            raise ContractError("S51_BATCH_CALL_LIMIT")
        self.claimed.add(key)
        return {
            "schema": "s51-protocol-a-attempt-claim-v1",
            "candidate_id": candidate_id,
            "agent": agent,
            "ordinal": len(self.claimed),
            "maximum": self.maximum,
            "retry": 0,
        }


def implementation() -> dict[str, str]:
    """Identidade pequena do adaptador e dos componentes reutilizados."""
    root = Path(__file__).resolve().parents[2]
    paths = [
        *Path(__file__).parent.glob("*.py"),
        root / "extensions/s51_a/corpus.py",
        root / "src/aries/classification/baseline.py",
        root / "src/aries/classification/contracts.py",
        root / "src/aries/extraction/rules.py",
        root / "src/aries/extraction/contracts.py",
        root / "src/aries/summarization/baseline.py",
        root / "src/aries/summarization/contracts.py",
        root / "extensions/s49/protocol.py",
        root / "extensions/s49/token_preflight.py",
        root / "extensions/s49/generative_tokens.py",
    ]
    return {str(path.relative_to(root)): file_hash(path) for path in sorted(paths)}


def _selected(corpus: dict[str, Any]) -> list[dict[str, Any]]:
    rows = {row["candidate"]["example_id"]: row for row in corpus["request"]["candidates"]}
    try:
        selected = [rows[example_id] for example_id in corpus["report"]["selected"]]
    except KeyError as error:
        raise ContractError("S51_SELECTED_IDENTITY_MISSING") from error
    if len(selected) != 23 or len({row["candidate"]["example_id"] for row in selected}) != 23:
        raise ContractError("S51_SELECTED_SET_INVALID")
    return selected


def document_scope(corpus: dict[str, Any]) -> list[dict[str, Any]]:
    result = []
    for row in _selected(corpus):
        document = PreparedDocument.from_mapping(row["prepared"])
        result.append(
            {
                "candidate_id": row["candidate"]["example_id"],
                "document_id": document.source_document_id,
                "document_version": document.source_document_version,
                "prepared_sha256": document.output_sha256,
                "content_sha256": document.content_sha256,
                "fields": row["fields"],
                "valid_until": row["valid_until"],
            }
        )
    return result


def validate_processing_authorization(
    corpus: dict[str, Any], authorization: dict[str, Any], now: datetime
) -> None:
    object_fields(
        authorization,
        {
            "schema",
            "kind",
            "approved_by",
            "reference",
            "received_at",
            "expires_at",
            "revoked",
            "purpose",
            "corpus_sha256",
            "request_sha256",
            "report_sha256",
            "operations",
            "allow_process_local_deterministic",
            "allow_store_private_results",
            "allow_process_local_llm",
            "external_destinations",
            "document_scope",
            "provenance",
        },
    )
    if any(
        not isinstance(authorization[key], str) or not authorization[key].strip()
        for key in ("approved_by", "reference", "provenance")
    ):
        raise ContractError("S51_PROCESSING_AUTHORIZATION_IDENTITY_INVALID")
    issued = instant_from_json(authorization["received_at"])
    expires = instant_from_json(authorization["expires_at"])
    if (
        authorization["schema"] != AUTHORIZATION_SCHEMA
        or authorization["kind"] != "HUMAN_DECISION"
        or authorization["purpose"] != PURPOSE
        or authorization["revoked"] is not False
        or authorization["operations"] != OPERATIONS
        or set(authorization["operations"]) & FORBIDDEN_OPERATIONS
        or authorization["allow_process_local_deterministic"] is not True
        or authorization["allow_store_private_results"] is not True
        or authorization["allow_process_local_llm"] is not False
        or authorization["external_destinations"] != []
        or issued > now
        or expires <= now
        or expires <= issued
        or authorization["corpus_sha256"] != fingerprint(corpus)
        or authorization["request_sha256"] != fingerprint(corpus["request"])
        or authorization["report_sha256"] != fingerprint(corpus["report"])
        or authorization["document_scope"] != document_scope(corpus)
    ):
        raise ContractError("S51_PROCESSING_NOT_AUTHORIZED")
    for row in _selected(corpus):
        candidate = row["candidate"]
        document = PreparedDocument.from_mapping(row["prepared"])
        if (
            row["revoked"] is not False
            or instant_from_json(row["valid_until"]) <= now
            or candidate.get("rights") is None
            or candidate["rights"].get("may_store_internal") is not True
            or candidate["rights"].get("may_display_internal") is not True
            or not {
                field for field in ("normalized_title", "prepared_text") if getattr(document, field)
            }
            <= set(row["fields"])
        ):
            raise ContractError("S51_DOCUMENT_PROCESSING_RIGHTS_INVALID")


def _stage(status: str, result: dict[str, Any] | None, reason: str | None) -> dict[str, Any]:
    if status not in {"SUCCEEDED", "ABSTAINED", "OPERATIONAL_ERROR", "SKIPPED"}:
        raise ContractError("S51_STAGE_STATE_INVALID")
    return {"status": status, "reason": reason, "result": result}


def _run_document(
    row: dict[str, Any], rank: int, observed_at: datetime, *, fault: str | None = None
) -> dict[str, Any]:
    document = PreparedDocument.from_mapping(row["prepared"])
    stages = {name: _stage("SKIPPED", None, "UPSTREAM_NOT_REACHED") for name in STAGES}
    durations: dict[str, float | None] = {name: None for name in STAGES}
    classification: ClassificationResult | None = None
    extraction: ExtractionResult | None = None
    for name in STAGES:
        clock = perf_counter()
        try:
            if fault == name:
                raise ContractError("S51_TEST_FAULT")
            if name == "A05":
                classification = RuleBaselineClassifier(now=lambda: observed_at).classify(document)
                classification.validate(document)
                status = (
                    "ABSTAINED" if classification.decision == Decision.ABSTAINED else "SUCCEEDED"
                )
                stages[name] = _stage(status, classification.to_mapping(), None)
                if (
                    classification.decision != Decision.CLASSIFIED
                    or classification.label != Label.RELEVANT
                ):
                    stages["A06"] = _stage("SKIPPED", None, "A05_DID_NOT_FORWARD_RELEVANT")
                    stages["A08"] = _stage("SKIPPED", None, "A05_DID_NOT_FORWARD_RELEVANT")
                    break
            elif name == "A06":
                assert classification is not None
                extraction = RuleExtractor().extract(document, classification)
                extraction.validate(document, classification)
                stages[name] = _stage("SUCCEEDED", extraction.to_mapping(), None)
            else:
                assert classification is not None and extraction is not None
                summary = ExtractiveBaseline().summarize(
                    document, classification, extraction, authorized=True
                )
                summary.validate(document, classification, extraction, authorized=True)
                stages[name] = _stage("SUCCEEDED", summary.to_mapping(), None)
        except Exception as error:
            stages[name] = _stage("OPERATIONAL_ERROR", None, type(error).__name__)
            for successor in STAGES[STAGES.index(name) + 1 :]:
                stages[successor] = _stage("SKIPPED", None, "UPSTREAM_OPERATIONAL_ERROR")
            break
        finally:
            durations[name] = perf_counter() - clock
    return {
        "rank": rank,
        "candidate_id": row["candidate"]["example_id"],
        "category": row["category"],
        "document_id": document.source_document_id,
        "document_version": document.source_document_version,
        "prepared_id": document.prepared_id,
        "prepared_sha256": document.output_sha256,
        "content_sha256": document.content_sha256,
        "provenance": "DETERMINISTIC_RULE_BASELINE",
        "stages": stages,
        "duration_seconds": durations,
    }


def _validate_row(row: dict[str, Any], source: dict[str, Any]) -> None:
    if (
        set(row)
        != {
            "rank",
            "candidate_id",
            "category",
            "document_id",
            "document_version",
            "prepared_id",
            "prepared_sha256",
            "content_sha256",
            "provenance",
            "stages",
            "duration_seconds",
        }
        or row["provenance"] != "DETERMINISTIC_RULE_BASELINE"
    ):
        raise ContractError("S51_RESULT_IDENTITY_INVALID")
    document = PreparedDocument.from_mapping(source["prepared"])
    expected = {
        "candidate_id": source["candidate"]["example_id"],
        "category": source["category"],
        "document_id": document.source_document_id,
        "document_version": document.source_document_version,
        "prepared_id": document.prepared_id,
        "prepared_sha256": document.output_sha256,
        "content_sha256": document.content_sha256,
    }
    if any(row[key] != value for key, value in expected.items()) or set(row["stages"]) != set(
        STAGES
    ):
        raise ContractError("S51_RESULT_BINDING_INVALID")
    a05, a06, a08 = (row["stages"][name] for name in STAGES)
    for stage in (a05, a06, a08):
        object_fields(stage, {"status", "reason", "result"})
    if a05["status"] in {"SUCCEEDED", "ABSTAINED"}:
        classification = ClassificationResult.from_mapping(a05["result"])
        classification.validate(document)
        if a05["status"] == "ABSTAINED" and classification.decision != Decision.ABSTAINED:
            raise ContractError("S51_ABSTENTION_MISMATCH")
    elif a05["status"] == "OPERATIONAL_ERROR":
        if any(stage["status"] != "SKIPPED" for stage in (a06, a08)):
            raise ContractError("S51_FAILURE_ROUTING_INVALID")
        return
    else:
        raise ContractError("S51_A05_STATE_INVALID")
    if classification.decision != Decision.CLASSIFIED or classification.label != Label.RELEVANT:
        if a06["status"] != "SKIPPED" or a08["status"] != "SKIPPED":
            raise ContractError("S51_NEGATIVE_ROUTING_INVALID")
        return
    if a06["status"] == "OPERATIONAL_ERROR":
        if a08["status"] != "SKIPPED":
            raise ContractError("S51_FAILURE_ROUTING_INVALID")
        return
    if a06["status"] != "SUCCEEDED":
        raise ContractError("S51_A06_STATE_INVALID")
    extraction = ExtractionResult.from_mapping(a06["result"])
    extraction.validate(document, classification)
    if a08["status"] == "OPERATIONAL_ERROR":
        return
    if a08["status"] != "SUCCEEDED":
        raise ContractError("S51_A08_STATE_INVALID")
    summary = SummaryResult.from_mapping(a08["result"])
    summary.validate(document, classification, extraction, authorized=True)


def _summary(rows: list[dict[str, Any]]) -> dict[str, Any]:
    states = {name: Counter(row["stages"][name]["status"] for row in rows) for name in STAGES}
    labels: Counter[str] = Counter()
    mentions = events = summary_spans = 0
    for row in rows:
        a05, a06, a08 = (row["stages"][name] for name in STAGES)
        if a05["result"] is not None:
            labels[a05["result"]["label"] or "abstained"] += 1
        if a06["result"] is not None:
            mentions += len(a06["result"]["mentions"])
            events += len(a06["result"]["events"])
        if a08["result"] is not None:
            summary_spans += len(a08["result"]["evidence"])
    return {
        "documents": len(rows),
        "stage_denominators": {name: dict(states[name]) for name in STAGES},
        "classification_labels": dict(labels),
        "mentions": mentions,
        "candidate_events": events,
        "summary_evidence_spans": summary_spans,
        "retry": 0,
        "fallback": False,
        "scientific_evaluation": "NOT_PERFORMED",
        "metrics": None,
    }


def execute_deterministic(
    corpus_directory: Path,
    expected_corpus_sha256: str,
    authorization: dict[str, Any],
    output: Path,
    *,
    clock: Callable[[], datetime] = lambda: datetime.now(timezone.utc),
) -> dict[str, Any]:
    """Executa uma vez; diretório existente nunca é retomado ou sobrescrito."""
    corpus = reopen_corpus(corpus_directory)
    if fingerprint(corpus) != expected_corpus_sha256:
        raise ContractError("S51_CORPUS_IDENTITY_MISMATCH")
    observed_at = clock()
    validate_processing_authorization(corpus, authorization, observed_at)
    selected = _selected(corpus)
    create(output, (corpus_directory,))
    save(output / "authorization.json", authorization)
    plan = {
        "schema": "s51-protocol-a-deterministic-plan-v1",
        "corpus_path": str(corpus_directory.resolve()),
        "corpus_sha256": expected_corpus_sha256,
        "authorization_sha256": fingerprint(authorization),
        "method": {
            "A05": [RuleBaselineClassifier.classifier_id, RuleBaselineClassifier.version],
            "A06": [RuleExtractor.method, RuleExtractor.version],
            "A08": [ExtractiveBaseline.method, ExtractiveBaseline.version],
        },
        "document_order": [row["candidate"]["example_id"] for row in selected],
        "retry": 0,
        "fallback": False,
        "external_destinations": [],
    }
    save(output / "plan.json", plan)
    rows = [_run_document(row, rank, observed_at) for rank, row in enumerate(selected, 1)]
    for result, source in zip(rows, selected, strict=True):
        _validate_row(result, source)
    result = {
        "schema": RESULT_SCHEMA,
        "observed_at_utc": observed_at.isoformat(),
        "corpus_sha256": expected_corpus_sha256,
        "plan_sha256": fingerprint(plan),
        "authorization_sha256": fingerprint(authorization),
        "rows": rows,
        "summary": _summary(rows),
        "alert_authorized": False,
        "gold_reference": False,
    }
    save(output / "results.json", result)
    receipt = {
        "schema": RECEIPT_SCHEMA,
        "complete": True,
        "producer": implementation(),
        "producer_sha256": fingerprint(implementation()),
        "files": hashes(output, ("authorization.json", "plan.json", "results.json")),
    }
    save(output / "receipt.json", receipt)
    return reopen_deterministic(output)


def reopen_deterministic(output: Path) -> dict[str, Any]:
    authorization = unseal(output / "authorization.json")
    plan = unseal(output / "plan.json")
    result = unseal(output / "results.json")
    receipt = unseal(output / "receipt.json")
    object_fields(receipt, {"schema", "complete", "producer", "producer_sha256", "files"})
    if (
        receipt["schema"] != RECEIPT_SCHEMA
        or receipt["complete"] is not True
        or receipt["producer_sha256"] != fingerprint(receipt["producer"])
        or receipt["producer"] != implementation()
        or receipt["files"] != hashes(output, ("authorization.json", "plan.json", "results.json"))
        or result["schema"] != RESULT_SCHEMA
        or result["plan_sha256"] != fingerprint(plan)
        or result["authorization_sha256"] != fingerprint(authorization)
        or plan["authorization_sha256"] != fingerprint(authorization)
    ):
        raise ContractError("S51_RESULT_PACKAGE_INTEGRITY")
    corpus = reopen_corpus(Path(plan["corpus_path"]))
    observed_at = instant_from_json(result["observed_at_utc"])
    validate_processing_authorization(corpus, authorization, observed_at)
    if (
        fingerprint(corpus) != plan["corpus_sha256"]
        or result["corpus_sha256"] != plan["corpus_sha256"]
    ):
        raise ContractError("S51_RESULT_CORPUS_MISMATCH")
    selected = _selected(corpus)
    if len(result["rows"]) != len(selected) or plan["document_order"] != [
        row["candidate"]["example_id"] for row in selected
    ]:
        raise ContractError("S51_RESULT_SET_INVALID")
    for row, source in zip(result["rows"], selected, strict=True):
        _validate_row(row, source)
    if result["summary"] != _summary(result["rows"]):
        raise ContractError("S51_RESULT_SUMMARY_MISMATCH")
    return {"authorization": authorization, "plan": plan, "results": result, "receipt": receipt}


def prepare_llm_preflight(
    corpus_directory: Path,
    expected_corpus_sha256: str,
    runtime: Path,
    model: Path,
) -> dict[str, Any]:
    """Conta A05 exatamente e limita A06/A08 desconhecidos sem gerar ou transmitir."""
    from s49.generative_tokens import LlamaCppTokenCounter
    from s49.protocol import configuration, http_payload, request
    from s49.token_preflight import Preflight, contract

    corpus = reopen_corpus(corpus_directory)
    if fingerprint(corpus) != expected_corpus_sha256:
        raise ContractError("S51_CORPUS_IDENTITY_MISMATCH")
    counter = LlamaCppTokenCounter(runtime, model)
    specification = contract(counter.identity, exact=True)
    preflight = Preflight(specification, counter)
    preflight.operational()
    a05 = []
    total = 0
    for rank, row in enumerate(_selected(corpus), 1):
        document = PreparedDocument.from_mapping(row["prepared"])
        req = request("classification", document, {"chunks": []}, {})
        payload = http_payload(req, document)
        evidence = preflight.check(payload, total)
        total += evidence["prompt_tokens"]
        a05.append(
            {
                "rank": rank,
                "candidate_id": row["candidate"]["example_id"],
                "payload_sha256": evidence["payload_sha256"],
                "prompt_tokens": evidence["prompt_tokens"],
                "output_reserve_tokens": evidence["output_reserve_tokens"],
                "counter_evidence": evidence["counter_evidence"],
            }
        )
    possible_future_calls = 46
    maximum_future_input_per_call = (
        specification["context_tokens"] - specification["max_output_tokens"]
    )
    output_reserve = 69 * specification["max_output_tokens"]
    settings = Settings()
    return {
        "schema": LLM_PREFLIGHT_SCHEMA,
        "status": "A05_EXACT_PASS_A06_A08_RECOUNT_REQUIRED",
        "corpus_sha256": expected_corpus_sha256,
        "configuration": configuration(),
        "token_contract": specification,
        "endpoint": {
            "url": settings.endpoint,
            "loopback_syntax_valid": settings.endpoint == "http://127.0.0.1:8080",
            "external_destinations": [],
            "runtime_process_verified": False,
            "reason": "NO_GENERATIVE_RUNTIME_STARTED_OR_PROBED_BY_THIS_PREFLIGHT",
        },
        "limits": {
            "documents": 23,
            "maximum_calls": 69,
            "attempts_per_agent_document": 1,
            "retry": 0,
            "fallback": False,
            "rag": False,
        },
        "a05_exact": a05,
        "budget": {
            "a05_exact_input_tokens": total,
            "a06_a08_future_calls_maximum": possible_future_calls,
            "a06_a08_input_tokens_each_ceiling": maximum_future_input_per_call,
            "aggregate_input_token_ceiling": total
            + possible_future_calls * maximum_future_input_per_call,
            "aggregate_output_reserve_tokens": output_reserve,
            "aggregate_total_token_ceiling": total
            + possible_future_calls * maximum_future_input_per_call
            + output_reserve,
            "future_payloads_fabricated": False,
            "future_recount_required": True,
        },
        "model_execution": False,
        "network_requests": 0,
        "processing_authorization": False,
    }
