# Sistema de agentes

## Resultado S49 v18 por agente

A05 classificou uma entrada autoral como relevant; A06 extraiu quatro menções e
um evento textual sob o contrato estrito; A08 produziu resumo extrativo orientado
por modelo. Os três checkpoints e o resultado final foram reabertos, com três
chamadas LIVE e shutdown verificado. [Evidência](s49-v18-technical-closure.md).
Isso não completa A09/A10/A11 nem valida desempenho populacional ou priorização.
A01/A02/A03 e A04 mantêm suas fatias implementadas; A07 lexical, RAG semântico,
persistência e interface permanecem componentes de escopo próprio. A avaliação
humana segue a [proposta pós-v18](scientific-evaluation-post-v18-proposal.md).

## Resultado S49 v5 por agente — histórico

- A05: `OPERATIONAL_ERROR/EXECUTOR_FAILED`, sem transporte, resposta ou usage.
- A06: `SKIPPED` pela falha upstream.
- A08: `SKIPPED` pela falha upstream.
- A07/A09: não promovidos; nenhuma capacidade científica nova.

O entrypoint versionável passa a ser gate da sessão, sem modificar a topologia ou
forçar agentes downstream.

## Referências contextuais S49 v2

A05 recebe os chunks e uma allowlist canônica separada contendo somente seus pares
`id`/`sha256`. A resposta pode citar um subconjunto exato ou `[]`; não pode
recalcular identificadores. A sessão LIVE v4 demonstrou a chamada A05, mas sua
referência inventada foi rejeitada e A06/A08 permaneceram `SKIPPED`. Testes offline
posteriores percorrem a rota completa com pares válidos e preservam as interrupções
por irrelevância, abstenção e falha. Isso não torna a saída v4 válida nem comprova
A06/A08 LIVE.

## Recuperação operacional S49

A05/A06/A08 continuam portas do mesmo StateGraph S42/S48. A correção do bootstrap
não cria agentes ou supervisor: `s49.operational_driver` evita efeitos durante a
reimportação de `spawn`, e `SpawnSimulatedExecutor` apenas comprova offline o
lifecycle S41 real. Três filhos SIMULATED executaram a rota completa; A07 e A09
mantiveram seus contratos. Falhas/irrelevância/abstenção continuam interrompendo
dependentes com `SKIPPED`. A tentativa LIVE v3 permanece abortada e não é revalidada.

## Integração contextual S48

[S48](s48-semantic-rag-v1.md) substitui prospectivamente o nó retrieval por
embeddings reais/FAISS no mesmo grafo S42. A04 reutiliza S11; A05/A06/A08 usam
mensagens e parser S43 com consumo textual instrumentado SIMULATED. Irrelevância,
abstenção e falha param distintamente conforme S44. A07 lexical S47 é opcional;
A09 encaminha resultados experimentais para revisão, sem score/alerta autorizado.
Contexto recuperado, incluído, acessado e citado são eventos diferentes. Nenhuma
capacidade generativa ou benefício científico é inferido desses eventos.

## S47 — A07 lexical e encaminhamento A09

[S47](s47-offline-integration-v1.md) introduz nó A07 opcional no grafo existente,
após A06, sem modificar evidências ou os contratos de A08/S34. Vocabulário local
limitado, estados NORMALIZED/UNKNOWN/AMBIGUOUS/INCOMPATIBLE. A09 experimental
estruturalmente válido é consultivo, NEEDS_HUMAN_REVIEW, sem score ou alerta.
O runner integrado usa somente baseline determinística; agentes LIVE permanecem futuros.

## S42-M — primeira orquestração funcional

[LangGraph offline](functional-multiagent-graph-v1.md) executa nós A04 preparação,
A05 baseline, A06 extração, A08 resumo extrativo e A09 prioridade conservadora.
Recuperação FAISS e validação estrutural são nós de suporte, não novos números
de agente nem implementação científica de A07. Admissão vem de S37; A01–A03
não fazem nova coleta. A10/A11 continuam futuros. Agente lógico não exige LLM
ou processo próprio. Classificação/extração/resumo/score preservam os contratos.

## A05 — extensão experimental S39-P

