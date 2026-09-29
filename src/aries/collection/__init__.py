"""Fronteira multi-fonte: payload específico entra; RawDocument sai."""

from collections.abc import Iterator
from dataclasses import dataclass
from typing import Protocol, TypeVar

from aries.contracts import ContractError, RawDocument


class CollectionParameters(Protocol):
    def execution_metadata(self) -> dict[str, object]:
        """Parâmetros públicos da execução; nunca credenciais ou conteúdo coletado."""
        ...


@dataclass(frozen=True)
class CollectionRequest:
    """Consulta PubMed preservada por compatibilidade com P2-01."""

    query: str
    max_records: int = 100
    batch_size: int = 20

    def __post_init__(self) -> None:
        if not isinstance(self.query, str) or not self.query.strip() or len(self.query) > 2000:
            raise ContractError("query: texto entre 1 e 2000 caracteres obrigatório")
        try:
            self.query.encode("utf-8")
        except UnicodeEncodeError:
            raise ContractError("query: texto UTF-8 válido obrigatório") from None
        for name, upper in (("max_records", 1000), ("batch_size", 100)):
            value = getattr(self, name)
            if type(value) is not int or not 1 <= value <= upper:
                raise ContractError(f"{name}: fora do limite local")

    def execution_metadata(self) -> dict[str, object]:
        return {"query": self.query, "max_records": self.max_records, "batch_size": self.batch_size}


class CollectionError(RuntimeError):
    """Erro sanitizado; não contém URL de requisição, resposta ou credenciais."""

    def __init__(
        self, code: str, *, retryable: bool = False, external_id: str | None = None
    ) -> None:
        self.code = code
        self.retryable = retryable
        self.external_id = external_id
        super().__init__(code)


RequestT = TypeVar("RequestT", bound=CollectionParameters, contravariant=True)


class Collector(Protocol[RequestT]):
    source_id: str
    component: str
    version: str

    def collect(self, request: RequestT) -> Iterator[RawDocument]:
        """Vazio significa sucesso; falha explícita conserva itens já entregues."""
        ...
