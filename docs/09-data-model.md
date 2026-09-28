# Modelo de dados conceitual inicial

**Status: modelo amplo Proposed; contratos locais v1 Implemented conforme seção final (S7/ADR-014).** S1 descreve documentos, metadados, entidades, eventos, vetores e histórico, mas não fornece schema. Entidades e atributos desta seção são proposta desta consolidação a partir de S1/S2. Apenas o schema SQLite local 1 de documentos/versões/coletas está implementado em S8; não é schema aprovado de produção ou dos demais modelos conceituais.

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

SQLite é LOCAL/DEV, PostgreSQL é TARGET (S8/ADR-005/015). O schema local está
na seção de Foundation; regras analíticas, schema PostgreSQL, migrações, retenção,
remoção e backup continuam ligados aos milestones e a OQ-013/OQ-015. Não existe
backend vetorial implementado. FAISS é TARGET-PROTOTYPE para futuro índice derivado.

## Contratos v1 da fundação local

Implementados em [contracts.py](../src/aries/contracts.py), com dataclasses imutáveis
e validação no construtor; `RawDocument.from_mapping` também valida entrada JSON.
Violações geram `ContractError`, sem incluir valores recebidos na mensagem.

| RawDocument | Contrato |
|---|---|
| `schema_version` | String `"1"`; padrão quando omitida. Versões diferentes são rejeitadas. |
| `document_id`, `document_version` | Textos não vazios atribuídos pelo chamador; document_id interno independente da fonte e document_version identifica snapshot imutável (ADR-016). |
| `source_id`, `source_name` | Identidade e nome da fonte de aquisição; obrigatórios. |
| `original_url` | URL original HTTP(S) sem credenciais embutidas; validação apenas sintática, sem acesso à rede. |
| `collected_at` | Instante obrigatório com timezone; string ISO 8601 na entrada JSON e datetime no contrato. Offset preservado; precisão acima de microssegundos é rejeitada, nunca truncada silenciosamente. |
| `original_text` | Campo obrigatório, string literal ou null. Vazio e desconhecido são distintos. Não há limpeza ou tradução. |
| `external_id`, `title`, `language` | Texto não vazio quando conhecido; null/padrão None quando desconhecido. Idioma é declarado, não detectado. |
| `published_at_raw` | Representação textual original da publicação, sem parsing ou preenchimento. Preserva datas parciais e timezone se informado na representação. Null significa desconhecido. |
| `content_sha256` | Propriedade calculada sobre o texto exato em UTF-8; null se texto desconhecido. Não é campo aceito no JSON de entrada. |

Não se deriva data do evento, data de publicação ou idioma da coleta. Metadados
não participam do hash do texto, mas participam da comparação de versões (ADR-016).
Campos adicionais de publicador versus agregador/URL de aquisição serão definidos
pelo mapeamento de cada collector. A v1 ainda não foi homologada com payload externo.

`ExecutionRecord` exige ID de execução, etapa, versões de componente/configuração,
início/fim com timezone, tentativa inteira positiva e `ExecutionStatus`. Somente
`succeeded`, `failed_terminal` e `failed_retryable` estão implementados. Fim não pode preceder início.
Sucesso exige documento/versão/fonte e proíbe erro; falha exige código de erro e
permite ausência dos três identificadores quando a entrada não pôde ser identificada.
Referências parciais são rejeitadas. A versão de schema é `"1"`.

A CLI cria um UUID por execução e registra `validate_document` ou `store_document`.
ExecutionRecord recebeu campos opcionais aditivos: component e contadores
processed_count/created_count/duplicate_count/error_count; None é desconhecido e
zero é medido. Contadores conhecidos são inteiros não negativos; sucesso proíbe
erros. processed_count conta documentos que passaram no contrato de entrada;
created_count conta identidades novas, duplicate_count conta UNCHANGED, error_count
conta falhas da operação. VERSION_CREATED não é identidade nova nem duplicata:
está explícito em persistence_outcome, sem forçar soma dos contadores.

