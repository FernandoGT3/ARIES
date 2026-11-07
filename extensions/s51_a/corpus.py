"""Seleção prospectiva por referência, sem aquisição, preparação ou inferência."""

from datetime import date, datetime, timezone
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit, urlunsplit

from functional_batch.admission import CATEGORIES, related, validate_identity
from prospective_batch.admission import boundary, text
from s39_p.storage import create, save, unseal

from aries.annotation.contracts import CandidateExample
from aries.annotation.selection import publication_interval, ranking_key
from aries.calibration_selection.selector import Option, choose, verify_preference
from aries.classification.contracts import digest, instant_from_json, object_fields
from aries.contracts import ContractError, RawDocument
from aries.extraction.workflow import file_hash
from aries.preprocessing import PreparedDocument
from aries.preprocessing.contracts import fingerprint

SCHEMA = "s51-prospective-corpus-v1"
SCHEMA_V2 = "s51-prospective-corpus-v2"
POLICY_V2 = "s51-exploratory-23-v2"
PURPOSE = "S51_PROTOCOL_A_INTERNAL_REVIEW"
INVENTORIES = {
    "P0_PILOTS",
    "R1",
    "CALIBRATION_60",
    "HISTORICAL_FIXTURES_S47_S49",
    "PROSPECTIVE_EXCLUSIONS",
}


def protocol_hash() -> str:
    return file_hash(Path(__file__).resolve().parents[2] / "docs/s51-a-protocol-a-v1.md")


def protocol_path(schema: str) -> str:
    if schema == SCHEMA:
        return "docs/s51-a-protocol-a-v1.md"
    if schema == SCHEMA_V2:
        return "docs/s51-a-protocol-a-v2.md"
    raise ContractError("S51_SCOPE_INVALID")


def protocol_digest(schema: str) -> str:
    path = protocol_path(schema)
    return (
        protocol_hash()
        if schema == SCHEMA
        else file_hash(Path(__file__).resolve().parents[2] / path)
    )


def selection_design(schema: str) -> tuple[tuple[str, ...], tuple[int, ...]]:
    """Dois desenhos fechados; não aceita políticas ou margens arbitrárias."""
    protocol_path(schema)
    if schema == SCHEMA:
        return CATEGORIES, (10, 10, 10)
    return ("NEWS", "SCIENTIFIC_ARTICLE", "OFFICIAL_COMMUNICATION"), (3, 10, 10)


def implementation() -> dict[str, str]:
    """Produtor específico; mudanças não reinterpretam pacotes previamente selados."""
    root = Path(__file__).resolve().parents[2]
    paths = [
        *Path(__file__).parent.glob("*.py"),
        root / "extensions/functional_batch/admission.py",
        root / "extensions/prospective_batch/admission.py",
        root / "extensions/s39_p/storage.py",
        root / "extensions/s37_p/storage.py",
    ]
    paths += [
        p
        for package in (
            "src/aries/annotation",
            "src/aries/classification",
            "src/aries/preprocessing",
            "src/aries/calibration_selection",
            "src/aries/calibration_capacity",
        )
        for p in (root / package).glob("*.py")
    ]
    paths.append(root / "src/aries/contracts.py")
    return {str(p.relative_to(root)): file_hash(p) for p in sorted(paths)}


def frozen_dependencies(request: dict[str, Any]) -> None:
    """Confere arquivos externos por hashes congelados, sem reinterpretar o pacote."""
    for reference in request["inventories"].values():
        inventory = unseal(Path(reference["path"]))
        if fingerprint(inventory) != reference["sha256"]:
            raise ContractError("S51_INVENTORY_CHANGED")
        coverage = unseal(Path(inventory["coverage_reference"]))
        if fingerprint(coverage) != inventory["coverage_sha256"]:
            raise ContractError("S51_COVERAGE_EVIDENCE_CHANGED")


