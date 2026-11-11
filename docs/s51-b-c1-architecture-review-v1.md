# S51-B C1 — revisão arquitetural retrospectiva v1

Estado: `C1_SOFTWARE_CONSOLIDATED_OFFLINE / C1_GENERATION_NOT_EXECUTED`.
Data: 11/11/2026. Base da revisão: `ef1070f`. Nenhuma VM, túnel, inferência ou
transmissão do E23.

## 1. Objetivo da revisão

Verificar se o que foi construído no S51-B/C1 desde `3868119` forma uma
arquitetura coesa, sem autoridades paralelas, mecanismos obsoletos ou testes que
aprovem contratos incompatíveis; corrigir somente defeitos e redundâncias
comprovados; e separar prontidão de software, operacional, experimental e
validação científica.

## 2. Estado inicial

- `main` local em `a9db863`; `origin/main` em `ef1070f` (portal E23/C0, sem C1).
- Não rastreados: o entrypoint operacional e seu teste; alteração documental em
  [retomada GCP LIVE](s51-b-c1-gcp-live-resumability-v1.md).
- O trabalho foi preservado por backup com hashes e movido para a branch de
  revisão por fast-forward até `ef1070f`; a `main` local não foi alterada.
- A versão preliminar do entrypoint ficava em
  `extensions/s51_b_c1/operational_driver.py`; o arquivo vigente é
  `extensions/s51_b_c1_operational/driver.py` (seção 9, F3).

## 3. Histórico dos commits

| Commit | Data | Problema | Solução | Situação atual |
| --- | --- | --- | --- | --- |
| `ffa8496` | 07/11 | Baseline C0 | Adaptador determinístico | Vigente, inalterado |
| `b5343d3` | 09/11 | Runner C1 governado | `run_c1`, autorização v1, ledger SQLite, gate de runtime local | Vigente (perfil local e TEST_ONLY) |
| `4687c18` | 09/11 | Contador arbitrário podia chegar à fábrica | `Preflight` concreto e `operational()` | Vigente |
| `3868119` | 09/11 | Máquina local sem capacidade | Autorização v2, decisão de execução GCP, suplemento de direitos, `gcp_runtime` | Vigente, exceto lote único GCP em `run_c1` (substituído, F1) |
| `603d720` | 10/11 | Leitura parcial de `done.json` no watchdog S42 | Watchdog tolerante e terminal diagnóstico | Vigente |
| `56baa22` | 10/11 | Lote de 23 documentos indivisível | Retomada TEST_ONLY por documento, checkpoints encadeados | Vigente como TEST_ONLY e biblioteca de checkpoint |
| `a9db863` | 10/11 | Retomada LIVE entre sessões GCP | `gcp_resumability`, sessões no ledger, recibos científico e terminal | Vigente; unidade de execução LIVE |
| esta revisão | 10–11/11 | Faltava o entrypoint que compõe S41/S42/S43/S49 | `s51_b_c1_operational.driver` e correções desta revisão | Vigente |

## 4. Decisões arquiteturais vigentes

1. Um documento por sessão GCP supervisionada, no próximo rank contíguo.
2. S41 é o único supervisor de ciclo de vida; S42/S43 controlam VM, túnel,
   watchdog e shutdown; S49 é o único transporte; o ledger S51 é a única
   autoridade de tentativas e orçamento; `gcp_resumability` é a única autoridade
   de checkpoint, recibos e retomada.
3. Zero retry, replay ou fallback; tentativa após `TRANSPORT_STARTED` é consumida.
4. Retomada apenas na fronteira documental e somente depois do recibo terminal.
5. Decisões humanas separadas por escopo: autorização local v1 (base de escopo e
   limites), autorização GCP v2 (destino, retenção, direitos), decisão de execução
   por sessão, autorização de shutdown S43 e aprovação de operações S42.
6. O produtor científico (`runner_implementation()`) não inclui o entrypoint
   operacional; o dossiê vincula o software completo por sessão.
7. `run_c1` permanece para o perfil local v1 e TEST_ONLY; não executa GCP LIVE.

