# A09-P1 — contrato e política de priorização consultiva v1

**Estado: IMPLEMENTED / VERIFIED OFFLINE com fixtures autorais, 16/11/2026;
regressão integral PENDENTE** (falha externa conhecida, seção 8).
Branch `feat/a09-consultative-e23`, base `4dca253` (`origin/main`). Nenhuma
inferência, GCP, rede, corpus E23 ou artefato científico selado foi usado.
Avaliação científica: `NOT_PERFORMED`.

Requisito FR-007; roadmap Phase 8 / P8-01 (prioridade candidata, parcial);
objetivo acadêmico AO-05. OQ-009 continua aberta.

## 1. Objetivo e escopo

A A09 ajuda o pesquisador a decidir **quais candidatos merecem revisão e por quê**,
apenas com informação verificável. Não estima risco, não confirma surtos, não
substitui o pesquisador e não autoriza alertas.

A09-P1 entrega:

- um contrato versionado, estrito e reabrível, `a09-consultative-assessment-v1`;
- uma política determinística mínima, `a09-consultative-routing / a09-p1-v1`;
- testes sobre entradas sintéticas e tipadas.

Fora do escopo: integração com C0/C1-v2/C1-v3 (A09-P2/P4), fila ou portal
(A09-P3), endpoints, persistência operacional, scheduler, novo modelo, pesos por
patógeno/geografia/fonte e qualquer alteração em S34, S47, S50, S51 ou E1.

## 2. Componentes reutilizados

| Componente | Uso em A09-P1 | Alteração |
| --- | --- | --- |
| `aries.prioritization` (S34) | `PriorityAssessment`, `METHOD`, `VERSION`, `LIMITATIONS` | Nenhuma |
| `aries.classification/extraction/summarization` | Resultados canônicos tipados e seus hashes selados | Nenhuma |
| `aries.preprocessing.contracts.fingerprint` | Identidade lógica e selo da avaliação | Nenhuma |
| `extensions/s47/priority.py` | Estados `S34_COMPATIBLE`, `NEEDS_HUMAN_REVIEW`, `ABSTAINED`, `NOT_RELEVANT`, `INCOMPLETE` e o veto `EXPERIMENTAL_SCORE_FORBIDDEN` | Nenhuma |
| `demo/s50/priority.py` | `PROCESSING_ERROR`, `NOT_OBSERVED`, distinção revisão indicada × realizada, verificação sem `decide()` | Nenhuma |
| `demo/s51/c1v2.outcome` | Vocabulário de desfecho por etapa (`VALID`, `VALID_EMPTY`, `REJECTED`, …) | Nenhuma; somente alinhamento de nomes |
| `extensions/s51_b_c1v3/validation.py` | Registro `PARTIAL` da variante V1 motiva `VALID_PARTIAL` | Nenhuma; não importado |

Implementação nova, aditiva, em `extensions/a09_consultative/` (`contracts.py`,
`policy.py`, `__init__.py`). O pacote fica fora de `src/aries` (fingerprint
histórico) e dos pacotes que entram nas assinaturas C1, F e C1-v3, que enumeram
pacotes por nome. Nenhum produtor científico é importado.

## 3. Contrato

### Entrada `ConsultativeInput`

| Campo | Semântica |
| --- | --- |
| `document_id`, `document_version` | Identidade documental; deve coincidir com todos os resultados |
| `a05`, `a06`, `a08` | `StageObservation(outcome, reason_code)` registrada pela origem |
| `origin` | `OriginRef(modality, condition, source_sha256)`; `modality` ∈ `RULE_BASELINE`, `GENERATIVE`, `UNKNOWN` |
| `classification`, `extraction`, `summary` | Resultados canônicos já reabertos, ou `None` |
| `s34_assessment` | `PriorityAssessment` canônico já reaberto, ou `None` |
| `evidence` | `EvidenceCatalog(redacted, entries)` de evidências exibíveis já projetadas, ou `None` |
| `review_record` | `ReviewRecordRef`: referência opaca (identidade, hash, documento) a uma revisão registrada externamente, ou `None`. Não é autenticada nem lida em P1 e não é validação científica |

