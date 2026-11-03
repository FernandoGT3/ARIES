"""Version-pinned verification for one immutable historical PREPARE bundle.

The bridge proves what an older producer wrote and revalidates the resulting
record through the current public interfaces.  It never prepares a document,
grants a right, or authorizes an execution phase.
"""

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
from prospective_batch.workflow import implementation as consumer_implementation
from prospective_batch.workflow import reopen_preparation, validate_records
from s39_p.storage import create, hashes, private, save, unseal

from aries.classification.contracts import digest, object_fields
from aries.contracts import ContractError
from aries.extraction.workflow import file_hash
from aries.preprocessing.contracts import fingerprint

SCHEMA = "p0-historical-individual-preparation-v1"
PROOF_SCHEMA = "p0-historical-individual-preparation-proof-v1"
PROFILE = "P0_B1_D_INDIVIDUAL_20261030"
TEST_PROFILE = "TEST_ONLY_AUTHOR_FIXTURE"
PRODUCER_SOFTWARE = "0ffdd2a5e0bd97dbdb2b4f7dc7a1cf074e9ba965bfc65e720a6559f61ccbd3cc"
SOURCE_ARCHIVE = "c9ff15c9d17cc02fb9a0f635d56c655ca00937551ff1b0895d9bd47425b0525d"
INTERFACES = {
    "preparation": "p0-preparation-v1",
    "purpose": PURPOSE,
    "record_count": 1,
}
RESTRICTIONS = {
    "execution_authorization": False,
    "reprepare": False,
    "reindex": False,
    "transmit": False,
}

PROBE = r"""
import json,sys
from pathlib import Path
root=Path(sys.argv[1])
sys.path[:0]=[str(root/'src'),str(root/'extensions'),str(root/'experimental')]
from prospective_batch.workflow import implementation,reopen_preparation
from s39_p.storage import unseal
from aries.preprocessing.contracts import fingerprint
from aries.extraction.workflow import file_hash
directory=Path(sys.argv[2])
result=reopen_preparation(directory)
plan=unseal(directory/'plan.json')
approval=unseal(directory/'approval.json')
value={'schema':'p0-historical-individual-preparation-proof-v1',
'producer_software_sha256':fingerprint(implementation()),'artifact':{
'directory':str(directory.resolve()),'receipt_sha256':file_hash(directory/'receipt.json'),
'plan_sha256':fingerprint(plan),'plan_file_sha256':file_hash(directory/'plan.json'),
'approval_sha256':fingerprint(approval),'approval_file_sha256':file_hash(directory/'approval.json'),
'result_sha256':fingerprint(result),'result_file_sha256':file_hash(directory/'result.json'),
'receipt_value_sha256':fingerprint(unseal(directory/'receipt.json')),
'software_sha256':fingerprint(plan['software']),'records_sha256':fingerprint(result['records']),
'snapshots':[fingerprint(r['snapshot']) for r in result['records'] if r['snapshot'] is not None]}}
print(json.dumps(value,sort_keys=True,separators=(',',':')))
"""


def implementation_sha256() -> str:
    """Identify the current consumer without changing the historical producer."""
    return fingerprint(consumer_implementation())


def _artifact(directory: Path) -> dict[str, str]:
    directory = private(directory)
    return {
        "directory": str(directory),
        "receipt_sha256": file_hash(directory / "receipt.json"),
    }


def _safe_extract(archive: Path, destination: Path, expected_sha256: str) -> Path:
    archive = private(archive)
    if file_hash(archive) != expected_sha256:
        raise ContractError("INDIVIDUAL_SOURCE_ARCHIVE_MISMATCH")
    with tarfile.open(archive, "r:gz") as bundle:
        members = bundle.getmembers()
        if not members or any(
            member.issym()
            or member.islnk()
            or (not member.isdir() and not member.isfile())
            or Path(member.name).is_absolute()
            or ".." in Path(member.name).parts
            for member in members
        ):
            raise ContractError("UNSAFE_HISTORICAL_SOURCE_ARCHIVE")
        bundle.extractall(destination, filter="data")
    return destination


