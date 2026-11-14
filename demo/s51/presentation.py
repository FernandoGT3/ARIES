"""S51 — projeção read-only da condição experimental C0 sobre o corpus E23.

A projeção reabre, a cada consulta, o pacote C0 pelo validador canônico
``s51_b.adapter.reopen_deterministic`` e o corpus congelado por
``s51_a.corpus.reopen``. Depois aplica, no instante da consulta, os direitos de
exibição registrados por documento e devolve somente uma allowlist. Nenhum
agente, classificador, extrator, sumarizador, grafo, índice, embedding, LLM ou
transporte é chamado; nada é persistido.
"""

from __future__ import annotations

import importlib
import json
import re
from collections import Counter
from datetime import datetime, timezone
from hashlib import sha256
from pathlib import Path
from typing import Any, Callable

from aries.classification.contracts import instant_from_json
from aries.contracts import ContractError
from aries.preprocessing.contracts import fingerprint

PRESENTATION_VERSION = "s51-experiment-presentation-v1"
#: Condições reconhecidas pelo portal. C1-v3 está em desenvolvimento e não tem
#: resultados nem adaptador; a C1-v1 encerrada no rank 1 não é servida.
KNOWN_CONDITIONS = ("C0", "C1-v2", "C1-v3")
SERVED_CONDITIONS = ("C0", "C1-v2")
C0_METHOD = "RULE_BASELINE"
C0_PROVENANCE = "DETERMINISTIC_RULE_BASELINE"
CORPUS_SCHEMA = "s51-prospective-corpus-v2"
RESULT_SCHEMA = "s51-protocol-a-deterministic-results-v1"
#: Finalidade dos direitos por documento; exibição só nessa finalidade.
DISPLAY_PURPOSE = "S51_PROTOCOL_A_INTERNAL_REVIEW"
FIELDS = ("normalized_title", "prepared_text")
STAGES = ("A05", "A06", "A08")
_IDENTITY = re.compile(r"[0-9a-f]{64}")
_CODE = re.compile(r"[A-Z][A-Z0-9_]{0,79}")
LIMITATIONS = (
    "Consulta somente leitura de resultados C0 persistidos; nenhuma análise é executada.",
    "Contagens são denominadores operacionais, não métricas científicas: não há gold, "
    "accuracy, precision, recall ou F1.",
    "Eventos candidatos são textuais e não confirmados; ausência de eventos não comprova "
    "ausência epidemiológica.",
    "A condição C0 não executou RAG, A09, feedback ou alertas.",
    "Revogação é conferida apenas pelos registros selados nos pacotes; não há registro "
    "externo de revogação.",
    "Exibição restrita à revisão acadêmica local, privada e não comercial; redistribuição "
    "não autorizada.",
)


def implementation() -> dict[str, Any]:
    """Identidade do código de projeção, independente dos pacotes privados."""
    root = Path(__file__).resolve().parents[2]
    return {
        "schema": "s51-presentation-software-v1",
        "files": {
            str(path.relative_to(root)): sha256(path.read_bytes()).hexdigest()
            for path in sorted(Path(__file__).parent.glob("*.py"))
        },
    }


def _copy(value: Any) -> Any:
    try:
        return json.loads(json.dumps(value))
    except (TypeError, ValueError) as error:
        raise ContractError("S51_PRESENTATION_VALUE_INVALID") from error


def _pick(source: dict[str, Any], names: tuple[str, ...]) -> dict[str, Any]:
    return {name: _copy(source[name]) for name in names if name in source}


def _code(value: Any) -> str | None:
    if value is None:
        return None
    return value if isinstance(value, str) and _CODE.fullmatch(value) else "UNSPECIFIED"


def _checked(path: Path) -> Path:
    """Diretório definido pelo operador; nunca derivado de parâmetro HTTP."""
    if path.is_symlink() or any(part == ".." for part in path.parts):
        raise ContractError("S51_PATH_INVALID")
    resolved = path.resolve(strict=False)
    if resolved != path.absolute():
        raise ContractError("S51_PATH_INVALID")
    return resolved


