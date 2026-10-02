"""Enumeração antes de materialização; recibos e entrada S18 preservados para replay."""

import json
import time
from dataclasses import replace
from hashlib import sha256
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, urljoin, urlsplit
from urllib.robotparser import RobotFileParser

from aries.annotation.audited import AuditedSamplerInput, load_audited_input
from aries.annotation.selection import STRATA, selection_metadata, validate_plan
from aries.annotation.workflow import write_artifact
from aries.classification.contracts import object_fields
from aries.classification.corpus import read_json
from aries.collection import CollectionError
from aries.contracts import ContractError, RawDocument
from aries.ecdc_capacity.listing import VERSION, Listing, frame_summary
from aries.historical_pool import ContentPermission, observed_fingerprint
from aries.persistence.prepared_sqlite import SQLitePreparedDocumentRepository
from aries.persistence.sqlite import SQLiteDocumentRepository
from aries.preprocessing.contracts import fingerprint
from aries.reaudit.artifacts import AuditStore, instant
from aries.reaudit.ecdc import (
    HOST,
    QUERIES,
    TERMS,
    Page,
    article_evidence,
    published_day,
    search_url,
)
from aries.reaudit.http import OfficialClient
from aries.reaudit.policy import resolve_rights
from aries.reaudit.report import build_report, load_items


def configuration(data: object, plan: object) -> dict[str, Any]:
    optional = (
        {"listing_parser_version"}
        if isinstance(data, dict) and "listing_parser_version" in data
        else set()
    )
    config = object_fields(
        data,
        {
            "strategy_version",
            "request_budget",
            "max_pages_per_query",
            "request_interval_seconds",
            "selection_plan_sha256",
        }
        | optional,
    )
    if config["strategy_version"] != "ecdc-capacity-v1" or config[
        "selection_plan_sha256"
    ] != fingerprint(validate_plan(plan)):
        raise ContractError("ecdc-capacity: plano/seed/configuração divergente")
    if config.get("listing_parser_version", "ecdc-listing-v1") not in {
        "ecdc-listing-v1",
        "ecdc-listing-v2",
    }:
        raise ContractError("ecdc-capacity: parser desconhecido")
    for key, low, high in [
        ("request_budget", 1, 300),
        ("max_pages_per_query", 1, 30),
        ("request_interval_seconds", 2, 60),
    ]:
        if type(config[key]) is not int or not low <= config[key] <= high:
            raise ContractError("ecdc-capacity: limite inválido")
    return config


def enumerate_frame(
    store: AuditStore, client: OfficialClient, robots: RobotFileParser, config: dict[str, Any]
) -> tuple[list[dict[str, Any]], dict[str, str]]:
    pages: list[dict[str, Any]] = []
    endings: dict[str, str] = {}
    for stratum in QUERIES:
        url = search_url(stratum)
        if config.get("listing_parser_version") == "ecdc-listing-v2":
            url = url.replace("+", "%20")
        for _ in range(config["max_pages_per_query"]):
            if not robots.can_fetch("ARIES", url):
                endings[stratum] = "ROBOTS_DISALLOWED"
                break
            try:
                payload = client.get(url)
                metadata = Listing(payload).metadata()
            except (CollectionError, UnicodeError) as error:
                endings[stratum] = (
                    error.code if isinstance(error, CollectionError) else "INVALID_HTML_ENCODING"
                )
                break
            days = [
                published_day(r["date"]) for r in metadata["rows"] if r["category"] == "ct-news"
            ]
            known = [d for d in days if d]
            page = {
                "schema_version": "official-listing-receipt-v1",
                "url": url,
                "stratum": stratum,
                "parameters": parse_qs(urlsplit(url).query, keep_blank_values=True),
                "metadata": metadata,
                "http_receipt_id": store.receipts[-1]["receipt_id"],
                "response_sha256": sha256(payload).hexdigest(),
                "collected_at": store.receipts[-1]["finished_at"],
                "observed_period": [min(known), max(known)] if known else None,
                "result_count": len(metadata["rows"]),
                "first_identity": metadata["rows"][0]["url"] if metadata["rows"] else None,
                "last_identity": metadata["rows"][-1]["url"] if metadata["rows"] else None,
            }
            page["listing_sha256"] = fingerprint(page)
            write_artifact(store.directory / f"listing-{len(pages):04d}.json", page)
            pages.append(page)
            summary = frame_summary(
                pages, {}, broader=config.get("listing_parser_version") == "ecdc-listing-v2"
            )
            end = summary["terminations"][stratum]
            if end != "NOT_VISITED":
                endings[stratum] = end
                break
            url = urljoin(url, metadata["next"])
        else:
            endings[stratum] = "PAGE_BUDGET_EXHAUSTED"
        if client.blocked or endings.get(stratum) == "REQUEST_BUDGET_EXHAUSTED":
            break
    return pages, endings


