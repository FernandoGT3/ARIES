"""S51 — comparação descritiva pareada C0 × C1-v2 sobre os mesmos 23 documentos.

Reabre as duas condições pelos adaptadores read-only (que usam os validadores
canônicos), exige pareamento exato pelo E23 e calcula apenas concordâncias e
contagens a partir dos resultados primários selados. Concordância não é acurácia
e C0 não é referência. Diagnóstico F, revisão Q e C1-v3 não entram.
"""

from __future__ import annotations

from collections import Counter
from typing import Any

from aries.contracts import ContractError
from aries.preprocessing.contracts import fingerprint

from .c1v2 import C1V2Presentation, outcome
from .presentation import C0Presentation, implementation

PRESENTATION_VERSION = "s51-condition-comparison-v1"
BASELINE, CONDITION = "C0", "C1-v2"
PAIRING_KEYS = ("candidate_id", "prepared_id", "prepared_sha256", "content_sha256")
LABELS = ("relevant", "irrelevant", "abstained", "error")
CATEGORIES = ("NEWS", "SCIENTIFIC_ARTICLE", "OFFICIAL_COMMUNICATION")
LIMITATIONS = (
    "Concordância entre condições não é acurácia: sem gold, quando concordam não se sabe "
    "se estão certas e, quando discordam, não se sabe qual está certa.",
    "C0 não é referência; as condições diferem em método, não só em modelo.",
    "Com poucos pares decididos e raras discordâncias, o kappa de Cohen é instável e "
    "apenas descritivo.",
    "Os códigos de motivo do A05 usam taxonomias diferentes nas duas condições.",
    "A06 e A08 da C1-v2 refletem sobretudo o contrato: rejeições não são extrações ou "
    "resumos ruins, e saídas válidas não são corretas por definição.",
    "Somente resultados primários selados; diagnóstico F, revisão Q e C1-v3 não entram.",
    "Agregados consideram somente pares exibíveis nas duas condições; documentos "
    "redigidos aparecem apenas como identidade e na contagem de redigidos.",
)


def a05_label(stage: dict[str, Any]) -> str:
    result = stage["result"]
    if stage["status"] == "SUCCEEDED" and result["decision"] == "classified":
        return str(result["label"])
    if stage["status"] in {"SUCCEEDED", "ABSTAINED"}:
        return "abstained"
    return "error"


def _overlap(left: list[dict[str, Any]], right: list[dict[str, Any]]) -> bool:
    return any(
        a["field"] == b["field"] and a["start"] < b["end"] and b["start"] < a["end"]
        for a in left
        for b in right
    )


def _terms(stage: dict[str, Any]) -> set[tuple[str, str]] | None:
    if stage["status"] != "SUCCEEDED":
        return None
    return {(m["category"], m["text"].lower()) for m in stage["result"]["mentions"]}


def _spans(stage: dict[str, Any]) -> set[tuple[str, int, int]] | None:
    if stage["status"] != "SUCCEEDED":
        return None
    return {
        (e["span"]["field"], e["span"]["start"], e["span"]["end"])
        for e in stage["result"]["evidence"]
    }


def cohen_kappa(pairs: list[tuple[str, str]]) -> float | None:
    """Concordância entre condições, nunca acurácia; ``None`` quando indefinido."""
    if not pairs:
        return None
    n = len(pairs)
    observed = sum(a == b for a, b in pairs) / n
    left, right = Counter(a for a, _ in pairs), Counter(b for _, b in pairs)
    expected = sum(left[k] * right[k] for k in set(left) | set(right)) / n**2
    return None if expected == 1 else round((observed - expected) / (1 - expected), 3)


def _agreement(c0: str, c1: str) -> str:
    if c0 in {"relevant", "irrelevant"} and c1 in {"relevant", "irrelevant"}:
        return "AGREE" if c0 == c1 else "DISAGREE"
    if c1 == "error":
        return "C1_NO_OBSERVATION"
    return "C0_ABSTAINED"


