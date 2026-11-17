# A09-P2 — avaliações consultivas derivadas de C0 e C1-v2 v1

**Estado: IMPLEMENTED / VERIFIED OFFLINE; execução real supervisionada sobre o E23
concluída em 16/11/2026, somente leitura.** Branch `feat/a09-consultative-e23`, sobre
o commit P1 `090821605751f69f4d24f02fea42724feddc3df9`. Avaliações consultivas
derivadas, não métricas de qualidade, risco epidemiológico ou alertas. Avaliação
científica: `NOT_PERFORMED`. Requisito FR-007; P8-01 parcial; OQ-009 aberta.

## 1. Objetivo e escopo

Transformar os resultados selados de C0 e C1-v2 em avaliações
`a09-consultative-assessment-v1` independentes, uma por documento e condição, com
assessments S34 novos apenas para C0 elegível, persistência privada, reabertura
própria e índice para a futura fila (A09-P3).

Fora do escopo: C1-v3 (não consultada nem executada), portal/endpoints, ordenação
entre condições, alteração de E23/C0/C1-v2, inferência, GCP e reexecução de agentes.

## 2. Arquitetura

Pacote `extensions/a09_consultative/`, aditivo ao P1:

| Módulo | Responsabilidade |
| --- | --- |
| `contracts.py`, `policy.py` | P1 inalterado: contrato e política consultiva |
| `sources.py` | Reabertura canônica, pareamento, mapeamento de desfechos, catálogo de evidências, S34 derivada para C0 |
| `derived.py` | Avaliação P1, artefatos, persistência, reabertura, `verify` e `availability` |
| `__main__.py` | CLI offline `derive`, `verify`, `reopen` |

Fluxo: `reopen_sources` → `entries` (uma `Entry` por documento e condição) →
`evaluate` (P1) → `derive` (em memória) → `persist` → `reopen_derived`.

## 3. Fontes de verdade e reabertura

Reutilizadas sem modificação:

| Interface | O que garante |
| --- | --- |
| `C0Presentation._reopen` | `reopen_deterministic` (pacote, recibo, produtor, linhas revalidadas contra os PreparedDocuments), `s51_a.corpus.reopen`, hash e esquema do corpus, estado científico, autorização ativa, ordem E23, `display_state` por documento |
| `C1V2Presentation._reopen` | Ledger aberto só em `mode=ro`, cópia por API de backup e `reopen_gcp_live_resumable` sobre a cópia; hash do ledger igual antes e depois; manifesto fixado, lote `COMPLETE`, sessões `TERMINATED`, zero retry/fallback, autorização ativa |
| `comparison.PAIRING_KEYS` | `candidate_id`, `prepared_id`, `prepared_sha256`, `content_sha256` (mais posição e identidade documental) |
| `c1v2.outcome`, `c1v2.reason_code` | Desfecho por etapa e motivo estável, já iguais ao vocabulário P1 |
| `_Evidence` + `C0Presentation._stage` | Evidências literais conferidas contra o texto exibível, na ordem do detalhe do portal |
| `validate_processing_authorization` | Regra canônica de direitos de processamento, aplicada no instante da derivação |

Não há segunda leitura do ledger nem validador próprio. `pair` rejeita conjuntos de
tamanhos diferentes, ordem trocada, hashes divergentes, corpus diferente e
candidato duplicado.

## 4. Assessments S34 derivados para C0

Decisão aprovada na tarefa A09-P2: assessments S34 novos e independentes para C0
elegível, com `ConservativePrioritizer.assess` inalterado. A P1 continua apenas
consumidora; a P2 orquestra.

Pré-condições (`s34_eligibility` e `derive_s34`): A05 `VALID` e relevante; A06 e A08
válidos; extração `rule-extractor/limited-en-v1`; A05, A06, A08 e PreparedDocument
com o mesmo `PreparedReference`; direitos verificados.

Direitos: `reopen_sources` confere a autorização C0 pelo hash do plano validado e
aplica `validate_processing_authorization(corpus, autorização, agora)`. A regra
exige autorização ativa e não revogada e, para cada documento, armazenamento e
exibição internos, validade e não revogação. Se falhar, a derivação inteira para com
`A09P2_DERIVATION_NOT_AUTHORIZED` antes de escrever. O `authorized` passado à S34 vem
só dessa verificação concluída; com `authorized=False` o priorizador não é chamado.

Inelegível (`s34_derivation`): `NOT_FORWARDED` (A05 irrelevante ou abstido),
`UPSTREAM_INCOMPLETE` (falha ou etapa não executada). Extração de outro método em C0
é rejeitada (`A09P2_C0_METHOD_INCOMPATIBLE`). Nenhum score 0 é fabricado.

