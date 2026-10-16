"""Persistência exclusiva e fingerprints; raízes privadas sob data/ do operador."""

from pathlib import Path
from typing import Any

from s37_gcp.transport import strict_json
from s37_p.storage import new_directory, safe, write

from aries.classification.contracts import object_fields
from aries.contracts import ContractError
from aries.extraction.workflow import file_hash
from aries.preprocessing.contracts import fingerprint


def private(path: Path) -> Path:
    path = safe(path)
    root = safe(Path.cwd() / "data")
    if path == root or not path.is_relative_to(root):
        raise ContractError("PRIVATE_DATA_PATH_REQUIRED")
    return path


def create(path: Path, protected: tuple[Path, ...] = ()) -> Path:
    return new_directory(private(path), protected)


def read(path: Path) -> dict[str, Any]:
    path = private(path)
    try:
        if not path.is_file() or path.stat().st_size > 1_048_576:
            raise ContractError("ARTIFACT_MISSING_OR_TOO_LARGE")
        value = strict_json(path.read_bytes())
    except OSError as error:
        raise ContractError("ARTIFACT_UNAVAILABLE") from error
    if not isinstance(value, dict):
        raise ContractError("OBJECT_REQUIRED")
    return value


def seal(value: dict[str, Any]) -> dict[str, Any]:
    return {"value": value, "sha256": fingerprint(value)}


def unseal(path: Path) -> dict[str, Any]:
    envelope = object_fields(read(path), {"value", "sha256"})
    value = envelope["value"]
    if not isinstance(value, dict) or fingerprint(value) != envelope["sha256"]:
        raise ContractError("ARTIFACT_HASH_MISMATCH")
    return value


def save(path: Path, value: dict[str, Any]) -> None:
    path = private(path)
    write(path.parent, path.name, seal(value))


def hashes(directory: Path, names: tuple[str, ...]) -> dict[str, str]:
    return {n: file_hash(private(directory / n)) for n in names}


def software() -> dict[str, str]:
    root = Path(__file__).resolve().parents[2]
    packages = ("src/aries", "experimental", "extensions/s37_p", "extensions/s39_p")
    paths = [p for package in packages for p in (root / package).rglob("*.py")]
    paths += list((root / "config").glob("*.json"))
    return {str(p.relative_to(root)): file_hash(safe(p)) for p in sorted(paths)}
