# TCC II — D4: ciclo de monitoramento orquestrado em LangGraph (proposta v1)

**Status:** IMPLEMENTADA E VERIFICADA OFFLINE em 17/11/2026 (implementação autorizada pelo
responsável; [ADR-053](15-decisions.md#adr-053--ciclo-de-monitoramento-d4-orquestrado-em-langgraph-sem-agendador)),
com demonstração local de dois ciclos (seção 11). Nada agendado: a repetição de dois ciclos
numa sessão **não** é o agendamento semanal planejado (segunda, quarta e sexta pela manhã,
`America/Sao_Paulo`), que é a frente D4-S (seção 13): implementada em código em 18/11/2026,
**não** ativada no sistema operacional e sem disparo real comprovado. Demonstração funcional
local, **não** experimento científico nem extensão do Protocolo A. Requisitos
FR-001 e FR-012; objetivo AO-03; arquitetura do TCC I (S1, pp.7–8: um orquestrador que
agenda a coleta, dispara as etapas e permite reprocessamento, com LangGraph como
candidato). Complementa a [ADR-045](15-decisions.md#adr-045--orquestração-funcional-langgraph-e-recuperação-local).

**Direitos:** o responsável considerou aprovados (17/11/2026) os direitos das fontes já usadas
para construir e demonstrar a D4. O que foi efetivamente demonstrado cobre **somente** a
fixture autoral usada no replay; isso não constitui autorização geral para processar
documentos novos do ECDC ou do PubMed, que exige decisão própria antes de qualquer coleta
real. O ciclo registra a decisão e mantém o portão técnico de direitos ativo (seção 7).

## 1. Diagnóstico de reutilização

| Componente | Estado real | Uso na D4 |
| --- | --- | --- |
| `RSSCollector` / `parse_feed` (A01/A03) | `collect(request)` chama `client.fetch(feed_url)`; fixture `tests/fixtures/rss/news.xml` (3 itens) | Reutilizado sem mudança; o replay entra por um cliente local com a mesma interface `fetch` |
| Coletor PubMed (A02) | `PubMedHttpClient` + parser; fixtures `search.xml`/`articles.xml` | Reutilizável pelo mesmo padrão de replay (segunda fonte opcional) |
| `ingest()` + `SQLiteDocumentRepository` (ARIE/1) | Identidade por `source_id`+`external_id`; resultado `CREATED`, `UNCHANGED` ou `VERSION_CREATED`; `ExecutionRecord` com contagens e erro tipado | Reutilizado sem mudança; é a deduplicação persistente **entre execuções** |
| Grafo S42-M (`extensions/s42_m/graph.py`) | `StateGraph` por documento: preparation → retrieval → classification → extraction → summarization → prioritization → technical_validation; arestas condicionais de falha; `trace` com os nós visitados; `execute()` desliga tracing | Reutilizado **como subgrafo** (compilado uma vez, invocado por documento), sem alterar código nem fingerprints |
| A05 `RuleBaselineClassifier`, A06 `RuleExtractor` (`limited-en-v1`), A08 `ExtractiveBaseline`, A09 `ConservativePrioritizer` | Já são os nós do grafo S42-M | Sem duplicação. A política S34 só aceita `rule-extractor/limited-en-v1`, que é exatamente o extrator do grafo; score 0/1/2 só quando A06 e A08 existem |
| `PreparationService` (ARIP/1) | Persiste PreparedDocument | Opcional: o nó `preparation` do grafo já prepara de forma determinística a partir do RawDocument; a D4 grava o PreparedDocument resultante no registro do ciclo |
| Persistência `s37_p`/`s39_p.storage` | Diretórios novos exclusivos, escrita única, envelope selado, reabertura | Reutilizada para o registro de cada ciclo |
| Referência de admissão S37 | O grafo exige `selection_key`, `source`, `admission_file`, `document_id`, `document_version` | A D4 deriva esses campos do documento ingerido e da decisão de direitos do ciclo |
| LangGraph | `langgraph==1.2.16`, `langgraph-checkpoint==4.3.0` (só `MemorySaver`; não há checkpointer SQLite instalado), `langchain-core==1.6.12` | Sem dependência nova |

Conclusão: **compor um grafo novo de controle de ciclos** que invoca o grafo analítico
S42-M como subgrafo por documento. Reescrever o grafo analítico duplicaria agentes e
alteraria fingerprints S42/S43.

## 2. Arquitetura

```text
comando local supervisionado  (python -m d4_monitoring --cycles N --interval S)
  └─ grafo de ciclos D4 (StateGraph, LangGraph)
       start_cycle → acquire → admit → analyze → persist → next_or_stop
                                         │                    │
                       subgrafo S42-M por documento novo      ├─ "next": wait → start_cycle
                       (A04 → retrieval → A05 → A06 →         └─ "stop": finalize → END
                        A08 → A09 → technical_validation)
  persistência entre execuções: SQLite ARIE/1 (documentos) + livro de análises D4
  registro de cada ciclo: diretório privado de escrita única (d4-monitoring-cycle-v1)
```

| Nó do grafo D4 | Responsabilidade | Componentes reutilizados |
| --- | --- | --- |
| `start_cycle` | Abre o ciclo `k`, grava `started.json`, fixa identidade da configuração | `s39_p.storage` |
| `acquire` | Para cada fonte configurada, executa o coletor (replay por padrão) e `ingest()` | `RSSCollector`, coletor PubMed, `ingest`, ARIE/1 |
| `admit` | Classifica cada recibo: novo, nova versão, duplicado, rejeitado por direitos, falha de aquisição; monta a `reference` S37 | Decisão de direitos do ciclo |
| `analyze` | Para cada documento admitido e ainda não analisado nesta configuração, invoca o subgrafo S42-M | `s42_m.graph.build()`/`execute()` |
| `persist` | Grava `results.json` e `receipt.json` do ciclo e acrescenta ao livro de análises | `s39_p.storage`, livro D4 |
| `next_or_stop` | Aresta condicional: ciclos restantes e ausência de falha terminal | — |
| `wait` | Espera o intervalo configurado (limitado); 0 nos testes | relógio injetável |
| `finalize` | Grava o relatório da execução (todos os ciclos) | `s39_p.storage` |

Agentes A10 (aprovação) e A11 (alertas) continuam fora: `alert_authorized=false`,
nenhuma notificação.

## 3. Papel exato do LangGraph e separação de responsabilidades

| Responsabilidade | Onde fica | Observação |
| --- | --- | --- |
| Orquestração das etapas dentro de um documento | Grafo S42-M (existente) | Inalterado |
| Orquestração das etapas de um ciclo | Grafo de ciclos D4 (novo) | Nós e arestas da seção 2 |
| Repetição limitada de ciclos | Mesmo grafo D4: aresta condicional `next_or_stop` → `wait` → `start_cycle` | `max_cycles` e `recursion_limit` derivados; nunca infinito |
| Estado dentro de uma execução | Estado do grafo; `MemorySaver` opcional | Transitório: some ao fim do processo |
| Estado entre execuções independentes | ARIE/1 (identidade e versões dos documentos) + livro de análises D4 | É o que impede reprocesso entre execuções |
| Agendamento externo | **Fora da D4** | cron/systemd/nuvem não configurados; o comando é o gatilho |
| Monitoramento contínuo em produção | **Fora do TCC** | Trabalho futuro |

`MemorySaver` serve só ao estado transitório (por exemplo, inspecionar o estado de cada
super-passo na execução corrente). Não é durável e não pode garantir deduplicação entre
execuções; essa garantia vem da persistência existente.

## 4. Recorrência e não reprocessamento

- **Documento novo** (`CREATED`): admitido e analisado.
- **Duplicado** (`UNCHANGED`, mesma versão): não é analisado de novo se o livro de análises
  já tem `(document_id, document_version, analysis_configuration_sha256)`.
- **Nova versão** (`VERSION_CREATED`): analisada como nova entrada; a análise anterior não
  é sobrescrita.
- **Interrupção:** a execução interrompida grava `interrupted.json` e não grava `report.json`;
  o livro só recebe análises de ciclos já selados (resultados e recibo gravados antes do
  livro). A execução seguinte reconhece os documentos já ingeridos (ARIE/1) e analisa os
  ainda sem registro no livro — retomada por idempotência, com semântica de **ao menos uma
  vez** (seção 12), não por checkpoint de grafo.

## 5. Contrato `d4-monitoring-cycle-v1`

Diretório privado por execução, sob `data/`, com um subdiretório por ciclo (escrita única,
0700/0600, envelope selado). Nenhum texto documental no relatório impresso.

**`run.json`** (execução): `schema`, `run_id`, `started_at`, `configuration` (fontes, modo
`REPLAY` ou `LIVE_COLLECT`, `max_cycles`, `interval_seconds`, limites), `configuration_sha256`,
`software` (hashes de `d4_monitoring`, `s42_m`, coletores, ingestão e núcleos A05–A09),
`graph_topology` (nós e arestas do grafo D4 e do S42-M), `rights_decision` (referência e
hash da decisão de direitos), `alert_authorized: false`, `notifications: 0`.

**`cycle-<k>/results.json`** (ciclo):

| Campo | Conteúdo |
| --- | --- |
| `schema`, `cycle_id`, `index`, `run_id` | Identidade do ciclo (`d4-monitoring-cycle-v1`) |
| `sources[]` | `source_id`, modo, replay (caminho lógico e SHA-256 do payload) ou URL de coleta, `ExecutionRecord` da ingestão |
| `observed[]` | Um registro por item lido: `source_id`, `external_id`, `document_id`, `document_version`, `content_sha256`, `ingestion_outcome` |
| `admission[]` | Por item: `NEW`, `NEW_VERSION`, `DUPLICATE_ALREADY_ANALYZED`, `REJECTED_RIGHTS`, `ACQUISITION_FAILED`, com motivo |
| `processed[]` | Por documento analisado: `selection_key`, ids, `trace` S42-M, `durations`, `errors`, linha completa do subgrafo (prepared, analysis A05/A06/A08/A09) |
| `counts` | observados, novos, novas versões, duplicados, rejeitados por direitos, falhas de aquisição, processados, falhas de etapa, por estado A05 e por score S34 |
| `graph_trace` | Sequência de nós do grafo D4 visitados no ciclo |
| `status` | `COMPLETED`, `COMPLETED_WITH_STAGE_FAILURES`, `ACQUISITION_FAILED`, `INTERRUPTED` |
| `alert_authorized`, `scientific_evaluation` | `false`, `NOT_PERFORMED` |

**`cycle-<k>/receipt.json`**: hashes de `started.json` e `results.json` do ciclo, com
`complete: true` (implementação; ver seção 11).

**Livro de análises** (tabela SQLite própria, `analyses.sqlite3`): acréscimo por documento
analisado, chave `(document_id, document_version, analysis_configuration_sha256)`; nunca
reescrito.

**Códigos de erro:** `ACQUISITION_FAILED` (rede/replay ausente/payload inválido, com
`retryable`), `INVALID_DOCUMENT`, `RIGHTS_NOT_APPROVED`, `STAGE_FAILED:<nó>`,
`INPUT_OR_SOFTWARE_CHANGED`, `CYCLE_LIMIT_REACHED`, `INTERRUPTED`.

**Limites operacionais:** `max_cycles ≤ 10`, `interval_seconds ≤ 3600`, máximo de documentos
por ciclo configurável (padrão 50), coleta real só com `--live` explícito, sem retry
automático além do já existente no coletor.

**Paradas:** ciclos esgotados; falha terminal de configuração ou software; interrupção do
operador. Falha de aquisição de uma fonte não interrompe as demais fontes do ciclo.

**Reabertura:** `reopen(run_dir)` confere envelopes, hashes de recibo, software e
topologia; reabre o ARIE/1 em leitura; revalida cada linha processada com
`s37_p.workflow.validate_row` e com o contrato S34; confere que nenhuma análise do livro
foi alterada e que `alert_authorized` é sempre `false`.

## 6. ADR-053 (aceita; texto em [decisões](15-decisions.md#adr-053--ciclo-de-monitoramento-d4-orquestrado-em-langgraph-sem-agendador))

**ADR-053 — Ciclo de monitoramento D4 orquestrado em LangGraph, sem agendador.**
*Contexto:* o TCC I prevê um orquestrador que agenda coleta e dispara etapas; ADR-045 adotou
LangGraph só para o grafo analítico offline por documento. *Decisão:* um grafo LangGraph de
controle de ciclos, em pacote próprio (`extensions/d4_monitoring/`), orquestra coleta,
ingestão, admissão, análise (subgrafo S42-M inalterado) e persistência, e expressa a
repetição limitada por aresta condicional. O gatilho é um comando local supervisionado;
agendamento externo (cron/systemd/nuvem) e monitoramento contínuo ficam fora do escopo.
Deduplicação entre execuções pela persistência existente (ARIE/1 + livro de análises), não
por checkpointer. *Consequências:* nenhuma dependência nova; S42-M, C0/C1, A09-P2 e assinaturas
intocados; sem LLM, GCP ou notificações; a saída não aparece no portal sem uma projeção
própria (dependência registrada, não implementada).

## 7. Política de direitos

- Fontes da demonstração: na implementação, **somente replay** da fixture autoral
  `tests/fixtures/d4/amr-news.xml` (três itens em inglês redigidos para engenharia, marcados
  como não descrevendo eventos reais), com hash fixado na configuração. A autorização
  demonstrada cobre só essa fixture; processar documentos novos do ECDC RSS ou do PubMed
  exige decisão própria e não foi feito nesta entrega.
- Decisão de direitos do ciclo: registro explícito `D4_RIGHTS_APPROVED_BY_OWNER_2026-11-17`
  para as fontes listadas na configuração da execução (na demonstração, só a fonte da
  fixture); o portão `admit` continua verificando que cada item pertence a uma fonte
  coberta pela decisão.
- Item de fonte não coberta: `REJECTED_RIGHTS`, guardado só como referência, sem análise.
- O E23, a C0/C1 e o Q-v2 não são usados como entrada; a decisão de direitos da D4 **não**
  se estende a eles; nenhuma condição experimental nova.
- `LIVE_COLLECT` só é usado quando a configuração o declara explicitamente; não foi usado na
  demonstração (testado apenas com cliente injetado, sem rede).
- Registro por documento: cada item recebe uma decisão de admissão em `admission[]` com a
  referência de direitos da execução em `run.json` (`rights_decision`) e na `admission_file`
  da referência S37 usada pela linha analisada.

## 8. Plano de testes e critérios de aceitação

**Demonstração de dois ciclos (replay):**

| Ciclo | Esperado (quantidades decorrem do replay) |
| --- | --- |
| 1 | Todos os itens do replay observados; itens das fontes cobertas admitidos como `NEW`; cada admitido passa pelo subgrafo; resultados e recibo persistidos; reabertura válida |
| 2 | Mesmo replay; todos os itens reconhecidos (`UNCHANGED`); `DUPLICATE_ALREADY_ANALYZED`; **zero** processados; nada do ciclo 1 alterado; contagens observados/novos/duplicados distintas |

**Casos de teste (fixtures, sem rede):**

| Caso | Verificação |
| --- | --- |
| Documento autorizado | Admitido e processado; `trace` S42-M completo |
| Fonte não coberta | `REJECTED_RIGHTS`; sem linha processada |
| Duplicado | Ciclo 2 não processa; livro sem nova entrada |
| Nova versão | Payload alterado gera `VERSION_CREATED` e nova análise; análise anterior intacta |
| Falha de aquisição | Replay ausente ou XML inválido: `ACQUISITION_FAILED`; outras fontes seguem |
| Falha de etapa | Override de nó do subgrafo lança erro: `STAGE_FAILED`, aresta de falha, ciclo `COMPLETED_WITH_STAGE_FAILURES` |
| A05 irrelevante/abstenção | Estados distintos. O S42-M só desvia por falha técnica: documento irrelevante pode percorrer A06/A08 e recebe score S34 0 (critério corrigido; a versão inicial previa "sem A06/A08; score nulo") |
| Score S34 | Só com extração `limited-en-v1` e resumo; 0/1/2 conforme a política; nunca alerta |
| Interrupção e retomada | Exceção no meio do ciclo: `interrupted.json`, livro sem a análise parcial; nova execução processa só o pendente |
| Limites | `max_cycles` e `interval` fora do limite são recusados; loop sempre termina |
| Integridade | Adulteração de `results.json`, do livro ou da topologia é recusada na reabertura |
| Sem rede/LLM/GCP | `urlopen` e executores S49 bloqueados no modo replay |

**Prova de que a execução passou pelo LangGraph:** o registro guarda o `graph_trace` do grafo
D4 e o `trace` do subgrafo por documento; os testes conferem as sequências e a topologia
(`get_graph()` → nós e arestas) gravada em `run.json`, e uma substituição de nó via
`overrides` do S42-M precisa aparecer no resultado.

**Critérios de aceitação:** dois ciclos completos e reabríveis; ciclo 2 com zero
processados para o mesmo replay; nenhum registro anterior alterado; todos os casos acima
passando; ruff, mypy e suíte completa sem regressão; nenhum arquivo das assinaturas
A09-P2, C1 ou S42-M modificado.

## 9. Esforço, dependências e riscos

| Item | Avaliação |
| --- | --- |
| Esforço | Médio: pacote novo (grafo de ciclos, cliente de replay, livro, registro, CLI) e testes |
| Dependências | Nenhuma nova biblioteca; payloads de replay das fontes já usadas (ECDC RSS, PubMed) |
| Risco: acoplamento à admissão S37 | O grafo exige a `reference` S37; mitigado derivando os campos do documento ingerido |
| Risco: nó `retrieval` do S42-M | Usa o contexto autoral `context-v1.json`; mantido sem consumo pela baseline, como hoje |
| Risco: escopo | Contido por replay padrão, ciclos limitados, sem portal, sem LLM |
| Dependência registrada | Exibição dos ciclos no portal exige projeção própria (não incluída) |

## 10. Recomendação

Recomendação original: **GO para implementar a D4**, que fecha a lacuna de
AO-03/FR-012 com componentes existentes, sem dependências novas e sem tocar em resultados
experimentais.

## 11. Implementação e verificação (17/11/2026)

**Código:** `extensions/d4_monitoring/` — `cycle.py` (configuração, grafo de ciclos,
execução e reabertura), `replay.py` (cliente local com hash fixado e a interface
`fetch` do `RSSHttpClient`), `ledger.py` (livro SQLite com gatilhos que impedem
atualização e remoção) e `__main__.py` (comandos `run` e `reopen`). Nenhum módulo
reaproveitado foi alterado.

**Diferenças em relação à proposta:**

- Fontes: só RSS (A01/A03) nesta versão; o replay PubMed (A02) fica como extensão.
- `MemorySaver` não é usado; o estado do grafo é transitório e a durabilidade vem do
  ARIE/1 e do livro.
- O livro registra também análises com etapa falha (`STAGE_FAILED`); elas não são
  reprocessadas automaticamente, coerente com "sem retry automático".
- Documento já ingerido e ainda sem análise é admitido como `PENDING` (retomada após
  interrupção).
- No grafo S42-M, um documento classificado como irrelevante continua passando por
  A06 e A08 e recebe score S34 0 (`NO_SUPPORTED_RESISTANCE_MENTION`). É o comportamento
  existente do grafo, diferente do roteamento do adaptador S51.
- Modo `LIVE_COLLECT`: declarado no campo `mode` da configuração (não há opção `--live`);
  usa `RSSHttpClient` ou um cliente injetado; testado só com cliente injetado, sem rede.
- Recibo do ciclo: hashes de `started.json` e `results.json`; a identidade de `run.json` é
  conferida pela reabertura, e o livro pelas linhas do ciclo.
- Códigos de erro efetivos: `D4_CONFIG_*`, `D4_RUN_INTEGRITY`, `D4_CYCLE_INTEGRITY`,
  `D4_LEDGER_MISMATCH`, `D4_LEDGER_DUPLICATE_ANALYSIS`, `D4_LEDGER_APPEND_ONLY`,
  `D4_COUNTS_MISMATCH`, `D4_ALERT_FORBIDDEN`, `D4_DOCUMENT_MISSING`, `REPLAY_*` (aquisição)
  e `STAGE_FAILED` no livro; a lista da seção 5 era proposta.
- Ordem de persistência corrigida na auditoria de 18/11 (seção 12): resultados → recibo →
  livro.

**Testes:** [`tests/test_d4_monitoring.py`](../tests/test_d4_monitoring.py), 23 casos:
dois ciclos pelo LangGraph (rastros do grafo de ciclos e do subgrafo, topologia), estados
A05 distintos e alerta sempre falso, execuções independentes sem reprocesso, nova versão
sem sobrescrita, fonte sem direitos só como referência, falha de aquisição tipada com as
demais fontes seguindo, falha de etapa pela aresta de falha, interrupção sem análise
parcial e retomada, limites, ciclos sempre finitos, adulteração e reescrita do livro
recusadas, saída nunca reaproveitada, CLI `run`/`reopen`, modo `LIVE_COLLECT`, queda entre
recibo e livro (nada confirmado; a execução seguinte reanalisa), atomicidade do lote do livro
e item só de referência sem texto gravado.

**Demonstração (replay da fixture autoral `tests/fixtures/d4/amr-news.xml`).** A primeira
execução (`data/d4-demo-20261117/`, 17/11) usou o código anterior à correção da ordem de
persistência e fica preservada intacta; como o hash do software mudou, sua reabertura com o
código atual é recusada (`D4_RUN_INTEGRITY`), como previsto. A demonstração foi repetida com
o código final em diretório novo (`data/d4-demo-20261118/`, estado próprio), com os mesmos
números:

| Ciclo | Observados | Novos | Duplicados | Processados | A05 | Score S34 | Estado |
| --- | --- | --- | --- | --- | --- | --- | --- |
| cycle-001 | 3 | 3 | 0 | 3 | 2 relevantes, 1 irrelevante | 1, 1, 0 | `COMPLETED` |
| cycle-002 | 3 | 0 | 3 | 0 | — | — | `COMPLETED` |

Rastro do grafo de ciclos: `start_cycle → acquire → admit → analyze → persist → wait →
start_cycle → acquire → admit → analyze → persist → finalize`. Cada documento processado
percorreu `preparation → retrieval → classification → extraction → summarization →
prioritization → technical_validation`. Nas duas execuções a reabertura reproduziu o
relatório byte a byte; `run.json` registra `alert_authorized: false` e `notifications: 0`.

Comandos (na raiz, com `PYTHONPATH="$PWD/src:$PWD/extensions:$PWD/experimental:$PWD"`):

```sh
.venv/bin/python -m d4_monitoring run --config "$D4_CONFIG" --state data/d4-state --output data/d4-run-1
.venv/bin/python -m d4_monitoring reopen --state data/d4-state --output data/d4-run-1
```

**Limites:** fixture autoral (não descreve eventos reais); sem portal para os ciclos;
sem agendamento externo; evidência funcional, não científica.

## 12. Auditoria pré-commit (18/11/2026)

### 12.1 Direitos

Por decisão do responsável, os direitos das fontes já usadas são considerados aprovados para
construir e demonstrar a D4; a auditoria apenas confirma o que a entrega efetivamente usa. A
autorização demonstrada cobre a fixture autoral do replay, não o processamento geral de
documentos novos do ECDC ou do PubMed. A demonstração é
somente replay da fixture autoral (seção 7), nenhum conteúdo de terceiros foi coletado e o
modo `LIVE_COLLECT` não foi exercido fora dos testes. Itens de fonte não coberta pela
decisão ficam como referência (`external_id` e hash do conteúdo, sem texto; teste próprio).
A decisão não alcança E23, C0, C1 ou Q-v2.

### 12.2 Saída de priorização: S34, não A09 consultiva

A D4 executa o subgrafo S42-M inalterado, cujo nó `prioritization` usa o
`ConservativePrioritizer` S34 (política `conservative-review`/`amr-evidence-v1`, aceita só o
extrator `rule-extractor`/`limited-en-v1`). O score ordinal é:

| Score | Código | Significado |
| --- | --- | --- |
| 0 | `NO_SUPPORTED_RESISTANCE_MENTION` | nenhuma menção de resistência sustentada pelos spans extraídos |
| 1 | `RESISTANCE_MENTION_ONLY` | há menção de resistência, sem evento AMR afirmativo sustentado |
| 2 | `SUPPORTED_AFFIRMATIVE_AMR_EVENT` | evento AMR afirmativo sustentado pela extração |

Score 0 não significa "documento irrelevante" nem "ausência de AMR no mundo": é ausência de
menção sustentada pelo extrator lexical. No S42-M, um documento classificado como irrelevante
pelo A05 continua por A06/A08 e recebe 0 (na demonstração, o item sobre futebol). Toda
avaliação S34 carrega `alert_authorized=false`; o score não é risco calibrado nem
probabilidade.

A D4 **não** executa a camada consultiva A09-P1/P2/P3 (`a09-consultative-assessment-v1`,
política de encaminhamento `a09-consultative-routing/a09-p1-v1`), que é derivada,
consultiva e aplicada a registros C0/C1-v2 já selados. Aplicar essa camada às linhas D4
exigiria projeção própria, não implementada.

### 12.3 Persistência, idempotência e recuperação

| Aspecto | Comportamento verificado |
| --- | --- |
| Chave única | `(document_id, document_version, configuration_sha256)`, `PRIMARY KEY` no livro |
| Identidade da configuração | `configuration_sha256` = impressão de `{d4: d4-monitoring-v1, s42_m: s42_m.workflow.configuration()}`; mudar a configuração analítica cria nova chave, sem apagar a anterior |
| Atomicidade | cada lote do ciclo grava em uma transação `BEGIN IMMEDIATE`; chave repetida reverte o lote inteiro (`D4_LEDGER_DUPLICATE_ANALYSIS`; teste de atomicidade) |
| Sobrescrita | gatilhos SQLite recusam `UPDATE` e `DELETE` (`D4_LEDGER_APPEND_ONLY`); arquivos de ciclo e execução têm escrita exclusiva e envelope selado; diretório de saída nunca é reaproveitado |
| Ordem por ciclo | `started.json` → análise em memória → `results.json` → `receipt.json` → livro |
| Interrupção antes do recibo | nada no livro; a execução fica com `interrupted.json`; a seguinte reanalisa os documentos já ingeridos como `PENDING` |
| Interrupção entre recibo e livro | o ciclo fica selado sem confirmação no livro; nenhuma análise é dada como confirmada; a execução seguinte reanalisa (teste próprio) |
| Interrupção depois do livro | análises confirmadas pertencem a um ciclo selado; a execução seguinte as trata como duplicadas |
| Reabertura | exige `report.json`, mesmo software e configuração, recibos íntegros, linhas revalidadas (`validate_row`), livro coerente com o ciclo e o hash da linha, alertas falsos e contagens recalculadas |
| Adulteração | envelope alterado, linha do livro divergente ou software diferente → recusa |

**Semântica:** idempotência pela chave do livro com **ao menos uma vez** após falha. Uma queda
entre o recibo e o livro pode produzir uma segunda análise do mesmo documento em outra
execução; nunca duas confirmações para a mesma chave. Não há garantia de exatamente uma vez.
Uma execução interrompida não é reaberta como um todo (falta `report.json`); seus ciclos
selados continuam verificáveis pelos envelopes. Duas execuções simultâneas sobre o mesmo
diretório de estado não são suportadas: a chave impede confirmação dupla, mas a segunda
execução seria interrompida no registro.

**Correção feita:** antes da auditoria, o livro era gravado antes do recibo; uma queda entre
os dois deixaria análises confirmadas sem ciclo selado. A ordem foi invertida e coberta por
teste; por isso a demonstração foi repetida em diretório novo (seção 11).

## 13. D4-S — Agendamento do monitoramento

**Estado (18/11/2026): implementada em código e testada com relógio simulado; não ativada.**
Nenhuma unidade foi copiada para `~/.config/systemd/user/`, nenhum `systemctl --user enable`
foi executado e o `loginctl` não foi alterado. Não há disparo real pelo calendário comprovado;
por isso o FR-012 continua **parcialmente** atendido.

**Origem do requisito.** A periodicidade geral do monitoramento está prevista na arquitetura do
TCC I (S1, pp.7–8: orquestrador que agenda a coleta). A escolha específica de **segunda, quarta
e sexta pela manhã** foi informada pelo responsável em 18/11/2026; a página do TCC I com essa
frequência não está registrada no repositório.

**Frequência:** segunda, quarta e sexta, pela manhã (05:00–11:59 aceitos), fuso configurável.
Calendário aprovado pelo responsável em 18/11/2026: **08:00, `America/Sao_Paulo`**
(`OnCalendar=Mon,Wed,Fri *-*-* 08:00:00 America/Sao_Paulo`). O horário continua sendo campo do
perfil; o `08:00` de `profile.example.json` segue como exemplo, e a homologação usa perfil
dedicado ([roteiro](tcc2-d4s-homologation-runbook-v1.md)).

**Distinção:** a D4 é recorrência local supervisionada (dois ciclos numa execução disparada por
comando). A D4-S dispara **uma execução D4 independente por horário previsto**, com
`max_cycles = 1`. Coleta real automática não é autorizada nesta entrega; monitoramento
permanente em produção fica fora do escopo.

### 13.1 Arquitetura implementada

Pacote próprio [`extensions/d4_scheduling/`](../extensions/d4_scheduling/), separado de
`d4_monitoring` para não mudar a identidade de software do núcleo D4 (as execuções D4 já
registradas continuam reabríveis). Nada do pipeline é duplicado: a execução chama
`d4_monitoring.cycle.run`, que invoca o grafo de ciclos D4 e o subgrafo S42-M inalterados.

| Módulo | Função |
| --- | --- |
| `slots.py` | Calendário: slot mais recente (`<= agora`), próximo slot (`> agora`), slots entre dois instantes, expressão `OnCalendar`; `zoneinfo` |
| `profile.py` | Perfil `d4-schedule-profile-v1`: fuso, horário da manhã, diretórios de estado e de execuções (sob `data/`, sem sobreposição) e a configuração D4 |
| `journal.py` | Diário de agendamento SQLite de acréscimo (`schedule.sqlite3`; gatilhos recusam `UPDATE`/`DELETE`) |
| `runner.py` | Um disparo: trava, diário, diretório exclusivo, execução D4, desfecho, próximo slot |
| `units.py` e `systemd/*.in` | Geração dos modelos `aries-d4s.service`/`aries-d4s.timer` num diretório privado novo; comparação com `systemd-analyze calendar` |
| `__main__.py` | Comandos `run`, `status`, `next`, `check-calendar`, `render-units` (nenhum instala ou ativa) |

**Sequência de um disparo:**

1. Valida o perfil (seção 13.4); recusa antes de criar estado.
2. Cria o diretório de estado (0700) e abre o diário.
3. Calcula o slot mais recente e o próximo no fuso do perfil.
4. Tenta a trava exclusiva não bloqueante; se ocupada, registra `SKIPPED_STATE_LOCKED` e sai.
5. Com a trava: registra `ABANDONED` para `STARTED` sem desfecho; registra `MISSED` para slots
   entre o último slot do diário e o mais recente; se o relógio recuou, `SKIPPED_CLOCK_REGRESSION`;
   se o slot mais recente já tem `COMPLETED`, `SKIPPED_SLOT_DONE`.
6. Cria `runs/<slot>--<execution_id>/` (escrita única, nunca reaproveitado) e registra `STARTED`
   (`ON_TIME` até 30 min de atraso, senão `RECOVERY`).
7. Executa `d4_monitoring.cycle.run` com `max_cycles = 1`, reutilizando `documents.sqlite3` e
   `analyses.sqlite3` do mesmo diretório de estado.
8. Registra `COMPLETED` (com contagens e estado do ciclo), `FAILED` (código estável, nunca
   mensagem livre; aquisição falha conta como `FAILED`) ou `INTERRUPTED` (SIGTERM ou Ctrl-C),
   sempre com o próximo slot.
9. Libera a trava no `finally`; o banco ARIE/1 é fechado pela própria D4.

Saída impressa: slot, evento, tipo, origem, contagens e identidades; nunca texto documental.
Códigos de saída de `run`: 0 concluído ou ignorado, 1 falha, 130 interrompido.

### 13.2 Recuperação e `Persistent=true`

**Política (aplicação):** recupera no máximo o slot perdido **mais recente**; os anteriores são
registrados uma única vez como `MISSED` e nunca executados depois; slot com `COMPLETED` não é
repetido; slot com `FAILED`, `INTERRUPTED` ou `ABANDONED` continua aberto e pode ser executado por
um disparo posterior enquanto for o mais recente (ao menos uma vez, como na D4). A primeira
invocação de um estado novo executa o slot mais recente e não registra perdas anteriores.

**Interação com o systemd:** `Persistent=true` guarda só a data do último disparo do timer. Ao
ativar o timer (boot ou início do gerenciador de usuário), se ao menos um disparo foi perdido,
o systemd inicia o serviço **uma vez**, sem informar quais nem quantos horários se perderam.
Um timer recém-habilitado, sem registro anterior, não recupera nada. Com unidade de usuário sem
*linger*, "computador desligado" inclui "usuário sem sessão": a recuperação ocorre no próximo
login. Por isso o systemd só pede uma verificação; quem decide o slot é o diário da aplicação.

| Situação | Resultado |
| --- | --- |
| Desligado de segunda 08:00 até segunda seguinte 10:00 | Um disparo de recuperação executa a segunda atual (`RECOVERY`); quarta e sexta `MISSED` (teste) |
| Boot na segunda 07:00, sexta perdida | Recuperação executa a sexta; às 08:00 o calendário executa a segunda (`ON_TIME`) (teste) |
| Recuperação e calendário no mesmo slot | O segundo encontra `COMPLETED` e registra `SKIPPED_SLOT_DONE` (teste) |
| Processo morto (SIGKILL, queda de energia) | O núcleo libera a trava; o próximo disparo registra `ABANDONED` e reexecuta o slot se ainda for o mais recente (teste) |

### 13.3 Exclusão mútua

- Trava `fcntl.flock` exclusiva e não bloqueante em `<estado>/d4s.lock` (0600, `O_NOFOLLOW`),
  liberada pelo núcleo se o processo morrer; não há trava órfã.
- Disparo concorrente: `SKIPPED_STATE_LOCKED`, sem `STARTED`, sem diretório de execução (teste).
- O systemd não inicia uma segunda instância de um serviço `oneshot` ainda ativo.
- Limite: `python -m d4_monitoring run` manual **não** usa essa trava; não apontar execuções
  manuais da D4 para o diretório de estado agendado.

### 13.4 Configuração de replay e direitos

O perfil agendado aceita só:

- configuração D4 em `REPLAY` (`LIVE_COLLECT` → `D4S_LIVE_COLLECT_FORBIDDEN`, antes de criar
  estado);
- uma fonte, `replay = tests/fixtures/d4/amr-news.xml` com SHA-256
  `b93ef679…6be5e`, conferido também no arquivo (`D4S_AUTHORED_FIXTURE_CHANGED`);
- fonte presente em `rights.approved_sources` (`D4S_RIGHTS_NOT_APPROVED`);
- `max_cycles = 1` e `interval_seconds = 0` (`D4S_ONE_CYCLE_PER_TRIGGER`).

O portão de direitos, os limites e a reabertura da D4 seguem ativos. Sem LLM, GCP, notificações
ou E23; `alert_authorized = false` no resumo e nos registros D4. Um teste em processo limpo
bloqueia sockets e criação de processos e confirma zero tentativas e nenhum módulo de controle
GCP (`s41_p`, `s42_p`, `s43_p`, `s51_b_c1`), `s49`, LLM ou e-mail carregado. `httpx` e o auxiliar
`strict_json` de `s37_gcp.transport` aparecem por importação transitiva (`s39_p.storage`), sem
conexão. O serviço gerado acrescenta `RestrictAddressFamilies=AF_UNIX`.

### 13.5 Origem do disparo

`--origin systemd` exige `INVOCATION_ID` e registra `SYSTEMD_UNIT`; sem a opção, `MANUAL`;
testes usam `SIMULATED`. Em todos os casos `calendar_trigger = UNVERIFIED`: `INVOCATION_ID`
existe em qualquer invocação de unidade (calendário, recuperação ou `systemctl --user start`) e
não prova disparo pelo calendário. Nenhum caminho do código marca esse campo como verificado
(teste). A prova exige correlação externa, na seção 13.7.

### 13.6 Calendário validado

`systemd-analyze calendar` (systemd 255) normalizou `Mon,Wed,Fri *-*-* 08:00:00 America/Sao_Paulo`
e os próximos seis disparos coincidiram com o cálculo da aplicação
(`check-calendar`: `agree: true`). O teste compara 12 disparos para 06:30, 08:00 e 11:15 a partir
de 29/12/2026 (virada de ano), e outros testes cobrem fronteira de data UTC × local e o horário
de verão histórico de 2018. `systemd-analyze --user verify` aceitou as unidades geradas em
`data/d4s-units-20261118/` sem instalá-las.

### 13.7 Manual (não executado nesta entrega)

Na raiz do repositório, com `PYTHONPATH="$PWD/src:$PWD/extensions:$PWD/experimental:$PWD"`.
Os arquivos `systemd/*.in` são modelos com marcadores; as unidades só existem depois de geradas.
A instalação exige um **perfil dedicado** (cópia de `profile.example.json` fora do pacote, com o
horário escolhido e diretórios próprios sob `data/`): `render-units` recusa o próprio
`profile.example.json` (`D4S_UNIT_EXAMPLE_PROFILE`). As unidades geradas em
`data/d4s-units-20261118/` apontam para o exemplo, antecedem essa regra e **não** devem ser
instaladas. O estado agendado não pode ser compartilhado com uma D4 manual concorrente:
`python -m d4_monitoring run` não usa a trava da D4-S.

**Preparar e conferir (sem efeito no sistema):**

```sh
.venv/bin/python -m d4_scheduling check-calendar --profile "$D4S_PROFILE"
.venv/bin/python -m d4_scheduling render-units --profile "$D4S_PROFILE" --output data/d4s-units-NOVO
systemd-analyze --user verify data/d4s-units-NOVO/aries-d4s.service data/d4s-units-NOVO/aries-d4s.timer
```

**Instalar e ativar (exige autorização própria):**

```sh
mkdir -p ~/.config/systemd/user
cp data/d4s-units-NOVO/aries-d4s.service data/d4s-units-NOVO/aries-d4s.timer ~/.config/systemd/user/
systemctl --user daemon-reload
systemctl --user enable --now aries-d4s.timer
```

*Linger* (execução sem sessão aberta) é decisão separada: `loginctl enable-linger "$USER"`.

**Verificar:**

```sh
systemctl --user list-timers aries-d4s.timer
systemctl --user show aries-d4s.timer -p LastTriggerUSec -p NextElapseUSecRealtime
journalctl --user -u aries-d4s.service --since today
.venv/bin/python -m d4_scheduling status --profile "$D4S_PROFILE"
```

Evidência de disparo pelo calendário: evento `STARTED` com `origin = SYSTEMD_UNIT` cujo
`invocation_id` coincide com o do journald, horário próximo ao `LastTriggerUSec` do timer e ao
slot previsto, sem `systemctl --user start` manual no período.

**Desativar e remover:**

```sh
systemctl --user disable --now aries-d4s.timer
systemctl --user stop aries-d4s.service
rm ~/.config/systemd/user/aries-d4s.service ~/.config/systemd/user/aries-d4s.timer
systemctl --user daemon-reload
systemctl --user reset-failed aries-d4s.service aries-d4s.timer
rm -f ~/.local/share/systemd/timers/stamp-aries-d4s.timer
```

Se o *linger* tiver sido ativado só para isso: `loginctl disable-linger "$USER"`. O estado e as
execuções em `data/` permanecem como registro.

### 13.8 Critérios de aceitação para o teste real

Roteiro operacional, preflight, análise do primeiro acionamento e critérios detalhados:
[homologação supervisionada](tcc2-d4s-homologation-runbook-v1.md) (preparada, não executada). O primeiro
teste real usa unidades temporárias próprias com `Persistent=false`, `RandomizedDelaySec=0` e
`AccuracySec=1s`; ele comprova o disparo pelo calendário, **não** a recuperação de
`Persistent=true`, que segue coberta só pelos testes simulados. O modelo definitivo não muda.

1. Perfil próprio com horário escolhido; `check-calendar` com `agree: true`.
2. Instalação autorizada; `list-timers` mostra o próximo disparo no slot previsto.
3. Ao menos um disparo pelo calendário com a evidência da seção 13.7.
4. Segundo disparo sobre o mesmo estado: zero processados, só duplicados.
5. Nenhuma rede, LLM, GCP ou notificação; `alert_authorized = false`.
6. Desativação e remoção executadas e conferidas (`list-timers` vazio para `aries-d4s`).

Só depois disso o agendamento seg/qua/sex conta como comprovado; o monitoramento contínuo em
produção continua fora do escopo.

### 13.9 Testes

[`tests/test_d4_scheduling.py`](../tests/test_d4_scheduling.py), 39 casos: dias e horários,
semana normal, virada de ano, fuso e fronteira de data, horário de verão histórico, horários
fora da manhã, igualdade com `systemd-analyze`, recusas de perfil (incluindo `LIVE_COLLECT`,
outra fixture, hash e direitos), execução e reexecução sobre o mesmo banco, slot concluído,
computador desligado por vários slots, recuperação antes do horário, concorrência, falha D4,
código estável, interrupção e retomada, processo morto, relógio recuado, diretório exclusivo,
diário de acréscimo sem texto, `INVOCATION_ID`, SIGTERM, unidades só geradas, recusa do perfil de exemplo e processo limpo
sem rede/GCP/LLM. Execução manual local (`origin = MANUAL`, `data/d4s-local-20261118/`): slot
18/11 `COMPLETED` (3 processados, `RECOVERY`), segunda chamada `SKIPPED_SLOT_DONE`.
