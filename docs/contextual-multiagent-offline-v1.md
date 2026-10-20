# S43-M — agentes contextuais offline

**IMPLEMENTED / VERIFIED LOCALLY** no alcance SIMULATED offline.
Contrato `s43-contextual-agents-v1`. Escopo: seis fixtures autorais S37/S42,
execução determinística e transporte **SIMULATED**, sem inferência generativa.
O contexto entra efetivamente nas mensagens dos três consumidores; sua presença
não demonstra qualidade científica. [ADR-046](15-decisions.md#adr-046--agentes-contextuais-em-envelope-experimental).

## Auditoria e reutilização

Baseline publicada S42-M: `7ee328574faaaad6811d6476fea2d7497b9603f4`, main.
Quality 39349243927 success verificado na tarefa de publicação anterior; nenhum
workflow disparado neste incremento. Não há novo framework, dependência ou banco.

| Porta | Reutilização | Limite preservado |
| --- | --- | --- |
| S37 admissão/plano | Reabre RawDocument e RightsRecord; exige as seis fixtures exatas | Não admite corpus real, oito funcionais ou 60 científicos |
| S11 | Prepara uma vez; persiste snapshot integral comum aos cenários | Snapshot não muda entre métodos |
| S42 StateGraph | Injeção opcional de nós na mesma topologia | Comportamento padrão continua baseline |
| FAISS S42 | Frequência lexical normalizada, IndexFlatIP, top-3 | Não são embeddings semânticos |
| S37-GCP.1 | Reutiliza parse_final e locate v2 | Não amplia allowlist nem usa transporte GCP |
| S12/S32/S33 | Valida ClassificationResult, ExtractionResult e SummaryResult | Identidades experimentais próprias |
| S34 | Executado na baseline | Extrator experimental não satisfaz identidade exigida; prioridade BLOCKED |
| LangChain | SystemMessage/HumanMessage e RunnableLambda existentes | Sem agente autônomo, tools ou tracing externo |

Pesos locais históricos existem (SmolLM2/Qwen e gpt-oss-20b), mas S28 não teve
vencedor elegível e S30 não aprovou geração local. Memória disponível observada
na auditoria era aproximadamente 6,5 GiB; isto não é novo preflight de modelo.
Nenhum embedding semântico local compatível foi identificado no inventário
consultado; nenhum download ou execução foi realizado. LOCAL_MODEL não tem executor.

## Fluxo e seletores

Admissão → snapshot S11 persistido → nó de preparação/reabertura → FAISS/contexto
→ A05 → A06 → A08 → adaptador A09 → validação técnica → JSON privado.
As mesmas arestas condicionais S42 interrompem dependentes. Não há segundo grafo.

| Modo | Execução efetiva |
| --- | --- |
| RULE_BASELINE | Componentes históricos reais, recuperação separada sem consumo contextual |
| SIMULATED | Mensagens reais, resposta sintética controlada, parsers e contratos reais |
| HISTORICAL_REPLAY | BLOCKED: não existe registro de resposta de modelo S43 compatível |
| LOCAL_MODEL | BLOCKED: executor/modelo operacional autorizado ausente |
| BLOCKED | Sem tentativa, motivo explícito |
| NOT_EXECUTED | Sem tentativa; não é resultado negativo |

Reabrir um bundle S43 é verificação offline, não inferência HISTORICAL_REPLAY.
Repetir SIMULATED cria execução nova e privada, preservando a anterior.

## Contexto e mensagens

`ContextOptions`: habilitado explicitamente, até três fragmentos, limite padrão
de 1200 caracteres Unicode (configurável entre zero e 4000). Não há tokenizer nem
estimativa de tokens fabricada. Fragmentos são integrais; os que excedem orçamento
são omitidos, nunca truncados. Vazio é válido; indisponibilidade é falha explícita.

O construtor verifica versão, direitos autorais internos, fontes/URN, consulta,
ranking e conteúdo literal contra a base S42 versionada. Registra hits recuperados,
fragmentos enviados, score, fonte, direitos, versão, SHA-256 por fragmento/contexto
e método lexical. O campo legado `consumed_by_classifier=false` pertence à prova
do retriever S42; consumo S43 é registrado separadamente em mensagens e
`context_references` de cada tentativa. Não reinterpreta o campo histórico.

SystemMessage contém instruções versionadas. HumanMessage transporta JSON com
documento não confiável, contexto não confiável e resultados anteriores. Nenhum
conteúdo documental vira instrução privilegiada. O executor sintético lê essa
mensagem e devolve referências efetivamente recebidas. Sem contexto, devolve lista
vazia. Isso prova transporte/consumo de referências, não uso semântico por um LLM.
Nem isolamento de papéis nem testes de injeção provam robustez geral de modelos.

## Agentes e evidências

Resposta externa: `{"result": <objeto específico>, "context_references": [...]}`.
Somente referências enviadas e únicas são aceitas. Não se registra raciocínio oculto.

- A05 mantém instruções/semântica v2, chama parser original, atribui identidade
  `s43-contextual-classifier`. Relevant/irrelevant/abstained são resultados;
  resposta inválida é estado distinto. Não altera guia de relevância.
- A06 seleciona menções por categoria e eventos candidatos com field/quote,
  índices de menções, localização/data opcionais, negação e incerteza.
  Contrato verifica identidade e relações. Regra limitada rejeita omissão de
  qualificadores explícitos not/no/never e possible/possibly/suspected/may/might;
  não é detector geral de contradições ou relações clínicas.
- A08 seleciona até três trechos literais/1200 caracteres, preserva citações e
  referências a menções/eventos cobertos. É sumarização extrativa experimental,
  sem prosa gerada nem alegação de ausência de alucinação semântica.
- A09 retorna BLOCKED/EXTRACTION_METHOD_NOT_SUPPORTED_BY_S34, sem score fabricado,
  na trilha experimental. A política S34 exige rule-extractor/limited-en-v1;
  não se falsifica essa identidade. `alert_authorized=false` sempre.

O localizador v2 exige ocorrência única no campo indicado. Citações ausentes,
ambíguas, campos inválidos ou offsets fornecidos pelo executor são rejeitados.
Offsets são Unicode semiabertos calculados deterministicamente. Contexto não pode
ser usado como evidência do documento. Schema e literalidade não validam ciência.

## Persistência, verificação e falhas

`inputs.json` ancora plano, hash e snapshots exatos. `started.json` registra UUID,
timestamp, configuração e fingerprints do software/core/contexto/dependências.
`results.json` registra resultados, prompts/respostas, durações por nó, trace,
erros sanitizados, contexto, hash físico e lógico. Modelo/runtime/tokens observados
são null no modo simulado. Recibos e conteúdo ficam sob data/ ignorado, diretórios
0700 e arquivos 0600 exclusivos, nunca sobrescritos pelo runner.

O envelope contém a projeção histórica de preparação em `row.analysis` e etapas
prospectivas em `row.experimental`: não é FunctionalAnalysisResult nem bundle S35
experimental. Resultados individuais usam os contratos existentes legitimamente.
O hash lógico exclui durações e timestamps de tentativa/classificação; conserva
snapshots, configuração, respostas, contexto, ordem, evidências e estados. O hash
físico inclui os tempos. Metadados temporais não entram nas mensagens de upstream.

Reabertura revalida admissão/direitos, software, snapshots, referências, trace,
durações, hashes e reparsa respostas com contratos originais. Não chama executor,
grafo, preparação ou FAISS. Hashes detectam inconsistências; não são assinatura ou
autenticação contra alguém capaz de reescrever todos os arquivos e suas âncoras.

| Condição | Tratamento |
| --- | --- |
| Direitos/input/software divergentes | Rejeição, sem execução/consulta silenciosa |
| Recuperação inválida/indisponível | FAILED, três agentes SKIPPED |
| JSON/span/schema inválido | INVALID_RESPONSE, dependentes SKIPPED |
| Timeout sintético/transporte falha | OPERATIONAL_ERROR, nunca abstained/irrelevant |
| Abstenção legítima/extração vazia | SUCCEEDED com conteúdo explícito; fluxo continua |
| KeyboardInterrupt/SystemExit | interrupted.json; sem conclusão, reabertura recusada |
| Modelo/replay não implementado | BLOCKED, sem fallback |

Zero retries/fallback. Cancelamento entre chamadas/síncrono funciona para o executor
sintético; não há garantia de preempção de um executor externo arbitrário injetado.
Integração real futura deve usar worker/deadline S41 e autorização própria.

## Operação reproduzível

Ambiente Python 3.12 com requirements-dev.txt (inclui requirements-s42-m.txt).
Escolher diretório novo; comandos abaixo não acessam modelo nem cloud:

```bash
PYTHONPATH=src:extensions:experimental .venv/bin/python -m s43_m demo data/s43-m-review
PYTHONPATH=src:extensions:experimental .venv/bin/python -m s43_m inspect data/s43-m-review/context
.venv/bin/pytest -q tests/test_s43_m.py tests/test_s42_m.py
MYPYPATH=src:extensions:experimental .venv/bin/mypy extensions/s43_m extensions/s42_m --follow-imports=silent --ignore-missing-imports
```

Demo prepara seis entradas uma vez; A executa baseline, B simulação com contexto,
C simulação sem contexto, D resposta inválida; repeat repete B. Os resultados
esperados são estados/contratos, nunca métricas científicas. Consulta é somente
leitura. Mudança posterior no software exige versão histórica correspondente para
reabrir recibos antigos; não atualizar seus fingerprints para fazê-los passar.

## Continuidade e fronteiras

Próximo incremento: adaptador de prioridade compatível, executor real autorizado,
convergência com S43-P e avaliação de contexto sobre fontes admitidas. Nada disso
é entregue implicitamente pela simulação. Embeddings semânticos, A07, portal de
feedback e avaliação humana/científica permanecem pendentes.
S15/S17/S24/S25, SCI-Q01–Q09, S19 UNRESOLVED, S24 PENDING/Ready=NO, guia NOT FROZEN,
S28 NO_ELIGIBLE_WINNER, S29 modelo decidido, S30 READY_FOR_MACHINE_PASSES=NO,
OQ-009 aberta, P4 parcial e P5 científico NOT STARTED permanecem preservados.
No fechamento de implementação não houve commit/push/tag/merge/CI remoto; a
publicação pertence à auditoria posterior e não altera estes resultados locais.
