> **Registro histórico.** Este arquivo é o antigo `README.md` da raiz, mantido como diário
> das etapas de desenvolvimento. O conteúdo foi preservado como estava; mudaram apenas a
> localização e os links relativos. Os estados descritos aqui valem para a data de cada
> registro. A apresentação atual do projeto está no [README](../../README.md).

# ARIES — Monitoramento de AMR com agentes e LLMs

## P0-A — capacidade prospectiva local

[Admissão prospectiva](../prospective-batch-v1.md) implementada separadamente da
v1: preparação autorizada antes do snapshot congelado, índice e execução SIMULATED
com decisões próprias, persistência privada e reabertura sem agentes. Verificada
com fixtures autorais; nenhum lote real executado e nenhuma autorização P0-B
emitida. S49 e a v1 publicada preservados; S50/S51 continuam independentes.

## Integração funcional por lote — publicada / CI verificado

[Contrato e modelo](../functional-batch-offline-v1.md): manifesto governado de
seis posições, ingestão/preparação existentes, grafo S48/S49 SIMULATED, isolamento
de conjuntos e projeção privada para futura consulta S50-A. Testes usam somente
fixtures autorais; documentos reais e LIVE permanecem bloqueados. Na fase de
implementação não houve publicação, Recovery A ou promoção científica. A composição foi
publicada posteriormente em `a5340ce6b4caaafae038c3d087bfa9754e2a3824`, com
Quality `40924933410` success. O runner continua exclusivamente offline/SIMULATED:
nenhum documento real ou inferência LIVE foi executado por ele. S49 v18, S50 e
S51 permanecem preservados, e nenhum S52 foi atribuído.

## S49 v18 — convergência LIVE técnica verificada

[Fechamento técnico](../s49-v18-technical-closure.md): A05/A06/A08 concluídos no
mesmo grafo, três chamadas LIVE, 9.251 tokens e VM TERMINATED confirmada. Evidência
restrita a uma entrada autoral; não demonstra desempenho científico ou benefício
do RAG. [Proposta de avaliação](../scientific-evaluation-post-v18-proposal.md)
aguarda revisão humana, direitos e autorizações próprias. Recovery A está preparado,
não executado; A09 não foi promovido. Os registros abaixo preservam marcos históricos.

A baseline A09 calcula prioridade consultiva apenas para a identidade S34 elegível
e mantém `alert_authorized=false`. Resultados generativos experimentais seguem para
revisão humana, sem score automático ou calibração científica. Próximas entregas:
S50-A/S50-B (portal e feedback) e S51-A/S51-B (preparação e execução exploratória),
cada uma com gates e autorização próprios.

A [revisão metodológica](../s49-post-v18-functional-completeness-audit.md) separa
o Protocolo A exploratório, executável dentro do TCC, do Protocolo B confirmatório
e condicional. A lacuna funcional prioritária é integrar os componentes existentes
sobre um pequeno lote real autorizado e consultá-lo no portal.

## S49 — resultado parcial v16 e correção prospectiva

[RCA e limites](../s49-a06-contract-rca-v16.md): v16 comprovou A05 LIVE válido, A06 LIVE com resposta
contratualmente inválida e A08 SKIPPED; supervisor e readback confirmaram
TERMINATED. Fields literais e uncertainty null foram reproduzidos offline.
Instrução S49 explícita e códigos sanitizados preservam parser/proveniência;
históricos imutáveis. Recovery A e publicação dependem de aprovações próprias;
nenhuma v17 ou nova LIVE autorizada. Registros seguintes são históricos.

## S49 — fechamento parcial de engenharia após LIVE v5

A sessão v5 comprovou novamente proteção GCE, start único, SSH/IAP,
503→200, Bearer, identidade `gpt-oss-20b` e shutdown `TERMINATED`, mas foi
abortada antes do POST: um wrapper efêmero foi reimportado pelo `spawn` e o gate de
exclusividade bloqueou o filho. A05 ficou `EXECUTOR_FAILED`; A06/A08, `SKIPPED`.
Não houve resposta do modelo, retry ou fallback. A fronteira LIVE agora rejeita
qualquer entrypoint diferente do módulo versionável `s49.operational_driver` antes
de mutações. Isso é fechamento parcial de engenharia, não convergência LIVE.

## S49 — correção prospectiva da referência contextual

A sessão LIVE v4 executou uma chamada A05 real com contexto S48 transmitido ao
`gpt-oss-20b`, mas rejeitou a resposta porque o modelo devolveu uma referência
fora da allowlist. A06/A08 ficaram `SKIPPED`; nenhuma resposta foi reparada e a VM
retornou a `TERMINATED`. A correção mínima apresenta no prompt a lista explícita
`allowed_context_references`, exige cópia exata de `id`/`sha256` e confere essa
projeção antes do POST. O parser estrito permanece inalterado.

Testes offline percorrem referências válidas e inválidas, worker `spawn`, transporte
HTTP loopback, parser, rota completa A05→A06→A08, paradas condicionais, persistência
e reabertura. Estado: **CONTEXT REFERENCE FIX VERIFIED OFFLINE / READY FOR NEW LIVE
AUTHORIZATION**. Isso não revalida a resposta v4, não comprova A06/A08 LIVE nem
qualidade científica. Nova sessão exige artefatos e autorizações novos.

## S49 — integração generativa e recuperação offline do worker (histórico v3)

