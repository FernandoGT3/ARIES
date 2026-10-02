"""Política por fonte + decisão por artefato; nenhuma licença inferida do domínio."""

import re
from datetime import datetime
from typing import Any

from aries.contracts import ContractError, RawDocument
from aries.historical_pool import ContentPermission, observed_fingerprint
from aries.preprocessing.contracts import fingerprint

POLICY_VERSION = "artifact-rights-v2"
SOURCE_POLICIES: dict[str, dict[str, Any]] = {
    "pubmed": {
        "version": "pubmed-pmc-text-v1",
        "evidence_locator": "https://pmc.ncbi.nlm.nih.gov/tools/developers/",
        "scope": "PubMed title/abstract matched to individually licensed PMC JATS",
        "default": "reference_only",
        "conditions": [
            "exact identity/text",
            "structured item license",
            "attribution",
            "noncommercial internal study",
        ],
    },
    "ecdc_news": {
        "version": "ecdc-editorial-summary-v1",
        "evidence_locator": "https://www.ecdc.europa.eu/en/ecdc-intellectual-property-notices",
        "scope": "ECDC-owned editorial title/description/abstract only",
        "default": "reference_only",
        "conditions": [
            "item ownership and notice verified",
            "no contrary item notice",
            "attribution",
            "exclude third-party/media/attachments/full body",
        ],
    },
}


def _hash(value: object) -> bool:
    return isinstance(value, str) and re.fullmatch(r"[a-f0-9]{64}", value) is not None


def resolve_rights(
    raw: RawDocument,
    evidence: dict[str, Any],
    *,
    override: ContentPermission | None = None,
    observed_sha256: str | None = None,
) -> tuple[dict[str, Any], ContentPermission]:
    """Override é completo: false/null nunca é preenchido novamente pela política."""
    if raw.source_id not in SOURCE_POLICIES or raw.external_id is None:
        raise ContractError("rights: fonte/identidade não suportada")
    observed = observed_sha256 or observed_fingerprint(raw)
    source = SOURCE_POLICIES[raw.source_id]
    checked = datetime.fromisoformat(evidence["checked_at"])
    license_id = evidence.get("license_id")
    permitted = False
    if raw.source_id == "pubmed":
        permitted = (
            evidence.get("rights_source") == "PMC EFetch JATS"
            and evidence.get("status") == "VERIFIED_TEXT_LICENSE"
            and evidence.get("artifact_match") is True
            and license_id in {"CC-BY-3.0", "CC-BY-4.0", "CC-BY-NC-3.0", "CC-BY-NC-4.0"}
            and re.fullmatch(r"PMC[1-9][0-9]*", evidence.get("pmcid") or "") is not None
            and _hash(evidence.get("response_sha256"))
            and evidence.get("evidence_locator")
            == (
                "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/efetch.fcgi?db=pmc&id="
                + (evidence.get("pmcid") or "")[3:]
            )
        )
    elif raw.source_id == "ecdc_news":
        permitted = (
            evidence.get("status") == "VERIFIED_EDITORIAL_SUMMARY"
            and evidence.get("evidence_locator") == source["evidence_locator"]
            and evidence.get("item_locator") == raw.original_url
            and license_id == "CC-BY-4.0"
            and _hash(evidence.get("terms_sha256"))
            and _hash(evidence.get("response_sha256"))
            and evidence.get("item_notice_status", "no_override_observed") == "no_override_observed"
            and evidence.get("scope", "").startswith(
                "ECDC-authored title and editorial abstract/description only;"
            )
        )
    permissions = {
        "internal_storage": True if permitted else None,
        "internal_display": True if permitted else None,
        "annotation_display": True if permitted else None,
        "redistribution": True if permitted and license_id in {"CC-BY-3.0", "CC-BY-4.0"} else None,
    }
    locator = evidence.get("evidence_locator")
    attribution = (
        f"{raw.source_name}; {raw.original_url}; {license_id}; NFC/whitespace prepared derivative"
        if permitted
        else None
    )
    if override is not None:
        if (override.source_id, override.external_id, override.observed_sha256) != (
            raw.source_id,
            raw.external_id,
            observed,
        ):
            raise ContractError("rights: override de outro artefato")
        if not override.evidence or override.checked_at is None:
            raise ContractError("rights: override exige evidência e instante, inclusive restrição")
        permissions = {name: getattr(override, name) for name in permissions}
        license_id, locator, attribution, checked = (
            override.license_id,
            override.terms_reference,
            override.attribution,
            override.checked_at,
        )
    decision = {
        "policy_version": POLICY_VERSION,
        "source_policy": source,
        "source_policy_sha256": fingerprint(source),
        "item_evidence": evidence,
        "item_override": override.to_mapping() if override else None,
        "permissions": permissions,
        "observed_sha256": observed,
        "license_id": license_id,
        "checked_at": checked.isoformat(),
        "evidence_locator": locator,
        "status": "ITEM_OVERRIDE" if override else evidence.get("status", "UNKNOWN"),
        "grant": all(
            permissions[name] is True
            for name in ("internal_storage", "internal_display", "annotation_display")
        ),
    }
    permission = ContentPermission(
        source_id=raw.source_id,
        external_id=raw.external_id,
        observed_sha256=observed,
        **permissions,
        license_id=license_id,
        terms_reference=locator,
        evidence="rights-evidence-sha256:" + fingerprint(decision),
        checked_at=checked,
        notes="S18: artifact-specific, noncommercial academic internal use; publication separately governed",
        attribution=attribution,
    )
    return decision, permission


def validate_resolution(
    raw: RawDocument, evidence: dict[str, Any], permission: ContentPermission
) -> None:
    override = (
        ContentPermission.from_mapping(evidence["item_override"])
        if evidence.get("item_override") is not None
        else None
    )
    expected, derived = resolve_rights(
        raw,
        evidence["item_evidence"],
        override=override,
        observed_sha256=permission.observed_sha256,
    )
    if evidence != expected or permission != derived:
        raise ContractError("rights: decisão/override/política divergente")