def _query_identity(binding: dict[str, Any]) -> str:
    """Identidade opaca de consulta: condição, corpus, execução, posição e documento."""
    return str(fingerprint(binding))


def display_state(row: dict[str, Any], now: datetime) -> tuple[str, str | None]:
    """Direito de exibição interna do documento no instante da consulta.

    Reutiliza o contrato canônico ``CandidateExample``/``RightsRecord``; um valor
    desconhecido nunca vira permissão.
    """
    from aries.annotation.contracts import CandidateExample

    candidate = CandidateExample.from_mapping(row["candidate"])
    rights = candidate.rights
    if type(row.get("revoked")) is not bool or row["revoked"]:
        return "REDACTED", "RIGHTS_REVOKED"
    if instant_from_json(row["valid_until"]) <= now:
        return "REDACTED", "RIGHTS_EXPIRED"
    if row.get("purpose") != DISPLAY_PURPOSE:
        return "REDACTED", "PURPOSE_INCOMPATIBLE"
    if rights is None or not rights.internal_allowed:
        return "REDACTED", "DISPLAY_NOT_GRANTED"
    if candidate.governance_status not in {"allowed_internal", "redistributable"}:
        return "REDACTED", "GOVERNANCE_INCOMPATIBLE"
    return "DISPLAYABLE", None


class _Evidence:
    """Monta evidências literais conferindo texto e offsets contra o campo exibível."""

    def __init__(self, query_identity: str, document: Any, fields: tuple[str, ...]) -> None:
        self.query_identity = query_identity
        self.document = document
        self.fields = fields
        self.items: list[dict[str, Any]] = []

    def add(self, stage: str, kind: str, span: Any, extra: dict[str, Any]) -> str:
        if not isinstance(span, dict) or set(span) != {"field", "start", "end"}:
            raise ContractError("S51_EVIDENCE_SPAN_INVALID")
        field, start, end = span["field"], span["start"], span["end"]
        if field not in FIELDS or type(start) is not int or type(end) is not int:
            raise ContractError("S51_EVIDENCE_SPAN_INVALID")
        source = getattr(self.document, field) or ""
        if not 0 <= start < end <= len(source):
            raise ContractError("S51_EVIDENCE_SPAN_INVALID")
        literal = source[start:end]
        if "text" in extra and extra["text"] != literal:
            raise ContractError("S51_EVIDENCE_TEXT_MISMATCH")
        ordinal = len(self.items)
        item: dict[str, Any] = {
            "stage": stage,
            "kind": kind,
            "ordinal": ordinal,
            "span": {"field": field, "start": start, "end": end},
            **{k: v for k, v in extra.items() if k != "text"},
        }
        # Identidade de apresentação para seleção na UI; não é evidence_id científico.
        item["evidence_id"] = fingerprint({"query_identity": self.query_identity, "evidence": item})
        item["text"] = literal if field in self.fields else None
        self.items.append(item)
        return str(item["evidence_id"])


