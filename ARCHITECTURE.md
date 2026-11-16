# ARIES Architecture

## A09-P1 — contrato consultivo em extensão própria

[Contrato](docs/a09-p1-consultative-contract-v1.md): `extensions/a09_consultative/`
recebe resultados canônicos A05/A06/A08 já reabertos e um assessment S34 opcional, e
produz `a09-consultative-assessment-v1`. Não executa agentes, não chama o priorizador
S34, não lê nem escreve artefatos e não entra em `src/aries` nem nos pacotes assinados
da C1/F/C1-v3. A [A09-P2](docs/a09-p2-derived-assessments-v1.md) acrescenta `sources.py`/
`derived.py`: reabre C0/C1-v2 pelas projeções S51 read-only, deriva S34 só para C0
elegível e persiste avaliações, índice e recibo em diretório privado próprio sob
`data/`. A [A09-P3](docs/a09-p3-consultative-queue-v1.md) projeta essa saída no
portal (`demo/a09/`, rotas `/api/a09/*` no S38 e visão em Experimentos), com direitos
correntes a cada consulta e sem rederivação.

## S50-B — revisão operacional local, prospectiva

[Contrato](docs/s50-b-human-feedback-v1.md): `demo/s50_b` autentica posse de
credencial local configurada pelo operador, reabre `demo/s50` e emite ticket
vinculado à vista e ao resultado. SQLite privado serializa eventos e correções;
não reutiliza tabelas de documentos ou protocolos científicos S15–S24. S38 segue
read-only. Vite mantém `/api` GET/HEAD e habilita somente `/feedback/context`
GET e `/feedback/events` POST em boundary independente explicitamente configurado.
UI S50Feedback exibe histórico separado de A09; nenhuma prioridade é recalculada.
Sem autenticação institucional, ciência ou alertas. Operação local, código
publicado em `3a8feb1451c124a5f164e8a0618375848993a8dd` (06/11/2026), Quality
`42289766113` success; sem deploy institucional, revisão visual pendente.
[Fechamento S50-A/A09](docs/s50-a09-technical-closure.md) preserva backlog UI/UX.
As seções anteriores abaixo descrevem checkpoints históricos.

## S50-A — projeção consultiva read-only

[Contrato](docs/s50-a-read-only-presentation-v1.md): `demo/s50/` reabre os
resultados persistidos pelos validadores de `functional_batch` ou
`prospective_batch` e cria `s50-a-presentation-v1` por allowlist. A API isolada
no servidor S38 aceita origem e identidade opacas, jamais caminho do navegador.
Schemas Zod e rota React próprios preservam S35/S37. Direitos de exibição,
redação, proveniência SIMULATED, avaliação não realizada e A09 consultivo são
mantidos; não há pipeline, RAG novo, agente, escrita, S50-B ou operação cloud.

## P0-B1-D — composição governada multiconsulta

[Contrato](docs/governed-multi-query-v1.md): fronteira independente envolve o plano
P0-A e seus recibos, injeta MultiQuery no mesmo grafo S48/S42 com portas S49
SIMULATED e verifica a proveniência por segmento na reabertura. Não modifica os
runners históricos, nem adiciona transporte LIVE. Extração editorial pontual é
local, limitada a subárvore revisada; aquisição não concede decisão de fase. A
preparação real é store-only até novas decisões: índice, recuperação e grafo não
são efeitos implícitos. Limites multiconsulta e do transporte S37 são independentes.

## P0-A — composição prospectiva em duas fases

[Contrato](docs/prospective-batch-v1.md): `prospective_batch` adiciona admissão
antes da preparação e manifesto posterior vinculado aos recibos exatos. Reutiliza
SnapshotCollector, ingestão, PreparationService, S48 e `s49.workflow.run()` em
SIMULATED, com projeção por item v1 reaproveitada. Aprovações independentes para
PREPARE/INDEX/EXECUTE_SIMULATED; não cria caminho GCP/LIVE nem outro grafo.
Preparação store-only é possível, mas a fronteira S48 preserva seu requisito de
exibição interna. `functional_batch` histórico não muda. Capacidade prospectiva
local; execução de documentos reais depende de P0-B e direitos efetivos.
O escopo prospectivo `editorial_excerpt` não é uma forma abreviada de `full_text`:
sua admissão reabre a resposta adquirida e exige a prova versionada completa de
faixas INCLUDE/EXCLUDE, recomposição, omissões e identidade da fonte. O mesmo
PreparationService recebe o RawDocument parcial verificado; nenhum extrator,
preparador, grafo ou índice adicional foi criado.

## Integração funcional por lote — composição offline

[Contrato](docs/functional-batch-offline-v1.md): `extensions/functional_batch/`
compõe admissão fechada, Collector de snapshots locais, ingestão/S11 e bundles
S49 SIMULATED no único StateGraph S42/S48. Repositórios SQLite e persistência
S39 existentes; diretório exclusivo por lote, reabertura sem reprocessamento.
A projeção privada `functional-batch-query-v1` alimenta o adaptador S50-A local,
sem modificar autenticação ou contratos históricos. O runner
bloqueia documentos reais e modos LIVE nesta primeira etapa. Nenhum novo índice,
modelo, supervisor ou plataforma foi introduzido. S50/S51 preservados, sem S52.

## S49 v18 — integração LIVE demonstrada

Uma entrada autoral percorreu o grafo S42/S48 com A05/A06/A08 LIVE, parser estrito,
checkpoints reabertos e supervisão S41/S42/S43 encerrada com TERMINATED.
[Fechamento técnico](docs/s49-v18-technical-closure.md). Não há segundo grafo ou
mudança arquitetural; A09 e a validação científica continuam pendentes. As seções
seguintes preservam os estados anteriores das tentativas.

## Evidências A06 após v16

[RCA e limites](docs/s49-a06-contract-rca-v16.md): v16 comprovou A05 LIVE válido, A06 LIVE com resposta
contratualmente inválida e A08 SKIPPED; supervisor e readback confirmaram
TERMINATED. Fields literais e uncertainty null foram reproduzidos offline.
Instrução S49 explícita e códigos sanitizados preservam parser/proveniência;
históricos imutáveis. Recovery A e publicação dependem de aprovações próprias;
nenhuma v17 ou nova LIVE autorizada. Registros seguintes são históricos.

## Admissão temporal S49

O entrypoint existente verifica a janela antes de reservar exclusividade local,
aplicar scheduling ou criar a sessão S41. A reserva exclusiva append-only precede
a mutação; o callback opcional `before_claim` revalida o tempo antes do consumo da
aprovação experimental. Não há espera/retry automático. O controlador distingue
ausência comprovada de START (`NOT_OPENED`) de start incerto, que exige STOP.
S41 preserva seu caminho legado sem callback; não há outro supervisor ou grafo.
Ver [auditoria pós-v8](docs/s49-final-readiness-audit.md).

## Gate operacional do entrypoint S49

A sessão v5 mostrou que chamar `s49.operational.execute` a partir de wrapper
efêmero ainda permite que `multiprocessing spawn` reimporte o launcher inseguro.
A fronteira LIVE agora exige `s49.operational_driver` como módulo principal antes
do preflight e de qualquer mutação. O gate não cria outro runner, grafo ou
supervisor; torna obrigatório o caminho versionável já definido. A falha v5 ocorreu
antes do transporte e não constitui inferência generativa aceita.

## Convergência prospectiva S49

Após a correção de bootstrap v3, a sessão v4 percorreu o caminho real
`operational_driver → S41 → StateGraph S42/S48 → LiveExecutor → HttpTransport`.
A05 enviou dois chunks ao endpoint, mas o modelo produziu um novo par de referência
que não correspondia à allowlist. O parser falhou fechado; A06/A08 não executaram
e o supervisor confirmou `TERMINATED`.

Prospectivamente, S49 mantém os chunks integrais e acrescenta ao envelope uma
projeção canônica `allowed_context_references=[{id,sha256}]`. O prompt exige cópia
literal desses pares; `GraphPorts` confere a projeção antes do POST e o parser S43
continua aceitando apenas subconjuntos exatos, sem reparo. O contrato é identificado
como `s49-exact-context-reference-v2`. Nenhum StateGraph, retriever, supervisor ou
evidência científica novo foi criado. A correção é verificada somente offline;
outra sessão LIVE requer planos/fingerprints e autorizações novos.

