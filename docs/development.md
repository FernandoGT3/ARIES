# Desenvolvimento local — Foundation, PubMed e RSS

<a id="desenvolvimento-local--foundation-e-p2-01"></a>

P1-01 COMPLETED. P2-01 **COMPLETED**: baseline de
engenharia e ingestão técnica PubMed verificados offline e com smoke real. Evidência live abaixo.
P2-02 **COMPLETED** em S10: RSS, integração offline comum e smoke ECDC/replay PASSED.
Não implica validação científica AMR/One Health nem conclusão do pipeline.

## Ambiente e reprodução

Python 3.12.x, venv/pip; execução pelo checkout (`PYTHONPATH=src`). Runtime somente
biblioteca padrão, SQLite LOCAL/DEV. Ferramentas/transitivas com versões exatas em
[requirements-dev.txt](../requirements-dev.txt), configuração em [pyproject.toml](../pyproject.toml).
Não há Poetry/uv/Hatch, empacotamento instalável ou frameworks de IA.

```sh
python3.12 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt -r requirements-dev.txt
.venv/bin/ruff check
.venv/bin/ruff format --check
.venv/bin/mypy
.venv/bin/pytest
.venv/bin/python -m compileall -q src tests scripts
.venv/bin/python scripts/check_links.py
git diff --check
```

