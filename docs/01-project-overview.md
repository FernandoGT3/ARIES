# Visão do projeto

## Problema e propósito

S1, pp.2–5, propõe um protótipo para acompanhar informação aberta relacionada à resistência antimicrobiana e emitir alertas úteis a pesquisadores e gestores do Instituto ARIES, sob a perspectiva de Saúde Única. O volume de fontes, idiomas, formatos e atualizações motiva triagem automatizada, mantendo revisão e vínculo à evidência.

O vínculo com UNIFESP e ARIES consta no PDF. O contexto FAPESP/CEPID aparece no histórico S3; não há documento administrativo anexado que estabeleça responsabilidades institucionais de desenvolvimento. O orientador é Marcos Gonçalves Quiles; não foi recuperado parecer seu aprovando esta arquitetura ou stack.

## Objetivos acadêmicos rastreáveis

IDs introduzidos nesta consolidação para representar os objetivos específicos de S1, pp.4–5:

| ID | Objetivo |
|---|---|
| AO-01 | Revisar vigilância digital, agentes e LLMs para detecção de eventos e alertas. |
| AO-02 | Estabelecer requisitos e projetar arquitetura e responsabilidades dos agentes. |
| AO-03 | Desenvolver coleta em fontes de notícias e repositórios científicos por APIs/scraping quando disponíveis. |
| AO-04 | Aplicar LLMs à classificação de relevância, extração de entidades e sumarização. |
| AO-05 | Avaliar classificação, resumos e utilidade dos alertas, com feedback especializado quando possível. |

Objetivo geral: desenvolver e avaliar um protótipo que monitore notícias, publicações e fontes abertas de AMR, apoiando o ARIES. Trata-se de objetivo futuro, não de resultado obtido.

## Escopo e fronteiras

Inclui notícias, pesquisa científica, boletins e informação institucional pertinente a AMR/One Health; triagem, entidades/eventos, resumos, prioridade e apresentação rastreável. PubMed foi escolhido em S8 como primeira fatia de uma arquitetura multi-fonte; S9 implementa a capacidade técnica com query configurável. S15/OQ-011 decidiu English, PubMed/ECDC e publicação 2025-01-01–2026-08-31 para classificação; S16 explicita ausência de filtro geográfico. Não há restrição de patógeno acrescentada. Outros estudos mantêm recorte próprio.

Não há requisito consolidado de diagnóstico individual, prescrição, vigilância laboratorial própria, confirmação automática de surto, inferência causal, estimativa de prevalência ou emissão autônoma de alertas públicos. Nenhum desses usos deve ser inferido da palavra “inteligente”.

## Públicos

Pesquisadores avaliam relevância e evidência; desenvolvedores implementam módulos e operação; agentes de programação precisam de regras explícitas; o TCC exige método, resultados reais e rastreabilidade. Perfis de acesso, usuários nomeados e responsáveis operacionais permanecem TBD.

## Método e estado

O método acadêmico de S1 organiza revisão da literatura, desenvolvimento experimental e avaliação. Os resultados preliminares são escopo, levantamento de fontes, arquitetura, agentes e estudo de ferramentas. S1 não apresenta dataset rotulado, protótipo, benchmarks ou experimentos. Posteriormente, S7 iniciou e S8 concluiu Foundation com contratos, persistência SQLite LOCAL/DEV e testes offline, descrita em [development.md](development.md); S9 acrescentou ingestão PubMed; S10, RSS; S11, preparação determinística. S12 implementa parcialmente P4-01 com guia provisório, contratos, baseline de regras e avaliação offline de engenharia. Não há corpus científico anotado ou avaliação científica executada; evidências de testes e smokes estão em development.md. O roadmap técnico detalha a continuidade, sem substituir o cronograma acadêmico histórico.

## Índice canônico

