# S51-B C1 — pacote de sessões pré-autorizadas v1

Estado: `IMPLEMENTED / VERIFIED_OFFLINE / NOT_EXECUTED_LIVE`. Decisão:
[viabilidade do batching](s51-b-c1-batching-feasibility-v1.md), alternativa A2,
aprovada pelo responsável em 12/11/2026; [ADR-050](15-decisions.md#adr-050--pacote-de-sessões-pré-autorizadas-e-limpeza-do-scheduling-da-própria-sessão).
Nenhuma VM, inferência, Recovery A ou mutação GCP ocorreu nesta entrega.

## Objetivo

Executar vários documentos do mesmo lote C1 com **uma** decisão humana, sem mudar o
produtor científico: N sessões físicas concretas, uma VM por documento, executadas
em sequência pelo driver existente, com limpeza do scheduling de cada sessão logo
após o STOP confirmado. Reutilizar a VM entre documentos não é possível sem mudar o
produtor (o ledger só admite o documento seguinte depois do shutdown confirmado).

## Componentes

| Componente | Responsabilidade |
| --- | --- |
| [`s43_p/session_cleanup.py`](../extensions/s43_p/session_cleanup.py) | Limpa o scheduling **da própria sessão**, ainda válido, depois de `TERMINATED`; uma mutação, claim atômico, leituras independentes |
| [`s51_b_c1_operational/driver.py`](../extensions/s51_b_c1_operational/driver.py) | Dossiê v3 (slot), admissão por faixa, corte de admissão do slot, limpeza ao fim de `execute()`, executor do pacote `run_pack()` e prontidão `pack_readiness()` |
| [`s51_b_c1_operational/assembly.py`](../extensions/s51_b_c1_operational/assembly.py) | Monta, a partir de uma leitura limpa, N slots concretos e o manifesto do pacote; sem nuvem |

Fora do produtor (`runner_implementation()`): os três arquivos entram somente no
vínculo de software do dossiê. Produtor C1-v2 `3e823d85…`, ledger, manifesto,
checkpoints e recibos não mudam. S41, S42, `s43_p/safety.py` e
`s43_p/recovery_operational.py` não mudam.

## Contratos

### Slot: `s51-c1-document-operational-dossier-v3`

O plano troca `rank` e `candidate_id` por:

- `rank_range` `{first, last}`: o slot executa o **próximo rank pendente** dessa faixa.
- `pack` `{pack_id, slot, session_ids}`: posição do slot e todas as sessões do pacote.
- `continuation`: estado do lote quando o pacote foi emitido (documentos concluídos,
  último checkpoint e manifesto), não o estado imediatamente anterior ao slot.

O dossiê acrescenta `paths.cleanup` e `cleanup_authorization_sha256`, e o diretório
contém `scheduling-cleanup-authorization.json`. O rank é resolvido uma única vez por
slot, a partir do lote, e fica fixo durante a sessão.

Admissão do slot (antes de qualquer mutação e de novo antes do claim S41): lote
`RESUMABLE`, `next_rank` dentro da faixa, prefixo selado na emissão inalterado,
manifesto igual e **toda sessão posterior à emissão pertencente ao pacote**. Uma
sessão estranha na faixa recusa o slot (`C1_BATCH_ADMISSION_MISMATCH`).

Corte de admissão do slot: só começa se, até o STOP lógico, couberem o boot e o pior
caso contratual de um documento inteiro:
`boot 300 + observação 180 + runtime C1 180 + 3 × (sonda 30 + observação 15 +
tentativa 185) + persistência 60 = 1.410 s`. O dossiê v2 mantém o gate histórico
(boot + uma tentativa), porque o comando dele começa na abertura da janela.

### Pacote: `s51-c1-session-pack-v1`

`pack.json` com `kind: HUMAN_DECISION`, `pack_id`, `approved_by`, `reference`,
`provenance`, `received_at`, `expires_at`, `revoked`, `rank_range`,
`repeat_preclaim_abort` (0 ou 1) e `slots`: para cada slot, diretório, hash do
dossiê, `session_id` e início. O operador passa ao driver o diretório e o hash do
pacote. Revogar é emitir um pacote novo ou não executar; o hash impede edição.

### Limpeza: `s43-own-scheduling-cleanup-approval-v1`

Chaves exatas: `schema`, `shutdown_plan_sha256`, `approved_by`, `reference`,
`expires_at` (≤ `terminationTime` do plano), `revoked`,
`allow_clear_own_scheduling_after_terminated: true`, `maximum_mutations: 1`.

Sequência: autorização válida e anterior ao `terminationTime` → `done.json` e
terminal `COMPLETED` do watchdog com o lease da sessão → operações vazias,
`TERMINATED`, firewall esperado e scheduling exatamente igual à proteção do plano
(`rollback_command()`) → claim por `mkdir` → nova leitura, intent e consumo → um
comando, nunca repetido (erro = `UNCERTAIN`) → leitura posterior e
`verify_rolled_back()` → `CLEARED` ou `UNCONFIRMED`. Depois do `terminationTime`
o caminho é a Recovery A (`CLEANUP_WINDOW_EXPIRED_USE_RECOVERY_A`).

Registros em `<slot>-cleanup/`: `claim`, `pre-readback`, `confirmed-readback`,
`intent`, `consumption`, `post-readback`, `result` e `manifest`. O resultado entra
em `entrypoint-result.json` como `scheduling_cleanup` e nunca altera o status
científico. Dossiês v2 registram `NOT_AUTHORIZED` e mantêm o comportamento anterior.

## Execução do pacote

`python -m s51_b_c1_operational.driver <pack-dir> <pack-sha256> --pack
--tokenizer-runtime <dir> --model <gguf>` é dry-run (`PACK_READINESS_PASS`): reabre
o pacote e **todos** os slots, exige saídas novas e disjuntas e admite o lote no
slot 1, sem nuvem. Com `--execute-live`, somente via `python -m`:

1. Valida pacote e slots antes de qualquer mutação; cria `<pack>-result/`
   (exclusivo, impede duas execuções do mesmo pacote).
2. Para cada slot, em ordem: para se a faixa estiver concluída; espera o início do
   slot; reabre o pacote (expiração); executa o caminho atual `execute()`
   (S43 → S41 → S42 → incremento → `bind_shutdown`) e a limpeza.
3. Continua só se o slot terminar `DOCUMENT_SESSION_COMPLETED` com limpeza `CLEARED`.
   Se o pacote permitir (`repeat_preclaim_abort: 1`), um aborto **antes** do claim da
   sessão S51 (`calls = 0`, lote inalterado, `TERMINATED`, limpeza `CLEARED`) é
   repetido uma vez no slot seguinte, no mesmo rank.
4. Qualquer outro desfecho para o pacote. Grava `slot-NN.json` por slot e
   `pack-result.json` (`s51-c1-session-pack-result-v1`).

Um slot v3 nunca roda sozinho pela CLI (`C1_SLOT_REQUIRES_PACK`): as regras de
parada fazem parte do que foi aprovado. Um pacote parado ou interrompido não é
retomado nem executado de novo (as saídas dos slots já existem); o trabalho
concluído permanece selado e emite-se um pacote novo a partir do `next_rank`.

| `stop_reason` | Significado | Ação |
| --- | --- | --- |
| `PACK_RANGE_COMPLETED` | Faixa concluída | Nenhuma; slots restantes ficam sem uso |
| `PACK_SLOTS_EXHAUSTED` | Slots acabaram antes da faixa | Novo pacote a partir do `next_rank` |
| `SLOT_REJECTED` | Gate recusou o slot (normalmente antes de mutação) | Ler `code` no `slot-NN.json`; se houver scheduling residual, runbook |
| `SLOT_REQUIRES_REVIEW` | Desfecho diferente de concluído e limpo | Runbook do [rank 1](s51-b-c1-rank1-operational-readiness-v1.md#4-runbook-de-incidentes); limpeza não confirmada → Recovery A após a expiração |

## Governança

O pacote é um único ato humano que aprova N decisões concretas, cada uma
`HUMAN_DECISION` verdadeira, com `session_id`, plano S43, lease e desafio próprios.
O que muda em relação ao dossiê v2: cada decisão vale para "o próximo rank pendente
da faixa aprovada", e não para um estado do lote fixado pelo hash do checkpoint
anterior. A admissão continua exigindo o prefixo selado na emissão e sessões
posteriores somente do próprio pacote. O responsável continua presente durante
toda a execução.

## Runbook do primeiro pacote

Plano operacional detalhado, gates GO/NO-GO e critérios de aceite:
[piloto dos ranks 3–5](s51-b-c1-pack-pilot-ranks3-5-v1.md).

1. **Recovery A** do residual 00:45Z pelo runbook atual (a limpeza só vale para
   sessões novas) e leitura somente leitura limpa depois dela.
2. Ambiente privado (JSON com as chaves de `Environment`): caminhos de corpus,
   autorizações, decisões, `known_hosts`, chaves, lote e ledger da C1-v2, prefixo de
   saída, hashes de firewall, argumentos do runtime, chave SSH pública e argv do
   túnel, textos de evidência e memória mínima.
3. Montagem, com o nome e a proveniência do responsável:
   `python -m s51_b_c1_operational.assembly <ambiente.json> --readback <describe.json>
   --pack-id <id> --first-rank 3 --last-rank 5 --slots 4 --t0 <UTC>
   --spacing-minutes 12 --stop-minutes 45 --termination-minutes 50
   --finish-minutes 54 --incident-minutes 59 --budget-usd 1.00 --margin-usd 0.25
   --cost-bound-usd 0.25 --repeat-preclaim-abort 1 --approved-by "<nome>"
   --provenance "<texto>" --label REAL --tokenizer-runtime <dir> --model <gguf>`.
   A saída inclui a prontidão do pacote.
4. Revisar janelas e hashes; conferir a revisão do `gcloud` congelada.
5. Executar com `--execute-live` antes do início do slot 1, com o responsável presente.
6. Critério de aceite do primeiro pacote: três slots encadeados sem intervenção,
   cada um `DOCUMENT_SESSION_COMPLETED` com limpeza `CLEARED`, lote `RESUMABLE`
   no rank 6. Depois, pacotes de 6–7 documentos com 1–2 slots reserva.

Janela de cada slot (minutos desde o início): STOP lógico 45, `terminationTime` 50
(antes do timer do guest de 55 min), confirmação 54, incidente 59. Com espaçamento
de 12 min, um slot pode começar até ≈21,5 min atrasado e ainda caber o pior caso de
um documento; além disso, o slot é recusado antes de qualquer mutação.

## Verificação

- [`test_s43_p_session_cleanup.py`](../tests/test_s43_p_session_cleanup.py), 24
  casos: limpeza única após STOP confirmado e retorno ao hash pré-sessão; recusa
  com `RUNNING`, `STOPPING`, `STAGING` ou estado desconhecido, sem `done.json` ou
  terminal do watchdog, com lease, autorização, plano ou validade divergentes, após
  o `terminationTime`, com mudança concorrente ou operação pendente; segunda
  invocação recusada pelo claim; resposta incerta decidida por leitura; limpeza sem
  efeito `UNCONFIRMED` com o próximo plano S43 ainda bloqueado; falha da leitura
  posterior registrada.
- [`test_s51_b_c1_pack.py`](../tests/test_s51_b_c1_pack.py), 23 casos, pelo S41,
  S42/S43, ledger, runner e `gcp_resumability` reais: três documentos encadeados com
  uma decisão, uma limpeza por slot e nenhuma Recovery A, evidência do rank 1
  intacta e produtor inalterado; limpeza não confirmada para o pacote e mantém o
  bloqueio; aborto antes do claim repetido só se aprovado; interrupção entre slots
  preserva o slot concluído e exige pacote novo; pacote concluído ou interrompido não
  roda de novo; autorização de execução, de limpeza ou S43 inválida em qualquer slot
  bloqueia o pacote inteiro antes de mutação; sessão estranha na faixa recusada;
  pacote adulterado, revogado ou de outra faixa recusado; slot atrasado recusado
  antes de mutação; admissão divergente sem checkpoints é erro de contrato; slot
  avulso recusado pela CLI; montador recusa janela curta, timer do guest, lote fora
  do rank, slots insuficientes e scheduling residual, sem gravar nada; prontidão por
  CLI sem mutação; código do pacote fora do produtor.
- Regressão do driver existente (57 casos) sem mudança de comportamento para v2.
- Regressões S41–S51 no modo do CI (`PYTHONPATH=src`, 24 arquivos, incluindo os
  novos), depois da revisão final: 793 aprovados, zero falhas. Ruff, format (544
  arquivos), mypy no escopo do CI (142 fontes) e nos pacotes alterados, compileall,
  1.764 links e `git diff --check`: aprovados.
- Revisão final: três correções sem mudança de contrato. A admissão verifica o
  estado corrente antes do vínculo (erro de contrato em vez de `IndexError`). O dossiê
  v3 exige as duas chaves de limpeza. Um slot v3 nunca roda sozinho pela CLI.

## Limitações

A limpeza de um `terminationTime` ainda futuro e o encadeamento de sessões reais
não foram observados ao vivo; se o GCE recusar a limpeza, o resultado é
`UNCONFIRMED` e o pacote para sem perda. O pacote não reduz o boot e o STOP por
documento (≈5 min de VM cada). Nenhuma métrica científica decorre deste mecanismo.
