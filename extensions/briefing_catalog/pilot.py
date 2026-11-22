"""E3-D1 — população ``PILOT_DOCUMENT``: registro selado independente do catálogo E1.

Reabre uma execução do piloto E3-B pelo leitor do próprio piloto (``e3_pilot.pilot.reopen``,
que confere recibo, software, perfil, respostas brutas, documentos ARIE/1, linhas e livro) e
registra só os alvos admitidos e analisados, com a identidade observada e conferida na coleta.
Os vínculos com as fontes do acervo ChatGPT usam a mesma regra de identidade exata do E1
(``identity_keys`` e ``_match``), restrita a DOI e PMID: URL, título ou tema nunca ligam.
Alvo sem documento (falha de aquisição, reserva não ativada, recusa) fica só no diagnóstico
operacional, sem identificadores bibliográficos.

O registro guarda referências verificáveis (documento e versão ARIE/1, ``content_sha256``,
``row_sha256``, hashes dos arquivos da execução), não cópias dos resumos. Nada da execução
original, do catálogo E1 ou da identidade bibliográfica é alterado.
"""

from __future__ import annotations

import json
from collections.abc import Mapping
from importlib import import_module
from pathlib import Path
from typing import Any

from s39_p.storage import create, hashes, private, save, unseal

from aries.contracts import ContractError
from aries.preprocessing.contracts import fingerprint

from .catalog import Catalog, _match
from .identity import identity_keys

SCHEMA = "aries-pilot-population-v1"
KIND = "PILOT_DOCUMENT"
ORIGIN = "E3B_PILOT_RUN"
SCIENTIFIC_STATUS = "PILOT_DETERMINISTIC_NOT_VALIDATED"
CONDITION = "E3B_DETERMINISTIC_S42M"
LABEL = "Processado no piloto E3-B — pipeline determinístico, sem validação científica independente"
ANALYZED = ("ADMITTED",)
FILES = ("population.json",)
RUN_FILES = ("run.json", "results.json", "receipt.json", "acquisition.json")


def _pilot_reader() -> Any:
    # Importação tardia: o catálogo E1 não depende do piloto fora desta população.
    from e3_pilot import pilot

    return pilot


def _strong(keys: list[str]) -> set[str]:
    return {k for k in keys if k.startswith(("doi:", "pmid:"))}


def source_index(catalog_dir: Path) -> tuple[dict[str, set[str]], dict[str, set[str]], str]:
    """Chaves DOI/PMID das fontes ChatGPT do catálogo E1 (URL fica de fora)."""
    path = private(catalog_dir) / "catalog.sqlite3"
    if not path.is_file():
        raise ContractError("PILOT_CATALOG_UNAVAILABLE")
    catalog = Catalog(path)
    imports = catalog.imports()
    if not imports:
        raise ContractError("PILOT_CATALOG_EMPTY")
    strong: dict[str, set[str]] = {}
    index: dict[str, set[str]] = {}
    for entity_id, entity in catalog.entities("EXTERNAL_SOURCE").items():
        keys = _strong(entity["keys"])
        strong[entity_id] = keys
        for key in keys:
            index.setdefault(key, set()).add(entity_id)
    return strong, index, str(imports[-1]["import_id"])


def _diagnostic(target: Mapping[str, Any], payloads: Mapping[str, bytes]) -> dict[str, Any]:
    """Diagnóstico operacional sem identificador bibliográfico."""
    item: dict[str, Any] = {
        "target_id": target["target_id"],
        "role": target["role"],
        "decision": target["decision"],
        "reason": target["reason"],
        "substitutes": target["substitutes"],
        "requests": len(target["responses"]),
        "observation": None,
    }
    search = payloads.get("esearch")
    if target["decision"] == "ACQUISITION_FAILED" and search is not None:
        text = search.decode("utf-8", "replace")
        if "<Count>0</Count>" in text and "<PhraseNotFound>" in text:
            # A fonte respondeu HTTP 200 sem resultado; o leitor histórico registrou erro da
            # fonte. O registro selado não é reinterpretado: só esta leitura é anotada.
            item["observation"] = "ESEARCH_ZERO_RESULTS_WITH_PHRASE_NOT_FOUND"
    if target["decision"] == "NOT_ACTIVATED":
        item["observation"] = "RESERVE_NOT_NEEDED"
    return item