C1-v2: `NOT_APPLICABLE_GENERATIVE`; nenhum assessment S34, `score=null` sempre.

## 5. Mapeamento de desfechos

| Origem S51 | `StageObservation` | Encaminhamento P1 típico |
| --- | --- | --- |
| `SUCCEEDED` com A05 `classified` | `VALID` | segue para A06 ou `NOT_RELEVANT` |
| `ABSTAINED` / A05 `abstained` | `ABSTAINED` | `ABSTAINED` |
| A06 `SUCCEEDED` vazio | `VALID_EMPTY` | `INCOMPLETE/GENERATIVE_EXTRACTION_EMPTY` (C1-v2) |
| `INVALID_RESPONSE` | `REJECTED` | `PROCESSING_ERROR/CONTRACT_REJECTED` |
| `OPERATIONAL_ERROR` | `OPERATIONAL_ERROR` | `PROCESSING_ERROR/OPERATIONAL_ERROR` |
| `PREFLIGHT_FAILED` | `BLOCKED_BEFORE_SEND` | `PROCESSING_ERROR/BLOCKED_BEFORE_SEND` |
| `SKIPPED` + `A05_DID_NOT_FORWARD_RELEVANT` | `SKIPPED_NOT_FORWARDED` | conforme A05 |
| `SKIPPED` + `UPSTREAM_*` | `SKIPPED_UPSTREAM_FAILURE` | conforme a falha a montante |

O desfecho usa `outcome(..., displayable=True)`: descreve o resultado selado, não a
exibição. A redação é aplicada ao catálogo e ao índice. Resultados rejeitados não
são reconstruídos.

## 6. Persistência

Diretório privado novo sob `data/` (regra `s39_p.storage`: criação exclusiva,
`0700`/`0600`, envelope selado, limite de 1 MiB, sem sobrescrita, recusa de caminho
fora de `data/`, de symlink e de destino dentro das fontes).

| Arquivo | Conteúdo |
| --- | --- |
| `s34-assessments.json` | `a09-p2-s34-derived-v1`: identidade, hashes upstream, `PriorityAssessment.to_mapping()`, `assessment_sha256`, `record_id` |
| `a09-C0.json`, `a09-C1-v2.json` | `a09-p2-consultative-records-v1`: identidade, `query_identity` S51, `display_state`, `s34_derivation`, vínculo S34 e a avaliação P1 |
| `index.json` | `a09-p2-consultative-index-v1`: uma linha por registro e grupos por condição e encaminhamento |
| `manifest.json` | Fontes (corpus, C0, C1-v2), políticas, software, fingerprints lógicos, contagens |
| `receipt.json` | Hashes dos arquivos, `manifest_sha256` e metadados operacionais (`derived_at`, `rights_checked_at`) |

O índice segue a ordem `CONDITION_THEN_E23_RANK_NOT_PRIORITY`. Não há ordem numérica
para registros sem score nem comparação entre condições. Instantes ficam só no
recibo: duas derivações com as mesmas fontes e o mesmo estado de direitos produzem o
mesmo `manifest_sha256`.

## 7. Identidade e integridade

`reopen_derived` confere:

- recibo, conjunto exato de arquivos e hashes;
- manifesto, políticas, versão da derivação e software corrente;
- S34 por `PriorityAssessment.from_mapping`, hashes e identidade;
- cada avaliação por `ConsultativeAssessment.from_mapping`;
- cardinalidade, posições 1..n e unicidade por condição;
- pareamento entre condições e vínculos S34;
- origem e modalidade, score nulo em C1-v2;
- redação, índice e contagens recalculados.

`verify` reabre e rederiva das fontes canônicas, comparando a forma canônica (JSON).
`availability` recalcula a exibição no instante da consulta e recusa responder se as
autorizações estiverem inativas. A P3 deve exibir pelo estado corrente, nunca pelo
persistido. Hash comprova integridade dentro do contrato, não correção científica.

## 8. Direitos e redação

- `display_state` S51 é calculado no instante da derivação. Documento não exibível
  recebe catálogo redigido: `support=REDACTED` e nenhum `evidence_id`.
- `evidence_id` é a identidade de apresentação do portal (igual à do detalhe S51),
  não identificador científico. O vínculo com o A06 é feito pelo hash do resultado.
- Os artefatos guardam apenas identidades, hashes, categorias, qualificadores e
  códigos; nenhum texto documental, título ou atribuição.
