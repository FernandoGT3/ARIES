# Integração Funcional com Lote Real Autorizado — engenharia offline v1

Frente provisória, sem número S. Implementação em `extensions/functional_batch/`.
S49 v18 permanece encerrado para uma entrada autoral. S50 portal/feedback e S51
Protocolo A continuam independentes. Nenhuma recuperação A, coleta remota, documento
real novo, geração externa, avaliação científica ou publicação é autorizada aqui.

## Contrato e fronteiras

`admission.validate(manifest, index)` valida o schema fechado
`functional-batch-test-only-v1`; campos desconhecidos são rejeitados. O
[modelo incompleto](functional-batch-manifest-template-v1.json) é deliberadamente
não executável: nulls e seis entradas PENDING devem falhar. Preencher em
armazenamento privado, nunca inserir documentos completos no Git.

| Campo | Regra |
| --- | --- |
| schema, mode, purpose | valores exatos do modelo; TEST_ONLY não é autorização humana |
| batch_id | identidade não vazia; plano/hash associado ao diretório exclusivo |
| documents | seis posições, duas SCIENTIFIC_ARTICLE, duas NEWS, duas OFFICIAL_COMMUNICATION |
| context | entradas RAG_CONTEXT, INCLUDE, CONTEXT_AUTHORIZED; correspondência exata com sources do índice S48 |
| reserved | três inventários obrigatórios: S51, CALIBRATION_60, HISTORICAL_FIXTURES_S47_S49 |
| isolation | EXCLUDE_RELATED ou ALLOW_AUTHORIZED_CONTEXT, escolha explícita por finalidade |
| index_sha256 | fingerprint do índice S48 autorizado, revalidado integralmente |

Cada entrada contém exatamente:

- `snapshot`: grant S48, admission S47 com RawDocument e RightsRecord, e PreparedDocument.
  Conserva fonte, URI original quando existente, identidade externa, idioma,
  versão de preparação e hashes. O grant não é criado pelo runner.
- `identity`: document_id, document_version, source_id, external_id, raw_sha256,
  prepared_sha256, content_sha256 e duplicate_group explícito.
- `category`, `dataset` (TECHNICAL_PILOT ou RAG_CONTEXT) e `origin`
  (NEW_AUTHOR_FIXTURE ou REAL_DOCUMENT).
- `decision`: INCLUDE ou EXCLUDE; `reason` obrigatório. Exclusões são reportadas.
  `admission_state` deve corresponder: ADMITTED ou EXCLUDED, respectivamente.
- `allowed_fields` e `display_fields`: subconjuntos de normalized_title/prepared_text.
  Todo campo de entrada não vazio deve estar permitido. Não há truncamento ou
  redação silenciosa do snapshot. Campos de exibição devem estar permitidos.
- `rag_policy`: QUERY_ONLY ou CONTEXT_AUTHORIZED.
- `rights_reference`: fingerprint exato do RightsRecord.
- `settings`: configuração existente S48, exclusivamente SIMULATED.

Direitos de armazenamento e exibição interna, evidência, vínculo ao conteúdo,
validade UTC e grants existentes são obrigatórios, inclusive para entradas
excluídas deste modelo prospectivo. Direitos são revalidados antes de cada item
incluído e na reabertura; revogação conhecida deve bloquear o acesso ao bundle.
`reopen(..., revoked=True)` rejeita revogação informada pelo chamador.
O contrato não consulta registro externo de revogação. Não inferir licença pelo
acesso público. A API de execução rejeita **qualquer REAL_DOCUMENT**, mesmo se
admitido estruturalmente. Só aceita novas fixtures declaradamente autorais; a
veracidade dessa declaração e dos inventários exige revisão do operador.

## Isolamento dos conjuntos

Cada inventário possui evidence_reference, members e sha256 dos membros. Membros
usam o mesmo schema de identidade. Inventário vazio só expressa ausência declarada,
não prova ausência de corpus externo: testes usam reservas fictícias explicitamente
TEST_ONLY; a admissão futura exige inventários reais completos e revisados.

Colisão ocorre por document_id (inclusive versões relacionadas), identidade externa
na mesma fonte, hash raw/preparado/conteúdo ou duplicate_group. Documentos incluídos
do piloto devem ser distintos entre si e dos três conjuntos reservados; contexto
RAG também não pode colidir com reservas. Não há detector novo de similaridade:
near-duplicates dependem do grupo explicitamente curado, não de uma alegação de
cobertura semântica automática.

EXCLUDE_RELATED rejeita o índice inteiro se houver relação consulta/contexto.
Não filtra hits silenciosamente nem modifica o índice. Para recuperação legítima
de documentos relacionados, ALLOW_AUTHORIZED_CONTEXT exige também a permissão
CONTEXT_AUTHORIZED da consulta e da fonte contextual. Essa exceção nunca permite
colisão com S51/calibração/históricos. Falhas conservam códigos auditáveis.

## Composição executável

```python
from functional_batch.workflow import run, reopen

result = run(manifest, index, encoder, private_output)
view = reopen(private_output)
```

PYTHONPATH deve incluir `src:extensions:experimental`. Encoder é o componente S48
local; nenhum download é iniciado. Nos testes, apenas encode é substituído por
vetores TEST_ONLY. FAISS, contratos, parsers e grafo são reais, geração SIMULATED.
Não há parâmetro executor, opção LIVE, callback de coleta remota ou sessão cloud.

