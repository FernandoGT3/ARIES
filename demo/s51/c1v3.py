"""S51 — projeção read-only da C1-v3 r1 encerrada (`NONE_ELIGIBLE_AND_SATISFACTORY`).

A C1-v3 não é uma condição sobre os 23 documentos: é a rodada r1 do pré-registro E1
v1 em P13 (A06, 13 chamadas), com 11 pares A08 e 7 A08-iso em P7, quatro variantes
de validação e a avaliação automatizada exploratória Q-v2. A cada consulta:

1. reabre corpus, C1-v2 e direitos pelo adaptador C1-v2 (ledger só por cópia);
2. confere por SHA-256 o fechamento r1 configurado, os fechamentos anteriores que ele
   cita, a revelação Q-v2 e os instrumentos (produtor, scripts e decisões);
3. só então reconstrói o conteúdo aceito pela função canônica `c1v3_conditions()`
   (validadores congelados sobre as respostas retidas, sem inferência) e mostra o
   conteúdo de um documento × condição apenas quando estado e `result_sha256`
   reproduzem o fechamento selado; caso contrário, somente o desfecho estrutural.

Nada é escrito, nenhum modelo, GCP ou transporte é chamado.
"""

from __future__ import annotations

import importlib
import json
import sys
from hashlib import sha256
from pathlib import Path
from typing import Any, Callable

from aries.contracts import ContractError
from aries.preprocessing.contracts import fingerprint

from .c1v2 import C1V2Presentation, outcome, reason_code
from .presentation import (
    _IDENTITY,
    DISPLAY_PURPOSE,
    FIELDS,
    C0Presentation,
    _checked,
    _Evidence,
    _query_identity,
    implementation,
)

PRESENTATION_VERSION = "s51-c1v3-presentation-v1"
CONDITION = "C1-v3"
METHOD = "LLM_GPT_OSS_20B_C1V3_R1"
CLOSURE_SCHEMA = "s51-c1v3-r1-closure-v1"
CLASSIFICATION = "EXPLORATORY_AUTOMATED_JUDGE_NOT_GOLD"
COMPILED_SCHEMA = "s51-c1v3-q-v2-compiled-v1"
VARIANTS = ("P", "P+V2", "P+V1", "P+V1+V2")
ISO = {"A08-iso": "original", "A08-iso+V2": "V2"}
P13 = (1, 3, 4, 6, 8, 10, 11, 12, 15, 20, 21, 22, 23)
P10 = (3, 4, 6, 10, 11, 12, 15, 20, 21, 23)
P7 = (1, 3, 6, 8, 11, 12, 15)
#: Condições Q-v2 projetadas por documento (C0 em P10, A08-iso em P7).
QV2_CONDITIONS = ("C0", "C1-v2", *(f"P·r1:{v}" for v in VARIANTS), *ISO)
MAX_BYTES = 1_048_576
LIMITATIONS = (
    "C1-v3 encerrada sob o E1 v1 sem configuração selecionada; nenhuma variante é "
    "vencedora, inclusive a com mais menções ou resumos utilizáveis.",
    "Rodada r1 em populações de desenvolvimento pequenas (P13, P10, P7) com "
    "denominadores diferentes; não é uma execução sobre os 23 documentos e não "
    "afirma generalização.",
    "O conteúdo exibido é reconstruído pelos validadores congelados sobre as "
    "respostas retidas e só aparece quando reproduz o hash selado; sem nova inferência.",
    "Somente elementos aceitos e literais são mostrados; elementos descartados pela "
    "V1 e respostas rejeitadas não aparecem.",
    "A avaliação Q-v2 é automatizada e exploratória (um avaliador, mesma família de "
    "modelos); não é referência gold nem validação humana especializada.",
    "Duas falhas operacionais A06 têm resultado remoto desconhecido (r10, r21).",
    "Sem validação epidemiológica, clínica ou em produção; eventos são candidatos "
    "textuais não confirmados.",
    "Exibição restrita à revisão acadêmica local, privada e não comercial; "
    "redistribuição não autorizada.",
)