def acquire(
    base: Path,
    audits: list[Path],
    output: Path,
    plan: object,
    config_data: object,
    *,
    client: OfficialClient | None = None,
    overrides: tuple[ContentPermission, ...] = (),
) -> None:
    config = configuration(config_data, plan)
    baseline = load_audited_input(base, audits, plan)
    grants = {(r.source_id, r.external_id, r.observed_sha256): r for r in overrides}
    if len(grants) != len(overrides) or any(r.source_id != "ecdc_news" for r in overrides):
        raise ContractError("ecdc-capacity: overrides duplicados ou de outra fonte")

    def rights_resolver(
        raw: RawDocument, evidence: dict[str, Any]
    ) -> tuple[dict[str, Any], ContentPermission]:
        override = grants.get((raw.source_id, raw.external_id or "", observed_fingerprint(raw)))
        return resolve_rights(raw, evidence, override=override)

    store = AuditStore(output, rights_resolver=rights_resolver)
    client = client or OfficialClient(
        budget=config["request_budget"],
        sleep=lambda seconds: time.sleep(max(float(config["request_interval_seconds"]), seconds)),
    )
    if client.receipts or client.budget != config["request_budget"]:
        raise ContractError("ecdc-capacity: transporte deve iniciar com orçamento exato")
    client.save_receipt = store.receipt
    started = instant()
    pages: list[dict[str, Any]] = []
    endings: dict[str, str] = {}
    failures: list[dict[str, str]] = []
    items = []
    terms_sha = None
    access: dict[str, Any] = {}
    robots = RobotFileParser()
    try:
        payload = client.get(HOST + "/robots.txt")
        rules = payload.decode("utf-8")
        robots.parse(rules.splitlines())
        access = {
            "robots": {
                "rules": rules,
                "receipt_id": store.receipts[-1]["receipt_id"],
                "sha256": sha256(payload).hexdigest(),
            }
        }
        if not robots.can_fetch("ARIES", TERMS):
            raise CollectionError("ROBOTS_DISALLOWED")
        payload = client.get(TERMS)
        links = Page(payload).links
        if not {
            "https://creativecommons.org/licenses/by/4.0/deed.en",
            "https://creativecommons.org/licenses/by/4.0/legalcode.en",
        } <= set(links):
            raise CollectionError("ECDC_TERMS_CHANGED")
        terms_sha = sha256(payload).hexdigest()
        access["terms"] = {
            "receipt_id": store.receipts[-1]["receipt_id"],
            "sha256": terms_sha,
            "license_links": sorted(
                link for link in links if link.startswith("https://creativecommons.org/licenses/")
            ),
        }
        pages, endings = enumerate_frame(store, client, robots, config)
    except (CollectionError, UnicodeError) as error:
        failures.append(
            {
                "status": error.code
                if isinstance(error, CollectionError)
                else "INVALID_HTML_ENCODING",
                "stage": "access",
            }
        )
    summary = frame_summary(
        pages, endings, broader=config.get("listing_parser_version") == "ecdc-listing-v2"
    )
    existing = {r["external_id"] for r in baseline.rows if r["source_id"] == "ecdc_news"}
    # URLs únicas em ordem estável. Nunca para ao satisfazer quotas nem consulta texto/labels.
    targets = sorted(set(summary["candidate_origins"]) - existing)
    if terms_sha and not client.blocked:
        with (
            SQLiteDocumentRepository(output / "raw.sqlite3") as rr,
            SQLitePreparedDocumentRepository(output / "prepared.sqlite3") as pr,
        ):
            for url in targets:
                try:
                    if not robots.can_fetch("ARIES", url):
                        raise CollectionError("ROBOTS_DISALLOWED")
                    payload = client.get(url)
                    page = Page(payload)
                    if not page.news_article or page.meta.get("og:type") != "News":
                        raise CollectionError("CATEGORY_UNVERIFIED")
                    raw, temporal, rights = article_evidence(payload, url, None, terms_sha)
                    temporal["receipt_id"] = store.receipts[-1]["receipt_id"]
                    items.append(
                        store.item(
                            raw,
                            previous=None,
                            temporal=temporal,
                            rights=rights,
                            origins=summary["candidate_origins"][url],
                            raw_repo=rr,
                            prepared_repo=pr,
                        )
                    )
                except (CollectionError, UnicodeError) as error:
                    code = (
                        error.code
                        if isinstance(error, CollectionError)
                        else "INVALID_HTML_ENCODING"
                    )
                    failures.append({"status": code, "stage": "materialization", "url": url})
                    if client.blocked or code == "REQUEST_BUDGET_EXHAUSTED":
                        break
    frame = {
        "schema_version": VERSION,
        "config": config,
        "config_sha256": fingerprint(config),
        "baseline_view_sha256": baseline.view_sha256,
        "baseline_source_artifacts": list(baseline.source_artifacts),
        "software_sha256": fingerprint(read_json(output / "software.json")),
        "access": access,
        "listings": [p["listing_sha256"] for p in pages],
        "endings": endings,
        "failures": failures,
        "started_at": started,
        "finished_at": instant(),
        "calibration_sample": "NOT_CREATED",
    }
    frame["frame_sha256"] = fingerprint(frame)
    write_artifact(output / "frame.json", frame)
    store.finish(
        {
            "schema_version": "reaudit-index-v1",
            "source_id": "ecdc_news",
            "base_pool_sha256": baseline.base_pool_sha256,
            "started_at": started,
            "finished_at": frame["finished_at"],
            "items": items,
            "discovered": summary["occurrences"],
            "limitations": failures + [{"status": s} for s in summary["issues"]],
            "frame_sha256": frame["frame_sha256"],
            "calibration_sample": "NOT_CREATED",
        }
    )