def canonical_alias(value: str) -> str:
    """Normalização conservadora; não infere equivalência entre URLs diferentes."""
    text(value)
    kind, sep, body = value.partition(":")
    if not sep or kind not in {"doi", "pmid", "url", "canonical"} or not body.strip():
        raise ContractError("S51_ALIAS_INVALID")
    if kind == "doi":
        body = body.removeprefix("https://doi.org/").lower().strip()
        if not body.startswith("10.") or "/" not in body:
            raise ContractError("S51_DOI_INVALID")
    elif kind == "pmid":
        if not body.isdigit():
            raise ContractError("S51_PMID_INVALID")
        body = str(int(body))
    elif kind == "url":
        parsed = urlsplit(body)
        if parsed.scheme not in {"http", "https"} or not parsed.hostname or parsed.username:
            raise ContractError("S51_URL_INVALID")
        body = urlunsplit((parsed.scheme, parsed.netloc.lower(), parsed.path, parsed.query, ""))
    return kind + ":" + body


def identity_record(value: dict[str, Any]) -> None:
    object_fields(value, {"identity", "aliases", "group_evidence"})
    validate_identity(value["identity"])
    text(value["group_evidence"])
    if not isinstance(value["aliases"], list) or not value["aliases"]:
        raise ContractError("S51_ALIASES_REQUIRED")
    aliases = [canonical_alias(a) for a in value["aliases"]]
    if len(aliases) != len(set(aliases)):
        raise ContractError("S51_DUPLICATE_ALIAS")


def overlaps(a: dict[str, Any], b: dict[str, Any]) -> bool:
    return related(a["identity"], b["identity"]) or bool(
        {canonical_alias(v) for v in a["aliases"]} & {canonical_alias(v) for v in b["aliases"]}
    )


