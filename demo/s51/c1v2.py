"""S51 — projeção read-only da condição C1-v2 (`gpt-oss-20b`) sobre o corpus E23.

Reabre, a cada consulta, o lote selado pelo validador canônico
``s51_b_c1.gcp_resumability.reopen_gcp_live_resumable`` e o corpus por
``s51_a.corpus.reopen``. Reutiliza os direitos por documento, a montagem de
evidências literais e a allowlist de resultados da projeção C0. Nenhum agente,
LLM, GCP, RAG ou transporte é chamado; nada é escrito. O ledger SQLite é aberto
apenas pelo validador canônico e precisa permanecer byte a byte idêntico.
"""

from __future__ import annotations

import importlib
import sqlite3
import tempfile
from collections import Counter
from datetime import datetime, timezone
from hashlib import sha256
from pathlib import Path
from typing import Any, Callable

from aries.classification.contracts import instant_from_json
from aries.contracts import ContractError
from aries.preprocessing.contracts import fingerprint

from .presentation import (
    _CODE,
    _IDENTITY,
    CORPUS_SCHEMA,
    DISPLAY_PURPOSE,
    FIELDS,
    STAGES,
    C0Presentation,
    _checked,
    _Evidence,
    _query_identity,
    display_state,
    implementation,
)

PRESENTATION_VERSION = "s51-experiment-presentation-v2"
CONDITION = "C1-v2"
METHOD = "LLM_GPT_OSS_20B_C1V2"
MODEL = "gpt-oss-20b"
PROVENANCE = "GCP_PRIVATE_LLM_SEALED"
MANIFEST_SCHEMA = "s51-protocol-a-c1-gcp-resumable-manifest-v1"
#: Motivos selados em texto livre recebem códigos estáveis; os demais são mascarados.
REASONS = {
    "ContractError": "CONTRACT_ERROR",
    "extraction: relação sem evidência local": "RELATION_WITHOUT_LOCAL_EVIDENCE",
    "classification: campos ausentes/desconhecidos": "MISSING_OR_UNKNOWN_KEYS",
}
LIMITATIONS = (
    "Consulta somente leitura do lote C1-v2 selado; nenhuma inferência, sessão GCP ou "
    "reprocessamento é executado.",
    "“Válido” significa estruturalmente válido pelo contrato; não implica correção ou "
    "completude científica.",
    "Sem gold e sem métricas supervisionadas; os gatilhos R2 e R4 ficaram registrados "
    "como resultado da condição.",
    "Respostas rejeitadas não guardam a resposta do modelo nem o usage; tokens de saída "
    "são parciais.",
    "O documento com erro operacional não tem observação do modelo em nenhum agente.",
    "Não inclui o diagnóstico F, a revisão Q automatizada nem a condição C1-v3.",
    "Eventos candidatos são textuais e não confirmados; ausência de eventos não comprova "
    "ausência epidemiológica.",
    "Exibição restrita à revisão acadêmica local, privada e não comercial; redistribuição "
    "não autorizada.",
)


def reason_code(value: Any) -> str | None:
    """Código estável para o motivo selado; texto não mapeado nunca é exposto."""
    if value is None:
        return None
    if isinstance(value, str) and value in REASONS:
        return REASONS[value]
    return value if isinstance(value, str) and _CODE.fullmatch(value) else "UNMAPPED_REASON"


def outcome(name: str, stage: dict[str, Any], displayable: bool = True) -> str:
    """Desfecho descritivo; diferencia válido, vazio, rejeitado, erro e não executado."""
    status, result = stage["status"], stage["result"]
    if status == "SUCCEEDED":
        if name == "A05" and isinstance(result, dict) and result.get("decision") == "abstained":
            return "ABSTAINED"
        if (
            name == "A06"
            and displayable
            and isinstance(result, dict)
            and not result["mentions"]
            and not result["events"]
        ):
            return "VALID_EMPTY"
        return "VALID"
    if status == "ABSTAINED":
        return "ABSTAINED"
    if status == "INVALID_RESPONSE":
        return "REJECTED"
    if status == "OPERATIONAL_ERROR":
        return "OPERATIONAL_ERROR"
    if status == "PREFLIGHT_FAILED":
        return "BLOCKED_BEFORE_SEND"
    if status == "SKIPPED":
        reason = stage.get("reason")
        if reason == "A05_DID_NOT_FORWARD_RELEVANT":
            return "SKIPPED_NOT_FORWARDED"
        if isinstance(reason, str) and reason.startswith("UPSTREAM_"):
            return "SKIPPED_UPSTREAM_FAILURE"
        return "SKIPPED"
    raise ContractError("S51_STAGE_STATE_INVALID")