[Convergência S49](../s49-generative-convergence-v1.md): A05/A06/A08 ligados ao
executor generativo substituível no LangGraph existente, com RAG semântico S48 e
supervisão S41/S42/S43. Integração verificada offline. A primeira sessão integrada
de 24/10 foi encerrada `ABORTED / GRAPH_INCOMPLETE`: retrieval/contexto ocorreram,
mas o worker A05 falhou antes de resposta confirmada; A06/A08 foram `SKIPPED`.
VM `TERMINATED`, sem retry. A causa foi confirmada no wrapper privado sem guarda
`__main__`. O bootstrap versionável agora é import safe; testes reais com
`multiprocessing spawn` executaram A05/A06/A08 em três filhos SIMULATED distintos,
com lifecycle S41, A07/A09, persistência e reabertura independente. Portanto,
**OFFLINE RECOVERY VERIFIED / READY_FOR_NEW_LIVE_AUTHORIZATION**, enquanto geração
LIVE no grafo continua não comprovada.
A08 seleciona evidências literais; A09 encaminha revisão sem score ou alerta.
[Reprodução](../s49-generative-convergence-v1.md#reprodução-offline) e
[evidências](../development.md#s49--convergência-generativa-offline).
Dossiê e autorização da tentativa estão consumidos; qualquer nova sessão requer
artefatos e autorizações novos. Sem benefício científico RAG demonstrado, guia
congelado ou publicação S49. Os estados abaixo são históricos.

## S48 — integração semântica local publicada

[Recuperação semântica S48](../s48-semantic-rag-v1.md) implementada e verificada
localmente: MiniLM/ONNX real → FAISS → contexto rastreável → consumidores
experimentais no mesmo LangGraph → persistência e consulta independente.
[Reprodução e limites](../s48-semantic-rag-v1.md#reprodução-local): pesos privados
fixados, três consultas autorais, baseline/controles e reabertura sem processamento.
Consumo contextual é determinístico offline; geração LLM no grafo e benefício
científico não foram demonstrados. **PUBLISHED / CI VERIFIED** no commit
`1a339819383fab8bb90aa1146a2faec5859112ae`,
[Quality 40048511800](https://github.com/FernandoGT3/ARIES/actions/runs/40048511800)
success (jobs `quality` e `frontend`); S49/S50/S51 permanecem futuros. Guia NOT FROZEN,
calibração humana pendente, avaliação científica não realizada.

## S47 — esteira integrada offline

[S47](../s47-offline-integration-v1.md) conecta admissão com direitos, preparação,
LangGraph existente, baseline, extração, normalização lexical limitada A07,
resumo, prioridade S34 e consulta privada sem reprocessamento. A CLI e a
demonstração reproduzível estão no contrato. Somente fixtures autorais demonstradas;
documentos reais aguardam direitos/entradas verificados. Não há nova inferência,
avaliação científica, alerta autorizado ou mudança no frontend. A publicação deve
ser comprovada pelo recibo Quality do SHA exato, sem reescrever esta evidência local.
Consulta de conteúdo exige autorização vigente; auditoria sanitizada preserva
hashes/status após expiração ou revogação declarada. Abstenção não vira irrelevância.
Os checkpoints S45 abaixo conservam seu estado histórico anterior à publicação S45-F.

## S45 — consolidação offline e checkpoint humano

Preparação do [guia](../s45-relevance-guide-checkpoint.md),
[calibração](../s45-calibration-readiness.md) e
[consumo contextual](../s45-rag-consumption-plan.md). S44 preserva falhas por
etapa e encaminhamentos privados idempotentes, sem outro grafo. Os 60 candidatos
foram reabertos; nenhuma anotação, adjudicação, agreement ou avaliação científica
foi executada. Guia NOT FROZEN; AWAITING_HUMAN_CHECKPOINT.
A publicação dos três commits predecessores foi suspensa ao reproduzir uma falha
S44; correções S45 ficam locais para revisão e nova autorização de publicação.
S41 LIVE histórico preservado; nenhuma operação cloud nova.


S41-P — **LIVE PILOT COMPLETE / VERIFIED**; A09 — **REAL INFERENCE EVIDENCE
VERIFIED / SCIENTIFIC VALIDATION PENDING**: a sessão controlada de 22/10/2026
executou o `gpt-oss-20b` sobre exatamente três snapshots sintéticos autorais pelo
adapter/parser S37-v2. Foram três contratos válidos (`relevant`, `irrelevant`,
`relevant`), zero retries/fallback/erros operacionais, 4.326 tokens de entrada e
510 de saída. As inferências somaram 115,747 s em 401,312 s de workflow; os
285,565 s restantes são o envelope agregado de inicialização, transporte,
verificações e encerramento. A observação 503→200 durou 65,601 s, mas não mede
todo o carregamento. STOP e readback independente confirmaram `TERMINATED`.
Recibos e respostas permanecem privados. Esta evidência confirma inferência real
e conformidade contratual; não é ground truth, acurácia nem validação científica.

S44-M — **LANGGRAPH CLASSIFICATION INTEGRATED OFFLINE / LIVE NOT EXECUTED IN
GRAPH**: a interface `Classifier` foi injetada na topologia S42 existente. Os testes
percorrem adapter/parser S37-v2 com transporte simulado, preservam evidências e
distinguem relevante, irrelevante, abstenção, resposta inválida e falha operacional.
Somente relevante segue aos componentes S32/S33/S34. O FAISS permanece rastreado,
sem alegar consumo pelo classificador. [Contrato](../langgraph-classifier-integration-v1.md).

Avaliação científica — **PROTOCOL PREPARED / NOT PERFORMED**: contratos humanos,
corpus e evaluator v2 são reutilizados; um gate retorna `NOT_EVALUATED` sem
referência resolvida ou diante de erro operacional. Metadata suplementar cobre
One Health, entidades e eventos sem duplicar labels canônicos. Não há corpus
anotado, métricas científicas, gold ou split novos.
[Protocolo](../scientific-evaluation-protocol-v1.md).

S43-P — **NO-GENERATION REHEARSAL VERIFIED / VM TERMINATED**: a sessão real de
22/10/2026 realizou uma inicialização protegida, verificou o timestamp administrativo
GCE, SSH/IAP, túnel loopback, loading HTTP 503, `/health` e `/v1/models` HTTP 200 com
Bearer, identidade `gpt-oss-20b`, runtime/pesos e timer guest. STOP e readback
independente confirmaram `TERMINATED`; foram zero gerações. Os recibos privados foram
reabertos e permanecem fora do Git. O scheduling consumido continua configurado e
só pode ser removido por recuperação autorizada.

Registro histórico S43-P — **REHEARSAL PREFLIGHT INTEGRATION VERIFIED OFFLINE; CLOUD REVALIDATION
PENDING**: [contrato](../s43-p-independent-shutdown-and-rehearsal-v1.md)
mantém prazo GCE absoluto com ação STOP, timer guest de 55 minutos e ensaio S42
sem geração. O entrypoint concreto do ensaio separa recuperação administrativa e
execução, usa somente GET autenticado em loopback e continua dry-run por padrão.
O dossiê v2 vincula output privado independente e a projeção temporal faz o plano
S41 terminar em `terminationTime`, com STOP anterior e confirmação até o teto S43.
Todos os erros determinísticos são verificados antes de `set-scheduling`.
A primeira manutenção autorizada implantou o scheduling, alcançou STAGING e abortou
antes de SSH quando um heredoc privado reutilizou um recibo append-only; shutdown
confirmou TERMINATED e zero geração. O fluxo sanitizado agora registra cada polling
em evento sequencial exclusivo e trata o scheduling expirado por recuperação
autorizada separada. A margem administrativa, a atestação pós-instalação e o consumo
atômico da sessão foram fechados offline; readback somente leitura confirmou
TERMINATED e o scheduling vencido esperado. O timer guest foi depois instalado e
atestado em manutenção protegida, encerrada em `TERMINATED`; o scheduling consumido
permanece configurado. Uma tentativa posterior foi bloqueada antes de start pelos
defeitos de output/tempo agora corrigidos offline; autorização consumida e recibos
foram preservados. Novo Recovery Plan, dossiê, publicação/CI e autorizações são
necessários antes de revalidar cloud. LIVE continua bloqueado.

S43-M — **IMPLEMENTED / VERIFIED LOCALLY** — acrescenta
[agentes contextuais offline](../contextual-multiagent-offline-v1.md)
ao mesmo LangGraph: classificação, extração e resumo com transporte **SIMULATED**,
contexto FAISS lexical efetivamente enviado, respostas validadas e reabertura
privada. A09 experimental bloqueado; baseline preservada. Não executa LLM/GCP nem
avalia ciência. [Demonstração e checks](../development.md#agentes-contextuais-offline--s43-m).

S42-M — **PUBLISHED / CI VERIFIED** — acrescenta o [grafo funcional offline](../functional-multiagent-graph-v1.md)
com LangGraph, componentes históricos e recuperação lexical FAISS autoral.
Demonstração e reabertura privadas, sem LLM/GCP ou avaliação científica; contexto
recuperado não é injetado na baseline. Publicação `7ee3285`, Quality 39349243927
success. Instalação/comandos e limites no contrato.

S42-P — **IMPLEMENTED / OPERATIONALLY VERIFIED THROUGH S43-P AND S41 LIVE** — acrescenta
[controle operacional mínimo GCP](../gcp-operational-control-v1.md) à interface
S41: identidade exata, preflight, watchdog separado e shutdown verificável.
O ensaio S43-P verificou start/stop/guest/SSH/HTTP sem geração e o piloto S41
reutilizou o controle sob autorização consumida. Qualquer futura sessão LIVE
exige nova aprovação específica. S42-M é
independente. [Auditoria e checks](../development.md#controle-operacional-mínimo--s42-p).
Os estados de entrega abaixo permanecem históricos.

S41-P — **LIVE PILOT COMPLETE / VERIFIED; SCIENTIFIC VALIDATION PENDING** — acrescenta
[supervisão prospectiva](../prospective-live-supervision-v1.md) em extensão
independente: plano/direitos/autorização, baseline original, adapter v2, limites,
cancelamento e recibos reabertos sem análise. O piloto LIVE posterior usou os três
snapshots autorais e encerrou `TERMINATED`; seus rótulos continuam resultados
experimentais, sem referência humana ou métricas científicas.
S39, S40 e resultados científicos conservam seus estados históricos.
[Verificação e lacunas](../development.md#supervisão-prospectiva-offline--s41-p).

S40-P — **plano IMPLEMENTED / VERIFIED LOCALLY; LIVE NOT AUTHORIZED** — prepara o
[piloto LLM controlado](../experimental-llm-live-pilot-plan-v1.md). Configuração
histórica é candidata, sem novo freeze; orçamento e autorização permanecem
pendentes. Integração LIVE no S39 e direitos específicos ainda bloqueiam execução.
Entrega documental, sem inferência, cloud, alteração de corpus ou avaliação científica.

S39-P — **PUBLISHED / CI VERIFIED** — acrescenta
[comparação experimental baseline–LLM](../experimental-classifier-comparison-v1.md)
por snapshot exato, com plano, direitos, falhas independentes e reabertura privada.
Baseline executada, adapter v2 simulado e resultados sintéticos GCP anteriores
reabertos possuem proveniências explícitas. Nenhuma nova inferência live, documento
real ou avaliação científica. [Checks e limites](../development.md#comparação-experimental-prospectiva--s39-p).
Trilha de processamento separada de S39-UI/S40-UI/S41-UI. Publicação posterior:
`d1c7e9bc2515228b16ad0c27b31dc977fd56d446`,
[Quality 38975758478](https://github.com/FernandoGT3/ARIES/actions/runs/38975758478)
success, jobs Python/frontend aprovados; o registro local histórico foi preservado.

S41-UI — **PUBLISHED / CI VERIFIED** — acrescenta distribuições acessíveis,
estados por etapa, filtros ativos e navegação focada em evidências, com posição
original da triagem. Apenas apresentação dos contratos S38 existentes.
[Escopo, testes e limites](../development.md#experiência-analítica-e-refinamento--s41-ui).
Sem avaliação científica. Publicação posterior: `11bf283aebfa1d9784063fd497ca990a9d2e8e95`,
[Quality 38955389962](https://github.com/FernandoGT3/ARIES/actions/runs/38955389962) success,
jobs Python/frontend aprovados; registro local histórico preservado.

S40-UI (**PUBLISHED / CI VERIFIED**) evolui a mesma aplicação com exploração transversal de evidências por lotes,
triagem consultiva, investigação das cinco etapas e metadados disponíveis da execução.
Somente leitura sobre S38; sem alertas, análise ou decisões humanas pela interface.
[Operação](../../frontend/README.md) e [evidências locais](../development.md#investigação-consultiva--s40-ui).
Publicação `dc835d5edb6fbcf489522f6ae5885e1889c24037`,
[Quality 38912056465](https://github.com/FernandoGT3/ARIES/actions/runs/38912056465) success.

S39-UI (**PUBLISHED / CI VERIFIED**) acrescenta a
[fundação frontend React/TypeScript](../../frontend/README.md),
com design system, dashboard, documentos, detalhe e evidências somente leitura
sobre a API S38. Os resultados continuam experimentais; a interface não inicia
processamento nem promove gates científicos. Publicação:
`3050e6e73df523dc455f2e43cecfb1eb8ec9d701`,
[Quality 38903475936](https://github.com/FernandoGT3/ARIES/actions/runs/38903475936)
success. [Registro local histórico](../development.md#fundação-do-frontend--s39-ui).

S38-P acrescenta a [consulta local integrada](../functional-demo-integration-v1.md)
com seleção explícita entre histórico S35 e prospectivo S37-P. Reutiliza a
apresentação S36, sem executar análises ou autorizar alertas.

Base documental e fundação local inicial do **Sistema de Agentes e LLMs para Monitoramento Inteligente de Notícias sobre Resistência Antimicrobiana**, TCC de Luiz Fernando de Cristo Moloni, Bacharelado em Ciência da Computação da UNIFESP, orientado pelo Prof. Marcos Gonçalves Quiles.

O sistema proposto pretende apoiar pesquisadores e gestores do **Instituto ARIES — Antimicrobial Resistance Institute of São Paulo** na triagem de notícias, publicações científicas e fontes oficiais sobre resistência antimicrobiana (AMR), considerando saúde humana, animal e ambiental (One Health / Saúde Única). O problema é o volume e a heterogeneidade de informação, que dificultam acompanhamento manual, identificação de eventos e verificação de evidências.

Neste repositório, “ARIES” identifica o contexto institucional e o projeto de software do TCC. O trabalho homônimo de Wattamwar e Akwafuo é uma referência bibliográfica; não há evidência de que este sistema seja sua implementação ou tenha vínculo com seus autores.

## Project Status

Consolidação documental: **2026-09-28**. Fonte acadêmica principal: PDF com data de capa **2026-06-17**, 13 páginas; data de revisão não informada.

| Dimensão | Situação evidenciada |
| --- | --- |
| Arquitetura conceitual | Documentada no TCC: camadas, agentes especializados, persistência, RAG, avaliação e visualização. |
| Componentes implementados | P1-01, P2-01A, P2-01, P2-02 e P3-01 COMPLETED no alcance técnico: PubMed + RSS → RawDocument → Preprocessor comum → PreparedDocument persistido. Smokes P2 PASSED; preparação verificada offline. P4-01 PARTIALLY IMPLEMENTED: tarefa/guia experimental, baseline de engenharia e avaliação offline; validação científica pendente. |
| Artefatos existentes aqui | Documentação, pacote `src/aries/`, fixtures sintéticas e suíte `pytest` (inclui unittest); comandos em [development.md](../development.md). |
| Componentes planejados | Coletores adicionais, detecção de idioma/tradução, validação científica da classificação, extração, normalização de entidades, sumarização, priorização, validação e apresentação. |
| Decisões pendentes | Cobertura histórica suficiente e direitos individuais, prontidão operacional do gpt-oss-20b e demais modelos NLP/embeddings, confirmação de frameworks candidatos, dataset/alertas, deploy e operação. Decisões tecnológicas atuais abaixo. |

Um prazo no cronograma não comprova conclusão. “Consolidado” neste pacote pode significar **decisão conceitual**, nunca implementação implícita. Consulte [fontes e convenções](../00-context-sources.md) e [auditoria](../context-audit.md).

## Objetivos

- Monitorar fontes abertas relevantes para AMR e Saúde Única.
- Classificar relevância e extrair entidades e eventos com proveniência verificável.
- Produzir resumos e candidatos a alerta priorizados, sujeitos a revisão.
- Avaliar classificação, qualidade dos resumos e utilidade dos alertas; obter feedback de especialistas quando possível.
- Preservar a ligação entre objetivos acadêmicos, requisitos, decisões e futura implementação.

## Funcionamento conceitual

Coletores especializados alimentam o pré-processamento. A análise classifica relevância, extrai e normaliza entidades/eventos, resume o conteúdo e propõe prioridade. Validação/revisão antecede a liberação de notificações. Persistência acompanha todo o fluxo; RAG pode fornecer contexto recuperável às tarefas de análise. O scheduler coordena execuções e reprocessamentos. A topologia de processos, workers e filas permanece aberta.

Uma notícia é evidência de que uma informação foi publicada; não confirma, por si, um surto. Uma saída de LLM é resultado computacional a verificar, não fato científico.

## Stack preliminar

Há dois horizontes: implementação local e arquitetura-alvo. Decisões de S8 em
ADR-004/005/006/008/015/016; [tabela canônica e definições](../technology-stack.md).

| Papel | Tecnologia | Status | Implementada agora? |
| --- | --- | --- | --- |
| Core/domain | Python 3.12 | CONFIRMED | Sim |
| Persistência local | SQLite / sqlite3 | LOCAL/DEV | Sim |
| Persistência estruturada-alvo | PostgreSQL | TARGET | Não |
| Integração LLM e RAG | LangChain quando útil | TARGET-CANDIDATE | Não |
| Orquestração | LangGraph | TARGET-CANDIDATE | Não |
| Busca vetorial do protótipo | FAISS | TARGET-PROTOTYPE | Não |
| Observabilidade de IA | LangSmith | OPTIONAL / OPEN | Não |
| Framework alternativo | CrewAI | ALTERNATIVE | Não |

Core e modelos próprios não dependem de framework. LangChain e LangGraph são
complementares; FAISS não substitui PostgreSQL. SQLite não é banco definitivo.
Runtime Python somente stdlib; ferramentas de engenharia fixadas em requirements-dev.txt.
S27/S28 usam runtime externo CPU isolado para preflight/benchmark, sem biblioteca Python nova.
PubMed e RSS são as duas categorias implementadas; feed oficial ECDC verificado em P2-02.
Comandos, limites e evidências ficam em [development.md](../development.md#rss-manual--p2-02).
ARIES permanece multi-fonte; S27 provisionou dois modelos candidatos somente para
preflight técnico local; S28 executou o benchmark sintético. Esses incrementos não
classificaram documentos reais. S31-P acrescenta uma [demonstração funcional offline](../development.md#classificação-funcional-offline--s31-p)
com baseline existente e amostra externa permitida de dois documentos (PubMed/ECDC),
em armazenamento experimental separado. Não é avaliação científica nem conclusão de S31/GCP.
O [complemento S31-P.1](../development.md#ampliação-prospectiva-funcional--s31-p1)
ampliou prospectivamente essa amostra para oito documentos (7 PubMed/1 ECDC), com
direitos, replay offline e preservação dos históricos verificados localmente.
S32-P acrescenta [extração funcional por regras](../functional-extraction-v1.md)
nos mesmos oito documentos: menções com evidência literal e eventos candidatos
conservadores, sem confirmar fatos epidemiológicos ou iniciar avaliação científica.
S33-P acrescenta [sumarização extrativa offline](../functional-summarization-v1.md)
dos mesmos oito documentos: trechos completos com offsets e referências verificáveis
às análises anteriores, sem LLM ou avaliação científica de qualidade.
S34-P acrescenta [priorização conservadora](../functional-prioritization-v1.md):
uma fila experimental de revisão com score ordinal, motivos e referências às
evidências anteriores. Nenhum score autoriza alerta ou representa risco sanitário.

S35-P integra os componentes em uma [CLI offline consultável](../functional-integration-v1.md):
execução efetiva sobre snapshots autorizados ou consolidação de resultados
anteriores, com evidências e fila privada. Oito documentos demonstrados, sem
nova aquisição, LLM, avaliação científica ou autorização de alertas.

S36-P acrescenta uma [interface web local de demonstração](../functional-demo-ui-v1.md),
com dashboard, filtros, detalhes, exploração de evidências e fila experimental.
Inicie explicitamente `demo/s36/server.py` com o bundle S35 privado compatível;
acesso exclusivo em 127.0.0.1, somente leitura e sem inferência durante a navegação.

S37-GCP implementa um [adaptador experimental Classifier](../experimental-gcp-classifier-v1.md)
isolado em `experimental/s37_gcp/`: v1 live executada, três contratos rejeitados.
[S37-GCP.1/v2](../experimental-gcp-classifier-v2.md), em `experimental/s37_gcp_v2/`,
usa citações literais com offsets determinísticos: VERIFIED OFFLINE /
LIVE EXECUTED / CONTRACT VALIDATION PASSED, somente nos três casos sintéticos
da [sessão de 2026-10-14](../development.md#revalidação-live-controlada-v2--s37-gcp1).
VM TERMINATED; aceitação estrutural não é avaliação científica.
Plano prospectivo obrigatório com os mesmos três
inputs sintéticos, sem usar corpus real ou integrar automaticamente a S35/S36.
Iniciar a VM para novo teste real exige autorização específica; estados científicos intactos.

S37-P acrescenta [seleção prospectiva offline](../functional-prospective-selection-v1.md)
em `extensions/s37_p/`: documentos já admitidos podem passar pelo pipeline real
sem classificação S31 anterior. Plano determinístico, resultados privados, consulta
com direitos revalidados e replay lógico; demonstração com seis fixtures autorais.
Não reprocessa o corpus histórico, integra GCP ou altera a UI S36.

Os [scripts experimentais da VM GCP](../../aries-gcp-endpoint/README.md) versionam o
template sem segredo, provisionamento manual, runtime fixado, túnel IAP e cliente
sintético explícito. Não constituem deploy de produção e nenhum comando de cloud
é executado por testes ou importação.

## Organização

| Local | Uso |
| --- | --- |
| [AGENTS.md](../../AGENTS.md) | Instruções operacionais para Codex e outros agentes de programação. |
| [ARCHITECTURE.md](../../ARCHITECTURE.md) | Visão arquitetural, diagramas, fronteiras e fluxo. |
| [CONTRIBUTING.md](../../CONTRIBUTING.md) | Como trabalhar, validar e documentar mudanças. |
| [docs/01-project-overview.md](../01-project-overview.md) | Escopo, objetivos acadêmicos e mapa da documentação. |
| [src/README.md](../../src/README.md) | Fundação implementada e mapa dos módulos futuros. |
| [tests/README.md](../../tests/README.md) | Suíte offline e estratégia de testes futuros. |
| [scripts/README.md](../../scripts/README.md) | Checks locais, inventário, preflight opt-in e auditorias. |
| [config/README.md](../../config/README.md) | Configuração local, PubMed e RSS; segredos via ambiente. |
| [data/README.md](../../data/README.md) | Proveniência, dados locais e fixtures. |
| [notebooks/README.md](../../notebooks/README.md) | Experimentos futuros e reprodutibilidade. |

## Como iniciar o desenvolvimento

1. Leia `AGENTS.md`, `ARCHITECTURE.md` e os registros de decisão aplicáveis.
2. Consulte o [roadmap](../14-roadmap.md), os [requisitos](../03-requirements.md) e as [questões abertas](../open-questions.md).
3. P3-01: preparação está **COMPLETED** no escopo técnico de S11/ADR-020. [CLI offline e limites](../development.md#preparação-offline--p3-01). CI remoto de P2-02 VERIFIED para e75126a e P3-01 VERIFIED para 61d6349 (estado documental final; implementação em 3fd4f31). P4-01 está **PARTIALLY IMPLEMENTED**, cenário C: [guia experimental](../classification-task-v1.md), contratos, corpus schema, baseline e harness offline. Próximo: continuar **P4-01: classificação** com corpus humano permitido e calibração conforme desenho S15; não avançar a P5-01. Recorte e metas decididos; S21 selecionou e verificou 60 documentos dos 103 elegíveis S19, conforme margens S20. S22 preparou/verificou pacotes internos; S23 implementa checkpoint e integração; S24 criou apresentações distintas; S25 acrescentou harness machine-only, S26 implementou port/procedimento prospectivo e S27 provisionou dois candidatos CPU com preflight técnico e plano congelado. S28 acrescenta benchmark prospectivo autorizado; formalização e decisão humana continuam em tarefa separada. Uso humano ainda não liberado. Capacidade histórica ECDC continua UNRESOLVED; não instalar tecnologias-alvo por estarem planejadas.
4. Ao implementar, registre stack/versões, comandos de instalação, execução e teste, contratos e resultados no mesmo conjunto de alterações.

Na raiz do repositório, com Python 3.12 instalado:

```sh
python3.12 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt -r requirements-dev.txt
.venv/bin/pytest
PYTHONPATH=src .venv/bin/python -m aries tests/fixtures/raw_document.json
PYTHONPATH=src .venv/bin/python -m aries tests/fixtures/raw_document.json --database data/aries.sqlite3
```

O comando sem `--database` apenas valida o JSON. Com a opção, salva a fixture sintética em SQLite local; repetir reutiliza identidade/versão. Ambos emitem registro JSON de execução. Nenhum acessa fontes externas. Ambiente, saídas e falhas estão em [development.md](../development.md). A ingestão externa exige comando separado `python -m aries ingest pubmed`, query e banco explícitos e NCBI_EMAIL no ambiente; [comandos, limites e smoke](../development.md#ingestão-pubmed-manual). NCBI_TOOL/NCBI_API_KEY são opcionais; `.env` não é carregado automaticamente. A query de demonstração não é estratégia científica validada.

Exemplo de instrução futura ao Codex:

```text
Leia AGENTS.md, README.md e ARCHITECTURE.md. Consulte P4-01 em
docs/14-roadmap.md e FR-003 em docs/03-requirements.md. Verifique as
dependências do agente de classificação e execute o próximo item aberto
que estiver pronto. Não trate componentes conceituais como existentes.
```

## Documentação detalhada

O índice completo está em [01-project-overview.md](../01-project-overview.md). Consulte especialmente [fontes](../04-data-sources.md), [agentes](../05-agent-system.md), [avaliação](../10-evaluation.md), [rastreabilidade](../traceability.md) e [referências](../references.md).

Esta é a base inicial solicitada para o repositório; não representa homologação institucional ou aprovação acadêmica que não esteja registrada nas fontes.

## Fechamento histórico S13 de P4-01

S13 explicita a [imutabilidade futura do guia](../classification-task-v1.md#imutabilidade-da-versão-do-guia--fechamento-s13)
e as [métricas v2](../10-evaluation.md#harness-de-relevância--s12--p4-01), com abstenção
no recall/FN, F1 indefinido explícito e erros operacionais separados, sem métricas
sobre execução incompleta. Auditoria de commits e CI em [development.md](../development.md#p3-01-commit-lineage--ci-evidence).
Engineering foundation: checks locais PASSED; CI remoto **VERIFIED** para 46e1f66,
Quality/run 36714051539, conforme evidência canônica em development.md.
P4-01 **PARTIALLY IMPLEMENTED**, engineering foundation **IMPLEMENTED**; corpus
**NOT AVAILABLE**, avaliação científica **NOT PERFORMED**, taxonomia **PROVISIONAL /
EXPERIMENTAL**. P4-01B recebeu infraestrutura em S14, abaixo; P5-01 não iniciado.

## Corpus e anotação — P4-01B

**S15: Human Study Design = DECIDED; Annotation Infrastructure = IMPLEMENTED.**
[Protocolo](../classification-annotation-protocol-v1.md), [guia](../classification-task-v1.md)
e ADR-023 registram as decisões humanas, amostragem e direitos. Seleção determinística,
pacotes cegos, rodada fechada, agreement e consenso testados offline, sem modelo novo.
S14 CI remoto VERIFIED para 51f7eac; [evidências e comandos S15](../development.md#calibração-científica--s15).

**S16: Historical Pool = PARTIAL:** aquisição real de 250 referências (240 PubMed,
10 ECDC), 0 elegíveis por direitos individuais não confirmados. **Calibration Corpus
= NOT CREATED**; pacotes não criados. [Estratégia](../historical-acquisition-v1.md) e
[evidência de execução](../development.md#aquisição-histórica--s16) separam cobertura,
datas, direitos e déficits. Scientific Annotation/Evaluation = NOT PERFORMED;
Agreement = NOT CALCULATED; guia/protocolo READY FOR CALIBRATION / NOT FROZEN.
Próximo: resolver direitos/cobertura histórica ECDC, obter pool elegível e selecionar
60 antes de uma futura rodada humana autorizada. P4-01 PARTIALLY IMPLEMENTED,
P5 NOT STARTED. P4-01B human-checkpoint / annotation-infrastructure CI remote = **VERIFIED**
para implementation commit 8863df4, Quality 36761156401; evidência registrada
separadamente em commit documental posterior.

S16 acquisition infrastructure CI remote = **VERIFIED** para implementação `cc3ba02`,
[Quality 36798223373](https://github.com/FernandoGT3/ARIES/actions/runs/36798223373).
Checks locais: 481 testes + 82 subtestes; registro posterior exclusivamente documental.
Pool PARTIAL e calibração NOT CREATED permanecem os resultados históricos S16;
o estado corrente da amostra é registrado na seção S21 abaixo.

## Reauditoria histórica — S17

**Pool PARTIAL: 251 materializados, 27 elegíveis (22 PubMed/5 ECDC).** Os 250 registros
S16 foram auditados; 137 gates temporais PubMed corrigidos pela semântica dp/pdat,
sem reescrever datas. Direitos individuais recuperados em 30 artefatos, 221 somente
referência. Cobertura histórica ECDC permanece limitada por filtros não aplicados.
[Funil, déficits e método](../eligibility-reaudit-v1.md);
[comandos e verificação](../development.md#reauditoria-de-elegibilidade--s17).
Calibração/pacotes NOT CREATED; guia NOT FROZEN; anotação/avaliação NOT PERFORMED,
agreement NOT CALCULATED. P4 parcial, P5 NOT STARTED. IC relevance-ci-v1 decidido
prospectivamente, sem métricas reais. Próximo: resolver déficits por célula e revisar
S17 antes de autorizar seleção; não executar a seleção histórica v1 sobre esta vista.


S17 implementation CI = **VERIFIED**, commit `5a3d00a`,
[Quality 36931168715](https://github.com/FernandoGT3/ARIES/actions/runs/36931168715).
Validação local: 509 testes + 82 subtestes, Ruff/mypy/compileall e links sem erros.
Registro posterior exclusivamente documental; dados reais permanecem fora do Git.

## Estado histórico — S18

**666 materializados; 67 elegíveis (62 PubMed/5 ECDC); N=60 NOT CREATED.**
Expansão determinística de 415 PMIDs já descobertos, direitos por fonte com override
por artefato e adapter auditado do sampler implementados. Descoberta permanece
8.016 ocorrências/7.269 identidades. Déficit de quotas caiu de 34 para 19 posições,
todas ECDC. **READY TO SELECT N=60 = NO**; novo checkpoint humano obrigatório para
seleção futura. HTTP 429 ECDC respeitado, sem cobertura histórica inventada.
[Método S18](../governed-expansion-v1.md), [comandos/resultados](../development.md#expansão-governada--s18).
Guia NOT FROZEN; anotação/avaliação NOT PERFORMED; agreement NOT CALCULATED.
P4 parcial, P5 NOT STARTED; Wilson relevance-ci-v1 DECIDED / PRE-SPECIFIED.
S18 verificado localmente e publicado; CI remoto S18 VERIFIED no implementation commit, com evidência em [development.md](../development.md#verificação-remota-do-implementation-commit--s18).

## Estado S19 — capacidade histórica ECDC

[Método S19 / ADR-027](../ecdc-historical-capacity-v1.md) IMPLEMENTED localmente:
listagens oficiais, validação de filtros/paginação, deduplicação, direitos por artefato
e diagnóstico pelo sampler S18. Execução real: 36 novos elegíveis; 702 materializados,
103 elegíveis (62 PubMed/41 ECDC), déficit ECDC=11. **ECDC_CAPACITY_UNRESOLVED**:
filtros/cursor inconsistentes impedem exaustão. **READY=NO; Calibration Sample=NOT_CREATED**.
Anotação/avaliação NOT PERFORMED, agreement NOT CALCULATED, P4 parcial/P5 não iniciado.
[Evidência e reprodução](../development.md#capacidade-histórica-ecdc--s19); CI remoto
S19 VERIFIED conforme registro posterior local do implementation `e2c7d4e`,
Quality 37046275678. Os números/CI S18 acima permanecem registros históricos próprios.

## Histórico — S20: viabilidade marginal

[Desenho v2 / ADR-028](../calibration-design-v2.md) e prova exata offline implementados.
Sobre a mesma vista S19 (702 materializados, 103 elegíveis), existe composição que
satisfaz simultaneamente PubMed/ECDC=36/24 e aquisição=21/18/15/6, com no máximo um
por componente transitivo. **CALIBRATION_CAPACITY_FEASIBLE; READY_TO_SELECT_N60=YES**
apenas como capacidade. Células 2×4 são diagnóstico; a matriz testemunha não é quota.

**Calibration Sample=NOT_CREATED; selected_count=0.** Seleção real depende de novo
checkpoint humano e integração v2 própria, sem reutilizar o greedy legado como prova.
Guia READY FOR CALIBRATION / NOT FROZEN; anotação/avaliação NOT PERFORMED, agreement
NOT CALCULATED; relevance-ci-v1 DECIDED/PRE-SPECIFIED. P4 parcial/P5 não iniciado.
Nenhuma aquisição S20; S19 permanece ECDC_CAPACITY_UNRESOLVED. [Reprodução e checks](../development.md#viabilidade-marginal-da-calibração--s20).
No fechamento local S20, sem commit/push/CI; publicação posterior b10ea438 e
registro f92595b confirmam Quality 37125843017 VERIFIED, conforme development.

## Baseline histórico — S21: seleção real verificada

[Seleção v2 / ADR-029](../calibration-selection-v2.md) IMPLEMENTED; **Calibration
Sample=CREATED / VERIFIED LOCALLY, selected_count=60**. Mesmo pool S19 702/103;
36 PubMed + 24 ECDC, margens de aquisição 21/18/15/6 e 60 componentes distintos.
Ranking histórico com look-ahead exato, manifesto privado com lineage/hashes;
nenhum dado adquirido ou redistribuído. [Reprodução e checks](../development.md#seleção-determinística-da-calibração--s21).

**Ready for Human Annotation=NO:** pacotes/revisão pré-anotação pendentes.
Guia READY FOR CALIBRATION / NOT FROZEN; anotação e avaliação NOT PERFORMED;
agreement NOT CALCULATED; Calibration Corpus humano/anotado e gold/splits/freeze
NOT CREATED; relevance-ci-v1
DECIDED / PRE-SPECIFIED / NOT APPLIED. P4-01 PARTIALLY IMPLEMENTED, P5 NOT STARTED.
S19 ECDC_CAPACITY_UNRESOLVED e limites de cobertura/direitos permanecem. Publicação
posterior: 5c6f5fc/a8b80f1, CI implementation registrado em development.

## Estado histórico — S22: pacotes internos verificados

[Pacotes A/B / ADR-030](../annotation-packages-v1.md): CREATED / VERIFIED LOCALLY,
mesmos 60 documentos S21, mapping privado, direitos/lineage revalidados e replay
determinístico. Pre-Annotation Engineering Readiness=YES. **Ready for Human
Annotation=NO — HUMAN CHECKPOINT REQUIRED.** Nenhuma entrega/rodada humana iniciada.
Guia READY FOR CALIBRATION/NOT FROZEN; anotação e avaliação NOT PERFORMED; agreement
NOT CALCULATED; corpus humano/gold/splits/freeze NOT CREATED; Wilson NOT APPLIED.
P4-01 parcial/P5 não iniciado; S19 UNRESOLVED. Sem aquisição, nova seleção ou
commit/push/CI no fechamento local S22; publicação posterior 877ba80/adb9c25 e
CI implementation registrados em development. [Execução e limites](../development.md#pacotes-internos-e-gate-pré-anotação--s22).

## Estado histórico — S23: checkpoint pendente, integração implementada

[Gate e ponte explícita](../preannotation-checkpoint-and-response-integration-v1.md) reutilizam HumanAnnotation,
com pacote/round/mapping verificados e import futuro opt-in. **Human Checkpoint=PENDING;
Ready for Human Annotation=NO.** Dossiê pronto para decisão humana separada, sem
entrega, respostas reais ou import. Calibration Sample=60 e pacotes S22 preservados.
Guia READY FOR CALIBRATION / NOT FROZEN; anotação/avaliação NOT PERFORMED, agreement
NOT CALCULATED, corpus humano/gold/splits/freeze NOT CREATED, Wilson NOT APPLIED.
P4 parcial/P5 não iniciado; S19 UNRESOLVED. Sem commit/push/CI S23.
[Checks e reprodução](../development.md#checkpoint-pré-anotação-e-integração--s23).

## Estado histórico — S24: apresentações distintas, decisão humana pendente

[Pacotes v2/ADR-032](../reviewer-presentation-and-human-governance-v1.md) preservam exatamente a amostra S21 e as
projeções S22, com permutações determinísticas diferentes por slot. O PENDING S23
foi preservado e sua liberação rejeitada em novo registro específico à configuração.
**Human Governance=PENDING HUMAN CONFIRMATION; checkpoint S24=PENDING; Ready for
Human Annotation=NO.** Sem entrega, respostas, import ou ciência. Guia NOT FROZEN;
P4 parcial/P5 não iniciado; S19 UNRESOLVED. Sem commit/push/CI no fechamento local S24;
publicação posterior 52255a7/3184304 registrada em development.
[Execução e checks](../development.md#apresentação-e-governança-humana--s24).

## Estado histórico — S25: harness provisório, rodada humana não iniciada

[Rotulagem machine-only / ADR-033](../provisional-machine-labeling-v1.md):
contratos, entradas privadas A/B, importação/verificação e diagnóstico agregado
implementados. **Passes NOT EXECUTED; labels NOT CREATED**: não há executor isolado
configurado. Mesmo N=60 S21/S24; nenhum dado adquirido ou seleção alterada.
B confirmado pelo coordenador para futura calibração humana; formalização
institucional postergada apenas durante protótipo machine-only, sem dispensa ou
aprovação. S24 PENDING, Ready for Human Annotation=NO; pacotes não entregues.
Guia NOT FROZEN, sem anotação/agreement/consenso/avaliação/gold/splits/freeze.
P4 parcial/P5 não iniciado; S19 UNRESOLVED. No fechamento local S25 não havia commit/push/CI;
publicação posterior 5ec2d21/1273cc4 registrada em development.
Labels futuros são development-only, nunca ground truth; proteger futuros humanos
de acesso prévio e não tratar estes 60 como holdout final.

## Estado histórico — S26: executor local e decisão de modelo prospectiva

[Arquitetura e procedimento](../machine-executor-and-model-selection-v1.md) implementados
com verificação local sintética: port próprio, capabilities, hard gates, proveniência,
plano congelável e ranking lexicográfico. Backend/modelo NOT SELECTED; benchmark real
e passes A/B NOT EXECUTED; labels reais NOT CREATED. OQ-002 parcialmente resolvida.
Procedimento pré-especificado não equivale a plano executável com candidatos já escolhidos.
S24 PENDING/Ready=NO, guia NOT FROZEN, ciência não executada, P4 parcial/P5 não iniciado.
[Comandos e evidências](../development.md#executor-local-e-seleção-prospectiva--s26).

## Baseline histórico — S27: candidatos provisionados, vencedor pendente

[ADR-035/provisionamento](../machine-executor-candidate-provisioning-v1.md):
SmolLM2-1.7B-Instruct e Qwen2.5-1.5B-Instruct Q4_K_M, runtime local llama.cpp b11429
CPU, probes técnicos isolados e plano concreto privado congelado/verificado.
Aceitação mínima precede ranking; abstenção é avaliada por mismatch com o esperado.
Nenhum benchmark real, vencedor, passe A/B ou label real. OQ-002 PARTIALLY RESOLVED.
Naquele fechamento, o adapter S27 aceitava somente preflight; o driver foi acrescentado em S28.
S24 PENDING/Ready=NO, guia NOT FROZEN, ciência não executada, P4 parcial/P5 futuro,
S19 UNRESOLVED. O fechamento local S27 foi posteriormente publicado, conforme development.
[Evidências e comandos](../development.md#provisionamento-prospectivo-de-candidatos--s27).

## Baseline histórico — S28: benchmark verificado, nenhum vencedor

[Driver/ADR-036](../machine-model-benchmark-and-selection-v1.md) implementado;
dois probes passaram e o novo binding foi congelado antes dos casos, com replay
byte a byte. As 240 tentativas foram executadas e reabertas independentemente:
**NO_ELIGIBLE_WINNER**, winner=null. Qwen: 44/120 respostas válidas; SmolLM2: 0/120.
Além das violações de contrato/qualidade, VRAM UNKNOWN impede aceitação sob S26.
Nenhum passe A/B, label real, anotação ou avaliação científica. OQ-002 permaneceu naquele fechamento
parcialmente resolvida / ESCALATION REQUIRED. Segunda fase não executada: capacidade
local não demonstrada e instrumentação de custos pendente. S24 PENDING/Ready=NO, guia NOT FROZEN, P4 parcial/P5 não iniciado.
[Comandos/resultados](../development.md#benchmark-local-prospectivo--s28).

## Estado atual — S29: modelo decidido, ambiente pendente

**gpt-oss-20b selecionado por decisão do projeto; OQ-002 RESOLVED / DECIDED.**
Não participou nem venceu S28: NO_ELIGIBLE_WINNER permanece válido.
[ADR-037 e contrato](../gpt-oss-20b-execution-and-readiness-v1.md): adapter atrás de MachineExecutor, perfil
prospectivo, Harmony/final JSON sem persistir analysis, gates e auditoria offline.
Identidade GGUF fixada; pesos integrais/preflight/context gate real ainda pendentes.
Host local sem margem; VM privada permitida, mas ainda sem referência disponível.
**EXECUTION ENVIRONMENT PENDING; binding A/B NOT CREATED.** Nenhum passe/label real,
liberação S24, anotação, agreement ou avaliação; guia NOT FROZEN, P4 parcial/P5 futuro.
[Verificações e próximo passo](../development.md#modelo-inicial-e-prontidão--s29).

## S30 — provisionamento local protegido

O modelo continua gpt-oss-20b, decidido em S29. O S30 acrescenta aquisição integral
verificável, tentativas artificiais com limites de memória/tempo e tokenização dos
inputs privados, sem passes A/B. Pesos integrais verificados; tentativa protegida terminou em OOM. Tokenização real
dos 60 coube no perfil (máximo 14129/32768), mas prontidão operacional continua
NO e binding não foi criado. Próximo gate: validar VM privada autorizada.
[Contrato e receita de VM](../gpt-oss-local-provisioning-v1.md);
[resultados efetivamente observados](../development.md#provisionamento-local-protegido--s30).

## Licença

Copyright 2026 Luiz Fernando de Cristo Moloni.

- **Código-fonte, testes, configurações e scripts:** [Apache License 2.0](../../LICENSE).
- **Documentação (`docs/` e demais arquivos Markdown):** [CC BY 4.0](../../LICENSE-docs).

As licenças valem também para as versões anteriores deste repositório, inclusive o
commit `be6aba5`, citado na monografia. Elas não abrangem o modelo de linguagem, as
bibliotecas nem os textos de terceiros, que seguem suas próprias licenças. O corpus, as
respostas brutas do modelo e os bancos de dados não são distribuídos aqui.