[Contrato S49](docs/s49-generative-convergence-v1.md), ADR-049: o mesmo build S42
recebe portas S49 pelos hooks S48. Workload e worker opcionais reutilizam o lifecycle
S41; especialização S42/S43 valida plano/grant próprios. Não há outro grafo,
supervisor ou banco. Defaults históricos preservados; fingerprints novos exigem
planos novos. A08 é seleção LLM de evidências literais, não resumo livre. Execução
atual SIMULATED com embeddings reais. A sessão LIVE de 24/10 alcançou o mesmo
grafo, retrieval e construção contextual, mas abortou em A05 por falha do driver
privado no `multiprocessing spawn`, antes de resposta confirmada; A06/A08 não
executaram. O lifecycle confirmou `TERMINATED`. Isso valida o fail-closed e o
shutdown, não a convergência generativa LIVE. Nova sessão depende de novo plano e
autorização após revisão do entrypoint privado.

A correção localizada adiciona `s49.operational_driver`: importar o módulo não
executa preflight, reserva diretórios ou abre uma sessão; somente `main()` sob a
guarda `__main__` compõe `s49.operational.execute`. Configuração e artefatos de
sessão permanecem privados. `SpawnSimulatedExecutor` é uma prova offline opt-in
do boundary S41 real e não substitui o `LiveExecutor`, não abre transporte HTTP e
não cria outro supervisor ou StateGraph. O gate de exclusividade segue inalterado.

## Especialização prospectiva S48

