"""Download explícito, retomável e privado; nenhuma inferência."""

import argparse
from datetime import datetime, timezone
from pathlib import Path
from urllib.error import URLError

from aries.initial_model.control import InitialModelError, write
from aries.local_readiness.artifact import acquire

if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--confirm-download", action="store_true", required=True)
    a = p.parse_args()
    folder = Path("data/s30-weights-v1")
    folder.mkdir(mode=0o700, exist_ok=True)
    try:
        result = acquire(folder, confirm=a.confirm_download)
    except (URLError, TimeoutError, OSError, InitialModelError) as error:
        code = str(error) if isinstance(error, InitialModelError) else type(error).__name__
        timestamp = datetime.now(timezone.utc).isoformat()
        write(
            folder / ("failure-" + timestamp.replace(":", "-") + ".json"),
            {
                "schema_version": "s30-acquisition-failure-v1",
                "observed_at": timestamp,
                "error_code": code,
                "retry_automatic": False,
                "partial_verified": False,
            },
        )
        raise SystemExit("S30_DOWNLOAD_FAILED: " + code + "; partial preserved") from None
    print({k: result[k] for k in ("status", "size_bytes", "sha256")})