Desfechos aceitos por etapa: `VALID`, `REJECTED`, `OPERATIONAL_ERROR`,
`BLOCKED_BEFORE_SEND`, `SKIPPED`, `SKIPPED_NOT_FORWARDED`,
`SKIPPED_UPSTREAM_FAILURE`, `NOT_OBSERVED`; mais `ABSTAINED` no A05 e
`VALID_EMPTY`/`VALID_PARTIAL` no A06. `VALID_PARTIAL` só existe quando a origem o
registrou explicitamente.

### Saída `ConsultativeAssessment`

| Campo | Semântica |
| --- | --- |
| `document_id`, `document_version`, `prepared_id`, `snapshot_sha256` | Identidade e snapshot preparado comum a todos os resultados observados |
| `origin` | Condição/modalidade de origem, quando conhecida |
| `upstream` | Uma `StageRecord` por etapa: desfecho, código da origem, hash e método/versão do resultado |
| `s34_assessment_sha256` | Hash do assessment S34 usado; nulo fora de `S34_COMPATIBLE` |
| `routing` | Encaminhamento consultivo (seção 4) |
| `score`, `score_method`, `score_version` | `0/1/2` e `conservative-review/amr-evidence-v1` somente em `S34_COMPATIBLE`; caso contrário, todos nulos |
| `reason` | `code` estável, `stage`, `description` do catálogo e `criteria` observados |
| `limitations` | Códigos e descrições do catálogo; inclui as limitações S34 quando há score |
| `support` | Estado agregado, referências por identidade e qualificadores de eventos |
| `review` | `indication` × `performed`, com registro externo opcional |
| `method`, `version`, `schema_version` | `a09-consultative-routing`, `a09-p1-v1`, `a09-consultative-assessment-v1` |
| `alert_authorized` | Sempre `false`; qualquer outro valor é rejeitado |

`to_mapping()` acrescenta `assessment_id` (identidade lógica: documento, snapshot,
origem, etapas, assessment S34 e versão da política) e `result_sha256` (selo).
`from_mapping()` exige o conjunto exato de chaves e o mesmo selo. Score nulo não é
prioridade zero.

Nenhum texto documental é copiado. O artefato contém apenas identidades, hashes,
categorias, tipos de evento, qualificadores e códigos.

## 4. Estados e regras de encaminhamento

Precedência fixa A05 → A06 → A08; a primeira condição determinante decide.

| `routing` | Quando | `reason.code` | Revisão indicada |
| --- | --- | --- | --- |
| `S34_COMPATIBLE` | A06 por `rule-extractor/limited-en-v1`, A08 válido e assessment S34 íntegro | `S34_REVIEW_PRIORITY_PRESERVED` | `REQUIRED` se score > 0; `NOT_INDICATED` se 0 (como S34) |
| `NEEDS_HUMAN_REVIEW` | A06 válido e não vazio de método sem política numérica validada | `EXTRACTION_POLICY_NOT_VALIDATED` | `REQUIRED` |
| `ABSTAINED` | A05 absteve-se | `CLASSIFICATION_ABSTAINED` | `REQUIRED` |
| `NOT_RELEVANT` | A05 classificou como irrelevante | `CLASSIFIED_IRRELEVANT` | `NOT_INDICATED` |
| `INCOMPLETE` | Etapa não executada/não observada, A06 generativo válido porém vazio (evidência insuficiente, não falha) ou assessment S34 ausente | `STAGE_NOT_EXECUTED`, `STAGE_NOT_OBSERVED`, `GENERATIVE_EXTRACTION_EMPTY`, `S34_ASSESSMENT_NOT_PROVIDED` | `REQUIRED` só para A06 vazio; demais `NOT_DETERMINED` |
| `PROCESSING_ERROR` | Rejeição contratual, erro operacional ou bloqueio antes do envio | `CONTRACT_REJECTED`, `OPERATIONAL_ERROR`, `BLOCKED_BEFORE_SEND` (com `stage`) | `NOT_DETERMINED` |
| `NOT_OBSERVED` | Nenhum resultado A05 observado | `NOT_OBSERVED` | `NOT_DETERMINED` |

Justificativas das indicações: S34 já define `requires_human_review = score > 0`;
S47/S50 já exigem revisão para extrações experimentais; a especificação do A05
prevê encaminhar item incerto à revisão e item não pertinente ao registro
([agentes](05-agent-system.md)). Um A06 vazio sobre documento relevante não
comprova ausência de AMR, por isso também é indicado à revisão.

