# P0-A — admissão prospectiva e composição local v1

**IMPLEMENTED LOCALLY / TESTED WITH AUTHOR FIXTURES / P0-B NOT AUTHORIZED.**
Implementação: `extensions/prospective_batch/`; regressões:
`tests/test_prospective_batch.py`. Este contrato aplica as ADRs 045/048/049 e os
contratos S47/S48/S49, sem alterar suas identidades ou o runner
[functional_batch v1](functional-batch-offline-v1.md). Não cria outro StateGraph,
classificador, índice paralelo, supervisor, endpoint ou S52.

## Escopo e modos

A origem (`NEW_AUTHOR_FIXTURE` ou `REAL_DOCUMENT`) é independente do modo.
A única análise suportada aqui é **SIMULATED**, pelo mesmo `s49.workflow.run()`.
`REAL_DOCUMENT` pode ser admitido prospectivamente com decisão humana específica;
nenhum documento real foi adquirido ou processado em P0-A. Resultado SIMULATED
sobre texto real não é inferência real, classificação científica ou vigilância.
`TRANSMIT=true` não habilita LIVE: não existe porta/executor LIVE neste módulo.
O modelo inicial gpt-oss-20b, prompts, parsers, parâmetros e supervisores históricos
não mudam. Uma evolução LIVE exige seu próprio contrato e autorização.

O caminho de entrada é **snapshot já disponível e autorizado**, reutilizando
`SnapshotCollector`, ingestão e PreparationService. PubMed/RSS continuam com seus
coletores próprios, fora deste executor. `ACQUIRE` é uma permissão declarada,
não um comando de coleta; não há aquisição remota automática. PubMed abstract e
resumo RSS não são promovidos a texto integral.

## Fase 1 — pré-admissão e preparação

`preparation_plan(candidates)` não prepara texto nem exige hash preparado.
Valida de zero a 12 candidatos locais (zero permite índice vazio); o manifesto posterior exige seis posições
em três categorias, duas de cada. O limite de preparação permite também contexto
separado e é compatível com o limite S48 de fontes do índice.

Cada candidato tem schema fechado:

| Campos | Significado |
| --- | --- |
| `grant` | Estrutura S48/S47 contendo RawDocument exato, RightsRecord, referências e validade; sem PreparedDocument nesta fase |
| `origin`, `category` | Origem autoral/real e artigo/notícia/comunicado |
| `purpose` | `P0_TECHNICAL_PILOT_LOCAL` |
| `policy_reference` | Evidência/política compartilhável por vários documentos; não dispensa vínculo individual dos direitos ao hash |
| `decision`, `reason` | INCLUDE/EXCLUDE e justificativa; exclusão não executa preparação |
| `duplicate_group` | Grupo declarado de relação documental; não é confirmação epidemiológica |
| `content_scope` | abstract, feed_summary, full_text, title_only, metadata_only ou editorial_excerpt governado |
| `event_date` | null ou valor textual e citação literal no corpo; não inferido da coleta |
| `permissions` | ACQUIRE, USE_SNAPSHOT, PREPARE, EMBED, PROCESS_SIMULATED, DISPLAY, TRANSMIT; bool ou null, sem coerção de inteiros |
| `allowed_fields`, `display_fields` | normalized_title/prepared_text; nenhuma redação silenciosa do input |
| `rag_policy`, `settings` | QUERY_ONLY/CONTEXT_AUTHORIZED e configuração S48 SIMULATED existente |

Fonte, URI, identidade externa quando disponível, idioma, título, texto, publicação
original, coleta e metadata são preservados no RawDocument. Datas parciais ou
aparentemente divergentes permanecem como recebidas; não são completadas nem
corrigidas automaticamente. A anotação opcional de evento é evidência textual,
não validação de cronologia ou normalização temporal universal. Conteúdo ausente
permanece ausente, com warnings/abstenção conforme os componentes históricos.

