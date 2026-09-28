# Glossário

Definições operacionais para leitura deste projeto. A adoção de um termo não significa implementação ou aprovação de uma ontologia. Contexto e fontes em [02-domain-context.md](02-domain-context.md) e [references.md](references.md).

| Termo | Significado no projeto |
|---|---|
| AMR | Antimicrobial resistance; resistência de microrganismos a antimicrobianos. |
| Antimicrobiano | Medicamento contra microrganismos; antibióticos são uma categoria. |
| ARIES | Instituto ARIES no contexto do TCC; o artigo homônimo é uma referência distinta. |
| One Health / Saúde Única | Abordagem integrada das relações entre saúde humana, animal e ambiental. |
| OSINT | Informação/inteligência a partir de fontes abertas, preservando condições de acesso e uso. |
| Event-Based Surveillance / EBS | Vigilância orientada à detecção e avaliação de sinais de eventos potencialmente relevantes. |
| Indicator-Based Surveillance / IBS | Vigilância por dados e indicadores estruturados em sistemas definidos. |
| Epidemiological Intelligence | Análise contextual de informação para identificar e avaliar ameaças à saúde. |
| Sinal | Informação que pode justificar análise; não implica evento confirmado. |
| Evento candidato | Representação proposta de ocorrência descrita por uma ou mais fontes. |
| Evidência | Material identificável que sustenta uma afirmação dentro de seu alcance. |
| Grounding | Vínculo verificável de uma afirmação ao contexto/evidências fornecidos. |
| Confiança | Medida/qualificação de incerteza cuja natureza deve ser explícita; score de modelo não é automaticamente calibrado. |
| Prioridade | Ordem de atenção segundo critérios; distinta da confiança ou confirmação. |
| LLM | Large Language Model; modelo de linguagem de grande escala, candidato a tarefas de análise textual. |
| PLN / NLP | Processamento de Linguagem Natural / Natural Language Processing. |
| RAG | Retrieval-Augmented Generation; recuperação de contexto combinada à geração/análise. |
| Embedding | Representação numérica aprendida usada, por exemplo, para similaridade e recuperação. |
| Vector Database | Sistema de armazenamento/consulta vetorial; capacidades operacionais variam e devem ser avaliadas. |
| FAISS | Backend TARGET-PROTOTYPE para futura busca vetorial; não implementado e não substitui PostgreSQL/documentos/auditoria. |
| Chunk | Trecho indexável ligado a documento, versão e localização. |
| Reranking | Reordenação dos itens recuperados por um segundo critério/modelo. |
| NER / Named Entity Recognition | Identificação de menções a entidades e seus tipos no texto. |
| Entity Extraction | Extração de entidades/atributos; pode incluir mais informação que reconhecimento de nomes. |
| Entity Linking / Normalização | Associação de uma menção a conceito canônico, preservando ambiguidade. |
| Prompting | Formulação das instruções e do contexto fornecidos ao modelo. |
| Few-shot | Uso de exemplos na entrada para orientar uma tarefa. |
| Structured output | Saída em formato contratual que permite validação automatizada. |
| Hallucination / Alucinação | Conteúdo gerado sem suporte ou incompatível com evidência segundo critério de avaliação declarado. |
| QLoRA | Técnica candidata de adaptação eficiente de modelo quantizado por adaptadores de baixa ordem; não selecionada. |
| Agent | Módulo com responsabilidade e contrato; não exige autonomia aberta nem processo próprio. |
| Worker | Unidade executora de tarefas, caso a topologia escolhida a utilize. |
| Pipeline | Encadeamento de transformações/decisões com entradas, saídas e estado. |
| Orchestration | Coordenação de execução, dependências, retomadas e falhas. |
| Scheduler | Componente que determina quando iniciar tarefas. |
| Queue | Mecanismo de tarefas/mensagens pendentes; fila lógica e broker distribuído não são equivalentes. |
| Idempotência | Repetir operação sem multiplicar seu efeito lógico indevidamente. |
| Deduplicação | Identificar repetições sem apagar origem ou fundir eventos distintos. |
| Lineage / Proveniência | Cadeia que liga dado/resultado às fontes e transformações que o produziram. |
| Baseline | Método de referência para comparação experimental. |
| Dataset de referência | Conjunto com critérios/rotulagem definidos para avaliar resultados. |
| Leakage / Vazamento | Informação de teste/futuro influenciando ajuste ou entrada de modo inválido para o experimento. |
| ADR | Architecture Decision Record; registro de contexto, decisão, alternativas e consequências. |
| FR / NFR / RR / OR | Requisito funcional, não funcional, de pesquisa e aberto. |
| AO | Identificador criado para os objetivos específicos acadêmicos do PDF. |
| Open / TBD / TODO | Decisão aberta; informação a determinar; trabalho pendente, respectivamente. |
| Planned / Implemented | Planejado / comprovadamente implementado; não são intercambiáveis. |