| Tema | Documento |
|---|---|
| Origem e grau de certeza | [00-context-sources.md](00-context-sources.md) |
| Supervisão prospectiva S41 (offline, live não autorizado) | [prospective-live-supervision-v1.md](prospective-live-supervision-v1.md) |
| Controle operacional S42 (offline, ensaio GCP pendente) | [gcp-operational-control-v1.md](gcp-operational-control-v1.md) |
| Piloto LLM controlado (plano, live não autorizado) | [experimental-llm-live-pilot-plan-v1.md](experimental-llm-live-pilot-plan-v1.md) |
| Ambiente local e comandos | [development.md](development.md) |
| Arquitetura | [ARCHITECTURE.md](../ARCHITECTURE.md) |
| Domínio e vocabulário | [02-domain-context.md](02-domain-context.md), [16-glossary.md](16-glossary.md) |
| Requisitos / rastreabilidade | [03-requirements.md](03-requirements.md), [traceability.md](traceability.md) |
| Fontes externas | [04-data-sources.md](04-data-sources.md) |
| Aquisição histórica do estudo | [historical-acquisition-v1.md](historical-acquisition-v1.md) |
| Evidência de elegibilidade S17 | [eligibility-reaudit-v1.md](eligibility-reaudit-v1.md) |
| Expansão governada e sampler auditado S18 | [governed-expansion-v1.md](governed-expansion-v1.md) |
| Capacidade histórica ECDC S19 | [ecdc-historical-capacity-v1.md](ecdc-historical-capacity-v1.md) |
| Margens de calibração e viabilidade S20 | [calibration-design-v2.md](calibration-design-v2.md) |
| Seleção determinística real S21 | [calibration-selection-v2.md](calibration-selection-v2.md) |
| Pacotes internos e gate pré-anotação S22 | [annotation-packages-v1.md](annotation-packages-v1.md) |
| Agentes e contratos propostos | [05-agent-system.md](05-agent-system.md) |
| Pipeline | [06-data-pipeline.md](06-data-pipeline.md) |
| LLM e RAG | [07-llm-strategy.md](07-llm-strategy.md), [08-rag-strategy.md](08-rag-strategy.md) |
| Dados | [09-data-model.md](09-data-model.md) |
| Avaliação | [10-evaluation.md](10-evaluation.md) |
| Tarefa/guia de classificação experimental | [classification-task-v1.md](classification-task-v1.md) |
| Preparação científica para discussão do TCC II (decisões pendentes) | [scientific-classification-preparation-v1.md](scientific-classification-preparation-v1.md) |
| Corpus e protocolo de anotação independente | [classification-annotation-protocol-v1.md](classification-annotation-protocol-v1.md) |
| Segurança | [11-security-privacy.md](11-security-privacy.md) |
| Operação | [12-observability.md](12-observability.md), [13-deployment.md](13-deployment.md) |
| Planejamento e decisões | [14-roadmap.md](14-roadmap.md), [15-decisions.md](15-decisions.md), [open-questions.md](open-questions.md) |
| Tecnologias | [technology-stack.md](technology-stack.md) |
| Bibliografia e auditoria | [references.md](references.md), [context-audit.md](context-audit.md) |

## Estado S23 — preparação do checkpoint humano

[Checkpoint e integração explícita](preannotation-checkpoint-and-response-integration-v1.md) centralizam contrato, governança e
limites da ponte S22→HumanAnnotation. Infraestrutura implementada; decisão real
PENDING, Ready for Human Annotation=NO. Engineering readiness não equivale a uso
humano. Anotação/agreement/avaliação continuam não executados; P4 parcial/P5 não iniciado.

## Estado S24 — apresentações independentes, autorização pendente

[ADR-032/apresentação e governança](reviewer-presentation-and-human-governance-v1.md) preserva os 60 S21 e a projeção
S22, com novas ordens determinísticas por reviewer. S23 PENDING original permanece;
decisão posterior REJECTED refere-se à liberação daquela configuração. Novo
checkpoint S24 PENDING, sem entrega/anotação/import ou ciência.

## Continuidade S25

[Rotulagem provisória machine-only](provisional-machine-labeling-v1.md) é o documento
canônico dos contratos, governança prospectiva e proteção contra leakage S25.
Harness implementado; labels reais NOT CREATED. Não substitui reviewers humanos,
referência científica ou avaliação AO-05; executor/modelo permanecem abertos.

## S26 — executor machine-only e seleção de modelo

Documento canônico: [machine-executor-and-model-selection-v1.md](machine-executor-and-model-selection-v1.md).
Contribui a AO-02/AO-04/AO-05 com interfaces, rastreabilidade e decisão prospectiva,
sem resultado científico. OQ-002 parcialmente resolvida; modelo/runtime continuam
abertos até benchmark autorizado, independente dos 60. P4 parcial/P5 não iniciado.

## S27 — provisionamento prospectivo de candidatos

Contrato canônico: [candidatos/preflight/plano](machine-executor-candidate-provisioning-v1.md).
Evidências, hashes, comandos e limites: [development](development.md#provisionamento-prospectivo-de-candidatos--s27).
Dois candidatos, nenhum vencedor/benchmark/passe real; ciência e governança humana preservadas.

## S28 — benchmark real de engenharia

Documento canônico: [benchmark e seleção](machine-model-benchmark-and-selection-v1.md).
Driver local sobre o mesmo plano de candidatos S27, com novo binding de software,
âncora externa, serialização canônica e reabertura independente. Estado observado
e resultados em [development](development.md#benchmark-local-prospectivo--s28).
AO-02/AO-04/AO-05 no alcance técnico; não encerra avaliação científica.

## S29 — decisão do modelo e gates de prontidão

Modelo inicial decidido pelo projeto: gpt-oss-20b. OQ-002 RESOLVED, execução PENDING. S28 sem vencedor preservado. Adapter e controles novos; pesos completos, VM, preflight e gate real pendentes.
[Contrato e limites S29](gpt-oss-20b-execution-and-readiness-v1.md).
