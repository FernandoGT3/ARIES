"""Aquisição opt-in retomável da identidade exata S29, sem corpus ou inferência."""

import os
import shutil
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from aries.annotation.response_io import no_symlinks
from aries.candidate_provisioning.local import file_digest, runtime_files
from aries.initial_model.control import digest, require, write
from aries.initial_model.profile import artifact_identity


def verify_model(path: Path, identity: dict[str, Any]) -> dict[str, Any]:
    require(identity == artifact_identity(), "S30_ARTIFACT_IDENTITY_MISMATCH")
    no_symlinks(path)
    require(
        path.is_file() and path.stat().st_size == identity["size_bytes"], "S30_INCOMPLETE_WEIGHTS"
    )
    checksum = file_digest(path)
    require(checksum == identity["sha256"], "S30_WEIGHTS_DIGEST_MISMATCH")
    return {"status": "VERIFIED", "size_bytes": path.stat().st_size, "sha256": checksum}


def verify_runtime(path: Path) -> str:
    checksum = digest(runtime_files(path))
    require(checksum == artifact_identity()["runtime_tree_sha256"], "S30_RUNTIME_MISMATCH")
    return checksum


def acquire(folder: Path, *, confirm: bool) -> dict[str, Any]:
    require(confirm is True, "S30_DOWNLOAD_OPTIN_REQUIRED")
    no_symlinks(folder)
    require(folder.is_dir() and folder.stat().st_mode & 0o777 == 0o700, "S30_PRIVATE_DIRECTORY")
    identity = artifact_identity()
    target = folder / identity["filename"]
    part = folder / (identity["filename"] + ".part")
    no_symlinks(part)
    require(not target.exists(), "S30_ARTIFACT_ALREADY_PRESENT_VERIFY_ONLY")
    offset = part.stat().st_size if part.exists() else 0
    size = identity["size_bytes"]
    require(0 <= offset <= size, "S30_INVALID_PARTIAL_SIZE")
    require(shutil.disk_usage(folder).free >= size - offset + 2 * 1024**3, "S30_DISK_RESERVE")
    started = datetime.now(timezone.utc).isoformat()
    url = (
        f"https://huggingface.co/{identity['repository']}/resolve/"
        f"{identity['revision']}/{identity['filename']}"
    )
    receipt = {
        "schema_version": "s30-acquisition-attempt-v1",
        "started_at": started,
        "identity": identity,
        "source": url,
        "resume_offset": offset,
        "partial_is_not_verified": True,
        "retries": 0,
    }
    write(folder / ("acquire-" + started.replace(":", "-") + ".json"), receipt)
    if offset < size:
        request = urllib.request.Request(
            url + f"?download=true&s30_offset={offset}",
            headers={"Range": f"bytes={offset}-", "User-Agent": "ARIES-S30-artifact/1"},
        )
        with urllib.request.urlopen(request, timeout=90) as response:
            require(response.url.startswith("https://"), "S30_INSECURE_REDIRECT")
            expected = f"bytes {offset}-{size - 1}/{size}"
            require(
                response.status == 206 and response.headers.get("Content-Range") == expected,
                "S30_RANGE_MISMATCH",
            )
            require(
                int(response.headers.get("Content-Length", "-1")) == size - offset,
                "S30_LENGTH_MISMATCH",
            )
            fd = os.open(part, os.O_WRONLY | os.O_CREAT | os.O_APPEND | os.O_NOFOLLOW, 0o600)
            with os.fdopen(fd, "ab") as stream:
                written = offset
                while block := response.read(1024 * 1024):
                    require(written + len(block) <= size, "S30_OVERSIZED_RESPONSE")
                    stream.write(block)
                    written += len(block)
                stream.flush()
                os.fsync(stream.fileno())
    verified = verify_model(part, identity)
    # Exclusive publication; never overwrite a verified artifact or historical receipt.
    os.link(part, target)
    part.unlink()
    result = {**receipt, "finished_at": datetime.now(timezone.utc).isoformat(), **verified}
    write(folder / "weights-verified.json", result)
    return result