@boundary
def inspect(request: dict[str, Any], *, now: datetime | None = None) -> dict[str, Any]:
    """Valida entradas e inventários completos; nunca consulta predictions."""
    now = now or datetime.now(timezone.utc)
    object_fields(request, {"schema", "mode", "policy", "candidates", "inventories"})
    categories, margins = selection_design(request["schema"])
    quotas = dict(zip(categories, margins, strict=True))
    total = sum(margins)
    if request["mode"] not in {"TEST_ONLY", "REAL_DOCUMENT"}:
        raise ContractError("S51_SCOPE_INVALID")
    policy = object_fields(
        request["policy"],
        {
            "protocol_sha256",
            "seed",
            "languages",
            "start",
            "end",
            "sources",
            "queries",
            "quotas",
            "selection_basis",
            "version",
        },
    )
    digest(policy["protocol_sha256"])
    if policy["protocol_sha256"] != protocol_digest(request["schema"]):
        raise ContractError("S51_PROTOCOL_VERSION_MISMATCH")
    for key in ("seed", "version"):
        text(policy[key])
    if policy["selection_basis"] != "BEFORE_PREDICTIONS":
        raise ContractError("S51_OUTPUT_GUIDED_SELECTION_FORBIDDEN")
    for key in ("languages", "sources", "queries"):
        if not isinstance(policy[key], list) or not policy[key]:
            raise ContractError("S51_SELECTION_DECISION_MISSING")
        for value in policy[key]:
            text(value)
        if len(set(policy[key])) != len(policy[key]):
            raise ContractError("S51_POLICY_DUPLICATE")
    if policy["quotas"] != quotas or any(type(v) is not int for v in policy["quotas"].values()):
        raise ContractError("S51_QUOTAS_INVALID")
    if request["schema"] == SCHEMA_V2 and any(
        policy[key] != expected
        for key, expected in {
            "version": POLICY_V2,
            "seed": "20261106",
            "languages": ["en"],
            "start": "2026-09-01",
            "end": "2026-10-31",
        }.items()
    ):
        raise ContractError("S51_POLICY_VERSION_MISMATCH")
    start, end = date.fromisoformat(policy["start"]), date.fromisoformat(policy["end"])
    if start > end:
        raise ContractError("S51_WINDOW_INVALID")
    if set(request["inventories"]) != INVENTORIES:
        raise ContractError("S51_INVENTORY_COVERAGE_REQUIRED")
    reserved = []
    for name, reference in request["inventories"].items():
        object_fields(reference, {"path", "sha256"})
        inventory = unseal(Path(reference["path"]))
        if fingerprint(inventory) != reference["sha256"]:
            raise ContractError("S51_INVENTORY_CHANGED")
        object_fields(
            inventory, {"name", "mode", "coverage_reference", "coverage_sha256", "members"}
        )
        text(inventory["coverage_reference"])
        if inventory["name"] != name or inventory["mode"] != request["mode"]:
            raise ContractError("S51_INVENTORY_SCOPE_MISMATCH")
        members = inventory["members"]
        if not isinstance(members, list) or not members:
            raise ContractError("S51_INVENTORY_INCOMPLETE")
        expected = {
            "CALIBRATION_60": 60,
            "HISTORICAL_FIXTURES_S47_S49": 8,
            "PROSPECTIVE_EXCLUSIONS": 7,
        }
        if name in expected and len(members) != expected[name]:
            raise ContractError("S51_INVENTORY_INCOMPLETE")
        if len({fingerprint(m["identity"]) for m in members}) != len(members):
            raise ContractError("S51_INVENTORY_DUPLICATE")
        for member in members:
            identity_record(member)
        # Alias curation is supplemental: the original inventory identities cannot change.
        original = unseal(Path(inventory["coverage_reference"]))
        if fingerprint(original) != inventory["coverage_sha256"]:
            raise ContractError("S51_COVERAGE_EVIDENCE_CHANGED")
        original_members = original.get(
            "excluded_identities" if name == "PROSPECTIVE_EXCLUSIONS" else "members"
        )
        if not isinstance(original_members, list):
            raise ContractError("S51_COVERAGE_EVIDENCE_REQUIRED")
        for member in original_members:
            validate_identity(member)
        if sorted(original_members, key=fingerprint) != sorted(
            [member["identity"] for member in members], key=fingerprint
        ):
            raise ContractError("S51_ORIGINAL_INVENTORY_MISMATCH")
        reserved.extend(members)
    candidates = request["candidates"]
    if not isinstance(candidates, list):
        raise ContractError("S51_CANDIDATES_REQUIRED")
    decisions, eligible, seen = [], [], set()
    for row in candidates:
        object_fields(
            row,
            {
                "candidate",
                "raw",
                "prepared",
                "record",
                "category",
                "origin",
                "purpose",
                "valid_until",
                "revoked",
                "content_scope",
                "fields",
            },
        )
        candidate = CandidateExample.from_mapping(row["candidate"])
        doc = PreparedDocument.from_mapping(row["prepared"])
        raw = RawDocument.from_mapping(row["raw"])
        candidate.prepared.validate(doc)
        identity_record(row["record"])
        ident = row["record"]["identity"]
        if canonical_alias("url:" + raw.original_url) not in {
            canonical_alias(a) for a in row["record"]["aliases"]
        }:
            raise ContractError("S51_SOURCE_ALIAS_REQUIRED")
        if (
            not doc.matches_source(raw)
            or ident
            != {
                "document_id": doc.source_document_id,
                "document_version": doc.source_document_version,
                "source_id": raw.source_id,
                "external_id": raw.external_id,
                "raw_sha256": doc.input_sha256,
                "prepared_sha256": doc.output_sha256,
                "content_sha256": doc.content_sha256,
                "duplicate_group": candidate.group_id,
            }
            or candidate.source_id != raw.source_id
            or candidate.language != doc.language
        ):
            raise ContractError("S51_IDENTITY_MISMATCH")
        if candidate.example_id in seen:
            raise ContractError("S51_CANDIDATE_ID_CONFLICT")
        seen.add(candidate.example_id)
        if (
            row["category"] not in CATEGORIES
            or row["origin"]
            != {"TEST_ONLY": "NEW_AUTHOR_FIXTURE", "REAL_DOCUMENT": "REAL_DOCUMENT"}[
                request["mode"]
            ]
        ):
            raise ContractError("S51_ORIGIN_OR_CATEGORY_INVALID")
        if row["content_scope"] not in {"title", "abstract", "editorial_excerpt"}:
            raise ContractError("S51_CONTENT_SCOPE_INVALID")
        if (
            not isinstance(row["fields"], list)
            or not set(row["fields"]) <= {"normalized_title", "prepared_text"}
            or not {k for k in ("normalized_title", "prepared_text") if getattr(doc, k)}
            <= set(row["fields"])
        ):
            raise ContractError("S51_FIELDS_NOT_AUTHORIZED")
        if type(row["revoked"]) is not bool:
            raise ContractError("S51_REVOCATION_REQUIRED")
        interval = publication_interval(raw.published_at_raw)
        reason = "ELIGIBLE"
        if (
            candidate.rights is None
            or not candidate.rights.internal_allowed
            or row["purpose"] != PURPOSE
            or row["revoked"]
            or instant_from_json(row["valid_until"]) <= now
        ):
            reason = "RIGHTS_MISSING_OR_INCOMPATIBLE"
        elif candidate.governance_status not in {"allowed_internal", "redistributable"}:
            reason = "RIGHTS_MISSING_OR_INCOMPATIBLE"
        elif raw.source_id not in policy["sources"] or doc.language not in policy["languages"]:
            reason = "SOURCE_OR_LANGUAGE_EXCLUDED"
        elif interval is None or not start <= interval[0] <= interval[1] <= end:
            reason = "PUBLICATION_WINDOW_UNPROVEN"
        elif any(overlaps(row["record"], member) for member in reserved):
            reason = "RESERVED_OR_RAG_COLLISION"
        decision = {"id": candidate.example_id, "reason": reason, "category": row["category"]}
        decisions.append(decision)
        if reason == "ELIGIBLE":
            eligible.append((ranking_key(candidate, policy["seed"]), row, decision))
    # Propagate reserved collisions through every candidate, even ineligible bridge records.
    pending = [r["record"] for r in candidates]
    changed = True
    while changed:
        changed = False
        for record in pending[:]:
            if any(overlaps(record, member) for member in reserved):
                reserved.append(record)
                pending.remove(record)
                changed = True
    for _, row, decision in eligible:
        if any(overlaps(row["record"], member) for member in reserved):
            decision["reason"] = "RESERVED_OR_RAG_COLLISION"
    eligible = [e for e in eligible if e[2]["reason"] == "ELIGIBLE"]
    selected: list[dict[str, Any]] = []
    counts = {c: 0 for c in CATEGORIES}
    # Connected components include unselected bridge documents, preventing transitive leakage.
    groups = list(range(len(candidates)))
    positions = {r["candidate"]["example_id"]: i for i, r in enumerate(candidates)}

    def root(i: int) -> int:
        while groups[i] != i:
            i = groups[i]
        return i

    for i, a in enumerate(candidates):
        for j, b in enumerate(candidates[:i]):
            if overlaps(a["record"], b["record"]):
                groups[root(i)] = root(j)
    order = sorted(range(len(eligible)), key=lambda i: eligible[i][0])
    options = [
        Option(
            categories.index(eligible[i][1]["category"]), str(root(positions[eligible[i][2]["id"]]))
        )
        for i in order
    ]
    # Reuse S21's exact oracle: one source margin, three populated stratum cells.
    exact = choose(options, (total, 0), (*margins, 0))
    if exact is not None:
        verify_preference(options, exact, (total, 0), (*margins, 0))
    chosen_groups = set()
    for pos, i in enumerate(order):
        _, row, decision = eligible[i]
        category = row["category"]
        group = root(positions[decision["id"]])
        if group in chosen_groups:
            decision["reason"] = "RELATED_CANDIDATE_EXCLUDED"
        elif counts[category] >= quotas[category]:
            decision["reason"] = "QUOTA_REACHED"
        elif exact is not None and pos not in exact:
            decision["reason"] = "EXACT_QUOTA_LOOKAHEAD"
        else:
            chosen_groups.add(group)
            selected.append(row)
            counts[category] += 1
            decision["reason"] = "SELECTED"
    return {
        "schema": request["schema"],
        "software_sha256": fingerprint(implementation()),
        "request_sha256": fingerprint(request),
        "counts": counts,
        "selected": [r["candidate"]["example_id"] for r in selected],
        "decisions": sorted(decisions, key=lambda d: d["id"]),
        "status": "READY_FOR_FREEZE_REVIEW" if len(selected) == total else "BLOCKED_QUOTAS",
        "execution_authorization": False,
        "scientific_evaluation": "NOT_PERFORMED",
    }