def build(
    run: Path,
    state: Path,
    catalog_dir: Path,
    *,
    replay: tuple[Path, Path] | None = None,
) -> dict[str, Any]:
    """População a partir de uma execução reaberta; falha fechada em qualquer divergência."""
    reader = _pilot_reader()
    run, state = private(run), private(state)
    reopened = reader.reopen(run, state)
    run_value = unseal(run / "run.json")
    results = unseal(run / "results.json")
    acquisition = import_module("e3_pilot.acquisition")
    live = run_value["mode"] == "LIVE"
    manifest_path = run / "acquisition.json" if live else Path(run_value["replay"]["path"])
    manifest, _ = acquisition.load_manifest(manifest_path)
    base = private(manifest_path).parent
    by_sha = {e["sha256"]: e for e in manifest["responses"]}
    rows = {p["target_id"]: p for p in results["processed"]}
    strong, index, catalog_import = source_index(catalog_dir)

    documents, diagnostics, conflicts = [], [], []
    for target in results["targets"]:
        if target["decision"] not in ANALYZED or target["target_id"] not in rows:
            # Leitura com conferência de SHA-256 pelo próprio leitor do piloto.
            payloads = {
                by_sha[s]["operation"]: acquisition.read_response(base, by_sha[s])
                for s in target["responses"]
                if s in by_sha
            }
            diagnostics.append(_diagnostic(target, payloads))
            continue
        row = rows[target["target_id"]]
        observed = target["observed"]
        keys = identity_keys(dois=observed["dois"], pmids=[observed["pmid"]])
        source, bases, problems = _match(keys, strong, index)
        pilot_id = f"{run_value['profile']['profile_id']}:{target['target_id']}"
        if problems:
            conflicts.append({"pilot_id": pilot_id, "conflicts": problems, "bases": bases})
        item = target["document"]
        documents.append(
            {
                "pilot_id": pilot_id,
                "kind": KIND,
                "origin": ORIGIN,
                "scientific_status": SCIENTIFIC_STATUS,
                "human_review": "NOT_PERFORMED",
                "label": LABEL,
                "target_id": target["target_id"],
                "role": target["role"],
                "substitutes": target["substitutes"],
                "dimension_declared": next(
                    t["dimension"]
                    for t in run_value["profile"]["targets"]
                    if t["target_id"] == target["target_id"]
                ),
                "observed": {"pmid": observed["pmid"], "dois": sorted(observed["dois"])},
                "keys": sorted(keys),
                "document": {
                    k: item[k]
                    for k in ("document_id", "document_version", "external_id", "content_sha256")
                },
                "rights": dict(item["rights"]),
                "analysis": {
                    "condition": CONDITION,
                    "configuration_sha256": run_value["analysis_configuration_sha256"],
                    "selection_key": row["selection_key"],
                    "row_sha256": row["row_sha256"],
                    "failed": row["failed"],
                },
                "responses": list(target["responses"]),
                "source": None if problems or source is None else source,
                "identity_basis": None if problems or source is None else bases,
            }
        )
    # Uma fonte não pode ficar ligada a dois documentos do piloto: vira conflito, sem vínculo.
    claimed: dict[str, list[str]] = {}
    for d in documents:
        if d["source"] is not None:
            claimed.setdefault(d["source"], []).append(d["pilot_id"])
    for source_id, owners in claimed.items():
        if len(owners) > 1:
            conflicts.append({"source": source_id, "conflicts": ["SOURCE_CLAIMED_TWICE"]})
            for d in documents:
                if d["source"] == source_id:
                    d["source"], d["identity_basis"] = None, None

    replay_check = None
    if replay is not None:
        replay_check = replay_equivalence(run, state, *replay)
    return {
        "schema": SCHEMA,
        "population": KIND,
        "run": {
            "run_id": run_value["run_id"],
            "mode": run_value["mode"],
            "path": str(run.relative_to(Path.cwd())),
            "state": str(state.relative_to(Path.cwd())),
            "profile_id": run_value["profile"]["profile_id"],
            "profile_sha256": run_value["profile_sha256"],
            "rights_decision": dict(run_value["profile"]["rights_decision"]),
            "files": hashes(run, RUN_FILES if live else RUN_FILES[:3]),
            "status": reopened["status"],
            "counts": reopened["counts"],
            "software": run_value["software"],
            "analysis_configuration_sha256": run_value["analysis_configuration_sha256"],
            "authorization_sha256": run_value["authorization_sha256"],
        },
        "catalog_import_id": catalog_import,
        "documents": documents,
        "diagnostics": diagnostics,
        "conflicts": conflicts,
        "replay": replay_check,
        "alert_authorized": False,
        "scientific_evaluation": "NOT_PERFORMED",
    }