A05 recebe seleção explícita de Classifier no ramo independente S39-P.
RULE_BASELINE preserva a implementação original; LLM_EXPERIMENTAL exercita adapter
v2 somente com transporte simulado ou recibos históricos compatíveis, além dos
estados bloqueado/não executado. Saídas S12 são validadas individualmente sobre
PreparedReference idêntica. Nenhum agente autônomo, novo serviço, ligação a A06,
modelo vencedor científico ou mudança nos consumidores funcionais.
[Contrato](experimental-classifier-comparison-v1.md).

## Apresentação consultiva S38-P

`demo/s38/` consulta resultados existentes S35/S37-P por adaptadores explícitos,
reutilizando apresentação S36. [Contrato](functional-demo-integration-v1.md).
Não é novo agente ou execução de A05/A06/A08/A09; A07 continua pendente.
Não implementa aprovação A10 nem promove A11 a componente operacional.

## Contrato comum proposto

S1, p.7 e Figura 1, sustenta os onze agentes abaixo, incluindo **normalização de entidades**, ausente da lista inicial abreviada do pedido. A02 tem fatia PubMed **Implemented** em S9; A01/A03 têm aquisição RSS de notícias oficiais parcialmente **Implemented** em S10. A04 tem preparação determinística parcialmente **Implemented** em S11; A05 possui baseline experimental parcial em S12; A06 recebe baseline limitada em S32-P, A08 baseline extrativa em S33-P e A09 triagem conservadora em S34-P; detecção/tradução e A07/A10–A11 permanecem **Planned / conceptual**. A granularidade de implantação não foi escolhida. IDs, entradas/saídas operacionais, validações e métricas aqui descritos são propostas de especificação desta consolidação, salvo contratos implementados explicitamente indicados.