class Comparison:
    """Comparação pareada; reabre ambas as condições a cada consulta."""

    def __init__(self, baseline: C0Presentation, condition: C1V2Presentation) -> None:
        self.baseline = baseline
        self.condition = condition

    def compare(self) -> dict[str, Any]:
        left = self.baseline._reopen()
        right = self.condition._reopen()
        if left["corpus_sha256"] != right["corpus_sha256"] or len(left["rows"]) != len(
            right["rows"]
        ):
            raise ContractError("S51_PAIRING_MISMATCH")
        rows = []
        decided: list[tuple[str, str]] = []
        crosstab: dict[str, Counter[str]] = {label: Counter() for label in LABELS}
        strata: dict[str, dict[str, Any]] = {
            c: {"documents": 0, "C0": Counter(), "C1-v2": Counter(), "decided": 0, "agree": 0}
            for c in CATEGORIES
        }
        a06: Counter[str] = Counter()
        a08: Counter[str] = Counter()
        redacted = 0
        for (id0, r0, source, state0, reason0), entry in zip(
            left["rows"], right["rows"], strict=True
        ):
            id1, r1, _, state1, reason1, _ = entry
            if any(r0[key] != r1[key] for key in PAIRING_KEYS):
                raise ContractError("S51_PAIRING_MISMATCH")
            s0, s1 = r0["stages"], r1["stages"]
            l0, l1 = a05_label(s0["A05"]), a05_label(s1["A05"])
            displayable = state0 == "DISPLAYABLE" and state1 == "DISPLAYABLE"
            row: dict[str, Any] = {
                "rank": r0["rank"],
                "candidate_id": r0["candidate_id"],
                "category": r0["category"],
                "display_state": "DISPLAYABLE" if displayable else "REDACTED",
                "display_reason": None if displayable else (reason0 or reason1),
                "title": source["prepared"].get("normalized_title")
                if displayable and "normalized_title" in source["fields"]
                else None,
                "query_identities": {BASELINE: id0, CONDITION: id1},
            }
            if not displayable:
                # Redigido não entra em agregados: em estratos pequenos, contagens
                # permitiriam deduzir o resultado do documento por subtração.
                redacted += 1
                rows.append(row)
                continue
            crosstab[l0][l1] += 1
            stratum = strata[r0["category"]]
            stratum["documents"] += 1
            stratum["C0"][l0] += 1
            stratum["C1-v2"][l1] += 1
            agreement = _agreement(l0, l1)
            if agreement in {"AGREE", "DISAGREE"}:
                decided.append((l0, l1))
                stratum["decided"] += 1
                stratum["agree"] += agreement == "AGREE"
            o06 = (outcome("A06", s0["A06"]), outcome("A06", s1["A06"]))
            o08 = (outcome("A08", s0["A08"]), outcome("A08", s1["A08"]))
            t0, t1 = _terms(s0["A06"]), _terms(s1["A06"])
            p0, p1 = _spans(s0["A08"]), _spans(s1["A08"])
            ran0, ran1 = (not o.startswith("SKIPPED") for o in o06)
            a06["both_executed"] += ran0 and ran1
            a06["only_C0"] += ran0 and not ran1
            a06["only_C1-v2"] += ran1 and not ran0
            if ran0 and ran1:
                a06[f"both_C0_{o06[0]}"] += 1
                a06[f"both_C1-v2_{o06[1]}"] += 1
                if t0 is not None and t1 is not None:
                    a06["both_valid"] += 1
                    a06["shared_terms_documents"] += bool(t0 & t1)
            for name, value in (("C0", o08[0]), ("C1-v2", o08[1])):
                a08[f"{name}_{value}"] += 1
            a08["both_valid"] += p0 is not None and p1 is not None
            a08["shared_span_documents"] += bool(p0 and p1 and p0 & p1)
            ev0 = s0["A05"]["result"]["evidence"] if s0["A05"]["result"] else []
            ev1 = s1["A05"]["result"]["evidence"] if s1["A05"]["result"] else []
            row["A05"] = {
                BASELINE: l0,
                CONDITION: l1,
                "agreement": agreement,
                "evidence_overlap": _overlap(ev0, ev1) if ev0 and ev1 else None,
            }
            row["A06"] = {
                BASELINE: o06[0],
                CONDITION: o06[1],
                "shared_terms": len(t0 & t1) if t0 is not None and t1 is not None else None,
            }
            row["A08"] = {
                BASELINE: o08[0],
                CONDITION: o08[1],
                "shared_spans": len(p0 & p1) if p0 is not None and p1 is not None else None,
            }
            rows.append(row)
        agreements = sum(a == b for a, b in decided)
        exact = sum(crosstab[label][label] for label in LABELS)
        return {
            "presentation_version": PRESENTATION_VERSION,
            "presentation_sha256": fingerprint(implementation()),
            "baseline": BASELINE,
            "condition": CONDITION,
            "query_identity": None,
            "corpus_sha256": left["corpus_sha256"],
            "baseline_plan_sha256": left["results"]["plan_sha256"],
            "condition_manifest_sha256": self.condition.manifest_sha256,
            "pairing": {
                "documents": len(rows),
                "compared": len(rows) - redacted,
                "redacted": redacted,
                "keys": list(PAIRING_KEYS),
                "exact": True,
            },
            "a05": {
                "labels": list(LABELS),
                "crosstab": {
                    label: {other: crosstab[label][other] for other in LABELS} for label in LABELS
                },
                "decided_pairs": len(decided),
                "decided_agreements": agreements,
                "cohen_kappa": cohen_kappa(decided),
                "exact_agreements": exact,
                "by_stratum": [
                    {
                        "category": category,
                        "documents": strata[category]["documents"],
                        BASELINE: {k: strata[category]["C0"][k] for k in LABELS},
                        CONDITION: {k: strata[category]["C1-v2"][k] for k in LABELS},
                        "decided_pairs": strata[category]["decided"],
                        "decided_agreements": strata[category]["agree"],
                    }
                    for category in CATEGORIES
                ],
            },
            "a06": dict(sorted(a06.items())),
            "a08": dict(sorted(a08.items())),
            "scientific_evaluation": "NOT_PERFORMED",
            "metrics": None,
            "rows": rows,
            "limitations": list(LIMITATIONS),
        }