def _content(processed: Mapping[str, Any]) -> str:
    """Conteúdo analítico comparável, sem identificadores internos (UUID, ``result_id``,
    hashes encadeados derivados deles) nem horários: o mesmo critério da auditoria E3-C3."""
    row = processed["row"]
    st = row["analysis"]["stages"]
    c, e = st["classification"]["result"], st["extraction"]["result"]
    s, z = st["summarization"]["result"], st["prioritization"]["result"]
    out = {
        "status": {k: v["status"] for k, v in st.items()},
        "prepared": row["prepared"]["output_sha256"],
        "a05": c and [c["decision"], c["label"], c["reason_code"], c["evidence"]],
        "a06": e
        and [
            e["state"],
            [[m["category"], m["text"], m["evidence"], m["rule_id"]] for m in e["mentions"]],
            e["events"],
        ],
        "a08": s and [s["status"], s["evidence"], s["summary"], s["limitations"]],
        "s34": z
        and [
            z["decision"]["review_priority"],
            z["decision"]["reason_code"],
            z["state"],
            z["signal_candidate"],
            z["requires_human_review"],
            z["alert_authorized"],
            z["limitations"],
        ],
    }
    return json.dumps(out, sort_keys=True)


def replay_equivalence(run: Path, state: Path, replay: Path, replay_state: Path) -> dict[str, Any]:
    reader = _pilot_reader()
    reader.reopen(private(replay), private(replay_state))
    live, again = unseal(run / "results.json"), unseal(private(replay) / "results.json")
    run_value = unseal(private(replay) / "run.json")
    decisions = [(t["target_id"], t["decision"], t["reason"]) for t in live["targets"]]
    same_decisions = decisions == [
        (t["target_id"], t["decision"], t["reason"]) for t in again["targets"]
    ]
    a = {p["target_id"]: _content(p) for p in live["processed"]}
    b = {p["target_id"]: _content(p) for p in again["processed"]}
    return {
        "run_id": run_value["run_id"],
        "path": str(private(replay).relative_to(Path.cwd())),
        "same_decisions": same_decisions,
        "same_content": a == b,
        "equivalent": same_decisions and a == b,
    }


def save_population(value: dict[str, Any], output: Path) -> dict[str, Any]:
    """Grava a população (conflitos ficam registrados no valor, sem vínculo automático)."""
    output = create(output)
    save(output / "population.json", value)
    save(
        output / "receipt.json",
        {
            "schema": SCHEMA,
            "complete": True,
            "files": hashes(output, FILES),
            "population_sha256": fingerprint(value),
        },
    )
    return reopen(output)


def reopen(output: Path) -> dict[str, Any]:
    """Confere recibo e selo, e reabre a execução de origem pelo leitor do piloto."""
    output = private(output)
    if not (output / "receipt.json").is_file():
        raise ContractError("PILOT_POPULATION_INCOMPLETE")
    receipt = unseal(output / "receipt.json")
    value = unseal(output / "population.json")
    if (
        receipt["schema"] != SCHEMA
        or receipt["complete"] is not True
        or receipt["files"] != hashes(output, FILES)
        or receipt["population_sha256"] != fingerprint(value)
        or value["schema"] != SCHEMA
        or value["alert_authorized"] is not False
    ):
        raise ContractError("PILOT_POPULATION_INTEGRITY")
    run = private(Path(value["run"]["path"]))
    state = private(Path(value["run"]["state"]))
    reopened = _pilot_reader().reopen(run, state)
    if (
        hashes(run, tuple(value["run"]["files"])) != value["run"]["files"]
        or reopened["run_id"] != value["run"]["run_id"]
        or reopened["profile_sha256"] != value["run"]["profile_sha256"]
    ):
        raise ContractError("PILOT_RUN_CHANGED")
    results = unseal(run / "results.json")
    rows = {p["target_id"]: p for p in results["processed"]}
    targets = {t["target_id"]: t for t in results["targets"]}
    for d in value["documents"]:
        row, target = rows.get(d["target_id"]), targets.get(d["target_id"])
        if (
            row is None
            or target is None
            or target["decision"] not in ANALYZED
            or row["row_sha256"] != d["analysis"]["row_sha256"]
            or target["document"]["content_sha256"] != d["document"]["content_sha256"]
            or target["document"]["document_id"] != d["document"]["document_id"]
            or target["document"]["document_version"] != d["document"]["document_version"]
            or d["kind"] != KIND
            or d["scientific_status"] != SCIENTIFIC_STATUS
        ):
            raise ContractError("PILOT_DOCUMENT_MISMATCH")
    return {"population_sha256": receipt["population_sha256"], "value": value}