def load_frame(directory: Path, plan: object) -> tuple[dict[str, Any], dict[str, Any]]:
    frame = read_json(directory / "frame.json")
    object_fields(
        frame,
        {
            "schema_version",
            "config",
            "config_sha256",
            "baseline_view_sha256",
            "baseline_source_artifacts",
            "software_sha256",
            "access",
            "listings",
            "endings",
            "failures",
            "started_at",
            "finished_at",
            "calibration_sample",
            "frame_sha256",
        },
    )
    if (
        frame["schema_version"] != VERSION
        or frame["calibration_sample"] != "NOT_CREATED"
        or frame["frame_sha256"]
        != fingerprint({k: v for k, v in frame.items() if k != "frame_sha256"})
    ):
        raise ContractError("ecdc-capacity: frame alterado")
    config = configuration(frame["config"], plan)
    if frame["config_sha256"] != fingerprint(config) or frame["software_sha256"] != fingerprint(
        read_json(directory / "software.json")
    ):
        raise ContractError("ecdc-capacity: software/config alterado")
    receipts = {
        r["receipt_id"]: r
        for p in sorted((directory / "receipts").glob("receipt-*.json"))
        if (r := read_json(p))
    }
    for kind, evidence in frame["access"].items():
        receipt = receipts.get(evidence["receipt_id"], {})
        expected_url = HOST + "/robots.txt" if kind == "robots" else TERMS
        if (
            receipt.get("url") != expected_url
            or receipt.get("response_sha256") != evidence["sha256"]
            or receipt.get("http_status") != 200
            or receipt.get("error_code")
        ):
            raise ContractError("ecdc-capacity: política de acesso sem recibo")
        if (
            kind == "robots"
            and sha256(evidence["rules"].encode()).hexdigest() != evidence["sha256"]
        ):
            raise ContractError("ecdc-capacity: robots alterado")
    pages = [read_json(p) for p in sorted(directory.glob("listing-*.json"))]
    if frame["listings"] != [p["listing_sha256"] for p in pages]:
        raise ContractError("ecdc-capacity: listagem ausente/extra")
    for p in pages:
        object_fields(
            p,
            {
                "schema_version",
                "url",
                "stratum",
                "parameters",
                "metadata",
                "http_receipt_id",
                "response_sha256",
                "collected_at",
                "observed_period",
                "result_count",
                "first_identity",
                "last_identity",
                "listing_sha256",
            },
        )
        object_fields(p["metadata"], {"controls", "rows", "next", "pagination", "current_page"})
        for row in p["metadata"]["rows"]:
            object_fields(row, {"category", "url", "date"})
        receipt = receipts.get(p["http_receipt_id"], {})
        if (
            p["stratum"] not in QUERIES
            or p["schema_version"] != "official-listing-receipt-v1"
            or p["listing_sha256"]
            != fingerprint({k: v for k, v in p.items() if k != "listing_sha256"})
            or receipt.get("url") != p["url"]
            or receipt.get("response_sha256") != p["response_sha256"]
            or receipt.get("http_status") != 200
            or receipt.get("error_code")
            or receipt.get("finished_at") != p["collected_at"]
        ):
            raise ContractError("ecdc-capacity: recibo de listagem divergente")
    return frame, frame_summary(
        pages, frame["endings"], broader=config.get("listing_parser_version") == "ecdc-listing-v2"
    )