def historical_probe(archive: Path, artifact: dict[str, Any]) -> dict[str, Any]:
    with tempfile.TemporaryDirectory(prefix="aries-p0-individual-transition-") as temporary:
        source = _safe_extract(archive, Path(temporary), SOURCE_ARCHIVE)
        command = [
            sys.executable,
            "-I",
            "-c",
            PROBE,
            str(source),
            artifact["directory"],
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
            raise ContractError("INDIVIDUAL_HISTORICAL_VERIFIER_UNAVAILABLE") from error
    if observed.returncode != 0 or observed.stderr or len(observed.stdout.encode()) > 131072:
        raise ContractError("INDIVIDUAL_HISTORICAL_VERIFICATION_FAILED")
    try:
        value = json.loads(observed.stdout)
    except (json.JSONDecodeError, TypeError) as error:
        raise ContractError("INDIVIDUAL_HISTORICAL_PROOF_INVALID") from error
    if not isinstance(value, dict):
        raise ContractError("INDIVIDUAL_HISTORICAL_PROOF_INVALID")
    return value


def _fixture_probe(artifact: dict[str, Any], producer: str) -> dict[str, Any]:
    directory = Path(artifact["directory"])
    result = reopen_preparation(directory)
    plan, approval = unseal(directory / "plan.json"), unseal(directory / "approval.json")
    if any(record["candidate"]["origin"] != "NEW_AUTHOR_FIXTURE" for record in result["records"]):
        raise ContractError("TEST_TRANSITION_REAL_DOCUMENT_BLOCKED")
    return {
        "schema": PROOF_SCHEMA,
        "producer_software_sha256": producer,
        "artifact": {
            "directory": str(directory.resolve()),
            "receipt_sha256": file_hash(directory / "receipt.json"),
            "plan_sha256": fingerprint(plan),
            "plan_file_sha256": file_hash(directory / "plan.json"),
            "approval_sha256": fingerprint(approval),
            "approval_file_sha256": file_hash(directory / "approval.json"),
            "result_sha256": fingerprint(result),
            "result_file_sha256": file_hash(directory / "result.json"),
            "receipt_value_sha256": fingerprint(unseal(directory / "receipt.json")),
            "software_sha256": fingerprint(plan["software"]),
            "records_sha256": fingerprint(result["records"]),
            "snapshots": [
                fingerprint(record["snapshot"])
                for record in result["records"]
                if record["snapshot"] is not None
            ],
        },
    }


def _records(artifact: dict[str, Any]) -> list[dict[str, Any]]:
    object_fields(artifact, {"directory", "receipt_sha256"})
    directory = private(Path(artifact["directory"]))
    digest(artifact["receipt_sha256"])
    if file_hash(directory / "receipt.json") != artifact["receipt_sha256"]:
        raise ContractError("INDIVIDUAL_SOURCE_RECEIPT_CHANGED")
    result = unseal(directory / "result.json")
    object_fields(result, {"records"})
    if not isinstance(result["records"], list):
        raise ContractError("INDIVIDUAL_RECORD_LIST_REQUIRED")
    return result["records"]


def _interfaces(artifact: dict[str, Any], *, revoked: bool) -> dict[str, Any]:
    if revoked:
        raise ContractError("RIGHTS_REVOKED")
    records = _records(artifact)
    validate_records(records)
    if len(records) != 1:
        raise ContractError("INDIVIDUAL_PREPARATION_REQUIRED")
    record = records[0]
    candidate = record["candidate"]
    validate_candidate(candidate)
    if (
        record["status"] != "PREPARED"
        or record["snapshot"] is None
        or candidate["purpose"] != PURPOSE
        or candidate["permissions"]["TRANSMIT"] is not False
    ):
        raise ContractError("INDIVIDUAL_TRANSITION_INTERFACE_INCOMPATIBLE")
    prepared = record["snapshot"]["prepared"]
    raw = candidate["grant"]["admission"]["raw"]
    return {
        "records_sha256": fingerprint(records),
        "record_sha256": fingerprint(record),
        "snapshot_sha256": fingerprint(record["snapshot"]),
        "raw_sha256": fingerprint(raw),
        "prepared_sha256": prepared["output_sha256"],
        "content_sha256": prepared["content_sha256"],
        "document_id": prepared["source_document_id"],
        "document_version": prepared["source_document_version"],
        "transmit": False,
        "execution_authorization": False,
    }


@boundary
def individual_plan(
    preparation: Path,
    archive: Path,
    *,
    profile: str = PROFILE,
) -> dict[str, Any]:
    preparation, archive = private(preparation), private(archive)
    producer = (
        PRODUCER_SOFTWARE
        if profile == PROFILE
        else fingerprint(unseal(preparation / "plan.json")["software"])
    )
    value = {
        "schema": SCHEMA,
        "profile": profile,
        "producer_software_sha256": producer,
        "source_archive": {"path": str(archive), "sha256": file_hash(archive)},
        "artifact": _artifact(preparation),
        "interfaces": deepcopy(INTERFACES),
        "restrictions": deepcopy(RESTRICTIONS),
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
            "source_archive",
            "artifact",
            "interfaces",
            "restrictions",
        },
    )
    if (
        value["schema"] != SCHEMA
        or value["profile"] not in {PROFILE, TEST_PROFILE}
        or value["interfaces"] != INTERFACES
        or value["restrictions"] != RESTRICTIONS
    ):
        raise ContractError("INDIVIDUAL_TRANSITION_PLAN_INVALID")
    digest(value["producer_software_sha256"])
    source = object_fields(value["source_archive"], {"path", "sha256"})
    digest(source["sha256"])
    if file_hash(private(Path(source["path"]))) != source["sha256"]:
        raise ContractError("INDIVIDUAL_SOURCE_ARCHIVE_MISMATCH")
    artifact = object_fields(value["artifact"], {"directory", "receipt_sha256"})
    digest(artifact["receipt_sha256"])
    if (
        file_hash(private(Path(artifact["directory"])) / "receipt.json")
        != artifact["receipt_sha256"]
    ):
        raise ContractError("INDIVIDUAL_SOURCE_RECEIPT_CHANGED")
    if value["profile"] == PROFILE and (
        value["producer_software_sha256"] != PRODUCER_SOFTWARE or source["sha256"] != SOURCE_ARCHIVE
    ):
        raise ContractError("INDIVIDUAL_TRANSITION_PROFILE_MISMATCH")


