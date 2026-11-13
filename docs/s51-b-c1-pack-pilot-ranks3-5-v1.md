# S51-B C1-v2 — piloto do pacote de sessões, ranks 3–5 v1

Estado: `PILOT_EXECUTED / R16_R23_COMPLETED / BATCH_COMPLETE / C1V2_CLOSED`.
Plano operacional do primeiro [pacote de sessões](s51-b-c1-session-pack-v1.md) e
registro da execução, na seção [Resultado do piloto](#resultado-do-piloto-12112026).
Os artefatos citados são privados; aqui constam identidades e estados.

## Estado de partida (leitura de 12/11/2026)

| Item | Valor |
| --- | --- |
| Produtor C1-v2 | `3e823d85036a…` (16 arquivos), igual ao manifesto do lote |
| Lote | `RESUMABLE`, `next_rank = 3`; checkpoints `67f12750…` (rank 1) e `3b829749…` (rank 2); 4 tentativas; 5.311 tokens reais; arquivos idênticos antes e depois da reabertura |
| Ranks 3–5 | `s51v2e-off-006`, `s51v2-off-007`, `s51v2e-sci-017` |
| Scheduling | residual 00:45Z/STOP da sessão das 00:10Z → **Recovery A obrigatória** |
| `gcloud` | snap `google-cloud-sdk` revisão 724, retida (`held`); hold registrado até 13/11/2026 15:02Z |
| Código do pacote | verificado offline, **ainda não commitado** |

## Artefatos necessários

1. **Recovery A** do residual 00:45Z, pelo runbook existente (revisão, plano,
   leitura, manifesto, autorização e execução de `s43_p.recovery_operational`).
2. **Leitura limpa** (describe completo) depois dela: `TERMINATED`, sem
   `terminationTime`/ação, zero operações e firewall `bb298e70…`.
3. **Ambiente privado** (JSON sob `data/`, chaves de `Environment`):

| Campo | Fonte (a mesma do rank 2) |
| --- | --- |
| `corpus` | congelamento E23 `s51-a-v2-enriched-e23-freeze-20261107-v1` |
| `authorization`, `local_authorization`, `rights` | diretório de grants da C1-v2 |
| `decisions` | o mesmo diretório de grants (o S41 grava ali os claims `used-*`) |
| `known_hosts`, `api_key` | entradas privadas do rank 1 (host key `b930dee3…`) |
| `ssh_key` | chave do operador usada pelo `gcloud` |
| `batch`, `ledger` | lote e ledger da C1-v2 |
| `output_prefix` | prefixo novo, por exemplo `data/s51-c1v2-pack` |
| `firewall_sha256` / `runtime_arguments_sha256` / `ssh_public_key_sha256` | `bb298e70…` / `2ea5c477…` / `4184e1a2…` |
| `tunnel_arguments_sha256` | derivado do argv esperado da revisão 724 (`adb92402…` no rank 2); recalcular |
| `cost_evidence`, `permissions_evidence`, `guest_history_evidence` | textos do rank 2, com a data da leitura nova |
| `minimum_available_bytes` | 2.147.483.648 |

4. **Pacote** montado por `python -m s51_b_c1_operational.assembly` com
   `--label REAL` e o nome e a proveniência do responsável: 4 dossiês de slot,
   4 decisões de execução e `pack.json`.

Parâmetros: `--first-rank 3 --last-rank 5 --slots 4 --spacing-minutes 12
--stop-minutes 45 --termination-minutes 50 --finish-minutes 54
--incident-minutes 59 --budget-usd 1.00 --margin-usd 0.25 --cost-bound-usd 0.25
--repeat-preclaim-abort 1`. `--t0` pelo menos 15 min depois da montagem; o pacote
expira em `t0 + 90 min`. Janela de cada slot: início `t0 + 12·(k − 1)`, STOP lógico
+45, `terminationTime` +50, confirmação +54, incidente +59 min.

## Gates GO (todos obrigatórios)

| Gate | Critério objetivo |
| --- | --- |
| G1 Versão | Commit do incremento publicado, CI verde, árvore limpa nesse commit; montagem e execução a partir dele |
| G2 Baseline | Recovery A `RECOVERED`; leitura limpa com no máximo 30 min antes da montagem; zero operações; firewall esperado |
| G3 Túnel | Revisão 724 do `gcloud` ainda retida no momento da execução; hash do túnel recalculado e gravado no ambiente |
| G4 Cadeia | Autorizações v1/v2 e direitos válidos (até 06/01/2027); lote `RESUMABLE` no rank 3; produtor igual ao manifesto |
| G5 Montagem | Saída do montador com `PACK_READINESS_PASS`, `next_rank = 3`, `completed_documents = 2`, `slots = 4` |
| G6 Dry-run | `python -m s51_b_c1_operational.driver <pacote> <sha> --pack ...` em processo novo → `PACK_READINESS_PASS` |
| G7 Tempo | Cada slot com 45 min até o STOP lógico (≥ 23,5 min de reserva); responsável disponível de `t0` a `t0 + 90 min` |
| G8 Autorização | Autorização explícita do responsável para executar este pacote |

**NO-GO** se qualquer gate falhar, houver scheduling residual ou operação pendente,
a revisão do `gcloud` mudar sem novo hash, ou não houver responsável presente.

## Sequência

1. Recovery A e leitura limpa (G2).
2. Recalcular o hash do túnel e gravar o ambiente (G3).
3. Montar o pacote e conferir a prontidão (G5); revisar janelas e hashes.
4. Dry-run em processo novo (G6).
5. Com autorização (G8): `python -m s51_b_c1_operational.driver <pacote> <sha>
   --pack --tokenizer-runtime <dir> --model <gguf> --execute-live`, antes de `t0`.
6. Não interromper durante uma sessão. Entre slots (espera), Ctrl-C é seguro: nada
   do slot seguinte foi mutado, e o trabalho concluído permanece selado.

Entre sessões, o próprio driver só continua com `DOCUMENT_SESSION_COMPLETED`,
`TERMINATED` confirmado, recibo terminal com leitura independente, lote `RESUMABLE`
no rank seguinte e limpeza `CLEARED`.

## Primeira limpeza real: validação pendente

A limpeza do slot 1 será a primeira remoção real de um `terminationTime` ainda
futuro. **Não é comportamento comprovado.** Aceite: `result.json` `CLEARED`;
`post-readback.json` sem `terminationTime` e com o hash do scheduling igual a
`previous_scheduling_sha256` do plano. Se vier `UNCONFIRMED` ou
`NOT_ADMISSIBLE*`, o pacote para sozinho, nenhum documento é perdido e o residual
vai para Recovery A depois de `t0 + 50 min`. Nesse caso, avaliar a resposta antes
de qualquer novo pacote.

## Critérios de parada

Os do [contrato](s51-b-c1-session-pack-v1.md#execução-do-pacote): o pacote para em
qualquer desfecho diferente de concluído com limpeza confirmada, exceto um aborto
antes do claim, repetido uma única vez. Um pacote parado não é retomado: depois da
revisão, emite-se outro a partir do `next_rank`. Incidentes seguem o
[runbook](s51-b-c1-rank1-operational-readiness-v1.md#4-runbook-de-incidentes).

## Depois do piloto

Leitura final; reabertura do lote (esperado `RESUMABLE` no rank 6); registro das
sessões no formato dos ranks 1 e 2; só então decidir o pacote seguinte (6–7
documentos com 1–2 slots reserva). Estimativa sem falhas: ≈36 min de execução,
≈31 min de VM, ≈US$ 0,14 na tarifa histórica não reconfirmada.

## Resultado do piloto (12/11/2026)

**Preparação.** A Recovery A do residual de 00:45Z foi executada às 14:31:36Z
(`RECOVERED`, uma mutação). A leitura limpa das 14:32:30Z precedeu a montagem do
pacote `r3-r5-v1` (sha `8b73f64a…`, aprovador humano, 4 slots). O dry-run em processo
novo deu `PACK_READINESS_PASS`, e a execução foi iniciada às 14:56Z com autorização
explícita.

| Slot | Rank / documento | A05 / A06 / A08 | VM (START → `TERMINATED`) | Limpeza | Desfecho |
| --- | --- | --- | --- | --- | --- |
| 1 | 3 · `s51v2e-off-006` | `SUCCEEDED` / `SUCCEEDED` (vazio) / `SUCCEEDED`; 4.937 tokens | 15:00:39 → 15:09:40 | `CLEARED` | `DOCUMENT_SESSION_COMPLETED` |
| 2 | 4 · `s51v2-off-007` | `SUCCEEDED` / `INVALID_RESPONSE` (`INVALID_LITERAL_EVIDENCE`) / `SKIPPED`; 4.367 tokens | 15:12:43 → 15:21:21 | `CLEARED` | `FINALIZATION_UNCONFIRMED`; pacote parado |

**Validações operacionais na infraestrutura real:** a limpeza do scheduling da
própria sessão funcionou nas duas sessões, com scheduling ainda não expirado, e o
encadeamento de slots dispensou a Recovery A entre as sessões. O pacote parou no
primeiro estado incerto. O rank 5 e o slot reserva não rodaram; as decisões deles
expiraram sem uso.

**Finalização parcial do rank 4.** O finalizador selou a evidência de supervisão e
fez a leitura às 15:21:22Z, enquanto a operação de STOP do GCE só ficou `DONE` às
15:21:25,77Z. A leitura falhou e repetir o finalizador era impossível por causa da
escrita exclusiva. A prevenção e o reconciliador entraram em `74158f7`
([contrato](s51-b-c1-session-pack-v1.md#finalização-parcial-prevenção-e-reconciliação-excepcional)).
A reconciliação, autorizada e executada às 17:37Z com CI verde, deu `RECONCILED`,
acrescentou apenas o readback e o recibo terminal, preservou a evidência histórica e
os checkpoints, e deixou o lote `RESUMABLE` no rank 5.

**Leitura científica.** O `INVALID_RESPONSE` do A06 no rank 4 permanece selado, sem
retry. Análises: [falhas dos ranks 2 e 4](s51-b-c1-c1v2-failure-analysis-v1.md) e
[qualidade do A06](s51-b-c1-c1v2-extraction-quality-review-v1.md).

## Pacote r5-r7-v1 (12/11/2026)

Montado às 18:19Z sobre uma leitura limpa, sem Recovery A (sha `63fdbdb0…`, aprovador
humano, 4 slots, vínculo de software `4ace3c45…` com a prevenção de `74158f7`).
Dry-run independente `PACK_READINESS_PASS`; execução autorizada iniciada às 19:26Z.
Resultado `PACK_COMPLETED / PACK_RANGE_COMPLETED`, slot reserva sem uso.

| Slot | Rank / documento | A05 / A06 / A08 | S41 | Limpeza |
| --- | --- | --- | --- | --- |
| 1 | 5 · `s51v2e-sci-017` | `SUCCEEDED` (irrelevante) / `SKIPPED` / `SKIPPED` | `COMPLETE`, 385 s, 1 chamada | `CLEARED` |
| 2 | 6 · `s51v2-off-011` | `SUCCEEDED` (relevante) / `SUCCEEDED` (1 menção) / `INVALID_RESPONSE` (chaves ausentes ou desconhecidas) | `COMPLETE`, 592 s, 3 chamadas | `CLEARED` |
| 3 | 7 · `s51v2s-nws-sd-010` | `SUCCEEDED` (irrelevante) / `SKIPPED` / `SKIPPED` | `COMPLETE`, 420 s, 1 chamada | `CLEARED` |

**Prevenção da corrida comprovada em LIVE.** Nos slots 2 e 3, o S42 viu a VM
`TERMINATED` antes de a operação de STOP ficar `DONE` (19:52:09,7 contra 19:52:14,7Z
e 20:01:19,3 contra 20:01:21,0Z): a mesma corrida do rank 4. Em todos os slots a
leitura do finalizador ocorreu depois do `DONE` (19:36:55, 19:52:24 e 20:01:32Z), e
nenhuma sessão precisou de reconciliação. Lote `RESUMABLE` no rank 8: 7 documentos,
14 tentativas, 19.906 tokens reais, produtor inalterado.

**R1–R5 (só ranks 5–7):** R1 1/1 (A06 válido não vazio entre os executados em
documentos relevantes, denominador < 8); R2 0/1; R3 0/3; R4 1/1 (denominador < 4);
R5 0. Nenhum gatilho disparado. O A08 do rank 6 continua selado, sem retry, e entra
no conjunto F do diagnóstico.

## Pacote r8-r15-v1 (12/11/2026)

Montado às 20:09Z a partir de `8a8d9f0` (Quality `43297295142` verde), sobre leitura
limpa (sha `5e0c160d…`, aprovador humano, 10 slots, `t0` 21:10Z, validade até
23:52Z). Dry-run independente `PACK_READINESS_PASS`; execução autorizada iniciada às
20:58Z. Resultado às 22:44:35Z: `PACK_COMPLETED / PACK_RANGE_COMPLETED`, com 8 slots
usados e os 2 de reserva sem uso.

| Slot | Rank / documento | A05 / A06 / A08 | S41 | Limpeza |
| --- | --- | --- | --- | --- |
| 1 | 8 · `s51v2e-off-013` | relevante / `SUCCEEDED` (vazio) / `INVALID_RESPONSE` (chaves ausentes ou desconhecidas) | `COMPLETE`, 580 s, 3 chamadas | `CLEARED` |
| 2 | 9 · `s51v2e-sci-013` | irrelevante / `SKIPPED` / `SKIPPED` | `COMPLETE`, 383 s, 1 chamada | `CLEARED` |
| 3 | 10 · `s51v2e-sci-004` | relevante / `INVALID_RESPONSE` (`INVALID_JSON_RESPONSE`) / `SKIPPED` | `COMPLETE`, 555 s, 2 chamadas | `CLEARED` |
| 4 | 11 · `s51v2e-off-014` | relevante / `SUCCEEDED` (vazio) / `INVALID_RESPONSE` (`INVALID_LITERAL_EVIDENCE`) | `COMPLETE`, 574 s, 3 chamadas | `CLEARED` |
| 5 | 12 · `s51v2-off-005` | relevante / `SUCCEEDED` (vazio) / `INVALID_RESPONSE` (`INVALID_LITERAL_EVIDENCE`) | `COMPLETE`, 564 s, 3 chamadas | `CLEARED` |
| 6 | 13 · `s51v2e-off-015` | irrelevante / `SKIPPED` / `SKIPPED` | `COMPLETE`, 404 s, 1 chamada | `CLEARED` |
| 7 | 14 · `s51v2-off-009` | irrelevante / `SKIPPED` / `SKIPPED` | `COMPLETE`, 376 s, 1 chamada | `CLEARED` |
| 8 | 15 · `s51v2e-sci-007` | relevante / `SUCCEEDED` (vazio) / `INVALID_RESPONSE` (`SUMMARY_REQUIRES_COMPLETE_LITERAL_UNIT`) | `COMPLETE`, 586 s, 3 chamadas | `CLEARED` |

**Operação.** Em todos os slots houve um único START e a VM ficou `TERMINATED`. A
leitura do finalizador ocorreu de 9 a 12 s depois de a operação STOP ficar `DONE`,
com zero operações pendentes e firewall `bb298e70…`, e nenhuma sessão precisou de
reconciliação. No GCE houve exatamente 32 operações (aplicar scheduling, start, stop
e limpar, por slot). Foram ≈65 min de VM em 94 min de execução. A leitura final, só
de consulta, mostrou a VM `TERMINATED`, sem scheduling e sem operações pendentes.
Lote `RESUMABLE` no rank 16: 15 documentos, 31 tentativas, 41.714 tokens reais (só
das respostas aceitas), produtor `3e823d85…` inalterado, zero retry e fallback.

**R1–R5 (ranks 5–15):** R1 1/6 (só o rank 6 trouxe menção); R2 1/6; R3 0/11;
**R4 5/5, disparado**; R5 0. Na [revisão humana do R4](s51-b-c1-c1v2-r4-review-v1.md),
o responsável decidiu concluir a C1-v2 sem mudança (opção A). Os `INVALID_RESPONSE` dos
ranks 8, 10, 11, 12 e 15 permanecem selados, sem retry, e entram no conjunto F.

## Pacote r16-r23-v2 (12–13/11/2026)

Último pacote da C1-v2. Leitura limpa às 22:55Z (VM `TERMINATED`, zero operações,
firewall conforme, sem scheduling; lote `RESUMABLE` no rank 16; produtor igual).
Montado sobre `224d79b` (Quality `43324208064` verde, conferido antes do disparo).

- **`r16-r23-v1` substituído sem uso.** Montado às 23:14Z (sha `f0849f27…`, `t0`
  00:15Z) e dry-run `PACK_READINESS_PASS`. O responsável pediu o início às 20:30 BRT,
  então o pacote foi remontado e o v1 nunca foi executado. Sua validade termina às
  02:57Z de 13/11.
- **`r16-r23-v2`.** Montado às 23:17Z (sha `ae128b82…`, aprovador humano, 10 slots,
  `t0` 23:30Z, validade até 02:12Z), com os mesmos parâmetros do plano. A montagem
  ocorreu 13 min antes do `t0`, abaixo dos 15 min recomendados pelo runbook; isso está
  registrado na proveniência. Dry-run `PACK_READINESS_PASS`. Execução autorizada
  iniciada às 23:23Z.

Resultado às 01:16:07Z: `PACK_COMPLETED / PACK_RANGE_COMPLETED`, com 9 slots usados
e 1 de reserva sem uso.

| Slot | Rank / documento | A05 / A06 / A08 | S41 | Limpeza |
| --- | --- | --- | --- | --- |
| 1 | 16 · `s51v2-off-021` | irrelevante / `SKIPPED` / `SKIPPED` | `COMPLETE`, 475 s, 1 chamada | `CLEARED` |
| 2 | 17 · `s51v2s-nws-sd-003` | irrelevante / `SKIPPED` / `SKIPPED` | `COMPLETE`, 379 s, 1 chamada | `CLEARED` |
| 3 | 18 · `s51v2e-off-008` | irrelevante / `SKIPPED` / `SKIPPED` | `COMPLETE`, 387 s, 1 chamada | `CLEARED` |
| 4 | 19 · `s51v2s-nws-sd-011` | irrelevante / `SKIPPED` / `SKIPPED` | `COMPLETE`, 408 s, 1 chamada | `CLEARED` |
| 5 | 20 · `s51v2e-sci-005` | relevante / `INVALID_RESPONSE` (`extraction: relação sem evidência local`) / `SKIPPED` | `COMPLETE`, 505 s, 2 chamadas | `CLEARED` |
| 6 | 21 · `s51v2e-sci-008` | relevante / `INVALID_RESPONSE` (`INVALID_LITERAL_EVIDENCE`) / `SKIPPED` | `COMPLETE`, 539 s, 2 chamadas | `CLEARED` |
| 7 | 22 · `s51v2e-sci-011` | relevante / `INVALID_RESPONSE` (`extraction: relação sem evidência local`) / `SKIPPED` | `COMPLETE`, 524 s, 2 chamadas | `CLEARED` |
| 8 | 23 · `s51v2e-sci-003` | sessão `ABORTED / SESSION_FAILED` antes do claim S51 | 176 s, 0 chamadas, `TERMINATED` | `CLEARED` |
| 9 | 23 · `s51v2e-sci-003` (repetição) | relevante / `INVALID_RESPONSE` (`INVALID_LITERAL_EVIDENCE`) / `SKIPPED` | `COMPLETE`, 553 s, 2 chamadas | `CLEARED` |

**Aborto do slot 8 e repetição.** A VM ligou e ficou `RUNNING`, mas a prontidão SSH
via IAP falhou duas vezes: `SSH_BANNER_TIMEOUT` (transitória) às 00:55:03Z e
`SSH_FAILURE_UNCLASSIFIED` (código 255, tratada como permanente) às 00:55:22Z. O
controlador falhou fechado no `control_open`, pediu STOP às 00:55:24Z e confirmou
`TERMINATED`. Não houve claim da sessão S51, chamada, linha no ledger nem checkpoint.
O lote ficou inalterado no rank 23 e a limpeza do scheduling ocorreu. O desfecho
cumpre exatamente `preclaim_abort()` (`ABORTED`, `calls = 0`, `TERMINATED`, não
finalizado, lote `RESUMABLE` no mesmo rank), e o pacote aprovado permitia uma
repetição (`repeat_preclaim_abort: 1`). O slot 9 repetiu o rank 23 uma vez,
conforme o [contrato do pacote](s51-b-c1-session-pack-v1.md). A causa da falha
SSH não foi diagnosticada; o modo `SSH_BANNER_TIMEOUT` já havia aparecido no
[diagnóstico S43-P](development.md#diagnóstico-direcionado-sshiap--s43-p).

**Operação.** Em todos os slots houve um único START e a VM ficou `TERMINATED`. A
leitura do finalizador ocorreu de 7 a 12 s depois de a operação STOP ficar `DONE`,
com zero operações pendentes e firewall `bb298e70…`, e nenhuma sessão precisou de
reconciliação. No GCE houve exatamente 36 operações (aplicar scheduling, start, stop
e limpar, por slot). Foram ≈63 min de VM em 106 min de execução. A leitura final,
só de consulta, mostrou a VM `TERMINATED`, sem scheduling e sem operações pendentes.

**Fim da execução primária.** Lote `COMPLETE`: 23 documentos, 23 sessões
`TERMINATED` no ledger, 43 tentativas e 57.880 tokens reais (só das 31 respostas
aceitas; o pacote somou 16.166). Produtor `3e823d85…` inalterado, zero retry e
fallback. Por agente, nos 23 documentos: A05 com 22 válidos (13 relevantes, 9
irrelevantes) e 1 `OPERATIONAL_ERROR` sem envio; A06 com 7 válidos em 13 envios;
A08 com 2 válidos em 7 envios.

**R1–R5 (ranks 5–23):** R1 1/10; **R2 5/10 (50%), disparado**; R3 0/19; R4 5/5, já
revisado; R5 0. Na [revisão humana do R2](s51-b-c1-c1v2-r2-review-v1.md), o
responsável decidiu encerrar a C1-v2 sem mudança (opção A)
([encerramento](s51-b-c1-c1v2-closure-v1.md)). Os `INVALID_RESPONSE` dos ranks 20–23
permanecem selados, sem retry, e entram no conjunto F.

## Plano dos pacotes: ranks 8–23 (histórico)

`r8-r15-v1` e `r16-r23-v2` foram executados ([r8-r15](#pacote-r8-r15-v1-12112026),
[r16-r23](#pacote-r16-r23-v2-1213112026)). Com a decisão A da
[revisão R4](s51-b-c1-c1v2-r4-review-v1.md#8-registro-da-decisão), `r16-r23` seguiu o
plano original abaixo, sem mudança científica:

Dois pacotes de 8 documentos, cada um com 2 slots reserva, revisando R1–R5 entre eles:

- `r8-r15-v1`: `s51v2e-off-013`, `s51v2e-sci-013`, `s51v2e-sci-004`,
  `s51v2e-off-014`, `s51v2-off-005`, `s51v2e-off-015`, `s51v2-off-009`,
  `s51v2e-sci-007`;
- `r16-r23-v1`: `s51v2-off-021`, `s51v2s-nws-sd-003`, `s51v2e-off-008`,
  `s51v2s-nws-sd-011`, `s51v2e-sci-005`, `s51v2e-sci-008`, `s51v2e-sci-011`,
  `s51v2e-sci-003`.

Mesmos parâmetros dos pacotes anteriores (espaçamento de 12 min; STOP lógico em +45,
`terminationTime` em +50; orçamento 1,00/0,25/0,25; uma repetição em aborto antes do
claim), com `--slots 10`. Duração esperada: cerca de 96 min por pacote, porque os
slots medidos levaram de 7,1 a 10,7 min. Validade de cada pacote: `t0 + 162 min`; o
responsável fica presente durante toda a execução. Cada pacote exige leitura limpa
nova, montagem com autorização, dry-run e autorização de execução. A revisão 724 do
`gcloud` só está retida até 13/11/2026 às 15:02Z; para executar depois disso, o hold
precisa ser renovado e o hash do túnel conferido.