Proposta de envelope lógico para qualquer resultado: `document_id`, `document_version`, `source_id`, `execution_id`, etapa, versão do componente/prompt/modelo/configuração, tempos de início/fim, status, referência ao payload, evidências e erro/abstenção quando aplicável. Nomes são conceituais; o subconjunto local de tentativa finalizada está formalizado em ExecutionRecord v1 (S7/ADR-014), conforme [modelo de dados](09-data-model.md#contratos-v1-da-fundação-local). O envelope analítico completo permanece proposto. Segredos e raciocínio interno oculto não pertencem ao envelope.

Saídas referenciam documentos/versões; não modificam o original silenciosamente. Contratos e evidências devem ser verificáveis sem ler logs textuais. Um agente pode usar regras, parser ou modelo; não precisa usar LLM.

## Interação

A01/A02/A03 → A04 → A05 → A06 → A07 → A08 → A09 → A10 → A11 é o caminho principal. A05 também pode encaminhar item não pertinente para registro/arquivo e item incerto para revisão. A10 pode devolver feedback ao orquestrador; a etapa a repetir depende da falha, não exige reiniciar toda a coleta. Persistência acompanha o fluxo. RAG é serviço de apoio à análise, não um décimo segundo agente obrigatório. Ver [ARCHITECTURE.md](../ARCHITECTURE.md).

As checagens locais de cada agente não substituem A10. A aprovação de uma versão não deve ser transferida automaticamente a uma análise nova. A política de liberação é OQ-009; o fluxo não autoriza notificações sem configuração e escopo definidos.

## A01 — Coletor de Notícias

Requisito: FR-001. Origem da responsabilidade: S1, pp.7–8.

### Purpose

Adquirir notícias pertinentes ao recorte configurado.

### Responsibilities

Consultar fontes habilitadas; registrar publicador e aquisição; preservar texto permitido e metadados.

### Inputs

Ficha de fonte, consulta/janela e cursor quando suportado. Credenciais entram por configuração segura, não pelo documento.

### Outputs

Documentos brutos ou referências de conteúdo, metadados da aquisição e resultado explícito da coleta.

### Processing Steps

Verificar configuração; consultar com limites da fonte; percorrer páginas; registrar origem e versão; entregar referência ao A04.

### Dependencies

Catálogo, acesso autorizado e persistência. RSS 2.0 usa biblioteca padrão em S10; NewsAPI continua futuro.

### Failure Modes

Indisponibilidade, limite de acesso, parser incompatível, notícia sem corpo, redirecionamento e duplicação.

### Validation

Conferir origem, URL, identificador e integridade. Retorno vazio e falha precisam ser distinguíveis. Não exigir data inexistente.

### Observability

Itens vistos/adquiridos, cursor, duração, resposta da fonte sem credenciais e motivo de falha.

### Current Status

Parcialmente Implemented: RSSCollector genérico em S10/P2-02, feed ECDC de notícias oficiais validado offline/live. Não cobre todos os produtos/formatos nem seleciona relevância científica. Mesmo RawDocument/aplicação/repository; detalhes no catálogo e development.md.

### Future Improvements

Mais portais e coleta incremental; descoberta automática somente após regras de acesso.

## A02 — Coletor de Publicações Científicas

Requisito: FR-001. Origem da responsabilidade: S1, pp.7–8.

### Purpose

Adquirir registros científicos e conteúdo cujo uso seja permitido.

### Responsibilities

Preservar identificadores bibliográficos, tipo de publicação, autoria, datas e vínculos entre registros.

### Inputs

Fonte científica, consulta, período e cursor/identificador externo quando disponível.

### Outputs

Documento/publicação com metadados e indicação de resumo, texto integral ou somente registro bibliográfico.

### Processing Steps

Consultar; registrar identidade externa; obter conteúdo permitido; indicar campos ausentes; encaminhar ao A04.

### Dependencies

PubMed/SRC-003 está implementado por S9: client HTTP, parser e collector; aplicação entrega ao DocumentRepository. SRC-004 e demais fontes dependem de expansão. Smoke live PASSED; condições técnicas verificadas no catálogo.

### Failure Modes

Metadados incompletos, DOI ausente, sobreposição de bases, texto indisponível e publicação corrigida.

### Validation

Não inventar DOI nem inferir revisão por pares apenas pela base. Identificar origem de cada registro e relações de duplicação.

### Observability

Registros por fonte/tipo, conteúdo disponível, duplicatas candidatas e falhas por operação.

### Current Status

Parcialmente Implemented: PubMed em src/aries/collection/, com testes offline. Escopo científico das queries e outras fontes continuam OPEN; smoke live PASSED.

### Future Improvements

Resolver versões, correções e retrações com regras documentadas; expansão de bases é futura.

## A03 — Coletor de Fontes Oficiais

Requisito: FR-001. Origem da responsabilidade: S1, pp.7–8.

### Purpose

Adquirir boletins, relatórios e comunicados institucionais.

### Responsibilities

Preservar instituição, produto, versão, URL original e datas identificadas.

### Inputs

Lista de produtos institucionais habilitados e política de acesso.

### Outputs

Documento institucional bruto/metadados e registro de aquisição.

### Processing Steps

Consultar interface permitida; obter documento; identificar alteração; preservar original; encaminhar ao A04.

### Dependencies

SRC-009/ECDC RSS implementado em S10; SRC-008 a SRC-011 e demais formatos dependem de nova verificação/escopo. Scraping controlado é candidato quando necessário.

### Failure Modes

Mudança de página/PDF, documento sem texto extraível, bloqueio, alteração sem mudança de URL e remoção.

### Validation

Conferir instituição e documento. Não atribuir data de evento a partir da data de publicação.

### Observability

Produtos monitorados, versões novas, documentos não extraíveis e erros de acesso.

### Current Status

Parcialmente Implemented: RSSCollector genérico em S10/P2-02, feed ECDC de notícias oficiais validado offline/live. Não cobre todos os produtos/formatos nem seleciona relevância científica. Mesmo RawDocument/aplicação/repository; detalhes no catálogo e development.md.

### Future Improvements

Suporte a formatos adicionais e OCR são possibilidades, não requisitos já selecionados.

## A04 — Pré-processamento

Requisito: FR-002. Origem da responsabilidade: S1, pp.7–8.

### Purpose

Produzir texto utilizável sem perder o original.

### Responsibilities

Limpar, deduplicar, padronizar, identificar idioma e traduzir quando necessário; registrar transformações.

### Inputs

Documento bruto, metadados e política de processamento.

### Outputs

Versão preparada, referência ao original, idioma e histórico de transformações/duplicação.

### Processing Steps

Detectar formato; extrair texto; remover ruído controladamente; avaliar duplicação; tratar idioma; padronizar e persistir versão.

### Dependencies

A01–A03, RawDocument, DocumentRepository e PreparedDocumentRepository. Implementação determinística usa stdlib; spaCy/scispaCy permanecem candidatos, detector/tradutor futuros.

### Failure Modes

Texto vazio/truncado, codificação, PDF escaneado, perda de tabelas, erro de tradução e falso agrupamento.

### Validation

Preservar números, negação, nomes e unidades. Testar repetição e versões; tradução não substitui original.

### Observability

Idioma, tamanho antes/depois, taxa de itens inutilizáveis, duplicatas e versão do transformador.

### Current Status

Parcialmente Implemented em P3-01/S11/ADR-020: Preprocessor e PreparationService em src/aries/preprocessing/, PreparedDocument, SQLite derivado separado e CLI prepare. Limpeza conservadora, metadata de idioma e replay testados com PubMed/RSS no mesmo componente. Detecção/tradução e deduplicação semântica/eventos não implementadas. [Política e limites](06-data-pipeline.md#preparação-implementada--p3-01--s11).

### Future Improvements

Alinhamento de trechos traduzidos, suporte multilíngue e deduplicação semântica após baseline.

## A05 — Classificação de Relevância

Requisito: FR-003. Origem da responsabilidade: S1, pp.7–8.

### Purpose

Identificar pertinência ao recorte do piloto.

### Responsibilities

Aplicar política de rótulos versionada; fornecer evidência e abster-se quando não houver suporte suficiente.

### Inputs

Texto preparado, metadados, definição de relevância e contexto recuperado se habilitado.

### Outputs

Classificação proposta, evidências, versão da análise, incerteza e estado de validação estrutural.

### Processing Steps

Validar entrada; aplicar baseline/modelo; verificar saída; conservar evidência; encaminhar pertinentes ao A06 e incertos à revisão.

### Dependencies

A04 e regras de domínio. Llama 3/equivalente candidato; baseline de regras ou classificador supervisionado proposto.

### Failure Modes

Saída inválida, falso negativo, mudança de idioma, palavra-chave fora de contexto e prompt injection no texto.

### Validation

Avaliar precision/recall/F1 em corpus separado. Falha de inferência nunca vira rótulo negativo.

### Observability

Distribuição de rótulos, abstenções, saída inválida, latência e custo quando mensurável.

### Current Status

PARTIALLY IMPLEMENTED em S12/ADR-021: Classifier/ClassificationResult, serviço, baseline de engenharia PT/EN e harness independente. [Tarefa/guia experimental](classification-task-v1.md). Sem corpus humano/validação científica; o serviço S12 não aciona A06. S32-P reabre seus resultados em CLI própria. Incerteza=abstained/label=None; erro operacional=result=None.

[S37-GCP](experimental-gcp-classifier-v1.md) acrescenta implementação experimental
do mesmo Classifier em pasta isolada: v1 live com três contratos rejeitados.
[S37-GCP.1/v2](experimental-gcp-classifier-v2.md) deriva offsets de citações
literais únicas: VERIFIED OFFLINE / LIVE EXECUTED / CONTRACT VALIDATION PASSED,
apenas nos três snapshots da [sessão v2](development.md#revalidação-live-controlada-v2--s37-gcp1).
HTTP/JSON inválido é falha operacional;
abstenção exige resposta válida. Sem integrar S35/S36, substituir S12 ou promover A05.

### Future Improvements

Few-shot e calibração são propostas; RAG deve ser comparado, não presumido necessário.

## A06 — Extração de Entidades e Eventos

Requisito: FR-004. Origem da responsabilidade: S1, pp.7–8.

### Purpose

Representar afirmações epidemiológicas presentes no texto.

### Responsibilities

Extrair menções, atributos e relações com trechos de suporte; preservar desconhecidos, negação e incerteza.

### Inputs

Documento relevante/preparado, ontologia de extração e análises anteriores.

### Outputs

Menções e eventos candidatos, trechos, atributos extraídos e interpretação separada quando houver.

### Processing Steps

Identificar menções; ligar relações suportadas; atribuir datas/locais com contexto; validar estrutura e ancoragem; enviar ao A07.

### Dependencies

A05, texto do A04 e vocabulário TBD. LLM/BioBERT/SciBERT/scispaCy candidatos, com adaptação específica da tarefa.

### Failure Modes

Entidade alucinada, papel trocado, contagem sem unidade, confusão publicação/evento e ligação indevida de relatos.

### Validation

Verificar existência do trecho; negação e contexto; anotação humana por tipo de entidade/relação. Não confirmar surtos automaticamente.

### Observability

Menções por tipo, proporção sem suporte, campos desconhecidos e violações de contrato.

### Current Status

Parcialmente Implemented na trilha S32-P: port Extractor e regras limitadas em
`aries/extraction`, com PreparedReference/EvidenceSpan, JSON privado e replay.
Recebe todos os labels S31-P.1 como contexto por autorização explícita; ausência
lexical não impede extração. Não existe validação científica nem normalização
ontológica; P5-01 formal permanece NOT STARTED. [Contrato](functional-extraction-v1.md).

### Future Improvements

Extração de relações mais rica e vínculos entre documentos após validação do escopo.

## A07 — Normalização de Entidades

Requisito: FR-005. Origem da responsabilidade: S1, pp.7–8.

### Purpose

Associar menções a conceitos canônicos quando houver suporte.

### Responsibilities

Preservar forma original, candidatos, método, vocabulário/versão e ambiguidade.

### Inputs

Menções do A06 e contexto; vocabulários a escolher.

### Outputs

Associações propostas a conceitos ou indicação explícita de não resolução.

### Processing Steps

Normalizar representação superficial; buscar candidatos; verificar tipo/contexto; registrar correspondência e alternativas.

### Dependencies

A06, modelo conceitual e vocabulário TBD. Regras/dicionários são proposta inicial; similaridade/LLM opcionais.

### Failure Modes

Homônimos, siglas ambíguas, espécie/gênero confundidos, local incorreto e ausência no vocabulário.

### Validation

Não forçar correspondência. Separar erro de extração e erro de ligação; revisar amostra anotada.

### Observability

Taxa de resolução/abstenção, conflitos por tipo e versão do vocabulário.

### Current Status

Planned. Responsabilidade conceitual estabelecida; contrato técnico proposto; implementação inexistente neste pacote.

### Future Improvements

Ontologias especializadas e linking geográfico após decisão OQ-010.

## A08 — Sumarização

Requisito: FR-006. Origem da responsabilidade: S1, pp.7–8.

### Purpose

Produzir síntese legível e verificável do conteúdo.

### Responsibilities

Manter qualificadores, fontes, datas e limites; separar resumo de interpretação.

### Inputs

Documento, entidades/eventos candidatos, metadados e contexto recuperado se aplicável.

### Outputs

Resumo com referências às evidências e informações ausentes importantes, sem criação de fatos.

### Processing Steps

Selecionar informação pertinente; produzir síntese; validar citações/números/qualificadores; encaminhar ao A09.

### Dependencies

A06 e documento preparado na fatia S33-P; A07 permanece futuro e não bloqueia
a baseline extrativa. Modelo do projeto decidido em S29; uso generativo nesta
etapa não implementado nem necessário.

### Failure Modes

Omissão, combinação indevida de estudos, mudança de negação, extrapolação e citação sem suporte.

### Validation

Rubrica humana de factualidade, cobertura, clareza e consistência. Verificar cada afirmação material.

### Observability

Afirmações com/sem suporte, extensão, revisões, latência e custo.

### Current Status

PARTIALLY IMPLEMENTED em S33-P: `Summarizer`, `SummaryResult`, baseline extrativa
determinística e CLI em `aries.summarization`. [Contrato e limites](functional-summarization-v1.md).
Oito documentos anteriores reabertos, sem filtro por label/menção. Qualidade
científica e integração com A09 continuam pendentes; nenhum alerta liberado.

### Future Improvements

Síntese de múltiplas fontes somente com deduplicação, temporalidade e evidência independentes verificáveis.

## A09 — Priorização de Alertas

Requisito: FR-007. Origem da responsabilidade: S1, pp.7–8.

### Purpose

Ordenar candidatos para atenção humana.

### Responsibilities

Considerar fonte, geografia, patógeno e impacto One Health conforme política futura; explicar contribuições.
Na fatia S34-P, ordenar apenas por suporte lexical/evento AMR na gramática limitada,
com score operacional e motivos; reputação da fonte e coocorrência não elevam score.

### Inputs

Evento candidato, resumo, evidências e política versionada.

### Outputs

Prioridade candidata e justificativa verificável; não autorização automática de envio.

### Processing Steps

Verificar campos necessários; aplicar política; manter desconhecidos; registrar critérios; encaminhar ao A10.

### Dependencies

A08 e evidências originais A06/Prepared, com classificação contextual S31.
S34-P implementa [regras de triagem experimental](functional-prioritization-v1.md);
OQ-009 continua aberta para revisão/liberação de alertas em operação.

### Failure Modes

Pesos arbitrários, ausência de dados confundida com baixo risco, duplicação e prioridade tratada como certeza.

### Validation

Revisão por especialistas quando disponível; métricas de utilidade/carga de alertas; nenhum threshold aprovado.

### Observability

Distribuição de prioridade, razões, candidatos pendentes, divergência com revisão e duplicações.
S34-P registra contagens, duração e falhas; revisão humana não foi executada.

### Current Status

PARTIALLY IMPLEMENTED em S34-P: Prioritizer/PriorityAssessment, baseline ordinal,
fila privada e CLI offline. Oito documentos demonstrados, sem envio/liberação de
alertas, sem avaliação científica e sem concluir a política operacional A09.

A09-P1 acrescenta o [contrato consultivo](a09-p1-consultative-contract-v1.md)
`a09-consultative-assessment-v1`: score S34 preservado sem recálculo, encaminhamento
sem score para extrações generativas, estados de falha/incompletude distintos e
revisão indicada separada de revisão registrada. Verificado offline com fixtures.
A09-P2 aplica-o aos resultados selados de C0 e C1-v2 do E23 (46 avaliações, 11
assessments S34 derivados para C0), sem reprocessar agentes
([documento](a09-p2-derived-assessments-v1.md)).

### Future Improvements

Modelo multidimensional e política adaptativa somente após dados e avaliação.

## A10 — Validação e Revisão

Requisito: FR-008. Origem da responsabilidade: S1, pp.7–8.

### Purpose

Verificar evidências e decidir tratamento dos resultados.

### Responsibilities

Checar formato e suporte; permitir correção/aprovação/rejeição humana; registrar autor e motivo da decisão.

### Inputs

Documento, análises, evidências e prioridade candidata; política de revisão.

### Outputs

Decisão de validação, correções versionadas, pendências e pedido de reprocessamento se necessário.

### Processing Steps

Executar verificações objetivas; apresentar suporte ao revisor; registrar decisão; liberar elegíveis ou solicitar correção.

### Dependencies

A05–A09, persistência e interface/capacidade humana TBD. Revisor LLM é apoio opcional e não substitui humano.

### Failure Modes

Revisão sem evidência, conflito entre revisores, aprovação desatualizada e ausência de revisor disponível.

### Validation

Vincular decisão à versão analisada; preservar histórico. Mudança material deve invalidar/reavaliar elegibilidade segundo política.

### Observability

Fila lógica pendente, tempo de revisão, decisões, correções e motivos; sem expor identidade pessoal desnecessária em logs.

### Current Status

Planned. Responsabilidade conceitual estabelecida; contrato técnico proposto; implementação inexistente neste pacote.

### Future Improvements

Protocolo de discordância/adjudicação e perfis de acesso após OQ-009/OQ-012.

## A11 — Notificação e Visualização

Requisito: FR-009. Origem da responsabilidade: S1, pp.7–8.

### Purpose

Disponibilizar resultados e histórico aos públicos previstos.

### Responsibilities

Exibir fonte e incerteza; aplicar elegibilidade e evitar notificações duplicadas; registrar resultados de entrega.

### Inputs

Resultado validado, metadados, referências e configuração de canal/público.

### Outputs

Apresentação/relatório e registro de tentativa/entrega quando houver canal habilitado.

### Processing Steps

Checar versão/validação; formatar resultado; persistir intenção; apresentar/enviar conforme autorização; registrar resposta.

### Dependencies

A10, persistência e canais TBD. Dashboard é conceitual; Streamlit/Grafana aparecem como candidatos no histórico, sem seleção.

### Failure Modes

Canal indisponível, envio duplicado, link inválido, conteúdo não autorizado e reenvio de versão obsoleta.

### Validation

Testar elegibilidade, não duplicação, informação de evidência e falhas de entrega. Nenhum envio real nesta fase.

### Observability

Itens exibidos, tentativas, falhas e atraso entre decisão e entrega; endereço de destinatário não deve aparecer em logs comuns.

### Current Status

Planned. Responsabilidade conceitual estabelecida; contrato técnico proposto; implementação inexistente neste pacote.

### Future Improvements

Filtros por setor/tema, relatórios e outros canais após definição dos usuários.

## Decisões pendentes comuns

Além dos contratos locais de documento e tentativa finalizada (ADR-014), contratos dos agentes, vocabulário, estados do pipeline, política de erros, limites de execução e versões de modelos são TBD. Ver [open-questions.md](open-questions.md). Os locais propostos para código estão em [src/README.md](../src/README.md); collection/ e preprocessing/ têm implementação; demais caminhos dependem de seus milestones.

## Composição funcional prospectiva S37-P

Composição serial independente de execução S31 prévia em `extensions/s37_p/`,
reutilizando A04/A05/A06/A08/A09 existentes. A seleção consome admissão verificável
e direitos; não é novo agente autônomo, modelo, regra de domínio ou liberação A10/A11.
[Método e limites](functional-prospective-selection-v1.md).

## Fronteiras implementadas e alvos (S8)

O port DocumentRepository e seu adapter SQLite LOCAL/DEV estão implementados.
RawDocument permanece o modelo canônico multi-fonte. S9 implementa a interface
Collector, PubMed/A02 e consumidor de ingestão; S10 acrescenta RSS/A01/A03 parcial,
validando o mesmo consumidor com duas fontes. ADR-004/018 são estendidos por ADR-019.
S11 implementa a fatia determinística de A04 (ADR-020). S12 implementa a infraestrutura experimental de A05 (ADR-021); no fechamento S12, A06–A11 eram Planned. S32-P implementa posteriormente a baseline limitada A06.

LangGraph é TARGET-CANDIDATE para workflow/estado/reprocessamento/human-in-the-loop;
LangChain é TARGET-CANDIDATE complementar para integrações LLM/RAG. CrewAI é
ALTERNATIVE, LangSmith OPTIONAL / OPEN. Nenhum foi instalado. Modelos de domínio
não dependem de tipos de framework; ver [technology-stack.md](technology-stack.md).

ExecutionRecord v1 mantém vínculo por documento e ganhou contadores opcionais e
failed_retryable. S9 acrescenta ExecutionRecord v2 por fonte, inclusive coleta vazia e metadata de
consulta. Não há cursor durável nem orquestrador; detalhes no modelo de dados.

## Apoio à avaliação de A05 — S14 / P4-01B

annotation/ e CLI annotations oferecem contratos/pacotes cegos e importação offline
para futura anotação humana independente. Não são novo agente nem execução A10/P9.
Adjudicação é registro fornecido por pessoa, sem escolha automática; baseline/LLM
não produzem referência. [Protocolo](classification-annotation-protocol-v1.md).
A05 permanece parcial; anotação/avaliação científica PENDING/NOT PERFORMED.

## Protocolo humano S15 e limites de A05/A10

A05 permanece PARTIALLY IMPLEMENTED: baseline lexical sem mudanças; o
[guia S15](classification-task-v1.md) decide relevância temática antes de calibração,
sem demonstrar qualidade do classificador. Infraestrutura annotation/ prepara
referência independente: sampler/direitos, revisores A/B, closure/agreement, consenso
humano e unresolved fora de freeze. [Protocolo](classification-annotation-protocol-v1.md).
Não é um agente autônomo, inferência LLM, terceiro especialista ou UI de revisão
A10/P9. Papéis de revisão de alertas continuam futuros; P5-01 científico não foi iniciado; A06 recebe demonstração funcional separada em S32-P.

## Complemento S43-M — integração contextual offline

S43-M integra consumidores A05/A06/A08 em nós substituíveis da topologia S42.
Mensagens e parsers executam offline com respostas SIMULATED; A09 experimental
registra bloqueio legítimo, sem score. A07/A10/A11 permanecem pendentes.
[Contrato e limites](contextual-multiagent-offline-v1.md).
