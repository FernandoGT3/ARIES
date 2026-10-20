# Modelo de dados conceitual inicial

## Estado e envelope S42-M

[GraphState e envelope privado](functional-multiagent-graph-v1.md) transportam os
contratos Raw/Prepared/Classification/Extraction/Summary/Priority sem alterações.
Recuperação contextual possui identidade, versão, fonte, direitos, hashes e hits
próprios; não altera evidências de domínio. Trace, erros e tempos ficam separados
do hash lógico. Não há migração ou novo schema de banco histórico.

## Contratos experimentais S39-P

`experimental-classifier-comparison-v1` liga admissão sintética, RightsRecord S15,
PreparedReference exata, descritores de método/configuração, tentativas S12 e
recibo com hashes/tempos reais. SUCCEEDED pode conter classificação ou abstenção;
INVALID_RESPONSE/OPERATIONAL_ERROR/NOT_EXECUTED/BLOCKED_AUTHORIZATION não fabricam
ClassificationResult. `invalid.json` impede consulta normal de lote corrompido.
Hash lógico é projeção separada dos recibos. Não modifica schemas físicos,
ClassificationResult, FunctionalAnalysisResult ou registros S31/S35/S37.
[Campos, identidade e persistência](experimental-classifier-comparison-v1.md).

S34-P acrescenta [PriorityAssessment](functional-prioritization-v1.md): referência
preparada, hashes S31/S32/S33, decisão ordinal com IDs de evidência/qualificadores,
motivo, revisão futura e `alert_authorized=false`. Persistência JSON privada; não
implementa a entidade Alert operacional nem migração de banco.

Atualização S32-P: ExtractionResult/Mention/CandidateEvent Implemented experimentalmente
em [extraction/contracts.py](../src/aries/extraction/contracts.py), com referência
preparada e classificação contextual, offsets e texto exato, método/regra e IDs
determinísticos. [Contrato](functional-extraction-v1.md). JSON privado, sem migração
das tabelas existentes; o modelo amplo abaixo permanece proposto.

**Status: modelo amplo Proposed; RawDocument/ExecutionRecord v1/v2 e PreparedDocument Implemented (S7–S11); ClassificationResult e contratos de corpus Implemented experimentalmente em S12, sem persistência analítica.** S1 descreve documentos, metadados, entidades, eventos, vetores e histórico, mas não fornece schema. Entidades e atributos desta seção são proposta desta consolidação a partir de S1/S2. O schema SQLite bruto ARIE/1 de S8 e o derivado ARIP/1 de S11 estão implementados em arquivos separados; não são schemas aprovados de produção ou dos demais modelos conceituais.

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
remoção e backup continuam ligados aos milestones e a OQ-021/OQ-015. Não existe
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
A v1 continua por documento; S9 implementa o registro agregado por fonte (incluindo
zero itens e consulta) na v2 descrita abaixo, sem cursor durável.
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

## Evolução P2-01 — contratos v2

S9/ADR-018 mantém todos os contratos v1 e o schema SQLite 1. A v2 é opt-in:
RawDocument exige schema_version="2" e metadata_json válido. O campo genérico é
string JSON imutável, objeto com chaves únicas, Unicode válido e valores finitos;
limite 1 MiB e serialização canônica. Não há campos PubMed específicos no core.
V1 rejeita metadata não nula. Snapshot anterior sem o campo é lido como None.

### Mapeamento do collector PubMed

| Campo | Regra |
|---|---|
| source_id / source_name | pubmed / PubMed; SRC-003. |
| external_id | PMID, obrigatório, dígitos positivos; nunca DOI/hash. |
| document_id / document_version | UUIDs candidatos; aplicação/repository resolvem identidade e versão conforme ADR-016/018. |
| original_url | URL canônica `https://pubmed.ncbi.nlm.nih.gov/{PMID}/`. |
| title | ArticleTitle com itertext: Unicode/entidades XML preservados como texto; ausente permanece None. |
| original_text | Apenas Abstract/AbstractText, se presente. Seções na ordem, labels seguidos de `: `, separadas por newline. Sem limpeza linguística/tradução; markup inline vira seu texto. Ausência é None, não título nem full text. |
| content_sha256 | SHA-256 UTF-8 do original_text assim extraído; a regra de P1 permanece. |
| published_at_raw | Valores literais presentes em Journal/JournalIssue/PubDate, concatenados em ordem por espaço; MedlineDate preservado. Para livro usa Book/PubDate; fallback ArticleDate. Sem converter a datetime ou preencher componentes. |
| collected_at | UTC no recebimento de cada lote EFetch; separado da publicação. |
| language | Primeiro Language declarado, sem inferir idioma; todos preservados em metadata. |
| metadata_json | content_scope (abstract/title_only/metadata_only); seções com label/category/text; journal, authors, publication_types, identifiers (inclui DOI quando fornecido), idiomas, MeSH, partes/atributos/caminho da data, versão do PMID, DateRevised/Completed e provenance (endpoint sem segredos, formato, parser_version, record_type). |

Suporta PubmedArticle e PubmedBookArticle. Campos opcionais ausentes não invalidam
registro. Não extrai texto PMC/publisher, OtherAbstract, afiliações completas ou todos
os elementos XML. Não guarda XML integral nem fidelidade byte a byte do markup;
metadata não é decisão de object storage. Preserva apenas o mapeamento explícito
acima. Tipo editorial não equivale a verificação de evidência científica.

