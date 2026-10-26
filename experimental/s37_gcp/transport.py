"""Loopback HTTP only, no proxy/redirects/retries, separate connect and I/O timeouts."""

import http.client
import json
import os
import re
import stat
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path
from time import monotonic
from typing import Any, Protocol

from .config import InferenceError, Settings

MODEL_LOADING_RESPONSE = {
    "error": {
        "code": 503,
        "message": "Loading model",
        "type": "unavailable_error",
    }
}


def strict_json(value: str | bytes) -> Any:
    def unique(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
        result: dict[str, Any] = {}
        for name, item in pairs:
            if name in result:
                raise ValueError("duplicate")
            result[name] = item
        return result

    def invalid(value: str) -> None:
        raise ValueError("nonfinite")

    try:
        return json.loads(value, object_pairs_hook=unique, parse_constant=invalid)
    except (ValueError, TypeError, UnicodeError, RecursionError):
        raise InferenceError("INVALID_JSON") from None


@dataclass(frozen=True)
class Reply:
    payload: Any = field(repr=False)
    connect_seconds: float
    response_seconds: float


class Transport(Protocol):
    def request(self, method: str, path: str, payload: dict[str, Any] | None = None) -> Reply: ...


class HttpTransport:
    def __init__(
        self,
        settings: Settings,
        key_file: Path,
        *,
        observer: Callable[[dict[str, Any]], None] | None = None,
    ) -> None:
        self.settings = settings
        self.observer = observer
        try:
            fd = os.open(key_file, os.O_RDONLY | os.O_NOFOLLOW)
            with os.fdopen(fd, "rb") as f:
                info = os.fstat(f.fileno())
                if (
                    not stat.S_ISREG(info.st_mode)
                    or info.st_mode & 0o077
                    or info.st_uid != os.getuid()
                ):
                    raise InferenceError("PRIVATE_KEY_REQUIRED")
                key = f.read(67).strip()
            if not re.fullmatch(rb"[a-f0-9]{64}", key):
                raise InferenceError("PRIVATE_KEY_REQUIRED")
            self._key = key.decode("ascii")
        except OSError:
            raise InferenceError("PRIVATE_KEY_REQUIRED") from None

    def request(self, method: str, path: str, payload: dict[str, Any] | None = None) -> Reply:
        if (method, path) not in {
            ("GET", "/health"),
            ("GET", "/v1/models"),
            ("POST", "/v1/chat/completions"),
        } or (method == "GET" and payload is not None):
            raise InferenceError("INVALID_OPERATION")

        def observe(stage: str, **values: Any) -> None:
            if self.observer is not None:
                self.observer({"stage": stage, **values})

        encoded = (
            json.dumps(payload, ensure_ascii=True, allow_nan=False).encode() if payload else None
        )
        if encoded and len(encoded) > 200000:
            raise InferenceError("REQUEST_TOO_LARGE")
        connection = http.client.HTTPConnection(
            "127.0.0.1",
            int(self.settings.endpoint.rsplit(":", 1)[1]),
            timeout=self.settings.connect_timeout,
        )
        start = monotonic()
        connected = False
        try:
            observe("connect")
            connection.connect()
            observe("connection_established")
            connect_seconds = monotonic() - start
            connected = True
            assert connection.sock is not None
            connection.sock.settimeout(self.settings.read_timeout)
            connection.request(
                method,
                path,
                body=encoded,
                headers={
                    "Authorization": f"Bearer {self._key}",
                    "Content-Type": "application/json",
                    "Accept": "application/json",
                    "Connection": "close",
                },
            )
            observe("request_sent", request_sent=True)
            response = connection.getresponse()
            observe("response_headers", http_status=response.status, response_received=True)
            if response.status != 200:
                if response.status == 503 and method == "GET" and path == "/health":
                    content_type = response.getheader("Content-Type", "").split(";")[0].strip()
                    if content_type == "application/json":
                        try:
                            data = response.read(self.settings.max_response_bytes + 1)
                        except (TimeoutError, OSError, http.client.HTTPException):
                            raise InferenceError("HTTP_UNAVAILABLE") from None
                        if len(data) <= self.settings.max_response_bytes and data.strip():
                            try:
                                loading = strict_json(data)
                            except InferenceError:
                                loading = None
                            if loading == MODEL_LOADING_RESPONSE:
                                raise InferenceError("MODEL_LOADING")
                code = {
                    401: "HTTP_UNAUTHORIZED",
                    403: "HTTP_FORBIDDEN",
                    429: "HTTP_RATE_LIMIT",
                    500: "HTTP_SERVER_ERROR",
                    503: "HTTP_UNAVAILABLE",
                }.get(response.status, "HTTP_REJECTED")
                raise InferenceError(code)
            if response.getheader("Content-Type", "").split(";")[0].strip() != "application/json":
                raise InferenceError("INVALID_CONTENT_TYPE")
            data = response.read(self.settings.max_response_bytes + 1)
            if len(data) > self.settings.max_response_bytes:
                raise InferenceError("RESPONSE_TOO_LARGE")
            if not data.strip():
                raise InferenceError("EMPTY_RESPONSE")
            observe("response_body", response_received=True)
            return Reply(strict_json(data), connect_seconds, monotonic() - start - connect_seconds)
        except TimeoutError:
            raise InferenceError("READ_TIMEOUT" if connected else "CONNECT_TIMEOUT") from None
        except (OSError, http.client.HTTPException):
            raise InferenceError("TRANSPORT_FAILED") from None
        finally:
            connection.close()


def readiness(transport: Transport, settings: Settings) -> None:
    health = transport.request("GET", "/health").payload
    if not isinstance(health, dict) or health.get("status") != "ok":
        raise InferenceError("MODEL_NOT_READY")
    models = transport.request("GET", "/v1/models").payload
    if (
        not isinstance(models, dict)
        or not isinstance(models.get("data"), list)
        or len(models["data"]) != 1
        or not isinstance(models["data"][0], dict)
        or models["data"][0].get("id") != settings.model
    ):
        raise InferenceError("MODEL_IDENTITY_MISMATCH")
