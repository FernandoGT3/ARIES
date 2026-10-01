"""GET oficial limitado e com recibos; bloqueios encerram o host, sem redirects."""

import gzip
import io
import ssl
import time
import zlib
from collections.abc import Callable
from datetime import datetime, timezone
from hashlib import sha256
from http.client import HTTPException
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
from urllib.request import Request, build_opener

from aries.collection import CollectionError
from aries.collection.http_common import HttpResponse, NoRedirect, retry_delay
from aries.contracts import ContractError

LIMIT = 8 * 1024 * 1024
HOSTS = {"www.ecdc.europa.eu", "pmc.ncbi.nlm.nih.gov"}


def validate_url(url: str) -> None:
    try:
        p = urlsplit(url)
        port = p.port
    except ValueError:
        raise ContractError("reaudit: URL oficial inválida") from None
    if (
        p.scheme != "https"
        or p.hostname not in HOSTS
        or port not in (None, 443)
        or p.username
        or p.password
        or p.fragment
        or not url.isascii()
        or any(c.isspace() or ord(c) < 32 for c in url)
    ):
        raise ContractError("reaudit: URL oficial inválida")
    if p.hostname == "pmc.ncbi.nlm.nih.gov" and p.path != "/api/oai/v1/mh/":
        raise ContractError("reaudit: somente API PMC OAI documentada")


def transport(url: str, timeout: float) -> HttpResponse:
    validate_url(url)
    request = Request(
        url,
        headers={
            "User-Agent": "ARIES/0.1.0 (academic publication audit)",
            "Accept-Encoding": "gzip, deflate",
            "Accept": "*/*",
        },
    )
    try:
        with build_opener(NoRedirect()).open(request, timeout=timeout) as response:
            body = response.read(LIMIT + 1)
            if len(body) > LIMIT:
                raise CollectionError("RESPONSE_TOO_LARGE")
            encoding = response.headers.get("Content-Encoding", "identity").lower()
            if encoding == "gzip":
                with gzip.GzipFile(fileobj=io.BytesIO(body)) as compressed:
                    body = compressed.read(LIMIT + 1)
            elif encoding == "deflate":
                decoder = zlib.decompressobj()
                body = decoder.decompress(body, LIMIT + 1)
                if not decoder.eof:
                    raise CollectionError("INVALID_COMPRESSED_RESPONSE")
            elif encoding != "identity":
                raise CollectionError("UNSUPPORTED_CONTENT_ENCODING")
            if len(body) > LIMIT:
                raise CollectionError("RESPONSE_TOO_LARGE")
            return HttpResponse(response.status, body, response.headers.get("Retry-After"))
    except HTTPError as error:
        with error:
            return HttpResponse(error.code, b"", error.headers.get("Retry-After"))
    except (zlib.error, gzip.BadGzipFile, EOFError):
        raise CollectionError("INVALID_COMPRESSED_RESPONSE") from None
    except ssl.SSLError:
        raise CollectionError("TLS_ERROR") from None
    except (OSError, HTTPException, URLError, EOFError):
        raise CollectionError("NETWORK_ERROR", retryable=True) from None


class OfficialClient:
    def __init__(
        self,
        *,
        budget: int = 100,
        send: Callable[[str, float], HttpResponse] = transport,
        sleep: Callable[[float], None] = time.sleep,
        save_receipt: Callable[[dict[str, Any]], None] = lambda row: None,
    ) -> None:
        if type(budget) is not int or not 1 <= budget <= 100:
            raise ContractError("reaudit: orçamento de 1–100 tentativas obrigatório")
        self.budget, self.send, self.sleep, self.save_receipt = budget, send, sleep, save_receipt
        self.receipts: list[dict[str, Any]] = []
        self.blocked: set[str] = set()

    def get(self, url: str) -> bytes:
        validate_url(url)
        host = urlsplit(url).hostname or ""
        if host in self.blocked:
            raise CollectionError("HOST_STOPPED")
        for attempt in range(1, 3):
            if len(self.receipts) >= self.budget:
                raise CollectionError("REQUEST_BUDGET_EXHAUSTED")
            self.sleep(1.0)  # <=1 requisição/s, serial, inclusive entre tentativas.
            started = datetime.now(timezone.utc)
            status = header = failure = None
            body = b""
            try:
                response = self.send(url, 20.0)
                status, header, body = response.status, response.retry_after, response.body
                if status != 200:
                    failure = CollectionError(
                        f"HTTP_{status}", retryable=status in {408, 500, 502, 503, 504}
                    )
                elif len(body) > LIMIT:
                    failure = CollectionError("RESPONSE_TOO_LARGE")
            except CollectionError as error:
                failure = error
            finished = datetime.now(timezone.utc)
            row = {
                "receipt_version": "official-get-v1",
                "url": url,
                "attempt": attempt,
                "started_at": started.isoformat(),
                "finished_at": finished.isoformat(),
                "http_status": status,
                "error_code": failure.code if failure else None,
                "response_sha256": sha256(body).hexdigest() if not failure else None,
                "duration_seconds": (finished - started).total_seconds(),
            }
            self.receipts.append(row)
            self.save_receipt(row)
            if failure is None:
                return body
            if status in {401, 403, 429} or failure.code == "TLS_ERROR":
                self.blocked.add(host)
            if not failure.retryable or attempt == 2:
                raise failure
            delay = retry_delay(header, attempt, 1.0, finished)
            if delay > 60:
                raise failure
            self.sleep(delay)
        raise AssertionError("unreachable")