def _seconds(attempt: dict[str, Any] | None) -> float | None:
    if not attempt or not attempt.get("completed_at") or not attempt.get("transport_started_at"):
        return None
    start = instant_from_json(attempt["transport_started_at"])
    return round((instant_from_json(attempt["completed_at"]) - start).total_seconds(), 3)


def operations(stage: dict[str, Any], attempt: dict[str, Any] | None) -> dict[str, Any]:
    """Indicadores operacionais da tentativa; nunca payload, prompt ou resposta."""
    preflight = stage.get("preflight") if isinstance(stage.get("preflight"), dict) else None
    usage = stage.get("usage") if isinstance(stage.get("usage"), dict) else None
    status = attempt["status"] if attempt else None
    return {
        "attempted": attempt is not None,
        "attempt_status": status,
        # A tentativa com erro operacional marcou o transporte, mas não houve POST.
        "model_response": status in {"SUCCESS", "INVALID_RESPONSE"},
        "prompt_tokens": preflight["prompt_tokens"] if preflight else None,
        "completion_tokens": usage["completion_tokens"] if usage else None,
        "total_tokens": usage["total_tokens"] if usage else None,
        "usage_recorded": usage is not None,
        "inference_seconds": _seconds(attempt),
    }


def _ledger_sha256(path: Path) -> str:
    return sha256(path.read_bytes()).hexdigest()


def _dump_sha256(connection: sqlite3.Connection) -> str:
    return sha256("\n".join(connection.iterdump()).encode()).hexdigest()


def _ledger_snapshot(original: Path, target: Path) -> None:
    """Cópia consistente do ledger; o original é aberto só em modo leitura.

    A URI ``mode=ro`` impede escrita e criação de journal ou arquivos auxiliares
    ao lado do original; a API de backup copia um instantâneo transacional para
    um diretório temporário fora de ``data/``.
    """
    source = sqlite3.connect(f"{original.as_uri()}?mode=ro", uri=True)
    try:
        destination = sqlite3.connect(target)
        try:
            source.backup(destination)
            # Mesmo conteúdo lógico; o cabeçalho da cópia pode diferir em bytes.
            if _dump_sha256(destination) != _dump_sha256(source):
                raise ContractError("S51_C1V2_LEDGER_SNAPSHOT_MISMATCH")
        finally:
            destination.close()
    finally:
        source.close()


