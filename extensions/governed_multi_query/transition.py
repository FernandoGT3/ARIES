"""Exact P0-B1-D artifact transition; evidence bridge, never phase authorization."""

import json
import os
import subprocess
import sys
import tarfile
import tempfile
from copy import deepcopy
from pathlib import Path
from typing import Any

from prospective_batch.admission import PURPOSE, boundary, validate_candidate
from prospective_batch.workflow import implementation as target_implementation
from prospective_batch.workflow import (
    index_plan,
    reopen_context,
    reopen_preparation,
    validate_records,
)
from s39_p.storage import create, hashes, private, save, unseal
from s48.retrieval import verify_index

from aries.classification.contracts import digest, object_fields
from aries.contracts import ContractError
from aries.extraction.workflow import file_hash
from aries.preprocessing.contracts import fingerprint

SCHEMA = "p0-artifact-transition-v1"
PROFILE = "P0_B1_D_20261030"
TEST_PROFILE = "TEST_ONLY_AUTHOR_FIXTURE"
PRODUCER_SOFTWARE = "efd2b5564623b0dcc0a43916b30c0e0e9ce220f6cb48d31f5b455cded7c8fc15"
SOURCE_ARCHIVE = "49367879c6a2dabe24ba865a89a0453ffec8859a0bcfeddc04a1b66d42c16164"
INTERFACES = {
    "preparation": "p0-preparation-v1",
    "index": "p0-index-v1",
    "purpose": PURPOSE,
    "isolation": "EXCLUDE_RELATED",
}

PROBE = r"""
import json,sys
from pathlib import Path
root=Path(sys.argv[1])
sys.path[:0]=[str(root/'src'),str(root/'extensions'),str(root/'experimental')]
from prospective_batch.workflow import implementation,reopen_preparation,reopen_context
from s39_p.storage import unseal
from aries.preprocessing.contracts import fingerprint
from aries.extraction.workflow import file_hash
query,context,index=map(Path,sys.argv[2:5])
def prep(path):
 result=reopen_preparation(path); plan=unseal(path/'plan.json'); approval=unseal(path/'approval.json')
 return {'directory':str(path.resolve()),'receipt_sha256':file_hash(path/'receipt.json'),
 'plan_sha256':fingerprint(plan),'approval_sha256':fingerprint(approval),
 'result_sha256':fingerprint(result),'software_sha256':fingerprint(plan['software']),
 'records_sha256':fingerprint(result['records']),
 'snapshots':[fingerprint(r['snapshot']) for r in result['records'] if r['snapshot'] is not None]}
idx=reopen_context(index); ip=unseal(index/'plan.json'); ia=unseal(index/'approval.json')
value={'schema':'p0-historical-verifier-proof-v1','producer_software_sha256':fingerprint(implementation()),
'preparations':[prep(query),prep(context)],'index':{'directory':str(index.resolve()),
'receipt_sha256':file_hash(index/'receipt.json'),'plan_sha256':fingerprint(ip),
'approval_sha256':fingerprint(ia),'result_sha256':fingerprint(idx),
'software_sha256':fingerprint(ip['software']),'index_sha256':idx['index_sha256'],
'sources':[fingerprint(s) for s in idx['sources']]}}
print(json.dumps(value,sort_keys=True,separators=(',',':')))
"""


def _reference(directory: Path) -> dict[str, str]:
    directory = private(directory)
    return {"directory": str(directory), "receipt_sha256": file_hash(directory / "receipt.json")}


def _artifact_plan(queries: Path, context: Path, index: Path) -> dict[str, Any]:
    return {
        "queries": _reference(queries),
        "context": _reference(context),
        "index": _reference(index),
    }


def _safe_extract(archive: Path, destination: Path) -> Path:
    archive = private(archive)
    if file_hash(archive) != SOURCE_ARCHIVE:
        raise ContractError("HISTORICAL_SOURCE_ARCHIVE_MISMATCH")
    with tarfile.open(archive, "r:gz") as bundle:
        members = bundle.getmembers()
        if not members or any(
            m.issym()
            or m.islnk()
            or (not m.isdir() and not m.isfile())
            or Path(m.name).is_absolute()
            or ".." in Path(m.name).parts
            for m in members
        ):
            raise ContractError("UNSAFE_HISTORICAL_SOURCE_ARCHIVE")
        bundle.extractall(destination, filter="data")
    return destination