## 5. Responsabilidades por componente

| Responsabilidade | Autoridade | Componente |
| --- | --- | --- |
| Ciclo de vida, guard, recibo de sessão | S41 | `s41_p.workflow.run` |
| VM, túnel, sondas, STOP | S42/S43 | `GcpSessionControl`, `GovernedRehearsalControl` |
| Janela absoluta, scheduling GCE | S43 | `ShutdownPlan`, `AdministrativeShutdownGuard` |
| Watchdog independente | S42 | `s42_p.watchdog` (processo separado) |
| Transporte, contagem exata pré-envio | S49 | `LiveExecutor`, `Preflight` |
| Condição C1, A05→A06→A08 | S51-B C1 | `runner._run_document` |
| Tentativas, reservas, sessões | Ledger C1 | `BatchAttemptLedger` |
| Checkpoint, recibos, retomada | S51-B C1 | `gcp_resumability` |
| Identidade do runtime remoto | S51-B C1 | `gcp_runtime.verify_gcp_runtime` |
| Composição operacional | Entrypoint | `s51_b_c1_operational.driver` (sem lógica própria de cloud, ledger ou transporte) |
| Avaliação científica | Protocolo A | não executada |

## 6. Contratos vigentes

`s51-protocol-a-c1-authorization-v1`, `-authorization-v2`,
`-gcp-execution-authorization-v2`, `-gcp-rights-supplement-v1`,
`-gcp-session-evidence-v1`, `-gcp-runtime-evidence-v1`,
`-gcp-resumable-manifest-v1`, `-document-checkpoint-v1`,
`-gcp-scientific-receipt-v1`, `-gcp-shutdown-readback-v1`,
`-gcp-terminal-receipt-v1`, `-gcp-supervision-evidence-v1` e o dossiê
`s51-c1-rank1-operational-dossier-v1`. Detalhes em
[runtime GCP](s51-b-c1-gcp-private-runtime-v1.md),
[retomada local](s51-b-c1-resumability-v1.md),
[retomada GCP LIVE](s51-b-c1-gcp-live-resumability-v1.md) e
[prontidão do runner](s51-b-c1-runner-readiness-v1.md).

## 7. Matriz de achados e redundâncias