**`VALID_EMPTY` não é falha técnica.** `INCOMPLETE/GENERATIVE_EXTRACTION_EMPTY`
significa evidência insuficiente sobre um A06 estruturalmente válido: o
`StageRecord` A06 mantém o desfecho `VALID_EMPTY` (ou `VALID`) e o hash do
resultado, a revisão é indicada e nenhuma limitação de falha é emitida
(`FAILURE_NOT_NEGATIVE_RESULT`, `INCOMPLETE_NOT_NEGATIVE_RESULT`). Rejeição
contratual, erro operacional e bloqueio antes do envio vão para
`PROCESSING_ERROR`, sem resultado nem hash, com revisão `NOT_DETERMINED`. Se o A08
não estiver válido, os dois ramos generativos (vazio e não vazio) acrescentam
`SUMMARY_NOT_AVAILABLE` sem mudar o encaminhamento.

`review.performed` é `NOT_OBSERVED`, salvo quando um `ReviewRecordRef` do mesmo
documento é fornecido (`RECORDED`). A recomendação nunca declara revisão realizada.
A indicação não muda com o registro, e `assessment_id` também não. `RECORDED`
apenas aponta um registro externo: P1 confere formato e identidade documental, não
autentica o registro nem lê o S50-B, e acrescenta a limitação
`REVIEW_RECORD_NOT_SCIENTIFIC_VALIDATION`. Registro de revisão não é validação
humana científica nem gold. A ligação autenticada com o S50-B fica para um
incremento posterior (A09-P3).

Regras R1–R10 do incremento:

| Regra | Implementação |
| --- | --- |
| R1 | Assessment S34 preservado sem chamar `decide()`/`assess()`; sem assessment, `INCOMPLETE/S34_ASSESSMENT_NOT_PROVIDED` |
| R2 | Método fora de `rule-extractor/limited-en-v1` nunca recebe score; assessment junto dele falha com `A09_EXPERIMENTAL_SCORE_FORBIDDEN` |
| R3 | Todo evento sai como `TEXTUAL_CANDIDATE_NOT_CONFIRMED`; outro estado é rejeitado (`A09_EVENT_PROMOTED`) |
| R4 | `negation`/`uncertainty` copiados do resultado; o motivo S34 do evento (`NEGATED_EVENT`, `UNCERTAIN_EVENT`) preservado |
| R5 | A06 válido e vazio → `INCOMPLETE/GENERATIVE_EXTRACTION_EMPTY`, score nulo |
| R6 | `VALID_PARTIAL` → limitação `PARTIAL_EXTRACTION_RECORDED`; nada é restaurado; inválido sem elementos ou com extrator S34 |
| R7 | Falhas, etapas não executadas, abstenção e não observação são estados e códigos distintos |
| R8 | Tipos, identidade, snapshot, hashes entre etapas, sequência, modalidade e vínculos S34 verificados; inconsistência levanta `ContractError` com código `A09_*` |
| R9 | Nenhum campo aceita concordância, revisão Q/F ou referência automatizada; limitação `STRUCTURAL_VALIDITY_NOT_SCIENTIFIC_ACCURACY` sempre presente |
| R10 | Sem relógio, rede ou I/O; saída depende só da entrada e da versão da política; ordem do catálogo de evidências irrelevante |

## 5. Compatibilidade com S34, S47 e S50

- **S34**: lógica, pesos, thresholds, método e versão intocados; constantes
  verificadas por teste de regressão. A09-P1 não recalcula assessments.
- **S47**: os cinco estados S47 mantêm o nome e o significado. A09-P1 é mais
  estrito em um ponto: S47 calcula o S34 quando ele falta; A09-P1 devolve
  `INCOMPLETE/S34_ASSESSMENT_NOT_PROVIDED`, porque a política consultiva não é
  produtora de score.
- **S50**: `PROCESSING_ERROR` e `NOT_OBSERVED` preservados. Correspondência:
  `review.indication` `REQUIRED`/`NOT_INDICATED`/`NOT_DETERMINED` ↔
  `review_status` `REQUIRED`/`NOT_INDICATED`/`NOT_OBSERVED`; `review.performed`
  ↔ `review_performed`; `support.status` estende `reference_status` com
  `PARTIALLY_AVAILABLE` e `NOT_APPLICABLE`. O contrato S50 não foi alterado.