- Permissão histórica não é estendida: a verificação vale no instante da derivação e
  a exibição futura exige `availability`.

## 9. Testes

`tests/test_a09_p2.py`, 15 testes:

| Grupo | Verificações |
| --- | --- |
| C0 sintético | Scores 0/1/2 idênticos ao S34 direto; irrelevante, abstenção e falhas A05/A06/A08 sem S34; método incompatível, identidade divergente e falta de autorização rejeitados |
| C1-v2 sintético | Extração válida com negação/incerteza: revisão, score nulo, qualificador preservado; `VALID_EMPTY`, rejeição, bloqueio, etapa pulada e erro operacional com semântica S51 |
| Evidência | Por identidade; redação sem `evidence_id`; nenhum texto |
| Pareamento | Ordem trocada, conjunto incompleto, hash divergente, corpus diferente, duplicação |
| Pacotes autorais | Ciclo completo read-only (fontes e ledger byte a byte), 46 avaliações, S34 = C0 elegíveis, desfechos iguais ao S51, `evidence_id` iguais ao portal, sem texto, `reopen`, `verify`, CLI e recusa de sobrescrita |
| Determinismo e caminhos | Derivações repetidas idênticas, ordem irrelevante, mesmo `manifest_sha256`; destino existente, dentro das fontes, fora de `data/` e symlink recusados |
| Adulteração | `alert_authorized` forjado, score forjado, duplicação, troca de documento, hash S34 alterado, índice, manifesto, byte alterado e arquivo extra |
| Direitos | Autorização expirada e regra de direitos negada impedem derivação; redação preservada; `availability` usa o direito corrente; `verify` detecta mudança; manifesto C1-v2 incorreto recusado |
| Isolamento | P2 não importa executores, drivers, C1-v3, rede ou subprocessos |

O teste de isolamento da P1 passou a cobrir somente o núcleo P1 (`__init__.py`,
`contracts.py`, `policy.py`); os módulos P2 têm teste próprio.

Comandos e resultados de 16/11/2026 (venv do repositório, Python 3.12.3):

```bash
ruff check && ruff format --check && mypy && MYPYPATH=src:extensions:experimental:. mypy extensions/a09_consultative
```

```bash
set -o pipefail; python -m pytest tests/test_a09_consultative.py tests/test_a09_p2.py tests/test_s51_portal.py tests/test_s51_portal_c1v2.py tests/test_s51_b.py tests/test_prioritization.py tests/test_s47.py tests/test_s50_priority.py tests/test_s50_a.py -q -p no:cacheprovider; echo "pytest_exit=$?"
```

Resultado: ruff, formatação e mypy sem pendências; **211 aprovados, `pytest_exit=0`**,
169,10 s. Assinaturas C1-v2 (`3e823d85…`), C1 (`4ace3c45…`), F (`db2b775a…`), C1-v3
(`9eabc416…`) e apresentação S51 (`4155383f…`) idênticas à base `4dca253`.

**Suíte completa: continua PENDENTE**, como na A09-P1. A campanha C1-v3 LIVE
mantinha o túnel em `127.0.0.1:8080`, usado pelo teste S49 de porta fixa. A regressão
integral fica para execução supervisionada sem `-x` e com `pipefail`.

## 10. Resultados observados no E23

Execução real, offline e somente leitura, a partir da raiz cujo `data/` contém os
pacotes, com o código desta branch no `PYTHONPATH` e `python -P`:

```bash
python -P -m a09_consultative derive --corpus data/s51-a-v2-enriched-e23-freeze-20261107-v1 --corpus-sha256 67009260c71c8417f5ab971d4efdcc8dc6e5c8dd33df623db46cf57b9f0f7c89 --c0 data/s51-protocol-a-deterministic-baseline-20261107-v1 --c1v2-batch data/s51-c1v2-rank1-20261111T2030Z-v1-batch --c1v2-ledger data/s51-c1v2-rank1-20261111T2030Z-v1-ledger.sqlite --c1v2-manifest-sha256 5a56e871b3bab7bd7d901a9797ab744fcb35d30978c55fd458765427186048de --output data/a09-p2-derived-e23-20261116-v1
```

O SHA do manifesto C1-v2 (`5a56e871…`) coincide com o registrado de forma independente
nas decisões F. `derive`, `reopen` e `verify` retornaram 0 (derivação em 2,18 s). Os 203
arquivos de E23, C0, lote C1-v2 e ledger ficaram byte a byte idênticos, inclusive o
mtime do ledger. Nenhum trecho do texto dos 23 documentos aparece na saída.