def _validate_historical(plan: dict[str, Any], proof: dict[str, Any]) -> None:
    object_fields(proof, {"schema", "producer_software_sha256", "artifact"})
    artifact = object_fields(
        proof["artifact"],
        {
            "directory",
            "receipt_sha256",
            "plan_sha256",
            "plan_file_sha256",
            "approval_sha256",
            "approval_file_sha256",
            "result_sha256",
            "result_file_sha256",
            "receipt_value_sha256",
            "software_sha256",
            "records_sha256",
            "snapshots",
        },
    )
    if (
        proof["schema"] != PROOF_SCHEMA
        or proof["producer_software_sha256"] != plan["producer_software_sha256"]
        or artifact["software_sha256"] != plan["producer_software_sha256"]
        or artifact["receipt_sha256"] != plan["artifact"]["receipt_sha256"]
        or Path(artifact["directory"]).resolve() != Path(plan["artifact"]["directory"]).resolve()
        or len(artifact["snapshots"]) != 1
    ):
        raise ContractError("INDIVIDUAL_HISTORICAL_PROOF_MISMATCH")


def _verify(plan: dict[str, Any], *, revoked: bool = False) -> dict[str, Any]:
    validate_plan(plan)
    historical = (
        historical_probe(Path(plan["source_archive"]["path"]), plan["artifact"])
        if plan["profile"] == PROFILE
        else _fixture_probe(plan["artifact"], plan["producer_software_sha256"])
    )
    _validate_historical(plan, historical)
    interfaces = _interfaces(plan["artifact"], revoked=revoked)
    if historical["artifact"]["records_sha256"] != interfaces["records_sha256"] or historical[
        "artifact"
    ]["snapshots"] != [interfaces["snapshot_sha256"]]:
        raise ContractError("INDIVIDUAL_TRANSITION_LINEAGE_MISMATCH")
    return {"historical": historical, "interfaces": interfaces}


@boundary
def materialize(plan: dict[str, Any], output: Path) -> dict[str, Any]:
    plan = deepcopy(plan)
    proof = _verify(plan)
    output = private(output)
    if output.exists():
        result = reopen(output)
        if unseal(output / "plan.json") != plan:
            raise ContractError("INDIVIDUAL_TRANSITION_OUTPUT_CONFLICT")
        return result
    create(output, (Path(plan["artifact"]["directory"]), Path(plan["source_archive"]["path"])))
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
        or {path.name for path in output.iterdir()} != set(names) | {"receipt.json"}
        or unseal(output / "receipt.json") != {"schema": SCHEMA, "files": hashes(output, names)}
    ):
        raise ContractError("INDIVIDUAL_TRANSITION_RECEIPT_MISMATCH")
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
        raise ContractError("INDIVIDUAL_TRANSITION_PROOF_MISMATCH")
    return result


@boundary
def inputs(output: Path, *, revoked: bool = False) -> dict[str, Any]:
    reopen(output, revoked=revoked)
    plan = unseal(private(output) / "plan.json")
    return {
        "records": deepcopy(_records(plan["artifact"])),
        "producer_software_sha256": plan["producer_software_sha256"],
        "consumer_software_sha256": implementation_sha256(),
        "execution_authorization": False,
    }