Mantêm-se os campos, fixture e invariantes da v1; component_version passa a 0.2.0.
A v1 ainda é por documento; registro agregado por collector/fonte (incluindo zero
itens e metadata de cursor/consulta) será uma evolução versionada em P2-01.
Não afrouxar a exigência atual de referência completa em sucesso para simular lotes.
Não há histórico durável de execuções, estado humano, modelo/prompt ou análise.

Verificação: [test_contracts.py](../tests/test_contracts.py), [test_cli.py](../tests/test_cli.py)
e [comandos](development.md). Demais entidades e estados deste documento continuam Proposed.

## Persistência local da Foundation

**Implemented:** [repository.py](../src/aries/repository.py),
[sqlite.py](../src/aries/persistence/sqlite.py); regras definidas previamente em
S8/ADR-016. O port não importa sqlite3; o adapter é LOCAL/DEV, PostgreSQL é TARGET.

| Operação | Resultado |
|---|---|
| `save(document)` | SaveResult(document canônico, outcome CREATED / VERSION_CREATED / UNCHANGED). |
| `get(document_id, document_version=None)` | Snapshot explícito ou último inserido; None se ausente. |
| `get_by_external_identity(source_id, external_id)` | Último snapshot da dupla exata, ou None. |
| `collection_times(document_id, document_version)` | Tupla de aquisições distintas na ordem de inserção, com offsets preservados. |

Identidade interna é opaca e independente da fonte (futuro collector pode gerar
UUID). Primeira gravação conserva o ID fornecido; `(source_id, external_id)` é
único quando conhecido e resolve duplicatas para o ID interno existente. O chamador
usa o documento canônico retornado; IDs alternativos de entrada não viram aliases.
Sem external_id, somente o ID interno permite replay. Não unir por hash/URL.

`content_sha256` é o nome compatível do content fingerprint: SHA-256 do texto exato
UTF-8, null quando desconhecido; vazio tem hash próprio. Hash não identifica documento.
Não há deduplicação semântica, embeddings, matching de fontes ou resolução de eventos.

| Caso | Comportamento |
|---|---|
| Mesma identidade/versão/evidência | UNCHANGED; sem documento/versão duplicados. |
| Nova coleta da mesma evidência | Preserva instante em observação, sem substituir collected_at do snapshot. |
| Mesmo token de versão, texto/metadados diferentes | VERSION_CONFLICT; transação revertida. |
| Token novo, evidência diferente | VERSION_CREATED, preservando versões antigas. |
| Token novo, evidência igual à última | Reutiliza versão anterior (UNCHANGED). |
| Replay de versão antiga | Recupera essa versão, sem promovê-la a última. |
| ID interno já ligado a outra dupla externa | IDENTITY_CONFLICT; sem fusão silenciosa. |
| Mesmo hash entre documentos/fontes distintos | Documentos permanecem distintos. |

Evidência comparada inclui todos os campos RawDocument exceto document_id,
document_version e collected_at. Observações são únicas por documento/versão/
representação ISO do instante; offsets diferentes são conservados. stored_at é
instante de gravação gerado em UTC, separado de publicação, coleta e evento.

Schema local 1, identificado por PRAGMA user_version e application_id `ARIE`:

| Tabela | Responsabilidade |
|---|---|
| documents | Identidade interna e dupla externa; UNIQUE(source_id, external_id). |
| document_versions | Revision de inserção, token de versão, payload JSON integral, fingerprint, stored_at; UNIQUE(document_id, document_version). |
| document_collections | Instantes de coleta de cada versão; FK para snapshot e chave composta de replay. |

BEGIN IMMEDIATE e restrições protegem check+write; cada save é atômico. Timeout
SQLite padrão: 5 segundos, configurável no adapter para testes; não há retries.
Leitura revalida RawDocument, identidade e hash. O adapter recusa banco de outra
aplicação ou schema incompatível e não faz migração destrutiva.

Erros próprios: PersistenceError, StorageBusy (retryable), IdentityConflict,
VersionConflict, IncompatibleDatabase e CorruptStorage. A CLI expõe somente códigos
sanitizados. Testes em [test_repository.py](../tests/test_repository.py) cobrem replay,
versões, offsets, campos ausentes, corrupção, lock, rollback, reabertura e fontes distintas.
Não há armazenamento de resultados analíticos, execuções ou notificações nesta fase.