| Identidade | Valor |
| --- | --- |
| Saída (privada, fora do Git) | `data/a09-p2-derived-e23-20261116-v1` |
| `manifest_sha256` | `1bdbe09258d5e686be0da25bd68a61bfb7b7036a8756207ca55770f3283e3341` |
| `a09-C0.json` | `0db452e970aa9120468e84f938671f3049d4925f7c1ae7dd3487dfdc3af89956` |
| `a09-C1-v2.json` | `910d9e6e4f7686f7078fc75e71ed86a13e8ca1f7cb9aecdc3923b50e712aec29` |
| `s34-assessments.json` | `83481fa1aa1d43cf3a25c4ec84253ad1c008914162c8132bf127416d91489f49` |
| `index.json` | `20f41e0a5655a3e029dfff3ddf74b9093e942cc547e9c205fefc01f1edb2d73e` |
| C0 `results_sha256` / produtor | `fa8d49d0…` / `eafc75be…` |
| C1-v2 produtor | `3e823d85…` |

| Condição | Encaminhamento | Motivo (etapa) | Documentos |
| --- | --- | --- | --- |
| C0 | `S34_COMPATIBLE`, score 1 | `S34_REVIEW_PRIORITY_PRESERVED` | 11 |
| C0 | `NOT_RELEVANT` | `CLASSIFIED_IRRELEVANT` (A05) | 7 |
| C0 | `ABSTAINED` | `CLASSIFICATION_ABSTAINED` (A05) | 5 |
| C1-v2 | `NOT_RELEVANT` | `CLASSIFIED_IRRELEVANT` (A05) | 9 |
| C1-v2 | `PROCESSING_ERROR` | `CONTRACT_REJECTED` (A06) | 6 |
| C1-v2 | `INCOMPLETE` | `GENERATIVE_EXTRACTION_EMPTY` (A06) | 6 |
| C1-v2 | `PROCESSING_ERROR` | `OPERATIONAL_ERROR` (A05) | 1 |
| C1-v2 | `NEEDS_HUMAN_REVIEW` | `EXTRACTION_POLICY_NOT_VALIDATED` (A06) | 1 |

- 46 avaliações e 11 assessments S34 (scores: 11 × 1; nenhum 0 ou 2). C0 não tem
  eventos candidatos, por isso não há score 2. Toda relevância C0 decorre de menção
  de resistência, por isso não há score 0.
- Revisão indicada: C0 16 `REQUIRED` e 7 `NOT_INDICATED`; C1-v2 7 `REQUIRED`, 9
  `NOT_INDICATED` e 7 `NOT_DETERMINED`. `review.performed=NOT_OBSERVED` em todas.
- Evidências: C0 33 referências `AVAILABLE` (menções de resistência das 11
  avaliações S34); C1-v2 1 referência `AVAILABLE` (posição 6). Nenhuma indisponível,
  ambígua ou incompatível; os 23 documentos estavam exibíveis.
- C1-v2: `SUMMARY_NOT_AVAILABLE` em 5 avaliações (A08 rejeitado após A06 válido).
- Coerência com os registros selados: C0 com 11 relevantes, 7 irrelevantes e 5
  abstenções, como no `AGENTS.md`. C1-v2 com A06 de 7 válidos (1 não vazio, nas
  posições 1, 3, 6, 8, 11, 12 e 15) e 6 rejeitados (posições 4, 10, 20–23), A08 com 2
  válidos e 5 rejeitados, e a posição 2 com A05 `OPERATIONAL_ERROR`, como na
  [comparação C0 × C1-v2](s51-b-c0-c1v2-comparison-v1.md) e no registro do rank 2.

Encaminhamentos diferentes do mesmo documento nas duas condições não indicam qual
está correto. Não há referência gold.

## 11. Exemplos (posições do E23; só códigos)

- **Posição 6.** C0 `S34_COMPATIBLE`, score 1, revisão `REQUIRED`, referências
  `AVAILABLE`. C1-v2 `NEEDS_HUMAN_REVIEW`, score nulo, `EXTRACTION_POLICY_NOT_VALIDATED`
  e limitação `GENERATIVE_SCORE_NOT_VALIDATED`.
- **Posição 12.** C0 `S34_COMPATIBLE`, score 1. C1-v2
  `INCOMPLETE/GENERATIVE_EXTRACTION_EMPTY`, revisão `REQUIRED`: A06 válido e vazio não
  comprova ausência de AMR.
- **Posição 23.** C0 `S34_COMPATIBLE`, score 1. C1-v2
  `PROCESSING_ERROR/CONTRACT_REJECTED` (A06), revisão `NOT_DETERMINED`.
