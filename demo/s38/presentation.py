"""Adaptadores explícitos: nenhuma transformação de bundle ou execução analítica."""

from pathlib import Path
from typing import Any

from demo.s36 import server as legacy
from s37_p import query as prospective
from s37_p.storage import safe

from aries.contracts import ContractError
from aries.functional_pipeline import query as historical

VERSION = "functional-demo-integration-v1"
KINDS = ("HISTORICAL_S35", "PROSPECTIVE_S37")


class Presentation:
    def __init__(self, kind: str, directory: Path) -> None:
        if kind not in KINDS:
            raise ContractError("UNKNOWN_BUNDLE_KIND")
        self.kind = kind
        self.directory = directory

    def checked(self) -> Path:
        directory = safe(self.directory)
        # Também rejeita links internos; os verificadores de origem conferem referências.
        if any(p.is_symlink() for p in directory.rglob("*")):
            raise ContractError("UNSAFE_PATH")
        return directory

    def envelope(self, identity: str | None = None) -> dict[str, Any]:
        return {
            "presentation_version": VERSION,
            "bundle_kind": self.kind,
            "query_identity": identity,
        }

    def document(self, identity: str) -> dict[str, Any]:
        directory = self.checked()
        if self.kind == KINDS[0]:
            analysis = historical.show(directory, identity)
        else:
            analysis = prospective.show(directory, identity)["analysis"]
        analysis["source"]["original_url"] = legacy.safe_url(analysis["source"].get("original_url"))
        return {**self.envelope(identity), "analysis": analysis}

    def overview(self) -> dict[str, Any]:
        directory = self.checked()
        result = (historical if self.kind == KINDS[0] else prospective).inspect(directory)
        details = {}
        for item in result["items"]:
            identity = item["document_id"] if self.kind == KINDS[0] else item["selection_key"]
            analysis = self.document(identity)["analysis"]
            summary = analysis["stages"]["summarization"]["result"]
            classification = analysis["stages"]["classification"]["result"]
            priority = analysis["stages"]["prioritization"]["result"]
            item.update(
                query_identity=identity,
                document_version=analysis["document_version"],
                prepared_id=analysis["prepared_id"],
                source=analysis["source"],
                description=summary["summary"][:180] if summary else None,
                classification_decision=classification["decision"] if classification else None,
                needs_review=priority["requires_human_review"] if priority else None,
            )
            if analysis["prepared_id"] is not None:
                details[analysis["prepared_id"]] = (identity, analysis)
        for item in result["queue"]["review_items"]:
            identity, analysis = details[item["prepared_id"]]
            item.update(
                query_identity=identity,
                document_id=analysis["document_id"],
                document_version=analysis["document_version"],
                decision=analysis["stages"]["prioritization"]["result"]["decision"],
            )
        return {**self.envelope(), **result}

    def evidence(self, identity: str, stage: str, index: int) -> dict[str, Any]:
        directory = self.checked()
        detail = self.document(identity)["analysis"]
        if self.kind == KINDS[0]:
            result = legacy.evidence(directory, identity, stage, index)
        else:
            result = prospective.show(
                directory, identity, evidence_stage=stage, evidence_index=index
            )
        step = "extraction" if stage in {"mentions", "events"} else stage
        payload = detail["stages"][step]["result"]
        candidate = payload[stage if step == "extraction" else "evidence"][index]
        return {
            **self.envelope(identity),
            **result,
            "stage": stage,
            "document_version": detail["document_version"],
            "qualifiers": candidate,
            "priority": detail["stages"]["prioritization"]["result"],
        }