Para um venv antigo criado sem pip: `.venv/bin/python -m ensurepip --upgrade`.
Ruff usa E4/E7/E9/F/I e 100 colunas. mypy verifica todo `src`, com assinaturas
obrigatórias, check_untyped_defs, warn_return_any e warn_unused_ignores; não usa
strict=true. Testes fora do mypy evitam refatoração das fixtures/unittest nesta
etapa. A fronteira de JSON aceita tipos dinâmicos e valida o contrato em runtime.
Decisão [ADR-017](15-decisions.md#adr-017--baseline-de-engenharia-de-p2-01a).

Pytest executa os 44 testes unittest originais e os novos testes. Fixture autouse
em `tests/conftest.py` bloqueia conexão de sockets e DNS: rede acidental falha.
Testes usam XML sintético, transporte e relógio falsos, bancos temporários; não
usam chave real nem sleeps demorados. Smoke live é comando separado, nunca teste
padrão. O bootstrap pip precisa de rede/cache; a suíte não precisa.

## CLI local preservada

```sh
PYTHONPATH=src .venv/bin/python -m aries tests/fixtures/raw_document.json
PYTHONPATH=src .venv/bin/python -m aries tests/fixtures/raw_document.json --database data/aries.sqlite3
```

JSON UTF-8 até 1 MiB; v1 preservada, v2 documentada no [modelo](09-data-model.md#evolução-p2-01--contratos-v2).
Sem `--database` apenas valida. Com a opção, salva pelo repository. Pai do banco
precisa existir; não há banco padrão nem migração destrutiva. Entrada inválida não
cria banco. Schema SQLite 1 mantém compatibilidade com P1; timeout SQLite 5 s,
sem retries de persistência. `python -m aries --help` não faz requisição externa.

Sucesso: exit 0 e JSON stdout. Falha esperada: exit 1 e JSON stderr. Uso/configuração
inválida: exit 2/argparse. Código sanitizado, IDs, duração e contadores não expõem
corpo, título, contato, chave ou caminho do banco. Códigos locais: INPUT_UNREADABLE,
INPUT_TOO_LARGE, INVALID_JSON, INVALID_DOCUMENT, IDENTITY_CONFLICT, VERSION_CONFLICT,
INCOMPATIBLE_DATABASE, CORRUPT_STORAGE, STORAGE_BUSY (recuperável), PERSISTENCE_ERROR.

## Ingestão PubMed manual

Confira as [condições oficiais](04-data-sources.md#verificação-oficial-de-acesso-pubmed--s9).
A CLI consome `NCBI_EMAIL` (contato válido do desenvolvedor), `NCBI_TOOL` (padrão
aries-prototype), `NCBI_API_KEY` (opcional). Não carrega `.env` automaticamente.
`.env.example` contém apenas nomes/comentários; use o ambiente do processo.
Nenhum contato ou chave deve entrar no Git. Não use valores fictícios em chamadas reais.

Com NCBI_EMAIL já definido no ambiente:

```sh
# EXAMPLE / DEVELOPMENT QUERY — não é estratégia científica oficial do ARIES.
PYTHONPATH=src .venv/bin/python -m aries ingest pubmed \
  --query 'antimicrobial resistance[Title/Abstract]' \
  --database data/pubmed.sqlite3 --max-records 3 --batch-size 2
```

| Opção | Padrão / limites locais |
|---|---|
| --query | Obrigatória; 1–2000 caracteres; nenhum default científico. |
| --database | Obrigatória; pai existente. |
| --max-records | 100; 1–1000. Não colhe a base inteira. |
| --batch-size | 20; 1–100 IDs por EFetch. |
| --timeout | 20 s; >0 e ≤60; socket, não deadline global. |
| --max-attempts | 3; 1–3 por requisição. |
| --requests-per-second | 2; >0 e ≤3 sem chave / ≤10 com chave. |
| --backoff-seconds | 1; >0 e ≤10; exponencial por retry. |

Os limites são escolhas conservadoras do protótipo, exceto tetos oficiais de taxa.
Não execute clientes concorrentes sem coordenar o limite compartilhado de IP/chave.
Consulte horário recomendado pela NCBI para trabalhos grandes; não há agendador.

Uma busca ESearch captura até o limite de IDs, ordenados por pub_date; EFetch
percorre os lotes. Capturar a lista antes evita repetir a busca entre páginas.
A saída inclui total_hits, selected_ids, limited, query_translation e tipos de
warnings. É um recorte técnico; não mede cobertura/recall ou representatividade.

Eventos `http_attempt` e aviso NCBI vão a stderr, inclusive em sucesso. O resultado
final traz ExecutionRecord v2, configuração pública e recibos dos saves. Salve
stdout/stderr em arquivos locais ignorados se precisar auditar execuções; o banco
não armazena ExecutionRecord. Query pública e IDs podem aparecer nessa saída;
não forneça dados sensíveis na consulta. Email/chave nunca são registrados.

Falha para na primeira ocorrência e conserva saves anteriores. Count=0 válido gera
sucesso com zero; ESearch/EFetch incompleto ou XML inválido gera falha. Erros:
HTTP_nnn, HTTP_TIMEOUT, NETWORK_ERROR, TLS_ERROR, RESPONSE_TOO_LARGE, INVALID_XML,
UNSAFE_XML, SOURCE_ERROR, INVALID_RESPONSE, INVALID_SEARCH_RESPONSE,
PARTIAL_SEARCH_RESPONSE, INVALID_PMID, INVALID_RECORD, UNSUPPORTED_RECORD_TYPE,
PARTIAL_FETCH_RESPONSE, INVALID_DOCUMENT e códigos de persistência. Retry somente
na [política HTTP](04-data-sources.md#verificação-oficial-de-acesso-pubmed--s9).
Falha não significa ausência de eventos científicos.

## Uso do port e leitura

Não é necessário refazer rede para ler o que foi salvo:

```python
import json
from aries.persistence.sqlite import SQLiteDocumentRepository
from aries.repository import DocumentRepository

with SQLiteDocumentRepository("data/pubmed.sqlite3") as adapter:
    repository: DocumentRepository = adapter
    document = repository.get_by_external_identity("pubmed", "PMID_RECEBIDO")
    if document is not None:
        metadata = json.loads(document.metadata_json or "{}")
        times = repository.collection_times(document.document_id, document.document_version)
        snapshot = repository.get(document.document_id, document.document_version)
        assert snapshot == document
```

Use o PMID retornado na execução. `get(id)` retorna a última versão inserida;
`get(id, version)` recupera snapshot histórico. Recibos das execuções preservam IDs
para essas leituras. Mesma evidência reutiliza versão; nova coleta acrescenta
observação; texto/metadata alterado cria snapshot com identidade preservada.
Banco pode ser inspecionado localmente com PRAGMA integrity_check/foreign_key_check.
Não há matching cross-source ou semântico. Conteúdo real não deve ser versionado.

## CI

[Workflow](../.github/workflows/ci.yml): push e pull_request, runner Ubuntu,
Python 3.12, instalação via pip, Ruff check/format, mypy, pytest, compileall, links e
diff check. Somente contents:read; sem secrets de usuário, PubMed ou etapa live.
A instalação do runner/ferramentas usa rede; nenhuma verificação de aplicação a usa.
Actions v7 fixadas por SHA, conferidas nos repositórios oficiais.
**CI_REMOTE_EXECUTION = VERIFIED** para o baseline P2-01, verificado em 2026-09-29:
workflow **Quality**, SHA `c9a0334c3293740c45650c18b2fe8ca403d4a910`,
[run 36572682082](https://github.com/FernandoGT3/ARIES/actions/runs/36572682082),
status completed / conclusion success; criado 2026-09-29T13:06:10Z e finalizado
2026-09-29T13:06:32Z. Job quality e todos os checks concluíram com sucesso.
Consulta read-only via gh; nenhum push feito para esta verificação.
Essa evidência não verifica alterações locais posteriores de P2-02, cujo CI remoto
permanece PENDING até uma execução do respectivo commit.

<a id="validação-registrada"></a>

## Validação registrada — S9

Baseline P1 antes das mudanças: 44 testes unittest passaram. P2: **127 testes pytest
passaram**, além de 82 subtestes herdados; Ruff check/format, mypy de 11 módulos e
compileall passaram. Inclui parsing/Unicode/datas/metadata ausente, dois tipos de
registro, paginação, zero resultados, timeout, retries, rate limit, Retry-After,
redirecionamentos, limites, erros de banco, execução parcial e preservação v1.

Integração offline demonstra primeira gravação, replay, mudança de texto/metadata,
identidade estável, versões antigas, reabertura, integrity_check=ok e nenhuma
violação de FK. Nenhum teste valida conclusão científica ou qualidade da query.
Reprodução em venv temporário limpo: instalação pelos manifests, pip check, Ruff,
mypy e a suíte de 124 testes então existente passaram; três casos adicionais de
falha passaram na suíte final de 127. CLI antiga e nova foram verificadas.
191 links/âncoras internos, compileall e git diff --check passaram; revisão de arquivos não
encontrou credenciais/contato real ou corpus entre os candidatos ao versionamento.

## Live Smoke Test

**PASSED**, executado separadamente da suíte padrão, com contato fornecido pelo
usuário somente no ambiente e sem API key. Consulta de demonstração, não estratégia
científica oficial: `antimicrobial resistance[Title/Abstract]`.

| Evidência | Resultado observado |
|---|---|
| Período UTC | 2026-09-28 23:36:12.756325 a 23:36:16.576452 |
| Limites | max-records=3; batch-size=2; duas execuções explícitas |
| Primeira execução | 3 solicitados, 3 recebidos, 3 identidades criadas; succeeded / exit 0 |
| Segunda execução | 3 recebidos; 0 criados, 3 duplicados, 0 versões novas; succeeded / exit 0 |
| PMIDs retornados | 42542126, 42569368, 42729539 |
| SQLite após replay | 3 documentos, 3 snapshots, 6 observações de coleta |
| Verificação do banco | integrity_check=ok; foreign_key_check sem violações |
| Reprodução | Reabertura pelo repository confirmou IDs, versões, hashes e duas coletas por documento |
| Conteúdo | Os três registros declarados como abstract; texto não incluído nesta evidência |

Banco real permaneceu apenas em data/ ignorado pelo Git. Nenhum abstract, XML real,
email ou chave foi adicionado ao versionamento. A mudança de conteúdo/metadata e a
preservação de snapshots anteriores foram verificadas com fixtures controladas, não
por alteração artificial dos registros reais da fonte.

P2-01 **COMPLETED** no escopo técnico de S9: checks locais, testes offline, CI
configurado e integração real demonstrada. A execução remota ainda não tinha sido verificada em S9;
a seção CI registra a confirmação posterior em S10. O resultado live não mede relevância, cobertura, recall ou validade
científica da query; OQ-011 permanece OPEN. Repita o comando manual acima para um
novo smoke: os resultados podem mudar com atualizações da fonte.

## Limites e próximo milestone

Não há pré-processamento linguístico, classificação, LLM, embeddings, FAISS, RAG,
revisão, alertas, PostgreSQL ou deployment. XML integral, execução durável, restart
por cursor, busca exaustiva e fontes além de PubMed/RSS não estão implementados. Modelos e
frameworks-alvo mantêm seus status. Query científica permanece OQ-011 OPEN.

Próximo recomendado: **P3-01: preparação** — produzir versão textual utilizável;
limpeza, deduplicação, tratamento de idioma e transformação rastreável. Ainda Planned.

## RSS manual — P2-02

[Verificação e condições ECDC](04-data-sources.md#verificação-oficial-rss-ecdc--s10--p2-02).
Após conferir a fonte e os termos, exemplo de smoke técnico (não recorte científico):

```sh
PYTHONPATH=src .venv/bin/python -m aries ingest rss \
  --source-id ecdc_news --source-name 'ECDC News/press releases' \
  --feed-url https://www.ecdc.europa.eu/en/taxonomy/term/1307/feed \
  --database data/rss-smoke.sqlite3 --max-records 3 --timeout 20
# Repetir exatamente o comando com o mesmo banco para verificar replay.
```

Sem URL default, NCBI params, credenciais RSS ou carregamento de .env. --source-id,
--feed-url e --database são obrigatórios; --source-name opcional. --max-records
padrão 100, intervalo 1–1000; --timeout padrão 20 s, >0 até 60; --max-attempts padrão
3, intervalo 1–3; --backoff-seconds padrão 1, >0 até 10. Limites locais; não são
rate limits declarados pela fonte. Somente uma resposta/feed por invocação, além
de retries limitados. O limite de registros é aplicado depois do download.

URL de aquisição: HTTPS, porta 443, hostname DNS, sem credenciais/query/fragmento,
whitespace ou IP literal; nomes localhost/local/internal são recusados. Escopo é
uma CLI operada com **fonte pública previamente verificada**, não serviço/proxy
exposto a URLs de usuários externos. Não há resolução/pinning DNS; não se promete
proteção completa contra DNS rebinding ou egress de produção. Item URLs são apenas
evidência, nunca acessadas. Redirects (inclusive mesmo host) falham; configure o
endpoint final oficial após verificar mudança, não siga redirects automaticamente.

XML: máximo 2 MiB, 64 níveis e 20000 nós; UTF-8 (BOM permitido), DTD e declarações
de entidades recusadas antes do parser. Sem resolução de recursos, XInclude ou
HTML rendering. Content-Encoding comprimido é rejeitado; Accept-Encoding identity.
ElementTree não é validador universal de RSS; versões de Python/Expat devem ser
mantidas atualizadas. Atom, RSS 1.0, outros encodings e estruturas não suportadas
falham explicitamente. Sem dependência externa adicional.

Exit 0/1/2 e ExecutionRecord/recibos mantêm a convenção PubMed. Eventos HTTP incluem
fonte/execução/tentativa/duração/status, sem corpo/headers. IDs externos RSS podem
ser URLs públicas e aparecem nos recibos. Metadata autoral pertence ao snapshot,
não aos logs. Novos códigos: UNSUPPORTED_CONTENT_ENCODING, UNSUPPORTED_FEED_FORMAT,
UNSUPPORTED_XML_ENCODING, XML_LIMIT_EXCEEDED, INVALID_FEED, INVALID_RSS_FIELD,
INVALID_GUID, INVALID_ITEM_URL, MISSING_ITEM_URL, MISSING_ITEM_IDENTITY,
DUPLICATE_ITEM_IDENTITY; demais erros HTTP/contrato/persistência seguem o padrão.
Mesmo feed pode ter execução parcial se um item posterior falhar. Nenhum dado real
vai ao Git. Raw/Object Storage = OPEN; banco local não preserva XML integral.


## Live RSS Smoke Test — S10

**PASSED**, separado do pytest/CI, em 2026-09-29. CLI do exemplo acima executada
duas vezes em banco novo sob data/ ignorado, com intervalo local de 2 s.
Sem autenticação, scraping ou fetch de páginas de itens.

| Evidência | Resultado observado |
|---|---|
| Fonte | ecdc_news; ECDC News/press releases; endpoint oficial da seção RSS manual |
| Período UTC | 2026-09-29T13:32:49.332183Z a 2026-09-29T13:32:52.901550Z |
| Execução inicial | cb5305b9-ceb1-4ce1-9617-d3a2e4da699c; 3 processados, 3 criados, 0 duplicados/atualizados/erros; succeeded, exit 0 |
| Replay | e31440c6-af8a-4522-ba1f-54893a74fb18; 3 processados, 0 criados, 3 duplicados, 0 atualizados/erros; succeeded, exit 0 |
| Persistência | 3 documentos, 3 versões, 6 observações; schema 1; IDs/versões/hashes estáveis |
| Integridade | integrity_check=ok; foreign_key_check sem violações; repository reaberto confirmou duas coletas por snapshot |
| Conteúdo | 3 feed_summary; nenhum corpo ou XML real incluído na evidência/Git |

Snapshot alterado foi testado somente com fixtures; não se modificou evidência real
para simular atualização. Não se repetiu o live PubMed em S10: compatibilidade e
replay foram verificados offline, e o smoke S9 permanece registrado acima. O teste
multi-fonte principal usa collectors reais com transportes sintéticos no mesmo banco,
não substitui seus parsers nem o repository. Não é experimento científico.

## Validação final — S10 / P2-02

Em 2026-09-29, os comandos da seção Ambiente e reprodução passaram:

| Verificação | Resultado |
|---|---|
| pytest com PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 | **234 passed, 82 subtests passed**; conftest bloqueia sockets/DNS, sem integração externa |
| Ruff check / format --check | PASSED / PASSED |
| mypy | PASSED, 15 módulos em src |
| compileall src/tests/scripts | PASSED |
| check_links | 216 links/âncoras internos, 0 problemas |
| git diff --check | PASSED |
| CLIs | Help PubMed/RSS e testes de ingestão/replay offline passaram; CLI JSON histórica preservada |
| Integração multi-fonte | Uma instância repository/SQLite, 6 identidades, 7 snapshots após alteração RSS e 15 observações; integrity_check=ok, sem violações FK |

Os seis arquivos Python de testes do baseline c9a0334 (incluindo conftest) foram
comparados byte a byte e permanecem intactos. Contratos, repository, adapter SQLite,
parser/CLI PubMed, manifests e workflow também não mudaram. O ajuste PubMed limita-se
à extração de primitivas HTTP comuns; seus testes existentes continuam passando.
Novo teste de metadata alterada verifica mesmo hash com snapshot distinto;
validação de XML/URL, falha recuperável e bloqueio DNS têm casos adicionais.

Revisão do diff e dos arquivos candidatos não encontrou credencial, contato real,
banco ou corpus real entre eles; artefatos live estão ignorados. Âncoras anteriores
dos títulos alterados foram preservadas por IDs HTML explícitos. O compilado
histórico recebeu apenas uma nota de encaminhamento às OQs atuais.

P2-02 **COMPLETED** no escopo técnico. CI remoto do baseline VERIFIED; alterações
locais de P2-02 ainda PENDING remoto, sem push. Próximo milestone: P3-01: preparação,
conforme o roadmap. Nenhuma etapa posterior implementada.
