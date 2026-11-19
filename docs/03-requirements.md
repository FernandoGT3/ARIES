# Requisitos

## Estado após o encerramento da C1-v3 — 17/11/2026

O Protocolo A foi executado sobre o corpus real E23 nas condições C0, C1-v2 e C1-v3
([síntese](s51-protocol-a-results-synthesis-v1.md)); a C1-v3 terminou
`NONE_ELIGIBLE_AND_SATISFACTORY` ([resultados](s51-c1v3-r1-results-v1.md)). A
[A09-P1/P2/P3](a09-consolidation-v1.md) derivou, depois e fora das condições
científicas, avaliações consultivas sobre C0 e C1-v2 selados e as levou ao portal. As
linhas FR-001/003/004/006/007/008/009/012 e RR-003/004/005/006 foram atualizadas para
esse estado. Decisões de 17/11/2026 para o TCC II: sem revisão humana especializada
(H2, limitação declarada) e demonstração de recorrência local controlada (FR-012, D4).
Periodicidade do monitoramento: prevista em geral na arquitetura do TCC I (S1, pp.7–8); a
escolha de segunda, quarta e sexta pela manhã, `America/Sao_Paulo`, horário configurável, foi
informada pelo responsável em 18/11/2026. A frente D4-S implementa esse agendamento em código,
mas não está ativada nem comprovada por disparo real.
Nada disso valida cientificamente a A09, autoriza alertas ou constitui monitoramento
contínuo.

## Checkpoint S50-B local

FR-008 recebe implementação local de feedback operacional autenticado,
versionado e append-only; FR-009 recebe consulta do histórico no detalhe.
Notificações/alertas continuam bloqueados. Isso não conclui RR-005 nem S51.
Atualização em 06/11/2026: publicação `3a8feb1451c124a5f164e8a0618375848993a8dd`
e Quality `42289766113` quality/frontend success confirmados. Participação humana
efetiva e inspeção visual S50-B permanecem pendentes; validação é TEST_ONLY.
[Contrato e limites](s50-b-human-feedback-v1.md).
[S50-A/A09 encerrados tecnicamente](s50-a09-technical-closure.md), UI/UX adiada.

## Integração funcional por lote — alcance offline

[Contrato provisório](functional-batch-offline-v1.md): FR-001/002/003/004/005/006/
007/010/011 e NFR-002/004/005/007/010 recebem composição e regressões com fixtures
no grafo existente. Manifesto, direitos e isolamento falham conservadoramente;
projeção privada é preparatória para S50-A. Não completa cobertura em documentos
reais, validação científica, autenticação ou feedback. S49 v18 preservado, S51
não executado e nenhuma mudança de classificação global dos requisitos.

## Fechamento operacional S49 v5

NFR-002/004/005/007/010 receberam nova evidência de fail-closed e shutdown, mas
FR-003/004/006 não avançaram: o wrapper efêmero falhou no filho antes do transporte,
A05=`EXECUTOR_FAILED` e A06/A08=`SKIPPED`. A exigência prospectiva do entrypoint
versionável bloqueia a mesma classe de erro antes de mutações. RR-003 e avaliação
científica permanecem pendentes.

## Evidência incremental S49

Na sessão v4, FR-003 recebeu uma chamada A05 LIVE e FR-011 recebeu evidência de
contexto efetivamente enviado. A resposta violou NFR-002/004 ao citar identidade
contextual inexistente; foi rejeitada, e FR-004/006 (A06/A08) não executaram.
NFR-005/007/010 confirmaram interrupção e `TERMINATED`. A correção v2 torna a
allowlist explícita no prompt e antes do POST, preservando rejeição estrita no
parser. Sua verificação é offline e não completa FR-003/004/006 ou RR-003 LIVE.

[Contrato S49](s49-generative-convergence-v1.md): FR-003/004/006/011 recebem portas
generativas e validação contextual offline no grafo existente; FR-005/007 preservam
A07 lexical e A09 sem pontuação experimental. FR-010 e NFR-002/004/005/007/010
recebem envelope, grant prospectivo, limites e reabertura. A tentativa LIVE de
24/10 abortou em A05 antes de resposta confirmada, com A06/A08 `SKIPPED` e shutdown
`TERMINATED`; portanto LIVE no grafo e RR-003
científico permanecem pendentes, sem inferir qualidade das fixtures.
A recuperação offline posterior comprova NFR-002/004/005/007/010 no boundary de
processo: importação sem efeitos, target serializável, lifecycle `spawn`/IPC S41,
falhas explícitas, exclusividade e reabertura independente. Essa evidência é
SIMULATED e não completa geração LIVE nem RR-003.

## Evidência incremental S48

[Contrato S48](s48-semantic-rag-v1.md): FR-011 recebe recuperação semântica real
local, com embeddings/FAISS e consumo contextual de engenharia em A05/A06/A08.
Não completa geração aumentada real ou validação científica de FR-011.
FR-003/004/006/007/010, NFR-002/004/005/007/010 recebem evidência adicional de
integração, direitos, identidade, falhas e reabertura. A09 experimental permanece
sem score; alert_authorized=false. RR-003 e gates científicos não são promovidos.

