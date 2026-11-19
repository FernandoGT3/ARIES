# TCC II — estrutura acadêmica e matriz de evidências (proposta v1)

**Status:** PROPOSTA de 17/11/2026 para redação; não é texto final. Usa apenas evidências
existentes. A D4 está **implementada e verificada offline**, com demonstração de dois ciclos sobre
fixture autoral ([D4](tcc2-d4-monitoring-cycle-proposal-v1.md)); os pontos marcados "D4"
usam essa evidência funcional. **D3 × D4:** a D3 demonstra o portal sobre registros já
selados do E23 (C0, C1-v2, C1-v3, A09 consultiva) — evidência de apresentação e
rastreabilidade de resultados experimentais; a D4 demonstra recorrência local controlada
sobre uma fixture autoral de três itens, sem E23 — evidência de orquestração, deduplicação
e persistência, com prioridade S34 e não A09 consultiva. As duas populações não se misturam
e nenhuma é avaliação científica.

**Estado do monitoramento para a redação:**

| Item | Estado |
| --- | --- |
| D4 núcleo | Implementado e demonstrado (dois ciclos numa execução, fixture autoral) |
| FR-012 | Parcialmente atendido por recorrência local supervisionada |
| Agendamento segunda/quarta/sexta pela manhã (`America/Sao_Paulo`) | [D4-S](tcc2-d4-monitoring-cycle-proposal-v1.md#13-d4-s--agendamento-do-monitoramento) implementada em código e testada com relógio simulado; calendário 08:00 aprovado; [homologação](tcc2-d4s-homologation-runbook-v1.md) preparada; não ativada nem comprovada por disparo real |
| Coleta real automática | Não autorizada nesta entrega |
| Origem da frequência | Periodicidade geral prevista no TCC I; segunda/quarta/sexta pela manhã informada depois pelo responsável |
| Monitoramento contínuo em produção | Fora do escopo |
| Resultados D4 | Funcionais, não científicos |

Regras transversais: separar resultados de
engenharia e experimentais; preservar o resultado negativo da C1-v3 e a classificação
`EXPLORATORY_AUTOMATED_JUDGE_NOT_GOLD`; não afirmar superioridade do C0, validação
epidemiológica nem melhoria da vigilância.

## 1. Introdução

| Subseção | Conteúdo | Evidências e fontes | Tabelas/figuras | Limitações | D4 |
| --- | --- | --- | --- | --- | --- |
| 1.1 Contexto | AMR, Saúde Única, volume de informação aberta, papel do ARIES | TCC I (S1 pp.2–4); [domínio](02-domain-context.md) | — | Projeto de apoio à pesquisa, não diagnóstico | — |
| 1.2 Problema e motivação | Triagem de fontes heterogêneas com rastreabilidade | S1; [visão](01-project-overview.md) | — | — | — |
| 1.3 Objetivos | Geral e AO-01…AO-05, com o que foi atingido | [visão](01-project-overview.md) | Quadro dos objetivos | Distinguir proposto × realizado | AO-03 |
| 1.4 Contribuições | Protótipo multiagente rastreável, avaliação pré-registrada, resultado negativo, A09 consultiva, demonstração | Síntese, D3 | — | Contribuições de engenharia ≠ validação científica | D4 |
| 1.5 Organização | Roteiro dos capítulos | — | — | — | — |

## 2. Fundamentação teórica

| Subseção | Conteúdo | Fontes | Tabelas/figuras | Limitações |
| --- | --- | --- | --- | --- |
| 2.1 AMR e Saúde Única | Conceitos, gene × fenótipo × infecção | [referências](references.md), OMS | — | — |
| 2.2 Vigilância digital e epidemic intelligence | Sistemas de vigilância baseada em eventos | TCC I (12 referências) — **atualizar** | Quadro comparativo de sistemas | Revisão do TCC I precisa ser atualizada (AO-01) |
| 2.3 LLMs para classificação, extração e sumarização | Estado da arte, alucinação, saídas estruturadas | Atualizar | — | — |
| 2.4 Sistemas multiagentes e orquestração | Agentes lógicos, LangGraph/LangChain | [stack](technology-stack.md), ADR-045 | — | — |
| 2.5 RAG | Recuperação como apoio, não como prova | [RAG](08-rag-strategy.md) | — | Benefício não medido neste trabalho |
| 2.6 Avaliação sem referência gold | Concordância, juiz automatizado, pré-registro | [Q-v2](s51-c1v3-q-v2-protocol-v1.md), [E1](s51-c1v3-preregistration-e1-v1.md) | — | Juiz automatizado não é especialista |

## 3. Metodologia

| Subseção | Conteúdo | Evidências | Fontes técnicas | Tabelas/figuras | Limitações | D4 |
| --- | --- | --- | --- | --- | --- | --- |
| 3.1 Natureza e delineamento | Pesquisa aplicada, desenvolvimento experimental e avaliação exploratória (Protocolo A) | Protocolo A | [proposta científica](scientific-evaluation-post-v18-proposal.md) | — | Sem Protocolo B | — |
| 3.2 Requisitos e rastreabilidade | FR/NFR/RR e matriz | Requisitos atualizados | [requisitos](03-requirements.md), [rastreabilidade](traceability.md) | Tabela FR × estado | — | FR-012 |
| 3.3 Fontes e aquisição | PubMed, RSS (ECDC), aquisição histórica S16–S19; E23 por referência | Coletores e smokes | [fontes](04-data-sources.md), [aquisição](historical-acquisition-v1.md) | Tabela de fontes | E23 não passou pelos coletores | Coleta orquestrada |
| 3.4 Preparação | NFC, identidade por hash, linhagem | ARIE/1, ARIP/1 | [pipeline](06-data-pipeline.md) | — | Sem tradução | — |
| 3.5 Corpus E23 | Seleção determinística, estratos, direitos, P13/P10/P7 | Freeze `67009260…` | [Protocolo A v2](s51-a-protocol-a-v2.md) | Tabela de populações | Conjunto de desenvolvimento | — |
| 3.6 Condições C0, C1-v2, C1-v3 | Regras × `gpt-oss-20b`; pré-registro E1, variantes V1/V2 | Fechamentos | [C1-v2](s51-b-c1-c1v2-closure-v1.md), [E1](s51-c1v3-preregistration-e1-v1.md) | Tabela de condições | Uma rodada C1-v3 | — |
| 3.7 Modelo e execução | `gpt-oss-20b`, VM supervisionada, preflight exato, ledger, zero retry | S41/S49, ledger | [S49](s49-generative-convergence-v1.md), [escopo C1-v3](s51-c1v3-execution-scope-proposal-v1.md) | Figura do ciclo de sessão | Custos não medidos em dinheiro | — |
| 3.8 Contratos e persistência | Evidência literal, validação estrutural, selos, reabertura | Testes de integridade | [ARCHITECTURE](../ARCHITECTURE.md) | — | Integridade ≠ qualidade | — |
| 3.9 Avaliação Q-v2 | Estágios A, B1, B2, revelação; cegamento instrucional | Selos Q-v2 | [protocolo Q-v2](s51-c1v3-q-v2-protocol-v1.md) | Figura dos estágios | Avaliador único, sem gold | — |
| 3.10 A09 consultiva | Política S34, encaminhamento, derivação posterior | A09-P2 `1bdbe092…` | [A09](a09-consolidation-v1.md) | — | Não é risco | — |
| 3.11 Orquestração | Grafo S42-M (fixtures) × pipeline do E23 (chamadas diretas) | S42-M, S49 v18, P0-B2 v8 | [grafo](functional-multiagent-graph-v1.md) | Figura dos grafos | LangGraph com LLM só em fixtures | Grafo de ciclos |
| 3.12 Demonstração | D3 (portal, registros E23 selados) e D4 (ciclos, fixture autoral) | D3: verificação em navegador; D4: execução, reabertura e testes | [D3](tcc2-d3-demonstration-v1.md), [D4](tcc2-d4-monitoring-cycle-proposal-v1.md) | — | Funcional, não científica; populações distintas | Ciclos |

## 4. Implementação do protótipo

| Subseção | Conteúdo | Evidências | Fontes | Tabelas/figuras | Limitações | D4 |
| --- | --- | --- | --- | --- | --- | --- |
| 4.1 Arquitetura | Camadas e agentes A01–A11; implementado × conceitual | Código e ADRs | [ARCHITECTURE](../ARCHITECTURE.md), [agentes](05-agent-system.md) | Figura de arquitetura atualizada | A10/A11 conceituais | Orquestrador |
| 4.2 Coleta e preparação | Coletores, ingestão idempotente, preparação | Testes | [development](development.md) | — | — | Ciclo |
| 4.3 Agentes de análise | A05/A06/A08 (regras e LLM), contratos e parsers | C0, C1-v2, C1-v3 | [S49](s49-generative-convergence-v1.md) | Tabela de contratos | — | — |
| 4.4 Orquestração LangGraph | StateGraph S42-M; S49 LLM em fixtures | S49 v18, P0-B2 v8 | [S42-M](functional-multiagent-graph-v1.md) | Figura do grafo | — | Grafo de ciclos |
| 4.5 Execução supervisionada em nuvem | S41/S42/S43, ledger, encerramento confirmado | Sessões `TERMINATED` | [C1-v2](s51-b-c1-c1v2-closure-v1.md) | — | — | — |
| 4.6 Persistência e auditoria | Selos, escrita única, reabertura, ponte histórica A09-P2 | Testes | [A09-P2](a09-p2-derived-assessments-v1.md) | — | — | Livro D4 |
| 4.7 Priorização A09 | S34, P1/P2/P3 | 46 avaliações | [A09](a09-consolidation-v1.md) | — | — | — |
| 4.8 Portal | React/S38, vistas S51, fila A09, URL original | D3 | [D3](tcc2-d3-demonstration-v1.md) | Capturas de tela | Orca não realizado | — |
| 4.9 Qualidade de software | Testes, CI, ruff/mypy | 3.286 Python, 359 frontend | [development](development.md) | Tabela de testes | — | Testes D4 |

## 5. Resultados

### 5.1 Resultados de engenharia

| Resultado | Evidência | Fonte | Tabela/figura | Limitação |
| --- | --- | --- | --- | --- |
| Execução sobre documentos reais | C0 23/23; C1-v2 23/23 sessões; C1-v3 31 chamadas | [síntese](s51-protocol-a-results-synthesis-v1.md) | Tabela operacional | Não é qualidade |
| Integridade e reabertura | Selos, recibos, ponte A09-P2 | [r1](s51-c1v3-r1-results-v1.md), [A09-P2](a09-p2-derived-assessments-v1.md) | — | — |
| Priorização A09 | C0 11 `S34_COMPATIBLE` (score 1), 7, 5; C1-v2 9/7/6/1 sem score | [A09](a09-consolidation-v1.md) | Tabela | Fila não discrimina os 11 |
| Portal e demonstração | D3 verificada (desktop e mobile) | [D3](tcc2-d3-demonstration-v1.md) | Capturas | Funcional |
| Testes | 3.286 Python, 359 frontend, layout 204 | [development](development.md) | — | Testes ≠ métricas científicas |
| Monitoramento recorrente (D4) | Dois ciclos: 3 novos processados no ciclo 1 (A05 2 relevantes/1 irrelevante; S34 1, 1, 0); 3 duplicados e 0 processados no ciclo 2; reabertura idêntica | [D4](tcc2-d4-monitoring-cycle-proposal-v1.md) | Tabela de ciclos e figura do grafo de ciclos | Fixture autoral (não E23); recorrência local controlada, não agendamento autônomo; ao menos uma vez após falha; score S34, não A09 consultiva |

### 5.2 Resultados experimentais

| Resultado | Evidência (k/n) | Fonte | Tabela/figura | Limitação |
| --- | --- | --- | --- | --- |
| A05: concordância C0 × C1-v2 | 16/17 decididos; κ 0,88 | [comparação](s51-b-c0-c1v2-comparison-v1.md) | Tabela cruzada | Concordância ≠ acurácia |
| A06/A08: aceitação estrutural | C1-v2 A06 7/13 (6 vazios), A08 2/7 | [síntese](s51-protocol-a-results-synthesis-v1.md) | Tabela | Validade estrutural |
| Q-v2 exploratório | C0 9/10 (P10); C1-v2 1/13; C1-v3 ≤ 4/13 | [r1](s51-c1v3-r1-results-v1.md) | Tabela por condição | Populações não pareadas; juiz automatizado |
| Seleção C1-v3 | `NONE_ELIGIBLE_AND_SATISFACTORY`; P/P+V2 reprovam C2/C3; P+V1/P+V1+V2 reprovam C1/C3 | [r1](s51-c1v3-r1-results-v1.md) | Quadro de critérios | Uma rodada |
| Falhas e custos | Tokens, falhas operacionais, incidentes | Fechamentos | Tabela | Custo em dinheiro não medido |

## 6. Discussão

| Tema | Conteúdo | Evidências |
| --- | --- | --- |
| Aderência ao TCC I | O que foi entregue por objetivo; lacuna de monitoramento (D4) | Matriz da seção 8 |
| Viabilidade de multiagentes com LLM | Operação governável, mas baixa aceitação estrutural | C1-v2, C1-v3 |
| Extração e sumarização | Vazios injustificados, evidência literal, resumos sem frase | r1, Q-v2 |
| Resultado negativo | Valor do pré-registro; nenhuma escolha a posteriori | E1, r1 |
| Evidência verificável | Contratos literais como requisito de confiança | Contratos |
| Priorização consultiva | Apoio à triagem, não risco; sem discriminação no C0 | A09 |
| Limites do E23 e ausência de gold | Conjunto de desenvolvimento | Síntese |
| Ausência de especialistas (H2) | Limitação declarada | Roadmap |
| RAG | Implementado, não medido no E23 | S48/S49 |
| Monitoramento e notificações | D4 demonstra recorrência local supervisionada; agendamento seg/qua/sex (D4-S) implementado em código, não ativado nem comprovado por disparo real; coleta real de fontes, monitoramento contínuo e notificações ficam como trabalho futuro | D4, D4-S |
| Evolução | Novas condições pré-registradas, avaliação humana, novas fontes | — |

## 7. Limitações, conclusões e trabalhos futuros

Limitações e ameaças: sem gold; sem especialistas (H2); juiz automatizado único, mesma
família do desenvolvimento, cegamento instrucional; E23 pequeno e de desenvolvimento; uma
rodada; RAG não medido; LangGraph com LLM só em fixtures; sem notificações; monitoramento só
local, supervisionado e sobre fixture autoral (D4), sem disparo real do agendamento seg/qua/sex (D4-S implementada, não ativada); Orca não realizado; lotes S50 de demonstração incompatíveis.

Conclusões: responder a cada objetivo sem extrapolar. Trabalhos futuros: C1 nova com
pré-registro próprio, A09-P4, avaliação humana, RAG comparado, agendamento real e
notificações com aprovação (A10/A11), novas fontes e idiomas.

## 8. Matriz de evidências por objetivo

| Objetivo | Seções | Evidência principal | Situação |
| --- | --- | --- | --- |
| AO-01 | 2 | Referências do TCC I | Atualizar revisão |
| AO-02 | 3.2, 4.1 | Requisitos, ADRs, arquitetura | Atendido |
| AO-03 | 3.3, 4.2, 5.1 | Coletores, ingestão, ciclo D4 | Demonstrado localmente (replay, recorrência supervisionada); agendamento seg/qua/sex implementado em código, não ativado (D4-S); sem monitoramento contínuo |
| AO-04 | 3.6–3.7, 4.3, 5.2 | C0, C1-v2, C1-v3 | Executado; qualidade baixa registrada |
| AO-05 | 3.9–3.10, 5.2, 6 | Q-v2, A09 | Exploratório; sem especialistas |