Metadata estável participa da comparação de snapshots; a query pertence à execução,
portanto consultar o mesmo registro por outra query não cria versão. Alterar DOI,
título ou metadata pode criar snapshot com mesmo fingerprint do abstract. Primeira
persistência conserva UUID; repetição usa identidade canônica retornada. Sem matching
entre fontes. Reversão real de conteúdo cria nova versão, sem apagar a intermediária.

### Execução agregada de fonte

ExecutionRecord v2 exige scope="source", source_id e metadata_json e proíbe
IDs de documento individuais. Aceita sucesso com zero itens. V1 mantém exigência de
referência completa no sucesso; não se inventa documento para representar lote.

processed_count conta documentos válidos entregues ao consumidor; created_count
identidades criadas; duplicate_count snapshots reutilizados; error_count falhas
terminais da execução (0 ou 1, pois ela para na primeira falha). Retry HTTP recuperado
não é falha final. IngestionResult adiciona updated_count e recibos de
(document_id, document_version, external_id, outcome, content_sha256) por save.
Metadata da execução contém query, limites e failed_external_id quando identificável.

attempt=1 identifica esta invocação; cada tentativa HTTP tem seu próprio evento com
execution_id, fonte, operação, número, timestamp, duração, status/código sanitizado.
Configuração pública e resultado ESearch acompanham a saída CLI. Email, API key,
URLs com parâmetros e conteúdo textual não entram nos logs. Execuções são emitidas,
não persistidas no banco; salvar stdout/stderr localmente permite auditoria posterior.

## Mapeamento RSS — P2-02

RSSCollector em `collection/rss.py` entrega o **mesmo RawDocument v2** e o consumidor
usa o **mesmo DocumentRepository/schema SQLite 1**. Nenhum campo novo no core.
Contratos v1/v2 e ADR-016 permanecem; decisão de boundary em ADR-019.

| Campo / metadata | Regra implementada |
|---|---|
| source_id / source_name | Configurados por feed; nome opcional usa source_id. IDs rss e pubmed são reservados e rejeitados pelo collector RSS; não reaproveitar o ID de um feed para outro. |
| external_id | GUID não vazio, retirando apenas whitespace externo; isPermaLink=true (padrão RSS) exige URL HTTP(S). GUID opaco exige isPermaLink=false. Na ausência de GUID, URL absoluta do item declarada em link. Sem título/hash como identidade. |
| original_url | Link HTTP(S) válido do item, ou GUID URL quando permalink. Sem URL do item o contrato falha, mesmo com GUID opaco; não substitui pela URL genérica do feed. URL relativa/inválida/credenciais falha; URLs não são visitadas nem normalizadas por heurística. |
| document_id / document_version | UUIDs candidatos; resolução canônica pelo repository. Mesma dupla externa/evidência reutiliza snapshot e acrescenta observação. Texto ou metadata relevante alterada cria snapshot na mesma identidade. |
| title / original_text | title / description literal após decodificação XML; CDATA e HTML escapado permanecem texto, inclusive tags HTML literais. Ausência/branco vira None; não substitui description por título. Não há limpeza/tradução/full-text fetching. |
| content_sha256 | Regra original: SHA-256 UTF-8 de original_text, fingerprint, nunca identidade. Mesmo hash entre fontes não une documentos. |
| published_at_raw | pubDate literal, sem completar data/timezone. Metadata publication_date_status: missing, invalid, valid ou unknown_timezone; parsing RFC apenas diagnóstico, não altera o valor. Não infere data do evento. |
| collected_at | UTC no recebimento da resposta; não participa da comparação de snapshots. |
| language | dc:language do item, senão language declarado no channel, senão None; sem detecção. |
| metadata_json | transport=rss; content_scope=feed_summary quando há description, senão metadata_only; feed_title/feed_language, GUID/atributo, item_link_raw, identity_method, authors (author/dc:creator), categories/value/domain, updated_at_raw (dcterms:modified, fallback atom:updated), publication_date_status, provenance/feed_url/format/rss-2.0/parser_version. |

A estabilidade/unicidade de GUID/URL é responsabilidade editorial da fonte;
configuração exige verificação dessa semântica. GUID duplicado no recorte falha
explicitamente, sem sobrescrita. Sem GUID nem URL: MISSING_ITEM_IDENTITY. Mudança
posterior de GUID ou transição URL→GUID pode criar outra identidade; resolução de
aliases/matching cross-source está fora do escopo. Parâmetros/fragmentos de URL do
item são conservados; não se inventa canonicalização. URLs sem estabilidade exigem
outra estratégia documentada antes de habilitar a fonte.

RSS 2.0 UTF-8 apenas, campos textuais simples/CDATA; elementos singulares duplicados
ou markup XML aninhado neles falham. Título, resumo, autoria/categorias e datas são
opcionais. Namespace dc:creator/language e dcterms:modified são suportados; demais
extensões (incluindo content:encoded/full text) não são adquiridas. Datas de build do
channel e headers HTTP não entram no snapshot, evitando versões artificiais por
rebuild do feed. Cada invocação mapeia no máximo o número pedido; não há paginação
nem promessa de cobertura dos itens restantes/históricos.