`editorial_excerpt` é uma extensão prospectiva fechada e não pode ser obtido por
simples troca de rótulo. Exige `p0-editorial-excerpt-admission-v1` com identidade
do documento de origem, URL e versão hash da resposta adquirida, resposta privada
imutável, regra `reviewed-editorial-ranges-v2`, faixas INCLUDE/EXCLUDE completas,
offsets/hashes/motivos, recomposição exata, omissões e caráter parcial explícitos.
O RawDocument e sua metadata devem coincidir com essa prova. USE_SNAPSHOT e
PREPARE precisam estar autorizáveis e o direito de armazenamento deve ser válido.
A prova não concede HUMAN_DECISION, INDEX, execução SIMULATED, exibição ou LIVE.

`prepare(candidates, approval, output)` exige decisão PREPARE vinculada ao plano,
USE_SNAPSHOT/PREPARE e armazenamento permitido. Persiste raw/prepared SQLite,
recibos de ingestão/preparação e snapshots preparados. Falhas esperadas por item
ficam INGESTION_FAILED/PREPARATION_FAILED; os demais continuam. Falha inesperada
ou de persistência deixa bundle incompleto e bloqueia retomada automática.

Preparação pode usar direitos de armazenamento sem exibição, desde que nenhum
campo de exibição seja solicitado. **S48/S47 ainda exigem armazenamento e exibição
internos para admitir seus snapshots ao grafo/índice**. Esta extensão não falsifica
esses direitos: um preparado store-only não pode atravessar essa fronteira.
Uma futura necessidade de processamento S48 sem direito interno de exibição
exige extensão contratual própria; não afeta a preparação já suportada.

## Decisões privadas e fronteira de confiança

`Approval(path, sha256)` recebe um recibo privado previamente materializado pelo
operador e um digest independente revisado. Não gera decisões ou aprovações.
Schema fechado `p0-local-approval-v1`: target_sha256, action, purpose, origins,
kind, reviewer, decision_reference, approved_at, valid_until e revoked.

- Ações separadas: PREPARE, INDEX, EXECUTE_SIMULATED.
- Uma aprovação de preparação não autoriza indexação nem análise.
- Uma decisão de lote pode abranger várias entradas; não se exige aprovação
  humana repetida por documento quando a política válida abrange os artefatos.
- TEST_ONLY só admite a origem NEW_AUTHOR_FIXTURE; REAL_DOCUMENT exige
  HUMAN_DECISION, evidência humana real e aprovação específica P0-B.
- Campos `approved=true`, referências em memória ou o grant isolado não passam
  pelo contrato fechado de aprovação e pelo vínculo ao hash do plano.
- A aprovação é reaberta antes da escrita e de cada item; expiração ou revogação
  bloqueia novas operações. Reabertura histórica valida a decisão e seu vínculo,
  sem exigir que sua janela operacional continue aberta. Direitos permanecem ativos.

São recibos locais verificáveis, **não assinaturas digitais ou autenticação de
identidade humana**. O operador é responsável por conferir a evidência externa e
fixar o digest revisado; alguém capaz de reescrever todos os arquivos e hashes não
é impedido por esses hashes. Nenhuma aprovação P0-B efetiva foi criada nos testes.
Revogação conhecida pode bloquear `reopen(..., revoked=True)` ou
`reopen_preparation(..., revoked=True)`; não existe serviço automático de consulta
a licenças/revogações. Não reutilizar decisão para plano alterado.

## Fase 2 — índice, manifesto congelado e execução

Interfaces públicas em `prospective_batch.workflow`:

| Interface | Resultado / efeitos permitidos após autorização |
| --- | --- |
| `reopen_preparation(directory)` | Reabre recibos e direitos, sem preparar novamente |
| `context_plan(preparation_directory)` | Plano INDEX vinculado ao recibo de preparação do contexto |
| `build_context(preparation_directory, encoder, approval, output)` | EMBED explícito; usa build_index S48, persiste índice/decisão/recibo |
| `reopen_context(directory)` | Confere índice, fontes, preparação e decisão, sem encode/retrieve |
| `execution_plan(batch_id, preparation, context_directory, reserved)` | Congela seis posições, índice, software, configurações e referências dos recibos |
| `run(plan, approval, encoder, output)` | EXECUTE_SIMULATED separado, EMBED/PROCESS_SIMULATED por input; grafo existente |
| `reopen(output, revoked=False)` | Verificação e projeção, sem coleta, preparação, embeddings ou agentes |