@boundary
def validate_approval(
    request: dict[str, Any], report: dict[str, Any], approval: dict[str, Any], now: datetime
) -> None:
    selection_design(request["schema"])
    approval_schema = (
        "s51-corpus-freeze-approval-v1"
        if request["schema"] == SCHEMA
        else "s51-corpus-freeze-approval-v2"
    )
    object_fields(
        approval,
        {
            "schema",
            "kind",
            "approved_by",
            "reference",
            "request_sha256",
            "report_sha256",
            "expires_at",
            "revoked",
            "allow_freeze",
        },
    )
    for key in ("approved_by", "reference"):
        text(approval[key])
    if (
        approval["schema"] != approval_schema
        or report["schema"] != request["schema"]
        or approval["kind"]
        != {"TEST_ONLY": "TEST_ONLY", "REAL_DOCUMENT": "HUMAN_DECISION"}[request["mode"]]
        or approval["request_sha256"] != fingerprint(request)
        or approval["report_sha256"] != fingerprint(report)
        or approval["revoked"] is not False
        or approval["allow_freeze"] is not True
        or instant_from_json(approval["expires_at"]) <= now
        or report["status"] != "READY_FOR_FREEZE_REVIEW"
    ):
        raise ContractError("S51_FREEZE_NOT_AUTHORIZED")