ExecutionRecord v2 mantém contadores/erros/recibos existentes. O pequeno protocolo
CollectionParameters expõe apenas execution_metadata(); Collector é parametrizado
pelo tipo de requisição. CollectionRequest preserva query/max_records/batch_size
PubMed; FeedRequest contém max_records. Source/URL ficam em RSSSource. O consumidor
não lê query, feed URL ou HTTP e não tem ramificação por fonte. Falha interrompe a
execução e conserva saves anteriores; malformed XML falha antes de entregar itens.

## PreparedDocument — P3-01

**Implemented** em [preprocessing/contracts.py](../src/aries/preprocessing/contracts.py),
[Preprocessor](../src/aries/preprocessing/pipeline.py) e
[PreparedDocumentRepository](../src/aries/preprocessing/repository.py); ADR-020/S11.
É a versão preparada de DocumentVersion, sem criar outro contrato NormalizedDocument.
RawDocument v1/v2 permanece imutável e compatível. Classificação, entidades, scores,
embeddings e resultados de modelos não fazem parte desse contrato.

| Campo / propriedade | Contrato implementado |
|---|---|
| source_document_id / source_document_version | Referência obrigatória ao snapshot bruto exato; nunca latest ou external_id. |
| prepared_text / normalized_title | Textos separados, sem concatenação/fallback de título para corpo. None = ausente; string vazia = conteúdo vazio após preparação. |
| language / language_original | Idioma declarado com casing seguro de código simples / valor literal da fonte. None quando ausente; códigos desconhecidos conservados com warning. Sem detecção, tradução ou confiança. |
| transformation_version / configuration_version | preprocessing-v1 / preparation-default-v1 na implementação atual; política fixa, sem flags ou aliases latest. |
| created_at | Instante de criação com timezone, não data da publicação/coleta/evento. Replay conserva o primeiro instante persistido. |
| operations / warnings | Tuplas imutáveis: etapas executadas por campo e avisos de conteúdo ausente/vazio, markup preservado e idioma desconhecido/não mapeado. Operação registrada pode não alterar um texto já normalizado. |
| runtime_version / unicode_version | Implementação e versão exata do Python; versão UCD usada. Registradas para reprodução, sem modelo/prompt. |
| schema_version | "1"; validação rejeita campos desconhecidos, tipos inválidos, fingerprints inconsistentes e instantes sem timezone. |
| prepared_id | SHA-256 da lista JSON [source_document_id, source_document_version, transformation_version, configuration_version]. Identidade do derivado, não do documento/evento. |
| input_sha256 | SHA-256 do RawDocument completo via asdict, com collected_at.isoformat(). Inclui metadata e identidade; não apenas texto. |
| content_sha256 | SHA-256 UTF-8 do prepared_text exato; None para texto ausente, hash próprio para vazio. |
| output_sha256 | SHA-256 do objeto {normalized_title, prepared_text, language}. Exclui relógio e identidade; é fingerprint, não chave de merge. |

JSON usado nos fingerprints tem chaves ordenadas, ensure_ascii=True e separadores
compactos. to_mapping/from_mapping permitem roundtrip e verificação; matches_source
confere referência e hash do snapshot. URL, ID externo, datas e metadata completas
continuam no bruto, sem cópia indiscriminada no derivado. Não há mapa de offsets:
qualquer extração futura deverá indicar se seus trechos pertencem ao preparado ou
original; posições não podem ser transferidas automaticamente entre versões.

### Persistência preparada local

[prepared_sqlite.py](../src/aries/persistence/prepared_sqlite.py) implementa save/get
em **arquivo separado**, application_id ARIP/schema 1, tabela prepared_documents.
Colunas: prepared_id, referência ao snapshot, versões de transformação/configuração,
payload JSON completo e output_sha256; chave composta única equivalente à identidade
derivada. O banco ARIE/schema 1 e as três tabelas brutas permanecem intactos.

save retorna PreparedSaveResult(document canônico, CREATED/UNCHANGED). Mesma chave
com evidência idêntica, exceto created_at, reutiliza o registro inicial. Divergência
(inclusive input_sha256, operações ou runtime) gera PREPARATION_CONFLICT; atualizar
transformação/configuração explicitamente quando o comportamento mudar. Chaves
novas conservam versões anteriores, mesmo se fingerprints de conteúdo coincidirem.
Mesmo conteúdo em identidades/fontes diferentes nunca provoca fusão.

BEGIN IMMEDIATE, timeout 5 s e rollback por operação; sem retries automáticos.
Leitura revalida contrato, identidade e fingerprints. Erros de banco/lock/corrupção
reutilizam os códigos existentes; formatos ARIE/ARIP não são intercambiáveis.
Não há FK entre arquivos: conservar os dois bancos juntos. O serviço resolve o
snapshot antes de preparar; auditoria deve conferir matches_source após leitura.
Perder o banco bruto perde a evidência, mesmo com o derivado intacto. Não há migração
PostgreSQL, object storage, retenção ou transação distribuída implementados.

### Execução da preparação

PreparationService reutiliza ExecutionRecord v1 por documento, stage=prepare_document,
component=aries.preprocessing e versões da transformação/configuração. processed_count
conta snapshots recuperados; created_count conta derivados novos; duplicate_count
conta UNCHANGED; error_count é 0/1. Falha antes de recuperar origem não inventa
source_id: recibo mantém requested_document_id/version fora do ExecutionRecord.