class C1V2Presentation:
    """Reabre o lote C1-v2 a cada consulta e projeta somente campos permitidos."""

    condition = CONDITION

    def __init__(
        self,
        batch: Path,
        ledger: Path,
        corpus: Path,
        corpus_sha256: str,
        manifest_sha256: str,
        *,
        clock: Callable[[], datetime] | None = None,
    ) -> None:
        for value in (corpus_sha256, manifest_sha256):
            if not isinstance(value, str) or _IDENTITY.fullmatch(value) is None:
                raise ContractError("S51_C1V2_IDENTITY_INVALID")
        self.batch = _checked(batch)
        self.ledger = _checked(ledger)
        self.corpus = _checked(corpus)
        self.expected = corpus_sha256
        self.manifest_sha256 = manifest_sha256
        self.clock = clock or (lambda: datetime.now(timezone.utc))

    # -- reabertura canônica -------------------------------------------------
    def _reopen(self) -> dict[str, Any]:
        corpus_module = importlib.import_module("s51_a.corpus")
        resumability = importlib.import_module("s51_b_c1.gcp_resumability")
        corpus = corpus_module.reopen(self.corpus)
        corpus_sha256 = fingerprint(corpus)
        if corpus_sha256 != self.expected or corpus["schema"] != CORPUS_SCHEMA:
            raise ContractError("S51_CORPUS_IDENTITY_MISMATCH")
        before = _ledger_sha256(self.ledger)
        # O validador canônico abre o ledger com transação de escrita idempotente;
        # ele recebe uma cópia descartável, nunca o ledger selado.
        with tempfile.TemporaryDirectory(prefix="aries-s51-ledger-") as scratch:
            copy = Path(scratch) / "ledger.sqlite"
            _ledger_snapshot(self.ledger, copy)
            batch = resumability.reopen_gcp_live_resumable(self.batch, copy, corpus)
        if _ledger_sha256(self.ledger) != before:
            raise ContractError("S51_C1V2_LEDGER_CHANGED")
        manifest, authorization = batch["manifest"], batch["authorization"]
        candidates = {
            row["candidate"]["example_id"]: row for row in corpus["request"]["candidates"]
        }
        selected = [candidates[example_id] for example_id in corpus["report"]["selected"]]
        checkpoints = batch["checkpoints"]
        if (
            fingerprint(manifest) != self.manifest_sha256
            or manifest["schema"] != MANIFEST_SCHEMA
            or manifest["corpus_sha256"] != corpus_sha256
            or batch["status"] != "COMPLETE"
            or len(checkpoints) != len(selected)
            or any(s["ledger"]["status"] != "TERMINATED" for s in batch["sessions"])
            or batch["retry"] != 0
            or batch["fallback"] is not False
        ):
            raise ContractError("S51_C1V2_BATCH_IDENTITY_INVALID")
        now = self.clock()
        # O armazenamento privado dos resultados precisa continuar autorizado.
        if (
            authorization["revoked"] is not False
            or "STORE_PRIVATE_GCP_RESULTS" not in authorization["operations"]
            or instant_from_json(authorization["expires_at"]) <= now
        ):
            raise ContractError("S51_RESULT_AUTHORIZATION_INACTIVE")
        attempts = {(a["candidate_id"], a["agent"]): a for a in batch["ledger"]["attempts"]}
        rows = []
        seen: set[str] = set()
        for checkpoint, source in zip(checkpoints, selected, strict=True):
            row = checkpoint["result"]
            if (
                row["candidate_id"] != source["candidate"]["example_id"]
                or checkpoint["executor_mode"] != "LIVE"
                or checkpoint["retry"] != 0
                or checkpoint["fallback"] is not False
            ):
                raise ContractError("S51_RESULT_BINDING_INVALID")
            for name in STAGES:
                # C1-v2 não executou recuperação: referências presentes bloqueiam.
                if row["stages"][name]["references"] not in (None, []):
                    raise ContractError("S51_C1V2_UNEXPECTED_REFERENCES")
            identity = _query_identity(
                {
                    "presentation": PRESENTATION_VERSION,
                    "condition": self.condition,
                    "corpus_sha256": corpus_sha256,
                    "manifest_sha256": self.manifest_sha256,
                    "rank": row["rank"],
                    "candidate_id": row["candidate_id"],
                    "document_id": row["document_id"],
                    "document_version": row["document_version"],
                    "prepared_sha256": row["prepared_sha256"],
                }
            )
            if identity in seen:
                raise ContractError("S51_DUPLICATE_IDENTITY")
            seen.add(identity)
            state, reason = display_state(source, now)
            stage_attempts = {name: attempts.get((row["candidate_id"], name)) for name in STAGES}
            rows.append((identity, row, source, state, reason, stage_attempts))
        return {
            "corpus": corpus,
            "corpus_sha256": corpus_sha256,
            "batch": batch,
            "rows": rows,
            "category": {row["candidate"]["example_id"]: row["category"] for row in selected},
        }

    # -- projeções -----------------------------------------------------------
    def _envelope(self, query_identity: str | None, corpus_sha256: str) -> dict[str, Any]:
        return {
            "presentation_version": PRESENTATION_VERSION,
            "presentation_sha256": fingerprint(implementation()),
            "condition": self.condition,
            "condition_method": METHOD,
            "query_identity": query_identity,
            "corpus_sha256": corpus_sha256,
            "manifest_sha256": self.manifest_sha256,
        }

    @staticmethod
    def _validity() -> dict[str, Any]:
        return {
            "provenance": PROVENANCE,
            "scientific_evaluation": "NOT_PERFORMED",
            "metrics": None,
            "gold_reference": False,
            "alert_authorized": False,
            "rag": "NOT_EXECUTED",
            "a09": "NOT_PART_OF_CONDITION",
            "feedback": "NOT_AUTHORIZED",
            "contract_validated": True,
        }

    @staticmethod
    def _summary(origin: dict[str, Any]) -> dict[str, Any]:
        rows = [entry[1] for entry in origin["rows"]]
        attempts = origin["batch"]["ledger"]["attempts"]
        states = {name: Counter(r["stages"][name]["status"] for r in rows) for name in STAGES}
        outcomes = {
            name: Counter(outcome(name, r["stages"][name]) for r in rows) for name in STAGES
        }
        labels: Counter[str] = Counter()
        mentions = events = spans = 0
        for row in rows:
            a05, a06, a08 = (row["stages"][name] for name in STAGES)
            if a05["status"] in {"SUCCEEDED", "ABSTAINED"}:
                labels[a05["result"]["label"] or "abstained"] += 1
            if a06["status"] == "SUCCEEDED":
                mentions += len(a06["result"]["mentions"])
                events += len(a06["result"]["events"])
            if a08["status"] == "SUCCEEDED":
                spans += len(a08["result"]["evidence"])
        responded = [a for a in attempts if a["status"] in {"SUCCESS", "INVALID_RESPONSE"}]
        accepted = [a for a in attempts if a["status"] == "SUCCESS"]
        rejected = [a for a in attempts if a["status"] == "INVALID_RESPONSE"]
        completion = 0
        for row in rows:
            for name in STAGES:
                usage = row["stages"][name]["usage"]
                completion += usage["completion_tokens"] if isinstance(usage, dict) else 0
        seconds = [s for s in (_seconds(a) for a in attempts) if s is not None]
        return {
            "documents": len(rows),
            "stage_denominators": {name: dict(states[name]) for name in STAGES},
            "outcomes": {name: dict(outcomes[name]) for name in STAGES},
            "classification_labels": dict(labels),
            "mentions": mentions,
            "candidate_events": events,
            "summary_evidence_spans": spans,
            "attempts": {
                "total": len(attempts),
                "accepted": len(accepted),
                "rejected": len(rejected),
                "operational_error": len(attempts) - len(responded),
            },
            "tokens": {
                "prompt_sent": sum(a["prompt_tokens"] for a in responded),
                "prompt_accepted": sum(a["prompt_tokens"] for a in accepted),
                "prompt_rejected": sum(a["prompt_tokens"] for a in rejected),
                "completion_recorded": completion,
                "total_recorded": origin["batch"]["ledger"]["actual_tokens"],
                "output_usage_complete": not rejected,
            },
            "inference_seconds": round(sum(seconds), 3),
            "retry": 0,
            "fallback": False,
            "scientific_evaluation": "NOT_PERFORMED",
            "metrics": None,
        }

    @staticmethod
    def _stage_overview(row: dict[str, Any], displayable: bool) -> dict[str, Any]:
        stages = C0Presentation._stage_overview(row, displayable)
        for name in STAGES:
            stage = row["stages"][name]
            stages[name]["outcome"] = outcome(name, stage, displayable)
            stages[name]["stage_reason"] = reason_code(stage["reason"])
        return stages

    def overview(self) -> dict[str, Any]:
        origin = self._reopen()
        batch, manifest = origin["batch"], origin["batch"]["manifest"]
        items = []
        categories: Counter[str] = Counter()
        methods: dict[str, list[str]] = {}
        for identity, row, source, state, reason, _ in origin["rows"]:
            displayable = state == "DISPLAYABLE"
            category = origin["category"][row["candidate_id"]]
            categories[category] += 1
            for name, keys in (
                ("A05", ("classifier_id", "classifier_version")),
                ("A06", ("method", "version")),
                ("A08", ("method", "version")),
            ):
                result = row["stages"][name]["result"]
                if name not in methods and row["stages"][name]["status"] == "SUCCEEDED":
                    methods[name] = [result[keys[0]], result[keys[1]]]
            items.append(
                {
                    "query_identity": identity,
                    "rank": row["rank"],
                    "candidate_id": row["candidate_id"],
                    "document_id": row["document_id"],
                    "document_version": row["document_version"],
                    "category": category,
                    "source_id": source["raw"]["source_id"],
                    "display_state": state,
                    "display_reason": reason,
                    "title": source["prepared"].get("normalized_title")
                    if displayable and "normalized_title" in source["fields"]
                    else None,
                    "stages": self._stage_overview(row, displayable),
                }
            )
        observed = [cp["observed_at_utc"] for cp in batch["checkpoints"]]
        displayable_count = sum(item["display_state"] == "DISPLAYABLE" for item in items)
        corpus = origin["corpus"]
        return {
            **self._envelope(None, origin["corpus_sha256"]),
            "corpus": {
                "corpus_sha256": origin["corpus_sha256"],
                "schema": corpus["schema"],
                "selection_policy": corpus["request"]["policy"]["version"],
                "frozen_at": corpus["frozen_at"],
                "documents": len(items),
                "categories": dict(sorted(categories.items())),
            },
            "execution": {
                "batch_status": batch["status"],
                "provenance": PROVENANCE,
                "model": MODEL,
                "model_identity_sha256": batch["authorization"]["model_identity"],
                "producer_sha256": manifest["producer_sha256"],
                "execution_environment": manifest["execution_environment"],
                "documents_per_session": manifest["documents_per_session"],
                "sessions": len(batch["sessions"]),
                "sessions_terminated": sum(
                    s["ledger"]["status"] == "TERMINATED" for s in batch["sessions"]
                ),
                "first_observed_at_utc": min(observed),
                "last_observed_at_utc": max(observed),
                "methods": methods,
                "retry": 0,
                "fallback": False,
                "external_destinations": len(batch["authorization"]["external_destinations"]),
            },
            "summary": self._summary(origin),
            "availability": {
                "documents": len(items),
                "displayable": displayable_count,
                "redacted": len(items) - displayable_count,
            },
            "validity": self._validity(),
            "items": items,
            "limitations": list(LIMITATIONS),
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
        _, row, source, state, reason, attempts = match
        displayable = state == "DISPLAYABLE"
        document = PreparedDocument.from_mapping(source["prepared"])
        raw, candidate = source["raw"], source["candidate"]
        fields = tuple(f for f in FIELDS if displayable and f in source["fields"])
        identity = {
            "rank": row["rank"],
            "candidate_id": row["candidate_id"],
            "document_id": row["document_id"],
            "document_version": row["document_version"],
            "category": origin["category"][row["candidate_id"]],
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
        stages = {}
        for name in STAGES:
            stage = row["stages"][name]
            view = C0Presentation._stage(
                name,
                {"status": stage["status"], "reason": None, "result": stage["result"]},
                evidence,
                displayable,
            )
            view["reason"] = reason_code(stage["reason"])
            view["outcome"] = outcome(name, stage, displayable)
            view["operations"] = operations(stage, attempts[name])
            stages[name] = view
        return {
            **self._envelope(query_identity, origin["corpus_sha256"]),
            "document": {
                "identity": identity,
                "display": display,
                "content": content,
                "stages": stages,
                "evidence": evidence.items,
                "validity": self._validity(),
                "limitations": list(LIMITATIONS),
            },
        }