- **Posição 2.** C0 `S34_COMPATIBLE`, score 1. C1-v2 `PROCESSING_ERROR/OPERATIONAL_ERROR`
  (A05), sem resultado de modelo.
- **Posição 1.** C0 `ABSTAINED`, revisão `REQUIRED`. C1-v2
  `INCOMPLETE/GENERATIVE_EXTRACTION_EMPTY`.

## 11a. Compatibilidade histórica estrita de leitura (17/11/2026)

**Regressão.** O manifesto A09-P2 grava a identidade de software da derivação
(`implementation()`), e `reopen_derived` exigia igualdade exata com o código corrente.
O PR #12 (`71dc202`) alterou `demo/s51/presentation.py`, que integra essa identidade
(hash `aac0da42…` → `ba6f5582…`). Com isso, o registro real `1bdbe092…` passou a ser
recusado no `main` (`A09P2_MANIFEST_INVALID`) e a fila A09-P3 deixou de abrir. Os outros
14 arquivos assinados estão idênticos. A mudança é inerte para a A09: a AST difere só na
atribuição de `SERVED_CONDITIONS` (passou a incluir `C1-v3`), constante que nenhum
módulo lê; o resto é comentário.

**Correção.** `a09_consultative_compat` (fora do pacote assinado, para poder conter o
hash de `derived.py`) define `HISTORICAL_SOFTWARE`: para cada manifesto, só trocas
exatas (hash gravado → hash corrente) aprovadas. `reopen_derived` aceita o software
corrente se for idêntico ao gravado ou se cada diferença for uma troca aprovada para
**aquele** manifesto. A única entrada é `1bdbe092…`, com duas trocas: o arquivo do
PR #12 e o próprio `derived.py` (cuja única mudança é consultar a tabela). Não há
curinga, nem aceitação de produtor desconhecido, nem efeito sobre novas derivações,
que continuam exigindo igualdade exata. Recibo, manifesto, conjunto exato de arquivos,
registros, S34, índice, contagens, pareamento, `alert_authorized=false` e direitos
correntes por consulta (`availability`) continuam verificados. Os bytes do registro não
mudam.

**Limites.** `verify` (rederivação em memória) continua exigindo o software exato e não
é usado pela fila; para o registro histórico, a equivalência por rederivação é feita com
o produtor `fb4c603`. Qualquer mudança futura num arquivo assinado volta a bloquear a
reabertura até nova entrada aprovada e testada (o teste de fixação falha). A tabela fica
em código versionado fora da assinatura: alterá-la exige revisão no Git.
Testes: [`tests/test_a09_p2_compat.py`](../tests/test_a09_p2_compat.py).

## 12. Limitações

- Prioridade S34 é ordinal, lexical e experimental; não é risco nem probabilidade.
  Score 1 em todos os C0 elegíveis reflete a gramática limitada, não homogeneidade
  dos documentos.
- C1-v2 sem score: não existe política numérica validada para extrações generativas.
- Validade estrutural não é correção científica; não há gold, acurácia, precisão,
  revocação ou F1. Q/F e C1-v3 não entram.
- A verificação de direitos é coletiva: um único documento sem direito interrompe a
  derivação inteira (falha segura, sem derivação parcial).
- `display_state` persistido é o do instante da derivação; a exibição deve usar
  `availability`.
- `reopen_derived` exige o software corrente igual ao registrado (`implementation()`
  inclui todos os módulos do pacote). Novos módulos no pacote exigem nova derivação.
- O ledger é lido por cópia; mudança concorrente no original falha fechada
  (`S51_C1V2_LEDGER_CHANGED`) sem afetar a origem.

## 13. Pendências para a A09-P3

Itens 1–3 atendidos pela [A09-P3](a09-p3-consultative-queue-v1.md); 4–6 continuam pendentes.

1. Fila e visualização no portal reutilizando S50/S51, consumindo `index.json` e os
   registros por `reopen_derived` e `availability`, nunca recalculando.
2. Manter a P3 fora de `extensions/a09_consultative/` (por exemplo, junto da projeção
   S51 em `demo/`), ou versionar a derivação, para não invalidar a identidade de
   software desta saída.
3. Ordenação dentro de `S34_COMPATIBLE` pela regra S34 existente, sem ordenar
   encaminhamentos sem score nem comparar condições.
4. Ligação autenticada de revisão humana com o S50-B (`ReviewRecordRef`).
5. Regressão integral pendente desde a A09-P1 (porta 8080) e dívida técnica do teste
   S49 de porta fixa.
6. C1-v3 somente na A09-P4, após artefatos selados.