Diretórios são privados sob `data/`, exclusivos, sem symlinks; outputs não podem
ser descendentes dos bundles de entrada/aprovação protegidos. Preparações e índice
continuam necessários para reabertura; seus caminhos e hashes integram o plano.
Os limites de JSON privado S39 e de fontes/chunks/tokens do S48 continuam aplicáveis;
não há truncamento silencioso para acomodar documentos grandes.

O manifesto referencia bytes dos recibos e também os registros exatos; não aceita
snapshots avulsos como prova de preparação autorizada. Confere configurações,
software, seis categorias/posições, fontes exatas do índice e os inventários
S51, CALIBRATION_60 e HISTORICAL_FIXTURES_S47_S49. Inventários devem ter referência
e hash; inventário vazio é declaração limitada, não prova sobre toda a internet.

Política inicial EXCLUDE_RELATED: relações conhecidas entre entradas, contexto e
reservas bloqueiam o manifesto. Não descartam dados nem afirmam que relatos do
mesmo evento sejam duplicatas inúteis: exigem revisão da seleção/grupos. Não há
detector universal de near-duplicates. Índice não vazio requer contexto preparado e admitido; índice vazio é permitido com
preparação e aprovação próprias, sem tornar RAG requisito universal.
query não entra automaticamente no índice. Mantêm-se evidência primária e contexto
RAG distintos, sem promoção de citações contextuais a evidência do documento.

O runner reutiliza o grafo, normalização S47, roteamento e validadores S49.
Irrelevância, abstenção, falha/timeout e resposta inválida preservam predecessores
e SKIPPED downstream. A09 experimental continua NEEDS_HUMAN_REVIEW, score null,
alert_authorized=false. A política S34 calculável permanece fora deste modo.

Idempotência é por diretório e plano exato: bundle completo é reaberto; diretório
incompleto, concorrente ou plano diferente bloqueia, sem retomar agentes.
Não há exactly-once distribuído nem consumo global de uma aprovação entre hosts.
Preservar o diretório aprovado e não iniciar novas execuções fora da decisão humana.

## Saída para outras frentes

`prospective-batch-query-v1` é privada e não compatível por renomeação com a API
S35/S37 do frontend. Reutiliza a projeção histórica por item, sem mudar sua v1.

- S50-A: ID/versão/fonte, origem, proveniência, status/erro por agente, hashes de
  resultados, evidências e resumo quando permitidos, content_redacted, A09 e RAG.
  Fontes contextuais aparecem por IDs/hashes; sem texto contextual irrestrito.
- S50-B: plan_sha256, document_id/version, bundle_sha256 e result_sha256 vinculam
  feedback futuro append-only; não implementa escrita, usuários ou feedback.
- S51-A: manifesto congelado, software/configuração, versões, reservas, contagens
  operacionais e recibos; nenhuma métrica científica ou aprovação de protocolo.
- P1: source_id, collected_at, published_at_raw, idioma, versão e evento literal
  opcional; nenhuma coleta agendada ou data do evento inferida.

Dados brutos completos permanecem privados. Sem ambos os campos de exibição,
os conteúdos dos agentes/normalização são omitidos mesmo quando SUCCEEDED.
A projeção registra SIMULATED, zero gerações reais, avaliação NOT_PERFORMED;
retrieval_consumed=false e accessed=NOT_OBSERVED permanecem como na composição
S49 simulada. Citação simulada não é referência gerada em LIVE ou benefício causal.

## Aceite P0-A e autorização P0-B

Regressões usam somente fixtures autorais e decisões TEST_ONLY. Substituem encode
no teste de composição; FAISS, ingestão, S11, StateGraph, parsers e persistência
são reais. Não demonstram processamento dos seis documentos reais ou inferência.
Resultados e comandos: [desenvolvimento](development.md#p0-a--composição-prospectiva-local).

Antes de P0-B: selecionar fontes/escopos permitidos, obter direitos individuais e
políticas compartilhadas verificáveis, aprovar preparação, revisar snapshots e
inventários, aprovar índice e plano SIMULATED final com fingerprints efetivos.
Aquisição remota, publicação Git/CI, exibição em portal e eventual LIVE/GCP exigem
escopos próprios. S50/S51 permanecem independentes; Recovery A pós-v18 não ocorreu.