- **S51**: vocabulário de desfecho idêntico ao `outcome()` C1-v2, acrescido de
  `VALID_PARTIAL` e `NOT_OBSERVED`.

## 6. Evidência, negação, incerteza e incompletude

Referências usadas: no caminho S34, as `mention_ids` e `event_reviews` do
assessment; no caminho generativo, todas as menções e eventos do A06. Cada uma é
resolvida contra o catálogo só por `(kind, target_id)` e pelo hash da extração:

| Situação | Estado | `evidence_id` |
| --- | --- | --- |
| Exatamente uma entrada compatível | `AVAILABLE` | preservado |
| Nenhuma entrada | `NOT_AVAILABLE` | nulo |
| Mais de uma entrada compatível | `AMBIGUOUS` | nulo |
| Entrada ligada a outro resultado | `INCOMPATIBLE` | nulo |
| Catálogo redigido | `REDACTED` | nulo |

Sem catálogo, tudo fica `NOT_AVAILABLE`. Nada é reconstruído por busca textual.
A falta de evidência literal é declarada (`SUPPORT_NOT_FULLY_AVAILABLE` ou
`SUPPORT_REDACTED`), mas não muda o encaminhamento.

Qualificadores no caminho generativo são os registrados pela origem, sem
reverificação pela gramática S34 (`QUALIFIERS_AS_RECORDED_NOT_REVERIFIED`).

A sequência entre etapas é verificada: A06/A08 só podem ter resultado depois de
A05 relevante, e A08 só depois de A06 válido. Por isso o padrão histórico S35
(A06/A08/S34 executados também sobre documentos irrelevantes) não é admitido em
P1; aceitá-lo exige decisão própria.

## 7. Exemplos interpretáveis

Saídas reais da política sobre fixtures autorais (hashes abreviados).

**S34, evento afirmativo com evidência permitida.** "Antibiotic resistance was
detected.": `routing=S34_COMPATIBLE`, `score=2`,
`score_policy=conservative-review/amr-evidence-v1`,
`reason=S34_REVIEW_PRIORITY_PRESERVED` (critérios `A05_LABEL=relevant`,
`A06_S34_ELIGIBLE=true`, `S34_REASON=SUPPORTED_AFFIRMATIVE_AMR_EVENT`),
`support=AVAILABLE` (menção `resistance` e evento `resistance_detection` com
`s34_reason_code=AFFIRMATIVE_AMR_EVENT`), `review=REQUIRED/NOT_OBSERVED`,
limitações base + as sete S34, `alert_authorized=false`.

**Generativo com evento negado.** "Antibiotic resistance was not detected.":
`routing=NEEDS_HUMAN_REVIEW`, `score=null`,
`reason=EXTRACTION_POLICY_NOT_VALIDATED` (stage A06), evento com
`negation=explicit` e `candidate_state=TEXTUAL_CANDIDATE_NOT_CONFIRMED`,
`support=NOT_AVAILABLE` (sem catálogo), limitações
`GENERATIVE_SCORE_NOT_VALIDATED`, `QUALIFIERS_AS_RECORDED_NOT_REVERIFIED`,
`CANDIDATE_EVENTS_NOT_CONFIRMED`, `SUPPORT_NOT_FULLY_AVAILABLE`.

**Generativo vazio.** `routing=INCOMPLETE`, `reason=GENERATIVE_EXTRACTION_EMPTY`,
`score=null` (não zero), `review=REQUIRED`, limitação
`EMPTY_EXTRACTION_NOT_AMR_ABSENCE`.

**A06 rejeitado.** `routing=PROCESSING_ERROR`, `reason=CONTRACT_REJECTED`
(stage A06), A08 `SKIPPED_UPSTREAM_FAILURE`, `score=null`,
`review=NOT_DETERMINED`, limitação `FAILURE_NOT_NEGATIVE_RESULT`.

## 8. Testes executados

`tests/test_a09_consultative.py`, 38 testes, todos com fixtures autorais e a
suíte offline de `tests/conftest.py`:

| Caso | Resultado verificado |
| --- | --- |
| Menção S34 | score 1, `REQUIRED`, referência de menção |
| Evento afirmativo S34 | score 2, referência `AVAILABLE` com `evidence_id` permitido |
| Ausência S34 (A05 relevante autoral, como S44-M) | score 0, `NOT_INDICATED`, `LEXICAL_ABSENCE_NOT_AMR_ABSENCE` |
| Evento S34 negado/incerto | score 1, qualificador e motivo S34 preservados |
| Assessment ausente em caminho S34 | `INCOMPLETE`, sem recálculo |
| Generativo válido | `NEEDS_HUMAN_REVIEW`, score nulo, sem recálculo |
| Generativo negado | qualificador preservado, não promovido |
| Generativo vazio (`VALID_EMPTY` e `VALID`) | `INCOMPLETE`, score nulo, revisão indicada, hash A06 preservado, sem limitação de falha |
| Vazio × rejeitado × erro operacional | Vazio fica `INCOMPLETE` com `SUMMARY_NOT_AVAILABLE` quando A08 falta; falhas ficam `PROCESSING_ERROR` sem resultado |
| Parcial registrado | limitação preservada, eventos descartados não restaurados |
| A05 abstido / irrelevante | estados próprios, score nulo |
| A06 rejeitado / erro / bloqueado | `PROCESSING_ERROR` com código distinto |
| A08 não executado | `INCOMPLETE` no caminho S34; limitação explícita no generativo |
| Falha operacional A05 | estado técnico, score nulo |
| Referência ausente/ambígua/incompatível/redigida | estado explícito, `evidence_id` nulo |
| Assessment incompatível | `ContractError` (snapshot, método, hash, referência, A08 ausente) |
| Assessment S34 sobre extração generativa | `A09_EXPERIMENTAL_SCORE_FORBIDDEN` |
| Identidade/sequência/modalidade | `ContractError` com código estável |
| Repetição e ordem do catálogo | mapeamentos idênticos, reabertura selada |
| Revisão registrada | só com `ReviewRecordRef`; identidade lógica, encaminhamento e score inalterados; limitação `REVIEW_RECORD_NOT_SCIENTIFIC_VALIDATION` |
| Tentativa de autorizar alerta ou forjar score | rejeitada no construtor e na reabertura |
| Todos os `routing` | alcançáveis; descrições vêm do catálogo |
| Regressão S34 e isolamento | constantes S34 inalteradas; pacote sem imports de produtores |

Comandos (venv do repositório, Python 3.12.3):

```bash
ruff check && ruff format --check && mypy && mypy extensions/a09_consultative
```

```bash
python -m pytest tests/test_a09_consultative.py tests/test_prioritization.py tests/test_s47.py tests/test_s50_priority.py tests/test_s50_a.py tests/test_extraction.py tests/test_summarization.py -q
```

Resultados comprovados (16/11/2026):

| Verificação | Resultado |
| --- | --- |
| ruff check / ruff format --check | sem pendências (604 arquivos formatados) |
| mypy (`src`, 142 arquivos) e mypy do pacote (3 arquivos) | sem erros |
| `tests/test_a09_consultative.py` sobre o código final | 38 aprovados |
| Regressões direcionadas S34/S47/S50/extração/sumarização | 162 aprovados (execução de 199 com 37 testes A09 anteriores; código dessas suítes inalterado, não repetidas) |
| Assinaturas C1-v2 (`3e823d85…`, igual à constante selada), C1 operacional (`4ace3c45…`), F (`db2b775a…`), C1-v3 (`9eabc416…`) e apresentação S51 (`4155383f…`) | idênticas entre `4dca253` exportado e esta branch |
| Link checker `scripts/check_links.py` | 0 problemas |

**Suíte completa: NÃO APROVADA / PENDENTE.** Execução de 16/11/2026 a partir de
09:32 BRT, comando `python -m pytest -q -x -p no:cacheprovider 2>&1 | tail -15`:
parou na primeira falha após 611,98 s, com **1 falha, 2.551 aprovados, 4
ignorados (opt-in/artefatos privados ausentes) e 82 subtestes aprovados**. O
código de saída do pytest não foi preservado: o `0` observado é do `tail`. Por
causa do `-x`, as suítes posteriores a `test_s49.py` não executaram.