def audited_capacity_view(
    base: Path, audits: list[Path], directory: Path, plan: object
) -> tuple[AuditedSamplerInput, dict[str, Any], dict[str, Any]]:
    baseline = load_audited_input(base, audits, plan)
    frame, summary = load_frame(directory, plan)
    if frame["baseline_view_sha256"] != baseline.view_sha256 or frame[
        "baseline_source_artifacts"
    ] != list(baseline.source_artifacts):
        raise ContractError("ecdc-capacity: baseline divergente")
    new_rows, index = load_items(directory, baseline.base_pool_sha256)
    if (
        index.get("frame_sha256") != frame["frame_sha256"]
        or index.get("discovered") != summary["occurrences"]
    ):
        raise ContractError("ecdc-capacity: índice/origens divergentes")
    for row in new_rows:
        if row["source_id"] != "ecdc_news" or row["origins"] != summary["candidate_origins"].get(
            row["external_id"]
        ):
            raise ContractError("ecdc-capacity: materialização sem descoberta")
    view = load_audited_input(base, [*audits, directory], plan)
    candidates = []
    for c in view.candidates:
        data = selection_metadata(c)
        if c.source_id == "ecdc_news" and data["external_id"] in summary["candidate_origins"]:
            strata = {data["sampling_stratum"]} | {
                o["sampling_stratum"] for o in summary["candidate_origins"][data["external_id"]]
            }
            data["sampling_stratum"] = next(s for s in STRATA if s in strata)
            c = replace(c, selection_metadata=json.dumps(data))
        candidates.append(c)
    # Overlay aditivo de origem, sem reescrever item, evidência temporal, raw ou prepared.
    return (
        replace(
            view,
            candidates=tuple(candidates),
            source_artifacts=tuple(sorted((*view.source_artifacts, frame["frame_sha256"]))),
        ),
        frame,
        summary,
    )