def historical_probe(archive: Path, artifacts: dict[str, Any]) -> dict[str, Any]:
    with tempfile.TemporaryDirectory(prefix="aries-p0-transition-") as temporary:
        source = _safe_extract(archive, Path(temporary))
        command = [
            sys.executable,
            "-I",
            "-c",
            PROBE,
            str(source),
            artifacts["queries"]["directory"],
            artifacts["context"]["directory"],
            artifacts["index"]["directory"],
        ]
        try:
            observed = subprocess.run(
                command,
                cwd=Path.cwd(),
                env={"PATH": os.environ.get("PATH", ""), "PYTHONHASHSEED": "0"},
                capture_output=True,
                text=True,
                timeout=60,
                check=False,
            )
        except (OSError, subprocess.SubprocessError) as error:
            raise ContractError("HISTORICAL_VERIFIER_UNAVAILABLE") from error
    if observed.returncode != 0 or observed.stderr or len(observed.stdout.encode()) > 262144:
        raise ContractError("HISTORICAL_VERIFICATION_FAILED")
    try:
        value = json.loads(observed.stdout)
    except (json.JSONDecodeError, TypeError) as error:
        raise ContractError("HISTORICAL_PROOF_INVALID") from error
    if not isinstance(value, dict):
        raise ContractError("HISTORICAL_PROOF_INVALID")
    return value


def _read_inputs(
    artifacts: dict[str, Any],
) -> tuple[list[dict[str, Any]], list[dict[str, Any]], dict[str, Any]]:
    for ref in artifacts.values():
        object_fields(ref, {"directory", "receipt_sha256"})
        directory = private(Path(ref["directory"]))
        digest(ref["receipt_sha256"])
        if file_hash(directory / "receipt.json") != ref["receipt_sha256"]:
            raise ContractError("TRANSITION_SOURCE_RECEIPT_CHANGED")
    query_result = unseal(Path(artifacts["queries"]["directory"]) / "result.json")
    context_result = unseal(Path(artifacts["context"]["directory"]) / "result.json")
    index = unseal(Path(artifacts["index"]["directory"]) / "index.json")
    return query_result["records"], context_result["records"], index


def _interfaces(artifacts: dict[str, Any], *, revoked: bool) -> dict[str, Any]:
    if revoked:
        raise ContractError("RIGHTS_REVOKED")
    records, context, index = _read_inputs(artifacts)
    validate_records(records)
    index_plan(context)
    verify_index(index)
    if index["sources"] != sorted([r["snapshot"] for r in context], key=fingerprint):
        raise ContractError("TRANSITION_INDEX_SOURCE_MISMATCH")
    for record in records + context:
        candidate = record["candidate"]
        validate_candidate(candidate)
        if (
            record["status"] != "PREPARED"
            or candidate["permissions"]["TRANSMIT"] is not False
            or candidate["permissions"]["PROCESS_SIMULATED"] is not True
            or candidate["purpose"] != PURPOSE
        ):
            raise ContractError("TRANSITION_INTERFACE_INCOMPATIBLE")
    return {
        "records_sha256": fingerprint(records),
        "context_sha256": fingerprint(context),
        "index_sha256": index["index_sha256"],
        "index_result_sha256": fingerprint(index),
        "query_snapshots": [fingerprint(r["snapshot"]) for r in records],
        "context_snapshots": [fingerprint(r["snapshot"]) for r in context],
        "rights_valid_until": [
            r["candidate"]["grant"]["admission"]["valid_until"] for r in records + context
        ],
        "transmit": False,
        "execution_authorization": False,
    }