Fluxo: validação integral → claim exclusivo → SnapshotCollector (RawDocument já
admitido, sem rede) → ingest existente → SQLite raw → PreparationService/S11 →
SQLite preparado → snapshot exato → s49.workflow.run SIMULATED → hooks S48 no único
StateGraph S42 → recuperação → A05 → A06 → normalização S47 → A08 → A09 consultivo.
S48 recebe o snapshot persistido no hook preparation; não prepara novamente.
O timestamp de preparação pode diferir do prospectivo; todos os demais campos
preparados devem coincidir, inclusive versões/runtime/Unicode/hashes.

Falhas esperadas de ingestão/preparação ficam individuais. Falhas contratuais e
operacionais dos agentes usam o roteamento existente, com predecessores válidos
e downstream SKIPPED. Irrelevância e abstenção conservam rotas distintas. Falha
inesperada ou de persistência deixa lote incompleto bloqueado, sem retry/resume
nem substituição de resultados. Não há segunda política A09: score nulo,
alert_authorized=false, NEEDS_HUMAN_REVIEW quando o resultado exige revisão.

## Persistência, idempotência e reabertura

Diretório privado `data/` exclusivo via S39/S37, sem caminho vindo de IDs do usuário.
Plan.json inclui manifesto, índice, software e proveniência. Cada item preserva
recibos de ingestão/preparação e bundle S49 independente. SQLite fecha antes do
selamento agregado. Receipt.json inventaria os bytes de todos os arquivos do lote,
inclusive bancos e checkpoints; result.json é a projeção determinística.

Mesmos diretório e plano concluídos retornam reabertura; plano divergente, claim
concorrente ou diretório incompleto falham. Não se promete exactly-once distribuído.
`reopen` valida hashes, direitos ativos, software, vínculos ao plano, índice e
bundles com verificadores existentes, e recompõe a projeção para comparação.
Não coleta, prepara, calcula embeddings, constrói grafo ou executa agentes.
Recibos com hashes não são assinaturas contra um operador que possa reescrever
toda a cadeia; preservar inventários de auditoria independentes.

## Projeção read-only para S50-A

Schema `functional-batch-query-v1`; sem alteração do frontend ou de seus contratos
atuais. Um futuro adaptador S50-A poderá consumir esta projeção, sem reprocessar.

| Campo | Semântica |
| --- | --- |
| plan_sha256, batch_id | lineage do lote, nunca autorização LIVE |
| provenance | TEST_ONLY/SIMULATED; real_generation_calls=0 |
| documents | identidade, preparação, hashes, categoria, decisão, status/erro e direitos |
| agents | A05/classification, A06/extraction, A08/summarization: status, erro, resultado e hash |
| priority | projeção consultiva S47 sem cópia redundante da extração; sem alerta |
| normalization | resultado S47 apenas se os dois campos tiverem exibição permitida |
| retrieved | IDs/hashes/rank/score dos hits, sem texto contextual |
| rag por agente | included, sent, accessed, retrieval_consumed, cited, citation_provenance, contract_validated |
| counts | contagem por estado documental, sem métricas científicas |

`sent=[]`, `accessed=NOT_OBSERVED` e `retrieval_consumed=false` no S49 SIMULATED.
Referências citadas são SIMULATED; validade contratual não prova consumo causal,
compreensão ou benefício. Evidência primária permanece no resultado validado do
documento preparado; contexto não a substitui. Sem ambos os campos autorizados
para exibição, resultados textuais e normalizações são inteiramente omitidos;
identidades/hashes/status continuam visíveis. Nenhum prompt, resposta bruta, grant,
credencial, URI ou texto de contexto integra a projeção. Ela é privada interna,
não exportação pública. Conteúdo validado visível exige direitos ativos.

Esta API não importa LIVE histórico nem o apresenta como execução do lote.
Históricos S41/S49 continuam nos verificadores próprios. NOT_EXECUTED identifica
itens excluídos ou que falharam antes do grafo; falhas de agente mantêm SIMULATED.

## Validação e limites

`tests/test_functional_batch.py` cobre admissão, direitos, expiração, hashes/versões,
colisões, isolamento específico, preparação individual, falhas A05/A06/A08,
abstenção, SKIPPED, prioridade, adulteração, concorrência e reabertura sem execução.
A suíte padrão bloqueia rede. Não representa demonstração em seis documentos reais.

```sh
PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 .venv/bin/python -m pytest -q tests/test_functional_batch.py tests/test_s47.py tests/test_s48.py tests/test_s49.py
MYPYPATH=src:extensions:experimental .venv/bin/mypy --follow-imports=silent extensions/functional_batch
```

## Próximo checkpoint humano

Revisar seis entradas reais, direitos por campo/finalidade, inventários completos,
grupos de duplicidade, índice independente e segregação dos 30 documentos S51 e
dos 60 de calibração. A execução real permanece bloqueada nesta API e exige tarefa
própria; eventual LIVE exige contratos/autorizações operacionais próprios. Nenhum
rótulo, gold, agreement, precision/recall/F1 ou benefício RAG foi produzido.
S50-A/B e S51-A/B preservados; Protocolo B condicional, guia NOT FROZEN.
