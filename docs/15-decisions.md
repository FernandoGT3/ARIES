# Decisões arquiteturais — ADR

Registros criados em **2026-09-28**. A data abaixo é a do registro documental; não atribui retroativamente uma aprovação formal às discussões de junho. `Established concept` significa apoio explícito no TCC; `Accepted` em ADR-010 refere-se somente à instrução atual do usuário. Nenhum ADR afirma componente implementado ou tecnologia Selected.

## ADR-001 — Foco em AMR e Saúde Única

**Status:** Established concept.

**Date:** 2026-09-28 (registro; data original de decisão formal, quando aplicável: TBD).

**Context:** Monitoramento manual de fontes heterogêneas é insuficiente no contexto apresentado.

**Decision:** Estruturar protótipo para fontes abertas, AMR/One Health e apoio a pesquisadores/gestores.

**Alternatives:** Escopo mais amplo de doenças não foi escolhido como objetivo principal.

**Consequences:** Recorte do piloto precisa ser delimitado; não implica diagnóstico ou prescrição.

**References:** S1 pp.2–5; AO-01 a AO-05; OQ-011.

## ADR-002 — Separar TCC I conceitual da implementação

**Status:** Established concept.

**Date:** 2026-09-28 (registro; data original de decisão formal, quando aplicável: TBD).

**Context:** Resultados preliminares não contêm código ou experimentos.

**Decision:** Registrar a etapa como definição conceitual/metodológica; execução e avaliação são continuidade.

**Alternatives:** Tratar resultados esperados como executados foi explicitamente excluído.

**Consequences:** Nenhum módulo recebe status Implemented sem evidência; cronograma não prova execução.

**References:** S1 pp.6,11; S2/S3; RR-002; OQ-019.

## ADR-003 — Agentes especializados em camadas

**Status:** Established concept.

**Date:** 2026-09-28 (registro; data original de decisão formal, quando aplicável: TBD).

**Context:** Coleta, análise e apresentação têm responsabilidades diferentes.

**Decision:** Preservar onze agentes lógicos, incluindo normalização, mais serviços transversais de persistência/orquestração/RAG.

**Alternatives:** Granularidade de processos e frameworks permanece aberta.

**Consequences:** Permite evolução incremental; não exige microserviços ou um LLM por agente.

**References:** S1 pp.7–10; FR-001 a FR-012; OQ-004.

## ADR-004 — Fontes do primeiro piloto

**Status:** Proposed.

**Date:** 2026-09-28 (registro; data original de decisão formal, quando aplicável: TBD).

**Context:** Lista ampla de fontes precisa virar recorte executável.

**Decision:** Ainda não há conjunto final. Considerar o grupo priorizado em S1 e selecionar acesso viável com contrato verificável.

**Alternatives:** RSS, NewsAPI, PubMed API e Europe PMC; demais fontes conforme necessidade.

**Consequences:** Escolha determina fixture, coleta, licenças e cobertura.

**References:** S1 pp.6–7; FR-001; OQ-001/OQ-011/OQ-013.

## ADR-005 — Persistência principal

**Status:** Open.

**Date:** 2026-09-28 (registro; data original de decisão formal, quando aplicável: TBD).

**Context:** Figura indica banco relacional; texto mantém MongoDB ou PostgreSQL.

**Decision:** TBD. Preservar modelo lógico sem impor banco ou duplicar backends por inferência.

**Alternatives:** MongoDB ou PostgreSQL; armazenamento bruto e índice vetorial definidos separadamente.

**Consequences:** Schemas e migrações aguardam decisão; proveniência continua sendo requisito.

**References:** S1 p.8 e Figura 1; FR-010; OQ-003/OQ-020.

## ADR-006 — RAG como apoio rastreável à análise

**Status:** Established concept; implementation Open.

**Date:** 2026-09-28 (registro; data original de decisão formal, quando aplicável: TBD).

**Context:** S1 incorpora recuperação de contexto e embeddings à arquitetura.

**Decision:** Manter capacidade conceitual de RAG; especificação/ativação por tarefa e momento de implementação dependem de avaliação.

**Alternatives:** Baseline sem RAG; FAISS candidato; recursos de produção futuros.

**Consequences:** Corpus/recuperação têm de ser auditáveis; RAG não garante verdade e não bloqueia o baseline inicial.

**References:** S1 pp.4,7–9,11; FR-011; OQ-005.

## ADR-007 — Modelos e adaptação

**Status:** Open.

**Date:** 2026-09-28 (registro; data original de decisão formal, quando aplicável: TBD).

**Context:** Existem candidatos generalistas e especializados, sem experimento comparativo.

**Decision:** LLM/variante/provedor TBD. QLoRA permanece possibilidade futura, não requisito de início.