A falha é `tests/test_s49.py::test_live_executor_uses_real_spawn_loopback_transport_and_parser`:
`OSError: [Errno 98] Address already in use` ao abrir `ThreadingHTTPServer` em
`127.0.0.1:8080`. A porta estava ocupada pelo túnel IAP
(`gcloud compute ssh aries-llm-dev --tunnel-through-iap`, aberto às 09:41:42) de
uma sessão C1-v3 LIVE independente (`python3 -m s51_b_c1v3.driver
data/s51-c1v3-a08-v2 …`, iniciada às 09:32:17 por outra sessão do Claude Code). O
bind falhou antes de qualquer worker; nada foi enviado ao túnel. A sessão C1-v3,
seu túnel e os recursos GCP não foram tocados.

Execução integral posterior, supervisionada e somente com a campanha C1-v3
encerrada e a porta 8080 livre, sem `-x` e preservando o código de saída real:

```bash
set -o pipefail; python -m pytest -q -p no:cacheprovider 2>&1 | tee full-suite.log; echo "pytest_exit=$?"
```

Testes aprovados não são validação científica.

## 9. Limitações

- Política consultiva de engenharia; não é risco calibrado nem prioriza
  numericamente extrações generativas.
- Entradas devem chegar já reabertas pelos validadores canônicos. A09-P1 confere
  vínculos e selos, mas não revalida spans contra o texto preparado.
- `ReviewRecordRef` não é autenticado; `RECORDED` não é validação científica.
- Qualificadores generativos não são reverificados.
- Fonte, data, local, patógeno e dimensões One Health não alteram o
  encaminhamento.
- Padrão S35 (etapas a jusante sobre documentos irrelevantes) não admitido.
- Descrições em pt-BR integram o selo; mudar texto exige nova versão da política.
- Nenhuma ADR nova: o incremento é aditivo e reutiliza as decisões S34/S47/S50.
  ADR-009 continua com política aberta; OQ-009 permanece aberta.
- Regressão integral pendente (seção 8).
- Dívida técnica separada, fora deste incremento: o teste S49 acima usa a porta
  fixa `127.0.0.1:8080`, a mesma do túnel operacional, e falha sempre que uma
  sessão LIVE está ativa na máquina. O teste não foi alterado aqui; a correção
  exige tarefa própria, sem tocar assinaturas científicas ou a C1-v3.

## 10. Pendências para A09-P2

Atendidas pela [A09-P2](a09-p2-derived-assessments-v1.md); lista preservada como registro.

**Decisão proposta para A09-P2 (registrada em 16/11/2026, ainda não executada):**
gerar assessments S34 novos e independentes sobre os resultados C0 elegíveis
(extração `rule-extractor/limited-en-v1`) e autorizados, reutilizando o
`ConservativePrioritizer` existente sem alteração, como artefato próprio e
versionado da A09-P2, fora dos diretórios da condição C0. A avaliação consultiva P1
continua apenas consumindo assessments canônicos, sem recalculá-los. Resultados
generativos (C1-v2, C1-v3) continuam sem pontuação S34.

1. Adaptadores read-only que reabram C0 e C1-v2 pelos validadores canônicos
   (`s51_a.corpus.reopen`, `reopen_gcp_live_resumable`) e montem
   `ConsultativeInput`, sem alterar ledger, manifests ou pacotes assinados.
2. Implementar a decisão proposta acima para C0: hoje, sem esses assessments,
   documentos C0 relevantes ficam em `INCOMPLETE/S34_ASSESSMENT_NOT_PROVIDED`.
3. Mapear `stage.status` + `outcome()` S51 para `StageObservation`, preservando
   `reason` como `reason_code` estável.
4. Construir `EvidenceCatalog` com a mesma montagem de evidências e direitos por
   documento da projeção S51, sem copiar texto.
5. Persistir as avaliações em artefato privado próprio, com reabertura por
   `from_mapping`, sem escrever nos diretórios das condições.
6. Decidir se `ReviewRecordRef` será ligado ao feedback S50-B (P3).
7. C1-v3 só após artefatos selados (A09-P4); `VALID_PARTIAL` já está previsto.