@boundary
def freeze(request: dict[str, Any], approval: dict[str, Any], output: Path) -> dict[str, Any]:
    """Decisão específica congela seleção, não concede processamento ou LIVE."""
    now = datetime.now(timezone.utc)
    report = inspect(request, now=now)
    validate_approval(request, report, approval, now)
    value = {
        "request": request,
        "report": report,
        "approval": approval,
        "frozen_at": now.isoformat(),
        "schema": request["schema"],
        "producer": {
            "software": implementation(),
            "protocol": {
                "path": protocol_path(request["schema"]),
                "sha256": protocol_digest(request["schema"]),
            },
        },
    }
    create(output)
    save(output / "corpus.json", value)
    return reopen(output)


@boundary
def reopen(output: Path) -> dict[str, Any]:
    """Confere pacote e dependências congeladas sem reinterpretar produtor histórico."""
    value = unseal(output / "corpus.json")
    object_fields(value, {"request", "report", "approval", "frozen_at", "schema", "producer"})
    at = instant_from_json(value["frozen_at"])
    producer = object_fields(value["producer"], {"software", "protocol"})
    protocol = object_fields(producer["protocol"], {"path", "sha256"})
    if protocol["path"] != protocol_path(value["schema"]):
        raise ContractError("S51_PROTOCOL_IDENTITY_INVALID")
    digest(protocol["sha256"])
    if (
        not isinstance(producer["software"], dict)
        or not producer["software"]
        or any(not isinstance(path, str) or not path for path in producer["software"])
    ):
        raise ContractError("S51_PRODUCER_IDENTITY_INVALID")
    for sha256 in producer["software"].values():
        digest(sha256)
    report = value["report"]
    if (
        value["schema"] != value["request"]["schema"]
        or value["request"]["policy"]["protocol_sha256"] != protocol["sha256"]
        or report["software_sha256"] != fingerprint(producer["software"])
        or report["request_sha256"] != fingerprint(value["request"])
    ):
        raise ContractError("S51_FREEZE_IDENTITY_MISMATCH")
    frozen_dependencies(value["request"])
    a = value["approval"]
    validate_approval(value["request"], report, a, at)
    # O produtor corrente só pode revalidar semanticamente o que ele próprio criou.
    # Um produtor futuro confere envelope/dependências e usa a identidade hash-pinned.
    if (
        fingerprint(implementation()) == report["software_sha256"]
        and protocol_digest(value["schema"]) == protocol["sha256"]
    ):
        if inspect(value["request"], now=at) != report:
            raise ContractError("S51_FREEZE_INTEGRITY")
    return value