**Alternatives:** Llama 3 ou equivalente; BioBERT/SciBERT para tarefas compatíveis; baselines tradicionais.

**Consequences:** Seleção depende de qualidade, idiomas, licença, custo e recursos.

**References:** S1 pp.3,8; S2; OQ-002/OQ-007.

## ADR-008 — Orquestração e fila

**Status:** Open.

**Date:** 2026-09-28 (registro; data original de decisão formal, quando aplicável: TBD).

**Context:** Scheduler/fila aparecem na figura, mas texto adia complexidade distribuída.

**Decision:** Manter agendamento, estado e reprocessamento como responsabilidades; mecanismo e necessidade de broker TBD.

**Alternatives:** LangChain/LangGraph, CrewAI; execução modular simples proposta; distribuição posterior.

**Consequences:** Não adicionar broker obrigatório ao piloto sem necessidade; preservar idempotência e erros.

**References:** S1 pp.7–8,10–11; FR-012; OQ-004.

## ADR-009 — Rastreabilidade e revisão de alertas

**Status:** Established concept; policy Open.

**Date:** 2026-09-28 (registro; data original de decisão formal, quando aplicável: TBD).

**Context:** Saídas incorretas de IA são relevantes no domínio de saúde pública.

**Decision:** Conservar fonte/trecho/entidades/critérios; manter revisão humana, sobretudo para alertas de maior prioridade. Fluxo final segue prioridade candidata → validação → notificação.

**Alternatives:** Checagens automáticas e revisor LLM podem apoiar; não equivalem a confirmação humana.

**Consequences:** Política de elegibilidade, responsáveis, pesos e limiares precisam ser definidos.

**References:** S1 Figura 1, pp.10–11; S2; FR-007/FR-008; OQ-009.

## ADR-010 — Documentação como contexto persistente

**Status:** Accepted — current user instruction.

**Date:** 2026-09-28 (registro; data original de decisão formal, quando aplicável: TBD).

**Context:** O usuário quer evitar reconstruir o contexto em cada sessão do Codex.

**Decision:** Manter AGENTS, arquitetura, decisões e docs com precedência explícita, rastreabilidade e atualização junto das mudanças.

**Alternatives:** Dependência exclusiva de histórico externo não atende à solicitação.

**Consequences:** Este pacote passa a registrar contexto disponível e incertezas; não declara homologação institucional.

**References:** S2/S5/S6; AGENTS.md; RR-002.

## ADR-011 — Implantação mínima e evolução

**Status:** Open.

**Date:** 2026-09-28 (registro; data original de decisão formal, quando aplicável: TBD).

**Context:** Não há infraestrutura selecionada; S1 recomenda viabilidade acadêmica.

**Decision:** TBD. Começar com a menor topologia que permita validar o piloto é proposta, sem selecionar cloud/container.

**Alternatives:** Local, container ou hospedagem; distribuição futura se necessária.

**Consequences:** Não há deploy, URLs de aplicação ou SLOs a anunciar.

**References:** S1 p.11; OQ-014/OQ-015.

## ADR-012 — Protocolo de avaliação

**Status:** Proposed.

**Date:** 2026-09-28 (registro; data original de decisão formal, quando aplicável: TBD).

**Context:** S1 fornece objetivos qualitativos e áreas de avaliação, sem protocolo detalhado.

**Decision:** Propor corpus rotulado, baselines, partições sem vazamento e métricas específicas; valores-alvo TBD.

**Alternatives:** Avaliação qualitativa e quantitativa complementares; comparação RAG somente quando aplicável.

**Consequences:** Resultados futuros devem reportar denominadores, versões, incerteza e limites; feedback não está garantido.

**References:** S1 p.5; S2; RR-003 a RR-007; OQ-007.

## ADR-013 — Separar eixos científicos e operacionais

**Status:** Proposed.

**Date:** 2026-09-28 (registro; data original de decisão formal, quando aplicável: TBD).

**Context:** Briefings sugerem maior granularidade de evidência/eventos; o modelo do TCC ainda é conceitual.

**Decision:** Propor separação entre relevância, confiança do extrator, status da evidência, prioridade, validação e execução.

**Alternatives:** Taxonomia e ciclo de eventos a definir com exemplos/apoio especializado.

**Consequences:** Impede interpretar prioridade como confirmação; não formaliza ontologia clínica.

**References:** S4 parcial; S2; FR-013; OQ-008/OQ-010.

## Atualização

Preserve o registro de decisões substituídas, indicando novo ADR e motivo. Para fechar uma decisão Open, registrar quem/qual tarefa a decidiu, data, critérios e efeito nos requisitos/contratos. A atualização deve refletir implementação real quando houver e manter [open-questions.md](open-questions.md) sincronizado.
