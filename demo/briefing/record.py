"""Registro selado do Briefing: partes de escrita única, recibo de hashes e reabertura."""

from __future__ import annotations

import json
from collections.abc import Callable
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from briefing_catalog.catalog import Catalog
from briefing_catalog.catalog import reopen as reopen_catalog
from s39_p.storage import create, private, save, unseal

from aries.contracts import ContractError
from aries.preprocessing.contracts import fingerprint

from . import PARTS, SCHEMA
from .build import aries_view, compose

RECEIPT = "receipt.json"


def adapters(config: dict[str, Any], clock: Callable[[], datetime]) -> tuple[Any, ...]:
    """Monta os leitores do portal com os mesmos parâmetros da demonstração D3."""
    import importlib

    from demo.s51.c1v2 import C1V2Presentation
    from demo.s51.c1v3 import C1V3Presentation
    from demo.s51.presentation import C0Presentation

    path = {k: Path(v) for k, v in config.items() if isinstance(v, str) and "sha256" not in k}
    corpus = (path["corpus"], config["corpus_sha256"])
    c0 = C0Presentation(path["c0"], *corpus, clock=clock)
    c1v2 = C1V2Presentation(
        path["c1v2_batch"], path["c1v2_ledger"], *corpus, config["c1v2_manifest_sha256"],
        clock=clock,
    )  # fmt: skip
    a06, a08, iso = (Path(p) for p in config["c1v3_decisions"])
    decisions = (a06, a08, iso)
    c1v3 = C1V3Presentation(
        c1v2,
        path["c1v3_closure"],
        config["c1v3_closure_sha256"],
        decisions,
        path["c1v3_qv2_reveal"],
    )
    sources = importlib.import_module("a09_consultative.sources").Sources(
        *corpus, path["c0"], path["c1v2_batch"], path["c1v2_ledger"],
        config["c1v2_manifest_sha256"],
    )  # fmt: skip
    a09 = importlib.import_module("demo.a09.presentation").A09Presentation(
        path["a09_output"], sources, config["a09_manifest_sha256"], clock=clock
    )
    return c0, c1v2, c1v3, a09


def generate(
    catalog_state: Path,
    views: tuple[Any, Any, Any, Any],
    output: Path,
    *,
    clock: Callable[[], datetime] = lambda: datetime.now(timezone.utc),
) -> dict[str, Any]:
    """Gera o Briefing num diretório novo e devolve o recibo."""
    reopen_catalog(catalog_state)
    catalog = Catalog(private(catalog_state) / "catalog.sqlite3")
    documents, inputs = aries_view(*views)
    parts = compose(catalog, documents, inputs)
    directory = create(output)
    for name in PARTS:
        save(directory / f"{name}.json", parts[name])
    receipt = {
        "schema": SCHEMA,
        "generated_at": clock().isoformat(),
        "parts": {name: fingerprint(parts[name]) for name in PARTS},
        "inputs": parts["overview"]["inputs"],
    }
    save(directory / RECEIPT, receipt)
    return receipt


def reopen(output: Path) -> dict[str, Any]:
    """Confere recibo e partes; devolve as partes reabertas."""
    directory = private(output)
    receipt = unseal(directory / RECEIPT)
    if receipt.get("schema") != SCHEMA or set(receipt.get("parts", {})) != set(PARTS):
        raise ContractError("BRIEFING_RECEIPT_INVALID")
    parts = {}
    for name in PARTS:
        value = unseal(directory / f"{name}.json")
        if fingerprint(value) != receipt["parts"][name] or value.get("schema") != SCHEMA:
            raise ContractError("BRIEFING_PART_MISMATCH")
        parts[name] = value
    if parts["overview"]["inputs"] != receipt["inputs"]:
        raise ContractError("BRIEFING_INPUTS_MISMATCH")
    if parts["overview"]["validity"]["alert_authorized"] is not False:
        raise ContractError("BRIEFING_ALERT_FORBIDDEN")
    return {"receipt": receipt, **parts}


def load_config(path: Path) -> dict[str, Any]:
    value = json.loads(path.read_text(encoding="utf-8"))
    required = {
        "catalog", "corpus", "corpus_sha256", "c0", "c1v2_batch", "c1v2_ledger",
        "c1v2_manifest_sha256", "c1v3_closure", "c1v3_closure_sha256", "c1v3_decisions",
        "c1v3_qv2_reveal", "a09_output", "a09_manifest_sha256",
    }  # fmt: skip
    if not isinstance(value, dict) or set(value) != required:
        raise ContractError("BRIEFING_CONFIG_FIELDS")
    return value