def _validate_historical(plan: dict[str, Any], proof: dict[str, Any]) -> None:
    object_fields(proof, {"schema", "producer_software_sha256", "preparations", "index"})
    if (
        proof["schema"] != "p0-historical-verifier-proof-v1"
        or proof["producer_software_sha256"] != plan["producer_software_sha256"]
        or len(proof["preparations"]) != 2
        or [p["receipt_sha256"] for p in proof["preparations"]]
        != [plan["artifacts"][n]["receipt_sha256"] for n in ("queries", "context")]
        or proof["index"]["receipt_sha256"] != plan["artifacts"]["index"]["receipt_sha256"]
        or any(
            p["software_sha256"] != plan["producer_software_sha256"] for p in proof["preparations"]
        )
        or proof["index"]["software_sha256"] != plan["producer_software_sha256"]
    ):
        raise ContractError("HISTORICAL_PROOF_MISMATCH")


def transition_plan(
    queries: Path,
    context: Path,
    index: Path,
    archive: Path,
    *,
    profile: str = PROFILE,
) -> dict[str, Any]:
    artifacts = _artifact_plan(queries, context, index)
    archive = private(archive)
    producer = (
        PRODUCER_SOFTWARE
        if profile == PROFILE
        else fingerprint(unseal(queries / "plan.json")["software"])
    )
    value = {
        "schema": SCHEMA,
        "profile": profile,
        "producer_software_sha256": producer,
        "target_software_sha256": fingerprint(target_implementation()),
        "source_archive": {
            "path": str(archive),
            "sha256": file_hash(archive),
        },
        "artifacts": artifacts,
        "interfaces": INTERFACES,
        "restrictions": {
            "execution_authorization": False,
            "reprepare": False,
            "reindex": False,
            "transmit": False,
        },
    }
    validate_plan(value)
    return value


@boundary
def validate_plan(value: dict[str, Any]) -> None:
    object_fields(
        value,
        {
            "schema",
            "profile",
            "producer_software_sha256",
            "target_software_sha256",
            "source_archive",
            "artifacts",
            "interfaces",
            "restrictions",
        },
    )
    if (
        value["schema"] != SCHEMA
        or value["profile"] not in {PROFILE, TEST_PROFILE}
        or value["target_software_sha256"] != fingerprint(target_implementation())
        or value["interfaces"] != INTERFACES
        or value["restrictions"]
        != {
            "execution_authorization": False,
            "reprepare": False,
            "reindex": False,
            "transmit": False,
        }
        or set(value["artifacts"]) != {"queries", "context", "index"}
    ):
        raise ContractError("TRANSITION_PLAN_INVALID")
    digest(value["producer_software_sha256"])
    source = object_fields(value["source_archive"], {"path", "sha256"})
    digest(source["sha256"])
    if file_hash(private(Path(source["path"]))) != source["sha256"]:
        raise ContractError("HISTORICAL_SOURCE_ARCHIVE_MISMATCH")
    if value["profile"] == PROFILE and (
        value["producer_software_sha256"] != PRODUCER_SOFTWARE or source["sha256"] != SOURCE_ARCHIVE
    ):
        raise ContractError("TRANSITION_PROFILE_MISMATCH")


def _fixture_probe(artifacts: dict[str, Any], producer: str) -> dict[str, Any]:
    query_result = reopen_preparation(Path(artifacts["queries"]["directory"]))
    context_result = reopen_preparation(Path(artifacts["context"]["directory"]))
    index = reopen_context(Path(artifacts["index"]["directory"]))
    records, context = query_result["records"], context_result["records"]
    if any(r["candidate"]["origin"] != "NEW_AUTHOR_FIXTURE" for r in records + context):
        raise ContractError("TEST_TRANSITION_REAL_DOCUMENT_BLOCKED")
    values = []
    for name, rows in (("queries", records), ("context", context)):
        directory = Path(artifacts[name]["directory"])
        plan, approval = unseal(directory / "plan.json"), unseal(directory / "approval.json")
        values.append(
            {
                "directory": str(directory.resolve()),
                "receipt_sha256": artifacts[name]["receipt_sha256"],
                "plan_sha256": fingerprint(plan),
                "approval_sha256": fingerprint(approval),
                "result_sha256": fingerprint(unseal(directory / "result.json")),
                "software_sha256": fingerprint(plan["software"]),
                "records_sha256": fingerprint(rows),
                "snapshots": [fingerprint(r["snapshot"]) for r in rows],
            }
        )
    directory = Path(artifacts["index"]["directory"])
    plan, approval = unseal(directory / "plan.json"), unseal(directory / "approval.json")
    return {
        "schema": "p0-historical-verifier-proof-v1",
        "producer_software_sha256": producer,
        "preparations": values,
        "index": {
            "directory": str(directory.resolve()),
            "receipt_sha256": artifacts["index"]["receipt_sha256"],
            "plan_sha256": fingerprint(plan),
            "approval_sha256": fingerprint(approval),
            "result_sha256": fingerprint(index),
            "software_sha256": fingerprint(plan["software"]),
            "index_sha256": index["index_sha256"],
            "sources": [fingerprint(s) for s in index["sources"]],
        },
    }


