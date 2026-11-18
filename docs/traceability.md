# Matriz de rastreabilidade

## A09-P3 — fila consultiva

| Vínculo | Evidência | Limite |
| --- | --- | --- |
| FR-007/FR-009 (apresentação); P8-01 | [`demo/a09/presentation.py`](../demo/a09/presentation.py), [`A09Queue.tsx`](../frontend/src/features/A09Queue.tsx), [documento](a09-p3-consultative-queue-v1.md) | Encaminhamento consultivo; sem risco, alerta ou revisão registrada |
| NFR-001/002/004/008 | [`tests/test_a09_p3.py`](../tests/test_a09_p3.py), [`a09-queue.test.tsx`](../frontend/tests/a09-queue.test.tsx); verificação offline real | Leitor de tela, contraste e visual móvel não verificados |

## A09-P2 — avaliações derivadas

| Vínculo | Evidência | Limite |
| --- | --- | --- |
| FR-007; P8-01; AO-05 | [`sources.py`](../extensions/a09_consultative/sources.py), [`derived.py`](../extensions/a09_consultative/derived.py), [documento](a09-p2-derived-assessments-v1.md) | Avaliações consultivas derivadas; sem métrica científica, risco ou alerta |
| NFR-002/004/005/007/008 | [`tests/test_a09_p2.py`](../tests/test_a09_p2.py); execução real E23 `1bdbe092…` com `reopen`/`verify` | Fixtures autorais nos testes; execução real somente leitura |
| S51/S34 | Regressões `test_s51_portal`, `test_s51_portal_c1v2`, `test_s51_b`, `test_prioritization` | Projeções S51 e S34 reutilizadas sem modificação |
| NFR-002/004 (reabertura histórica) | [`a09_consultative_compat`](../extensions/a09_consultative_compat/__init__.py), [`tests/test_a09_p2_compat.py`](../tests/test_a09_p2_compat.py), [seção 11a](a09-p2-derived-assessments-v1.md#11a-compatibilidade-histórica-estrita-de-leitura-17112026) | Trocas exatas aprovadas por manifesto; `verify` histórico exige o produtor `fb4c603` |
| FR-009 (D3); NFR-002/006 | [`source_link.py`](../demo/s51/source_link.py), [`server.py`](../demo/s38/server.py), [`S51DocumentView.tsx`](../frontend/src/features/S51DocumentView.tsx), [`A09Queue.tsx`](../frontend/src/features/A09Queue.tsx), [`test_s51_source_link.py`](../tests/test_s51_source_link.py), [D3](tcc2-d3-demonstration-v1.md) | URL original só em detalhe exibível; demonstração verificada em navegador; Orca não realizado |
| FR-001/012 (D4); AO-03; NFR-003/005 | [`d4_monitoring`](../extensions/d4_monitoring/cycle.py), [testes](../tests/test_d4_monitoring.py), [D4](tcc2-d4-monitoring-cycle-proposal-v1.md), [ADR-053](15-decisions.md#adr-053--ciclo-de-monitoramento-d4-orquestrado-em-langgraph-sem-agendador) | Recorrência local controlada por comando, não agendamento autônomo; agendamento seg/qua/sex manhã (`America/Sao_Paulo`) implementado em código na [D4-S](tcc2-d4-monitoring-cycle-proposal-v1.md#13-d4-s--agendamento-do-monitoramento) ([`d4_scheduling`](../extensions/d4_scheduling/runner.py), [testes](../tests/test_d4_scheduling.py), [ADR-054](15-decisions.md#adr-054--agendamento-d4-s-por-timer-de-usuário-do-systemd-com-diário-próprio)), não ativado nem comprovado por disparo real; demonstração cobre só a fixture autoral; replay de fixture autoral; só RSS; prioridade S34 (não A09 consultiva); ao menos uma vez após falha; sem portal, agendador externo ou monitoramento contínuo |

## A09-P1 — contrato consultivo

| Vínculo | Evidência | Limite |
| --- | --- | --- |
| FR-007; P8-01; AO-05 | [`extensions/a09_consultative`](../extensions/a09_consultative/policy.py), [contrato](a09-p1-consultative-contract-v1.md) | Encaminhamento consultivo; sem risco calibrado nem score generativo |
| NFR-002/004/008 | [`tests/test_a09_consultative.py`](../tests/test_a09_consultative.py): estados, referências, integridade, determinismo, alerta | Fixtures autorais; não é validação científica |
| S34/S47/S50 | Regressões `test_prioritization`, `test_s47`, `test_s50_priority`, `test_s50_a` | Contratos e políticas anteriores inalterados |

P0-B1-D, estado corrente de preparação: as decisões PREPARE específicas de N2 e
C1R produziram e reabriram dois PreparedDocuments privados. Somados a
A1/A2/N1R/C2, há seis consultas preparadas; R1 continua sendo o único contexto
indexado. N2/C1R não possuem EMBED, DISPLAY, PROCESS_SIMULATED ou TRANSMIT. Os
recibos e conteúdos reais permanecem privados. Manifesto final, inventários,
direitos de execução e EXECUTE_SIMULATED continuam pendentes; sem agentes, LIVE,
GCP ou avaliação científica.

P0-B1-D, admissão editorial: `prospective_batch.editorial` vincula o RawDocument
parcial à resposta privada, identidade da fonte, regra/faixas v2, recomposição,
omissões, metadata, direitos e permissões; `tests/test_editorial_excerpt_admission.py`
cobre adulterações e PreparedDocument. N2/C1R têm planos PREPARE separados por
hash, ainda sem HUMAN_DECISION ou execução. A08 32K, R1 e históricos preservados.
[Contrato](governed-multi-query-v1.md#admissão-prospectiva-de-editorial_excerpt).

P0-B1-D, A08 v2: `InputPolicy` v1 preservada; `A08Policy` opt-in em
`extensions/governed_multi_query/input_policy.py`, hooks SIMULATED S49 e regressões
em `tests/test_governed_input_policy.py`. Plano/hash, limite por agente, consumo e
reabertura correspondem à mesma política. N2/C1R adquiridos privadamente como
editorial_excerpt; naquele checkpoint, admissão bloqueada por CONTENT_SCOPE_REQUIRED,
sem PREPARE ou autorização. A seção corrente acima registra a extensão posterior;
índice R1 e históricos permanecem intactos.
[Limites e próximo gate](governed-multi-query-v1.md#a08-orçamento-prospectivo-v2-e-aquisição-editorial).

P0-B1-D, compatibilidade prospectiva: `InputPolicy` em plano, builder no mesmo
SimulatedExecutor/GraphPorts, projeção `input_budgets` revalidada; evidência em
`tests/test_governed_input_policy.py`. Primário integral e limites independentes,
sem geração real. R1/decisões preservados; a ligação de fingerprints foi depois
fechada pelo contrato exato de transição, sem autorizar execução. Seleção editorial
N2/C1R é proposta, não snapshot aprovado.
[Contrato](governed-multi-query-v1.md#evolução-prospectiva-de-entrada-30102026).

## P0-B1-D — ponte governada multiconsulta

| Vínculo | Evidência | Limite |
| --- | --- | --- |
| FR-001/002/010; NFR-004 | editorial.extract/ranges; snapshots privados, cinco recibos PREPARE e INDEX R1 verificado | N2/C1R bloqueados; recortes só testados com fixtures |
| FR-003/004/005/011 | governed_multi_query.workflow; MultiQuery e StateGraph S48 | SIMULATED; primário preservado; nenhum LIVE |
| NFR-005/007/010 | plano por hash, recibos exclusivos, reopen e regressões autorais | sem exactly-once distribuído |
| S50/S51 | registros privados, direitos por artefato e exclusões prospectivas | sem frontend, membros S51 ou avaliação científica |

Limite observado nesse checkpoint: N1R segmenta em 10 partes, mas excede o gate
independente S37 de 4.000 caracteres. O plano INDEX de R1 então aguardava revisão;
foi posteriormente aprovado e executado conforme o registro abaixo.

[Contrato](governed-multi-query-v1.md) e [checkpoint](development.md#p0-b1-d--ponte-governada-local).

## P0-A — engenharia prospectiva local

| Vínculo | Evidência | Limite |
| --- | --- | --- |
| FR-001/002/010; NFR-002/004 | prospective_batch.admission; RightsRecord, permissões e preparação S11 | snapshots locais; aquisição remota não implementada |
| FR-003/004/005/006/007/011 | prospective_batch.workflow compõe S48/S49 e projeção existente | SIMULATED; A09 sem score generativo |
| FR-010; NFR-005/007/010 | decisões por plano, recibos de preparação/índice/execução e reabertura | confiança no operador; sem exactly-once distribuído |
| Isolamento e continuidade | tests/test_prospective_batch.py; regressões v1/S47/S48/S49 | fixtures autorais, não corpus real |
| S50-A/B, S51-A, P1 | prospective-batch-query-v1, hashes, versões e datas preservadas | interfaces documentadas; consumidores não implementados |

[Contrato e gates P0-B](prospective-batch-v1.md). S49 v18 e runner v1 preservados.

## Checkpoint de continuidade — 2026-10-29

| Vínculo | Evidência corrente | Limite preservado |
| --- | --- | --- |
| Handoff reconciliado | `ARIES_HANDOFF_MESTRE_ATUALIZADO_2026-10-29(1).md`, SHA-256 `574e5c8a6c8d2bd45b5bb17be136ee8c4da173ef4dabccaa6bbd9761f80d0320`; [checkpoint](development.md#checkpoint-de-continuidade-pós-reconciliação--2026-10-29) | Arquivo externo não versionado; contexto, não autorização |
| Integração offline v1 | commit `a5340ce6b4caaafae038c3d087bfa9754e2a3824`, Quality `40924933410`, [contrato](functional-batch-offline-v1.md) | Fixtures autorais, SIMULATED; REAL_DOCUMENT/LIVE bloqueados |
| S49 v18 | [fechamento técnico](s49-v18-technical-closure.md) e [auditoria funcional](s49-post-v18-functional-completeness-audit.md) | Uma entrada autoral; convergência LIVE não é validação científica |
| A09 | baseline S34 calculável para identidade elegível; resultados experimentais encaminhados à revisão | Consultivo, sem score generativo automático ou alerta autorizado |
| S50/S51 | [roadmap](14-roadmap.md) e [proposta científica](scientific-evaluation-post-v18-proposal.md) | S50-A/B e S51-A/B pendentes e independentes; sem S52 |
| Operação | Recovery A pós-v18 permanece própria e pendente | Nenhuma autorização GCP, LIVE ou científica neste checkpoint |

## Integração funcional por lote — evidência offline

| Requisito | Implementação/evidência | Limite |
| --- | --- | --- |
| FR-001/002/010; NFR-002/004 | SnapshotCollector, ingestão, PreparationService, manifesto e hashes | fixtures locais, sem coleta remota |
| FR-003/004/005/006/007/011 | mesmo grafo S42/S48/S49, normalização S47, testes `test_functional_batch.py` | geração SIMULATED; A09 consultivo |
| FR-010; NFR-005/007/010 | claim exclusivo, bundles S39/S49 e reabertura independente | sem exactly-once distribuído |
| S50-A | projeção privada functional-batch-query-v1 e redação por campos | sem frontend/autenticação/feedback |
| S51-PORTAL | [projeção C0](../demo/s51/presentation.py), [endpoints](../demo/s38/server.py), [portal](../frontend/src/features/S51Experiments.tsx), [testes](../tests/test_s51_portal.py), [contrato](s51-portal-integration-v1.md) | E23/C0 read-only, direitos por documento; sem C1, RAG, A09, feedback ou métricas |
| S51-PORTAL C1-v2 | [projeção C1-v2](../demo/s51/c1v2.py), [comparação](../demo/s51/comparison.py), [portal](../frontend/src/features/S51Comparison.tsx), [testes](../tests/test_s51_portal_c1v2.py), [contrato](s51-portal-c1v2-integration-v1.md) | C1-v2 primária read-only e comparação descritiva; sem F, Q, C1-v3, gold ou métricas |
| S51-PORTAL C1-v3 | [projeção C1-v3](../demo/s51/c1v3.py), [portal](../frontend/src/features/S51C1v3.tsx), [testes](../tests/test_s51_portal_c1v3.py), [contrato](s51-portal-c1v3-integration-v1.md) | r1 encerrada read-only, conteúdo só se reproduzido do hash selado; Q-v2 exploratório, sem seleção, gold ou métricas |
| S51 | reservas explícitas e rejeição de identidade/hash/grupo relacionado | inventários de teste não provam isolamento de corpus real |
| S51-B C1 | [runner](../extensions/s51_b_c1/runner.py), [retomada GCP](../extensions/s51_b_c1/gcp_resumability.py), [ledger](../extensions/s51_b_c1/ledger.py), [entrypoint](../extensions/s51_b_c1_operational/driver.py), [pacote de sessões](s51-b-c1-session-pack-v1.md) ([montador](../extensions/s51_b_c1_operational/assembly.py), [limpeza S43](../extensions/s43_p/session_cleanup.py)), testes `test_s51_b_c1*.py` e `test_s43_p_session_cleanup.py`, [revisão](s51-b-c1-architecture-review-v1.md); [diagnóstico F1](s51-b-c1-c1v2-f1-diagnostic-executor-v1.md) ([pacote](../extensions/s51_b_c1_diagnostic/session.py)) | uma sessão GCP por documento; ranks 1–2 LIVE registrados; pacote verificado offline, não executado LIVE; F1 verificado offline, não executado LIVE; sem métricas científicas |
| S51-B C1-v3; FR-004/006, RR-003/004/006 | [produtor](../extensions/s51_b_c1v3/driver.py), [motor Q-v2](../scripts/s51_c1v3_qv2.py), testes `test_s51_c1v3*.py`, [pré-registro E1](s51-c1v3-preregistration-e1-v1.md), [resultados r1](s51-c1v3-r1-results-v1.md) | P·r1 e A08-iso LIVE; Q-v2 A/B1/B2 selados e revelados; `NONE_ELIGIBLE_AND_SATISFACTORY`, r2 não executável; avaliação automatizada, sem gold |
| S51 Protocolo A; RR-003/005/006, AO-04/05 | [síntese C0 × C1-v2 × C1-v3](s51-protocol-a-results-synthesis-v1.md) | exploratória no E23, populações P7/P10/P13 não pareadas com o C0; sem revisão humana (decisão H2) |

[Contrato, modelo e próximos gates](functional-batch-offline-v1.md). S49 v18 e
resultados históricos preservados; dados reais/LIVE/avaliação não executados.

## S49 v18 — convergência técnica e transição científica

| Escopo | Evidência | Limite |
| --- | --- | --- |
| A05/A06/A08; FR-010 | [Grafo LIVE e checkpoints reabertos](s49-v18-technical-closure.md) | Uma entrada autoral, três chamadas |
| NFR-002/004/005/007/010 | Recibos, hashes, shutdown e readback independentes | Scheduling residual exige autorização A |
| Avaliação A05/A06/A08 | [Proposta pós-v18](scientific-evaluation-post-v18-proposal.md) | Não executada; direitos/referência humana pendentes |
| RAG/A09 | Consumo técnico e priorização distintos | Nenhum benefício causal ou limiar validado |
| CLI | Campo de hash ausente no recibo S41 reproduzido offline | Correção proposta; produção e históricos preservados |

[Auditoria de completude funcional](s49-post-v18-functional-completeness-audit.md):
os componentes implementados são separados de suas demonstrações offline/LIVE e
da validação científica. A lacuna transversal é um lote real autorizado que una
coleta, preparação, grafo, persistência e portal; feedback autenticado e A09
calibrado permanecem parciais. Protocolo A independente e B condicional estão
definidos na [proposta metodológica](scientific-evaluation-post-v18-proposal.md).

## S49 pós-v13 — autorização exata antes da fronteira cloud

| Requisito/controle | Evidência | Limite |
|---|---|---|
| NFR-002/004/005/007/010 | `s49.authorization.validate_bundle`, recibos selados e testes negativos | Prova offline; não é autorização humana |
| FR-010 | sessão/dossiê/grant/hash/principal/expiração vinculados | Sem nova execução A05/A06/A08 |
| S41/S42/S43 | validação antes de cloud, claim, scheduling e START | Shutdown e consumo único preservados |
| Integridade histórica | [RCA](s49-authorization-contract-rca.md), v13 imutável | V13 continua consumida e não reutilizável |
| Ciência | modelo/parser/RAG/A09 inalterados | `NOT_PERFORMED`; nenhuma promoção |

## S49 v5 — fechamento operacional parcial

| Evidência | Estado |
| --- | --- |
| recovery/GCE STOP/start/SSH/HTTP/modelo | VERIFIED operacionalmente |
| A05 LIVE v5 | `OPERATIONAL_ERROR/EXECUTOR_FAILED`; transporte não observado |
| A06/A08 LIVE v5 | `SKIPPED` |
| retry/fallback | 0 / 0 |
| shutdown | `TERMINATED`, supervisor + readback independente |
| correção | entrypoint versionável obrigatório antes de mutação |
| avaliação científica | `NOT_PERFORMED` |

## Convergência S49

Recuperação offline atual: `s49.operational_driver` eliminou execução durante
reimportação; testes com `multiprocessing.get_context("spawn")` comprovaram três
filhos A05/A06/A08 no lifecycle S41, A07/A09, bundle exclusivo e reabertura em
outro processo. Os resultados são SIMULATED e nenhuma autorização LIVE foi usada.

A sessão v3 terminou antes de resposta por reimportação. A sessão v4 posterior
executou uma chamada A05 LIVE, enviou dois chunks e recebeu resposta, rejeitada por
`INVALID_CONTEXT_REFERENCE`; A06/A08 foram `SKIPPED`. Supervisor e readback
confirmaram `TERMINATED`. A correção v2 explicita e confere a allowlist antes do
POST, mantendo rejeição estrita no parser; sua evidência é somente offline.

| Requisito/capacidade | Evidência | Limite |
| --- | --- | --- |
| FR-003/004/006 | s49.protocol/executor/graph + testes por nó | A05 LIVE inválido; A06/A08 LIVE não executados; rota completa só offline |
| FR-011 | S48 real local + mensagens/refs S49 | Contexto enviado no v4; referência inválida; causalidade/benefício não demonstrados |
| FR-005/007 | A07/A09 S47 reutilizados | Revisão sem score/alerta |
| FR-010, NFR-005/007/010 | Planos, grants, hashes, reabertura | Sessão consumida e abortada; nova autorização exigida |
| NFR-002/004 | Demo/processo independente; S41 worker e S42/S43 gates | Sem segundo grafo ou supervisor |
| NFR-002/004/005/007/010 | operational_driver, allowlist v2, spawn/HTTP loopback e regressões | Correção offline; não revalida v4 nem comprova A06/A08 LIVE |

[Contrato e AC01–AC17](s49-generative-convergence-v1.md); S43-P resolvido,
S41 LIVE isolado preservado, S49 LIVE no grafo pendente. Ciência não executada.

## Integração semântica S48

| Capacidade/requisito | Implementação e verificação | Limite |
|---|---|---|
| FR-011, recuperação semântica | s48.embedding/retrieval; pesos reais e demo | Três fontes autorais; sem avaliação científica |
| FR-003/004/006, contexto | s48.graph + build S42 + request/parse S43 | SIMULATED; acesso textual instrumentado |
| FR-005/007, normalização/prioridade | A07/A09 S47 reutilizados | Lexical limitado; revisão sem score |
| FR-010, NFR-005/007/010 | governance/workflow, testes de adulteração/direitos | Grants locais; revogação informada pelo chamador |
| NFR-002/004, reprodução | demo/reopen e sentinelas em outro processo | Sem exactly-once distribuído |

[AC01–AC12 e contratos](s48-semantic-rag-v1.md#aceitação-e-limites).
Históricos S41/S43/S47 preservados; geração no grafo e RR-003 científico pendentes.

## Integração S47

| Responsabilidade | Implementação/evidência | Alcance |
|---|---|---|
| Admissão/direitos/lineage | s47.workflow.admission, testes S47 | Artefato exato, validade, finalidade; demonstração autoral |
| A04/A05/A06/A08 | Grafo S42/S44, baseline S11/S12/S32/S33 | Integração offline; falhas e dependentes explícitos |
| A07 | s47.normalization, hook após extração | Cinco identidades locais; sem ontologia/ciência |
| A09 | s47.priority + S34 | Score histórico ou revisão com null; alert_authorized=false |
| Persistência/consulta | s47.workflow.reopen, CLI, demo | Hashes e reabertura em outro processo sem agentes |

[Contrato e matriz completa](s47-offline-integration-v1.md). Recuperação lexical
não consumida; Protocolo A metodologicamente autorizado, sem execução; B condicional.
Evidência S41 LIVE e ensaio S43 históricos não foram recriados ou reinterpretados.
FR-002/003/004/006/007/009/010 recebem integração; FR-005 recebe implementação
lexical parcial. NFR-001/002/003/004/005/006/007/010 recebem evidência local de
contratos, idempotência, proveniência, falhas e privacidade. FR-011 semântico e
RR-003 científico não são concluídos; estes resultados são engenharia.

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


## S41-P LIVE encerrado / evidência A09 real

| Requisito / objetivo | Evidência | Estado e limite |
| --- | --- | --- |
| NFR-005/006/007/008/009/010; FR-010; AO-04/05 | [Ensaio S43](development.md#ensaio-operacional-encerrado-e-piloto-live-preparado--s43-p--s41-p), controles [S42](gcp-operational-control-v1.md) e [S43](s43-p-independent-shutdown-and-rehearsal-v1.md) | Infraestrutura previamente verificada sem geração e reutilizada no piloto; VM final `TERMINATED` |
| FR-003; NFR-002/004/005/006/007/008/009/010; AO-04/05 | [Supervisão S41](prospective-live-supervision-v1.md), [parser v2](experimental-gcp-classifier-v2.md) e [fechamento](development.md#piloto-live-concluído--s41-p--a09) | Três snapshots autorais, três resultados válidos, 4.326/510 tokens, zero retry/fallback/erro; recibos privados reabertos |
| FR-007 / gate histórico A09 | Recibo S41 LIVE e validação contratual | REAL INFERENCE EVIDENCE VERIFIED; não equivale a validação científica do agente de priorização A09 |
| RR-003/006/007; FR-008 | Ausência de referência humana e avaliação no recibo | SCIENTIFIC VALIDATION PENDING; sem accuracy, precision, recall, F1, gold, split ou aprovação humana |

## S44-M — classificação no LangGraph / AO-04, AO-05

| Requisitos | Implementação | Evidência / limite |
| --- | --- | --- |
| FR-003/004/006/007; NFR-001/002/004/005/008/010 | [`s44_m.graph`](../extensions/s44_m/graph.py) injeta `Classifier` no grafo S42 e reutiliza S32/S33/S34 | [Contrato](langgraph-classifier-integration-v1.md); transporte simulado, LangGraph LIVE não executado |
| NFR-002/004/008 | Envelope de execução, `ClassificationResult`, razão, evidência, identidade e rota | [Testes](../tests/test_s44_m.py); relevante/irrelevante/abstenção/inválido/timeout/falha separados |
| FR-011; RR-006 | Retrieval FAISS S42 preservado | Validado e rastreado, mas `consumed_by_classifier=false`; nenhum benefício RAG alegado |

## Avaliação científica prospectiva / AO-05

| Requisitos | Implementação | Evidência / limite |
| --- | --- | --- |
| RR-003/006/007; FR-008; NFR-002/004/008 | [Protocolo v1](scientific-evaluation-protocol-v1.md), contratos humanos existentes e metadata suplementar | Estrutura preparada; dataset/anotação/agreement/freeze/gold/splits não criados |
| RR-003; FR-003 | [`evaluate_reference`](../src/aries/classification/scientific.py) sobre evaluator v2 | Sem referência ou com erro: `NOT_EVALUATED`; fixtures: `ENGINEERING_ONLY`; sem métricas fictícias |
| RR-004/005/006 | Rubricas de extração, resumo, prioridade, operação e comparação futura | Pré-especificação documental; nenhuma saída dessas etapas foi cientificamente avaliada |

## S43-P — preparação operacional / AO-04, AO-05

As linhas desta seção preservam a evolução histórica dos gates; o estado corrente
e a evidência de encerramento estão na seção imediatamente anterior.

| Requisitos | Alteração | Evidência / limite |
| --- | --- | --- |
| NFR-005/006/007/010; FR-010 | Teto prospectivo S42 até 3600 s, mantendo aprovações por hash | [Testes](../tests/test_s42_p.py) e [auditoria](development.md#preparação-operacional--s43-p); ensaio real abortado por SSH/IAP, shutdown confirmado; inferência pendente |
| NFR-005/006/007/010; FR-010 | Prontidão SSH/IAP com orçamento único de boot, backoff, classificação fail-closed e limpeza | [Controle](../extensions/s42_p/control.py), [fronteira](../extensions/s42_p/cloud.py) e [correção offline](development.md#correção-offline-de-prontidão-sshiap--s43-p); checkpoint histórico offline, seguido pela evidência operacional abaixo |
| NFR-005/006/007/009/010; FR-010 | Envelope integral do runtime fixado para loading 503, drenagem contínua sanitizada e cleanup de túneis | [Fechamento dos gates](development.md#fechamento-dos-gates-técnicos-e-operacionais--s43-p), [transporte](../tests/test_s37_gcp.py) e [supervisão](../tests/test_s42_p.py); proteções preparadas, implantação e equivalência SSH operacional ainda bloqueiam LIVE |
| NFR-005/006/007/008/009/010; FR-010 | Prazo administrativo absoluto/STOP, timer guest atestado e ensaio diagnóstico sem geração | [Contrato S43](s43-p-independent-shutdown-and-rehearsal-v1.md), [implementação](../extensions/s43_p/safety.py), [testes](../tests/test_s43_p_safety.py) e [operação](development.md#implantação-administrativa-e-manutenção-abortada--s43-p); scheduling implantado/readback, manutenção abortada antes de SSH, timer/ensaio/LIVE pendentes, TERMINATED e zero geração |
| NFR-005/006/007/008/009/010; FR-010 | Eventos imutáveis ordenados do orquestrador e recuperação autorizada do scheduling expirado | [Orquestrador](../extensions/s43_p/maintenance.py), [gate](../extensions/s43_p/safety.py), [testes](../tests/test_s43_p_maintenance.py) e [fechamento](development.md#recuperação-append-only-e-transição-de-scheduling--s43-p); checkpoint histórico anterior à manutenção operacional abaixo |
| NFR-005/006/007/008/009/010; FR-010 | Margem administrativa dentro do teto, claim atômico e atestação pós-instalação integral | [Contrato](s43-p-independent-shutdown-and-rehearsal-v1.md), [testes](../tests/test_s43_p_safety.py) e [readback](development.md#validação-final-dos-gates-e-readback-administrativo--s43-p); três gates verificados offline e depois percorridos operacionalmente abaixo |
| NFR-005/006/007/008/009/010; FR-010 | Transição administrativa autorizada e segunda manutenção protegida | [Evidência](development.md#transição-antecipada-e-manutenção-protegida-abortada--s43-p); novo scheduling confirmado e start único consumido, mas `terminationTimestamp` falhou fechado antes de SSH; VM `TERMINATED`, timer/ensaio/LIVE pendentes e zero geração |
| NFR-005/006/007/008/009/010; FR-010 | [`GcpMaintenancePort`](../extensions/s43_p/operational.py) e entrypoint versionado | [Validação offline](development.md#adaptador-operacional-concreto--s43-p); scheduling, start único, timestamp, SSH/IAP, instalador, atestação, STOP e recibos percorridos com fronteiras simuladas antes da execução operacional abaixo |
| NFR-005/006/007/008/009/010; FR-010 | Manutenção protegida pelo adaptador concreto | [Evidência operacional](development.md#manutenção-operacional-protegida--s43-p); start único, timestamp derivado, SSH/IAP, timer atestado e `TERMINATED` verificados, zero geração; ensaio e LIVE pendentes |
| NFR-005/006/007/008/009/010; FR-010 | Contrato de prontidão administrativa no caminho REST oficial, polling limitado somente para ausência e recibos sanitizados | [Correção](../extensions/s43_p/safety.py), [controlador](../extensions/s42_p/control.py), [orquestrador](../extensions/s43_p/maintenance.py), [testes](../tests/test_s43_p_safety.py) e [diagnóstico](development.md#contrato-do-terminationtimestamp-corrigido-offline--s43-p); verificado offline, revalidação operacional pendente |
| NFR-005/006/007/008/009/010; FR-010 | Entry point concreto do ensaio independente, recuperação separada, túnel local 18080 e GETs autenticados permitidos | [Executor](../extensions/s43_p/rehearsal_operational.py), [controle](../extensions/s43_p/rehearsal.py), [testes](../tests/test_s43_p_rehearsal_operational.py) e [preparação](development.md#executor-concreto-do-ensaio-sem-geração--s43-p); verificado offline, sessão real depende de dossiê/autorização novos |
| NFR-005/006/007/008/009/010; FR-010 | Dossiê v2 com output privado independente, projeção temporal única S41/S43 e preflight integral antes de scheduling | [Contrato](s43-p-independent-shutdown-and-rehearsal-v1.md#integração-de-preflight-e-janela-temporal-s41s43), [controle](../extensions/s42_p/control.py), [executor](../extensions/s43_p/rehearsal_operational.py) e [regressões](../tests/test_s43_p_rehearsal_operational.py); fluxo concreto completo simulado, cloud real pendente |
| FR-003; NFR-001/004 | Reutilização S41/S37-v2, planos privados dos três snapshots | Nenhum novo classificador, resultado LIVE ou avaliação científica |

## S42-M — integração funcional / AO-01, AO-04, AO-05

| Requisitos | Implementação | Evidência / limite |
| --- | --- | --- |
| FR-002/003/004/006/007; NFR-001/002/004 | [Grafo](../extensions/s42_m/graph.py), componentes históricos reais | [Contrato](functional-multiagent-graph-v1.md); sem política científica nova |
| NFR-004/010; arquitetura de apoio contextual | [Recuperação FAISS](../extensions/s42_m/retrieval.py), base autoral versionada | Parcela de recuperação; não FR-005/normalização A07 nem geração RAG completa |
| FR-010; NFR-005/006/007 | [Envelope privado e reabertura](../extensions/s42_m/workflow.py) | [Testes](../tests/test_s42_m.py); sem LIVE/avaliação/alertas |

## S42-P — controle operacional / AO-04, AO-05

| Requisitos | Implementação | Evidência / limite |
| --- | --- | --- |
| NFR-005/006/007/008/009 | [SessionControl GCP](../extensions/s42_p/control.py), identidade, gates S41 e comandos limitados | [Contrato](gcp-operational-control-v1.md); apenas leitura cloud real, LIVE NOT AUTHORIZED |
| NFR-007/009; AO-04/05 | [Watchdog destacado](../extensions/s42_p/watchdog.py), polling e recibos privados | [Testes](../tests/test_s42_p.py); falha do host/rede permanece risco; ensaio start/stop pendente |

Seções anteriores abaixo conservam lacunas/estados de seus próprios fechamentos.

## S41-P — supervisão prospectiva / AO-04, AO-05

| Requisitos | Implementação | Evidência / limite |
| --- | --- | --- |
| FR-003/010; NFR-001/002/004/010; RR-002/006 | [Extensão independente](../extensions/s41_p/workflow.py), planos e reabertura S12/v2 | [Contrato](prospective-live-supervision-v1.md); mesma entrada, métodos independentes; nenhuma avaliação científica |
| NFR-005/006/007/008/009 | Grant por artefato, autorização/hash, limites, cancelamento e interface de encerramento | [Testes](../tests/test_s41_p.py) e piloto posterior; controle S42/S43 e LIVE verificados para três fixtures autorais, sem avaliação científica |
| AO-05 e governança | Separação entre simulação, engenharia e proposta de estudo | [Registro](development.md#supervisão-prospectiva-offline--s41-p); S15/S17/S24/S25 e gates preservados |

## S40-P — plano prospectivo / AO-04, AO-05

| Requisitos | Entrega documental | Evidência / limite |
| --- | --- | --- |
| FR-003/010; NFR-001/002/004/010; RR-002/006 | [Plano](experimental-llm-live-pilot-plan-v1.md): snapshots, métodos, hashes e reabertura | Integração LIVE não implementada; nenhum resultado científico |
| NFR-005/006/007/008/009 | Direitos, segurança, orçamento, limites, shutdown e GO/NO-GO | [Auditoria local](development.md#planejamento-do-piloto-llm--s40-p); LIVE NOT AUTHORIZED |

## S39-P — comparação experimental / AO-04, AO-05

PUBLISHED / CI VERIFIED: `d1c7e9bc2515228b16ad0c27b31dc977fd56d446`,
[Quality 38975758478](https://github.com/FernandoGT3/ARIES/actions/runs/38975758478)
completed/success em push para main; jobs quality/frontend aprovados. O registro
local de implementação permanece preservado.

| Requisitos | Implementação | Evidência e limite |
| --- | --- | --- |
| FR-003/010; NFR-001/002/004/010 | [Plano e métodos](../extensions/s39_p/plan.py), port S12 e [ADR-043](15-decisions.md#adr-043--comparação-experimental-por-snapshot-preparado-exato) | Snapshot integral idêntico, configurações e resultados independentes |
| NFR-005/006/007/008 | Direitos, falhas separadas, persistência privada e reabertura | [Testes](../tests/test_s39_p.py), corrupção/revogação/software/ausência de análise |
| RR-002/006 | [Contrato](experimental-classifier-comparison-v1.md) e [demonstração](development.md#comparação-experimental-prospectiva--s39-p) | Simulação, baseline e histórico distintos; nenhuma avaliação científica ou chamada live |

## S41-UI — experiência analítica / AO-04, AO-05

| Requisitos | Implementação | Limite / verificação |
| --- | --- | --- |
| FR-009; NFR-002/004 | [Distribuições](../frontend/src/components/CountDistribution.tsx), dashboard e execuções | Contagens da mesma origem; ausências não viram zero; sem métrica científica |
| FR-007/009 (apresentação); NFR-001/008 | Etapas contextuais, inspetor, filtros e posição original da triagem | Contratos S38 preservados; nenhum span, ação humana ou prioridade nova |
| NFR-005/006/007; RR-002 | [Testes S41](../frontend/tests/analytics.test.tsx) e auditoria visual | [Verificação/preservação](development.md#experiência-analítica-e-refinamento--s41-ui); sem conformidade WCAG integral alegada |

## S40-UI — investigação consultiva / AO-04, AO-05

PUBLISHED / CI VERIFIED: `dc835d5`, Quality 38912056465 success; registro local histórico preservado.

| Requisitos | Implementação | Limite / verificação |
| --- | --- | --- |
| FR-009; NFR-002/004 | [Exploração](../frontend/src/features/EvidenceExplorer.tsx), [lotes](../frontend/src/services/exploration.ts), detalhe e referências | Seletor S38, offsets Unicode recebidos; não cria análise ou corpus |
| FR-007/009 (apresentação); NFR-001/008 | [Triagem](../frontend/src/features/Triage.tsx), [Execuções](../frontend/src/features/Runs.tsx) | Ordem/motivos da fila; dados não expostos indisponíveis, sem A10/A11 operacional |
| NFR-005/006/007; RR-002 | [Testes sintéticos](../frontend/tests/exploration.test.tsx), cache/cancelamento e schemas | [Demonstração, qualidade e preservação](development.md#investigação-consultiva--s40-ui); gates científicos intactos |

## S39-UI — fundação de apresentação / AO-04, AO-05 — PUBLISHED / CI VERIFIED

FR-009 e NFR-002/004/006/007 recebem frontend modular consultivo em `frontend/`:
dashboard, documentos, detalhe e evidência S38, sem A10 operacional ou novos
agentes. ADR-042 decide a stack; tokens e guard local documentados em
[README frontend](../frontend/README.md) e [design system](../frontend/DESIGN_SYSTEM.md).
Testes de contratos/HTTP/componentes/origem, integração e preservação em
[development](development.md#fundação-do-frontend--s39-ui). Gates científicos intactos.
Publicação: `3050e6e73df523dc455f2e43cecfb1eb8ec9d701`, Quality 38903475936 success.

## S38-P — apresentação consultiva / AO-04, AO-05

| Requisitos | Implementação / evidência | Limite |
| --- | --- | --- |
| FR-009; NFR-001/002/008 | [Adaptadores](../demo/s38/presentation.py), [contrato](functional-demo-integration-v1.md) | Consulta explícita S35/S37-P, sem converter bundles |
| NFR-004/006/007; RR-002 | [Servidor](../demo/s38/server.py), [testes](../tests/test_s38_p.py), [demonstração](development.md#integração-consultiva-local--s38-p) | Direitos por consulta, loopback, sem análise, aprovação ou alertas |

## S36-P — apresentação local consultiva / AO-04, AO-05

| Requisito / objetivo | Implementação | Verificação e limite |
| --- | --- | --- |
| FR-009 (somente apresentação); NFR-001/002/004; AO-04/AO-05 | [Interface local](functional-demo-ui-v1.md), `demo/s36/`, consultas S35 | [Demonstração real](development.md#interface-local-de-demonstração--s36-p): agregados, filtros, documentos, fila e spans; sem A11 operacional/notificação |
| NFR-005/006/007; RR-007 | Revalidação S35, Host/origem, renderização textual e erros explícitos | [Testes](../tests/test_demo_ui.py), direitos/adulteração/Unicode, nenhum método analítico chamado durante consulta; históricos preservados |

## S35-P — integração funcional / AO-04, AO-05

| Requisito / objetivo | Implementação | Verificação e limite |
| --- | --- | --- |
| FR-003/004/006/007/010; NFR-001/002/004/005 | [Read model e workflow](functional-integration-v1.md), `aries.functional_pipeline` | [Testes](../tests/test_functional_pipeline.py): execução das cinco etapas, consolidação por identidade, erros distintos de ausência, replay |
| NFR-006/007; RR-007; AO-04/AO-05 | CLI offline com direitos, hashes e evidências | [Oito documentos](development.md#integração-funcional-end-to-end--s35-p), 24 consultas verificadas, históricos preservados; nenhum alerta ou avaliação científica |

## S34-P — priorização conservadora / AO-04, AO-05

| Requisito / objetivo | Implementação | Verificação e limite |
| --- | --- | --- |
| FR-007; NFR-001/002/004/008; AO-04/AO-05 | [Política/contratos](functional-prioritization-v1.md), `aries.prioritization` | [Testes](../tests/test_prioritization.py): scores 0/1/2, negação/incerteza, literalidade, fila estável; sem risco sanitário validado |
| FR-010; NFR-005/006/007; RR-007 | Reabertura somente leitura S31–S33, direitos e JSON privado | [Oito documentos](development.md#priorização-conservadora-de-sinais--s34-p), erros separados de ausência, replay; nenhum alerta emitido |

## S33-P — sumarização funcional

| Requisito / objetivo | Implementação | Verificação e limite |
| --- | --- | --- |
| FR-006; NFR-001; AO-04/AO-05 | [Contratos e baseline](functional-summarization-v1.md), `aries.summarization` | [Testes](../tests/test_summarization.py): spans literais, qualificadores, estados, referências e replay |
| FR-010; NFR-006/007; RR-007 | Reabertura S31/S32 somente leitura, direitos por artefato, JSON privado | [Oito documentos/22 evidências](development.md#sumarização-funcional-extrativa--s33-p); sem avaliação científica ou alertas |

## S32-P — extração funcional / AO-04, AO-05

| Requisitos | Implementação e verificação | Limite |
| --- | --- | --- |
| FR-004, NFR-002/004 | [Contratos](../src/aries/extraction/contracts.py), [regras](../src/aries/extraction/rules.py), [testes](../tests/test_extraction.py) | Menções literais e candidatos; não confirmação epidemiológica |
| FR-010, NFR-006/007, RR-007 | [Workflow somente leitura](../src/aries/extraction/workflow.py), direitos, exclusão histórica, JSON privado | Oito documentos S31-P.1; sem dados dos 60 na extração |
| RR-002 | [Método](functional-extraction-v1.md), replay e hashes em development | Engenharia, sem métricas científicas; P5 formal não iniciado |

## Convenções

Cada linha relaciona requisito → componente → fonte → agente → armazenamento → avaliação → objetivo acadêmico. **A matriz conceitual abaixo mantém relações planejadas/propostas; o subconjunto implementado está registrado na seção final.** O armazenamento é lógico, não tabela física. Fonte de documento e fonte de decisão acadêmica são explicitadas conforme o requisito.

Referências canônicas: [requisitos](03-requirements.md), [fontes](04-data-sources.md), [agentes](05-agent-system.md), [modelo](09-data-model.md), [avaliação](10-evaluation.md) e [objetivos AO](01-project-overview.md). IDs SRC são fichas candidatas; um intervalo não significa que todas serão integradas.

| Requirement | Component | Data Source | Agent | Storage | Evaluation Method | Academic Objective |
|---|---|---|---|---|---|---|
| FR-001 | Coleta | SRC-001 a SRC-018, conforme seleção | A01/A02/A03 | Source, Document, DocumentVersion | Fixture/conector, origem e cobertura | AO-03 |
| FR-002 | Preparação | Documentos das fontes habilitadas | A04 | DocumentVersion, AgentExecution | Preservação de texto, idioma, repetição e erro | AO-03/AO-04 |
| FR-003 | Classificação | Corpus derivado de fontes habilitadas | A05 | Analysis, Classification, EvidenceReference | Precision/recall/F1 e abstenção | AO-04/AO-05 |
| FR-004 | Extração | Documentos pertinentes | A06 | EntityMention, EpidemiologicalEvent, EvidenceReference | F1 de menções/relações e suporte textual | AO-04/AO-05 |
| FR-005 | Normalização | Menções e vocabulário TBD | A07 | Conceitos, EntityMention, Analysis | Ligação canônica e taxa de abstenção | AO-04 |
| FR-006 | Síntese | Documentos e evidências selecionados | A08 | Summary, EvidenceReference | Factualidade, cobertura e clareza humana | AO-04/AO-05 |
| FR-007 | Prioridade | Evidências e metadados das fontes | A09 | Alert, Analysis, EvidenceReference | Utilidade, revisão e carga de alertas | AO-05 |
| FR-008 | Validação/feedback | Documentos/análises; revisão humana | A10 | Validation, AgentExecution | Decisão por versão e auditoria das correções | AO-05 |
| FR-009 | Apresentação/entrega | Resultados elegíveis | A11 | Alert, NotificationDelivery | Usabilidade, elegibilidade e não duplicação | AO-05 |
| FR-010 | Persistência | Todas as fontes habilitadas e resultados | A01–A11; serviço de persistência | Modelo conceitual completo | Auditoria ponta a ponta e recuperação | AO-02/AO-05 |
| FR-011 | Recuperação/RAG | Corpus curado e permitido | Serviço RAG; A05/A06/A08/A09 conforme tarefa | KnowledgeChunk, DocumentVersion, EvidenceReference | Recuperação, grounding e comparação sem RAG | AO-04/AO-05 |
| FR-012 | Orquestração | Configuração de fontes/tarefas | Orquestrador; A01–A11 | AgentExecution | Agenda, retry limitado e retomada | AO-02/AO-03 |
| FR-013 | Evolução de eventos | Relatos/versões potencialmente relacionados | A06/A07/A10 | EpidemiologicalEvent, Validation, evidências | Revisão de agrupamento e histórico | AO-04/AO-05 |
| NFR-001 | Fronteiras de módulos | Todas as fontes selecionadas | A01–A11 | Contratos de domínio/persistência | Testes isolados e revisão arquitetural | AO-02 |
| NFR-002 | Proveniência | Originais e metadados de aquisição | A01–A11 | DocumentVersion, EvidenceReference, Analysis | Traçar resultado até trecho e execução | AO-05 |
| NFR-003 | Idempotência | Fonte/versão e operação repetida | A01–A04/A11; orquestrador | Identidades e entregas | Repetição, concorrência e retries no alcance implementado | AO-03 |
| NFR-004 | Reprodutibilidade | Corpus e configurações versionados | Agentes analíticos e avaliação | Analysis, AgentExecution, versões de corpus | Reexecução controlada e comparação | AO-05 |
| NFR-005 | Tratamento de falhas | Todas as fontes/integrações | A01–A11; orquestrador | AgentExecution e registros de erro | Falhas transitórias/permanentes simuladas | AO-02 |
| NFR-006 | Segurança/segredos | Fontes e fornecedores habilitados | Todos; configuração | Backend/segredos TBD | Revisão de acesso, logs e configuração | AO-02 |
| NFR-007 | Governança de fonte | SRC selecionadas e conteúdo individual | A01–A03; curadoria | Source e política de uso/retenção | Verificação documental de condições e fixtures | AO-03 |
| NFR-008 | Validação de IA | Documento e contexto recuperado | A05–A10 | Analysis, Validation, EvidenceReference | Schema, suporte, abstenção e revisão | AO-04/AO-05 |
| NFR-009 | Observabilidade | Execuções do pipeline | Todos; operação | AgentExecution; backend observacional TBD | Correlação de tentativas, duração, falhas/custos | AO-02/AO-05 |
| NFR-010 | Adaptadores/dependências | APIs/modelos escolhidos | Coletores e adaptadores analíticos | Interfaces independentes de backend | Substituição em teste e revisão de dependências | AO-02 |
| RR-001 | Fundamentação | S1 pp.2–4,13; obras R01–R12 | Não se aplica: pesquisa/documentação | references.md e registro de evidências | Conferência bibliográfica e lacunas explícitas | AO-01 |
| RR-002 | Honestidade de status | S1/S2/S3 e implementação inspecionada | Agentes de programação/documentação | Documentos, changelog e ADRs | Conferência conceito versus arquivos reais | AO-02 |
| RR-003 | Avaliação de relevância | Corpus rotulado TBD | A05; avaliação | Classification + referência humana | Métricas por classe/estrato e incerteza | AO-05 |
| RR-004 | Avaliação de resumos | Documentos e resumos avaliados | A08; revisores | Summary, EvidenceReference, avaliações | Rubrica humana de factualidade/clareza | AO-05 |
| RR-005 | Avaliação de alertas | Eventos/alertas e feedback quando obtido | A09–A11; revisores | Alert, Validation, feedback | Pertinência, utilidade, carga e atraso definidos | AO-05 |
| RR-006 | Experimentos comparativos | Corpus/partições versionados | Agentes analíticos e RAG | Configurações e resultados experimentais | Baseline/LLM/RAG em condições comparáveis | AO-04/AO-05 |
| RR-007 | Desenho do corpus | Fontes selecionadas, anotações | Curadoria e avaliação | Manifesto/partições/guia de anotação | Vazamento, duplicação e concordância | AO-05 |
| OR-001 | Escopo de coleta | Fontes do piloto TBD | A01–A05 | Source e contrato de configuração | Revisão do recorte e amostra | AO-02/AO-03 |
| OR-002 | Dimensionamento | Carga definida do piloto | Todos; operação | Métricas/resultados de execução | Experimento de custo/latência após definir metas | AO-02/AO-05 |
| OR-003 | Política de domínio | Amostras e critérios especializados | A05/A09/A10 | Rótulos, Alert, Validation | Casos anotados e política de elegibilidade | AO-04/AO-05 |
| OR-004 | Governança | Termos de fonte e responsabilidades | Todos; responsáveis humanos | Políticas e controles TBD | Revisão de permissões/retenção/licença | AO-02 |
| OR-005 | Ambiente e interface | Necessidades dos usuários TBD | A11; orquestrador/operação | Deployment e canais TBD | Validação de ambiente e jornada definida | AO-02 |
| OR-006 | Ontologia | Vocabulários/exemplos TBD | A06/A07/A10 | Conceitos, menções e eventos | Amostras anotadas e ambiguidades | AO-04 |
| OR-007 | Stack e contratos | S1 e requisitos do piloto | Todos; adaptadores | Schemas/backends TBD | ADR, contratos e fluxo mínimo reproduzível | AO-02 |

## Cobertura e manutenção

Esta versão cobre FR-001–FR-013, NFR-001–NFR-010, RR-001–RR-007 e OR-001–OR-007: **37 requisitos**. A fundação local possui caminhos e testes na seção seguinte; não há resultados científicos. Ao implementar, acrescentar referência ao módulo, teste/experimento e evidência de conclusão; não remover as relações conceituais originais sem registrar motivo.

Uma associação a AO-05 representa contribuição à avaliação acadêmica, não avaliação já realizada. Participação de especialistas continua condicionada à disponibilidade documentada.

## Evidência técnica histórica — S7 / ADR-014 / P1-01 parcial

| Requisitos relacionados | Implementação | Verificação | Objetivo / limite |
|---|---|---|---|
| NFR-001/010; OR-007 | [contracts.py](../src/aries/contracts.py), [.python-version](../.python-version), [requirements.txt](../requirements.txt) | Testes offline e [ambiente reproduzível](development.md) | AO-02: fundação independente de SDK; não seleciona stack analítica ou persistência. |
| NFR-002/004 | RawDocument e ExecutionRecord v1 | [test_contracts.py](../tests/test_contracts.py): preservação literal, hash, datas e vínculo de reexecução | AO-05: prepara auditabilidade; não há análise científica ou idempotência em banco. |
| NFR-005/009 | [CLI local](../src/aries/__main__.py) | [test_cli.py](../tests/test_cli.py): saídas, falhas explícitas e ausência de corpo/URL/caminho em registros | AO-02/AO-05: diagnóstico local; sem retries ou backend de observabilidade. |
| RR-002 | ADR-014, roadmap, documentação de ambiente | Arquivos existentes e 15 testes executados com sucesso | AO-02: separação explícita entre fundação implementada e pipeline planejado. |

Em S7, FR-001/010/012 permaneceram Planned. S8 implementa o subconjunto local de FR-010 conforme a evidência seguinte.

## Evidência atual — S8 / Foundation COMPLETED

| Requisitos | Arquivos / decisão | Testes / evidência | Objetivo e limite |
|---|---|---|---|
| FR-010; NFR-001/010 | [repository.py](../src/aries/repository.py), [adapter SQLite](../src/aries/persistence/sqlite.py); ADR-005/015 | [test_repository.py](../tests/test_repository.py), uso pela CLI | AO-02: port próprio substituível; PostgreSQL apenas TARGET. |
| NFR-002/003/004 | RawDocument, snapshots/hash e observações; ADR-016 | Roundtrip, replay, nova versão, recolheita e fontes distintas | AO-03/AO-05: identidade e proveniência locais; sem matching cross-source. |
| NFR-005/009 | PersistenceError/StorageBusy, ExecutionRecord e CLI | Falhas, lock, rollback, corrupção, saída sanitizada e contadores | AO-02/AO-05: diagnóstico local, sem retries automáticos ou observabilidade IA. |
| OR-001/007; NFR-001/010 | ADR-004/006/008/015, architecture/technology-stack | Contratos e implementação revisados; nenhum SDK alvo instalado | AO-02: multi-fonte e dois horizontes; PubMed ainda Planned. |
| RR-002 | Roadmap, OQs, changelog e [ambiente](development.md) | 44 testes offline passaram; estado técnico separado do científico | AO-02: Foundation concluída não significa pipeline executado. |

FR-001/012 permanecem Planned. DocumentRepository prepara futura ingestão, sem
coletar ou agendar. Não há corpus real, modelo, embedding, avaliação científica ou
notificação; capacidade-alvo não foi marcada Implemented.

## Evidência S9 — P2-01

| Requisitos | Arquivos / decisão | Evidência e objetivo |
|---|---|---|
| FR-001; NFR-001/010 | [collection](../src/aries/collection/__init__.py), [PubMed](../src/aries/collection/pubmed.py), [ingestion](../src/aries/ingestion.py); ADR-018 | Testes de query, lotes e contrato multi-fonte; AO-02/AO-03; apenas PubMed técnico. |
| FR-010; NFR-002/003/004 | RawDocument v2 e repository existente | [test_pubmed.py](../tests/test_pubmed.py): identidade, metadata, texto, snapshots, leitura/replay; AO-03/AO-05. |
| NFR-005/006/007/009 | [HTTP](../src/aries/collection/pubmed_http.py), [CLI](../src/aries/pubmed_cli.py), ExecutionRecord v2; V5 | [test_pubmed_http.py](../tests/test_pubmed_http.py): limites, retries, falhas sanitizadas; acesso oficial documentado; AO-02/AO-03. |
| OR-007; NFR-001/004/010 | [pyproject](../pyproject.toml), [dependências](../requirements-dev.txt), [CI](../.github/workflows/ci.yml); ADR-017 | Ruff/mypy/pytest configurados e passando localmente; workflow remoto VERIFIED para c9a0334; evidência em development.md; AO-02/AO-05. |
| RR-002 | [Evidência de desenvolvimento](development.md) | 127 testes offline; smoke live PASSED; nenhuma avaliação científica. |

FR-001 passa a parcialmente Implemented; FR-012 e etapas analíticas continuam
Planned. Nenhum segundo collector ou tecnologia de IA incluído.


## Evidência S10 — P2-02

| Requisitos | Implementação / decisão | Verificação e limite acadêmico |
|---|---|---|
| FR-001; NFR-001/010 | [RSSCollector](../src/aries/collection/rss.py), [boundary](../src/aries/collection/__init__.py), [aplicação](../src/aries/ingestion.py); ADR-019 | [test_multisource.py](../tests/test_multisource.py): PubMed/RSS reais, transporte sintético, mesmo repository/SQLite; AO-02/AO-03. |
| FR-010; NFR-002/003/004 | RawDocument v2/schema 1 existentes; GUID/URL com source-id | [test_rss.py](../tests/test_rss.py) e integração: hash não une fontes, replay, metadata, snapshots e observações; AO-03/AO-05. |
| NFR-005/006/009 | [RSS HTTP](../src/aries/collection/rss_http.py), [CLI](../src/aries/rss_cli.py), ExecutionRecord | [test_rss_http.py](../tests/test_rss_http.py): timeout/status/redirects/Retry-After/limites; falha parcial e recibos; AO-02/AO-05. |
| NFR-007; OR-004 | [Condições ECDC](04-data-sources.md#verificação-oficial-rss-ecdc--s10--p2-02), OQ-013/OQ-021 | V6, smoke local sem publicar conteúdo; licença/retenção gerais OPEN; AO-03. |
| RR-002; OR-007 | Roadmap canônico e [evidência de execução](development.md) | 234 testes + 82 subtestes offline, checks e RSS live PASSED; CI remoto final e75126a VERIFIED posteriormente em S11 (Quality/run 36610733386). Sem avaliação científica. |

P2-02 COMPLETED; FR-001 continua parcial no catálogo completo. P3-01 ainda não havia sido implementado em S10; etapas
analíticas continuam futuras; nenhuma tecnologia-alvo foi instalada.


## Evidência S11 — P3-01

| Requisitos | Implementação / decisão | Verificação e objetivo |
|---|---|---|
| FR-002; NFR-001/010 | [Preprocessor](../src/aries/preprocessing/pipeline.py), [PreparedDocument](../src/aries/preprocessing/contracts.py); ADR-020 | [test_preprocessing.py](../tests/test_preprocessing.py): Unicode, markup, negação, símbolos, datas, idioma, ausências; AO-03/AO-04. |
| FR-010; NFR-002/003/004 | [Port preparado](../src/aries/preprocessing/repository.py), [SQLite derivado](../src/aries/persistence/prepared_sqlite.py) | [test_prepared_repository.py](../tests/test_prepared_repository.py): roundtrip, replay, histórico, hash/linhagem e conflitos; AO-02/AO-05. |
| NFR-001/002/005/006/009 | [Serviço](../src/aries/preprocessing/service.py), [CLI](../src/aries/prepare_cli.py), ExecutionRecord v1 | [test_preparation_service.py](../tests/test_preparation_service.py): ambos collectors reais, mesmo processamento, raw intacto, lote parcial, seleção limitada, logs seguros, erros; AO-02/AO-03/AO-05. |
| RR-002; NFR-004 | [Validação local](development.md#validação-local--s11--p3-01) e CI remoto P3-01 | 293 testes + 82 subtestes offline; Quality/run 36618576793 VERIFIED para 3fd4f31, sem smoke novo ou avaliação científica; AO-02/AO-05. |

FR-002 parcial no conjunto completo (detecção/tradução futuras). P3-01 COMPLETED
somente no alcance autorizado de preparação determinística; P4-01 não iniciado.
Event/semantic/cross-source deduplication NOT IMPLEMENTED / OUT OF SCOPE.


## Evidência S12 — P4-01 parcial

| Requisitos | Implementação / decisão | Verificação / objetivo |
|---|---|---|
| FR-003; NFR-001/010 | [Guia experimental](classification-task-v1.md), [contratos](../src/aries/classification/contracts.py), [baseline](../src/aries/classification/baseline.py); ADR-021 | test_classification.py; AO-02/AO-04, engenharia sem aprovação científica. |
| NFR-002/004/005/008/009 | [Serviço](../src/aries/classification/service.py), [CLI](../src/aries/classification_cli.py), ExecutionRecord | test_classification_service.py: collectors PubMed/RSS, mesma preparação/classificação, lineage, erros, replay e originais intactos; AO-02/AO-05. |
| RR-003/007; NFR-002/004 | [Corpus](../src/aries/classification/corpus.py), LabeledExample, protocolo de anotação/split | test_classification_corpus.py: schema, referências/versões, agrupamentos/splits, fixtures sintéticas; corpus científico ausente; AO-05. |
| RR-003/006; NFR-004 | [Harness](../src/aries/classification/evaluation.py) independente | test_classification_evaluation.py: matriz/denominadores/abstenções, indefinidos e comparações inválidas; sem ranking ou experimento; AO-05. |
| FR-002; NFR-002/004; RR-002 | NFC confirmado em ADR-020 e pipeline P3 preservado | test_unicode_policy.py, suíte P3/replay; nenhuma migração/hash alterado; AO-03/AO-05. |
| RR-002 | [Validação S12](development.md#validação-local--s12--p4-01), roadmap parcial | 365 testes + 82 subtestes offline; CI P3 verificado, CI P4 PENDING; avaliação científica NOT PERFORMED. |

## Fechamento S13 — saneamento de P4-01

| Requisito / objetivo | Alteração e evidência |
|---|---|
| NFR-004; RR-007; AO-05 | Guia imutável após primeiro uso humano real, editorial/semântico distintos; contratos existentes exigem label_guide_version. Guia atual NOT FROZEN. |
| RR-003/006; NFR-005/008; AO-05 | evaluation.py v2 + classification_cli.py: FN inclui abstenções, F1/null e macro B explícitos; erros contados sem métricas parciais. test_classification_evaluation.py e test_classification_service.py. |
| RR-002; NFR-004; AO-02/AO-05 | [Linhagem P3/CI](development.md#p3-01-commit-lineage--ci-evidence), fechamento Git/CI de engenharia P4; não equivale a conclusão científica. |

387 testes + 82 subtestes passaram localmente; baseline P1/P2/P3 e fixtures sintéticas
preservados. Nenhum corpus humano/modelo/benchmark/P4-01B/P5-01 nesta tarefa.

Engineering foundation CI remote VERIFIED: 46e1f66, Quality/run 36714051539,
sem promover P4-01 a COMPLETED; evidência em development.md.

## Evidência S14 — P4-01B

| Requisitos / objetivos | Implementação / decisão | Validação e limites |
|---|---|---|
| FR-003; RR-007; NFR-001/010; AO-02/AO-05 | [Protocolo](classification-annotation-protocol-v1.md), ADR-022, [contratos](../src/aries/annotation/contracts.py) | Manifesto e decisões versionadas; taxonomia continua provisória, nenhuma anotação real. |
| NFR-002/004/005; RR-007; AO-05 | [Workflow](../src/aries/annotation/workflow.py) | Referências exatas, import completo, adjudicação ligada a originais, bundle/fingerprints e escrita sem overwrite; test_annotation.py. |
| NFR-006/007; OR-004; AO-02/AO-03 | Export por allowlist e flags de governança | Unknown/internal/restricted/excluded não exportam texto; pseudônimos; termos continuam responsabilidade humana/OQ-021. |
| RR-003/006; NFR-004; AO-05 | split_version no report/CLI evaluate | Teste compara relatórios removendo só o novo metadado; fórmulas v2 e demais testes preservados. |
| RR-002; AO-02/AO-05 | [Validação S14](development.md#anotação-offline--p4-01b--s14) | Engenharia com fixtures sintéticas, sem agreement científico, coleta/modelo/P5. CI da nova alteração PENDING. |

## Evidência S15 — checkpoint humano e calibração P4-01B

| Requisito / objetivo | Artefato / mudança | Verificação e limite |
|---|---|---|
| FR-003; OR-001/003; RR-003/007; AO-05 | Guia/protocolo S15, ADR-023, OQ-007/008/011/014 CLOSED | Fronteira, recorte, amostragem e targets decididos; sem medir classifier ou concluir P4 |
| NFR-002/004/005; RR-007; AO-02/AO-03 | [selection.py](../src/aries/annotation/selection.py), [config](../config/calibration-selection-v1.json), manifest v2 | Testes de determinismo, raw/prepared, precisão/data, grupos transitivos, déficit e replay; não resolve aquisição histórica |
| NFR-006/007; OR-004; AO-02/AO-03 | [rights.py](../src/aries/annotation/rights.py), export cego | Direitos por artefato, reference_only, guards e ausência de notas/estratos/respostas no pacote; declaração não é verificação jurídica |
| RR-003/006/007; NFR-004; AO-05 | [review.py](../src/aries/annotation/review.py), ConsensusAdjudication | Rodada fechada, denominadores/kappa, consenso e unresolved bloqueado; originais preservados; primeiro uso exige nova versão semântica |
| RR-002; AO-05 | [test_scientific_calibration.py](../tests/test_scientific_calibration.py), [validação](development.md#calibração-científica--s15) | Apenas engenharia, sem labels humanos, corpus científico, agreement real ou experimento |

ADR-020/021/022 e evidências históricas preservados. NFC, bancos, baseline e evaluator
v2 não mudam. Direitos individuais e pool histórico são os bloqueios operacionais
atuais; a decisão humana metodológica não está mais pendente.

## Evidência S16 — aquisição histórica P4-01B

| Requisitos / objetivos | Implementação / decisão | Evidência e limite |
|---|---|---|
| FR-001/002; NFR-002/004/005; AO-03 | historical_acquisition.py, configuração versionada e clientes existentes | 80 frames PubMed, 5 lotes EFetch, 1 RSS; 250 referências reais; cobertura histórica parcial |
| OR-004; NFR-006/007; AO-02/AO-03 | ContentPermission, govern, ADR-024 | Projeção antes de persistir, annotation_display separado, hash observado; nenhum direito individual inventado |
| FR-003; RR-003/007; NFR-004; AO-05 | HistoricalCandidatePool, sampler S15, replacement.py | 0 elegíveis/0 de 60; déficit explícito. Reposição técnica mesma fonte/estrato, bloqueada após uso humano; nenhum label |
| RR-002/006; AO-05 | Cobertura e proposta IC documentadas | Totais descritivos, sem recall/precision/F1/agreement; evaluator v2 intacto |
| NFR-004/005; RR-002; AO-02/AO-05 | test_historical_acquisition.py, CLI, checks | [Evidência local/remota](development.md#aquisição-histórica--s16); fixtures ENGINEERING ONLY, corpus real fora do Git |

## S17 — reauditoria do eligible pool

| Incremento | Requisitos / objetivo | Implementação / evidência | Estado |
|---|---|---|---|
| Gate dp/pdat com datas preservadas | FR-001/002, NFR-002/004/005; AO-03 | [temporal](../src/aries/reaudit/temporal.py), recibos e 250 auditorias em [development](development.md#reauditoria-de-elegibilidade--s17) | Implemented; 138 exclusões S16 explicadas |
| Direitos por artefato e aquisição ECDC limitada | OR-004, NFR-006/007; AO-03/AO-05 | [rights](../src/aries/reaudit/rights.py), [ECDC](../src/aries/reaudit/ecdc.py), ADR-025 | Implemented; cobertura histórica PARTIAL |
| Funil/replay/quotas | FR-003 parcial, RR-003/007; AO-05 | [report](../src/aries/reaudit/report.py), [testes](../tests/test_reaudit.py), [método](eligibility-reaudit-v1.md) | 251 materializados/27 elegíveis; calibração NOT CREATED |
| relevance-ci-v1 | RR-003/007, OQ-014; AO-05 | [Política aceita](10-evaluation.md#política-de-ic95--decisão-s17) | Apenas documental/prospectiva; ciência NOT PERFORMED |

## Evidência S18 — expansão e sampler auditado

| Entrega | Requisito / objetivo | Evidência |
|---|---|---|
| Direitos por fonte + override | NFR-004/005/007; AO-03 | [policy.py](../src/aries/reaudit/policy.py), ADR-026 |
| Prefixo determinístico dos frames | FR-001/002, NFR-002/006; AO-03 | [expansion_plan.py](../src/aries/expansion_plan.py), configuração versionada |
| Vista, temporalidade e quotas | FR-003, RR-003/007; AO-05 | [audited.py](../src/aries/annotation/audited.py), [testes sintéticos](../tests/test_governed_expansion.py) |
| Funil real e bloqueio ECDC | P4-01B; AO-03/AO-05 | [execução S18](development.md#expansão-governada--s18); 67 elegíveis, calibração NOT CREATED |

Nenhum resultado de classificação, anotação humana, freeze, gold, split ou P5.

## Evidência S19 — capacidade histórica ECDC

| Requisito | Roadmap / objetivo | Evidência |
|---|---|---|
| FR-002; NFR-002/004/005 | P4-01B; AO-03/AO-05 | [Parser/recibos](../src/aries/ecdc_capacity/listing.py), [execução/replay](../src/aries/ecdc_capacity/workflow.py), [testes sintéticos](../tests/test_ecdc_capacity.py) |
| NFR-007; RR-007 | P4-01B; AO-03/AO-05 | Direitos artifact-rights-v2, overlay sem migração, sampler preservado; [ADR-027](15-decisions.md#adr-027--capacidade-histórica-ecdc-e-exaustão-controlada) |
| RR-002 | P4-01B; AO-05 | [Execução factual](development.md#capacidade-histórica-ecdc--s19): UNRESOLVED, 103 elegíveis, nenhuma seleção/ciência |

## Evidência S20 — margens e existência exata

| Requisito / objetivo | Decisão / implementação | Evidência e limite |
| --- | --- | --- |
| FR-003, RR-007; P4-01B / AO-05 | [ADR-028](15-decisions.md#adr-028--margens-de-calibração-e-prova-exata-de-viabilidade), [desenho v2](calibration-design-v2.md) | Revisão humana prospectiva; margens simultâneas, células diagnósticas |
| NFR-002/004/005; AO-03/AO-05 | [calibration_capacity](../src/aries/calibration_capacity/__init__.py), [solver](../src/aries/calibration_capacity/solver.py) | Vista/hash/gates/grupos preservados; prova exata sem IDs de amostra |
| RR-002/003/007, NFR-007; AO-05 | [testes sintéticos](../tests/test_calibration_capacity.py), [replay real offline](development.md#viabilidade-marginal-da-calibração--s20) | FEASIBLE sem ciência/seleção; S19 UNRESOLVED preservado, dados privados |

## Evidência S21 — seleção determinística e verificação independente

| Requisito / objetivo | Implementação / decisão | Evidência e limite |
| --- | --- | --- |
| FR-003, RR-007; P4-01B / AO-05 | [ADR-029/método](calibration-selection-v2.md), [selector](../src/aries/calibration_selection/selector.py) | Ranking histórico + existência residual; 60 selecionados, sem labels |
| NFR-002/004/005/006/007; AO-03/AO-05 | [Contrato](../src/aries/calibration_selection/__init__.py), [workflow](../src/aries/calibration_selection/workflow.py) | Vista/gates/grupos/direitos reabertos, hashes, opt-in e privacidade |
| RR-002/003/007; AO-05 | [Oráculos sintéticos](../tests/test_calibration_selection.py), [execução](development.md#seleção-determinística-da-calibração--s21) | Verificação lexicográfica e replay; não é agreement/avaliação; P4 parcial |

## Evidência S22 — pacotes privados e gate pré-anotação

| Requisito / objetivo | Implementação / decisão | Evidência e limite |
| --- | --- | --- |
| FR-003, RR-007; P4-01B / AO-05 | [ADR-030/método](annotation-packages-v1.md), [projeção](../src/aries/annotation_packages/__init__.py) | Mesmos 60 A/B, allowlist existente e mapping privado; sem labels |
| NFR-002/004/005/006/007; AO-02/AO-05 | [workflow](../src/aries/annotation_packages/workflow.py) | Reabre S21/auditorias, direitos/temporalidade, recibos, replay e permissões |
| RR-002; AO-05 | [testes](../tests/test_annotation_packages.py), [execução](development.md#pacotes-internos-e-gate-pré-anotação--s22) | Engenharia verificada não é anotação/avaliação; checkpoint humano pendente |

## Evidência S23 — checkpoint humano e ponte de respostas

| Requisito / objetivo | Implementação / decisão | Evidência e limite |
| --- | --- | --- |
| FR-003, RR-007; P4-01B / AO-05 | [ADR-031/contratos](preannotation-checkpoint-and-response-integration-v1.md), [checkpoint](../src/aries/annotation/checkpoint.py) | Readiness não aprova decisão humana; real PENDING |
| NFR-002/004/005/006/007; AO-02/AO-05 | [responses](../src/aries/annotation/responses.py), [I/O](../src/aries/annotation/response_io.py) | HumanAnnotation preservado, referências pelo mapping, histórico explícito e dados privados |
| RR-002/003; AO-05 | [fixtures](../tests/test_preannotation.py), [verificação](development.md#checkpoint-pré-anotação-e-integração--s23) | Engenharia testada não é anotação/agreement/avaliação; P4 parcial |

## Evidência S24 — apresentação e governança humana

| Requisito / objetivo | Implementação / decisão | Evidência e limite |
| --- | --- | --- |
| FR-003, RR-007; P4-01B / AO-05 | [ADR-032/método](reviewer-presentation-and-human-governance-v1.md), [contratos](../src/aries/reviewer_presentation/__init__.py) | Mesmo N=60/projeção, apresentação determinística distinta por slot |
| NFR-002/004/005/006/007; AO-02/AO-05 | [workflow](../src/aries/reviewer_presentation/workflow.py), [testes](../tests/test_reviewer_presentation.py) | Reabertura histórica, verificador sem builder, replay e privacidade |
| RR-002/003; AO-05 | [execução](development.md#apresentação-e-governança-humana--s24) | Engenharia não autoriza julgamento humano; governance/checkpoint PENDING, ciência futura |

## Evidência S25 — contratos provisórios separados

| Requisito / objetivo | Artefato | Evidência e limite |
| --- | --- | --- |
| FR-003 parcial, RR-002/007; AO-02/AO-04/AO-05 | [ADR-033/método](provisional-machine-labeling-v1.md), [contratos](../src/aries/provisional_labeling/contracts.py) | Projeção exata e provenance machine-only, sem labels reais ou RR-003 científico |
| NFR-002/004/005/006/007 | [verificador](../src/aries/provisional_labeling/verification.py), [I/O](../src/aries/provisional_labeling/workflow.py), [testes](../tests/test_provisional_labeling.py) | Schemas, hashes, recibos, privacidade, falhas, replay e histórico; sem ciência |

## Evidência técnica S26 — executor e seleção prospectiva

| Requisitos / objetivo | Implementação | Verificação / limite |
| --- | --- | --- |
| NFR-001/010, OR-007 / AO-02 | machine_executor port/descriptor/configuração | testes sintéticos; nenhum SDK/modelo adotado |
| NFR-002/004/005 / AO-05 | provenance/plano/âncora/verificador independente | replay, corrupção rehasheada, falhas/denominadores fixos |
| NFR-006/008 / AO-02/AO-04 | política local, G1–G12, driver restrito | recusa dados reais/leakage; isolamento real não atestado |
| FR-003, RR-002/006 / AO-04/AO-05 | benchmark sintético e ranking prospectivo | sem benchmark real ou RR-003 científico |

[Método/ADR-034](machine-executor-and-model-selection-v1.md),
[suíte](../tests/test_machine_executor.py), [execução](development.md#executor-local-e-seleção-prospectiva--s26).

## Evidência técnica S27 — provisionamento prospectivo

| Requisitos / objetivo | Artefato | Evidência / limite |
| --- | --- | --- |
| FR-003 parcial, RR-002/006; AO-04/AO-05 | [Método/ADR-035](machine-executor-candidate-provisioning-v1.md) | Mismatch de revisão, mínimos, NO_ELIGIBLE_WINNER; sem ciência |
| NFR-001/010, OR-007; AO-02 | [Adapter](../src/aries/candidate_provisioning/local.py) | CPU/GGUF, port próprio, nenhum SDK Python novo |
| NFR-002/004/005; AO-05 | [Verificador](../src/aries/candidate_provisioning/verification.py), [testes](../tests/test_candidate_plan.py) | Digests, hardware, licenças, plano/âncora/replay privados |
| NFR-006/008; AO-02/AO-04 | [Probes](../scripts/run_s27_preflight.py), [execução](development.md#provisionamento-prospectivo-de-candidatos--s27) | Rede/corpus isolados, apenas texto artificial |

## Evidência técnica S28 — benchmark prospectivo real

| Requisitos / objetivo | Implementação | Verificação / limite |
| --- | --- | --- |
| NFR-001/010, OR-007 / AO-02 | [Driver](../src/aries/model_benchmark/driver.py) | CPU stdlib, dois modelos S27, sem SDK novo |
| NFR-002/004/005 / AO-05 | [Controles](../src/aries/model_benchmark/control.py), [verificador](../src/aries/model_benchmark/verification.py) | Binding externo, replay canônico, raw outputs; não autentica pessoa |
| NFR-006/008 / AO-02/AO-04 | [Transporte](../src/aries/model_benchmark/transport.py) | Namespaces, rede/corpus inacessíveis, sem retries |
| FR-003 parcial, RR-002/006 / AO-04/AO-05 | [Método/ADR-036](machine-model-benchmark-and-selection-v1.md) | Mínimos antes do ranking; não encerra RR-003 científico |

[Testes](../tests/test_model_benchmark.py), [execução](development.md#benchmark-local-prospectivo--s28).

## S29 — decisão do modelo e gates de prontidão

FR-003 parcial, NFR-001/002/004/005/006/010 e OR-007 / AO-02/AO-04/AO-05 → P4-01/ADR-037 → initial_model/, config/initial-model-v1.json, scripts S29 → tests/test_initial_model.py. Verificação cobre contratos, privacidade e gates com fixtures; não demonstra qualidade do modelo. Reabertura histórica e gate real de capacidade em development.
[Contrato e limites S29](gpt-oss-20b-execution-and-readiness-v1.md).

## S30 — prontidão local protegida / AO-02, AO-04, AO-05

| Requisitos | Artefato | Evidência/limite |
| --- | --- | --- |
| NFR-002/004/007 | [Aquisição](../src/aries/local_readiness/artifact.py) | Revisão/tamanho/digest S29, pesos privados; sem nova seleção |
| NFR-005/006/009 | [Transporte](../src/aries/local_readiness/transport.py) | cgroup + namespaces, OOM/timeout/cancelamento, sem reasoning persistido |
| NFR-008/010, FR-003 parcial | [Contexto](../src/aries/local_readiness/context.py), [readiness](../src/aries/local_readiness/readiness.py) | Tokenizer separado de inferência; perfil reduzido não promove prontidão |
| NFR-002/004, RR-002 | [Verificação](../src/aries/local_readiness/verification.py), [testes](../tests/test_local_readiness.py) | Históricos preservados, sem avaliação científica |

[Comandos/resultados S30](development.md#provisionamento-local-protegido--s30).

## S31-P — integração funcional offline / AO-02, AO-03, AO-04, AO-05

| Requisitos | Implementação / evidência | Limite |
| --- | --- | --- |
| FR-001/002/003/010; NFR-001/010 | [Integração](../src/aries/functional_classification.py), serviços S11/S12 e Classifier existentes | Baseline funcional; P4 permanece parcial |
| NFR-002/003/004/005/008/009 | Recibos, snapshots, EvidenceSpan, JSON por execução; [testes](../tests/test_functional_classification.py) | Sem métricas científicas, promessas de produção ou novas tabelas |
| NFR-006/007; RR-007 | [Aquisição](../src/aries/functional_acquisition.py), direitos existentes, exclusão histórica e workspace privado | Amostra externa pequena; identidade exata não é deduplicação semântica |
| RR-002; AO-05 | [CLI](../src/aries/functional_cli.py), [demonstração e checks](development.md#classificação-funcional-offline--s31-p) | Não classifica os 60, não executa LLM/evaluator; S31/GCP separado |

## S37-P — seleção prospectiva / AO-02, AO-03, AO-04, AO-05

| Requisitos | Implementação | Evidência e limite |
| --- | --- | --- |
| FR-002/003/004/006/007/010; NFR-001/010 | [Extensão](../extensions/s37_p/workflow.py), componentes S11–S34 existentes | Execução serial sobre admissão, sem novo método científico |
| NFR-002/003/004/005/008; RR-007 | [Seleção](../extensions/s37_p/selection.py), [consulta](../extensions/s37_p/query.py) | Plano, lineage, referências/evidências e projeção lógica; não é bundle S35 |
| NFR-006/007; RR-002 | [Testes](../tests/test_s37_p.py), [método](functional-prospective-selection-v1.md) | Direitos/exclusões, falhas e corpus sintético; sem oito/60, GCP ou alerta |

[Resultados e checks](development.md#seleção-prospectiva-funcional--s37-p).
P4 permanece parcial; P5 científico NOT STARTED, A07 e OQ-009 pendentes.

## S37-GCP — adaptador técnico isolado / AO-04, AO-05

| Requisitos | Implementação / evidência | Limite |
| --- | --- | --- |
| FR-003; NFR-001/008/010 | [Classifier](../experimental/s37_gcp/adapter.py), [ADR-040](experimental-gcp-classifier-v1.md) | Port S12 preservado; P4 parcial |
| NFR-002/004/005/009 | [Prompt/parser](../experimental/s37_gcp/protocol.py), [CLI](../experimental/s37_gcp/smoke.py) | Identidade/spans/motivos, erros sem label, recibos; não é avaliação |
| NFR-006/007 | [Transporte](../experimental/s37_gcp/transport.py), allowlist de snapshots sintéticos | Loopback/chave privada, sem corpus/segredos/reasoning persistido |
| RR-002; NFR-004 | [Testes offline v1](../tests/test_s37_gcp.py), [execução](development.md#adaptador-experimental-gcp--s37-gcp) | V1 live: três contratos rejeitados; software/bundles S31–S36 preservados |
| FR-003; NFR-002/004/005/008/009; AO-04/05 | [Protocolo/localizador v2](../experimental/s37_gcp_v2/protocol.py), [runner](../experimental/s37_gcp_v2/smoke.py), [testes](../tests/test_s37_gcp_v2.py), [sessão v2](development.md#revalidação-live-controlada-v2--s37-gcp1) | VERIFIED OFFLINE / LIVE CONTRACT VALIDATION PASSED em três casos sintéticos; mesmos inputs/contratos, zero reparo, sem avaliação científica |
| NFR-005/006/007/009; AO-04 | [Receita da VM](../aries-gcp-endpoint/README.md), [operações](../aries-gcp-endpoint/gcp.sh), [guest](../aries-gcp-endpoint/guest/setup_vm.sh), [teste](../tests/test_gcp_endpoint.py) | Desenvolvimento manual; loopback/IAP, segredos/pesos privados, nenhuma produção ou execução automática |

## Complemento S43-M — integração contextual offline

S43-M conecta A05/FR-003, A06/FR-004 e A08/FR-006 ao consumo contextual no
LangGraph. Implementação extensions/s43_m; testes tests/test_s43_m.py; decisão
ADR-046. A09 experimental bloqueado, sem alteração da baseline FR-007,
S15/S17/S24/S25 ou SCI-Q01–Q09.
[Contrato e limites](contextual-multiagent-offline-v1.md).

## P0-B1-T — recuperação multiconsulta

RR-006 → [contrato prospectivo](multi-query-retrieval-v1.md) →
`extensions/multi_query/` + hook `extensions/s48/graph.py` →
`tests/test_multi_query.py`. Proveniência, cobertura e integração SIMULATED são
engenharia local; não promovem qualidade RAG, A09, S50/S51 ou execução real P0-B.
Evidência histórica S49 v18 continua na implementação e fingerprint originais.
P0-B1-D, checkpoint 30/10/2026: INDEX privado R1 verificado com MiniLM/ONNX real
e FAISS; extração editorial por faixas validada apenas com fixtures autorais.
[Contrato e gates](governed-multi-query-v1.md#index-r1-e-extração-editorial-prospectiva),
`tests/test_editorial_ranges.py`, `tests/test_governed_transport_limits.py`.
N1R continua bloqueado; N2/C1R sem novos snapshots; execução do lote não autorizada.

P0-B1-D, transição de versões: PREPARE/INDEX históricos →
[`p0-artifact-transition-v1`](governed-multi-query-v1.md#transição-governada-dos-artefatos-prepareindex)
→ `extensions/governed_multi_query/transition.py` →
`tests/test_artifact_transition.py`. O verificador original hash-pinned e as
interfaces correntes concordaram sobre quatro preparados, R1 e seu índice já
existente. Prova privada separada, direitos revalidados e
`execution_authorization=false`; nenhuma fase real, embedding ou agente executado.

# P0-B1-D — composição prospectiva de artefatos

| Evidência | Vínculo | Estado |
| --- | --- | --- |
| `p0-composed-manifest-v1` | três PREPAREs, seis posições e R1 existente | verificado com fixtures; real BLOCKED |
| `p0-prospective-use-rights-v1` | identidade, conteúdo, versão, PREPARE e operações locais | contrato verificado; nenhuma decisão real criada |
| `p0-reserved-inventory-v2` | EXCLUDE_RELATED e S51 NOT_CONSTITUTED | exclusões exatas exigidas; inventários históricos ainda não normalizados |
| `p0-composed-execution-v1` | mesmo StateGraph e `governed_multi_query` | projetável somente após todos os gates; EXECUTE_SIMULATED não autorizado |