class C0Presentation:
    """Reabre o pacote C0 a cada consulta e projeta somente campos permitidos."""

    condition = "C0"

    def __init__(
        self,
        results: Path,
        corpus: Path,
        corpus_sha256: str,
        *,
        clock: Callable[[], datetime] | None = None,
    ) -> None:
        if not isinstance(corpus_sha256, str) or _IDENTITY.fullmatch(corpus_sha256) is None:
            raise ContractError("S51_CORPUS_IDENTITY_INVALID")
        self.results = _checked(results)
        self.corpus = _checked(corpus)
        self.expected = corpus_sha256
        self.clock = clock or (lambda: datetime.now(timezone.utc))

    # -- reabertura canônica -------------------------------------------------
    def _reopen(self) -> dict[str, Any]:
        adapter = importlib.import_module("s51_b.adapter")
        corpus_module = importlib.import_module("s51_a.corpus")
        package = adapter.reopen_deterministic(self.results)
        plan, results = package["plan"], package["results"]
        authorization, receipt = package["authorization"], package["receipt"]
        if _checked(Path(plan["corpus_path"])) != self.corpus:
            raise ContractError("S51_CORPUS_PATH_MISMATCH")
        corpus = corpus_module.reopen(self.corpus)
        corpus_sha256 = fingerprint(corpus)
        if (
            corpus_sha256 != self.expected
            or plan["corpus_sha256"] != self.expected
            or results["corpus_sha256"] != self.expected
        ):
            raise ContractError("S51_CORPUS_IDENTITY_MISMATCH")
        if corpus["schema"] != CORPUS_SCHEMA or results["schema"] != RESULT_SCHEMA:
            raise ContractError("S51_SCHEMA_UNSUPPORTED")
        if (
            results["alert_authorized"] is not False
            or results["gold_reference"] is not False
            or results["summary"].get("metrics") is not None
            or results["summary"].get("scientific_evaluation") != "NOT_PERFORMED"
        ):
            raise ContractError("S51_SCIENTIFIC_STATE_INVALID")
        now = self.clock()
        # A autorização de armazenamento dos resultados precisa continuar ativa.
        if (
            authorization["revoked"] is not False
            or instant_from_json(authorization["expires_at"]) <= now
        ):
            raise ContractError("S51_RESULT_AUTHORIZATION_INACTIVE")
        candidates = {
            row["candidate"]["example_id"]: row for row in corpus["request"]["candidates"]
        }
        selected = [candidates[example_id] for example_id in corpus["report"]["selected"]]
        if [row["candidate"]["example_id"] for row in selected] != plan["document_order"] or len(
            selected
        ) != len(results["rows"]):
            raise ContractError("S51_RESULT_SET_INVALID")
        rows = []
        seen: set[str] = set()
        for result_row, source in zip(results["rows"], selected, strict=True):
            if result_row["candidate_id"] != source["candidate"]["example_id"]:
                raise ContractError("S51_RESULT_BINDING_INVALID")
            identity = _query_identity(
                {
                    "presentation": PRESENTATION_VERSION,
                    "condition": self.condition,
                    "corpus_sha256": corpus_sha256,
                    "plan_sha256": results["plan_sha256"],
                    "rank": result_row["rank"],
                    "candidate_id": result_row["candidate_id"],
                    "document_id": result_row["document_id"],
                    "document_version": result_row["document_version"],
                    "prepared_sha256": result_row["prepared_sha256"],
                }
            )
            if identity in seen:
                raise ContractError("S51_DUPLICATE_IDENTITY")
            seen.add(identity)
            state, reason = display_state(source, now)
            rows.append((identity, result_row, source, state, reason))
        return {
            "corpus": corpus,
            "corpus_sha256": corpus_sha256,
            "plan": plan,
            "results": results,
            "receipt": receipt,
            "rows": rows,
        }

    # -- projeções -----------------------------------------------------------
    def _envelope(self, origin: dict[str, Any], query_identity: str | None) -> dict[str, Any]:
        return {
            "presentation_version": PRESENTATION_VERSION,
            "presentation_sha256": fingerprint(implementation()),
            "condition": self.condition,
            "condition_method": C0_METHOD,
            "query_identity": query_identity,
            "corpus_sha256": origin["corpus_sha256"],
            "plan_sha256": origin["results"]["plan_sha256"],
        }

    @staticmethod
    def _stage_overview(row: dict[str, Any], displayable: bool) -> dict[str, Any]:
        stages: dict[str, Any] = {}
        for name in STAGES:
            stage = row["stages"][name]
            view: dict[str, Any] = {"status": stage["status"]}
            result = stage["result"]
            if displayable and isinstance(result, dict):
                if name == "A05":
                    view.update(_pick(result, ("decision", "label", "reason_code")))
                elif name == "A06":
                    view["mentions"] = len(result["mentions"])
                    view["events"] = len(result["events"])
                else:
                    view["summary_spans"] = len(result["evidence"])
            stages[name] = view
        return stages

    def overview(self) -> dict[str, Any]:
        origin = self._reopen()
        corpus, results = origin["corpus"], origin["results"]
        items = []
        categories: Counter[str] = Counter()
        for identity, row, source, state, reason in origin["rows"]:
            displayable = state == "DISPLAYABLE"
            categories[row["category"]] += 1
            title = source["prepared"].get("normalized_title")
            items.append(
                {
                    "query_identity": identity,
                    "rank": row["rank"],
                    "candidate_id": row["candidate_id"],
                    "document_id": row["document_id"],
                    "document_version": row["document_version"],
                    "category": row["category"],
                    "source_id": source["raw"]["source_id"],
                    "display_state": state,
                    "display_reason": reason,
                    "title": title
                    if displayable and "normalized_title" in source["fields"]
                    else None,
                    "stages": self._stage_overview(row, displayable),
                }
            )
        displayable_count = sum(item["display_state"] == "DISPLAYABLE" for item in items)
        return {
            **self._envelope(origin, None),
            "corpus": {
                "corpus_sha256": origin["corpus_sha256"],
                "schema": corpus["schema"],
                "selection_policy": corpus["request"]["policy"]["version"],
                "frozen_at": corpus["frozen_at"],
                "documents": len(items),
                "categories": dict(sorted(categories.items())),
            },
            "execution": {
                "results_schema": results["schema"],
                "observed_at_utc": results["observed_at_utc"],
                "results_sha256": fingerprint(results),
                "producer_sha256": origin["receipt"]["producer_sha256"],
                "provenance": C0_PROVENANCE,
                "methods": _copy(origin["plan"]["method"]),
                "retry": origin["plan"]["retry"],
                "fallback": origin["plan"]["fallback"],
                "external_destinations": len(origin["plan"]["external_destinations"]),
            },
            "summary": _copy(results["summary"]),
            "availability": {
                "documents": len(items),
                "displayable": displayable_count,
                "redacted": len(items) - displayable_count,
            },
            "validity": self._validity(results),
            "items": items,
            "limitations": list(LIMITATIONS),
        }

    @staticmethod
    def _validity(results: dict[str, Any]) -> dict[str, Any]:
        return {
            "provenance": C0_PROVENANCE,
            "scientific_evaluation": results["summary"]["scientific_evaluation"],
            "metrics": None,
            "gold_reference": False,
            "alert_authorized": False,
            "rag": "NOT_EXECUTED",
            "a09": "NOT_PART_OF_CONDITION",
            "feedback": "NOT_AUTHORIZED",
            "contract_validated": True,
        }

    def document(self, query_identity: str) -> dict[str, Any] | None:
        """Detalhe permitido, ou ``None`` quando a identidade não pertence à condição."""
        if _IDENTITY.fullmatch(query_identity) is None:
            raise ContractError("S51_QUERY_ID_INVALID")
        from aries.preprocessing import PreparedDocument

        origin = self._reopen()
        match = next((entry for entry in origin["rows"] if entry[0] == query_identity), None)
        if match is None:
            return None
        _, row, source, state, reason = match
        displayable = state == "DISPLAYABLE"
        document = PreparedDocument.from_mapping(source["prepared"])
        raw, candidate = source["raw"], source["candidate"]
        fields = tuple(f for f in FIELDS if displayable and f in source["fields"])
        identity = {
            "rank": row["rank"],
            "candidate_id": row["candidate_id"],
            "document_id": row["document_id"],
            "document_version": row["document_version"],
            "category": row["category"],
            "source_id": raw["source_id"],
            "prepared_id": row["prepared_id"],
            "prepared_sha256": row["prepared_sha256"],
            "content_sha256": row["content_sha256"],
            "language": document.language,
            "content_scope": source["content_scope"],
        }
        display: dict[str, Any] = {
            "state": state,
            "reason": reason,
            "purpose": DISPLAY_PURPOSE,
            "fields": list(fields),
            "valid_until": source["valid_until"],
            "may_redistribute": False,
        }
        content = None
        if displayable:
            identity.update(
                {
                    "source_name": raw["source_name"],
                    "published_at_raw": raw["published_at_raw"],
                    "collected_at": raw["collected_at"],
                }
            )
            rights = candidate["rights"]
            display.update(
                {
                    "attribution": candidate["attribution"],
                    "license_id": rights["license_id"],
                    "terms_reference": rights["terms_reference"],
                    "rights_checked_at": rights["rights_checked_at"],
                }
            )
            content = {field: getattr(document, field) for field in fields}
        evidence = _Evidence(query_identity, document, fields)
        stages = {
            name: self._stage(name, row["stages"][name], evidence, displayable) for name in STAGES
        }
        return {
            **self._envelope(origin, query_identity),
            "document": {
                "identity": identity,
                "display": display,
                "content": content,
                "stages": stages,
                "evidence": evidence.items,
                "validity": self._validity(origin["results"]),
                "limitations": list(LIMITATIONS),
            },
        }

    @staticmethod
    def _stage(
        name: str, stage: dict[str, Any], evidence: _Evidence, displayable: bool
    ) -> dict[str, Any]:
        view: dict[str, Any] = {
            "status": stage["status"],
            "reason": _code(stage["reason"]),
            "result": None,
        }
        result = stage["result"]
        if not displayable or not isinstance(result, dict):
            return view
        if name == "A05":
            projected = _pick(
                result,
                (
                    "decision",
                    "label",
                    "reason_code",
                    "classifier_id",
                    "classifier_version",
                    "configuration_version",
                    "task_version",
                    "label_guide_version",
                    "result_id",
                    "result_sha256",
                ),
            )
            projected["evidence_ids"] = [
                evidence.add(name, "classification_span", span, {}) for span in result["evidence"]
            ]
        elif name == "A06":
            projected = _pick(
                result,
                (
                    "state",
                    "method",
                    "version",
                    "schema_version",
                    "result_sha256",
                    "classification_sha256",
                ),
            )
            mentions = []
            for mention in result["mentions"]:
                extra = _pick(mention, ("mention_id", "category", "normalized", "rule_id", "text"))
                evidence_id = evidence.add(name, "mention", mention["evidence"], extra)
                mentions.append(
                    {**{k: v for k, v in extra.items() if k != "text"}, "evidence_id": evidence_id}
                )
            events = []
            for event in result["events"]:
                extra = _pick(
                    event,
                    (
                        "event_id",
                        "event_type",
                        "state",
                        "negation",
                        "uncertainty",
                        "mention_ids",
                        "rule_id",
                        "text",
                    ),
                )
                evidence_id = evidence.add(name, "event_candidate", event["evidence"], extra)
                events.append(
                    {**{k: v for k, v in extra.items() if k != "text"}, "evidence_id": evidence_id}
                )
            projected["mentions"] = mentions
            projected["events"] = events
        else:
            projected = _pick(
                result,
                (
                    "status",
                    "summary",
                    "method",
                    "version",
                    "schema_version",
                    "result_id",
                    "result_sha256",
                    "extraction_sha256",
                    "lexical_mention_ids",
                    "candidate_event_ids",
                    "limitations",
                ),
            )
            projected["evidence_ids"] = [
                evidence.add(name, "summary_span", item["span"], {"text": item["text"]})
                for item in result["evidence"]
            ]
        view["result"] = projected
        return view