Texto ausente/vazio produz sucesso com warning, sem classificação implícita.
Falhas de contrato, snapshot ausente ou persistência são explícitas. Lote de 1–100
seleções continua após erro esperado por item; sucesso anterior permanece e a CLI
retorna exit 1 se houver falha. Cada tentativa tem UUID/tempos próprios; o derivado
canônico conserva created_at original. Execuções são emitidas, não armazenadas.

## Classificação experimental — P4-01 / S12

Contratos em [classification/contracts.py](../src/aries/classification/contracts.py)
e [corpus.py](../src/aries/classification/corpus.py), conforme ADR-021.
Modelo conceitual Classification/Analysis recebe apenas este subconjunto técnico;
nenhuma tabela analítica ou entidade/evento é criada. Guia canônico:
[classification-task-v1.md](classification-task-v1.md), decidido em S15 para calibração, NOT FROZEN.

| Contrato / campo | Regra |
|---|---|
| PreparedReference | prepared_id, snapshot_sha256, source_document_id/version e transformation_version/configuration_version da preparação. Hash cobre PreparedDocument.to_mapping completo, inclusive runtime/avisos/created_at, usando JSON canônico de ADR-020. validate exige igualdade com o snapshot fornecido. |
| EvidenceSpan | field=prepared_text ou normalized_title; start/end inteiros, intervalo [start,end) não vazio em índices de caracteres Python do **preparado**, não bytes/UTF-16 nem offsets do bruto. Validado contra o campo da referência exata. O trecho pode ser recuperado sem duplicar conteúdo nos logs. |
| ClassificationResult | Referência, classifier_id/version, configuration_version, task_version, label_guide_version, decision, label, reason_code, evidence, created_at com timezone e schema_version="1". |
| decision / label | classified exige Label relevant/irrelevant e evidência; abstained exige label=None. Erro operacional não é ClassificationResult. Sem score/confidence/probability, entidades, resumo, prioridade ou modelo fictício. |
| reason_code | Código ASCII em maiúsculas, não texto recebido da fonte. No baseline, EXPLICIT_AMR_PHRASE, NO_RULE_MATCH ou motivo explícito de abstenção. NO_RULE_MATCH registra intervalo examinado; não prova ausência científica. |
| result_id | SHA-256 de [PreparedReference, classifier_id, classifier_version, configuration_version, task_version, label_guide_version]. |
| result_sha256 | SHA-256 de todos os campos do resultado exceto created_at, sem propriedades calculadas; mesmo input/política produz mesma identidade/fingerprint, instante separado. |
| Classifier | Port classify(PreparedDocument) → ClassificationResult; propriedades de identidade/política. Não importa provider/framework. Saída validada pelo serviço; adapters traduzem falha esperada para ClassificationError. |

Roundtrip JSON rejeita campos extras (inclusive score sem semântica), enumerações
inválidas, referência/hash divergente e instantes sem timezone. Campos de versão
são IDs explícitos; não resolvem aliases latest. Comparação exige mesma tarefa/guia
e política uniforme; nova referência/política não sobrescreve a anterior.

ClassificationService lê preparado e bruto pelos ports existentes, valida o vínculo
antes de classificar e reutiliza ExecutionRecord v1. stage=classify_document,
component=aries.classification, versão/config do classifier. processed_count conta
preparados recuperados; error_count é 0/1. ClassificationAttempt acrescenta
classified_count e abstained_count, mutuamente exclusivos em sucesso. Abstenção é
execução succeeded; erro gera result=None. created_count/duplicate_count permanecem
None porque não houve save analítico. UUID de execução distingue novas invocações.
Erros: PREPARED_DOCUMENT_NOT_FOUND, RAW_DOCUMENT_NOT_FOUND, LINEAGE_MISMATCH,
INVALID_CLASSIFICATION, CLASSIFICATION_FAILED e códigos de persistência existentes.

**Persistência:** resultados/execuções são retornados em memória e JSON explícito,
sem ClassificationRepository ou tabela prematura no cenário C. ARIE/1 e ARIP/1 são
lidos e continuam intactos. Exportar cada execução em arquivo separado permite
conservar recibos, mas não constitui histórico durável gerenciado pelo ARIES.
Persistência analítica e retenção continuam em P6-01/OQ-021.