## Alcance implementado S47

[Integração offline S47](s47-offline-integration-v1.md) demonstra os componentes
determinísticos conectados por LangGraph, admissão com direitos por artefato,
lineage, A07 lexical complementar, A09 conservador/encaminhamento sem alerta,
persistência e consulta sem execução de agentes. Verificação de engenharia com
fixtures autorais; requisitos de validação científica, dados reais autorizados,
RAG semântico, autenticação/feedback do portal e operação LIVE não são concluídos
por essa evidência. Os checkpoints abaixo preservam o contexto histórico S45.

## S45 — consolidação offline e checkpoint humano

Preparação do [guia](s45-relevance-guide-checkpoint.md),
[calibração](s45-calibration-readiness.md) e
[consumo contextual](s45-rag-consumption-plan.md). S44 preserva falhas por
etapa e encaminhamentos privados idempotentes, sem outro grafo. Os 60 candidatos
foram reabertos; nenhuma anotação, adjudicação, agreement ou avaliação científica
foi executada. Guia NOT FROZEN; AWAITING_HUMAN_CHECKPOINT.
A publicação dos três commits predecessores foi suspensa ao reproduzir uma falha
S44; correções S45 ficam locais para revisão e nova autorização de publicação.
S41 LIVE histórico preservado; nenhuma operação cloud nova.

FR-003/FR-004/FR-006/FR-007, NFR-002/004/005/007 e RR-002/007 avançam no alcance de engenharia; RR-003 científico continua pendente. P4 parcial e P5 não iniciado.


## Alcance técnico S42-M

FR-002/003/004/006/007/010 e NFR-001/002/004/005/006/007/010 recebem integração
offline por [grafo funcional](functional-multiagent-graph-v1.md), preservando o
alcance parcial dos componentes. Recuperação lexical FAISS autoral não conclui
FR-005/A07, geração RAG, validação humana ou requisitos de avaliação científica.
Sem novos critérios de classificação, aquisição, LLM, cloud ou notificações.

## Alcance técnico S42-P

NFR-005/006/007/008/009 recebem [controle operacional](gcp-operational-control-v1.md)
com identidade, limites, direitos/autorização S41, watchdog local independente e
confirmação administrativa de stop. Testes offline e leitura real de estado;
ensaio operacional pendente, LIVE NOT AUTHORIZED. Não conclui classificação,
avaliação científica, P4/P5 ou prontidão cloud apenas pela existência do código.
Lacunas abaixo em S41 registram seu fechamento anterior.

## Alcance técnico S41-P

FR-003/010, NFR-001/002/004/005/006/007/008/009/010 e RR-002/006 receberam
[integração prospectiva e supervisão](prospective-live-supervision-v1.md) em extensão
independente. O piloto posterior verificou três inferências LIVE contratuais sobre
fixtures autorais e encerramento `TERMINATED`; não alterou o evaluator ou os
critérios científicos. FR-003 permanece parcial e RR-003, comparação científica
RR-006, P4 e P5 não são concluídos por esse smoke test.

## Alcance prospectivo da avaliação S44

RR-003/004/005/006/007, FR-003/004/006/007/008 e NFR-002/004/008 recebem
[protocolo científico](scientific-evaluation-protocol-v1.md), metadata suplementar
e gate determinístico sobre o evaluator v2. Estrutura e testes não equivalem a
dataset, anotação, agreement, freeze, gold, split ou resultado científico.

## Alcance técnico S39-P

