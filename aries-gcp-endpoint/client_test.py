#!/usr/bin/env python3
"""Manual stdlib-only smoke test for an existing private IAP tunnel."""

import json
import os
import re
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
from urllib.request import Request, urlopen


def local_base_url() -> str:
    value = os.environ.get("ARIES_LLM_BASE_URL", "http://127.0.0.1:8080/v1").rstrip("/")
    parsed = urlsplit(value)
    if (
        parsed.scheme != "http"
        or parsed.hostname not in {"127.0.0.1", "localhost"}
        or parsed.port is None
        or parsed.username is not None
        or parsed.password is not None
        or parsed.query
        or parsed.fragment
        or parsed.path != "/v1"
    ):
        raise SystemExit("Refusing non-local endpoint: use the IAP tunnel at /v1")
    return value


def local_key() -> str:
    default = Path(__file__).resolve().parent / ".secrets" / "aries_api_key"
    key_file = Path(os.environ.get("ARIES_API_KEY_FILE", str(default)))
    api_key = key_file.read_text(encoding="utf-8").strip()
    if re.fullmatch(r"[a-f0-9]{64}", api_key) is None:
        raise SystemExit("Invalid local key file")
    return api_key


def main() -> int:
    """Send one operator-requested synthetic request; imports perform no I/O."""
    payload = {
        "model": "gpt-oss-20b",
        "messages": [
            {
                "role": "system",
                "content": "Responda em português de forma breve. Não use documentos privados.",
            },
            {
                "role": "user",
                "content": "O que significa resistência antimicrobiana? Responda em uma frase.",
            },
        ],
        "temperature": 0.2,
        "max_tokens": 256,
        "stream": False,
    }
    request = Request(
        f"{local_base_url()}/chat/completions",
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "Content-Type": "application/json",
            "Authorization": f"Bearer {local_key()}",
        },
        method="POST",
    )
    try:
        with urlopen(request, timeout=900) as response:
            result = json.load(response)
        print(
            json.dumps(
                {
                    "model": result.get("model"),
                    "content": result["choices"][0]["message"].get("content"),
                    "usage": result.get("usage"),
                },
                ensure_ascii=False,
                indent=2,
            )
        )
    except (HTTPError, URLError, TimeoutError) as error:
        raise SystemExit(
            f"Endpoint unavailable / model still loading / incompatible API: {error}"
        ) from error
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