**Extensão operacional S31-P:** o envelope privado `functional-classification-v1`
conserva ClassificationAttempt/ClassificationResult sem alterações, acrescentando
fonte/URL/ID externo/datas, recibo de preparação e referência aos direitos. Resultados
ficam em `runs/<run_id>/results.json`; `summary.json` contém contadores e hashes de
software. Dois bancos locais mantêm os schemas ARIE/1 e ARIP/1. Reexecução cria novo
recibo, conserva snapshots e produz o mesmo result_id/result_sha256 quando entrada e
método não mudam. Não é tabela analítica, corpus humano ou novo schema científico.
[Operação](development.md#classificação-funcional-offline--s31-p).

**Extensão prospectiva S37-P:** `functional-prospective-v1` referencia RawDocument
admitido por identidade/versão, raw/observed hashes e registro de direitos existente.
Manifesto selecionado, PreparedDocument integral, FunctionalAnalysisResult validado,
fila, resumo, falhas e recibo ficam em JSON privado, sem ClassificationRun precedente
ou novo banco. prepared_id=null somente na falha anterior à preparação; resultados
posteriores null/SKIPPED. Não é bundle S35 nem schema científico novo.
[Contrato e identidade lógica](functional-prospective-selection-v1.md).

### Corpus e LabeledExample

Corpus schema 1 contém corpus_id/version, task_version, label_guide_version,
provenance e lista de exemplos. LabeledExample contém example_id, PreparedReference,
label, evidence, rationale, annotation_status/version, annotator_id opcional,
annotated_at, task/guide/corpus versions, provenance, leakage_group_id e split.
Não incorpora texto ou cópia de RawDocument/PreparedDocument. Versões/procedência
precisam coincidir com o manifesto; IDs de exemplo e referência são únicos nele.
Revisões/anotações individuais devem permanecer em manifests/artefatos separados;
o manifesto comparado tem uma decisão por PreparedDocument.

- provenance=synthetic: status synthetic (rótulo/evidência obrigatórios) ou
  needs_review (label=None); annotator_id=None. Nunca representa decisão humana.
- provenance=human: ID pseudônimo de 1–64 caracteres ASCII alfanuméricos/._-,
  sem email; status draft/adjudicated/needs_review. Software valida estrutura,
  não comprova participação/competência/autorização do anotador.
- split=None até atribuição posterior. Se atribuído, train/validation/test para
  todos os exemplos; validator recusa identidade documental, mesmo corpo não vazio
  ou leakage_group_id em partições distintas. Não cria grupos/splits nem detecta
  equivalência semântica/eventos desconhecidos.
- Loader local até 1 MiB, UTF-8, sem chaves duplicadas/NaN; referências e spans são
  conferidos contra export separado de PreparedDocument. Falhas são explícitas.

Fixtures novas em tests/fixtures/classification são **SYNTHETIC / ENGINEERING FIXTURES**,
com bruto, preparado e manifesto separados para auditar lineage. Timestamps fixos,
labels e pseudofontes são dados de teste, não anotações humanas/tempos de coleta real.
**ANNOTATED SCIENTIFIC CORPUS = NOT YET AVAILABLE.**

## Corpus e anotações independentes — S14

Implemented para engenharia em [annotation/contracts.py](../src/aries/annotation/contracts.py)
e [workflow.py](../src/aries/annotation/workflow.py), ADR-022. Sem schema SQL novo.
O [protocolo canônico](classification-annotation-protocol-v1.md) define significado,
governança e lifecycle. Não altera Corpus/LabeledExample existentes.

| Artefato | Contrato implementado |
|---|---|
| CandidateManifest / corpus-manifest-v1 | corpus_id/version, provenance, task/guide/protocol, exemplos sem texto, plano amostral nullable e manifest_sha256 integral. Rejeita versões desconhecidas, ID/referência duplicados e snapshot/idioma divergentes. |
| CandidateExample | example_id, PreparedReference exata, source_id, language, group_id nullable, selection_reason, governance_status/reference, attribution, annotation_status=candidate. source_id é conferido pelo curador contra raw; language/ref pelo validator. |
| HumanAnnotation / human-annotation-v1 | ID, exemplo/ref/manifest hash, pseudônimo, rodada, draft/submitted, labeled/needs_review, label/offsets/motivo, instante, procedência e versões. needs_review sem label; decisão binária com evidência. |
| Adjudication / adjudication-v1 | ID, exemplo/ref/manifest hash, hashes integrais das anotações originais, adjudicador, decisão/evidência/motivo/instante e versões. Nenhum voto automático; originais preservados. |
| Blind package / blind-annotation-package-v1 | Manifest/corpus versions, revisor/rodada, refs, idioma e texto/atribuição quando permitidos. Sem seleção/query/grupo/split/predictions/outras respostas. |
| Frozen bundle / frozen-annotation-corpus-v1 | Novo corpus_version, frozen_at, manifesto candidato, revisores/rodada, todas as anotações/adjudicações e corpus_sha256. Revalida originais e só aceita decisões resolvidas/submissões completas. |

JSON UTF-8 até 1 MiB/chaves únicas, reaproveitando read_json. Códigos opacos começam
por letra ASCII, até 64 caracteres alfanuméricos/._-. governance_reference é código
de registro revisado, não caminho local. Instantes com timezone, offsets do preparado
em caracteres Python, sem transposição para raw. O import confere o produto exato
exemplos×revisores de uma rodada; draft/incompleto não é importado silenciosamente.
Correção usa novo ID/rodada/arquivo; write_artifact recusa destino existente.

Hashes detectam inconsistência, não autenticam humanos nem impedem adulteração de
todos os artefatos. Sem registry global; operador preserva versões/histórico. Primeiro
uso humano válido de guia/protocolo é evidência de freeze semântico, não criado por
fixture. Congelamento de corpus não atesta prontidão científica. Grupos/splits e
ponte para Corpus avaliado permanecem futuros; não se perdem as anotações ao converter
posteriormente para uma decisão de referência por snapshot.

## Calibração, direitos e consenso — S15

[ADR-023](15-decisions.md#adr-023--scientific-classification-study-design-and-human-review-governance)
extende somente JSON local. Os contratos anteriores de raw, prepared, classificação,
evaluation e schemas SQL permanecem intactos.

| Artefato | Extensão implementada |
|---|---|
| RightsRecord | Hash do artefato preparado exato; três permissões bool/null para display/store/redistribute, license_id, terms_reference, rights_evidence, rights_checked_at, rights_notes. Qualquer true exige evidência/data; não verifica validade jurídica. |
| CandidateExample | rights e selection_metadata opcionais para compatibilidade v1. Metadata é objeto JSON canônico serializado em string: external_id, canonical_url, publication_date literal, publication_start/end conservadores, sampling_stratum, selection_order, content_fingerprint. Nenhum label sugerido. |
| CandidateManifest / corpus-manifest-v2 | Exige rights/selection_metadata por item e selection_protocol_version, selection_plan_sha256, created_at. Hash integral e pool hash no sampling_rationale. corpus-manifest-v1 continua legível com fingerprints antigos preservados. |
| closed-independent-round-v1 | Manifest hash, rodada, revisores A/B, instante e hashes completos ordenados das submissões, closure_sha256. Agreement exige fechamento íntegro. |
| independent-agreement-v1 | Agreement pré-consenso com pares totais/resolvidos/incertos, numerador, denominadores, kappa nullable, thresholds/gate e procedência. Não produz labels ou métricas de classifier. |
| consensus-adjudication-v1 | Wrapper de Adjudication v1: participant_ids A/B, adjudication_mode=two_reviewer_consensus, status agreed/consensus_adjudicated/needs_expert_adjudication. Subregistro mantém refs/hashes/rationale; adjudicator_id é o registrador A ou B. |

Para procedência human, revisão exige RightsRecord com display/store explícitos e
consenso A/B no freeze. unresolved corresponde a needs_review/label=null e bloqueia
congelamento. Bundle v1 incorpora wrapper e originais; leitura legado synthetic
preservada. Papéis/decisões humanos não são autenticados pelo schema. APIs e validação
em [development](development.md#calibração-científica--s15); significado dos campos
no [protocolo](classification-annotation-protocol-v1.md). Publicação de manifestos
privados requer revisão própria; a presença de hashes não remove confidencialidade.

## Pool histórico — S16

Contratos JSON locais em [historical_pool.py](../src/aries/historical_pool.py),
sem novo schema físico ou mudança de RawDocument/PreparedDocument:

| Contrato | Vínculos e conteúdo |
|---|---|
| ContentPermission | source_id/external_id/observed_sha256 do conteúdo observado antes da persistência; internal_storage, internal_display, annotation_display, redistribution bool/null; licença/termos/evidência/data/notas/atribuição. True exige evidência e instante; redistribuição exige atribuição. |
| governed-reference-v1 | Projeção RawDocument identificada na metadata, título/corpo ausentes; mantém fonte/ID/URL/publicação/idioma/coleta, hash observado e flags de disponibilidade. Não se apresenta como abstract integral armazenado. |
| historical-candidate-pool-v1 | pool_version/provenance/created_at, hashes de estratégia/software/recibo/pool; entradas com candidato S15, refs exatas, raw/observed hashes, origens de aquisição, permissão e todos os motivos objetivos de exclusão. Vazio é válido, não cria calibração. |
| historical-acquisition-receipt-v1 | Query/feed/intervalo, execution IDs, categoria/fonte, versões, frames/IDs/lotes/offset, limites, contagens, tradução/warnings, tentativas/erros, timestamps e hashes de resposta. |
| historical-coverage-v1 | Contagens descritivas por fonte/período/idioma, motivos sobrepostos, texto disponível/armazenado, direitos, duplicação de aquisição e erros. Sem labels ou métricas científicas. |
| calibration-replacement-v1 | Manifesto original/novo, candidato original/motivo/substituto, instante, pool/plano/protocolo/sampler, déficit; nunca produz resposta humana. |

O hash observado exclui somente ID/versão internos e collected_at; conserva metadata
da fonte. Sem storage autorizado, conteúdo transitório é descartado após projeção,
logo o hash não permite reconstruir o texto. Permissão explícita posterior vincula
esse hash e exige conferir nova resposta; conteúdo alterado não herda autorização.
RightsRecord S15 é derivado para o snapshot preparado exato e preserva seus campos.
annotation_display separado condiciona governance_status; não altera o schema legado.
Publication/export textual requer redistribuição e atribuição, além dos direitos
internos; referência não é atestado jurídico. `provenance=human` identifica universo
real destinado a revisão humana, **não** a existência de anotação.

Pool.validate verifica fingerprints, origem registrada, lineage, candidatos/direitos
e critérios objetivos; campos extras no pool/entrada são recusados. Raw/Prepared e
recibo são necessários para inspeção/seleção offline. Recibos são evidência local,
não assinaturas digitais nem prova de integridade contra quem reescreva todos os
artefatos/hashes. Dados reais permanecem privados e ignorados pelo Git.

## Contratos de auditoria S17 implementados

`eligibility-audit-item-v1`: source/external_id, previous_reference, RawDocument,
PreparedDocument exato, evidência temporal, rights_evidence, ContentPermission,
origens/grupo e item_sha256. `reaudit-index-v1`: vínculo ao pool S16, referências aos
itens, início/fim, falhas/limitações e hash dos recibos; software.json identifica
a árvore executada. ExecutionRecord registra cada fase. `eligibility-funnel-v1`
separa ocorrências/identidades descobertas, materializados, elegíveis e calibração.
Replay recusa alteração de snapshot, permissão, recibo, temporalidade ou lineage.
[Definições/alcance](eligibility-reaudit-v1.md). Nenhuma mudança em Raw/Prepared,
ARIE/1, ARIP/1 ou schemas científicos; metadata dp não inventa dia de publicação.

## Contratos S18 — expansão e sampler auditado

`materialization-expansion-plan-v1` liga configuração, baseline/diagnóstico, IDs
materializados, origens nos frames históricos e hashes. `reaudit-index-v1` de uma
expansão referencia esse plano. `eligibility-audit-item-v2` guarda a resolução
`artifact-rights-v2` (política/override/permissões/evidência); leitura v1 preservada.
`audited-sampler-input-v1` contém hashes dos candidatos, provas temporais e índices;
artefatos individuais são necessários para reconstrução, evitando JSON textual monolítico.
`audited-sampler-diagnostic-v1` informa capacidade/deficits com selected_count=0;
`eligibility-funnel-v2` usa esse mesmo algoritmo para READY TO SELECT.

`corpus-manifest-v3` acrescenta eligibility_policy_version/eligibility_view_sha256;
v1/v2 omitem esses campos e conservam seus hashes. Reposição v3 registra vistas
anterior/nova em `calibration-replacement-v2`; formato anterior permanece compatível.
Consumidores de anotação/fechamento aceitam v3, verificados apenas em fixtures.
Raw/Prepared, NFC, ARIE/1/ARIP/1 e evaluator v2 não mudaram.
[Semântica/validação](governed-expansion-v1.md#vista-auditada-e-diagnóstico).

## Contratos S19 — frame e capacidade ECDC

official-listing-receipt-v1 liga metadata/controles/cursor a recibo HTTP e hash de
resposta, sem título/corpo. ecdc-historical-frame-v1 liga listagens, configuração,
software, baseline e término/falhas; exaustão é recomposta. ecdc-capacity-report-v1
conserva populações, capacidade/quotas/déficits e um dos três vereditos, selected_count=0.
[Método canônico](ecdc-historical-capacity-v1.md). Novos itens usam os contratos S18;
overlay de origens em memória integra o hash da vista sem migração de dados anteriores.

## Contratos S20 — desenho e prova marginal

`calibration-design-v2` exige target_n=60, source_margins=36/24,
acquisition_stratum_margins=21/18/15/6, seed/ranking e hash do plano S15,
janela/idioma/ausência de geografia, grouping/precedência/vista/gates/algoritmo e
suas versões. Campos extras, tipos ou escolhas divergentes da decisão são rejeitados.
A versão de grouping nomeia a regra existente em analyze_pool; não a substitui.

`calibration-feasibility-report-v1`: design/hash, audited_view_sha256, status/verdict,
feasible, materializados/elegíveis, eligible_by_cell/margins, excluded_first_reason,
group_constraints, states_examined, witness_cell_counts/margins ou null, razões
estruturadas de inviabilidade, ready_to_select_n60, readiness_scope=DESIGN_CAPACITY_ONLY,
calibration_sample=NOT_CREATED, selected_count=0 e human_checkpoint_required=true.
O relatório de disco inclui s19_diagnostic, conservando seu veredito e déficits.
Não contém referências aos 60 IDs, labels ou corpus-manifest; witness é só contagem.

CLI: erro esperado produz stderr sanitizado status=incomplete, feasible=null,
READY=UNKNOWN e exit 1. Relatório completo factível ou inviável: exit 0, criação
exclusiva 0600; não sobrescreve arquivos. Runtime stdlib, sem alteração dos schemas
antigos ou bancos. [Contrato, método e limites](calibration-design-v2.md).

## Contratos S21 — seleção lógica e execução separadas

[calibration-selection-result-v2](calibration-selection-v2.md) é próprio, sem mudar
corpus-manifest-v1/v2/v3. design completo incorpora versão/hash do plano S15,
seed/ranking, margens requeridas, recorte e versões de vista/gates/grouping/precedência.
Envelope registra schema, algoritmo, traversal S15, identidade de componentes,
políticas de direitos/publicação, design_sha256, audited_view_sha256,
source_artifacts/base_pool_sha256, lineage S19/S20 e checkpoint S21 restrito.

selected contém 60 PreparedReference exatas, source/language/stratum, ordem,
posição/chave histórica, component_sha256 e hashes de candidato/raw/recibo temporal/
item auditado/direitos. selection_sha256 cobre essa lista; manifest_sha256 cobre
todo payload. target_n/selected_count=60, margens efetivas, composição diagnóstica,
60 componentes e estado CREATED são revalidados; campos extras/tipos divergentes
falham. Nenhum texto, label, predição ou resultado científico.

calibration-selection-execution-v1 registra created_at com timezone, checkpoint,
manifest_sha256, software_sha256, versões Python/SQLite/Unicode e execution_sha256.
software.json conserva commit-base/dirty e mapa/hash de src/config. O recibo liga
execução e manifesto lógico; instante/pasta não mudam o hash lógico. Bundle válido
exige exatamente os três arquivos e validação completa. Reabrir exige os artefatos
privados de origem e checkout com os hashes src/config da execução; hashes não são
assinaturas. Novas execuções nunca sobrescrevem anteriores. Diretório 0700, JSON
0600, limite existente de 1 MiB por arquivo; falha de disco pode deixar tentativa
incompleta para inspeção. Nenhuma migração de banco ou export de dataset.

## Contratos S22 — pacotes internos, mapping e readiness

[Contrato canônico](annotation-packages-v1.md): calibration-annotation-package-v1
preserva a allowlist existente de apresentação e referencia o hash do mapping;
calibration-annotation-mapping-v1 conserva seleção/vista e evidências por example_id.
annotation-package-execution-v1 liga hashes de bytes, instante e software;
preannotation-readiness-report-v1 separa prontidão técnica de autorização humana.
example_id existente identifica o documento; annotation_id permanece identidade de
resposta futura, não criada. Nenhuma conversão implícita em CandidateManifest nem
migração Raw/Prepared/SQLite. Texto real e mapping ficam exclusivamente privados.

## S23 — contratos auxiliares de checkpoint/transporte

[Contrato canônico](preannotation-checkpoint-and-response-integration-v1.md): preannotation-human-checkpoint-v1 e dossiê;
s22-response-batch-v1 e s22-integrated-responses-v1 são envelopes de governança/I/O.
HumanAnnotation permanece o único contrato científico, sem alteração de campos,
enums ou identidade. annotation_id é obrigatório, recebido e validado pelo identifier
existente; nenhum gerador novo. PreparedReference vem do mapping S22 por example_id.
Histórico/recibos privados são arquivos exclusivos, sem mudança de schema SQL.

## S24 — contratos de apresentação prospectiva

[Contrato canônico](reviewer-presentation-and-human-governance-v1.md): reviewer-presentation-plan-v1 privado vincula
seleção/mapping, versão/seed, membership canônico e listas/hashes A/B. Pacotes
calibration-annotation-package-v2 substituem apenas a promessa de mesma ordem da
geração v1. Checkpoint preannotation-human-checkpoint-v2 inclui novo binding e
predecessor REJECTED, permanecendo PENDING/decision=null. Não é aceito implicitamente
pelo validator/import v1. HumanAnnotation, PreparedReference, SQL e NFC inalterados.

## Contratos adicionais S25 — sem migração científica

[provisional-machine-request/pass/annotation/generation-receipt-v1 e governança
S25](provisional-machine-labeling-v1.md#contratos-e-validação) são arquivos privados,
sem schema SQLite novo. PreparedReference/EvidenceSpan/Label existentes preservados.
Passes têm provenance machine-only e estado development-only; não aceitam campos
de identidade humana, gold ou avaliação. Timestamps de geração declarados separados
do manifesto lógico e do recibo local de importação.

## Contratos S26 — executor e plano próprios

[Contrato canônico](machine-executor-and-model-selection-v1.md): machine-executor-descriptor-v1,
machine-executor-preflight-v1, machine-model-selection-plan-v1,
model-selection-benchmark-v1, machine-run-provenance-v1 e machine-model-selection-result-v1.
Fingerprint de descriptor/configuração identifica candidato; binding liga plano,
artefatos e runs. Recibos de execução separados do plano lógico; âncora externa
exigida na verificação. JSON privado, nenhum schema SQL ou contrato científico alterado.

## S28 — binding e evidências de processo

`machine-model-selection-execution-binding-v1`, `s28-external-execution-anchor-v1`
e `s28-process-evidence-v1` são envelopes privados novos; mantêm internamente os
contratos S26/S27. Resultados permanecem `machine-method-result-v2`, sem mudar
HumanAnnotation ou bancos. [Contrato](machine-model-benchmark-and-selection-v1.md).
Novos manifestos canônicos excluem recibos/timestamps de execução; respostas e
proveniência conservam seus próprios instantes. Artefatos antigos não são reserializados.

## S29 — decisão do modelo e gates de prontidão

Schemas próprios s29-initial-model-descriptor-v1, s29-model-readiness-v1 e s29-context-capacity-v1; último implementado/testado, não materializado para os 60 reais. Campos de estado distinguem pin esperado de arquivo verificado. Nenhum schema Raw/Prepared/HumanAnnotation/S25/S26 alterado. Binding real ausente; nenhum CoT persistido.
[Contrato e limites S29](gpt-oss-20b-execution-and-readiness-v1.md).

Complementação S29: descriptor e proveniência de probe prospectivos v2 acrescentam
estados separados seleção/readiness e Resource Semantics v2; evidências v1 intactas.
Falhas futuras usam syntax_malformed_count/schema_validation_failure_count/contract_invalid_count,
sem migrar ou recalcular malformed S28. Ver contrato canônico S29.

## Complemento S43-M — integração contextual offline

S43-M usa envelope privado próprio: snapshot preparado comum,
configuração/software, contexto, mensagens/respostas e resultados por agente,
durações e hashes. row.analysis contém apenas projeção histórica de preparação;
row.experimental não é FunctionalAnalysisResult. Sem mudança de schema físico
histórico.
[Contrato e limites](contextual-multiagent-offline-v1.md).
