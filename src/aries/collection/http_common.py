"""Primitivas HTTP sem parâmetros, endpoints ou limites específicos de fonte."""

import math
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime
from email.message import Message
from email.utils import parsedate_to_datetime
from urllib.request import HTTPRedirectHandler, Request

TRANSIENT_STATUSES = {408, 429, 500, 502, 503, 504}


@dataclass(frozen=True)
class HttpResponse:
    status: int
    body: bytes
    retry_after: str | None = None


AttemptObserver = Callable[[dict[str, object]], None]


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(
        self, req: Request, fp: object, code: int, msg: str, headers: Message, newurl: str
    ) -> None:
        return None


def retry_delay(header: str | None, attempt: int, backoff: float, now: datetime) -> float:
    delay = backoff * 2 ** (attempt - 1)
    if header:
        try:
            parsed = (
                float(header)
                if header.isascii() and header.isdigit()
                else (parsedate_to_datetime(header) - now).total_seconds()
            )
            if parsed == math.inf:
                return math.inf
            if math.isfinite(parsed):
                delay = max(delay, parsed)
        except (ValueError, TypeError, OverflowError):
            pass  # Header inválido mantém backoff; a falha HTTP continua explícita.
    return float(delay)