def _verify(plan: dict[str, Any], *, revoked: bool = False) -> dict[str, Any]:
    validate_plan(plan)
    if plan["profile"] == PROFILE:
        historical = historical_probe(Path(plan["source_archive"]["path"]), plan["artifacts"])
    else:
        historical = _fixture_probe(plan["artifacts"], plan["producer_software_sha256"])
    _validate_historical(plan, historical)
    interfaces = _interfaces(plan["artifacts"], revoked=revoked)
    if (
        historical["preparations"][0]["records_sha256"] != interfaces["records_sha256"]
        or historical["preparations"][1]["records_sha256"] != interfaces["context_sha256"]
        or historical["index"]["index_sha256"] != interfaces["index_sha256"]
        or historical["index"]["result_sha256"] != interfaces["index_result_sha256"]
        or historical["index"]["sources"] != interfaces["context_snapshots"]
    ):
        raise ContractError("TRANSITION_LINEAGE_MISMATCH")
    return {"historical": historical, "interfaces": interfaces}


@boundary
def materialize(plan: dict[str, Any], output: Path) -> dict[str, Any]:
    plan = deepcopy(plan)
    proof = _verify(plan)
    output = private(output)
    if output.exists():
        result = reopen(output)
        if unseal(output / "plan.json") != plan:
            raise ContractError("TRANSITION_OUTPUT_CONFLICT")
        return result
    create(output, tuple(Path(ref["directory"]) for ref in plan["artifacts"].values()))
    save(output / "plan.json", plan)
    save(output / "proof.json", proof)
    save(
        output / "result.json",
        {
            "schema": SCHEMA,
            "plan_sha256": fingerprint(plan),
            "proof_sha256": fingerprint(proof),
            "status": "ELIGIBLE_FOR_PROSPECTIVE_COMPOSITION",
            "execution_authorization": False,
        },
    )
    names = ("plan.json", "proof.json", "result.json")
    save(output / "receipt.json", {"schema": SCHEMA, "files": hashes(output, names)})
    return reopen(output)


@boundary
def reopen(output: Path, *, revoked: bool = False) -> dict[str, Any]:
    output = private(output)
    names = ("plan.json", "proof.json", "result.json")
    if (
        any(path.is_symlink() for path in output.rglob("*"))
        or {p.name for p in output.iterdir()} != set(names) | {"receipt.json"}
        or unseal(output / "receipt.json") != {"schema": SCHEMA, "files": hashes(output, names)}
    ):
        raise ContractError("TRANSITION_RECEIPT_MISMATCH")
    plan, proof, result = (unseal(output / name) for name in names)
    observed = _verify(plan, revoked=revoked)
    expected = {
        "schema": SCHEMA,
        "plan_sha256": fingerprint(plan),
        "proof_sha256": fingerprint(observed),
        "status": "ELIGIBLE_FOR_PROSPECTIVE_COMPOSITION",
        "execution_authorization": False,
    }
    if proof != observed or result != expected:
        raise ContractError("TRANSITION_PROOF_MISMATCH")
    return result


@boundary
def reference(output: Path) -> dict[str, str]:
    reopen(output)
    return _reference(output)


@boundary
def inputs(output: Path, *, revoked: bool = False) -> dict[str, Any]:
    """Read-only evidence projection. It cannot create a phase approval or execution plan."""
    reopen(output, revoked=revoked)
    plan = unseal(private(output) / "plan.json")
    records, context, index = _read_inputs(plan["artifacts"])
    return {
        "transition": reference(output),
        "records": deepcopy(records),
        "context": deepcopy(context),
        "index": deepcopy(index),
        "execution_authorization": False,
    }
