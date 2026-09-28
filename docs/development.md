# Fundação local de desenvolvimento — P1-01

**P1-01: COMPLETED no escopo Foundation de S8.** Implementados contratos próprios,
CLI local, DocumentRepository e SQLite LOCAL/DEV. PostgreSQL é TARGET; LangChain/
LangGraph TARGET-CANDIDATE, FAISS TARGET-PROTOTYPE, CrewAI ALTERNATIVE e LangSmith
OPTIONAL / OPEN. Nenhum alvo instalado. Decisões em ADR-004/005/006/008/015/016.

## Ambiente e reprodução

Python **3.12.x** com venv, unittest e sqlite3 da biblioteca padrão; nenhuma dependência
externa de execução ou teste (`requirements.txt`). Verificado em **CPython 3.12.3,
SQLite 3.45.1, Linux**. `.python-version` registra a série; não instala Python.
Outras plataformas/versões não foram verificadas.

Na raiz:

```sh
python3.12 -m venv --without-pip .venv
PYTHONPATH=src .venv/bin/python -m unittest discover -s tests -v
PYTHONPATH=src .venv/bin/python -m aries tests/fixtures/raw_document.json
PYTHONPATH=src .venv/bin/python -m aries tests/fixtures/raw_document.json --database data/aries.sqlite3
.venv/bin/python -m compileall -q src tests
git diff --check
```

Não há instalação via pip ou lockfile de terceiros. PYTHONPATH disponibiliza o
pacote do checkout. Packaging, formatter, linter, type checker e CI não estão
configurados; compileall não equivale a lint ou análise estática. O venv, os caches
e bancos locais/sidecars ficam ignorados pelo Git. Testes usam diretórios temporários.

## Configuração e CLI

`python -m aries CAMINHO [--database CAMINHO_SQLITE]` aceita JSON UTF-8 até **1 MiB**
(limite do validador local, não tamanho máximo do futuro corpus). Sem a opção,
valida como antes, sem persistir. Com ela, cria banco limpo ou reabre schema local
compatível e salva atomicamente o RawDocument. O diretório pai deve existir; não
cria diretórios automaticamente. O caminho é explícito e não há banco padrão.
Não carrega `.env` nem variáveis de aplicação; `.env.example` documenta esse limite.

Exemplo [sintético](../tests/fixtures/README.md) no contrato
[RawDocument v1](09-data-model.md#contratos-v1-da-fundação-local). Campos desconhecidos
e duplicados são rejeitados; texto nunca é interpretado como instrução.

Sucesso: exit **0**, JSON em stdout. Falha esperada: exit **1**, JSON em stderr;
uso incorreto dos argumentos: exit **2**/mensagem argparse. O registro contém UUID,
etapa, componente/versões, documento/versão/fonte quando conhecidos, tempos/duração,
tentativa, estado, contadores e código de erro. Não inclui corpo, título, URL,
caminho local ou detalhes de exceção. IDs de correlação devem ser não sensíveis.

Com `--database`, persistence_outcome distingue `created` (identidade nova),
`version_created` (novo snapshot) e `unchanged` (snapshot reutilizado). Não confundir
nova versão com novo documento. created_count conta identidades; duplicate_count
conta UNCHANGED; processed_count conta entradas válidas e error_count falhas da
operação. None nos contadores opcionais significa desconhecido/não medido.
Contadores não formam necessariamente uma partição; VERSION_CREATED é explícito.

| Código | Resultado |
|---|---|
| INPUT_UNREADABLE | Arquivo ausente/inacessível; failed_terminal. |
| INPUT_TOO_LARGE | Mais de 1 MiB; failed_terminal. |
| INVALID_JSON | UTF-8/JSON inválido ou limite do parser; failed_terminal. |
| INVALID_DOCUMENT | Contrato inválido; failed_terminal. |
| IDENTITY_CONFLICT | ID interno já pertence a outra identidade; failed_terminal. |
| VERSION_CONFLICT | Token de versão reutilizado para evidência diferente; failed_terminal. |
| INCOMPATIBLE_DATABASE | Banco de outra aplicação/schema; failed_terminal, sem migração. |
| CORRUPT_STORAGE | Snapshot/identidade/hash inválido na leitura; failed_terminal. |
| STORAGE_BUSY | Lock SQLite; failed_retryable, sem retry automático. |
| PERSISTENCE_ERROR | Demais falhas de acesso/armazenamento; failed_terminal. |

Timeout padrão do adapter: **5 s**, configurável pelo argumento Python `timeout`
(0 nos testes de lock); não é SLA. Nenhum retry automático. Banco só é aberto após
validar a entrada; entrada inválida não cria banco. Falha não significa ausência de evento.

## Uso do port e leitura

A CLI é composition root e escolhe o adapter. Código de domínio usa somente o port:

```python
from aries.persistence.sqlite import SQLiteDocumentRepository
from aries.repository import DocumentRepository

with SQLiteDocumentRepository("data/aries.sqlite3") as adapter:
    repository: DocumentRepository = adapter
    document = repository.get("synthetic-document-001")
    if document is not None:
        times = repository.collection_times(document.document_id, document.document_version)
```

Regras de identidade, versões e schema: [modelo de dados](09-data-model.md#persistência-local-da-foundation).
Repetir save reutiliza documento/versão; nova coleta conserva observação. Conteúdo ou
metadados modificados sob versão existente são rejeitados, exigindo token novo.
get retorna a última versão **inserida**, não a data de publicação mais recente.
Não há fusão cross-source ou semântica. Leitura revalida schema, vínculo e hash.

## Validação registrada

S7 entregou inicialmente 15 testes de contratos/CLI. Em S8, **44 testes offline
passaram**, incluindo todos os anteriores e cobertura de banco limpo, roundtrip,
proveniência/texto/timestamps/hash, identidade externa/interna, replay, recolheita,
versões/conflitos, reabertura, fontes distintas, corrupção, lock e rollback.
Ver [tests/README.md](../tests/README.md). A CLI foi reproduzida em venv temporário
limpo, sem pip/dependências: validação, gravação, replay e falha de persistência.
O banco demonstrou integrity_check=ok, foreign_key_check vazio e uma identidade,
uma versão e uma observação após replay. compileall e git diff --check passaram;
159 links/âncoras internos foram verificados sem problemas. Inspeção de imports
confirmou somente biblioteca padrão e ARIES, sem frameworks/bancos-alvo no core.
Não há experimento científico ou benchmark AMR.

## Limites e próximo milestone

Foundation não executa HTTP, ingestão, classificação, extração, LLM, RAG, revisão
humana, notificações ou dashboard. ExecutionRecord não é scheduler nem histórico
persistido de execuções; lotes por fonte/cursor serão definidos em P2-01. Não há
migrations PostgreSQL, operação de produção, matching de eventos ou exactly-once.

Próximo: **P2-01 — Minimum ingestion / PubMed vertical slice**, após definir consulta/
recorte (OQ-011), acesso/uso (OQ-013) e contrato específico de collector. Nenhuma
chamada PubMed foi realizada. Relações: FR-010; NFR-001/002/003/004/005/009/010;
RR-002; OR-007; AO-02/AO-03/AO-05.