def capacity_report(
    view: AuditedSamplerInput, frame: dict[str, Any], summary: dict[str, Any], plan: object
) -> dict[str, Any]:
    policy = validate_plan(plan)
    diagnostic = view.diagnose(policy)
    materialized = {r["external_id"] for r in view.rows if r["source_id"] == "ecdc_news"}
    missing = sorted(set(summary["candidate_origins"]) - materialized)
    pending_temporal = [
        r
        for r in view.rows
        if r["source_id"] == "ecdc_news"
        and r["external_id"] in summary["candidate_origins"]
        and r["temporal"]["status"] not in {"CONSISTENT_IN_WINDOW", "CONSISTENT_OUT_OF_WINDOW"}
    ]
    random_identities = {
        row["url"] for row in summary["occurrences"] if row["sampling_stratum"] == "random_source"
    }
    coverage_gaps = {
        row["external_id"]
        for row in view.rows
        if row["source_id"] == "ecdc_news" and row["temporal"]["temporal_eligible"]
    } - random_identities
    cells = {}
    for stratum in STRATA:
        key = "ecdc_news/" + stratum
        quota = policy["quotas"]["ecdc_news"][stratum]
        deficit = diagnostic["quota_deficits"].get(key, 0)
        cells[stratum] = {
            "eligible": diagnostic["eligible_by_cell"].get(key, 0),
            "quota": quota,
            "capacity_under_sampler": quota - deficit,
            "deficit": deficit,
        }
    blocked = any(
        f["status"] in {"HTTP_401", "HTTP_403", "HTTP_429", "HOST_STOPPED", "TLS_ERROR"}
        for f in frame["failures"]
    ) or any(
        v in {"HTTP_401", "HTTP_403", "HTTP_429", "HOST_STOPPED", "TLS_ERROR"}
        for v in frame["endings"].values()
    )
    complete = (
        summary["sufficiently_exhaustive"]
        and not missing
        and not pending_temporal
        and not coverage_gaps
        and not frame["failures"]
        and set(frame["access"]) == {"robots", "terms"}
    )
    if not blocked and all(c["deficit"] == 0 for c in cells.values()):
        verdict = "ECDC_CAPACITY_SUFFICIENT"
    elif complete:
        verdict = "ECDC_CAPACITY_INSUFFICIENT"
    else:
        verdict = "ECDC_CAPACITY_UNRESOLVED"
    rights = sum(
        r["permission"]["internal_storage"] is True
        and r["permission"]["internal_display"] is True
        and r["permission"]["annotation_display"] is True
        for r in view.rows
        if r["source_id"] == "ecdc_news"
    )
    return {
        "schema_version": "ecdc-capacity-report-v1",
        "verdict": verdict,
        "reason_code": "SOURCE_CAPACITY_INSUFFICIENT"
        if verdict == "ECDC_CAPACITY_INSUFFICIENT"
        else verdict,
        "frame_sha256": frame["frame_sha256"],
        "audited_view_sha256": view.view_sha256,
        "frame_coverage": {
            k: summary[k]
            for k in (
                "discovered_occurrences",
                "discovered_unique",
                "duplicates",
                "terminations",
                "sufficiently_exhaustive",
                "issues",
            )
        },
        "candidate_count": len(summary["candidate_origins"]),
        "pending_materialization": len(missing),
        "pending_temporal": len(pending_temporal),
        "known_in_window_missing_from_random_frame": len(coverage_gaps),
        "ecdc_materialized": len(materialized),
        "ecdc_rights_eligible": rights,
        "pool_materialized": len(view.candidates),
        "pool_eligible": diagnostic["eligible_count"],
        "capacity_by_ecdc_stratum": cells,
        "sampler_diagnostic": diagnostic,
        "ready_to_select": verdict == "ECDC_CAPACITY_SUFFICIENT" and diagnostic["ready_to_select"],
        "calibration_sample": "NOT_CREATED",
        "selected_count": 0,
        "scientific_annotation": "NOT_PERFORMED",
        "agreement": "NOT_CALCULATED",
        "scientific_evaluation": "NOT_PERFORMED",
        "human_checkpoint_required": True,
    }


def report(base: Path, audits: list[Path], directory: Path, plan: object) -> dict[str, Any]:
    view, frame, summary = audited_capacity_view(base, audits, directory, plan)
    result = capacity_report(view, frame, summary, plan)
    # Contagens por fonte independem do overlay de estratos; não usar suas células antigas.
    funnel = build_report(base, [*audits, directory], plan)
    if funnel["population"]["ELIGIBLE"]["total"] != result["pool_eligible"]:
        raise ContractError("ecdc-capacity: funil/gates divergentes")
    return {**result, "population": funnel["population"]}
