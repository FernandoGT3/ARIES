# S42-M — grafo funcional offline

Extensão prospectiva [S47](s47-offline-integration-v1.md): o mesmo construtor admite
hook `after_extraction` opcional para A07, sem mudar ordem/defaults históricos.
Admissão governada S47 é independente da allowlist autoral do runner S42.

**PUBLISHED / CI VERIFIED** no escopo sintético offline; LIVE NOT AUTHORIZED.
Publicação `7ee328574faaaad6811d6476fea2d7497b9603f4`, Quality 39349243927 success.

## Escopo e auditoria

Decisão explícita da tarefa, [ADR-045](15-decisions.md#adr-045--orquestração-funcional-langgraph-e-recuperação-local).
Baseline `main`, `10db297f95d88179f1ef29c175ba6584747fc630`, working tree inicialmente
limpo. TCC I/S1, figura da apresentação p.8: onze agentes conceituais, não onze
processos nem onze modelos. A implementação abaixo especializa esse conceito.

| Componente | Existente / contrato reutilizado | Integração e lacuna |
| --- | --- | --- |
| Coleta/admissão | S37-P, RawDocument, RightsRecord, plano e reabertura | Só seis fixtures autorais exatas; nenhuma coleta externa |
| Preparação A04 | S11 Preprocessor, PreparedDocument/Reference | Nó próprio; preserva identidade, versão, NFC e hashes |
| Classificação A05 | S12 RuleBaselineClassifier/ClassificationResult | Nó próprio; abstenção válida não é falha |
| Extração A06 | S32 RuleExtractor/ExtractionResult | Nó próprio; eventos candidatos e negação preservados |
| Sumarização A08 | S33 ExtractiveBaseline/SummaryResult | Nó próprio; trechos literais, sem geração |
| Priorização A09 | S34 ConservativePrioritizer/PriorityAssessment | Nó próprio; ordinal 0/1/2, alert_authorized=false |
| Recuperação contextual | FAISS não existia no fluxo | Novo índice local autoral, sem consumidor de contexto na baseline |
| Persistência/evidências | S35 FunctionalAnalysisResult, S37 validate_row/aggregate/logical_value | Envelope S42-M próprio; reabertura sem análise |

A01–A03 não são reexecutados: a fronteira recebe admissões já autorizadas.
Validação técnica **não implementa A07** (normalização/enriquecimento científico),
A10 (validação humana) ou A11 (notificação). Sem frontend ou novo banco.

## Grafo e estado

`extensions/s42_m/graph.py` constrói e compila `StateGraph(GraphState)` real.

```mermaid
flowchart LR
  P[Preparação A04] --> R[Recuperação FAISS]
  R --> C[Classificação A05]
  C --> E[Extração A06]
  E --> S[Sumarização A08]
  S --> Q[Priorização A09]
  Q --> V[Validação técnica]
  P -. falha .-> V
  C -. falha .-> V
  E -. falha .-> V
  S -. falha .-> V
```

As arestas condicionais consultam o estado de falha. Cada nó chama diretamente
um componente e valida sua saída antes de passá-la adiante; não chama o executor
monolítico S37. `GraphState` transporta RawDocument, referência de admissão,
execution_id, hash da configuração, snapshot preparado, análise com cinco etapas,
recuperação independente, trace ordenado, durações e classes de erros sanitizadas.
Campos de domínio contêm métodos, evidências, offsets e hashes dos contratos originais.

| Situação | Política |
| --- | --- |
| Documento inválido, alterado, não autorizado ou direitos incompatíveis | Rejeitar antes do grafo/reabertura, sem resultado falso |
| Preparação falha | FAILED; demais etapas SKIPPED, snapshot ausente |
| Classificação abstida ou irrelevante | SUCCEEDED; sequência histórica prossegue, sem novo filtro científico |
| Ausência de entidades, texto ou resumo | Preservar estado legítimo retornado pelo componente |
| Extração/sumarização/priorização falha | FAILED; dependentes SKIPPED; prioridade ausente não vira zero |
| Recuperação falha | FAILED, contexto null; baseline independente continua, sem fallback |
| Exceção inesperada em nó | Classe de erro registrada, etapa FAILED; dependentes não executam |
| Contrato final inconsistente | Rejeitar consolidação/reabertura |
| Interrupção KeyboardInterrupt/SystemExit | Registro interrupted; sem resultado completo; nova execução exige diretório novo |

Não há retry, checkpoint de retomada automática, fallback nem execução paralela de
documentos. Recuperação operacional significa preservar tentativa interrompida e
criar execução independente; não retomar silenciosamente um arquivo parcial.

Esta política é o default S42. S44 introduziu prospectivamente rotas explícitas
que param após irrelevância ou abstenção; [S47](s47-offline-integration-v1.md)
reutiliza S44 sem modificar o comportamento histórico descrito nesta seção.

## Recuperação local e limites

`context-v1.json` contém quatro fragmentos **autorais de engenharia**, com id,
fonte URN, versão global e autorização interna. Não contém corpus científico,
documentos reais nem textos destinados a serem tratados como fatos validados.
Vetorização: tokens Unicode `\w+`, casefold, frequência por vocabulário ordenado
do contexto, float32, normalização L2. FAISS `IndexFlatIP` executa busca exata,
com top-3 de scores positivos; empates em score arredondado a seis casas usam id.
Consulta = título normalizado + separador + texto preparado; vazio/fora do
vocabulário produz lista vazia, não erro nem contexto inventado.

O estado registra método `lexical-tf-l2-faiss-flat-ip-v1`, hash da base e consulta,
prepared_id/output_sha256, versão, direitos, fragmentos literais, score e top_k.
O verificador confere independentemente os produtos escalares e referências,
sem executar FAISS ou componentes de análise. Escores são similaridade lexical,
não confiança científica nem recuperação semântica profunda. Arredondamento
float32 limita a alegação de reprodutibilidade a ambiente compatível e registrado.

`consumed_by_classifier=false`: nenhum nó de domínio recebe contexto recuperado.
S42-M entrega recuperação real e sua rastreabilidade; **não entrega geração
aumentada por recuperação** nem melhoria de qualidade atribuível a RAG.
Embeddings/modelos externos e consumidor LLM ficam para incremento autorizado.

## Dependências e interfaces

Python 3.12; `requirements-s42-m.txt` fixa LangGraph, faiss-cpu, numpy e transitivas.
`requirements-dev.txt` inclui esse manifesto para testar o grafo na suíte existente.
`requirements.txt` e `src/aries/` continuam stdlib. LangChain completo não foi
adicionado; langchain-core e LangSmith chegam como dependências de LangGraph.
Tracing é explicitamente desabilitado por `tracing_context(enabled=False)`,
inclusive quando o ambiente pede tracing. Não há endpoint, credenciais,
download de modelo, gcloud, HttpTransport ou import de S41/S42-P no grafo.

APIs conferidas na [documentação StateGraph](https://docs.langchain.com/oss/python/langgraph/graph-api)
e no [guia FAISS](https://github.com/facebookresearch/faiss/wiki/Getting-started),
além de execução local real. Não se alega produção ou compatibilidade universal.

Os limites de substituição são as chamadas tipadas existentes Classifier/S12,
SummaryResult/S33 e nós explícitos. O executor público atual fixa a baseline;
`FunctionalAnalysisResult.validate` valida sua identidade histórica. Trocar por
LLM exigirá envelope/validador prospectivo e autorização própria, sem relaxar
o contrato S35. Nenhum seletor LIVE ou sumarizador LLM é anunciado como pronto.

## Armazenamento e consulta

Somente novos diretórios sob `data/`, ignorados pelo Git, sem symlinks ou `..`.
Diretórios 0700 e JSON 0600. `started.json` registra UUID, plano, manifest hash,
software/configuração/dependências, classe do adapter de recuperação e início real.
`results.json` contém envelope
com hash, itens, fila, relatório e término. `interrupted.json` invalida consulta.
Reabertura exige software exato, plano/admissões/direitos atuais, identidade,
contratos, trace, estados RAG, consolidação e hashes íntegros. Hash não é assinatura
nem prova de autoria contra adulteração coordenada de todos os arquivos.

Hash lógico reutiliza alpha-renaming S37 dos IDs dependentes do timestamp S11,
mantendo resultados/evidências e contexto. UUID, pasta e tempos não alteram o
conteúdo lógico. Hash físico permanece próprio de cada execução. Resultados desta
extensão não são bundles S35/S37 e não devem ser abertos pelas UIs históricas.

## Reprodução offline

Instalação de dependências é etapa de provisionamento; execução não utiliza rede.

```bash
.venv/bin/python -m pip install -r requirements-dev.txt
PYTHONPATH=src:extensions .venv/bin/python -m s42_m demo data/s42-m-demo-NOVO
PYTHONPATH=src:extensions .venv/bin/python -m s42_m inspect data/s42-m-demo-NOVO/normal
PYTHONPATH=src:extensions .venv/bin/python -m s42_m run --plan data/s42-m-demo-NOVO/plan --output data/s42-m-replay-NOVO
PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 .venv/bin/pytest -q tests/test_s42_m.py
MYPYPATH=src:extensions .venv/bin/mypy extensions/s42_m
```

`demo` cria novas admissões dos seis snapshots S37 autorais exatos, novo plano e
execuções normal/replay/controle de indisponibilidade do contexto. Não reabre ou
reprocessa bundles históricos. O controle negativo é explicitamente injetado;
não demonstra uma indisponibilidade natural de FAISS. As demais etapas executam
realmente, sem labels forçados. Consultar [evidências](development.md#grafo-funcional-offline--s42-m).

## Continuidade e fronteiras

S43-M: ampliar contratos funcionais offline de substituição/consumo contextual,
com testes e decisão explícita; não é aprovação de LIVE. S43-P: ensaio operacional
GCP e gates próprios, independente. Convergência posterior: executor autorizado →
adaptador → nó → resultados validados. Portal de feedback e avaliação científica
são incrementos próprios; não há revisão humana fictícia.

S19 UNRESOLVED; S15/S17/S24/S25 preservados; S24 PENDING/Ready=NO; guia NOT FROZEN;
S28 NO_ELIGIBLE_WINNER; S29 modelo decidido; S30 READY_FOR_MACHINE_PASSES=NO;
A07 pendente; OQ-009 aberta; SCI-Q01–Q09 pendentes; P4 parcial; P5 científico
NOT STARTED. Demonstração não mede accuracy/F1 nem autoriza alertas.

## Complemento S43-M — integração contextual offline

S43-M evolui apenas o construtor com overrides opcionais; modo padrão S42 e
contratos de domínio continuam intactos. Recibos S42 existentes exigem sua
versão publicada para verificar o fingerprint, sem reescrever registros.
Consumo contextual é do envelope S43, não da baseline S42.
[Contrato e limites](contextual-multiagent-offline-v1.md).