def _file_sha256(path: Path) -> str:
    return sha256(path.read_bytes()).hexdigest()


def _strict_json(path: Path) -> dict[str, Any]:
    """Arquivo regular, sem symlink, limitado, JSON sem chaves duplicadas."""
    if path.is_symlink() or not path.is_file() or path.stat().st_size > MAX_BYTES:
        raise ContractError("S51_C1V3_ARTIFACT_UNAVAILABLE")

    def unique(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
        value = dict(pairs)
        if len(value) != len(pairs):
            raise ContractError("S51_C1V3_DUPLICATE_KEY")
        return value

    try:
        value = json.loads(path.read_bytes(), object_pairs_hook=unique)
    except ValueError as error:
        raise ContractError("S51_C1V3_ARTIFACT_INVALID") from error
    if not isinstance(value, dict):
        raise ContractError("S51_C1V3_ARTIFACT_INVALID")
    return value


def _analysis() -> Any:
    root = Path(__file__).resolve().parents[2]
    scripts = str(root / "scripts")
    if scripts not in sys.path:
        sys.path.insert(0, scripts)
    return importlib.import_module("s51_c1v3_analysis")


def canonical_reconstruction(
    corpus: dict[str, Any],
    c1: dict[str, Any],
    a06: dict[str, Any],
    a08: dict[str, Any],
    iso: dict[str, Any],
) -> dict[str, dict[int, dict[str, Any]]]:
    """A mesma função que gerou as condições reveladas no Q-v2 (validadores congelados)."""
    rows, _ = _analysis().c1v3_conditions(corpus, c1, a06, a08, iso)
    return dict(rows)


def instrument_hashes(root: Path) -> dict[str, str]:
    """Identidades correntes do software usado na reconstrução."""
    binding = importlib.import_module("s51_b_c1v3.binding")
    return {
        "producer_sha256": fingerprint(binding.implementation()),
        "analysis_script": _file_sha256(root / "scripts" / "s51_c1v3_analysis.py"),
        "c1v2_offline_analysis": _file_sha256(root / "scripts" / "s51_c1v2_offline_analysis.py"),
    }


class C1V3Presentation:
    """Fechamento r1 da C1-v3 com conteúdo revalidado; reabre tudo a cada consulta."""

    condition = CONDITION

    def __init__(
        self,
        c1v2: C1V2Presentation,
        closure: Path,
        closure_sha256: str,
        decisions: tuple[Path, Path, Path],
        qv2_reveal: Path,
        *,
        reconstruct: Callable[..., dict[str, dict[int, dict[str, Any]]]] | None = None,
        instruments: Callable[[], dict[str, str]] | None = None,
    ) -> None:
        if not isinstance(closure_sha256, str) or _IDENTITY.fullmatch(closure_sha256) is None:
            raise ContractError("S51_C1V3_IDENTITY_INVALID")
        if len(decisions) != 3:
            raise ContractError("S51_C1V3_DECISIONS_REQUIRED")
        self.c1v2 = c1v2
        self.closure = _checked(closure)
        self.closure_sha256 = closure_sha256
        self.decisions = tuple(_checked(path) for path in decisions)
        self.qv2_reveal = _checked(qv2_reveal)
        self.reconstruct = reconstruct or canonical_reconstruction
        root = Path(__file__).resolve().parents[2]
        self.instruments = instruments or (lambda: instrument_hashes(root))

    # -- reabertura e verificação --------------------------------------------
    def _closure(self) -> tuple[dict[str, Any], dict[str, dict[str, Any]]]:
        path = self.closure / "closure.json"
        if _file_sha256(path) != self.closure_sha256:
            raise ContractError("S51_C1V3_CLOSURE_HASH_MISMATCH")
        closure = _strict_json(path)
        if (
            closure.get("schema") != CLOSURE_SCHEMA
            or closure.get("classification") != CLASSIFICATION
            or closure.get("outcome") != "NONE_ELIGIBLE_AND_SATISFACTORY"
            or closure.get("selected") is not None
            or closure["criteria"].get("selected") is not None
            or closure["criteria"].get("outcome") != closure["outcome"]
            or list(closure.get("selection_order", [])) != list(VARIANTS)
        ):
            raise ContractError("S51_C1V3_CLOSURE_INVALID")
        prior: dict[str, dict[str, Any]] = {}
        for name, digest in closure["prior_closures"].items():
            if "/" in name or name.startswith("."):
                raise ContractError("S51_C1V3_CLOSURE_INVALID")
            prior_path = self.closure.parent / name / "closure.json"
            if _file_sha256(prior_path) != digest:
                raise ContractError("S51_C1V3_PRIOR_CLOSURE_MISMATCH")
            prior[name] = _strict_json(prior_path)
        return closure, prior

    def _qv2(self, closure: dict[str, Any]) -> dict[str, Any]:
        files = closure["reveal"]["files"]
        for name, digest in files.items():
            if name not in {"compiled.json", "items.csv", "manifest.json"}:
                raise ContractError("S51_C1V3_QV2_INVALID")
            path = self.qv2_reveal / name
            if path.is_symlink() or _file_sha256(path) != digest:
                raise ContractError("S51_C1V3_QV2_HASH_MISMATCH")
        compiled = _strict_json(self.qv2_reveal / "compiled.json")
        if (
            compiled.get("schema") != COMPILED_SCHEMA
            or compiled.get("classification") != CLASSIFICATION
            or compiled.get("criteria") != closure["criteria"]
        ):
            raise ContractError("S51_C1V3_QV2_INVALID")
        return compiled

    def _reopen(self) -> dict[str, Any]:
        origin = self.c1v2._reopen()
        closure, prior = self._closure()
        if (
            closure["corpus"]["sha256"] != origin["corpus_sha256"]
            or closure["c1v2_batch"]["manifest_sha256"] != self.c1v2.manifest_sha256
            or closure["c1v2_batch"]["status"] != "COMPLETE"
        ):
            raise ContractError("S51_C1V3_BINDING_MISMATCH")
        compiled = self._qv2(closure)
        by_rank = {entry[1]["rank"]: entry for entry in origin["rows"]}
        if not set(P13) <= set(by_rank):
            raise ContractError("S51_C1V3_POPULATION_INVALID")
        p_r1 = next(v for k, v in prior.items() if k.startswith("s51-c1v3-p-r1-closure"))
        iso = next(v for k, v in prior.items() if k.startswith("s51-c1v3-a08iso-closure"))
        sealed = {(row["rank"], f"P·r1:{row['variant']}"): row for row in p_r1["per_variant"]}
        for item in iso["items"]:
            for name, validator in ISO.items():
                sealed[(item["rank"], name)] = item["a08iso"][validator]
        if {rank for rank, _ in sealed} != set(P13) or len(p_r1["per_variant"]) != 52:
            raise ContractError("S51_C1V3_POPULATION_INVALID")
        rows, software_ok, reason = self._reconstruct(origin, closure)
        verified: dict[tuple[int, str], bool] = {}
        for (rank, name), seal in sealed.items():
            row = rows.get(name, {}).get(rank) if rows else None
            verified[(rank, name)] = row is not None and self._matches(name, row, seal)
        return {
            "origin": origin,
            "by_rank": by_rank,
            "closure": closure,
            "compiled": compiled,
            "sealed": sealed,
            "rows": rows or {},
            "verified": verified,
            "software_ok": software_ok,
            "reconstruction_reason": reason,
        }

    def _reconstruct(
        self, origin: dict[str, Any], closure: dict[str, Any]
    ) -> tuple[dict[str, dict[int, dict[str, Any]]] | None, bool, str | None]:
        expected = closure["instruments"]
        current = self.instruments()
        if any(current[key] != expected[key] for key in current):
            return None, False, "SOFTWARE_IDENTITY_MISMATCH"
        decisions = []
        for path, key in zip(
            self.decisions,
            ("decision_a06_v4", "decision_a08_v2", "decision_a08iso_v2"),
            strict=True,
        ):
            if _file_sha256(path) != expected[key]:
                return None, False, "DECISION_HASH_MISMATCH"
            decisions.append(importlib.import_module("s39_p.storage").unseal(path))
        try:
            rows = self.reconstruct(origin["corpus"], origin["batch"], *decisions)
        except ContractError:
            return None, True, "RECONSTRUCTION_FAILED"
        return rows, True, None

    @staticmethod
    def _matches(name: str, row: dict[str, Any], seal: dict[str, Any]) -> bool:
        def digest(value: dict[str, Any] | None) -> str | None:
            return None if value is None else value.get("result_sha256")

        if name in ISO:
            return bool(
                row.get("a08_status") == seal["status"]
                and digest(row.get("summary")) == seal["result_sha256"]
            )
        return bool(
            row.get("a06_status") == seal["a06_status"]
            and row.get("a08_status") == seal["a08_status"]
            and digest(row.get("extraction")) == seal["a06_result_sha256"]
            and digest(row.get("summary")) == seal["a08_result_sha256"]
        )

    # -- projeções -----------------------------------------------------------
    def _identity(self, origin: dict[str, Any], rank: int) -> str:
        row = origin["by_rank"][rank][1]
        return _query_identity(
            {
                "presentation": PRESENTATION_VERSION,
                "condition": self.condition,
                "corpus_sha256": origin["origin"]["corpus_sha256"],
                "closure_sha256": self.closure_sha256,
                "rank": rank,
                "candidate_id": row["candidate_id"],
                "document_version": row["document_version"],
                "prepared_sha256": row["prepared_sha256"],
            }
        )

    def _envelope(self, origin: dict[str, Any], query_identity: str | None) -> dict[str, Any]:
        return {
            "presentation_version": PRESENTATION_VERSION,
            "presentation_sha256": fingerprint(implementation()),
            "condition": self.condition,
            "condition_method": METHOD,
            "query_identity": query_identity,
            "corpus_sha256": origin["origin"]["corpus_sha256"],
            "closure_sha256": self.closure_sha256,
        }

    @staticmethod
    def _structural(name: str, seal: dict[str, Any], displayable: bool) -> dict[str, Any]:
        """Desfecho selado; o detalhe que revela conteúdo só vale para exibíveis."""
        if name in ISO:
            view = {"a08_status": seal["status"], "a08_reason": reason_code(seal["reason"])}
            if displayable:
                view["summary_status"] = seal["summary_status"]
                view["summary_spans"] = seal["evidence_items"]
            return view
        rejected = seal["a06_status"] == "REJECTED"
        view = {
            "a06_status": seal["a06_status"],
            "a06_reason": reason_code(seal["reason"]) if rejected else None,
            "a08_status": seal["a08_status"],
            "a08_reason": None if rejected else reason_code(seal["reason"]),
        }
        if displayable:
            view.update(
                upstream_kind=seal.get("upstream_kind"),
                summary_status=seal["summary_status"],
                summary_spans=seal["evidence_items"],
                v2_typographic_matches=seal["v2_typographic_matches"],
            )
        return view

    @staticmethod
    def _qv2_document(compiled: dict[str, Any], name: str, rank: int) -> dict[str, Any] | None:
        entry = compiled["table"].get(name, {}).get("documents", {}).get(str(rank))
        if not isinstance(entry, dict):
            return None
        a08 = entry.get("a08")
        return {
            "a06_class": entry.get("class"),
            "mentions": entry.get("mentions"),
            "verdicts": dict(entry.get("verdicts") or {}),
            "event_verdicts": dict(entry.get("event_verdicts") or {}),
            "central_items": entry.get("C_star"),
            "central_items_recovered": len(entry.get("I_rec") or []),
            "contractual_coverage": entry.get("contractual_coverage"),
            "a08": None
            if not isinstance(a08, dict)
            else {
                "usable": a08.get("usable"),
                "unsupported_claims": a08.get("unsupported_claims"),
                "scores": dict(a08.get("scores") or {}),
                "essential_literal_coverage": a08.get("essential_literal_coverage"),
                "essential_units": entry.get("essential_units"),
            },
        }

    def overview(self) -> dict[str, Any]:
        origin = self._reopen()
        closure, compiled = origin["closure"], origin["compiled"]
        items = []
        redacted = 0
        for rank in P13:
            identity, row, source, state, reason, _ = origin["by_rank"][rank]
            displayable = state == "DISPLAYABLE"
            redacted += not displayable
            conditions = {
                name: self._structural(name, origin["sealed"][(rank, name)], displayable)
                for name in (*(f"P·r1:{v}" for v in VARIANTS), *(ISO if rank in P7 else ()))
            }
            reference = row["stages"]
            items.append(
                {
                    "query_identity": self._identity(origin, rank),
                    "rank": rank,
                    "candidate_id": row["candidate_id"],
                    "category": origin["origin"]["category"][row["candidate_id"]],
                    "populations": [
                        name
                        for name, members in (("P13", P13), ("P10", P10), ("P7", P7))
                        if rank in members
                    ],
                    "display_state": state,
                    "display_reason": reason,
                    "title": source["prepared"].get("normalized_title")
                    if displayable and "normalized_title" in source["fields"]
                    else None,
                    "conditions": conditions,
                    "c1v2": {
                        "A06": outcome("A06", reference["A06"], displayable),
                        "A08": outcome("A08", reference["A08"], displayable),
                    },
                    "qv2": {
                        name: value
                        for name in QV2_CONDITIONS
                        if displayable
                        and (value := self._qv2_document(compiled, name, rank)) is not None
                    },
                    "content_verified": sum(
                        origin["verified"][(rank, name)] for name in conditions
                    ),
                    "conditions_total": len(conditions),
                }
            )
        # Contagens oficiais só sem redação: com redação, os booleanos bastam e nada
        # se deduz por subtração.
        full = redacted == 0
        criteria = {
            variant: {
                key: value
                for key, value in closure["criteria"]["variants"][variant].items()
                if full or isinstance(value, bool)
            }
            for variant in VARIANTS
        }
        ledger = closure["ledger"]
        verified = sum(origin["verified"].values())
        return {
            **self._envelope(origin, None),
            "conclusion": {
                "outcome": closure["outcome"],
                "selected": None,
                "selection_order": list(VARIANTS),
                "a08_iso_no_paired_worsening": closure["criteria"]["a08_iso_no_paired_worsening"],
                "r2_status": closure["r2"]["status"],
                "unused_calls": closure["r2"]["unused_calls"],
                "unused_slots": closure["r2"]["unused_slots"],
                "scientific_evaluation": "NOT_PERFORMED",
                "evaluation_classification": CLASSIFICATION,
            },
            "criteria": criteria,
            "reference": dict(closure["criteria"]["reference"]) if full else None,
            "design": {
                "populations": {"P13": list(P13), "P10": list(P10), "P7": list(P7)},
                "variants": list(VARIANTS),
                "a06_calls": ledger["phase_calls"]["A06"],
                "a08_pairs": ledger["phase_calls"]["A08"],
                "a08_iso_calls": ledger["phase_calls"]["A08_ISO"],
                "model": closure["instruments"]["model"],
                "prompts": list(closure["instruments"]["prompts"]),
                "producer_sha256": closure["instruments"]["producer_sha256"],
                "calls": ledger["calls"],
                "reserved_tokens": ledger["reserved_tokens"],
                "session_slots": ledger["session_slots"],
            },
            "evaluator": {
                "classification": CLASSIFICATION,
                "model": closure["evaluator"]["model"],
                "surface": closure["evaluator"]["surface"],
                "batches": dict(closure["evaluator"]["batches"]),
            },
            "incidents": [
                {
                    "reason": reason_code(i.get("reason")),
                    "scope": i.get("campaign") or i.get("stage"),
                }
                for i in closure["incidents"]
            ],
            "verification": {
                "closure": True,
                "qv2_reveal": True,
                "software": origin["software_ok"],
                "reconstruction_reason": origin["reconstruction_reason"],
                "content_verified": verified,
                "content_total": len(origin["verified"]),
            },
            "availability": {
                "documents": len(items),
                "displayable": len(items) - redacted,
                "redacted": redacted,
            },
            "items": items,
            "limitations": list(LIMITATIONS),
        }

    def document(self, query_identity: str) -> dict[str, Any] | None:
        if _IDENTITY.fullmatch(query_identity) is None:
            raise ContractError("S51_QUERY_ID_INVALID")
        from aries.preprocessing import PreparedDocument

        origin = self._reopen()
        rank = next((r for r in P13 if self._identity(origin, r) == query_identity), None)
        if rank is None:
            return None
        _, row, source, state, reason, _ = origin["by_rank"][rank]
        displayable = state == "DISPLAYABLE"
        document = PreparedDocument.from_mapping(source["prepared"])
        raw, candidate = source["raw"], source["candidate"]
        fields = tuple(f for f in FIELDS if displayable and f in source["fields"])
        identity: dict[str, Any] = {
            "rank": rank,
            "candidate_id": row["candidate_id"],
            "document_id": row["document_id"],
            "document_version": row["document_version"],
            "category": origin["origin"]["category"][row["candidate_id"]],
            "source_id": raw["source_id"],
            "prepared_id": row["prepared_id"],
            "prepared_sha256": row["prepared_sha256"],
            "content_sha256": row["content_sha256"],
            "language": document.language,
            "content_scope": source["content_scope"],
            "populations": [
                name
                for name, members in (("P13", P13), ("P10", P10), ("P7", P7))
                if rank in members
            ],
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
                source_name=raw["source_name"],
                published_at_raw=raw["published_at_raw"],
                collected_at=raw["collected_at"],
            )
            rights = candidate["rights"]
            display.update(
                attribution=candidate["attribution"],
                license_id=rights["license_id"],
                terms_reference=rights["terms_reference"],
                rights_checked_at=rights["rights_checked_at"],
            )
            content = {field: getattr(document, field) for field in fields}
        names = (*(f"P·r1:{v}" for v in VARIANTS), *(ISO if rank in P7 else ()))
        conditions = {}
        for name in names:
            seal = origin["sealed"][(rank, name)]
            verified = origin["verified"][(rank, name)]
            view: dict[str, Any] = {
                **self._structural(name, seal, displayable),
                "content_verified": verified and displayable,
                "A06": None,
                "A08": None,
                "evidence": [],
                "qv2": self._qv2_document(origin["compiled"], name, rank) if displayable else None,
            }
            if verified and displayable:
                built = origin["rows"][name][rank]
                evidence = _Evidence(
                    fingerprint({"query_identity": query_identity, "condition": name}),
                    document,
                    fields,
                )
                if built.get("extraction") is not None:
                    view["A06"] = C0Presentation._stage(
                        "A06",
                        {"status": "SUCCEEDED", "reason": None, "result": built["extraction"]},
                        evidence,
                        True,
                    )["result"]
                if built.get("summary") is not None:
                    view["A08"] = C0Presentation._stage(
                        "A08",
                        {"status": "SUCCEEDED", "reason": None, "result": built["summary"]},
                        evidence,
                        True,
                    )["result"]
                view["evidence"] = evidence.items
            conditions[name] = view
        reference = {
            "A06": outcome("A06", row["stages"]["A06"], displayable),
            "A08": outcome("A08", row["stages"]["A08"], displayable),
            "qv2": {
                name: value
                for name in ("C0", "C1-v2")
                if displayable
                and (value := self._qv2_document(origin["compiled"], name, rank)) is not None
            },
        }
        return {
            **self._envelope(origin, query_identity),
            "document": {
                "identity": identity,
                "display": display,
                "content": content,
                "conditions": conditions,
                "c1v2": reference,
                "verification": {
                    "software": origin["software_ok"],
                    "reconstruction_reason": origin["reconstruction_reason"],
                },
                "limitations": list(LIMITATIONS),
            },
        }
