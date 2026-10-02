"""Evidência temporal auditada ligada ao snapshot, independente do algoritmo amostral."""

import json
from dataclasses import dataclass
from typing import Any

from aries.classification.contracts import PreparedReference, digest
from aries.contracts import ContractError, RawDocument
from aries.preprocessing import PreparedDocument
from aries.preprocessing.contracts import fingerprint, raw_fingerprint

ELIGIBILITY_VERSION = "audited-eligibility-v1"


@dataclass(frozen=True, kw_only=True)
class PublicationGate:
    prepared: PreparedReference
    raw_sha256: str
    audit_item_sha256: str
    temporal_json: str
    receipt_json: str

    @classmethod
    def from_audit(cls, row: dict[str, Any], receipt: dict[str, Any]) -> "PublicationGate":
        return cls(
            prepared=PreparedReference.of(PreparedDocument.from_mapping(row["prepared"])),
            raw_sha256=raw_fingerprint(RawDocument.from_mapping(row["raw"])),
            audit_item_sha256=row["item_sha256"],
            temporal_json=json.dumps(row["temporal"], sort_keys=True),
            receipt_json=json.dumps(receipt, sort_keys=True),
        )

    def validate(self, raw: RawDocument, prepared: PreparedDocument) -> bool:
        from aries.reaudit.ecdc import published_day
        from aries.reaudit.temporal import (
            local_status,
            membership_query,
            temporal_audit,
            verify_translation,
        )

        self.prepared.validate(prepared)
        digest(self.audit_item_sha256)
        if self.raw_sha256 != raw_fingerprint(raw) or not prepared.matches_source(raw):
            raise ContractError("publication: snapshot divergente")
        temporal, receipt = json.loads(self.temporal_json), json.loads(self.receipt_json)
        if temporal.get("policy_version") != "publication-evidence-v1":
            raise ContractError("publication: política desconhecida")
        if raw.source_id == "pubmed":
            if (
                temporal.get("semantics") != "pubmed-dp-pdat"
                or temporal.get("local_publication") != raw.published_at_raw
                or receipt.get("status") != "succeeded"
                or receipt.get("warnings")
                or temporal.get("receipt_id") != receipt.get("receipt_id")
                or raw.external_id not in receipt.get("ids", [])
                or not set(receipt.get("matched_ids", [])) <= set(receipt["ids"])
                or receipt.get("query") != membership_query(tuple(receipt["ids"]))
                or not verify_translation(receipt.get("query_translation"))
            ):
                raise ContractError("publication: recibo PubMed incompatível")
            expected = temporal_audit(
                temporal["previous_publication"],
                {
                    key: temporal[key]
                    for key in ("fields", "local_publication", "identifiers", "pmid_version")
                },
                matched=raw.external_id in receipt["matched_ids"],
            )
            if temporal != {**expected, "receipt_id": receipt["receipt_id"]}:
                raise ContractError("publication: resultado dp divergente")
        elif raw.source_id == "ecdc_news":
            if temporal.get("semantics") == "ecdc-article-published-time":
                state = local_status(published_day(temporal.get("publication_literal")))
                if (
                    temporal.get("publication_literal") != raw.published_at_raw
                    or receipt.get("url") != raw.original_url
                    or receipt.get("error_code") is not None
                    or receipt.get("http_status") != 200
                    or receipt.get("response_sha256") != temporal.get("response_sha256")
                    or receipt.get("receipt_id") != temporal.get("receipt_id")
                ):
                    raise ContractError("publication: recibo ECDC incompatível")
            elif temporal.get("semantics") == "ecdc-rss-pubDate" and temporal.get(
                "verification_error"
            ):
                state = local_status(raw.published_at_raw)
            else:
                raise ContractError("publication: semântica ECDC desconhecida")
            if temporal.get("status") != state or temporal.get("temporal_eligible") != (
                state == "CONSISTENT_IN_WINDOW"
            ):
                raise ContractError("publication: data ECDC divergente")
        else:
            raise ContractError("publication: fonte desconhecida")
        if type(temporal.get("temporal_eligible")) is not bool:
            raise ContractError("publication: resultado temporal obrigatório")
        return bool(temporal["temporal_eligible"])

    @property
    def evidence_sha256(self) -> str:
        return fingerprint(
            [
                self.raw_sha256,
                self.audit_item_sha256,
                json.loads(self.temporal_json),
                json.loads(self.receipt_json),
            ]
        )
