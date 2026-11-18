"""Cliente de replay com a mesma interface de ``RSSHttpClient.fetch``.

Devolve o payload gravado localmente para a URL configurada, depois de conferir o
SHA-256 fixado. Não acessa a rede; qualquer divergência é falha de aquisição tipada.
"""

from __future__ import annotations

from hashlib import sha256
from pathlib import Path

from aries.collection import CollectionError

MAX_PAYLOAD = 5 * 1024 * 1024


class ReplayClient:
    mode = "REPLAY"

    def __init__(self, feed_url: str, payload: Path, payload_sha256: str) -> None:
        self.feed_url = feed_url
        self.payload = payload
        self.payload_sha256 = payload_sha256

    def fetch(self, feed_url: str) -> bytes:
        if feed_url != self.feed_url:
            raise CollectionError("REPLAY_URL_MISMATCH")
        try:
            if self.payload.is_symlink() or not self.payload.is_file():
                raise CollectionError("REPLAY_UNAVAILABLE")
            data = self.payload.read_bytes()
        except OSError as error:
            raise CollectionError("REPLAY_UNAVAILABLE") from error
        if len(data) > MAX_PAYLOAD:
            raise CollectionError("REPLAY_TOO_LARGE")
        if sha256(data).hexdigest() != self.payload_sha256:
            raise CollectionError("REPLAY_HASH_MISMATCH")
        return data
