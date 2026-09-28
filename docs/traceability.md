# Matriz de rastreabilidade

## Convenções

Cada linha relaciona requisito → componente → fonte → agente → armazenamento → avaliação → objetivo acadêmico. **Todas as associações técnicas são planejadas/propostas; não demonstram implementação.** O armazenamento é lógico, não tabela física. Fonte de documento e fonte de decisão acadêmica são explicitadas conforme o requisito.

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

Esta versão cobre FR-001–FR-013, NFR-001–NFR-010, RR-001–RR-007 e OR-001–OR-007: **37 requisitos**. Não há caminhos de implementação ou resultados empíricos a associar. Ao implementar, acrescentar referência ao módulo, teste/experimento e evidência de conclusão; não remover as relações conceituais originais sem registrar motivo.

Uma associação a AO-05 representa contribuição à avaliação acadêmica, não avaliação já realizada. Participação de especialistas continua condicionada à disponibilidade documentada.