[Contrato S48](docs/s48-semantic-rag-v1.md) e
[ADR-048](docs/15-decisions.md#adr-048--embeddings-locais-e-envelope-semântico-s48):
encoder local ONNX MiniLM fixado, índice FAISS IndexFlatIP semântico com manifesto
próprio e overrides do construtor S42. Não há segundo StateGraph. Mensagens/parser
S43, roteamento S44, normalização/encaminhamento S47 são reutilizados. Evidência
literal do documento continua separada de contexto complementar e consumo textual
instrumentado. Envelope privado S48 admite apenas consumidores SIMULATED;
retrieval semântico real não implica geração LIVE ou avaliação científica.
Históricos lexicais, baseline e fingerprints anteriores permanecem preservados.

## S47 — composição prospectiva no mesmo StateGraph

[Contrato S47](docs/s47-offline-integration-v1.md) reutiliza S42/S44 com hook opt-in
após extração. A07 produz resultado complementar; A08/S34 mantêm seus inputs.
Proveniência RULE_BASELINE exige classificador baseline exato, distinto de
SIMULATED/HISTORICAL_REPLAY. Persistência S47 usa envelopes S39/exclusividade S37,
pois persistência S44/S45 permanece restrita ao transporte sintético. CLI read-only,
sem segunda API, grafo ou índice. Recuperação lexical não consumida; A09 experimental
encaminha revisão com score null. Sem nova política científica ou ADR de plataforma.
S42 default continua após classificação válida; o ramo S44/S47 possui rotas
distintas STOP_IRRELEVANT e STOP_ABSTAINED, esta última mantendo revisão semântica.
Consulta de conteúdo exige direitos vigentes; auditoria histórica sanitizada não
reexibe conteúdo expirado/revogado.
Registros S45 abaixo são históricos; a baseline já inclui S45-F publicado.

## S45 — consolidação offline e checkpoint humano

Preparação do [guia](docs/s45-relevance-guide-checkpoint.md),
[calibração](docs/s45-calibration-readiness.md) e
[consumo contextual](docs/s45-rag-consumption-plan.md). S44 preserva falhas por
etapa e encaminhamentos privados idempotentes, sem outro grafo. Os 60 candidatos
foram reabertos; nenhuma anotação, adjudicação, agreement ou avaliação científica
foi executada. Guia NOT FROZEN; AWAITING_HUMAN_CHECKPOINT.
A publicação dos três commits predecessores foi suspensa ao reproduzir uma falha
S44; correções S45 ficam locais para revisão e nova autorização de publicação.
S41 LIVE histórico preservado; nenhuma operação cloud nova.


## S41-P LIVE verificado e fronteira científica

O piloto controlado de 22/10/2026 percorreu o fluxo existente
`s41_p.workflow.run()` → adapter/parser S37-v2 → três resultados S12 → recibo
privado → STOP/`TERMINATED`. Foram três chamadas sobre fixtures autorais, sem retry
ou fallback. Modelo, runtime, parâmetros, tokens, latências, evidências literais e
hashes de resultado estão nos recibos privados reabertos. O scheduling consumido
permanece configurado e não é alterado por este checkpoint offline.

Esta execução verifica o plano de controle e a inferência real isolada. Ela não
integra LIVE ao LangGraph, não valida a correção científica dos rótulos e não
promove os resultados a ground truth. O estado é `S41-P LIVE PILOT COMPLETE /
VERIFIED` e `A09 REAL INFERENCE EVIDENCE VERIFIED / SCIENTIFIC VALIDATION PENDING`;
o nome A09 deste gate histórico não equivale a validar cientificamente o agente de
priorização A09 da topologia funcional.

## S44-M — classificador contratual no LangGraph

[Contrato](docs/langgraph-classifier-integration-v1.md): uma camada irmã injeta o
protocolo `Classifier` nos overrides da topologia S42, mantendo um único
`StateGraph`. O nó registra o `ClassificationResult` e um envelope de execução;
somente `relevant` avança aos componentes existentes de extração, sumarização e
priorização. `irrelevant`, abstenção, resposta inválida e erro operacional são
estados distintos e não produzem evidência científica implícita.

Os testes usam o `LlamaClassifier` e parser S37-v2 com transporte simulado. S44
rejeita proveniência LIVE porque não possui o plano de controle: sessões reais
continuam em S41/S42/S43. O retrieval FAISS S42 é preservado e validado, com
`consumed_by_classifier=false`. Assim, `INTEGRATED_OFFLINE` não é apresentado como
LangGraph LIVE, RAG consumido ou avaliação científica.

## Avaliação científica prospectiva

[Protocolo](docs/scientific-evaluation-protocol-v1.md): a avaliação reutiliza
`HumanAnnotation`, `Adjudication`, `Corpus` e `relevance-evaluation-v2`. O schema
suplementar liga metadata AMR/One Health e revisão de entidades/eventos aos IDs
canônicos, sem duplicar o label de relevância. O gate determinístico recusa
métricas como conclusão quando faltam referências resolvidas ou há falha
operacional. Nenhum corpus, anotação ou resultado científico foi criado.

## S43-P verificado e fronteira histórica do piloto S41 LIVE

O ensaio independente de 22/10/2026 percorreu realmente a composição S43/S42 até
`TERMINATED`, sem chamar o classificador: scheduling absoluto, watchdog, timestamp
derivado, SSH/IAP, loopback, loading/health autenticado, descoberta de modelo,
sonda guest e timer foram verificados. A evidência fecha o gate de operabilidade da
infraestrutura para este ambiente, mas não mede inferência ou ciência.

O piloto executado reutilizou, sem criar outro pipeline, `s41_p.workflow.run()`, o
adapter S37-v2 e `GovernedRehearsalControl` sobre o boundary S42. A sequência futura
é recuperação explícita do scheduling consumido → aplicação/readback de novo
`terminationTime`/STOP → preflight/watchdog → baseline → no máximo três workers
LIVE → verificação independente → STOP/`TERMINATED`. O transporte de geração usa a
porta local 8080 exigida por `Settings`; os snapshots, parâmetros, parser e contratos
permanecem os já versionados. O dossiê e o driver privados são hash-bound e dry-run
por padrão. Autorizações de recuperação, shutdown, S41 LIVE/grant e operação S42
foram vinculadas ao plano privado e consumidas. Integração LangGraph LIVE e avaliação
científica permanecem fora. O checkpoint final reabriu plano, fingerprints, recibos
e resultados sem reescrevê-los; A09 possui evidência de inferência real, com
validação científica ainda pendente.

## S43-P — encerramento independente e ensaio operacional

[Contrato](docs/s43-p-independent-shutdown-and-rehearsal-v1.md), ADR-047:
`extensions/s43_p/` compõe S42 com gates de scheduling administrativo absoluto,
atestação do timer guest e fluxo diagnóstico sem geração. O boundary GCP existente
constrói comandos `terminationTime`/STOP, mas não os executa durante preparação.
Identidade numérica, fingerprints anterior/baseline, autorização por hash e readback
impedem sobrescrita ou corrida silenciosa. Scheduling consumido e vencido usa plano
de recuperação próprio: limpar sob nova aprovação, reabrir TERMINATED/baseline e só
então aplicar outro prazo sob outro plano.

`maintenance.py` materializa o antigo fluxo operacional efêmero como orquestrador
injetável sem geração. Cada polling vira recibo `event-NNNNNN.json` criado por
exclusão; concorrência disputa o próximo slot e reabre o diário, e o estado mais
recente é derivado sem ponteiro mutável. `START_INTENT` ocupa atomicamente o primeiro
slot e torna a sessão consumida antes do pedido de start. O teto de manutenção inclui
janela até `terminationTime`, tolerância do provedor e margem de confirmação.

O timer relativo ao boot de 55 minutos e o watchdog local complementam o prazo GCE;
nenhuma camada substitui confirmação administrativa de `TERMINATED`. O ensaio
reutiliza preflight/open/observe/close S42, SSH/IAP estrito e readiness S37, sem
`run_session()` nem Classifier. O dossiê v2 separa artefatos imutáveis de um output
privado irmão; a projeção temporal fixa STOP lógico em `planned_stop`, fallback
GCE no `terminationTime`/deadline S41 e confirmação final no teto S43. Todos os
gates determinísticos, inclusive output e tempos, precedem `set-scheduling`.
Estado histórico deste checkpoint: REHEARSAL PREFLIGHT INTEGRATION VERIFIED OFFLINE.
O ensaio posterior foi concluído conforme a seção atual acima; LIVE permanece
dependente de plano e autorização próprios.

## S43-M — consumidores contextuais experimentais

[Contrato](docs/contextual-multiagent-offline-v1.md), ADR-046: seleção opcional de
nós na topologia S42, sem segundo orquestrador. A05/A06/A08 recebem mensagens com
documento, contexto verificado e upstream; SIMULATED exercita parsers reais e
contratos, sem inferência. Envelope próprio distingue preparação histórica de
resultados experimentais. S34 não aceita identidade experimental de extração:
A09 BLOCKED sem fabricar score; baseline continua real. Nenhum contrato core,
GCP, frontend ou gate científico alterado. Capacidades abaixo são históricas.

## S42-M — orquestração funcional offline

[Contrato](docs/functional-multiagent-graph-v1.md): extensão irmã usa StateGraph
tipado com preparação → FAISS → classificação → extração → resumo → prioridade →
validação técnica. Arestas condicionais interrompem dependentes em falha; RAG
independente não altera a baseline. Reutiliza componentes e validadores históricos,
com envelope privado próprio. ADR-045 confirma LangGraph/FAISS somente neste
protótipo offline. Não modifica src/aries, S35/S37, GCP ou frontend, nem implementa
A07/A10/A11. LLM/contexto consumido por agentes e feedback humano permanecem futuros.

## S42-P — controle operacional concreto

`extensions/s42_p/` implementa SessionControl S41 com gcloud estruturado, recurso
fixo, gates existentes, watchdog local destacado e polling administrativo de stop.
[Contrato operacional](docs/gcp-operational-control-v1.md) aplica ADR-044 sem novo
registro científico, dependência ou infraestrutura. S37/S39/S41 permanecem intactos.
IMPLEMENTED e posteriormente verificado operacionalmente pelo ensaio S43 sem
geração. LIVE requer autorização própria. As lacunas abaixo descrevem S41 na
entrega original, não ausência do código S42. Risco de perda do host do watchdog
continua explícito; as três camadas reduzem o risco sem garantir custo absoluto.

## S41-P — supervisão prospectiva separada

`extensions/s41_p/` integra plano → grant prospectivo → aprovação → preflight →
baseline S12 → worker do adapter v2 → encerramento → recibo privado → reabertura.
[ADR-044](docs/15-decisions.md#adr-044--supervisão-prospectiva-separada-do-registro-s39)
e [contrato](docs/prospective-live-supervision-v1.md) definem registro próprio,
LIVE desabilitado por padrão, transporte original e controle operacional por
interface. Supervisor/timeout/cancelamento foram testados com simulação; o
SessionControl e o watchdog foram implementados depois em S42 e exercitados sem
geração em S43. O primeiro piloto LIVE foi depois executado sob autorização privada
específica e encerrado em `TERMINATED`. S39 continua sem LIVE; seus
fingerprints/contratos não são alterados.
As lacunas registradas abaixo em S40 descrevem o fechamento documental daquela
etapa; S41 implementa a integração independente, sem conceder autorização.

## S40-P — planejamento do piloto controlado

[Plano prospectivo](docs/experimental-llm-live-pilot-plan-v1.md) aplica ADR-043 e
reutiliza contratos S11/S12/S15 e adapter v2. Não altera arquitetura executável:
LIVE não existe no registry S39; integração versionada, supervisão e autorização
específica são lacunas para tarefa posterior. Nenhum novo método, banco, transporte,
framework ou ADR adotado. Plano local verificado; LIVE NOT AUTHORIZED.

## S39-P — comparação experimental independente

`extensions/s39_p/` separa admissão sintética/rights → snapshot preparado persistido
→ plano prospectivo → métodos em allowlist → resultados S12 independentes → recibo
privado → consulta sem análise. [ADR-043](docs/15-decisions.md#adr-043--comparação-experimental-por-snapshot-preparado-exato)
e [contrato](docs/experimental-classifier-comparison-v1.md). Baseline original,
adapter GCP v2 com transporte simulado e reabertura histórica são proveniências
explícitas; execução live bloqueada. Sem alterar FunctionalAnalysisResult,
S31/S35/S37-P, S36/S38, src/aries ou frontend. Nenhuma nova infraestrutura,
dependência, permissão para dados reais ou promoção de gates científicos.

## Architecture Overview

S39-UI estabelece a aplicação de apresentação independente em `frontend/`, por
[ADR-042](docs/15-decisions.md#adr-042--fundação-frontend-independente-e-consulta-s38).
React/TypeScript → cliente HTTP validado → proxy Vite loopback → API S38 → query
S35/S37-P. Providers de origem/cache, shell, features e componentes visuais são
separados de serviços e contratos de apresentação. Runtime Python, demos e
verificadores históricos não mudam. Produção integrada e acesso multiusuário
continuam pendentes. [Arquitetura/operação frontend](frontend/README.md).

S40-UI amplia as features nessa mesma fronteira: referências de até três documentos
por lote e até oito evidências por página, carregadas explicitamente em sequência;
triagem preserva a ordenação da fila recebida. Detalhes e Execuções projetam apenas
campos expostos por S38. Erros cancelam consultas concorrentes da origem e removem
dados do cache volátil; nenhuma escrita, novo endpoint, índice persistente ou
análise no navegador. ADR-042 permanece suficiente para esta evolução.

S41-UI adiciona projeções visuais de contagens, navegação contextual de etapas,
foco do inspetor, filtros ativos e posição original da triagem. CountDistribution
consome somente contagens com base explícita; não cria métricas ou resultados.
Nenhum novo endpoint, persistência ou contrato de domínio. Preparação visual para
comparação futura depende de contratos e decisões científicas posteriores.
[Evidências e limites](docs/development.md#experiência-analítica-e-refinamento--s41-ui).

**Estado: Foundation, ingestão PubMed/RSS e P3-01: preparação implementadas; análise científica Planned.** Contratos próprios em `src/aries/contracts.py`, port `DocumentRepository` em `src/aries/repository.py` e adapter SQLite em `src/aries/persistence/sqlite.py`. A CLI valida JSON e pode persistir localmente por `--database`. A02 possui a fatia PubMed; A01/A03 possuem a fatia RSS de notícias oficiais. A05 possui baseline experimental em S12, sem validação científica; A06 recebe extração funcional limitada em S32-P, A08 sumarização extrativa parcial em S33-P e A09 triagem conservadora parcial em S34-P. A07/A10–A11, classificação LLM dos documentos do estudo, RAG, PostgreSQL e frameworks-alvo permanecem futuros; adapters técnicos de modelo estão descritos nos incrementos S27–S30 abaixo. Validação live PubMed e RSS passou; S9/S10 e ADR-017/018/019. S11/ADR-020 acrescenta PreparedDocument/Preprocessor, serviço e persistência derivada, verificados offline. Base conceitual: S1; evolução: S7/ADR-014 e S8/ADR-015/016. Convenções em [00-context-sources.md](docs/00-context-sources.md).

O sistema é composto por agentes lógicos especializados, organizados em coleta, pré-processamento, inteligência/análise, persistência/comunicação, avaliação/feedback e alertas/visualização. Um componente de orquestração agenda coleta, dispara etapas e permite reprocessamentos. A arquitetura considera RAG como apoio à análise textual e à ligação entre respostas e evidências.

“Multiagente” descreve a divisão de responsabilidades. A fundação executa localmente em um processo, sem agentes autônomos ou SDKs. A topologia do pipeline, workers, serviços e modelos permanece aberta. Ver [ambiente](docs/development.md) e [contratos implementados](docs/09-data-model.md#contratos-v1-da-fundação-local).

## Implementação local e arquitetura-alvo

São dois horizontes distintos. A [tabela tecnológica canônica](docs/technology-stack.md)
separa decisão tecnológica de evidência de implementação. SQLite é LOCAL/DEV;
PostgreSQL é TARGET. Esta separação é CONFIRMED por S8/ADR-015.

```mermaid
flowchart LR
    API["PubMed E-utilities"] --> HTTP["PubMedHttpClient"]
    HTTP --> COL["PubMedCollector / parser"]
    COL --> RAW["RawDocument v2"]
    FEED["RSS oficial configurado"] --> RSSHTTP["RSSHttpClient"]
    RSSHTTP --> RSSCOL["RSSCollector / parser RSS 2.0"]
    RSSCOL --> RAW
    RAW --> ING["ingestion / validação"]
    ING --> C
    ING --> P
    J["JSON local / fixture sintética"] --> CLI["CLI — composition root"]
    CLI --> C["ARIES Core — Python 3.12 / RawDocument"]
    CLI --> P["DocumentRepository — contrato próprio"]
    P --> S["SQLite adapter — LOCAL/DEV"]
    C --> E["ExecutionRecord / logs locais"]
    P --> SEL["prepare — snapshot explícito"]
    SEL --> PRE["Preprocessor — determinístico"]
    PRE --> PD["PreparedDocument"]
    PD --> PR["PreparedDocumentRepository"]
    PR --> PS["SQLite derivado separado — LOCAL/DEV"]
    SEL --> E
    PR --> CS["ClassificationService — vínculo com raw verificado"]
    CS --> CL["Classifier — baseline experimental"]
    CL --> CR["ClassificationResult — JSON, sem tabela analítica"]
    CS --> E
```

O comando sem `--database` preserva seu comportamento de validação. Só o adapter
importa sqlite3; a CLI escolhe a implementação, e o core não conhece o banco.
Não há ORM ou dependência externa de runtime; ferramentas de engenharia estão em requirements-dev.txt.

```mermaid
flowchart TD
    SCI["Ciência: PubMed, Europe PMC, SciELO"] --> COL["Collectors específicos"]
    NEWS["Notícias: RSS, NewsAPI"] --> COL
    OFF["Oficiais: WHO, PAHO, ECDC, ANVISA"] --> COL
    SUR["Vigilância: ProMED / fontes aprovadas"] --> COL
    COL --> RAW["ARIES RawDocument"]
    RAW --> REP["Repository / Raw storage"]
    REP --> PRE["Preprocessing"]
    PRE --> AI["Classificação / extração / normalização"]
    AI --> CHECK["Checagens de formato e evidência"]
    CHECK --> SUM["Sumarização / prioridade candidata"]
    SUM --> HUMAN["Validação humana final"]
    HUMAN --> ALERT["Alertas / visualização"]
    REP -.-> PG["PostgreSQL — TARGET"]
    REP -.-> V["Embeddings / FAISS — TARGET-PROTOTYPE"]
    V --> RAG["Retrieval / contexto RAG"]
    RAG -.-> AI
    RAG -.-> SUM
    LC["LangChain — TARGET-CANDIDATE"] -.-> AI
    LG["LangGraph — TARGET-CANDIDATE"] -.-> COL
    LG -.-> HUMAN
    OBS["ExecutionRecord / logs; LangSmith OPTIONAL"] -.-> AI
```

Este segundo diagrama descreve o alvo, sem declarar componentes instalados.
S8 contém uma visão abreviada com validação antes da priorização e uma cadeia
mais detalhada com revisão depois. Preserva-se ADR-009/Figura 1: checagens locais
podem anteceder prioridade; revisão final antecede notificação. A diferença não
muda comportamento implementado: classificação experimental é local e não aciona priorização, revisão final ou notificação, ainda futuras.

| Boundary | Contrato ARIES | Implementação local / alvo |
|---|---|---|
| Core / Domain | RawDocument, ExecutionRecord; demais modelos em milestones próprios | Python 3.12 CONFIRMED; nenhum objeto interno de framework no domínio. |
| Collection | `Collector[RequestT].collect(request) -> Iterator[RawDocument]`, implementado | PubMed e RSS usam requisições próprias; aplicação única conhece apenas metadata pública da execução (ADR-019). |
| Preparation | Preprocessor: RawDocument → PreparedDocument; PreparationService coordena leitura/save | Implemented, source-agnostic, in-process; sem NLP/LLM. |
| Persistence | DocumentRepository e PreparedDocumentRepository implementados | Dois arquivos SQLite LOCAL/DEV, raw e derivado separados; PostgreSQL TARGET, adapter futuro. |
| Classification | Classifier → ClassificationResult; PreparedReference/EvidenceSpan | RuleBaselineClassifier de engenharia; avaliação/corpus independentes, sem SDK; S31-P persiste JSON experimental por execução. |
| AI / LLM | Adapter técnico isolado; classificação real ainda futura | gpt-oss-20b DECIDED em S29, prontidão em S30; LangChain TARGET-CANDIDATE. |
| Embeddings / Retrieval | EmbeddingProvider e VectorStore conceituais | FAISS TARGET-PROTOTYPE; nenhuma interface Python sem consumidor. |
| Orchestration | Workflow da aplicação | In-process local; LangGraph TARGET-CANDIDATE; CrewAI ALTERNATIVE. |
| Observability | ExecutionRecord e saída JSON local | LangSmith OPTIONAL / OPEN, sem integração. |

LangChain adapta providers, prompts, structured outputs, retrievers e embeddings;
LangGraph coordena workflow/estado/transições/reprocessamento/human-in-the-loop.
São complementares. `RawDocument` nunca será alias de LangChain Document.
Um futuro adapter traduz os modelos ARIES para o framework, preservando IDs/evidência.

PubMed é uma fatia vertical, não origem de campos exclusivos no core. Múltiplos
collectors convergem para o mesmo RawDocument. O contrato completo de coleta está
em [ADR-004](docs/15-decisions.md#adr-004--fontes-do-primeiro-piloto).

## Architectural Goals

| Objetivo | Base e implicação |
|---|---|
| Modularidade e evolução | S1, pp.7,10: substituir/testar componentes separadamente. |
| Rastreabilidade e justificabilidade | S1, pp.7,11: ligar alerta à fonte, trecho, entidades e critérios. |
| Escalabilidade incremental | S1, pp.9–11: começar com arquitetura mínima; expandir mediante necessidade. |
| Auditabilidade | S1, Figura 1 e p.11: preservar análises e histórico de notificações. |
| Reprodutibilidade | Detalhamento proposto para viabilizar AO-05: versionar dados, configuração e modelos. |
| Desacoplamento e independência de fornecedores | Proposta desta consolidação: contratos de domínio separados de SDKs e mecanismos de transporte. |

Não foram definidos throughput, latência, disponibilidade, orçamento ou escala de produção.

## System Layers

Diagrama de relações conceituais. A seta tracejada representa persistência/recuperação; não implica serviço implantado. A ordem entre tarefas individuais está em Data Flow e em [06-data-pipeline.md](docs/06-data-pipeline.md).

```mermaid
flowchart TD
    S["Notícias, ciência e fontes oficiais"] --> C["Coletores especializados"]
    O["Orquestração"] --> C
    C --> P["Pré-processamento"]
    C -.-> D["Documentos, metadados e histórico"]
    P --> A["Classificação, extração e normalização"]
    A --> U["Sumarização e prioridade candidata"]
    U --> V["Validação e revisão"]
    V --> N["Alertas e visualização"]
    V --> F["Feedback e pedido de reprocessamento"]
    F --> O
    P -.-> D
    A -.-> D
    V -.-> D
    N -.-> D
    D -.-> R["Índice vetorial e recuperação"]
    R -.-> A
    R -.-> U
```

| Camada | Fronteira |
|---|---|
| Data Sources | Sistemas externos e documentos com condições próprias de acesso e uso. |
| Collection | Obtém conteúdo/metadados e registra proveniência; não decide veracidade epidemiológica. |
| Preprocessing | Limpa, deduplica, traduz quando necessário e padroniza texto, preservando original. |
| AI / NLP Analysis | Classifica relevância; extrai, normaliza e resume; propõe prioridade. |
| Validation | Confere formato, evidências e conteúdo; mantém revisão humana, especialmente para maior prioridade. |
| Persistence / Communication | Preserva documentos, resultados, versões, histórico e estado das tarefas. SQLite LOCAL/DEV para documentos; PostgreSQL TARGET para evolução. |
| Alerting / Visualization | Apresenta evidência e estado de validação; controla publicação/notificação conforme política futura. |
| Orchestration / Feedback | Controla periodicidade, dependências, falhas e reprocessamento; não decide fatos científicos. |

## Components

Os agentes A01–A11 estão presentes conceitualmente em S1, pp.7–8. IDs e contratos são organização proposta nesta base. **A01/A02/A03/A04 estão parcialmente implementados**: RSS/PubMed e preparação determinística; A05 tem baseline experimental parcial em S12; A06 tem extração experimental S32-P, A08 tem sumarização extrativa S33-P e A09 tem triagem ordinal S34-P; detecção/tradução e A07/A10–A11 estão Planned. A especificação individual completa, incluindo dependências, falhas, validação e tecnologias possíveis, está em [05-agent-system.md](docs/05-agent-system.md).

S33-P acrescenta `aries.summarization`: port Summarizer → SummaryResult com spans
literais e referências verificáveis a Prepared/classificação/extração. O workflow
reabre S31-P.1/S32-P somente leitura, valida direitos e grava JSON privado separado;
não depende de A07, modelo ou RAG nem aciona A09. [Contrato](docs/functional-summarization-v1.md).

S34-P acrescenta `aries.prioritization`: port Prioritizer → PriorityAssessment e
fila JSON privada de revisão futura. Reabre S31–S33 em modo somente leitura, valida
direitos/lineage, preserva qualificadores e consulta a extração original, inclusive
evidência omitida do resumo. Sem fonte/label como fator de urgência, sem ligação
operacional com A10/A11; alert_authorized=false. [Método](docs/functional-prioritization-v1.md).

| ID / componente | Responsabilidade | Entrada → saída | Relação principal |
|---|---|---|---|
| A01 Coletor de notícias | Capturar notícias e metadados de origem | Fonte/consulta → documento bruto | A04; persistência |
| A02 Coletor científico | Capturar registros científicos e conteúdo permitido | Fonte/consulta → registro/documento | A04; deduplicação bibliográfica |
| A03 Coletor oficial | Capturar boletins e publicações institucionais | Fonte/consulta → documento oficial | A04; preservação de versões |
| A04 Pré-processamento | Limpar, padronizar, deduplicar e tratar idioma | Documento bruto → versão preparada | A05; texto original preservado |
| A05 Classificação | Identificar pertinência ao recorte AMR/One Health | Texto preparado → classificação/evidência | A06 ou revisão/arquivo |
| A06 Extração | Extrair entidades, relações e eventos candidatos | Texto relevante → menções/eventos | A07; não confirma eventos |
| A07 Normalização de entidades | Resolver variantes com evidência e incerteza | Menções → conceitos candidatos | A08; vocabulário TBD |
| A08 Sumarização | Resumir sem perder qualificadores | Documento/análises → resumo com suporte | A09; A10 |
| A09 Priorização | Ordenar candidatos por critérios documentados | Evidências/resumo → prioridade justificada | A10; pesos TBD |
| A10 Validação/Revisão | Verificar e permitir decisão humana | Análises/candidato → validação/feedback | A11 ou reprocessamento |
| A11 Notificação/Visualização | Apresentar resultados elegíveis e histórico | Resultado validado/política → apresentação/envio | Pesquisadores/gestores; auditoria |

| Serviço transversal | Responsabilidade | Dependências e falhas esperadas | Estado |
|---|---|---|---|
| Orquestrador | Agendamento, dependências e controle de tarefas | Configuração, estado; atraso, tarefa duplicada ou interrompida | Planned; LangGraph TARGET-CANDIDATE; scheduler OPEN |
| Persistência | Identidade, versões, análises e auditoria | Acesso e contrato; escrita parcial, conflito e indisponibilidade | Documentos brutos/preparados locais e JSON experimental S31-P Implemented; PostgreSQL TARGET; persistência analítica de produção Planned |
| Recuperação/RAG | Encontrar contexto rastreável para análise | Corpus permitido, embeddings e metadados; ausência, evidência obsoleta ou irrelevante | Planned; FAISS TARGET-PROTOTYPE |
| Avaliação | Comparar resultados com referência humana e baselines | Corpus/rotulagem/método; vazamento, cobertura insuficiente | Harness de engenharia Implemented em S12/S13; infraestrutura de anotação S14; avaliação científica pendente |

As regras de negócio compartilhadas são: preservar origem; não confundir falha com negativo; não promover hipótese a fato; separar prioridade, confiança e validação; manter histórico de reprocessamento.

## Data Flow

1. Configurar uma fonte habilitada e o recorte de busca. Descoberta/gestão do catálogo é um detalhamento operacional proposto.
2. Coletar conteúdo e metadados. Registrar a ocorrência da coleta e, quando permitido, conteúdo bruto imutável. Armazenamento bruto explícito é uma proposta para realizar a rastreabilidade exigida por S1.
3. Identificar repetição/atualização, limpar e padronizar. Detectar idioma e traduzir apenas quando necessário, vinculando a transformação ao original.
4. Classificar relevância. Um item não pertinente conserva seu registro; um resultado incerto/falha não deve ser descartado como negativo.
5. Extrair entidades e eventos candidatos e normalizar conceitos. Enriquecimento por contexto não pode alterar silenciosamente o que a fonte afirma.
6. Gerar resumo e prioridade candidata. S1 considera fonte, geolocalização, patógeno e potencial impacto One Health, sem fórmula ou limiar definidos.
7. Validar conteúdo e evidências. No fluxo principal da Figura 1, a priorização antecede a validação; este pacote preserva essa ordem. Checagens automáticas locais podem ocorrer em qualquer etapa.
8. Persistir decisão, evidências e estado antes de notificar. Atomicidade/replay de documentos locais existem; idempotência de análises e notificações continua Planned.
9. Exibir ou notificar conforme política elegível; registrar entrega e feedback. Reprocessar com nova versão de análise quando necessário.

```mermaid
flowchart TD
    D["Documento preparado"] --> C{"Classificação utilizável?"}
    C -->|"Não pertinente"| A["Registro preservado"]
    C -->|"Incerta ou inválida"| R["Revisão ou nova tentativa"]
    C -->|"Pertinente"| X["Extração e normalização"]
    X --> S["Resumo e prioridade candidata"]
    S --> V{"Validação"}
    V -->|"Corrigir"| R
    V -->|"Não elegível"| A
    V -->|"Elegível"| N["Persistir decisão e apresentar"]
    R --> C
```

Esse segundo diagrama detalha estados propostos; não define a taxonomia final de rótulos nem os critérios humanos de elegibilidade. Retries limitados e correção sem nova inferência também são possíveis.

## Persistence

Histórico de S1: MongoDB/PostgreSQL foram alternativas e a figura indicava banco
relacional. S8 resolve a direção em ADR-005/015: SQLite LOCAL/DEV e PostgreSQL TARGET.

- **Implementado:** DocumentRepository, adapter SQLite, snapshots de RawDocument,
  identidade externa única, hash do texto e observações de coleta. Regras em
  [modelo de dados](docs/09-data-model.md#persistência-local-da-foundation) e ADR-016.
- **Derivados implementados (S11):** PreparedDocumentRepository e adapter em outro
  arquivo SQLite ARIP/schema 1, vinculados ao bruto por ID/versão/input_sha256.
  Sem FK entre arquivos; conservar ambos. [Contrato e limites](docs/09-data-model.md#prepareddocument--p3-01).
- **Idempotência local:** preparação reutiliza derivado da mesma versão/política; coleta reutiliza identidade/versão; nova coleta conserva
  o instante; conteúdo/metadados alterados exigem nova versão explícita.
- **Planejado:** PostgreSQL para persistência estruturada de documentos, análises,
  entidades/eventos, classificações, validações, alertas, execuções e histórico.
  Schema alvo, migrações e políticas operacionais entram com seus milestones.
- **Vetores:** FAISS TARGET-PROTOTYPE é índice derivado para retrieval; não substitui
  documentos, identidades, histórico ou PostgreSQL.

S31-P persiste resultados e ExecutionRecord em JSON experimental por execução,
reutilizando os contratos S11/S12; não existe schema analítico de produção,
schema PostgreSQL, backend vetorial ou auditoria completa do pipeline.
As CLIs históricas continuam emitindo seus registros sem essa persistência adicional.

### Integração funcional S31-P

`functional_acquisition` conecta collectors existentes a direitos por artefato e
exclusão de identidades históricas antes de gravar texto. `functional_classification`
encadeia PreparationService → ClassificationService → Classifier, com dois SQLite
locais e JSON por execução no workspace privado. `functional_cli` é a composition
root explícita (aquisição opt-in ou repetição offline). Não modifica os contratos,
schemas, regras ou software congelado S20–S30. O port Classifier já consumido pelo
serviço é o ponto de extensão para um adapter futuro; nenhum adapter LLM novo.
[Operação, formato e limites](docs/development.md#classificação-funcional-offline--s31-p).

### Extração funcional S32-P

PreparedDocument + ClassificationResult existente → Extractor → ExtractionResult.
`aries/extraction/contracts.py` define menções/eventos com EvidenceSpan e referência
preparada; `rules.py` implementa vocabulário e gramática limitados; `workflow.py`
reabre bancos em modo somente leitura e valida direitos/lineage antes da extração.
CLI `python -m aries.extraction`, resultados/recibo JSON próprios, sem alterar
classificação ou acionar coleta. Todos os labels são aceitos como contexto, por
autorização desta demonstração. Sem tabela analítica, ontologia definitiva ou LLM.
[ADR-039 e contrato](docs/functional-extraction-v1.md); P5-01 científico não iniciado.

## Orchestration

### Apresentação consultiva S36-P

Navegador → `demo/s36/server.py` (HTTP stdlib em 127.0.0.1) → inspect/show S35 →
bundles e origens privadas validados. HTML/CSS/JS locais apresentam documentos,
agregados, fila e evidências sem executar análises. [Contrato](docs/functional-demo-ui-v1.md).
O adaptador fica fora de src/aries, preservando o universo de fingerprint S35
original. Sem acesso direto aos JSON privados, alteração de método ou novo banco.
Esta apresentação experimental não implementa o A11 operacional de notificação,
nem A10/revisão humana. Nenhuma nova ADR de stack ou de governança é necessária.

### Execução e arquitetura-alvo

S37-P/ADR-041 acrescenta composição em `extensions/s37_p/`, preservando o fingerprint
recursivo src/aries e o verificador S35. Registro real `admit` (raw ARIE/1 + items)
→ seletor determinístico/plano → Preprocessor → RuleBaselineClassifier → RuleExtractor
→ ExtractiveBaseline → ConservativePrioritizer → JSON privado/consulta somente leitura.
Não exige ClassificationRun prévio, não cria artefato S31 fictício e não muda schemas
históricos. Reutiliza a validação FunctionalAnalysisResult quando a preparação
existe; falha de preparação tem envelope próprio com prepared_id=null.
Bundles prospectivos possuem contrato separado e não alimentam automaticamente
S36. [Método, segurança e limites](docs/functional-prospective-selection-v1.md).

S38-P adiciona uma camada consultiva separada em `demo/s38/`: browser → adaptador
explícito HISTORICAL_S35/PROSPECTIVE_S37 → query de origem → bundle autorizado.
[Projeção versionada](docs/functional-demo-integration-v1.md) preserva IDs/versões,
falhas e evidências, sem converter S37 em S35. Reutiliza apresentação S36 sem
editar seus arquivos. Não altera pipelines, persistência, GCP, A10 ou gates.

S35-P implementa uma orquestração serial experimental em
`aries.functional_pipeline`: reprodução controlada do bruto/preparado → baseline
S12 → extrator S32 → resumo S33 → prioridade S34 → read model/fila privados.
O modo separado de consolidação reabre resultados anteriores, associando por
identidade. Consultas revalidam direitos/evidências e não executam análises.
Sem alterar os ports, métodos, bancos ou contratos anteriores; timestamps/recibo
separados do resultado lógico. [Contrato e limites](docs/functional-integration-v1.md).
Não implementa agendamento, coleta automática, A07, serviço distribuído ou alertas.

O scheduler é parte conceitual de S1. LangGraph é TARGET-CANDIDATE para workflow stateful; CrewAI é ALTERNATIVE. LangChain tem função complementar de integração LLM/RAG. Essas escolhas não implementam scheduler de coleta, fila durável ou transporte entre processos (ADR-008).

Workers, comunicação assíncrona, retries, controle de dependências e reprocessamento são necessidades a projetar. A Figura 1 inclui uma fila de mensagens; a discussão p.11 admite filas distribuídas como evolução. **Não há exigência consolidada de broker distribuído no primeiro piloto.**

Contrato operacional proposto: cada tarefa identifica documento/versão, etapa e configuração; mantém estado e tentativas; retries são limitados, diferenciam falhas transitórias e respeitam a fonte. A escrita repetida da mesma operação não deve multiplicar documentos ou notificações. Transporte HTTP, backoff, rate limit e timeout PubMed estão implementados em S9; agendamento e coordenação entre processos continuam TBD. “At least once” e “exactly once” não são garantias existentes.

## LLM Layer

LLMs são candidatos para classificação, extração, sumarização e apoio à priorização/revisão. Regras, parsers, dicionários e modelos discriminativos podem atender tarefas determinísticas ou servir de baseline. BioBERT e SciBERT são modelos de representação/encoders com tarefas específicas; não devem ser tratados como chatbots generativos prontos.

Separe adaptador de modelo, prompt versionado, schema de saída, validação e lógica de domínio. Uma revisão por outro LLM não substitui validação humana nem elimina alucinações. RAG fornece contexto citável quando necessário; as [estratégias de LLM](docs/07-llm-strategy.md) e [RAG](docs/08-rag-strategy.md) detalham propostas e experimentos.

## External Integrations

### Adaptador experimental S37-GCP

`experimental/s37_gcp/` implementa Classifier sem alterar o port S12: PreparedDocument
sintético autorizado → prompt → HTTP loopback por SSH/IAP → validação JSON/identidade/
evidência → ClassificationResult ou ClassificationError. Não é conectado ao pipeline
S35/UI S36. Localização externa a src/aries preserva fingerprints históricos.
GCP em VM privada é escopo experimental específico de ADR-040; nenhuma mudança no
alvo de produção. [Contrato v1](docs/experimental-gcp-classifier-v1.md) preservado:
três respostas live rejeitadas por schema, nenhum resultado válido.
[S37-GCP.1/v2](docs/experimental-gcp-classifier-v2.md) separa seleção de field/quote
pelo modelo e localização literal única pelo adaptador; mantém EvidenceSpan S12
e adiciona plano prospectivo obrigatório. VERIFIED OFFLINE / LIVE EXECUTED /
CONTRACT VALIDATION PASSED nos três casos sintéticos da sessão de 2026-10-14;
nenhum dado real transmitido, baseline/gates científicos preservados. Evidência
em [development](docs/development.md#revalidação-live-controlada-v2--s37-gcp1).
`aries-gcp-endpoint/` contém apenas a receita operacional versionada dessa VM de
desenvolvimento: template genérico, scripts manuais, loopback/IAP e cliente sintético
com execução explícita. Não integra o runtime de `src/aries` nem define produção.

### Fontes de dados

S1 prioriza RSS, NewsAPI, PubMed API, Europe PMC e scraping controlado quando necessário, e lista outras fontes relevantes. [04-data-sources.md](docs/04-data-sources.md) é o catálogo canônico. PubMed foi escolhido por S8 e implementado em S9 com verificação oficial de acesso e testes offline; smoke live PASSED. Endpoint fixo, condições e limites estão no catálogo. S10 valida RSS/ECDC com endpoint configurável, conforme catálogo. Outras integrações, permissões gerais de retenção (OQ-021) e periodicidade continuam TBD.

Uma organização citada não equivale a API disponível. RSS é mecanismo de acesso, não origem editorial. Informações de uma mesma publicação em múltiplos agregadores conservam uma ligação de procedência, sem multiplicar evidência independente.

## Deployment

Ambiente local, containers e cloud são alternativas descritas em [13-deployment.md](docs/13-deployment.md). S36-P acrescenta HTTP local stdlib somente para demonstração privada. Isso não escolhe provedor, GPU, infraestrutura de produção, API pública ou canal de notificação. Experiência profissional do autor em GCP não é evidência de escolha para este projeto.

## Future Architecture

O primeiro protótipo deve permitir validar o caminho coleta → preparação → classificação → extração, acrescentando persistência e evidência desde o início. Sumarização, prioridade, RAG, revisão e visualização entram incrementalmente, como em S1, pp.11–12.

Evoluções possíveis: corpus maior, múltiplos idiomas, índice vetorial com recursos operacionais adicionais, filas distribuídas, processamento concorrente, interfaces e acesso multiusuário. QLoRA, reranking e busca híbrida são alternativas a estudar; não compromissos do piloto. A escala futura depende da avaliação e de necessidade demonstrada. Consulte [roadmap](docs/14-roadmap.md) e [ADRs](docs/15-decisions.md).

## Fatia técnica P2-01 (S9)

[ADR-018](docs/15-decisions.md#adr-018--primeira-fatia-pubmed-e-evolução-mínima-dos-contratos)
define a fronteira `collection/` → RawDocument → `ingestion.py` → DocumentRepository.
O collector não faz SQL; contrato e aplicação não conhecem XML/urllib. CLI compõe
adapters. RawDocument v2 usa metadata_json genérico imutável; ExecutionRecord v2
suporta fonte/lote, inclusive vazio. V1 e schema SQLite 1 continuam compatíveis.
Configuração por CLI/ambiente, sem novo gerenciador/ORM. [Engineering baseline](docs/development.md)
usado localmente e configurado em GitHub Actions; CI_REMOTE_EXECUTION = VERIFIED para c9a0334; evidência em development.md.


## Validação multi-fonte P2-02 (S10)

PubMedCollector e RSSCollector convergem em RawDocument v2, ingest() e
DocumentRepository, com a mesma instância SQLite/schema 1 no teste de integração.
[ADR-019](docs/15-decisions.md#adr-019--contrato-de-coleta-validado-por-pubmed-e-rss)
remove o acoplamento residual da metadata de execução a query/batch_size: parâmetros
são tipados por collector, e a aplicação trata apenas contrato, identidade, saves,
contadores e erros. HTTP compartilhado contém somente resposta, códigos transitórios,
recusa de redirects e cálculo Retry-After; comportamento NCBI permanece específico.

[Teste multi-fonte](tests/test_multisource.py) demonstra mesmo ID externo/hash em
fontes distintas, proveniência, replay e histórico sem fusão. Fonte não precisa ser
conhecida pelo consumidor. Coletores não acessam SQL. Sem schema novo, outro banco,
framework, LLM, pré-processamento, object storage ou scheduler em S10. P3-01 é implementado posteriormente em S11, abaixo.


## Incremento local S11 — P3-01: preparação

RawDocument → Preprocessor → PreparedDocument, com PreparationService e seleção
explícita de snapshots. O mesmo componente processa PubMed/RSS sem ramificação por
fonte. Texto original e metadata permanecem no banco bruto; derivados/versões em
SQLite separado, conforme ADR-020. Limpeza conservadora e metadata de idioma
estão implementadas; tradução/detecção e análise científica permanecem futuras.
Regras canônicas no [pipeline](docs/06-data-pipeline.md#preparação-implementada--p3-01--s11).
Não há mudança dos status tecnológicos-alvo, migração de raw ou framework adicional.


## Incremento experimental S12 — P4-01: classificação

ClassificationService recupera preparado/bruto pelos ports existentes e verifica
lineage antes de chamar Classifier. O port opera somente sobre PreparedDocument;
RuleBaselineClassifier é determinístico e independente de fonte, query e banco.
ClassificationResult distingue rótulo de abstenção; ExecutionRecord distingue erro.
Corpus/LabeledExample e Evaluation são módulos separados do classificador; schemas
validam referências, evidências, versões e leakage conhecido. Guia PROVISIONAL em
[classification-task-v1.md](docs/classification-task-v1.md); ADR-021.

O cenário C não requer outro banco: resultados em memória/JSON, com IDs/fingerprints
versionados, sem alterar ARIE/1 ou ARIP/1. Não há histórico analítico durável ou
confirmação científica; P4-01 permanece parcial. Nenhum modelo/framework escolhido.

### Fechamento S13

Sem nova camada, banco ou tecnologia. O evaluator v2 distingue completude técnica,
abstenção e falha; mapa opcional de erros é diagnóstico de entradas explícitas,
sem executar classifier. Falhas impedem emissão de métricas sobre subconjunto.
Imutabilidade futura de label_guide_version e semântica versionada de avaliação
estendem ADR-021; contratos de classificação/corpus e classifier permanecem iguais.
P4-01 parcial; guia provisório, sem corpus humano ou avaliação científica.

## Incremento S14 — P4-01B: corpus e anotação offline

[ADR-022](docs/15-decisions.md#adr-022--artefatos-de-anotação-independente-e-histórico-de-corpus)
acrescenta annotation/ separado do classifier e evaluator. PreparedDocument exato
→ CandidateManifest → pacote cego individual → HumanAnnotation → Adjudication
→ bundle versionado de corpus congelado. Import valida dados; decisão continua
humana e preserva originais. Só metadata/refs entram no manifesto, e texto só sai no
export com permissão de redistribuição registrada. Nenhum classificador é anotador.

Persistência por JSON local e criação exclusiva de arquivo, sem banco/repository
novo ou alteração de ARIE/1 e ARIP/1. Não há promoção automática a corpus científico,
geração de split, UI humana A10/P9, estimador de agreement ou experimento. Políticas
e gates científicos no [protocolo](docs/classification-annotation-protocol-v1.md).
P4-01B infraestrutura IMPLEMENTED; P4-01 PARTIALLY IMPLEMENTED. Modelos e P5 futuros.

## Incremento S15 — desenho humano e preparação da calibração

ADR-023 estende annotation/ com RightsRecord, seleção determinística de pool curado,
fechamento de rodada/agreement e ConsensusAdjudication. Fluxo lateral de referência:
raw/prepared exatos + direitos + plano → candidato sem labels → pacotes cegos A/B →
respostas independentes → closure/agreement → consenso humano → grouping/freeze →
futuro split/revisão de leakage. Nenhum classifier produz referência humana.

Manifest v2 preserva leitura v1; wrapper de consenso conserva Adjudication original.
Não há novo serviço distribuído, banco, ACL/UI, dependência ou migração. Sem alteração
de Raw/Prepared/NFC/classifier/evaluator v2. A política e os denominadores são canônicos
no [protocolo](docs/classification-annotation-protocol-v1.md); schemas no
[modelo](docs/09-data-model.md#calibração-direitos-e-consenso--s15). P4 parcial,
ciência não executada; decisões metodológicas não equivalem a aprovação externa.

## Incremento S16 — aquisição governada de candidatos

[ADR-024](docs/15-decisions.md#adr-024--pool-histórico-governado-e-reposição-pré-anotação)
introduz uma aplicação local separada de classificação: configuração versionada →
clientes/parsers existentes → ContentPermission por conteúdo observado → RawDocument
permitido/projeção de referência → preparação NFC comum → HistoricalCandidatePool →
elegibilidade objetiva → sampler S15 → pacotes cegos, somente se houver 60 elegíveis.
`historical_acquisition.py` coordena I/O; `historical_pool.py` define governança,
contratos e cobertura; `historical_cli.py` compõe adapters. Reposição prospectiva
fica em annotation/replacement.py. Não há nova camada distribuída, dependência,
banco ou migração de ARIE/1/ARIP/1. A projeção é identificada como tal e precede a
primeira persistência; não altera snapshots históricos nem inventa texto original.
Pool real parcial não é corpus científico anotado. Contratos/limites no
[modelo](docs/09-data-model.md#pool-histórico--s16); execução em development.md.

## S17 — evidência de elegibilidade antes da seleção

[reaudit/](src/aries/reaudit/__init__.py) acrescenta adapters oficiais PubMed/PMC e
ECDC, contratos privados de auditoria e funil verificável, separados de classificação
e anotação. [ADR-025](docs/15-decisions.md#adr-025--evidência-temporal-direitos-e-quatro-populações)
corrige o gate PubMed para dp/pdat; Raw/Prepared anteriores permanecem imutáveis.
Direitos por artefato precedem armazenamento textual; anotação interna não exige
redistribuição pública. Quatro populações separadas; nenhuma amostra N=60 em S17.
O contrato de auditoria é uma vista nova, não migração ARIE/1/ARIP/1 nem substituição
do sampler histórico. [Método/limites](docs/eligibility-reaudit-v1.md). P4 continua
parcial; modelos/RAG/P5 futuros, sem nova dependência ou infraestrutura.

## S18 — expansão governada e adapter auditado

[ADR-026](docs/15-decisions.md#adr-026--política-por-fonte-e-entrada-auditada-do-sampler)
acrescenta política por fonte + override por artefato e `audited-eligibility-v1`.
Frames S16 → plano prospectivo de expansão → reauditoria/governança antes da
persistência → vista auditada → diagnóstico pelo mesmo sampler. Manifest v3 futuro
liga a vista; leitura v1/v2, agrupamento, quotas e reposição permanecem compatíveis.
Não há seleção real, migração física, nova dependência ou mudança de guia/evaluator.
[Método e contratos](docs/governed-expansion-v1.md). O bloqueio ECDC permanece factual.

## S19 — capacidade histórica sem seleção

[ecdc_capacity](src/aries/ecdc_capacity/__init__.py) separa listagem oficial → ocorrências
→ identidades/metadata → origens de estrato → materialização governada → vista auditada
→ diagnóstico. O overlay adiciona proveniência aos candidatos em memória; não altera
Raw/Prepared, bancos ou evidências S16–S18. Direitos continuam artifact-rights-v2.
[ADR-027 e critérios](docs/ecdc-historical-capacity-v1.md) distinguem suficiência,
insuficiência demonstrada e capacidade não resolvida. Nenhum novo framework, serviço,
modelo ou fluxo de anotação/seleção. Execução factual separada em development.

## S20 — prova de capacidade marginal separada da seleção

[ADR-028](docs/15-decisions.md#adr-028--margens-de-calibração-e-prova-exata-de-viabilidade)
e [calibration_capacity](src/aries/calibration_capacity/__init__.py): vista S19 validada
→ gates/grupos existentes → opções categóricas por componente → solver exato stdlib
→ relatório agregado. A aplicação valida lineage e desenho; o solver só recebe
células e margens, sem texto, label, score ou IDs. Não há manifesto, export ou seleção.

calibration-design-v2 aplica margens simultâneas; contratos e algoritmos históricos
permanecem intactos. Sem mudança em Raw/Prepared/NFC/SQLite, baseline, evaluator ou
stack. [Método e exatidão](docs/calibration-design-v2.md). A seleção futura precisa
contrato compatível e novo checkpoint; prontidão de capacidade não executa ciência.

## Incremento S21 — seleção marginal separada da capacidade

[calibration_selection](src/aries/calibration_selection/__init__.py) consome a vista
S19 e a prova S20 revalidada. Fonte/estrato/chave histórica definem preferência;
[selector.py](src/aries/calibration_selection/selector.py) recebe apenas células e
identidades de componentes e consulta o solver S20 sobre o residual posterior.
Capacidade continua somente prova de existência; não passa a escolher IDs.

Resultado calibration-selection-result-v2 e recibo de execução privados separados.
Verificador independente valida referências/margens/grupos e rejeita qualquer
alternativa anterior omitida que ainda admitisse conclusão. CLI select opt-in,
diagnose agregado e verify offline; nenhuma ponte automática a pacotes/avaliação.
Manifests v1/v2/v3 e suas APIs permanecem legados. Raw/Prepared/NFC/SQLite,
evaluator, dependências e tecnologias-alvo intactos. [Contrato](docs/calibration-selection-v2.md).

## Incremento S22 — consulta interna A/B e gate pré-anotação

[annotation_packages](src/aries/annotation_packages/__init__.py) consome seleção S21
reaberta e vista auditada: projeção permitida → mapping privado + pacotes A/B → recibo
→ verificador independente → readiness técnico. [ADR-030/contrato](docs/annotation-packages-v1.md)
separa consulta interna do export legado com redistribuição. Verificador S21 original
roda sob cópia temporária de suas fontes/configuração com hashes conferidos.
Não modifica seleção, schemas antigos, bancos, NFC, guia, evaluator ou dependências.
Não há UI/ACL, entrega, resposta humana ou passagem automática para ciência.

## Incremento S23 — checkpoint e integração explícita

[ADR-031/contratos](docs/preannotation-checkpoint-and-response-integration-v1.md): annotation/ separa inspeção técnica PENDING,
registro de decisão humana, validação de lote por reviewer e integração persistida.
Pacote S22 → resposta fornecida → mapping privado → HumanAnnotation existente.
PreparedReference vem exclusivamente do mapping; campos científicos são recebidos
e validados, nunca inferidos. Gate APPROVED persistido precede import opt-in;
histórico explícito impede duplicações conhecidas. Não há registry/ACL institucional.
Verificador S22 histórico isolado confere fontes e snapshots documentais sem
regeneração. CandidateManifest, contratos científicos, seleção, banco, dependências
e evaluator permanecem intactos. Engenharia não autoriza uso humano: estado real
PENDING, sem respostas, agreement ou avaliação; P4 parcial/P5 não iniciado.

## Incremento S24 — apresentação independente e gate humano

[ADR-032/método](docs/reviewer-presentation-and-human-governance-v1.md) acrescenta reviewer_presentation/, separado de
seleção, anotação e avaliação. Pacotes v2 permutam apenas apresentações por slot;
mapping S22 v1 e seleção S21 permanecem canônicos. Verificador independente confere
chaves, bijeção e projeção exata; I/O reabre S20–S23 sem regenerar artefatos.
Checkpoint v2 novo permanece PENDING, ligado à rejeição específica de liberação S23
e à governança ainda pendente. Não há autorização, entrega, UI/ACL ou import v2.
Schemas e runtime históricos intactos; nenhuma dependência ou banco novo.

## Incremento S25 — trilha provisória machine-only

[ADR-033/contratos](docs/provisional-machine-labeling-v1.md) acrescenta
provisional_labeling/ separado de annotation/ e do evaluator: S24 verificado →
entradas privadas por passe → futuro executor isolado (ausente) → respostas próprias
+ recibo de geração → import opt-in/verificador → diagnóstico agregado.
Nenhum provider/framework/dependência/banco escolhido. Helpers de I/O/hashes e
EvidenceSpan/Label são reutilizados sem alteração. Histórico src/config é conferido
em snapshots exatos; sem migração ou regeneração de S20–S24. Governança S25 em
registro novo, nunca mutação do checkpoint PENDING. Labels reais NOT CREATED;
HumanAnnotation e fluxo científico intactos. RR-003 continua pendente.

## Incremento S26 — port local e seleção prospectiva

[machine_executor/](src/aries/machine_executor/__init__.py) separa descriptor/configuração,
preflight, port de inferência, proveniência, plano/ranking e I/O. Resposta bruta futura
retorna ao contrato S25; nunca a HumanAnnotation. [ADR-034/método](docs/machine-executor-and-model-selection-v1.md)
fixa política local sem fallback e procedimento antes dos benchmarks. Apenas fixture
de teste implementa o port; nenhum backend/modelo escolhido. Plano concreto futuro
exige candidatos/artefatos/hardware/evidências fixados antes de resultados. Sem alteração
S20–S25, contratos científicos/SQL/dependências. P4 parcial/P5 não iniciado.

## Incremento S27 — adapter técnico e plano concreto

[candidate_provisioning](src/aries/candidate_provisioning/__init__.py) acrescenta
aceitação mínima v2, adapter CPU por subprocesso, profile fixo, plano concreto e
verificador independente. Runtime/pesos ficam privados: llama.cpp b11429 e dois
GGUF oficiais Q4_K_M. Bubblewrap delimita filesystem/processos/rede; somente
runtime, modelo e probe artificial são montados. Port MachineExecutor e src/config
S26 intactos. Adapter atual aceita somente preflight, não corpus ou benchmark.
Driver de benchmark exige tarefa própria; alteração do software congelado exige
nova versão/âncora antes de resultados, sem editar o plano S27. [ADR-035/contrato](docs/machine-executor-candidate-provisioning-v1.md)
separa plano congelado, vencedor e autorização de passes. Sem migração SQL,
mudança de guia, seleção, evaluator, rótulos ou stack de agentes/RAG.

## S28 — driver prospectivo de benchmark local

O ramo [S28/ADR-036](docs/machine-model-benchmark-and-selection-v1.md) acrescenta
`model_benchmark/`: controles/âncora, transporte CPU isolado, driver para os 20 casos
sintéticos e verificador independente. Candidatos/configurações S27 preservados;
nenhuma alteração de Raw/Prepared, SQLite, HumanAnnotation, baseline ou evaluator.
O software novo recebe binding antes de resultados. Sem aresta automática do
benchmark para os 60, passes A/B, liberação humana ou P5.

## S29 — modelo decidido e prontidão separada

[ADR-037/contrato](docs/gpt-oss-20b-execution-and-readiness-v1.md) seleciona gpt-oss-20b por decisão do projeto após
NO_ELIGIBLE_WINNER; não por ranking S28. `initial_model/` implementa adapter no port
MachineExecutor, descriptor S29, renderer Harmony, parser final, transporte isolado
e context gate sem inferência. Não altera Raw/Prepared, S25/S26 ou software congelado.
A/B reais permanecem bloqueados. Política prospectiva permite VM privada controlada,
com IaaS declarado, sem SaaS/fallback. Capacidade local insuficiente no gate;
pesos/preflight/context/binding e ambiente seguem pendentes. OQ-002 resolvida quanto
à escolha. Estado humano/científico e P4/P5 preservados.

## S30 — execução local protegida

[ADR-038/contrato](docs/gpt-oss-local-provisioning-v1.md) acrescenta
`local_readiness/`: aquisição integral verificada → probe artificial sob
systemd/cgroup + bubblewrap → tokenização privada → gates separados → binding
somente se elegível. Perfis exploratórios não substituem o perfil operacional S29.
Runtime histórico, Resource Semantics v2 e contratos científicos preservados; sem
SDK cloud, nova seleção, serviço público ou inferência nos 60. Receita de VM é
parametrizável, sem transferência antes da autorização do ambiente concreto.
Resultados e limites efetivos em [development](docs/development.md#provisionamento-local-protegido--s30).

## Recuperação multiconsulta prospectiva P0-B1-T

[Contrato](docs/multi-query-retrieval-v1.md): estratégia explícita opcional em
S48; o caminho legado continua padrão. A composição `multi_query` reutiliza os nós
S48/S49 e o único construtor StateGraph S42, encoder e índice S48. Possui política,
contexto e verificador próprios, sem substituir a evidência primária. Mudança de
fingerprint corrente exige plano novo; bundles antigos usam código correspondente.
