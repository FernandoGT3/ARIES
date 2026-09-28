# Modelo de dados conceitual inicial

**Status: Proposed.** S1 descreve documentos, metadados, entidades, eventos, vetores e histórico, mas não fornece schema. Entidades e atributos desta seção são proposta desta consolidação a partir de S1/S2. Não existem migrations, DDL, schemas JSON, cardinalidades físicas ou nomes de tabelas aprovados.

## Entidades

| Entidade | Responsabilidade | Atributos conceituais | Relacionamentos | Origem dos dados |
|---|---|---|---|---|
| Source | Identificar origem e acesso | ID, nome, tipo, publicador, política/estado, URL e condições conhecidas | Possui aquisições e documentos | Configuração/ficha de fonte |
| Document | Representar unidade documental | ID, identificador externo, título, URL original, idioma, tipo, datas conhecidas | Source; versões; análises | Coletor |
| DocumentVersion | Preservar conteúdo e transformações | ID, versão/hash, referência ao bruto/texto, coleta, preparação, transformações | Document; análises; chunks | Coleta/A04 |
| Publication | Especializar metadados científicos | Autores, identificadores existentes, veículo, tipo editorial, revisão conhecida | Subtipo lógico de Document | A02/fonte bibliográfica |
| NewsArticle | Especializar metadados jornalísticos | Publicador, autoria quando disponível, publicação, republicação | Subtipo lógico de Document | A01/fonte original |
| Organization | Identificar instituição mencionada/publicadora | Nome original/canônico, tipo, identificador conhecido | Source; EntityMention; evento quando suportado | Fonte e extração |
| Location | Representar local sem falsa precisão | Nome, hierarquia geográfica conhecida, coordenadas somente se fundamentadas | Menções; eventos; candidatos de normalização | A06/A07/fonte |
| Pathogen | Representar conceito biológico | Nome original/canônico, nível taxonômico, ID/versão de vocabulário se adotado | Menções; eventos | Extração/normalização |
| Antimicrobial | Representar fármaco/classe quando definido | Nome, classe candidata, ID de vocabulário | Menções; relações de resistência | Texto e A07 |
| ResistanceMechanism | Representar mecanismo descrito | Nome, tipo, evidência, conceito canônico se resolvido | Menções; relações/eventos | Texto e A06/A07 |
| EntityMention | Preservar ocorrência concreta | Tipo, texto original, posição/trecho, negação, incerteza, conceito candidato | DocumentVersion; conceito; Analysis | A06/A07 |
| EpidemiologicalEvent | Representar evento candidato | Tipo, período/precisão, local, hospedeiro/setor, afirmações de resistência, contagens contextualizadas | Muitas menções/documentos; validações; alertas | A06, revisão e evidências |
| Analysis | Identificar resultado de processamento | Tarefa, versões, configuração, instante, payload, estado, incerteza | DocumentVersion; AgentExecution; evidências | Agentes analíticos |
| Classification | Preservar decisão de relevância | Rótulo, política, suporte, abstenção, score e natureza do score | Analysis; DocumentVersion | A05 |
| Summary | Preservar síntese e suporte | Texto, escopo, afirmações/evidências, qualificadores | Analysis; documentos/eventos | A08 |
| Alert | Organizar candidato à atenção | Prioridade candidata, critérios, versão, estado de revisão/elegibilidade | Evento/documentos; Validation; entregas | A09/A10 |
| AgentExecution | Registrar tentativa de etapa | Etapa, versões, entradas, início/fim, estado, tentativas, erro e métricas | Analysis; documentos; execução anterior | Orquestrador/agente |
| Validation | Registrar revisão e correção | Tipo de revisão, decisão, justificativa, versão avaliada, responsável quando aplicável, data | Analysis/Alert; revisões anteriores | A10/revisor |
| EvidenceReference | Ligar afirmação a suporte | Documento/versão, trecho/localização, afirmação suportada, modo de obtenção | Análises, resumos, eventos, alertas | Extração/recuperação/revisão |
| KnowledgeChunk | Unidade rastreável para RAG | Texto/referência, posição, metadados, elegibilidade, versão do embedding | DocumentVersion; índice | Indexação |
| NotificationDelivery | Separar alerta de envio | Canal/destino autorizado, tentativa, instante, estado, chave de não duplicação | Alert/versão e Validation | A11 |

Gene de resistência, alimento, hospitalização e mortalidade são extensões candidatas; não há obrigação de criar tabelas próprias para cada termo. Hospedeiro, setor One Health, resistência, contagem e evidência podem exigir entidades/relacionamentos adicionais após OQ-010. Não reduzir tudo a campos de texto sem discutir os usos.

## Relações principais propostas

```mermaid
erDiagram
    Source ||--o{ Document : origina
    Document ||--o{ DocumentVersion : possui
    DocumentVersion ||--o{ Analysis : analisada
    AgentExecution ||--o{ Analysis : produz
    Analysis ||--o{ EvidenceReference : fundamenta
    DocumentVersion ||--o{ EvidenceReference : suporta
    Analysis ||--o{ Validation : revisada
    Analysis ||--o{ Alert : propoe
    Alert ||--o{ NotificationDelivery : registra
```

O diagrama cobre um subconjunto e não define schema físico. Análises multidocumento e eventos com múltiplas evidências exigirão relações próprias; não inferir unicidade a partir da simplificação. Uma fonte pode ser agregadora de conteúdo de outra; preservar publicador original e local da aquisição separadamente.

## Invariantes propostos

- Documento e evento são identidades diferentes; vários documentos podem descrever um evento, e um documento pode descrever vários.
- Publicação/notícia são especializações lógicas, não cópias obrigatórias do conteúdo.
- Análise referencia versões imutáveis das entradas. Reexecução e revisão geram histórico.
- Um resultado deve poder ser auditado mesmo se seu vetor for removido/reconstruído.
- Dados extraídos, dados normalizados e inferências mantêm identificação distinta.
- Contagem inclui unidade, população, intervalo e grau de confirmação quando conhecido.
- Confiança do extrator, qualidade da fonte, estado científico e prioridade são eixos distintos.
- Não há `notified_at` obrigatório em alerta nunca enviado; zero não substitui ausência.

## Persistência física e ciclo de vida

MongoDB versus PostgreSQL permanece OQ-003. Índice vetorial e documentos podem compartilhar ou separar backends; não há escolha. Chaves, índices, migrações, transações, concorrência, retenção, deleção de dados e backup são TBD. Datas e identificadores propostos deverão ser formalizados antes de qualquer código que dependa deles; ver OQ-020.
