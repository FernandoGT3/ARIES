# Roadmap

## TCC II — plano de conclusão após a C1-v3, 17/11/2026

A C1-v3 foi encerrada sob o E1 v1 com `NONE_ELIGIBLE_AND_SATISFACTORY`
([resultados](s51-c1v3-r1-results-v1.md)); não há r2 nem novo experimento LLM
planejado. O responsável aprovou a sequência abaixo, com foco em demonstrar o ARIES
como protótipo de monitoramento coerente com o TCC I. Cada etapa de implementação,
execução e publicação mantém autorização própria. A priorização consultiva e a fila
no portal já foram entregues pela [A09-P1/P2/P3](a09-consolidation-v1.md) (PR #11), e a
vista da C1-v3 no portal pelo PR #12.

| Ordem | Atividade | Requisitos | Estado |
| --- | --- | --- | --- |
| 1 | A2 — requisitos e rastreabilidade atualizados | RR-002 | Preparado localmente |
| 1 | A1 — [síntese do Protocolo A](s51-protocol-a-results-synthesis-v1.md) | RR-003/004/006; AO-04/05 | Preparado localmente |
| — | D1 — A09 consultiva offline sobre resultados selados | FR-007 | Realizado pela A09-P1/P2: C0 e C1-v2 do E23, 46 avaliações, registro `1bdbe092…` |
| 2 | D2 — portal | FR-009 | Fila A09 (P3), vista C1-v3 e URL original no detalhe (D3-F1) realizadas. A regressão de reabertura A09-P2 causada pelo PR #12 foi corrigida pela ponte estrita (`321e00e`, local) |
| 3 | D3 — [demonstração reprodutível](tcc2-d3-demonstration-v1.md) e verificações visuais | FR-009; NFR-002 | Verificada no navegador (desktop e mobile); Orca `NOT_PERFORMED`; detalhe redigido coberto só por testes |
| 4 | D4 — [ciclo de monitoramento em LangGraph](tcc2-d4-monitoring-cycle-proposal-v1.md) (ADR-053): replay RSS, ingestão idempotente, subgrafo S42-M, livro de análises, ciclos limitados por comando local | FR-001; FR-012; AO-03 | Implementado e verificado offline; demonstração de recorrência local controlada (dois ciclos, repetida em 18/11 após correção da ordem de persistência); auditoria pré-commit feita |
| 4a | D4-S — [agendamento do monitoramento](tcc2-d4-monitoring-cycle-proposal-v1.md#13-d4-s--agendamento-do-monitoramento): segunda, quarta e sexta pela manhã, `America/Sao_Paulo`, horário configurável; uma execução D4 independente por disparo, estado compartilhado, trava, diário de agendamento, recuperação após desligamento; `systemd timer` de usuário recomendado | FR-012; AO-03 | Implementado em código (`extensions/d4_scheduling/`, ADR-054) e testado com relógio simulado; unidades geradas e verificadas, **não instaladas nem ativadas**; calendário 08:00 aprovado (18/11); [homologação](tcc2-d4s-homologation-runbook-v1.md) preparada para sexta 20/11 08:00, pendente de autorização |
| — | A09-P4 — derivação consultiva sobre a C1-v3 | FR-007 | Frente distinta, não autorizada |
| 5 | A4 — redação final | — | Planejado |

**Decisão H2:** sem revisão humana especializada no TCC II; a ausência é limitação
metodológica declarada e o avaliador automatizado não substitui especialistas.
**Fora do escopo:** monitoramento contínuo, notificações, C1-v4, benefício do RAG,
deploy, PostgreSQL e Protocolo B; ficam como trabalhos futuros.

## A09 — marco funcional P1/P2/P3 consolidado, 16/11/2026

[Consolidação](a09-consolidation-v1.md): contrato, avaliações derivadas e fila consultiva
verificados como evidência técnica, não validação científica. A ordem de revisão não foi
demonstrada superior (C0 com 11 scores iguais a 1; C1-v2 sem score). Pendências separadas:
Orca, S50-B, rótulo "S34" e teste S49 de porta fixa. A09-P4 aguarda a C1-v3 selada.

## A09-P3 — fila consultiva no portal, 16/11/2026

[Documento](a09-p3-consultative-queue-v1.md): visão "Priorização consultiva · A09" em
Experimentos, consumindo a saída A09-P2 sem rederivação, com direitos correntes a cada
consulta, áreas de revisão, pendência técnica e sem indicação, e navegação para o detalhe
S51. Verificada offline sobre a saída real. Pendências: ligação com S50-B, suíte integral
(porta 8080) e A09-P4 (C1-v3 após artefatos selados).

## A09-P2 — avaliações consultivas derivadas de C0/C1-v2, 16/11/2026

[Documento](a09-p2-derived-assessments-v1.md): C0 e C1-v2 selados reabertos só por
leitura viram 46 avaliações consultivas independentes com persistência privada,
reabertura, rederivação e índice. Onze assessments S34 novos para C0 elegível; C1-v2
sem score. Execução real offline no E23 concluída; regressão integral ainda pendente
(porta 8080). Próximo: A09-P3, fila e portal sobre o índice, com direitos correntes.

## A09-P1 — contrato e política consultiva, 16/11/2026

Frente independente da C1-v3, na branch `feat/a09-consultative-e23`.
[Contrato](a09-p1-consultative-contract-v1.md): avaliação consultiva versionada que
preserva o score S34 legítimo, encaminha extrações generativas sem score e distingue
abstenção, irrelevância, incompletude, falha e não observação. Implementada e
verificada offline com fixtures autorais; P8-01 continua parcial e OQ-009 aberta.
Decisão proposta para A09-P2: assessments S34 novos e independentes sobre resultados
C0 elegíveis e autorizados, com o priorizador existente; P1 segue só consumindo
assessments canônicos e resultados generativos seguem sem score S34.
Próximos incrementos: A09-P2 (avaliações derivadas de C0/C1-v2 persistidos),
A09-P3 (fila e portal) e A09-P4 (C1-v3 após artefatos selados). Avaliação científica
`NOT_PERFORMED`; nenhum alerta.

## S51-B C1-v2 encerrada nos 23 documentos, 13/11/2026

Pacote `r16-r23-v2` concluído (ranks 16–23), sem reconciliação; o rank 23 foi
repetido uma vez após aborto antes do claim por falha de SSH. Lote `COMPLETE`, com
produtor inalterado ([registro](s51-b-c1-pack-pilot-ranks3-5-v1.md#pacote-r16-r23-v2-1213112026)).
Gatilho R2 disparado (A06 rejeitado em 5 de 10 envios nos ranks 5–23); na
[revisão R2](s51-b-c1-c1v2-r2-review-v1.md), o responsável decidiu encerrar a C1-v2
sem mudança (opção A). Resultados consolidados no
[encerramento](s51-b-c1-c1v2-closure-v1.md). Etapas offline feitas em paralelo:
[F0](s51-b-c1-c1v2-f0-request-reconstruction-v1.md) (12/12 requisições com falha
reconstruídas exatamente), [comparação C0 × C1-v2](s51-b-c0-c1v2-comparison-v1.md)
(A05 concorda em 16 de 17 pares decididos; concordância, não acurácia) e
[protocolo Q](s51-b-c1-c1v2-q-review-protocol-v1.md), agora pronto para congelamento e
com extensão A05 opcional. As análises são reproduzidas por
`scripts/s51_c1v2_offline_analysis.py`, e o F1–F4 tem desenho mínimo dentro dos
limites S41/S49 atuais. Próximo, cada um com autorização própria: revisão Q e
diagnóstico F1–F4. A revisão Q também tem uma trilha automatizada pelo Claude Code
([protocolo](s51-b-c1-c1v2-q-judge-protocol-v1.md)): 32 julgamentos selados e
revelados, com [síntese e errata](s51-b-c1-c1v2-q-judge-results-v1.md); frente Q
encerrada. O [executor F1](s51-b-c1-c1v2-f1-diagnostic-executor-v1.md) foi implementado
e verificado offline em pacote próprio (ADR-051), sem VM nem inferência. Próximo, cada
um com autorização própria: F2 (leitura limpa, decisão diagnóstica e montagem), F3
(4 sessões de 3 chamadas) e F4 (análise offline). F3 e F4 foram concluídos em 13/11:
as 11 rejeições se reproduzem com o mesmo motivo e o rank 2 foi observado pela primeira
vez ([resultados e backlog Q+F](s51-b-c1-c1v2-f4-diagnosis-results-v1.md)). Uma condição
versionada para A06/A08 (C1-v3) depende de decisão própria, com o E23 como conjunto de
desenvolvimento e documentos independentes para generalização.

**C1-v3, 14/11/2026.** Planejamento encerrado:

- [pré-registro E1](s51-c1v3-preregistration-e1-v1.md) congelado (SHA-256 `dcd3087d2a3b…`);
- [ADR-052](15-decisions.md#adr-052--produtor-c1-v3-em-pacote-próprio-com-fases-a06a08-e-variantes-de-validação) aceita;
- [discussão E0](s51-c1v3-design-proposal-v1.md) preservada.

O E23 é o conjunto principal de desenvolvimento; documentos independentes são
complementares e opcionais.

Próximo: E2, implementação offline do produtor e da análise, com autorização própria.
Depois virão o protocolo Q-v2 com o estágio A (E4) e as fases LIVE P·r1 e A08-iso (E5),
cada uma com orçamento e autorização próprios.

### Registro anterior: rank 16 pendente, 12/11/2026

Pacote `r8-r15-v1` concluído (ranks 8–15), sem reconciliação; lote `RESUMABLE` no
rank 16 ([registro](s51-b-c1-pack-pilot-ranks3-5-v1.md#pacote-r8-r15-v1-12112026)).
Gatilho R4 disparado (A08 rejeitado em 5 de 5 envios nos ranks 5–15); a
[revisão R4](s51-b-c1-c1v2-r4-review-v1.md) decidiu concluir a C1-v2 sem mudança.
Próximo: pacote `r16-r23-v1`, com autorizações próprias. Diagnóstico F/Q depois do
rank 23, fora das métricas primárias.

### Registro anterior: rank 8 pendente, 12/11/2026

Pacote `r5-r7-v1` concluído (ranks 5–7), sem reconciliação; a espera pelas operações
GCE antes do finalizador atuou em duas sessões. Nenhum gatilho R1–R5. Próximo: pacotes
`r8-r15-v1` e `r16-r23-v1`, de 8 documentos cada
([plano](s51-b-c1-pack-pilot-ranks3-5-v1.md#plano-dos-pacotes-ranks-823-histórico)).

### Registro anterior: rank 5 pendente, 12/11/2026

Piloto do pacote de sessões (ranks 3–5): rank 3 concluído, rank 4 selado com A06
`INVALID_RESPONSE` e reconciliado após finalização parcial; prevenção da corrida em
`74158f7`; lote `RESUMABLE` no rank 5 ([registro](s51-b-c1-pack-pilot-ranks3-5-v1.md)).
Próximo: pacote dos ranks 5–7, sem Recovery A, para confirmar a prevenção em LIVE;
depois, pacotes maiores com os gatilhos R1–R5
([revisão do A06](s51-b-c1-c1v2-extraction-quality-review-v1.md)). Diagnóstico
complementar (conjuntos F e Q) só após o rank 23, fora das métricas primárias.

### Registro anterior: rank 3 pendente, 12/11/2026

Rank 1 concluído ([sessão](s51-b-c1-c1v2-rank1-session-v1.md)); rank 2
(`s51v2-sci-006`) preservado como A05 `OPERATIONAL_ERROR` sem chamada ao modelo,
sem retry. A fronteira da tentativa foi corrigida no driver em `6906c88`
([contrato](s51-b-c1-gcp-live-resumability-v1.md#entrypoint-versionado-por-documento-validado-offline-test_only)):
a observação remota saiu da janela entre `TRANSPORT_STARTED` e o POST. Continuam
abertos o consumo conservador de A06/A08 quando a observação anterior ao claim
falha e o bloqueio do lote se a verificação de runtime do produtor falhar antes do
claim. Rank 2 registrado em [sessões do rank 2](s51-b-c1-c1v2-rank2-sessions-v1.md).
Próximo: Recovery A do residual 00:45Z e piloto do pacote de sessões para os
ranks 3–5 ([plano](s51-b-c1-pack-pilot-ranks3-5-v1.md)).

Pacote de sessões pré-autorizadas (ADR-050, [contrato](s51-b-c1-session-pack-v1.md)):
uma decisão humana para N sessões, uma VM por documento e limpeza do scheduling
da própria sessão; produtor e manifesto C1-v2 inalterados; verificado offline, não
executado LIVE. Reutilizar a VM entre documentos exigiria uma condição C1-v3
([viabilidade](s51-b-c1-batching-feasibility-v1.md)) e fica para o modo operacional
([avaliação](s51-b-c1-operational-scheduling-batching-review-v1.md)).

## S51-B C1-v1 encerrada / C1-v2 implementada, 11/11/2026

A primeira sessão LIVE (rank 1) encerrou com shutdown confirmado e A05
`INVALID_RESPONSE` por contradição de formato no prompt; o lote C1-v1 permanece
tecnicamente `RESUMABLE`, mas foi encerrado cientificamente após o rank 1
([RCA](s51-b-c1-rank1-a05-rca-v1.md)). A condição revisada C1-v2 (A05 com S37-v2
direto) foi implementada e validada offline, ainda sem execução
([revisão](s51-b-c1-c1v2-protocol-revision-v1.md)). O registro abaixo é histórico.

## S51-B C1 — construção encerrada offline, 11/11/2026

Desde `3868119`, a C1 ganhou o adaptador GCP privado, a retomada documental, as
sessões GCP LIVE por documento (`a9db863`) e o entrypoint operacional que compõe
S41/S42/S43/S49. A [revisão arquitetural](s51-b-c1-architecture-review-v1.md)
consolidou o conjunto, corrigiu defeitos e listou as pendências. Próximo passo:
preparação operacional e autorizações da sessão do rank 1; a C1 continua não
executada e sem avaliação científica.

## S51-A v2 concluído / S51-B C0 executada localmente, 07/11/2026

O S51-A v2 foi tecnicamente concluído com o corpus real E23 congelado e reaberto
em pacote privado. O corpus lógico
`67009260c71c8417f5ab971d4efdcc8dc6e5c8dd33df623db46cf57b9f0f7c89`
contém 23 documentos: 3 NEWS, 10 SCIENTIFIC_ARTICLE e 10
OFFICIAL_COMMUNICATION. A composição foi obtida pela seleção determinística
S15/S21, com grupos, inventários, isolamento, direitos e aprovação específica de
freeze documentados. O corpus e os pacotes anteriores permanecem imutáveis. O
freeze encerra a preparação técnica do E23; não constitui validação científica.

O primeiro incremento S51-B implementa localmente um adaptador experimental que
consome os PreparedDocuments congelados e reutiliza os componentes determinísticos
existentes. Na condição C0 `RULE_BASELINE`, 23 documentos foram processados: A05
teve 18 `SUCCEEDED` e 5 `ABSTAINED` (11 relevantes, 7 irrelevantes e 5
abstenções); A06 teve 11 `SUCCEEDED` e 12 `SKIPPED`; A08 teve 11 `SUCCEEDED` e
12 `SKIPPED`. Foram persistidas 86 menções, zero eventos candidatos e 33 spans de
resumo, com zero erros, retries ou fallbacks. Esses denominadores são resultados
operacionais, sem gold independente, accuracy, precision, recall, F1 ou validação
epidemiológica. O código e os resultados seguem locais, sem publicação Git/CI.

A condição C1 `gpt-oss-20b` não foi executada. O preflight exato contou 44.502
tokens de entrada nos 23 payloads A05. A06 e A08 dependem do upstream efetivo e
exigem nova contagem antes de cada chamada. O teto conservador proposto é
1.504.726 tokens de entrada mais 70.656 de reserva de saída, total 1.575.382;
isso não autoriza consumo. Runtime, tokenizador, modelo e template foram
conferidos, mas não havia listener em `127.0.0.1:8080`; a resposta sintética de
loopback não comprova inferência. `PROCESS_LOCAL_LLM` permanece não autorizado.
RAG, embeddings, indexação e GCP não foram executados. A primeira comparação
continua C0 determinística versus C1 LLM local sem RAG; eventual condição RAG
exige desenho e autorização próprios. Os checkpoints abaixo são históricos.

## S51-A v2 — meta prospectiva revisada, 06/11/2026

A v1 foi publicada em `46c149bb78c2a5a0db765715d8a25d5c5fcef0c8`, Quality
`42317609247` aprovado. A [política v2](s51-a-protocol-a-v2.md) implementa localmente
3 NEWS/10 artigos/10 comunicados, total condicional 23, preservando v1 e S15/S21.
Os 79 registros de pesquisa não são admitidos; grupos NEWS, direitos e isolamento
permanecem pendentes. Sem seleção real, freeze ou S51-B; ablação 4/estrato não
se aplica à v2 e exige decisão própria. O checkpoint seguinte preserva a v1.

## S51-A — preparação metodológica local, 06/11/2026

[Instrumentos e contratos prospectivos](s51-a-protocol-a-v1.md) reutilizam seleção,
identidade, direitos, isolamento e persistência. Testes sintéticos não constituem
os 30 documentos reais. S51-A permanece PARTIAL: protocolo/corpus NOT_FROZEN,
corpus NOT_CONSTITUTED e avaliação NOT_PERFORMED. Próximo gate: decisões de
fontes/janela/língua/seed e direitos; aquisição/preparação/freeze em tarefa própria.
S51-B depende de corpus e execução autorizados; B confirmatório permanece condicional.

## Retificação S50-B — publicação confirmada, 06/11/2026

O checkpoint seguinte descreve o estado anterior ao push. S50-B está publicado
em `3a8feb1451c124a5f164e8a0618375848993a8dd`, parent
`7971392683112619a01a5d40bd8f84e5d3b769d6`, com
[Quality 42289766113](https://github.com/FernandoGT3/ARIES/actions/runs/42289766113)
quality/frontend completed/success. Estado: TECHNICALLY_IMPLEMENTED / PUBLISHED /
CI_VERIFIED / TEST_ONLY_VALIDATED / VISUAL_REVIEW_PENDING. Este adendo prevalece
somente sobre a pendência Git/CI; não declara participação humana real, avaliação
científica ou aceite UI/UX integral. Nenhuma operação institucional foi implantada.

## Checkpoint — S50-A/A09 encerrados; S50-B implementado localmente

[Encerramento](s50-a09-technical-closure.md): escopo técnico/desktop demonstrado,
avaliação científica NOT_PERFORMED e cinco checks UI/UX DEFERRED/NOT_VERIFIED.
Não bloqueiam frentes independentes; não autorizam aceite visual integral.
Phase 9/P9-01 recebe o [incremento S50-B](s50-b-human-feedback-v1.md): revisão
operacional autenticada localmente, persistência e histórico corretivo, sem
reanálise automática. Revisão Git/CI e inspeção visual S50-B continuam pendentes.
Monitoramento temporal e S51-A/B seguem próprios; nenhuma nova arquitetura,
inferência ou permissão de dados reais é inferida. Checkpoints abaixo preservados.

## Incremento local — A09 consultivo explicável

A apresentação S50-A consolida elegibilidade, razões, política, referências
permitidas e revisão humana indicada, sem executar o priorizador nas consultas.
S34 e a escala ordinal permanecem preservados; extrações experimentais recebem
score nulo. Casos S34 isolados não ampliam a admissão dos lotes experimentais.
O S50-A publicado e seu hotfix têm aceite desktop relatado pelo operador;
detalhe redigido, troca de origem, mobile e teclado seguem pendentes.
[Extensão consultiva](s50-a-read-only-presentation-v1.md#a09--explicabilidade-consultiva-prospectiva).
Próximos trabalhos independentes: revisão/publicação desta extensão, feedback
humano autenticado S50-B e avaliação metodológica S51. Nenhum deles é concluído
pela exibição do A09; não há alerta automático ou risco calibrado.

## Checkpoint anterior — S50-A publicado / aceite desktop observado

O adaptador `s50-a-presentation-v1` reabre lotes funcionais e prospectivos pelos
validadores de origem e fornece overview/detalhe read-only ao portal React. A
implementação publicada e seu hotfix preservam S35/S37, direitos de exibição,
redação e RAG somente por
referências e A09 consultivo com `alert_authorized=false`. Testes usam fixtures
autorais; não houve novo processamento, inferência ou GCP. Base
`ca0ff8d327c97e8e1fd6159428cd2b9199036755` e hotfix
`46a1a83f16816634648838f19d2962b747a04e2d` foram publicados com Quality
aprovado. O aceite desktop foi observado; quatro verificações manuais permanecem.
[Contrato S50-A](s50-a-read-only-presentation-v1.md). S50-B permanece independente.

## Marco anterior — P0-B2 v8 encerrado / retomada funcional do TCC II

A sessão autoral P0-B2 v8 concluiu A05/A06/A08 LIVE no mesmo grafo com três
chamadas, 11.745 tokens, persistência/reabertura e shutdown verificados. A
Recovery A v2 consumida removeu o scheduling expirado e confirmou VM
`TERMINATED`, zero operações, baseline limpa e firewall preservado. Este é um
marco governado posterior; S49 v18 permanece a primeira convergência generativa
comprovada. Avaliação científica continua `NOT_PERFORMED`.

O [fechamento P0-B2 v8](p0-b2-v8-technical-closure.md) atualiza a matriz funcional.
Prioridade após a revisão de S50-A: consolidação funcional própria do A09
consultivo, S50-B append-only, monitoramento temporal local, constituição S51-A e
somente então S51-B. A exibição S50-A não conclui a integração consultiva, a
validação dos critérios nem a calibração científica do A09. Essas
frentes não exigem nova sessão LIVE para começar e preservam direitos, StateGraph,
RAG, parsers e históricos existentes.

## P0-A — capacidade prospectiva implementada localmente

[Contrato](prospective-batch-v1.md): admissão/preparação em duas fases, índice e
manifesto SIMULATED vinculados a decisões independentes, sem alterar a v1.
Próximo gate é P0-B: direitos, seleção, inventários e aprovações efetivas antes
de qualquer documento real. Não habilita LIVE, portal, feedback ou avaliação.
S50-A/B e S51-A/B permanecem próprios; sem S52 ou nova operação GCP.

## Frente provisória — integração funcional por lote offline

[Contrato](functional-batch-offline-v1.md): primeira etapa implementa manifesto,
isolamento, runner SIMULATED e projeção read-only com fixtures. O lote real de
seis documentos continua sem admissão ou execução autorizada. Nenhum S52 foi
atribuído. S50-A consulta e S50-B feedback autenticado permanecem próprios;
S51-A preparação e S51-B execução exploratória dependem de seus gates e autorização.
O piloto técnico não consome os 30 documentos S51 nem os 60 de calibração.
Próximo checkpoint: revisar entradas/direitos/inventários/grupos/índice e decidir
separadamente a implementação necessária à admissão real; esta API a bloqueia.

## Marco atual — S49 v18 e transição científica

**S49 LIVE CONVERGENCE VERIFIED para uma entrada autoral.** A05/A06/A08 SUCCEEDED,
três checkpoints e grafo COMPLETE reabertos, 9.251 tokens e VM TERMINATED.
[Evidências e limites](s49-v18-technical-closure.md). Isso encerra o gate técnico
de convergência do S49, não a avaliação científica, A09 ou o sistema inteiro.
Scheduling residual permanece; Recovery A exige aprovação independente.

Próximos marcos: Protocolo A independente, manifesto e direitos de avaliação,
integração do menor lote real e consulta pelo portal. O Protocolo B preserva guia,
calibração A/B e referência humana, mas é condicional e não bloqueia A.
[Proposta pós-v18](scientific-evaluation-post-v18-proposal.md):
30 documentos novos em três estratos, sujeitos a aprovação, separados dos 60 de
calibração. S50 portal/feedback continua próprio; S51/Protocolo A não executado,
Protocolo B condicional. Sem freeze, promoção A09 ou métricas científicas.

A [auditoria funcional](s49-post-v18-functional-completeness-audit.md) identifica
como principal lacuna a união governada dos componentes existentes sobre documentos
reais autorizados. Portal e A09 são parciais; feedback autenticado continua
incremento posterior. O roadmap mínimo preserva o StateGraph, FAISS e persistência
existentes, sem duplicar pipeline ou condicionar o TCC indefinidamente a especialistas.

Os checkpoints e a continuidade S46→S51 abaixo registram a evolução histórica;
suas pendências de novas tentativas S49 não substituem o fechamento v18 acima.

S49 pós-v13 — **AUTHORIZATION CONTRACT VERIFIED OFFLINE / LIVE NOT AUTHORIZED**.
A referência do Shutdown Plan é opaca e imutável; a v13 falhou porque o recibo
manual transformou seu sufixo. O comparador literal foi preservado. Recibos
prospectivos agora copiam a referência do plano e o bundle efetivo é validado
antes de cloud ou consumo. V13 segue encerrada, VM `TERMINATED`, zero gerações.
Próximo gate: eventual dossiê v14 independente com fingerprint novo, readback
somente leitura e autorização B própria; janela ainda não definida. A09 e ciência
permanecem pendentes. [RCA](s49-authorization-contract-rca.md).

S49 v13 — **READY_FOR_B_REVIEW / LIVE NOT EXECUTED**. A v12 foi preservada e
substituída apenas prospectivamente por dossiê privado independente para
27/10/2026 às 17:30 BRT. Readback somente leitura confirmou VM `TERMINATED`,
zero operações e baseline limpa. A projeção mantém STOP lógico 18:01, GCE/
watchdog/S41 18:06 e teto 18:10 BRT, com reservas de 300 s e 240 s. Preflight
TEST ONLY e regressões passaram com zero mutações/gerações. Próximo gate:
autorização B explícita vinculada aos hashes v13 enquanto a janela absoluta
permanecer admissível; atrasos não deslocam os marcos. A09 e avaliação científica
permanecem pendentes.

S49 v12 — **READY_FOR_B_REVIEW / LIVE NOT EXECUTED**. A recuperação A pós-v11
foi concluída e consumida; novo readback confirmou VM `TERMINATED`, zero operações
e baseline administrativa limpa. Dossiê privado independente propõe 27/10/2026
às 19:30 BRT, mantendo 40 min, três chamadas condicionais e US$ 1. A projeção
adota 240 s entre GCE STOP e teto, preservando os 300 s S41 entre STOP lógico e
GCE STOP. DNS/HTTPS/admin passaram em amostra limitada; preflight TEST ONLY e
regressões instrumentadas passaram. Próximo gate: aprovação B explícita dos hashes
v12; sem ela não há scheduling, START, SSH/IAP ou A05/A06/A08. Convergência LIVE,
A09 e avaliação científica permanecem não comprovadas.

Checkpoint de confiabilidade pós-v11: [revisão operacional](s49-operational-reliability-review.md)
com amostra de conectividade aceitável para revisão A e VM TERMINATED observada
em 27/10 às 18:23 UTC. Scheduling consumido permanece; Recovery Plan preparado,
aprovação A pendente. Reserva GCE de 240 s recomendada e compatível offline,
sem adoção em planos. Próximo gate: recuperação explicitamente autorizada;
somente depois preparar v12 com nova janela/aprovação B. Nenhuma LIVE ou ciência
promovida. Os checkpoints seguintes preservam estados históricos.

Checkpoint pós-v8: correção temporal e exclusividade verificadas offline no
entrypoint existente; ausência comprovada de START não vira sucesso LIVE nem
falha fictícia de shutdown. Recibo v8 preservado, VM TERMINATED por readback e
scheduling consumido de 26/10 às 15:08:30Z ainda requer recuperação autorizada.
Próximo gate: nova proposta, fingerprints e aprovações independentes A/B.
A05/A06/A08 válidos LIVE, A09 e avaliação científica não foram promovidos.
[Evidências e limites](s49-final-readiness-audit.md). Os registros abaixo são
históricos e não autorizam reutilização de v6/v7/v8.

Revalidação pós-v5: o entrypoint versionado foi exercitado de ponta a ponta
offline, incluindo supervisor/spawn, três nós, parser, persistência e falhas.
Runtime preservado; [auditoria](s49-final-readiness-audit.md) distingue fronteiras
TEST ONLY de inferência real. Dossiê v6 preparado para revisão, sem autorização
efetiva ou nova mutação cloud. Próximo gate: aprovações independentes de recuperação
e sessão, seguidas de preflight real. A05/A06/A08 LIVE válidos continuam pendentes.

S49 v5 — **ABORTED / GRAPH_INCOMPLETE / VM TERMINATED**: o envelope operacional
passou até readiness autenticada, mas um wrapper efêmero foi reimportado pelo
`spawn`; A05 falhou antes do transporte e A06/A08 ficaram `SKIPPED`. O gate
prospectivo exige o entrypoint versionável antes de qualquer mutação. Integração
de engenharia pode ser publicada como parcial; convergência LIVE continua pendente.

## Continuidade S46 → S47–S51

[S47](s47-offline-integration-v1.md): integração offline implementada, A07 lexical
limitado e A09 compatível/encaminhamento, demonstrados com fixtures autorais e
consulta sem reprocessamento. Dados reais PENDING — RIGHTS/INPUTS NOT VERIFIED.
Publicação é comprovada pelo recibo externo do SHA/Quality correspondente. S45-F
já integra a baseline; estados S45 abaixo são históricos.

[S48](s48-semantic-rag-v1.md): RAG semântico **PUBLISHED / CI VERIFIED**,
embeddings reais e consumo contextual SIMULATED. Commit
`1a339819383fab8bb90aa1146a2faec5859112ae`; Quality 40048511800 success, jobs
Python/frontend aprovados. Isso não demonstra geração LIVE nem benefício científico.
S49: [convergência generativa](s49-generative-convergence-v1.md) integrada e
verificada offline. A recuperação interna eliminou a reimportação operacional do
v3. A sessão v4 então comprovou A05 LIVE, contexto enviado e shutdown, mas a saída
foi rejeitada porque o modelo devolveu uma referência fora da allowlist; A06/A08
ficaram `SKIPPED`. A correção prospectiva adiciona allowlist explícita ao prompt e
gate pré-POST, mantendo o parser estrito. Worker `spawn`, HTTP loopback, rota
A05/A06/A08, interrupções e reabertura passaram offline. A sessão v4 não é
revalidada; outra execução exige novos fingerprints, plano e autorizações. Estado:
**S49 CONTEXT REFERENCE FIX VERIFIED OFFLINE / READY FOR NEW LIVE AUTHORIZATION**.
S43-P está operacionalmente resolvido e S41 LIVE isolado está comprovado; os
bloqueios SSH de 20/10 abaixo são históricos. Próximo marco: preparar sob demanda
uma nova sessão S49, sem reutilizar artefatos consumidos;
S50 portal/feedback; S51 avaliação exploratória Protocolo A. Autorização
metodológica A não substitui direitos individuais ou autorização operacional.
B permanece condicional. Não promover P4/P5, freeze, calibração humana ou A09
científico a partir desta integração de engenharia.

### Entrega interna S49 — recuperação do worker e referência contextual

| Gate | Evidência | Estado |
| --- | --- | --- |
| Correção operacional | Bootstrap não executa no import | PASS |
| Bootstrap | Guarda `__main__`, target/argumentos serializáveis | PASS |
| Supervisor | `spawn`, Pipe, timeout/cancelamento e exclusividade S41 | PASS |
| Integração offline | A05/A06/A08 em três filhos SIMULATED; A07/A09 preservados | PASS |
| Regressão | Casos direcionados, negativos e suíte local aplicável | PASS |
| Documentação | Contrato, histórico, roadmap e rastreabilidade sincronizados | PASS |
| Referência v2 | Allowlist explícita; desconhecida/divergente/duplicada/ausente rejeitada | PASS offline |
| HTTP real offline | `LiveExecutor` → `spawn` → `HttpTransport` loopback → parser | PASS offline |
| Prontidão LIVE | Novo plano pode ser preparado; nenhuma aprovação implícita | PASS |

Demonstração com documentos reais autorizados permanece marco de conclusão
funcional do TCC II; nenhuma admissão real é inferida da demo autoral S48.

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


## Estado e leitura

### S41-P — piloto LIVE concluído / validação científica pendente

**LIVE PILOT COMPLETE / VERIFIED; A09 REAL INFERENCE EVIDENCE VERIFIED /
SCIENTIFIC VALIDATION PENDING.** A sessão de 22/10/2026 reutilizou S41/S42/S43,
adapter/parser S37-v2 e exatamente os três snapshots sintéticos autorais. Produziu
três `ClassificationResult` válidos (`relevant`, `irrelevant`, `relevant`), com
três chamadas, zero retry, fallback ou erro operacional. Modelo, runtime,
parâmetros, evidências e tokens foram reabertos nos recibos privados.

As inferências somaram 115,747 s em 401,312 s de workflow. Os 285,565 s restantes
são envelope operacional agregado; a janela observada entre loading 503 e readiness
200 foi 65,601 s e não deve ser generalizada como todo o carregamento. STOP confirmou
`TERMINATED`; o scheduling consumido `20:53:30Z`/STOP permanece configurado. A
execução não cria ground truth nem métricas. Próximo incremento: integrar o
classificador contratual ao LangGraph offline e preparar corpus/protocolo de
avaliação antes de qualquer afirmação científica.

### S44-M — integração incremental no LangGraph

**INTEGRATED OFFLINE / LIVE IN LANGGRAPH NOT EXECUTED.** A interface `Classifier`
agora substitui o nó de classificação da topologia S42 por override, usando
adapter/parser S37-v2 nos testes e somente transporte simulado. Relevantes seguem
às etapas históricas S32/S33/S34; irrelevantes, abstenções e falhas param com estado
explícito. O retrieval FAISS não é consumido pelo classificador. Próximo passo:
protocolo/dataset científico e avaliadores determinísticos; eventual LangGraph LIVE
exige conexão control-plane própria e nova autorização.

### Avaliação científica — protocolo preparado

**PREPARED / VERIFIED OFFLINE; NOT PERFORMED.** O protocolo v1 reutiliza os
contratos humanos e o evaluator v2, define metadata suplementar, controle de
vazamento, rubricas e métricas por responsabilidade. O gate determinístico evita
placares sem referência. Próximo marco científico permanece o checkpoint humano do
guia e a rodada de calibração A/B; corpus adjudicado, agreement, freeze, gold,
splits e avaliação continuam pendentes.

### S43-P — preparação do piloto operacional (checkpoint histórico)

**WATCHDOG TEMPORAL CONTRACT CORRECTED; CONCRETE PREFLIGHT VERIFIED OFFLINE;
CLOUD REVALIDATION AND LIVE PENDING.**
[Contrato e sequência](s43-p-independent-shutdown-and-rehearsal-v1.md): prazo
administrativo absoluto `terminationTime`/STOP, timer guest de 55 minutos e
atestação, guardas de concorrência/rollback e ensaio S42 sem geração estão
implementados e verificados offline. Na primeira tentativa histórica de 2026-10-21,
o scheduling GCE foi aplicado e reaberto realmente; a manutenção abortou em STAGING
antes de SSH por colisão de nome de recibo privado imutável. A VM retornou a
TERMINATED, zero geração; naquele momento o timer guest não foi implantado e o
ensaio não foi executado.

A tentativa de 2026-10-22 às 10h45 BRT recuperou o scheduling e aplicou o novo
prazo, mas falhou antes de `START_INTENT` porque o watchdog recebeu 390 s entre o
STOP principal e o teto, acima de seu limite de 300 s. A VM permaneceu
`TERMINATED`; zero start, SSH, HTTP e geração. A correção offline mantém o STOP
principal em `planned_stop`, projeta o watchdog em `terminationTime` até o teto
(90 s no caso observado) e valida o lease exato duas vezes antes de
`set-scheduling`. O mesmo construtor serve ao ensaio e à manutenção. Próxima
operação depende de publicação/Quality e nova recuperação, dossiê e autorizações.

Uma manutenção posterior, sob novos hashes e autorizações, realizou a transição
explícita para `terminationTime=14:18:30Z`/STOP, confirmou a proteção em
`TERMINATED` e consumiu uma única inicialização. Ao alcançar `RUNNING`, o guard
falhou fechado com `TERMINATION_TIMESTAMP_MISMATCH` antes de SSH. O payload bruto
não foi preservado, logo o registro não distingue campo ausente de valor divergente.
STOP confirmou novamente `TERMINATED` em 172,999 s; zero SSH, zero geração e nenhuma
unidade guest instalada. O scheduling da sessão permaneceu configurado.

O NO-GO pré-start posterior comprovou que `MaintenancePort` ainda não possuía
implementação operacional concreta. A lacuna foi fechada em
`extensions/s43_p/operational.py`: o entrypoint dry-run por padrão conecta o
orquestrador a GCloud, guard administrativo, watchdog, SSH/IAP, transferência
estruturada, instalador guest, sonda e STOP. O fluxo completo passou offline com
fronteiras simuladas; isso ainda não prova implantação guest ou operação cloud.

Uma sessão posterior sobre o commit local `ded1abc`, com novo dossiê privado,
executou o adaptador real uma única vez. Scheduling/readback, watchdog,
`START_INTENT`, `RUNNING`, timestamp derivado, SSH/IAP, instalação/atestação do
timer e STOP foram comprovados. A terceira tentativa SSH limitada ficou pronta
após dois estados transitórios; foram 28 eventos, zero falhas, zero geração e
`TERMINATED` confirmado também por readback independente. O scheduling absoluto
da sessão permanece configurado. Essa manutenção não é o ensaio independente e
não autoriza o piloto LIVE.

Diagnóstico posterior comprovou que o guard lia `terminationTimestamp` na raiz,
enquanto o schema oficial o publica em
`resourceStatus.scheduling.terminationTimestamp`. A correção usa o caminho oficial,
aceita RFC 3339 equivalente e separa ausência, invalidez e divergência. Somente
ausência admite nova observação no orçamento existente, antes de SSH; demais erros
falham imediatamente. Essa proteção está verificada apenas offline. O payload bruto
histórico não existe, portanto eventual atraso de propagação não foi demonstrado.

O defeito de polling foi corrigido em `extensions/s43_p/maintenance.py`: eventos
sequenciais exclusivos substituem o nome fixo, retomada deriva a próxima sequência,
concorrência e duplicidade falham explicitamente e a mesma sessão não pode iniciar
duas vezes. O scheduling expirado possui transição própria: plano/hash e aprovação
para limpar, readback TERMINATED sem proteção e somente então aplicação/readback de
novo prazo sob outra aprovação. A execução concreta já instalou/atestou o timer e
voltou a `TERMINATED`. Próximo checkpoint: sessão própria de ensaio sem geração,
sem reutilizar autorizações consumidas. Só depois cabe avaliar o piloto LIVE.
Falha mantém NO-GO. Somente depois cabe outro plano/autorização para o piloto LIVE.
O 503 permanece estrito ao envelope integral; autorizações históricas consumidas
não são reutilizáveis e nenhum gate científico foi promovido.

O caminho operacional do ensaio agora é versionado em
`extensions/s43_p/rehearsal_operational.py`, dry-run por padrão. Recuperação do
scheduling expirado e ensaio são comandos distintos; o segundo aplica/readback do
novo prazo e compõe `GovernedRehearsalControl` sem `run_session()` ou classificador.
O túnel novo usa a porta local dedicada 18080 e o registro HTTP aceita somente
`GET /health` e `GET /v1/models`. Testes offline cobrem hashes, resposta
administrativa incerta sem retry cego, zero geração e shutdown do fluxo simulado.
O preflight real de leitura confirmou a VM `TERMINATED`, billing ativo, firewall
IAP TCP/22 e nenhuma operação zonal pendente; a execução aguarda dossiê e duas
autorizações hash-bound.

Uma sessão seguinte aplicou o scheduling aprovado, mas terminou
`NO_GO_BEFORE_START`: o output `audit/` estava dentro do diretório protegido e os
limites S41 calculavam stop/finish 90 s depois dos marcos S43. Não houve
`START_INTENT`, start, SSH, HTTP ou geração; a autorização e o scheduling ficaram
consumidos. A correção prospectiva usa dossiê v2 com diretório de execução irmão,
faz o deadline S41 coincidir com `terminationTime`, deriva o STOP lógico do plano
S43 e reserva o teto posterior para confirmação de `TERMINATED`. A CLI simulada
agora percorre o sucesso integral; todas as incompatibilidades determinísticas são
rejeitadas antes de `set-scheduling`. Próximo checkpoint: publicação/Quality,
recuperação própria do scheduling vencido e novo dossiê/autorização de ensaio.

A validação final exige a tolerância GCE de 30 s e 60 s de confirmação dentro do
teto da sessão, atestação completa após a instalação do timer e reivindicação
atômica de `START_INTENT`. A proposta anterior de 1200 s sem margem foi supersedida.
Readback somente leitura havia confirmado TERMINATED e o fingerprint esperado do
scheduling vencido. Esse requisito histórico foi depois atendido pela manutenção
operacional descrita acima. Autorizações consumidas não podem ser reutilizadas; o
próximo passo permanece o ensaio independente sem geração sob sessão própria.

### S42-M — fundação multiagente funcional

**IMPLEMENTED / VERIFIED LOCALLY**, no alcance de engenharia sintética offline.

[Contrato](functional-multiagent-graph-v1.md): grafo explícito, cinco componentes
históricos, recuperação FAISS lexical, envelope privado e demonstração sintética.
Não implementa A07, LLM no grafo, feedback humano ou avaliação científica.
Próximo S43-M: evolução funcional offline de interfaces/consumidores mediante
escopo próprio. S43-P é a trilha independente de ensaio operacional GCP.
Convergência LLM autorizada, portal de feedback e ciência são entregas posteriores.

### S42-P — controle operacional mínimo

**IMPLEMENTED / VERIFIED OFFLINE; LIVE NOT AUTHORIZED.**
[Controle concreto](gcp-operational-control-v1.md) reutiliza S41/S37/S39.
Gates, watchdog independente do worker e shutdown testados com fixtures;
identidade/TERMINATED observados administrativamente. S43-P pode preparar plano
e aprovações, mas precisa de ensaio autorizado de start/stop/guest/watchdog sem
inferência e evidências reais antes de LIVE. Orçamento e direitos continuam
pendentes; nenhum gate científico promovido. S42-M pode avançar independentemente.
Os próximos passos e lacunas das seções anteriores abaixo são registros históricos.

### S41-P — integração e supervisão prospectiva offline

**IMPLEMENTED / VERIFIED OFFLINE; LIVE NOT AUTHORIZED.**
[Contrato](prospective-live-supervision-v1.md): extensão independente com gates,
adapter v2 preservado, supervisão e consulta privada testadas por fixtures.
Atende a integração de engenharia apontada em S40; não conclui a prontidão cloud.
Próximo incremento: implementação/ensaio limitado de SessionControl, evidências
de direitos, orçamento, watchdog e autorização específica por plano/hash, antes
de qualquer sessão live. Nenhum S42 iniciado, avaliação humana/LLM, RAG ou frontend.
P4 permanece parcial e P5 científico NOT STARTED; propostas metodológicas recentes
continuam sujeitas à governança, sem substituir S15/S17/S24/S25.

### S40-P — planejamento prospectivo do piloto LLM

**Plano IMPLEMENTED / VERIFIED LOCALLY; PLANNED / LIVE NOT AUTHORIZED.**
[Documento canônico](experimental-llm-live-pilot-plan-v1.md) define elegibilidade,
configuração candidata, orçamento/limites a aprovar, interrupção, shutdown e gates.
Próximo incremento condicionado: integração LIVE prospectiva e supervisão testada,
sem alterar parser/allowlist; depois direitos, orçamento e autorização específica
por plano/hash. Nenhuma execução iniciada ou promoção de P4/P5.

### Trilha experimental S39-P — classificação comparativa

**PUBLISHED / CI VERIFIED:** extensão independente com plano prospectivo,
registro de métodos, snapshot preparado idêntico, direitos, tentativas/recibo
privados e consulta/replay. Baseline executada e LLM simulado são distintos de
HISTORICAL_REPLAY dos três resultados GCP anteriores. Nenhuma nova inferência live
ou classificação de dados reais. [Contrato](experimental-classifier-comparison-v1.md),
[checks/preservação](development.md#comparação-experimental-prospectiva--s39-p).
Avança a engenharia de FR-003/010 e RR-006, mantendo P4 parcial/P5 científico não
iniciado. Próximos passos condicionais: piloto LLM com entradas/direitos/orçamento
explicitamente autorizados; comparação em corpus independente; contratos próprios
de extração/sumarização LLM e aplicação dos protocolos de avaliação. Não iniciados.
Publicação posterior no commit `d1c7e9bc2515228b16ad0c27b31dc977fd56d446`,
[Quality 38975758478](https://github.com/FernandoGT3/ARIES/actions/runs/38975758478)
completed/success, jobs quality/frontend aprovados. Nenhuma mudança na trilha frontend.

### Trilha de interface S39-UI / S40-UI / S41-UI

S39-UI — **PUBLISHED / CI VERIFIED** — cria a
[fundação frontend](../frontend/README.md), separada dos gates
científicos: stack ADR-042, tokens, navegação responsiva, overview/documentos/
detalhe/evidências sobre S38; testes e build próprios.
[Estado verificado e limites](development.md#fundação-do-frontend--s39-ui).
Commit `3050e6e73df523dc455f2e43cecfb1eb8ec9d701`, Quality 38903475936 success.

S40-UI — **PUBLISHED / CI VERIFIED**, commit `dc835d5`, Quality 38912056465 success — implementa exploração de evidências e fila consultiva, filtros combinados,
cinco etapas e metadados disponíveis, usando os contratos existentes.
[Verificação e limitações](development.md#investigação-consultiva--s40-ui).
S41-UI — **PUBLISHED / CI VERIFIED** — refina as distribuições documentais,
navegação de etapas/evidências, foco, filtros e posição original na fila. Sem novos
contratos ou dependências. [Escopo, testes e limites](development.md#experiência-analítica-e-refinamento--s41-ui).
Publicação `11bf283`, Quality 38955389962 success na tarefa própria; registro local
histórico preservado. Pendentes: usabilidade com pesquisadores, revisão
assistiva/zoom nativo completa. Catálogo paginado de execuções e comparação de
métodos dependem de contrato futuro; distribuição/autenticação seguem separadas.
Checks frontend foram integrados ao workflow Quality em job independente; o estado
remoto depende do run do commit de publicação. Protocolos científicos, corpus,
anotação, validação de LLM e critérios operacionais de alerta continuam independentes.

O TCC I documenta avanços conceituais; implementação e avaliação ficam para continuidade. As fases técnicas abaixo são **Proposed**, com IDs criados nesta consolidação. Dependências são de entregáveis, não de datas presumidas. S7 iniciou P1-01. S8 redefine seu fechamento como Foundation e conclui contratos, persistência local e decisões local/alvo (ADR-015/016). Consultas/acesso reais são critérios de P2-01. Resultados técnicos não representam avaliação científica.

## Cronograma histórico de S1

Transcrição conferida visualmente da tabela da p.12. As marcações expressam planejamento do documento, não evidência de execução.

| Etapa | Meses marcados em 2026 |
|---|---|
| Levantamento bibliográfico | Abril e maio |
| Seleção de fontes | Abril e maio |
| Arquitetura, agentes e estudo de tecnologias | Maio e junho |
| Relatório de andamento | Junho |
| Desenvolvimento inicial e integração | Julho, agosto e setembro |
| Testes | Agosto, setembro e outubro |
| Análise e refinamento | Setembro e outubro |

O histórico recuperado contém uma versão com revisão em março–abril. Preserva-se a tabela do PDF como referência documental do cronograma recebido, sem inferir qual revisão foi aprovada. Cronograma atual e aprovação docente: OQ-019.

## Fases técnicas propostas

| Fase / item | Objetivo | Entregáveis | Dependências | Critérios de conclusão | Status |
|---|---|---|---|---|---|
| Phase 0 — P0-01: definição acadêmica/arquitetural | Consolidar conhecimento disponível | Este pacote, requisitos, ADRs, fontes, auditoria | S1/S2 e contexto recuperável | Conceito rastreável, propostas/lacunas explícitas; parecer docente registrado quando houver | Base documental criada; validação acadêmica TBD |
| Phase 1 — P1-01: Foundation (contrato do piloto e ambiente) | Estabelecer fundação local compatível com o alvo | Python, RawDocument/ExecutionRecord, identidade/fingerprint, repository SQLite, collector boundary, configuração/testes, decisões multi-fonte/local-alvo | P0-01; decisões S8 | Critérios de S8 atendidos por código, testes offline e documentação; sem ingestão real | COMPLETED — S8; evidência abaixo |
| Phase 2 — P2-01: Minimum ingestion / PubMed vertical slice | Primeiro collector real | Baseline P2-01A, PubMed, RawDocument, aplicação/repository e registros de execução | P1-01; acesso técnico OQ-013 verificado; query configurável (recorte científico decidido posteriormente em S15/OQ-011) | Checks e testes offline passam; smoke real separado confirma acesso antes de COMPLETED | COMPLETED (S9/ADR-018) |
| Phase 2 — P2-01A: Engineering baseline | Qualidade reproduzível | Ruff, mypy, pytest e workflow GitHub Actions | P1-01; S9 | Checks locais passam; testes preservados; CI configurado sem PubMed/secrets | COMPLETED; CI remoto VERIFIED para c9a0334 (development.md) |
| Phase 2 — P2-02: Multi-source ingestion validation | Validar segundo collector de outra categoria | RSS ou fonte oficial, contratos canônicos compartilhados | P2-01; fonte/uso específicos | Consumidor comum, integração PubMed/RSS no mesmo SQLite, identidade/replay/histórico e smoke RSS verificados | COMPLETED (S10/ADR-019) |
| Phase 3 — P3-01: preparação | Produzir versão textual utilizável | Limpeza, deduplicação, tratamento de idioma e transformação rastreável | P2-01/P2-02; idiomas do piloto | Casos de texto ausente, atualização, duplicação, datas e negação preservados | COMPLETED no escopo técnico S11/ADR-020; evidência abaixo |
| Phase 4 — P4-01: classificação | Avaliar relevância AMR/One Health | Guia de rótulos, baseline, classificador candidato, evidência e abstenção | P3-01; OQ-002/OQ-007/OQ-008; pequeno corpus rotulado | Contrato validado e métricas com denominadores; metas definidas antes de teste final | PARTIALLY IMPLEMENTED — S12/ADR-021; validação científica pendente |
| Phase 5 — P5-01: extração/normalização | Representar entidades e eventos | Menções ancoradas, eventos candidatos, ligação canônica quando possível | P4-01; OQ-010/OQ-020 | Testes de negação, local/data, ambiguidade e suporte; avaliação em amostra anotada | Planned |
| Phase 6 — P6-01: persistência completa | Expandir persistência estruturada; adapter PostgreSQL TARGET quando justificado | Contratos de análises, validações, evidências, versões e retenção | P2-01/P5-01; decisões ADR-005/016; OQ-021 e contratos analíticos | Reprocessamento auditável; origem→resultado recuperável; estratégia de migração definida se aplicável | Planned |
| Phase 7 — P7-01: sumarização e experimento RAG | Testar síntese contextualizada | Subitens P7-01a → P7-01b → P7-01c abaixo; mantém ID histórico de síntese/RAG | P5-01/P6-01; OQ-005/OQ-007 | Avaliação de suporte, cobertura, recuperação e custo; decisão de manter/ajustar RAG baseada em evidência | Planned |
| Phase 7 — P7-01a: embeddings / vector search | Busca semântica do protótipo | EmbeddingProvider, VectorStore e adapter FAISS TARGET-PROTOTYPE | P5-01/P6-01; embedding/corpus definidos | Proveniência de chunks e recuperação offline verificável | Planned |
| Phase 7 — P7-01b: RAG | Recuperar contexto rastreável | Retrieval/contexto, adapter LangChain se validado/útil | P7-01a; tarefa/avaliação definidas | Comparação com baseline, citações e ausência de contexto tratadas | Planned |
| Phase 7 — P7-01c: sumarização | Síntese qualificada | Baseline de resumo, rubrica e integração de contexto quando pertinente | P5-01/P6-01; P7-01b para experimento com RAG | Suporte, cobertura, custo e limites avaliados | Planned |
| Phase 8 — P8-01: prioridade candidata | Ordenar itens úteis | Política explícita, critérios/fatores e justificativas | P7-01; OQ-009 | Casos de teste e revisão do significado de prioridade, sem equiparar prioridade a confirmação | Baseline funcional parcial S34-P; política operacional/avaliação Planned |
| Phase 9 — P9-01: revisão humana operacional | Integrar decisão e feedback | Interface/fluxo mínimo de revisão, histórico e tratamento de correções | P6-01/P8-01; OQ-009/OQ-012 | Decisão vinculada à versão; reanálise não reutiliza aprovação silenciosa | Planned |
| Phase 10 — P10-01: dashboard/notificação | Apresentar resultados elegíveis | Visão de evidência/status e canal escolhido quando autorizado | P9-01; OQ-015/OQ-016 | Fontes/qualificadores visíveis; falha/duplicação de envio tratadas e testadas | Planned |
| Phase 11 — P11-01: avaliação integrada | Medir utilidade do protótipo | Experimento final, métricas, análise de erros e limitações | Protocolo RR-007; componentes em escopo; corpus separado | Relatório reproduzível com resultados reais e feedback quando obtido | Planned |
| Phase 12 — P12-01: robustez para operação | Evoluir além do piloto conforme necessidade | Segurança/operação, backup/recuperação, monitoramento e escala necessários | P11-01; responsáveis e metas OQ-012/OQ-014/OQ-015 | Critérios de operação demonstrados; produção explicitamente decidida | Future / fora da entrega documental |

Persistência local de documentos foi antecipada para P1-01 por S8; P2-01 a utiliza e P6-01 a amplia para resultados estruturados e PostgreSQL quando justificado. Revisão humana e avaliação de amostras começam antes das fases de interface e avaliação integrada. Não deixar segurança, proveniência, controle de erro e testes para o fim. RAG não bloqueia o baseline de classificação nem a primeira sumarização.

## Como escolher a próxima tarefa

Para uma solicitação sobre classificação, abrir P4-01, FR-003 e a especificação A05. Verificar P1/P2/P3 e corpus/rotulagem. Se não estiverem prontos, informar a dependência concreta e executar o incremento prévio autorizado que a resolva; não inventar módulos existentes ou dados rotulados.

S9 conclui P2-01 e S10 conclui **P2-02 — Multi-source ingestion validation**,
com saneamento documental, integração offline comum e smoke RSS PASSED. S11 conclui
**P3-01: preparação**, preservando título/objetivo/entregáveis/dependências/critérios
históricos da tabela. S12 inicia **P4-01: classificação**: infraestrutura experimental implementada,
validação científica pendente. Próximo passo permanece dentro de P4-01; exige corpus
humano e calibração; S15 decide guia/protocolo/metas, mantendo split e experimento futuros. Não avançar artificialmente a P5-01.

A ordem atual é P1-01 → P2-01 → P2-02 → P3-01 → P4-01 → P5-01 → P6-01 →
P7-01a/b/c → P8-01 → P9-01 → P10-01 → P11-01 → P12-01. IDs históricos não foram
renumerados; subitens explicitam busca vetorial, RAG e sumarização. O baseline
sem RAG permanece permitido e avaliação de amostras acompanha cada incremento.

### Evidência do incremento de fundação (S7)

- `src/aries/contracts.py`: RawDocument e ExecutionRecord v1; `src/aries/__main__.py`: validação local de JSON.
- `.python-version`, `requirements.txt`, `tests/fixtures/raw_document.json`, `tests/test_contracts.py`, `tests/test_cli.py`.
- [Comandos e limites](development.md): 15 testes offline passaram em CPython 3.12.3.
- Nenhuma coleta, persistência, classificação ou avaliação científica foi implementada. A fixture não resolve a escolha da fonte real.

## Atualização de status

Ao concluir um item, registrar arquivos, decisão, comando/experimento realizado e resultado. Não marcar fase inteira concluída por um único teste parcial. Prazos atualizados e responsáveis devem ser definidos com o autor/orientação; datas de julho–outubro do PDF não se deslocam automaticamente para o calendário atual.

## Fechamento P1-01 — S8

**COMPLETED** no escopo Foundation explicitado por S8, não no sentido de piloto
científico ou ingestão real. Critérios anteriores que exigiam recorte e acesso
externos foram movidos explicitamente a P2-01 conforme a tarefa, preservando o
histórico de S7 acima.

| Critério | Evidência |
|---|---|
| Ambiente e modelos próprios estáveis | Python 3.12, venv, unittest; RawDocument/ExecutionRecord; fixture e testes anteriores preservados. |
| Identidade/fingerprint e persistência funcional | ADR-016, DocumentRepository, adapter SQLite, versões imutáveis e histórico de coleta. |
| Fronteira de collectors / multi-fonte | ADR-004 e ARCHITECTURE; PubMed primeiro, segunda categoria em P2-02. |
| Dois horizontes e status explícitos | ADR-005/006/008/015 e technology-stack; nenhum alvo instalado. |
| Decisões encerradas e residuais claros | OQ-001/003/006/020 CLOSED no alcance Foundation; residuais de OQ-004/005 explicitados. |
| Verificação reproduzível | 44 testes offline passaram; comandos e evidências em development.md. |

Não houve implementação de P2-01, HTTP, LLM, embeddings, FAISS ou notificações.

## Evidência S9 — P2-01

Baseline P2-01A: pyproject.toml, requirements-dev.txt, .github/workflows/ci.yml;
44 testes P1 preservados. Collector em src/aries/collection/, consumidor ingestion.py,
CLI pubmed_cli.py, contratos v2. 127 testes offline passaram; Ruff/mypy/compileall
verificados. Comandos, CI remoto e status live: [development.md](development.md).
P2-01 **COMPLETED** após smoke real: 3 registros criados, replay com 3 duplicados,
leitura e integridade SQLite confirmadas; evidência em development.md. Query científica não é bloqueadora técnica por decisão explícita S9;
permanece OPEN. Nenhum P2-02, P3-01 ou componente de IA foi implementado em S9.


## Evidência S10 — P2-02 COMPLETED

RSS 2.0 genérico em collection/rss.py e rss_http.py; CLI rss_cli.py. ADR-019 valida
requests específicos e saída RawDocument comum; nenhum schema/core/repository novo.
Teste PubMed + RSS na mesma instância/banco prova proveniência, dupla externa,
hash sem fusão, replay e histórico. 234 testes offline + 82 subtestes, checks locais
e smoke ECDC/replay PASSED; [comandos e resultados](development.md).

OQ-013 técnico CLOSED e OQ-021 governança OPEN. CI_REMOTE_EXECUTION=VERIFIED para o
baseline c9a0334 no fechamento S10; então P2-02 local estava PENDING remoto.
**Atualização S11: P2-02 CI remote = VERIFIED para e75126a**, conforme run e checks
em development.md. Não houve push pelo agente. Raw/Object Storage OPEN; P3-01 foi
implementado posteriormente em S11; análise e tecnologias-alvo permanecem futuras.


## Evidência S11 — P3-01: preparação

**COMPLETED no alcance técnico autorizado por S11.** Nome, objetivo, entregáveis,
dependências e critérios históricos da tabela preservados. A dependência de idiomas
do piloto não implica detector/tradutor: S11 autoriza metadata declarada conservada;
recorte científico de idiomas permanece OQ-011 OPEN.

| Critério histórico | Evidência implementada |
|---|---|
| Versão textual utilizável / limpeza | Preprocessor determinístico e PreparedDocument; Unicode/whitespace, subset de markup sem perda de símbolos/negação; originais preservados. |
| Texto ausente | None/vazio distintos, título separado, warning explícito; sem conteúdo inventado. |
| Atualização e duplicação | Replay UNCHANGED; nova versão bruta/transformação distinguível; histórico preservado; deduplicação de ADR-016 reutilizada. |
| Datas e negação preservadas | Testes de datas literais/parciais no raw/texto, números/unidades/nomes e negação; nenhuma inferência de data do evento. |
| Idioma e transformação rastreável | Metadata declarada, pipeline/config/runtime, operações/warnings/input/output hashes e referência ao snapshot. |
| Multi-fonte e reprodução | Mesmos Preprocessor/serviço para collectors PubMed/RSS; SQLite separado e CLI limitada; 293 testes + 82 subtestes offline. |

Decisão ADR-020; [validação e comandos](development.md#validação-local--s11--p3-01).
Sem classificação, tradução, deduplicação semântica/cross-source/eventos ou IA.
CI remoto P3-01 **VERIFIED** para o commit `3fd4f31`, workflow Quality/run
`36618576793`; isso não altera o VERIFIED final de P2-02.


## Evidência S12 — P4-01: classificação (parcial)

Título, objetivo, dependências, entregáveis e critérios históricos da tabela
preservados. **PARTIALLY IMPLEMENTED**, cenário C confirmado por inspeção: nenhum
corpus científico anotado; fixtures/smokes anteriores não são referência validada.

| Entregável / critério | Estado real |
|---|---|
| Guia de rótulos | relevance-task-v1 / relevance-guide-v1 PROVISIONAL; protocolo de anotação e splits documentados. Aprovação científica pendente. |
| Baseline/classificador candidato | RuleBaselineClassifier de engenharia, PT/EN, determinístico, com evidência/abstenção. Nenhum modelo confirmado. |
| Contrato validado | ClassificationResult/Classifier/LabeledExample, referência exata, corpus validator, CLI e ExecutionRecord testados offline. |
| Métricas com denominadores | Harness independente implementado e verificado com resultados controlados; sem experimento científico. |
| Pequeno corpus rotulado / metas antes do teste final | **PENDING**: corpus humano, curadoria/grupos/splits, responsáveis, metas e custos de FN ainda abertos. |
| Validação científica / comparação de candidato | **NOT PERFORMED**. Testes sintéticos não satisfazem este fechamento. |

365 testes + 82 subtestes; comandos e CI em development.md. P3 Unicode NFC mantido,
CI remoto P3 VERIFIED para 61d6349; ao encerrar S12, P4 CI remoto estava PENDING, sem push pelo agente. S13 registra a verificação posterior. Próxima tarefa:
continuar **P4-01: classificação** com decisões científicas/anotação/avaliação.
O milestone subsequente canônico é P5-01: extração/normalização; não iniciado.

## Fechamento S13 — engineering foundation de P4-01

Sem novo milestone ou mudança dos critérios históricos. Política de imutabilidade
do guia formalizada, evaluator v2 saneado/testado e linhagem P3 auditada em
[development.md](development.md#p3-01-commit-lineage--ci-evidence).
Engineering foundation IMPLEMENTED; **P4-01 PARTIALLY IMPLEMENTED**. Guia/taxonomia
PROVISIONAL / EXPERIMENTAL, NOT FROZEN; corpus NOT AVAILABLE; Scientific Evaluation
NOT PERFORMED. No fechamento S13, P4-01B era a futura continuação científica dentro de P4-01,
ainda não realizada; S14 abaixo acrescenta sua infraestrutura sem substituir o ID histórico. P5-01 não iniciado.

Fechamento publicado: engineering foundation CI remoto **VERIFIED** para 46e1f66,
Quality/run 36714051539; checks locais PASSED, 387 testes + 82 subtestes.
[Evidência completa](development.md#p4-01-engineering-foundation-remote-ci--verified).

## Continuação S14 — P4-01B: Scientific classification protocol / Corpus & Annotation

Subincremento de P4-01, sem renomear/renumerar a linha histórica.
**P4-01B ENGINEERING INFRASTRUCTURE = IMPLEMENTED**, ADR-022: protocolo versionado
PROVISIONAL, CandidateManifest/HumanAnnotation/Adjudication, export cego, import/
validação e bundle congelado com originais. Política de grupos/splits após freeze
e metas prévias documentada; split_version suportado pelo relatório v2.

**P4-01 PARTIALLY IMPLEMENTED.** Scientific annotation PENDING; Scientific Evaluation
NOT PERFORMED; guia/protocolo NOT FROZEN; candidato criado ENGINEERING ONLY. Faltam
aprovação humana do protocolo/taxonomia/idiomas, curadoria/amostragem permitida,
responsáveis, anotações/adjudicação reais e depois freeze/grupos/splits/metas/experimento.
Próximo: [checkpoint científico](classification-annotation-protocol-v1.md#checkpoint-humano),
ainda P4. Não iniciar P5-01 nem selecionar modelo por inércia. Checks locais e CI
em [development.md](development.md#anotação-offline--p4-01b--s14).

## S15 — Human checkpoint closure and scientific calibration preparation

Continuação de P4-01B, sem renumerar milestones nem alterar conclusões de P1/P2/P3.
**P4-01 PARTIALLY IMPLEMENTED; P4-01A engineering foundation IMPLEMENTED/VERIFIED.**

| Dimensão P4-01B | Estado S15 |
|---|---|
| Annotation Infrastructure | IMPLEMENTED: direitos/sampler/manifest v2, closure/agreement, consenso A/B e guards, testes offline |
| Human Study Design | DECIDED, ADR-023; OQ-007/008/011/012/014 e política OQ-021 CLOSED no alcance documentado |
| Calibration Corpus | NOT CREATED: seis documentos locais fora da janela, direitos por item e pool histórico ausentes |
| Scientific Annotation | NOT PERFORMED |
| Agreement real | NOT CALCULATED |
| Scientific Evaluation | NOT PERFORMED |
| Guia/protocolo v1 | READY FOR CALIBRATION, NOT FROZEN; nenhum uso humano real |

Próxima ação: curadoria permitida/reproduzível de pool histórico elegível, seleção
real 60 e dupla anotação conforme [protocolo](classification-annotation-protocol-v1.md).
Principal depende de gate de calibração; nenhum split agora. Não iniciar P5 nem
selecionar modelo. Checks, implementação publicada e CI por SHA em
[development.md](development.md#calibração-científica--s15).

## S16 — Historical eligible pool acquisition and calibration candidate construction

Continuidade de P4-01B, não novo milestone nem conclusão de P4-01.

| Dimensão | Estado verificado S16 |
|---|---|
| P1-01 / P2-01 / P2-02 / P3-01 | COMPLETED no alcance técnico preservado |
| P4-01 | PARTIALLY IMPLEMENTED |
| Annotation Infrastructure / Human Study Design | IMPLEMENTED / DECIDED (S15 preservado) |
| Historical acquisition infrastructure | IMPLEMENTED, estratégia versionada/CLI/contratos/testes; ADR-024 |
| Historical Pool | PARTIAL: 250 referências reais, 0 elegíveis; direitos/cobertura insuficientes |
| Calibration Candidate Set / Packages | NOT CREATED; seleção 0 de 60, déficit sem relaxar quotas |
| Guide | READY FOR CALIBRATION / NOT FROZEN |
| Scientific Annotation / Evaluation | NOT PERFORMED |
| Agreement | NOT CALCULATED |
| P5-01 | NOT STARTED |

[Evidência S16](development.md#aquisição-histórica--s16) inclui aquisição/inspeção/seleção
real e bloqueio factual previsto no critério J. Próxima ação: confirmar permissões
por item e mecanismo oficial/estratos históricos ECDC; ampliar/versionar pool dentro
do recorte, obter 60 elegíveis e conferir pacotes. Só então futura CALIBRATION
ANNOTATION ROUND de A/B, mediante tarefa humana própria. Não executar automaticamente
nem alegar corpus principal/calibração completos. IC permanece checkpoint antes do
experimento final, não motivo para inventar resultados.

## S17 — temporalidade, direitos e recuperação de elegibilidade

Incremento técnico de P4-01B implementado e verificado em alcance limitado: 250
registros S16 reauditados, explicação dos 138 descartes, direitos por artefato e
funil reproduzível. 251 materializados atuais/27 elegíveis, **34 posições em déficit
nas células**. ECDC histórico PARTIAL por filtros Search não aplicados.
[Resultados e limites](eligibility-reaudit-v1.md), [checks/linhagem](development.md#reauditoria-de-elegibilidade--s17).

P1/P2/P3 técnicos preservados; P4-01 PARTIALLY IMPLEMENTED; P4-01B infraestrutura
IMPLEMENTED / Human Study Design DECIDED. Calibração/pacotes NOT CREATED, guia
READY FOR CALIBRATION / NOT FROZEN, anotação/avaliação NOT PERFORMED, agreement
NOT CALCULATED, P5-01 NOT STARTED. IC relevance-ci-v1 DECIDED prospectivamente.

Próxima ação: resolver direitos/matches restantes e cobertura/estratos ECDC;
ampliar/versionar pool permitido e rever checkpoint S17. Somente em nova tarefa,
com quotas/grupos suficientes e vista S17 incorporada ao contrato do sampler,
selecionar N=60. Não iniciar anotação ou P5 nesta etapa.

## S18 — expansão governada e integração auditada

Incremento técnico P4-01B IMPLEMENTED e verificado localmente: política por fonte
com override, ampliação prospectiva de 415 PMIDs e entrada auditada no sampler.
666 materializados, 67 elegíveis (62 PubMed/5 ECDC); todas as células PubMed atendem
capacidade, mas faltam 19 posições ECDC. READY TO SELECT N=60 = NO.
[Método](governed-expansion-v1.md), [checks e evidência](development.md#expansão-governada--s18).
P4-01 PARTIALLY IMPLEMENTED; P4-01B infraestrutura IMPLEMENTED / desenho DECIDED;
P5-01 NOT STARTED. Guia READY FOR CALIBRATION / NOT FROZEN; calibração NOT CREATED;
anotação/avaliação NOT PERFORMED e agreement NOT CALCULATED.

Próxima ação: retomar investigação de mecanismos oficiais ECDC somente quando o
acesso normal estiver disponível, validar filtros/paginação/datas/estratos e ampliar
sem relaxar quotas. Recomputar o diagnóstico. Mesmo com YES, seleção real requer
novo checkpoint humano; não executar automaticamente anotação, gold/split ou P5.

## S19 — capacidade histórica ECDC investigada

Infraestrutura e validação local IMPLEMENTED, [método/ADR-027](ecdc-historical-capacity-v1.md).
Frame PARTIAL; capacidade **ECDC_CAPACITY_UNRESOLVED** por filtros/paginação inconsistentes.
702 materializados, 103 elegíveis, 11 posições ECDC deficitárias. Não é insuficiência
estrutural demonstrada. Calibração NOT CREATED, ciência não executada; P4-01 permanece
PARTIALLY IMPLEMENTED e P5-01 NOT STARTED.

Próxima ação: obter paginação histórica oficial consistente/verificável e revalidar
o frame e as células AMR/boundary. Preservar precedência S15; eventual revisão do
desenho requer checkpoint humano explícito. Não criar N=60 antes de capacidade
suficiente e novo checkpoint. [Execução e checks](development.md#capacidade-histórica-ecdc--s19).

## S20 — margens prospectivas e prova exata

Continuação P4-01B IMPLEMENTED/verificada localmente, [ADR-028/método](calibration-design-v2.md).
702 materializados/103 elegíveis herdados de S19, nenhuma aquisição. Prova exata:
CALIBRATION_CAPACITY_FEASIBLE, READY_TO_SELECT_N60=YES somente capacidade do desenho
36/24 e 21/18/15/6, um por componente. S19 ECDC_CAPACITY_UNRESOLVED permanece histórico.

Calibração/pacotes NOT CREATED, selected_count=0; guia NOT FROZEN, ciência não
executada; P4-01 PARTIALLY IMPLEMENTED/P5-01 NOT STARTED. Próximo: checkpoint humano
sobre a prova e seleção compatível com v2 em tarefa própria, preservando ranking e
gates; não congelar a matriz testemunha como quotas. Nenhuma seleção/anotação automática.
[Reprodução e validação](development.md#viabilidade-marginal-da-calibração--s20).

## S21 — seleção determinística real concluída no alcance técnico

P4-01B: [seletor/ADR-029](calibration-selection-v2.md) IMPLEMENTED e seleção N=60
CREATED / VERIFIED LOCALLY, margens 36/24 e 21/18/15/6, 60 componentes; mesmo pool
S19 702/103. Capacidade e seleção são entregas diferentes. Pacotes NOT CREATED;
Ready for Human Annotation=NO. Guia NOT FROZEN; anotação/avaliação NOT PERFORMED,
agreement NOT CALCULATED, gold/splits NOT CREATED, Wilson NOT APPLIED.
P4-01 permanece PARTIALLY IMPLEMENTED; P5-01 NOT STARTED; S19 UNRESOLVED preservado.

Próximo incremento: checkpoint da seleção, contrato/adaptação e preparação/conferência
dos pacotes A/B em tarefa própria; autorização posterior antes do uso humano real.
Não reaplicar o seletor/cartesianas legado ou converter o resultado v2 implicitamente.
[Comandos e evidências](development.md#seleção-determinística-da-calibração--s21).

## S22 — pacotes internos preparados, checkpoint humano pendente

P4-01B: [integração/ADR-030](annotation-packages-v1.md) IMPLEMENTED; pacotes A/B
CREATED / VERIFIED LOCALLY, mesmos 60 S21, com mapping privado, direitos/lineage,
verificação independente e replay. Pre-Annotation Engineering Readiness=YES;
Ready for Human Annotation=NO — HUMAN CHECKPOINT REQUIRED. Sem aquisição/seleção.

Próximo: revisão humana do preparo/pistas contextuais, autorização de entrega e
integração explícita das respostas ao novo mapping; só depois iniciar rodada
independente A/B em tarefa própria. Guia NOT FROZEN, ciência não executada;
P4-01 PARTIALLY IMPLEMENTED/P5-01 NOT STARTED; S19 UNRESOLVED preservado.

## S23 — infraestrutura pronta para decisão humana separada

P4-01B: [checkpoint/integração explícita/ADR-031](preannotation-checkpoint-and-response-integration-v1.md) IMPLEMENTED.
Inspeção real somente PENDING; A/B S22 e seleção S21 preservados/verificados.
Contrato HumanAnnotation reutilizado, import futuro exige APPROVED e histórico
explícito. Próximo passo: decisão humana sobre revisão contextual e liberação da
primeira rodada A/B; entrega/execução exigem autorização própria. Não é consequência
automática dos testes. Anotação, imports humanos, agreement, avaliação e freeze
não realizados; P4-01 PARTIALLY IMPLEMENTED, P5-01 NOT STARTED, S19 UNRESOLVED.

## S24 — apresentações prospectivas e governança pendente

P4-01B: [ADR-032](reviewer-presentation-and-human-governance-v1.md) implementa/verifica plano e pacotes v2 dos mesmos
60 documentos, ordens A/B distintas e novo checkpoint PENDING. Rejeição humana
do predecessor é específica à configuração; não invalida S21–S23. Próximo:
confirmar B, independência, orientação e enquadramento institucional aplicável,
então decidir explicitamente sobre S24. Nenhuma entrega/rodada autorizada pelos
checks; P4 parcial/P5 não iniciado, S19 ECDC_CAPACITY_UNRESOLVED preservado.

## S25 — engenharia machine-only, P4 ainda parcial

[ADR-033/harness](provisional-machine-labeling-v1.md) IMPLEMENTED; entradas A/B
verificadas, passes NOT EXECUTED e labels NOT CREATED. Próxima engenharia: definir
executor/configuração com contexto isolado e direitos de processamento aplicáveis.
Próxima rodada humana: formalização aplicável, orientação/segregação efetivas e
autorização separada de entrega/início/integração v2. B já confirmado pelo
coordenador. P4-01 PARTIALLY IMPLEMENTED; P5-01 NOT STARTED; S19 UNRESOLVED.

## Continuidade S26 — infraestrutura local e procedimento prospectivo

P4-01 PARTIALLY IMPLEMENTED: [executor/gates/plano/verificador](machine-executor-and-model-selection-v1.md)
implementados e testados com fixtures; modelo/backend NOT SELECTED, passes NOT EXECUTED.
Próxima tarefa autorizável: provisionamento/preflight de candidatos, evidências de
licença/rede/isolamento e plano concreto congelado antes do benchmark prospectivo.
Depois: benchmark → decisão determinística → novo ADR vencedor → passes A/B dos 60
→ labels provisórios → estabilidade. Não fixa todos esses passos no mesmo incremento.
P5 NOT STARTED; trilha humana exige liberação S24/formalização própria, sem atalhos.

## Continuidade S27 — candidatos concretos antes dos resultados

[Provisionamento/preflight/plano](machine-executor-candidate-provisioning-v1.md)
VERIFIED LOCALLY: dois candidatos CPU, licenças/digests, isolamento e aceitação
mínima. Plano privado FROZEN BEFORE RESULTS; benchmark e vencedor pendentes.
Próximo: integrar driver de benchmark, manter a pré-especificação e ancorar qualquer
revisão de software antes de executar os 20 fixtures. Gates e mínimos precedem
ranking; aceitar NO_ELIGIBLE_WINNER sem tuning pós-resultados. Decisão/ADR vencedor
precede autorização dos passes A/B. P4 parcial; nenhuma liberação humana/ciência/P5.

## Continuidade S28 — driver e decisão prospectiva

P4-01B recebe driver real para benchmark sintético, binding/âncora próprios e
verificação independente, conforme [ADR-036](machine-model-benchmark-and-selection-v1.md).
P4-01 permanece PARTIALLY IMPLEMENTED; P5-01 NOT STARTED. 240 tentativas contabilizadas e reabertas: NO_ELIGIBLE_WINNER, nenhuma segunda fase
executada. Estado factual em
[development](development.md#benchmark-local-prospectivo--s28).
Próximo passo condicionado à decisão: com vencedor, planejar gate de contexto dos
60 em tarefa própria; sem elegível, resolver bloqueios de instrumentação/capacidade
e ancorar eventual segunda fase antes de novas respostas. Nenhum passe A/B automático.

## S29 — decisão do modelo e gates de prontidão

P4-01 continua PARTIALLY IMPLEMENTED; OQ-002 RESOLVED com gpt-oss-20b, ambiente PENDING. Próximo gate: VM/referência controlada, pesos íntegros, preflight artificial, contexto exato dos 60 e binding/âncora. Somente depois, tarefa específica de passes. S30 ainda não pode ser dedicado apenas a A/B. P5-01 NOT STARTED.
[Contrato e limites S29](gpt-oss-20b-execution-and-readiness-v1.md).

## S30 — provisionamento e prontidão operacional protegida

[ADR-038/S30](gpt-oss-local-provisioning-v1.md) reavalia o host local sob limites
reais sem reabrir OQ-002. Aquisição integral, perfis artificiais e tokenização exata
precedem binding; nenhum passe A/B nesta tarefa. Se houver bloqueio, próximo passo
é validar VM privada concreta pela receita, sem exigir definição de provider agora.
[Fechamento factual e próximos gates](development.md#provisionamento-local-protegido--s30).
P4-01 PARTIALLY IMPLEMENTED; P5-01 NOT STARTED; S24 PENDING.

## S31-P — trilha funcional paralela ao S31 de infraestrutura

Integração offline de preparação/classificação e persistência experimental IMPLEMENTED,
com demonstração real permitida de dois documentos (PubMed/ECDC), abaixo do tamanho
ideal de 8–12. [Evidência e limitações](development.md#classificação-funcional-offline--s31-p).
Próximo passo funcional recomendado: ampliar a amostra independente com direitos
verificáveis, mantendo o fluxo e a baseline estáveis; avaliação científica depende
do corpus humano e dos gates próprios. S31/GCP e prontidão operacional S30 não foram
concluídos. P4-01 PARTIALLY IMPLEMENTED; P5-01 NOT STARTED; S24 PENDING.

## S31-P.1 — ampliação funcional limitada

Plano prospectivo em [development](development.md#ampliação-prospectiva-funcional--s31-p1):
reutilizar pipeline e workspace S31-P, preservar os dois documentos e buscar 8–12
acumulados em até quatro lotes. Direitos/exclusão prevalecem sobre a meta numérica.
Execução COMPLETED / VERIFIED LOCALLY: seis novos, oito acumulados (7 PubMed/1 ECDC),
replay offline e históricos preservados. Próximo: revisar a demonstração ampliada
e definir o próximo incremento funcional sem confundir baseline com validação
científica. P4 permanece parcial; nenhuma liberação humana ou início de P5.

### Backlog técnico — verificação histórica S30

PLANNED: permitir reabertura sob a identidade original do software, por checkout
isolado ou leitura explícita de snapshot compatível com o verificador. Hoje
`verify_s30_readiness.py` compara closure-evidence com `software_snapshot()` do
checkout corrente; alterações posteriores legítimas invalidam essa igualdade.
Critérios futuros: verificar os hashes históricos antes de executar, distinguir
software corrente do histórico, reproduzir os gates originais sem monkeypatch em
memória, sem reescrever recibos/âncoras e rejeitar adulterações. A reabertura
contextual S31-P permanece registro histórico, não interface operacional aprovada.
Nenhuma implementação desse backlog em S31-P.1; prontidão S30 continua NO.

## S32-P — demonstração funcional de extração

FR-004/A06 recebe contratos próprios, baseline lexical/eventos por gramática e
CLI offline reutilizando os oito S31-P.1, sem filtrar por label. [Contrato e limites](functional-extraction-v1.md).
Implementação técnica experimental, sem iniciar P5-01 científico por limite explícito
da tarefa; P4 permanece parcial e avaliação humana/ontologia continuam pendentes.
Próximo incremento funcional recomendado: revisão explícita do contrato/cobertura
e planejamento de validação independente de entidades/relações, antes de ampliar
regras ou ligar menções a conceitos canônicos. Sem aquisição/LLM automático.

## S33-P — sumarização funcional extrativa

A08/FR-006 PARTIALLY IMPLEMENTED na trilha experimental: [baseline literal](functional-summarization-v1.md)
e contratos próprios sobre Prepared/classificação/extração existentes. Oito documentos,
22 trechos e replay idêntico; sem modelo, nova aquisição ou rerun das etapas anteriores.
Esta antecipação técnica de baseline não conclui P7-01/P7-01c nem sua avaliação
científica/RAG; P5-01 científico NOT STARTED, A07 pendente e P4 parcial preservados.
Próximo incremento funcional recomendado: definir priorização conservadora A09,
com critérios explícitos e distinção entre sinal candidato e alerta autorizado,
em tarefa separada. Melhorias futuras de resumo: contexto entre sentenças, cobertura
das conclusões e avaliação independente, sem tuning retrospectivo desta versão.

## S34-P — priorização conservadora de sinais

Fatia funcional A09/FR-007 IMPLEMENTED / VERIFIED LOCALLY; P8-01 permanece parcial
quanto ao alcance completo e à validação de utilidade. [Método/contrato](functional-prioritization-v1.md):
scores ordinais 0/1/2 com referências/justificativas, fila privada estável e alerta
sempre não autorizado. Reutiliza oito documentos S31–S33; resultados reais 7/1/0,
um candidato para revisão futura e zero erros, replay idêntico.
OQ-009 operacional aberta; A07 pendente; P4 parcial/P5 científico NOT STARTED;
S24 PENDING/Ready=NO. Sem notificação/revisão humana, modelo ou avaliação científica.
Próximo incremento recomendado, em tarefa própria: consulta/persistência integrada
das análises experimentais e fila, com acesso às evidências e separação explícita
entre sinal candidato e alerta autorizado. Não iniciar interface ou entrega humana
sem decisão específica. Backlog histórico S30 permanece fora deste incremento.

## S35-P — integração funcional end-to-end e consulta

Fatia de integração IMPLEMENTED / VERIFIED LOCALLY, com [execução e evidência local](development.md#integração-funcional-end-to-end--s35-p).
Execução offline efetiva e consolidação separada sobre oito documentos, CLI de
listagem/detalhe/evidências/fila, direitos e hashes revalidados. Mesmos resultados
S31–S34 e hash lógico entre execução/replay/consolidação; nenhuma aquisição.
[Contrato e limitações](functional-integration-v1.md). O seletor ainda depende de
execução S31 válida; não é pipeline operacional de ingestão contínua.

Próximo incremento sugerido em tarefa própria: apresentação local da consulta
integrada para demonstração, preservando acesso privado, evidências e bloqueio de
alertas. Não confundir interface futura com autorização de revisão humana ou
notificação. A07, OQ-009, backlog S30 e avaliação independente seguem pendentes;
P4 parcial, P5 científico NOT STARTED e demais gates históricos preservados.

## S36-P — interface local de demonstração

**IMPLEMENTED / VERIFIED LOCALLY** no alcance da demonstração consultiva.
Apresentação consultiva dos bundles S35 em `demo/s36/`: visão geral, filtros,
documentos, classificação/extração/resumo/prioridade, evidências e fila. HTTP
exclusivo em 127.0.0.1, sem dependências novas ou mudança nos contratos S31–S35.
[Contrato e operação](functional-demo-ui-v1.md), [evidência local](development.md#interface-local-de-demonstração--s36-p).
Fatia de apresentação de FR-009; entrega/notificação operacional e validação
de utilidade/usabilidade permanecem futuras. Não promove ciência ou governança.

Próximo incremento recomendado, em tarefa própria: ampliar a integração offline
para selecionar documentos admitidos sem depender de execução S31 prévia, com
contrato prospectivo e preservação dos bundles atuais. Nenhuma nova aquisição ou
inferência é autorizada apenas por essa recomendação. A07, OQ-009, backlog S30,
formalização humana e avaliação independente continuam pendentes.

## S37-GCP — adaptador experimental paralelo

**V1 IMPLEMENTED / VERIFIED OFFLINE; LIVE CONTRACT VALIDATION FAILED.** Port Classifier S12 implementado
em experimental/s37_gcp, fora de src/aries; HTTP loopback via SSH/IAP, prompt/parser
versionados, resultados/evidências validados e erros separados de abstenção.
[Contrato/ADR-040](experimental-gcp-classifier-v1.md). Somente três entradas artificiais
prospectivas; nenhum uso dos oito/60, integração S35/S36 ou mudança da baseline.
Sessão live de 2026-10-13 recebeu três respostas, todas rejeitadas pelo contrato;
VM TERMINATED ao final, histórico preservado. S37-GCP.1 implementa
[protocolo v2](experimental-gcp-classifier-v2.md): field/quote explícitos, offsets
por ocorrência literal única e plano prospectivo obrigatório. **IMPLEMENTED /
VERIFIED OFFLINE; LIVE EXECUTED / CONTRACT VALIDATION PASSED.** Revalidação de
2026-10-14: mesmos três inputs, três resultados aceitos/reabertos, zero retries,
VM TERMINATED e históricos preservados; [evidência](development.md#revalidação-live-controlada-v2--s37-gcp1).
Próximo passo desta trilha: revisar e versionar o registro operacional; eventual
continuidade S37-P ou nova sessão exige escopo/autorização próprios. Aceitação
estrutural desses casos não constitui avaliação científica.
O seletor funcional S37-P continua separado;
P4 parcial, P5 científico NOT STARTED, S30 READY=NO e demais gates preservados.

## S37-P — seleção prospectiva de documentos admitidos

**IMPLEMENTED / VERIFIED LOCALLY:** [ADR-041/contrato](functional-prospective-selection-v1.md).
Extensão offline lê admissão raw/items independentemente de execução S31, planeja
seleção determinística e executa os componentes funcionais reais, preservando
bundles/contratos S35 e UI S36. Demonstração autoral sintética, direitos revalidados,
falhas explícitas e consulta sem análise; [evidência](development.md#seleção-prospectiva-funcional--s37-p).

Próximo incremento recomendado, mediante tarefa própria: integrar a consulta
prospectiva à apresentação local por contrato explícito, preservando o consumidor
S35 existente. Não há autorização implícita de aquisição, LLM ou dados reais.
A07, OQ-009, backlog S30, formalização humana e avaliação científica permanecem
pendentes; P4 parcial, P5 científico NOT STARTED e gates anteriores intactos.

## S38-P — integração consultiva local

**IMPLEMENTED / VERIFIED LOCALLY.**

Camada `demo/s38/` consulta explicitamente histórico S35 e prospectivo S37-P,
com identidade/versão, direitos revalidados, filtros, cinco etapas e evidências.
Reutiliza S36 sem modificar seus arquivos; não executa análise ou alerta.
[Contrato](functional-demo-integration-v1.md) e
[verificação](development.md#integração-consultiva-local--s38-p).

Próximo passo: revisão local e publicação em tarefa própria; posteriormente,
planejar validação de utilidade/usabilidade da apresentação com escopo autorizado.
Isso não libera anotação, uso operacional, aquisição ou avaliação científica.
A07, OQ-009, backlog S30 e governança humana permanecem pendentes.

## Complemento S43-M — integração contextual offline

S43-M entrega demonstração contextual offline: baseline real, agentes
SIMULATED, controle sem contexto, falha explícita e reabertura. Restam executor
real autorizado, prioridade compatível em incremento independente e convergência
com S43-P. Embeddings semânticos, corpus autorizado e avaliação científica
continuam futuros; P4 parcial/P5 científico NOT STARTED.
[Contrato e limites](contextual-multiagent-offline-v1.md).