FR-003/010, NFR-001/002/004/005/006/007/008/010 e RR-002/006 recebem
[comparação experimental por snapshot exato](experimental-classifier-comparison-v1.md),
com métodos registrados, resultados/falhas independentes, direitos e reabertura.
Somente engenharia sintética; RR-003 e comparação científica RR-006 permanecem
pendentes. Não amplia corpus, P4, P5 científico ou autorização live.
[Verificação S39-P](development.md#comparação-experimental-prospectiva--s39-p).

## Alcance técnico S38-P

FR-009 recebe extensão consultiva local para resultados históricos S35 e
prospectivos S37-P. NFR-002/004/006/007 cobertos por identidade/versão, testes,
revalidação de direitos e transporte somente em loopback.
[Contrato](functional-demo-integration-v1.md). Não implementa entrega operacional,
autenticação institucional, avaliação científica ou autorização de alertas.

IDs e prioridades foram atribuídos nesta consolidação. As tabelas registram o escopo completo dos requisitos; a entrega documental e o subconjunto de fundação abaixo já têm evidência, sem implicar conclusão integral dos requisitos. P0/P1/P2 estão definidos em [00-context-sources.md](00-context-sources.md). “Established concept” registra suporte no TCC. “Required by current task” registra regra explicitamente solicitada agora. Os objetivos AO-01–AO-05 estão em [01-project-overview.md](01-project-overview.md).

Critérios detalhados de aceitação pertencem ao [roadmap](14-roadmap.md) e à [avaliação](10-evaluation.md). Os targets classificatórios foram decididos em S15; S17 fecha a política de IC prospectiva. Não há SLOs gerais aprovados.

## Functional Requirements

| ID | Descrição | Justificativa | Prioridade | Status | Origem |
|---|---|---|---|---|---|
| FR-001 | Ingerir notícias, registros científicos e publicações oficiais com origem identificada. | Cobrir o escopo informacional sem perder procedência. | P0 | Parcialmente Implemented: PubMed em P2-01 e RSS 2.0 em P2-02, sob demanda e, para RSS, no ciclo D4 (replay); o corpus real E23 foi selecionado por referência (S51-A), sem evidência de aquisição pelos coletores; demais integrações Planned | S1 pp.4–7; S9/S10; AO-03 |
| FR-002 | Limpar, deduplicar, padronizar e tratar tradução dos textos quando necessário. | Reduzir ruído e heterogeneidade preservando o original. | P0 | Parcialmente Implemented em P3-01; limpeza conservadora, replay e metadata de idioma; tradução/detecção futuras | S1 pp.7,10; S11; AO-03/AO-04 |
| FR-003 | Classificar relevância para o recorte AMR/One Health. | Priorizar análise do conteúdo pertinente. | P0 | Implemented em engenharia: baseline S12 e A05 LLM (S41, S49 v18); executado sobre os 23 documentos reais do E23 nas condições C0 e C1-v2 (S51); concordância descritiva, sem gold; validação científica pendente | S1 pp.5,7; S12/S41/S49; AO-04 |
| FR-004 | Extrair entidades e eventos candidatos com evidência textual. | Representar patógeno, doença, lugar, data e evento sem inventar fatos. | P0 | Implemented em engenharia: regras S32 e A06 LLM (S49); executado no E23 (C0, C1-v2, C1-v3); qualidade LLM baixa segundo avaliação automatizada exploratória (C1-v3 `NONE_ELIGIBLE_AND_SATISFACTORY`); sem gold nem avaliação humana | S1 pp.5,7; S32-P/S49/ADR-039; AO-04 |
| FR-005 | Normalizar entidades preservando a menção original e ambiguidades. | Associar variantes sem apagar evidência. | P1 | Parcialmente Implemented em S47: vocabulário lexical local, referências preservadas; cobertura biomédica e validação científica pendentes | S1 p.7; S47; AO-04 |
| FR-006 | Gerar resumos rastreáveis e qualificados. | Apoiar leitura e avaliação dos documentos. | P1 | Implemented em engenharia: baseline S33 e A08 extrativo LLM (S49); executado no E23 (C0, C1-v2, C1-v3); utilidade julgada só por avaliador automatizado exploratório; sem avaliação humana | S1 pp.5,7; S33-P/S49; AO-04/AO-05 |
| FR-007 | Propor prioridade usando fonte, localização, patógeno e impacto One Health. | Organizar candidatos à atenção de pesquisadores. | P1 | Parcialmente Implemented: baseline S34, encaminhamento S47 e A09-P1/P2/P3 (contrato consultivo, derivação offline sobre C0 e C1-v2 selados do E23, 46 avaliações, 11 scores C0 iguais a 1, nenhum score generativo, fila no portal; reabertura restaurada pela ponte estrita após o PR #12); evidência funcional, sem validação científica; calibração e política operacional Open | S1 p.5; S34-P/S47; AO-05 |
| FR-008 | Validar/revisar resultados e permitir feedback humano. | Reduzir erros, sobretudo em alertas relevantes para saúde. | P0 | Parcialmente Implemented: contratos/pacotes privados de anotação e feedback autenticado append-only S50-B (TEST_ONLY); sem participação humana real; no TCC II, ausência de revisão humana declarada como limitação (decisão H2, 17/11/2026) | S1 pp.7,10; S2/S17–S25; AO-05 |
| FR-009 | Apresentar resultados e notificar itens elegíveis com histórico. | Disponibilizar informação útil aos públicos previstos. | P1 | Parcialmente Implemented: portal read-only local (S38, S50-A, S51 com C0, C1-v2 e C1-v3 do E23 fila consultiva A09-P3 e URL original no detalhe; demonstração D3 verificada no navegador); notificação Planned e alertas bloqueados (`alert_authorized=false`) | S1 Figura 1, p.11; S39-UI–S41-UI; AO-05 |
| FR-010 | Persistir documentos/metadados, resultados, evidências e histórico de processamento. | Permitir auditoria e reprocessamento. | P0 | Parcialmente Implemented: documentos brutos/preparados e resultados/execuções JSON experimentais S31-P; persistência analítica de produção Planned | S1 pp.8,11; S2; S31-P; AO-02/AO-05 |
| FR-011 | Permitir recuperação semântica de contexto para tarefas de análise. | Fundamentar resultados quando RAG trouxer benefício verificável. | P1 | Parcialmente Implemented: embeddings/FAISS S48 e contexto consumido no S49 v18; benefício causal não avaliado | S1 pp.7–9; S48/S49; AO-04 |
| FR-012 | Agendar tarefas e controlar reprocessamentos. | Coordenar coletas e dependências de execução. | P0 | Parcialmente Implemented: ciclo de monitoramento D4 em LangGraph (coleta RSS por replay, ingestão idempotente, análise determinística pelo grafo S42-M, livro de análises, repetição limitada por comando local; ADR-053), verificado offline e em demonstração de dois ciclos sobre fixture autoral. É **demonstração de recorrência local controlada**, não agendamento autônomo permanente: sem agendador externo, processo residente nem monitoramento contínuo; reprocessamento idempotente com semântica de ao menos uma vez após falha. **Parcialmente atendido por recorrência local supervisionada.** Frequência: segunda, quarta e sexta às 08:00, `America/Sao_Paulo` (periodicidade geral do TCC I; dias e horário informados e aprovados pelo responsável em 18/11/2026; horário configurável no perfil). [Homologação supervisionada](tcc2-d4s-homologation-runbook-v1.md) preparada, não executada. [D4-S](tcc2-d4-monitoring-cycle-proposal-v1.md#13-d4-s--agendamento-do-monitoramento) **implementada em código e testada com relógio simulado** (`extensions/d4_scheduling/`: slots, trava, diário, recuperação do slot mais recente, modelos `systemd --user`), **não ativada nem comprovada por disparo real**; FR-012 não é dado como integralmente atendido antes dessa evidência. Coleta real automática não autorizada; monitoramento contínuo em produção fora do escopo | S1 pp.7–8; AO-02/AO-03 |
| FR-013 | Representar atualizações, correções e vínculos entre relatos do mesmo evento. | Evitar duplicação e preservar evolução da evidência. | P2 | Proposed / Planned | Detalhamento desta consolidação; S4 parcial; AO-04/AO-05 |

## Non-Functional Requirements

| ID | Descrição | Justificativa | Prioridade | Status | Origem |
|---|---|---|---|---|---|
| NFR-001 | Separar coleta, preparação, análise e persistência por contratos. | Permitir testes e substituições locais. | P0 | Established concept; contratos Proposed | S1 pp.7,10; S2; AO-02 |
| NFR-002 | Rastrear resultado até fonte, trecho, versão e execução. | Tornar classificações e alertas verificáveis. | P0 | Required by current task / Planned | S1 p.11; S2; AO-05 |
| NFR-003 | Repetir ingestão/tarefa sem multiplicar a mesma entidade ou entrega. | Suportar retries e retomadas. | P0 | Implemented no replay documental local; demais entregas Planned | S2 solicita idempotência; regra detalhada aqui; AO-03 |
| NFR-004 | Registrar versões de modelos, prompts, dados e configuração. | Reproduzir e comparar experimentos. | P0 | Parcialmente Implemented: recibos experimentais versionam snapshots, modelo, runtime, prompt/configuração e resultados; protocolo científico pendente | S2; S37/S41; AO-05 |
| NFR-005 | Tratar falhas com estado explícito e retries limitados. | Impedir perda silenciosa e ciclos infinitos. | P0 | Proposed / Planned | S1 p.10; S2; AO-02 |
| NFR-006 | Manter segredos fora do código e limitar acesso aos dados. | Evitar exposição em repositório, logs e integrações. | P0 | Required by current task / Planned | S2; AO-02 |
| NFR-007 | Respeitar condições de coleta, uso, retenção e redistribuição. | Viabilizar uso responsável das fontes. | P0 | Proposed / Planned; condições Open | S2/S4; AO-03 |
| NFR-008 | Validar saídas de IA e permitir abstenção/revisão. | Não converter erro de geração em informação científica. | P0 | Required by current task / Planned | S1 p.10; S2; AO-04/AO-05 |
| NFR-009 | Observar execuções, atrasos, erros e custos sem expor conteúdo sensível. | Diagnosticar comportamento e viabilidade. | P1 | Proposed / Planned | S2; AO-02/AO-05 |
| NFR-010 | Manter adaptadores substituíveis e dependências registradas. | Evitar acoplamento prematuro a fornecedores. | P1 | Proposed / Planned | S2; AO-02 |

## Research Requirements

| ID | Descrição | Justificativa | Prioridade | Status | Origem |
|---|---|---|---|---|---|
| RR-001 | Manter revisão bibliográfica verificável e limites da evidência. | Fundamentar o problema sem inventar referências. | P0 | Established concept; documentação disponível | S1 pp.2–4,13; AO-01 |
| RR-002 | Distinguir resultados conceituais de implementação e avaliação empírica. | Representar corretamente TCC I e continuidade no TCC II. | P0 | Required; satisfeito nesta base documental | S1 pp.6,11; S2/S3; AO-02 |
| RR-003 | Avaliar classificação com conjunto de referência explicitado. | Medir qualidade de triagem. | P0 | Protocolo/evaluator Prepared; corpus humano adjudicado NOT PERFORMED; Protocolo A exploratório no E23 executado sem gold ([síntese](s51-protocol-a-results-synthesis-v1.md)) | S1 p.5; S13/S15/S44; AO-05 |
| RR-004 | Avaliar clareza e qualidade/factualidade dos resumos. | Verificar utilidade sem perda de suporte. | P1 | Rubrica automatizada aplicada no Q-v2 (exploratória, `EXPLORATORY_AUTOMATED_JUDGE_NOT_GOLD`); avaliação humana NOT PERFORMED | S1 p.5; S44; AO-05 |
| RR-005 | Avaliar pertinência dos alertas e obter feedback de especialistas quando possível. | Aproximar o protótipo das necessidades do ARIES. | P1 | Participação de especialistas NOT PERFORMED; declarada como limitação do TCC II (decisão H2, 17/11/2026); alertas bloqueados | S1 p.5; S44; AO-05 |
| RR-006 | Comparar baseline, LLM e RAG quando aplicável, com controle de versões e dados. | Medir contribuição de cada técnica sem presumir benefício. | P1 | Baseline × LLM comparados de forma exploratória no E23 (C0, C1-v2, C1-v3), sem gold; RAG não comparado | Esta consolidação a partir de S2; S44; AO-04/AO-05 |
| RR-007 | Definir corpus, rotulagem, partições e prevenção de vazamento. | Tornar avaliação interpretável e reproduzível. | P0 | Desenho DECIDED S15/S20; seleção S21 IMPLEMENTED; corpus anotado/partições Planned | S2; S15/S20/S21; AO-05 |

## Open Requirements

| ID | Descrição | Justificativa | Prioridade | Status | Origem |
|---|---|---|---|---|---|
| OR-001 | Definir fontes, idiomas, geografia, período e recorte AMR do piloto. | O escopo amplo não é contrato de teste. | P0 | CLOSED para recorte S15 (OQ-001/011); amostra S21 N=60 criada/verificada, anotação não executada | Lacuna S1; AO-02/AO-03 |
| OR-002 | Definir volume, latência, disponibilidade e orçamento alvo. | Dimensionar solução e custo. | P1 | Metas classificatórias CLOSED S15/OQ-014; volume/latência/orçamento operacionais OPEN | Lacuna S1; AO-02/AO-05 |
| OR-003 | Definir rótulos de relevância, política de prioridade e aprovação de alertas. | Evitar decisões de domínio implícitas. | P0 | Relevância CLOSED S15/OQ-008; alertas OPEN/OQ-009 | Lacuna S1; AO-04/AO-05 |
| OR-004 | Definir responsáveis, acesso, retenção, uso e licença dos dados/código. | Estabelecer governança do protótipo. | P0 | Revisores/política do estudo CLOSED S15/OQ-012/021; direitos individuais/operacionais e licença código OPEN/OQ-017 | Lacuna S1/S2; AO-02 |
| OR-005 | Escolher ambiente, deployment e canais de apresentação/notificação. | Tornar operação executável. | P1 | Open — OQ-015/OQ-016 | Lacuna S1; AO-02 |
| OR-006 | Definir ontologia e regras de normalização, eventos e evidência. | Evitar equivalências incorretas. | P0 | Ontologia/eventos OPEN/OQ-010; OQ-008 fecha apenas relevância S15 | Lacuna S1/S4; AO-04 |
| OR-007 | Escolher stack mínima e contratos de persistência/orquestração/modelos. | Permitir primeiro incremento verificável. | P0 | Foundation CLOSED; modelo inicial DECIDED S29; demais tecnologias candidatas OPEN | Alternativas S1; AO-02 |

## Alterações

Não renumerar IDs publicados. Uma decisão posterior pode substituir um requisito; registrar motivo, referência e novo status. Atualizar a [matriz](traceability.md), o item do roadmap e o ADR correspondente no mesmo conjunto de alterações.

## Alcance histórico implementado em S7 — P1-01 parcial

| Requisitos | Evidência e limite |
|---|---|
| NFR-001/010; OR-007 | Contratos Python em memória independentes de SDK; venv/unittest e ausência de dependências externas registrados. Stack completa e adaptadores ainda abertos. |
| NFR-002/004 | Texto, fonte, IDs/versão, datas e hash preservados; versões de schema/componente/configuração no registro local. Sem rastreabilidade ponta a ponta ou modelos. |
| NFR-005/009 | Falhas locais explícitas, registro JSON com correlação e duração; sem retries, monitoramento ou histórico persistido. |
| RR-002 | Status documental atualizado conforme arquivos e 15 testes efetivamente executados. Sem resultado científico. |

No registro S7, FR-001/010/012 receberam contratos preparatórios, sem implementação; S8 amplia FR-010 conforme abaixo.
Em S7, NFR-003 permaneceu Planned: validação/hash não demonstravam idempotência de persistência. Demais requisitos mantêm o alcance/status conceitual das tabelas.
Arquivos, testes e objetivos estão na [matriz](traceability.md); comandos em
[development.md](development.md) e decisão em ADR-014.

## Alcance histórico — S8 / P1-01 COMPLETED

FR-010 está implementado para snapshots de RawDocument, identidade/fingerprint e
histórico de coletas em SQLite LOCAL/DEV. Não abrange resultados analíticos,
execuções duráveis ou alertas. NFR-003 tem replay idempotente local demonstrado;
NFR-001/002/004/005/009/010 têm contratos, provenance, estados/contadores e adapters
verificados no alcance Foundation. RR-002 distingue teste de engenharia de resultado
científico. OR-007 encerra decisões da fundação, preservando candidatos e OPEN futuros.

Fonte PubMed inicial e arquitetura multi-fonte estão CONFIRMED; consulta/recorte e
acesso/uso continuam em P2-01 (OR-001/004). FR-001/002–009/011/012 não foram
implementados. Arquivos/testes/objetivos: [matriz](traceability.md); ADR-015/016.

<a id="alcance-atual--s9--p2-01"></a>

## Alcance histórico — S9 / P2-01

FR-001 parcialmente implementado: consulta PubMed configurável, XML bibliográfico,
lotes e RawDocument. FR-010 mantém snapshots/coletas locais. NFR-001–007/009/010
possuem evidência no [collector, aplicação e testes](traceability.md#evidência-s9--p2-01).
Baseline de qualidade satisfaz o alcance de engenharia de OR-007. RR-002 distingue
127 testes offline de validação live e científica. P2-01 COMPLETED com smoke real separado e replay verificado. OR-001/OQ-011 continuam abertos para estratégia científica;
OQ-013 encerra o acesso técnico PubMed; OR-004/OQ-021 mantêm governança de dados aberta.
FR-002–009/011/012 permanecem Planned. Não houve processamento analítico.


## Alcance histórico — S10 / P2-02

FR-001 parcialmente implementado para PubMed e RSS 2.0 configurável (ECDC no smoke);
FR-010 reutiliza schema local. NFR-001/010: mesmo port/aplicação demonstrados por
[teste multi-fonte](../tests/test_multisource.py). NFR-002/003/004: GUID/URL com fonte,
proveniência, replay/observações e snapshots históricos; hash não une fontes.
NFR-005/006/009: falhas explícitas, XML limitado, HTTP sanitizado/retry limitado e
registros por fonte. NFR-007/OR-004: condições ECDC conferidas, OQ-013 técnico CLOSED,
OQ-021 governança OPEN. RR-002: engenharia/live não demonstram validade científica.
FR-002–009/011/012 continuam Planned; P3-01 não implementado. Evidência completa na
[matriz](traceability.md#evidência-s10--p2-02).


## Alcance histórico — S11 / P3-01

FR-002 parcial: limpeza conservadora, versão preparada, idioma declarado e replay
idempotente; tradução/detecção ficam FUTURE. FR-010 inclui persistência de derivados.
NFR-001/010: fronteiras próprias independentes de fonte/banco/modelo; NFR-002/004:
referência exata, fingerprints e versões de transformação/configuração/runtime;
NFR-003: deduplicação documental existente e replay da preparação, sem merge por hash;
NFR-005/006/009: estados/erros/contadores, lote parcial e recibos sem corpo ou segredos.
RR-002: testes de engenharia não são validação científica. FR-003–009/011/012 continuam
Planned; decisões OQ-011/OQ-021 e ontologia/modelos não são encerradas. Evidência na
[matriz](traceability.md#evidência-s11--p3-01).


## Alcance histórico — S12 / P4-01 parcial

FR-003 parcial: tarefa/guia experimentais, contratos e baseline determinístico com
abstenção explícita. NFR-001/010: classifier/corpus/evaluation separados; NFR-002/004:
referência exata, evidências por offset e versões; NFR-005/008/009: saída validada,
erro separado de irrelevância, ExecutionRecord/contadores. RR-003/007 têm infraestrutura
métrica/protocolo/validator de corpus, mas **não** corpus científico ou experimento.
RR-002 distingue 365 testes de software de avaliação científica NOT PERFORMED.
OR-001/003/004 continuam abertos no alcance científico/governança. FR-004–009/011/012
não foram implementados. [Evidência](traceability.md#evidência-s12--p4-01-parcial).

## Alcance S14 — P4-01B

FR-003 continua parcial. RR-007 ganha infraestrutura de manifesto candidato,
anotações independentes, import/export cego e adjudicação com preservação de originais;
RR-003/006 continuam sem experimento científico. NFR-001/002/004/005/006/007/010
possuem contratos, fingerprints, validação de rodada e guard de export por permissão
registrada, sem comprovar direitos automaticamente. RR-002 mantém taxonomia/guia
provisórios e ciência pendente. OR-001/003/004 e OQs científicas não foram encerrados.
[Protocolo](classification-annotation-protocol-v1.md), ADR-022 e
[rastreabilidade](traceability.md#evidência-s14--p4-01b) delimitam evidência e AO-02/AO-05.

## Alcance atual — S15 / P4-01B

Registro histórico do estado em S15; não substitui a evidência S21 abaixo.

FR-003 permanece parcial: desenho humano decidido, sem avaliação científica.
RR-003/007 e OR-001/003/004 recebem recorte, fronteira, revisores/consenso, amostragem,
gate e metas prospectivas em [protocolo](classification-annotation-protocol-v1.md).
NFR-002/004/005: sampler determinístico, referências exatas, direitos por artefato,
closure/agreement e preservação de originais; NFR-006/007: export por allowlist e
reference_only sem redistribuição permitida. Testes em test_scientific_calibration.py;
[validação](development.md#calibração-científica--s15). RR-002 exige distinguir
engenharia de ciência: corpus real NOT CREATED, sem anotações/experimento. As seções
S7–S14 preservam alcance e decisões daquele momento; ADR-023 registra a evolução.

## Alcance atual — S16 / P4-01B

Registro histórico do estado em S16; não substitui a evidência S21 abaixo.

FR-001/002 e NFR-002/004/005: aquisição histórica limitada com clientes existentes,
projeção governada, preparação e pool exato; filtros de fonte/idioma/publicação sem
inferência de relevância. OR-004/NFR-006/007: direitos por item e anotação separada
de redistribuição, bloqueio antes de copiar texto não autorizado. FR-003/RR-003/007:
seleção S15 e reposição pré-anotação, sem modificar classifier ou produzir referência
humana. RR-002: execução real de 250 referências, 0 elegíveis; bloqueio factual,
sem avaliação científica. Testes em test_historical_acquisition.py e evidência em
[development.md](development.md#aquisição-histórica--s16); AO-02/AO-03/AO-05.

## Evidência S17 — reauditoria do pool

FR-001/002 e NFR-002/004/005: todos os 250 registros S16 têm auditoria temporal
reproduzível; datas preservadas e gate PubMed dp/pdat corrigido por ADR-025.
OR-004/NFR-006/007: licenças oficiais por artefato, permissões separadas e unknown
reference_only. RR-003/007/AO-05: funil operacional 251 materializados/27 elegíveis,
sem labels ou avaliação científica. FR-003 continua parcial; RR-002 não confunde
contagens de engenharia com desempenho. Quotas, baseline e evaluator v2 preservados.
[Método, testes e limitações](eligibility-reaudit-v1.md).

## Evidência S18 — expansão e integração auditada

FR-001/002/003 e NFR-002/004/005/006/007: materialização determinística de IDs já
descobertos, política por fonte com exceções por artefato, linhagem validada até o
sampler e diagnóstico de quotas sem selecionar. RR-003/007: elegibilidade operacional
separada de labels/avaliação; `relevance-ci-v1` DECIDED / PRE-SPECIFIED preservado.
[Implementação e limites](governed-expansion-v1.md), [execução](development.md#expansão-governada--s18).
Não fecha P4-01 nem demonstra qualidade classificatória/cobertura epidemiológica.

## Evidência S19 — capacidade histórica oficial

FR-002 e NFR-002/004/005/007: listagens/recibos, filtros e cursores verificados,
deduplicação antes da materialização, direitos por artefato e replay. RR-007/AO-03/AO-05:
capacidade medida pelo sampler preservado, sem seleção/label. [Método e limites](ecdc-historical-capacity-v1.md).
Não altera requisitos nem conclui RR-003, P4-01 ou validação científica.

## Evidência S20 — viabilidade marginal prospectiva

FR-003/RR-007 e NFR-002/004/005: desenho v2 aprovado por ADR-028, prova exata sobre
vista/grupos auditados e diagnóstico sem amostra. As oito células são composição,
com margens simultâneas 36/24 e 21/18/15/6; demais gates preservados. RR-002/003 e
NFR-007: dados privados, nenhuma anotação ou métrica científica; FEASIBLE não conclui
P4. [Método/contratos](calibration-design-v2.md),
[testes](../tests/test_calibration_capacity.py); P4-01B, AO-03/AO-05.

## Evidência S21 — seleção verificável da calibração

FR-003 parcial/RR-007, NFR-002/004/005/006/007: seleção marginal, ranking preservado,
look-ahead exato, opt-in e referências privadas com direitos/lineage revalidados.
[ADR-029/método](calibration-selection-v2.md), [testes](../tests/test_calibration_selection.py).
P4-01B/AO-03/AO-05: 60 documentos selecionados não satisfazem avaliação RR-003 nem
concluem P4. RR-002 distingue capacidade, seleção, pacotes e anotação; últimos dois
continuam pendentes. Sem alteração de requisitos científicos ou metas.

## Evidência S22 — pacotes internos auditáveis

FR-003/RR-007, NFR-002/004/005/006/007 e AO-02/AO-05: integração explícita da seleção
S21 em pacotes internos A/B com mapping privado, direitos e projeção revalidados,
verificação independente e replay. [Contrato/limites](annotation-packages-v1.md),
[testes sintéticos](../tests/test_annotation_packages.py). RR-002 distingue preparação
de primeiro uso humano; não conclui RR-003 nem P4 e não implementa FR-008 operacional.

## Evidência S23 — autorização separada da engenharia

FR-003/RR-007 e NFR-002/004/005/006/007: gate versionado, lineage verificável,
ponte explícita S22→HumanAnnotation e import privado com histórico/opt-in.
RR-002: prontidão, decisão humana, anotação e integração são estados separados.
[ADR-031/contratos](preannotation-checkpoint-and-response-integration-v1.md), [testes](../tests/test_preannotation.py).
P4-01B, AO-02/AO-05; não satisfaz RR-003 científico nem FR-008 operacional.
Nenhuma alteração de metas/labels ou declaração de avaliação real.

## Evidência S24 — ordem de apresentação e governança

FR-003/RR-007; NFR-002/004/005/006/007: pacotes v2 preservam membership e conteúdo,
com ordens distintas verificadas independentemente, lineage, replay e privacidade.
RR-002 separa rejeição da configuração, engenharia e liberação humana. Clarificação
prospectiva da apresentação, sem novo requisito científico ou meta retrospectiva.
[ADR-032](reviewer-presentation-and-human-governance-v1.md), [testes](../tests/test_reviewer_presentation.py); P4-01B,
AO-02/AO-05. RR-003 continua pendente; nenhuma avaliação humana realizada.

## Evidência S25 — desenvolvimento sem referência humana fictícia

FR-003 parcial, RR-002/007, NFR-002/004/005/006/007; P4-01, AO-02/AO-04/AO-05:
[contratos machine-only](provisional-machine-labeling-v1.md),
[testes sintéticos](../tests/test_provisional_labeling.py). Projeção exata, provenance,
verificação privada e rejeição de promoção para HumanAnnotation/gold. Não satisfaz
RR-003 científico, não mede relevância real nem autoriza FR-008 operacional.

## Evidência técnica S26 — seleção prospectiva do executor

[ADR-034/contrato](machine-executor-and-model-selection-v1.md) atende ao subconjunto
NFR-001/002/004/005/006/008/010 e OR-007: port agnóstico, provenance, gates locais,
falhas explícitas e verificação offline. Prepara FR-003/RR-006 sem executar modelo
real, RR-003 ou alterar rótulos. Testes sintéticos não encerram requisitos científicos.

## Evidência técnica S28 — execução controlada

FR-003/RR-006 permanecem parciais; NFR-001/002/004/005/006/008/010 e OR-007
são exercitados por driver stdlib, isolamento, proveniência, âncora e verificador
independente. [Método/ADR-036](machine-model-benchmark-and-selection-v1.md),
[testes offline](../tests/test_model_benchmark.py) e
[evidências](development.md#benchmark-local-prospectivo--s28).
Nenhum resultado do benchmark sintético satisfaz RR-003 científico ou libera FR-008.

## S29 — decisão do modelo e gates de prontidão

NFR-001/010 e OR-007: adapter e modelo inicial; NFR-002/004/005/006: proveniência, falhas explícitas e privacidade. FR-003 permanece parcial; testes de engenharia não satisfazem RR-003 científico. Gates sem PASS real permanecem bloqueados. OQ-002 resolvida somente quanto ao modelo inicial; P4 parcial.
[Contrato e limites S29](gpt-oss-20b-execution-and-readiness-v1.md).

## Alcance técnico S30 — prontidão protegida

NFR-002/004/005/006/008/009/010 e OR-007 recebem aquisição verificável, perfis
prospectivos, limites de recursos, validação final e reabertura privada;
FR-003 continua parcial, sem classificação dos 60 ou evidência científica RR-003.
[Contrato S30](gpt-oss-local-provisioning-v1.md),
[resultados observados](development.md#provisionamento-local-protegido--s30).

## Alcance técnico S37-P — seleção prospectiva funcional

FR-002/003/004/006/007/010, NFR-001/002/003/004/005/006/007/008/010 e RR-007
recebem seleção sobre admissão verificável, plano privado, composição serial dos
componentes existentes, falhas explícitas, lineage, replay e consulta sem análise.
[Contrato](functional-prospective-selection-v1.md), [testes](../tests/test_s37_p.py).
Fatia funcional experimental; não conclui requisitos científicos, RR-003, FR-008,
A07, P4 ou P5. Nenhuma inferência nova, aquisição ou autorização humana.

## Alcance técnico S37-GCP — Classifier experimental

FR-003/A05 e NFR-001/002/004/005/006/007/008/009/010 recebem adaptador isolado,
transporte privado, prompt/parser e evidência literal versionados, sem substituir
baseline S12 ou promover RR-003 científico. [Contrato](experimental-gcp-classifier-v1.md)
e [testes](../tests/test_s37_gcp.py): v1 VERIFIED OFFLINE, live com três rejeições.
[S37-GCP.1/v2](experimental-gcp-classifier-v2.md) acrescenta formato field/quote e
localização literal única: VERIFIED OFFLINE / LIVE EXECUTED / CONTRACT VALIDATION
PASSED nos três casos da [sessão v2](development.md#revalidação-live-controlada-v2--s37-gcp1); somente inputs
sintéticos autorizados, sem corpus, anotação, avaliação, alertas ou P5.

## Complemento S43-M — integração contextual offline

FR-003/004/006 e NFR de rastreabilidade, modularidade e reprodutibilidade
recebem integração contextual offline S43-M. FR-007 permanece baseline;
prioridade experimental BLOCKED. Os testes comprovam engenharia, não concluem
requisitos científicos, A07 ou P5.
[Contrato e limites](contextual-multiagent-offline-v1.md).
