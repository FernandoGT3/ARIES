"""I/O privado e checks comuns; nenhuma operação de rede ou escrita nas entradas."""

import json
from pathlib import Path
from typing import Any

from aries.annotation.workflow import write_artifact
from aries.contracts import ContractError
from aries.extraction.workflow import file_hash
from aries.functional_pipeline.workflow import software as historical_software


def safe(path: Path) -> Path:
    if ".." in path.parts or path.is_symlink() or any(p.is_symlink() for p in path.parents):
        raise ContractError("UNSAFE_PATH")
    return path.resolve()


def read(path: Path) -> Any:
    def pairs(items: list[tuple[str, Any]]) -> dict[str, Any]:
        result = dict(items)
        if len(result) != len(items):
            raise ContractError("DUPLICATE_JSON_KEY")
        return result

    try:
        return json.loads(safe(path).read_text(encoding="utf-8"), object_pairs_hook=pairs)
    except (OSError, ValueError) as error:
        raise ContractError("ARTIFACT_UNAVAILABLE_OR_INVALID") from error


def software() -> dict[str, str]:
    root = Path(__file__).resolve().parents[2]
    files = historical_software()
    files.update({str(p): file_hash(p) for p in Path(__file__).parent.glob("*.py")})
    return {str(Path(p).relative_to(root)): h for p, h in sorted(files.items())}


def new_directory(path: Path, protected: tuple[Path, ...] = ()) -> Path:
    path = safe(path)
    if path.exists() or any(path.is_relative_to(safe(p)) for p in protected):
        raise ContractError("OUTPUT_MUST_BE_NEW_AND_INDEPENDENT")
    path.mkdir(mode=0o700, parents=False, exist_ok=False)
    return path


def write(directory: Path, name: str, value: Any) -> None:
    write_artifact(directory / name, value)


def unchanged(files: dict[str, str]) -> None:
    for name, digest in files.items():
        path = safe(Path(name))
        if not path.is_file() or file_hash(path) != digest:
            raise ContractError("INPUT_CHANGED_OR_UNAVAILABLE")