| Item | Classe | Evidência | Impacto | Decisão |
| --- | --- | --- | --- | --- |
| F1 `run_c1` executava GCP LIVE com os 23 documentos numa só sessão, sem claim de sessão nem retomada | Defeito confirmado | A decisão GCP v2 tem `document_scope` de 23 documentos e não vincula rank; `run_c1` não chama `claim_live_session` | Alto | Corrigido: recusa antes de qualquer leitura |
| F2 Gate de ciclo de vida dentro do executor era registrado como S41 `COMPLETE` | Defeito confirmado | Revogação entre A05 e A06 produzia `RANK1_SESSION_COMPLETED` | Médio | Corrigido: S41 `ABORTED` com código sanitizado |
| F3 Driver dentro de `s51_b_c1` entrava no fingerprint do produtor | Defeito confirmado | `aa86c0df…` → `51b0721f…` só por adicionar o arquivo; correção operacional invalidaria o manifesto do lote | Médio | Corrigido: pacote `s51_b_c1_operational` |
| F4 Dossiê não vinculava o transporte S37 | Defeito confirmado | `implementation()` omitia `experimental/s37_gcp`; S47–S49 o vinculam | Médio | Corrigido: inclui `s39_p.storage.software()` |
| F5 Inspeção estrutural integral do E23 em todo gate | Redundância comprovada | 46 reaberturas por sessão; a cópia transmitida é a validada em memória | Baixo | Removida; hash continua vinculado ao plano |
| F6 Testes C1 dependiam da ordem de coleta no CI | Defeito confirmado | `PYTHONPATH=src` falhava isoladamente em dois arquivos | Médio | Corrigido: bootstrap explícito |
| F7 Fixture `authored_corpus` duplicada | Redundância comprovada | Idêntica em dois arquivos | Baixo | Consolidada |
| F8 Contratos C1 ausentes de AGENTS, roadmap, rastreabilidade e CHANGELOG | Divergência documental | Só o contrato do portal os referenciava | Médio | Corrigido com ponteiros curtos |
| F9 Job `quality` do CI perto do timeout | Risco de CI | 18:19 de 20 min em run recente | Médio | Timeout 30 min, autorizado |
| R1 Preflight exato duas vezes por chamada (runner e S49) | Redundância justificada | Fronteiras distintas: reserva no ledger e recusa do transporte | Baixo | Mantido |
| R2 Hash integral do GGUF pela sonda S42 e pela C1 | Redundância justificada | Contratos publicados diferentes (artefato vs. processo) | Custo de VM | Mantido; incluir no orçamento de tempo |
| R3 Tetos de chamadas/tokens no executor S49 e no ledger | Defesa em profundidade | O ledger reserva `prompt+1024` ≥ uso real, logo é sempre mais restrito | — | Mantido |
| R4 Quatro camadas de shutdown | Defesa em profundidade | Processo, GCE, watchdog, readback independente | — | Mantido |
| R5 Três claims de exclusividade | Defesa em profundidade | `execution-intent` (cloud), `used-*` (S41), sessão no ledger (ciência) | — | Mantido |
| R6 Checagem de janela no driver e no `start_gate` S43 | Defesa em profundidade | Antes da mutação e antes do START | — | Mantido |
| V1 Autorização GCP v2 exige a v1 local vigente | Decisão vigente | Cadeia de escopo e limites; a v1 real existe e expira em 06/01/2027 | — | Mantido; a validade da v1 limita a v2 |
| V2 Limite em bytes do S49 (`bytes+1280 ≤ 32768`) | Verificado | Maior A05 do E23 congelado: 9.575 | — | Sem ação |
| P1 Gate dentro do executor consome a tentativa sem envio | Decidido: manter (A) | Runner marca `TRANSPORT_STARTED` antes de `invoke()` | Médio | Ver [preparação do rank 1](s51-b-c1-rank1-operational-readiness-v1.md#2-p1--tentativa-consumida-sem-envio) |
| P2 Sem ferramenta de recuperação para `BLOCKED_*`, `SHUTDOWN_UNCONFIRMED` ou `FINALIZATION_UNCONFIRMED` | Decidido: runbook, sem código novo | Retomada exige revisão humana | Médio | Ver [runbook](s51-b-c1-rank1-operational-readiness-v1.md#4-runbook-de-incidentes) |
| P3 Duração de persistência não registrada separadamente | Melhoria opcional | Checkpoint registra o início do incremento | Baixo | Adiado |
| O1 `resumability.py` (TEST_ONLY) e perfil local v1 | Histórico funcional | Helpers reutilizados por `gcp_resumability`; perfil local vigente sem uso | — | Mantidos |

## 8. Defeitos confirmados

Além de F1–F4 e F6, a construção do driver nesta branch corrigiu cinco defeitos
antes da revisão: sobreposição de diretórios verificada tarde, linha de recibo
incompatível com `logical()` do S41, leitura parcial do terminal do watchdog,
finalização bloqueada após STOP tardio e ausência do gate de entrypoint
versionado.

## 9. Correções realizadas

- `extensions/s51_b_c1/runner.py`: `run_c1()` e `reopen_c1()` recusam GCP LIVE
  (`S51_C1_GCP_LIVE_REQUIRES_DOCUMENT_SESSION`); ramos e parâmetro mortos
  removidos (F1).
- `extensions/s51_b_c1_operational/driver.py`: novo pacote (F3); vínculo de
  software ampliado (F4); corpus inspecionado uma vez (F5); falha de gate
  reportada ao S41 (F2); entrypoint `python -m s51_b_c1_operational.driver`.
- `tests/test_s51_b_c1.py`: os dois testes GCP-LIVE de `run_c1` passam a provar a
  recusa antes de leitura, runtime, fábrica, pacote e ledger.
- `tests/test_s51_b_c1_gcp_resumability.py`: bootstrap de caminho (F6), fixture
  reutilizada (F7) e re-verificação de runtime antes da fábrica movida para o
  incremento documental.
- `tests/test_s51_b_c1_operational_driver.py`: matriz operacional completa.
- `.github/workflows/ci.yml`: timeout do job `quality` 20 → 30 min (F9).
- Documentação: esta revisão, atualizações em runtime GCP e retomada GCP LIVE,
  AGENTS, roadmap, rastreabilidade e CHANGELOG (F8).

O fingerprint do produtor passou de `aa86c0df…` para `04aaa145…` somente por F1;
nenhum lote existe com o produtor anterior.

## 10. Código removido e justificativas

Somente o ramo GCP-LIVE de `run_c1()`/`reopen_c1()`, o parâmetro
`gcp_session_path` de `run_c1()` e imports sem uso. O caminho é integralmente
coberto pelo incremento documental, que preserva gates por transporte, claim de
sessão e retomada. Pacotes desse tipo só poderiam vir de produtor anterior, já
rejeitado por `reopen_c1()`. Nenhum outro módulo foi removido.

## 11. Garantias preservadas

E23 (hash `67009260…`), ordem dos 23 documentos, C0, modelo, prompts, parsers,
tokenizador, direitos e contratos científicos: inalterados (`extensions/s49`,
`s51_a`, `s51_b` e `src` sem alteração desde `3868119`). A05→A06→A08 condicional
e `context.chunks` vazio, sem RAG. Fail-closed de autorização, runtime, watchdog
e shutdown; zero retry/fallback; claim exclusivo; retomada somente após recibo
terminal.

## 12. Testes e evidências

| Garantia | Contrato | Testes | Resultado | Lacuna |
| --- | --- | --- | --- | --- |
| Autorização | v1, v2, execução v2, S43, S42 | `test_s51_b_c1.py` (escopo GCP), `test_expired_session_authorization_is_rejected_before_claim`, `test_authorization_change_and_partially_consumed_budget_are_enforced`, `test_pre_mutation_gates_reject_without_cloud_or_intent` (7), `test_mid_session_gate_failure_is_not_reported_as_complete` | PASS | Decisão humana declarada, sem assinatura criptográfica |
| Escopo da sessão | Um documento por sessão | `test_gcp_live_batch_runner_is_refused_before_any_read_or_claim` (2), `test_next_rank_requires_a_new_session_authorization` | PASS | — |
| Runtime e túnel | Sessão, túnel, sonda guest | `test_runtime_or_lease_divergence_fails_closed`, `test_runtime_recheck_blocks_before_factory_and_agent_claim`, `test_runtime_rejected_before_session_claim`, `test_runtime_change_before_downstream_transport_blocks`, `test_session_evidence_*` (processo local real) | PASS | Sonda e GCE só com fronteira sintética |
| Orçamento | Ledger, tetos S49 | Concorrência do ledger em `test_s51_b_c1.py`, `test_complete_rank1_supervised_entrypoint` (executor único, tetos) | PASS | Contagem exata real depende do tokenizador opt-in |
| Checkpoint | Checkpoint e recibo científico | `test_checkpoint_without_scientific_receipt_is_rejected`, `test_tampered_checkpoint_is_rejected_without_reexecution`, `test_tampered_scientific_receipt_is_rejected_without_executor` | PASS | — |
| Retomada | Sessões e reconciliação | `test_two_consecutive_live_sessions_preserve_contiguous_order`, `test_all_23_synthetic_documents_close_and_reopen_without_execution`, reconciliações do ledger, `test_crash_after_scientific_receipt_is_reconciled_without_replay` | PASS | Sem ferramenta de recuperação (P2) |
| Incerteza | Tentativa consumida | `test_transport_uncertainty_consumes_attempt_and_blocks_resume`, `test_interrupted_attempt_stays_uncertain_and_blocks_next_rank`, `test_transport_failure_consumes_once_without_retry` | PASS | — |
| Shutdown | S42/S43, watchdog, readback | `test_s42_p.py`, `test_s43_p_*`, `test_next_session_is_blocked_until_independent_shutdown`, `test_unconfirmed_shutdown_blocks_finalization_and_next_document`, `test_watchdog_loss_fails_closed_and_withholds_terminal_receipt`, `test_late_supervisor_abort_still_binds_confirmed_shutdown`, `test_supervisor_admission_failure_after_scheduling_never_starts` | PASS | STOP/GCE reais só em ensaios históricos |
| Concorrência | Claims exclusivos | `test_concurrent_live_sessions_admit_only_one_session_claim`, `test_concurrent_invocation_cannot_claim_a_second_mutation` | PASS | — |
| Entrypoint | Módulo versionado | `test_versioned_entrypoint_gate`, `test_entrypoint_gate_precedes_every_gate`, `test_entrypoint_spawn_import_is_inert`, `test_readiness_cli_is_dry_and_reports_sanitized_codes` | PASS | — |

Os testes do driver substituem somente nuvem, tokenizador, HTTP, armação do
watchdog e sonda guest; S41, S42/S43, ledger, runner, `gcp_resumability` e
finalização executam o código real. Resultados da regressão: seção 12.1.

### 12.1 Regressões

Executadas em 11/11/2026 no modo do CI (`PYTHONPATH=src`,
`PYTEST_DISABLE_PLUGIN_AUTOLOAD=1`):

- arquivos C1 isolados: `test_s51_b_c1.py` 45, `test_s51_b_c1_gcp_resumability.py`
  17 e `test_s51_b_c1_operational_driver.py` 31 aprovados;
- suíte completa: 2.978 aprovados, 2 ignorados (`test_multi_query.py:356` e
  `test_s48.py:362`, ambos opt-in de modelo local) e 82 subtestes, em 12:43;
- Ruff, format (528 arquivos), mypy no escopo do CI (142 fontes) e nos pacotes C1
  (10 fontes), compileall, 1.691 links e `git diff --check`: aprovados.

## 13. Estado de prontidão offline

- **Software:** consolidado; contratos, entrypoint, ledger, checkpoints e testes
  coerentes. Aprovação offline não autoriza LIVE.
- **Operacional:** pendente (seção 14).
- **Experimental:** E23, C0, método, prompts e condição sem RAG preservados;
  observabilidade separa boot, readiness, túnel (registros S42/S43), inferência
  (observações por tentativa com duração e usage), shutdown (`done.json`,
  terminal, readback) e envelope (recibo S41). A persistência não tem duração
  própria (P3).
- **Validação científica:** inexistente. C0 não é gold; não há referência
  independente nem métricas supervisionadas.

Contagens distintas no lote: tokens estimados (preflight exato por etapa),
reservas (`prompt + 1024` no ledger), tokens contabilizados (`usage`), tentativas
admitidas (claims), iniciadas (`TRANSPORT_STARTED`), incertas (sem desfecho),
envios do executor (`calls` do recibo S41) e resultados persistidos (checkpoint).

## 14. Pendências para LIVE

Autorizações humanas: escopo GCP v2 aprovado, suplemento de direitos vigente,
decisão de execução da sessão do rank 1, autorização de shutdown S43, aprovação
de operações S42 e teto financeiro. Dependências operacionais: readback atual da
VM, Recovery Plan se houver scheduling consumido, runtime/GGUF/commit atestados,
`LlamaCppTokenCounter` exato, chave SSH e host key, firewall, lease do watchdog,
hash dos argumentos do túnel obtido de observação sem geração, janela que comporte
boot, duas sondas completas, três tentativas e a reserva de shutdown, e dossiê
`s51-c1-rank1-operational-dossier-v1` apontando para
`python -m s51_b_c1_operational.driver`, executado primeiro em dry-run.

## 15. Limitações científicas

Nenhuma resposta C1 existe. Conformidade técnica, resultados operacionais e
observações qualitativas não são métricas de qualidade. Precision, recall e F1
exigem referência independente e denominadores definidos.

## 16. Recomendações finais

Manter a arquitetura com as correções pontuais desta revisão. Não abrir nova
fase de construção antes da primeira sessão do rank 1. Decidir P1 e P2 com base
nessa sessão, se ocorrer um estado bloqueado.
