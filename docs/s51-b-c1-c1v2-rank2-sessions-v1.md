# S51-B C1-v2 — sessões LIVE do rank 2

Estado: `C1_V2_RANK2_SEALED_OPERATIONAL_ERROR / BATCH_RESUMABLE_NEXT_RANK_3 /
RESIDUAL_SCHEDULING_00:45Z`. Registro posterior às sessões, feito somente a partir
de leitura dos pacotes privados em 12/11/2026; nenhuma VM, inferência, Recovery A
ou alteração de artefato ocorreu neste registro. Artefatos e recibos ficam em
pacotes privados; aqui constam estados, contagens, tempos e identidades.

Documento `s51v2-sci-006`, condição C1-v2, produtor `3e823d85…`, lote e ledger da
campanha iniciada no [rank 1](s51-b-c1-c1v2-rank1-session-v1.md). Ambas as sessões
usaram o dossiê `s51-c1-document-operational-dossier-v2` com vínculo de software
`b555532d…` (driver de `33e90c8`).

## Resumo

| Sessão | Janela | Dossiê / plano | Desfecho S41 | `calls` | Efeito no lote |
| --- | --- | --- | --- | --- | --- |
| `s51-c1-rank2-20261111T2300Z-real` | 23:00Z | `d4c4fd66…` / `0f5325ff…` | `ABORTED`, `SESSION_FAILED` (primeira falha `SSH_FAILURE_UNCLASSIFIED`) | 0 | nenhum: sessão S51 não reivindicada, lote `RESUMABLE` no rank 2 |
| `s51-c1-rank2-20261112T0010Z-real` | 00:10Z | `b7cc359d…` / `762c7c8a…` | `ABORTED`, `CLOUD_COMMAND_UNAVAILABLE_OR_TIMEOUT` | 0 | checkpoint 2 selado (`3b829749…`), A05 `OPERATIONAL_ERROR`, lote `RESUMABLE` no rank 3 |

Nas duas sessões o shutdown foi confirmado (`TERMINATED`), o watchdog terminou
`COMPLETED/ALREADY_CONFIRMED` e nenhuma chamada HTTP chegou ao modelo.

## Sessão das 23:00Z — falha na prontidão SSH

| Fase | UTC |
| --- | --- |
| START aceito / `RUNNING` | 23:01:44 / 23:01:56 |
| Túnel encerrado com código 255 na tentativa 1 | 23:02:24 |
| STOP pedido / `TERMINATED` confirmado | 23:02:30 / 23:05:02 |

O túnel saiu com 255 sem marcador reconhecido no stderr; a classificação
`SSH_FAILURE_UNCLASSIFIED` é, por desenho, não transitória e encerra a abertura
(`OPEN_FAILED`). A RCA privada `s51-c1v2-rank2-ssh-rca-v1` confirmou a
classificação conservadora, excluiu timeout de banner, erro IAP, captura
incompleta e saída excessiva, e manteve a causa raiz **indeterminada** sem o
stderr bruto; nenhuma mudança de código foi feita. A decisão de execução dessa
sessão foi consumida pelo claim S41; nenhuma tentativa científica existe.

Scheduling residual 23:35Z/STOP. Uma primeira Recovery A (23:36Z) fez o claim e a
pré-leitura sem mutação, exigindo novo pacote; a segunda (23:40Z) terminou
`RECOVERED`, com uma mutação e leitura limpa.

## Sessão das 00:10Z — tentativa A05 consumida sem envio

| Fase | UTC |
| --- | --- |
| START aceito / `RUNNING` | 00:11:10 / 00:11:20 |
| Dois timeouts de banner SSH; túnel e health prontos | 00:11:35, 00:11:51 / 00:13:04 |
| Observação completa / evidência da sessão C1 | 00:13:25 / 00:13:26 |
| Claim da sessão S51 / claim do A05 | 00:13:50 / 00:14:07 |
| A05 encerrado `OPERATIONAL_ERROR` | 00:14:26 |
| STOP pedido / `TERMINATED` / sessão S51 `TERMINATED` | 00:14:29 / 00:16:50 / 00:16:57 |

O A05 foi reservado (1.756 tokens de prompt + 1.024) e marcado
`TRANSPORT_STARTED`; 18,8 s depois, o guard do executor executou a observação
remota do S42 (describe, firewall, sonda SSH, health) e um comando `gcloud`
excedeu o tempo (`CLOUD_COMMAND_UNAVAILABLE_OR_TIMEOUT`). O executor não chegou a
iniciar o worker: `calls` do recibo S41 é 0, não há usage nem resposta. Pelo
contrato vigente (P1, alternativa A), a tentativa ficou consumida; A06 e A08
ficaram `SKIPPED`. O checkpoint, o recibo científico, o readback independente e o
recibo terminal foram selados normalmente; o lote reabre `RESUMABLE` com
`next_rank = 3` (`s51v2e-off-006`).

**Classificação para o relatório:** resultado operacional, não resposta do modelo.
O documento entra no denominador de desfechos operacionais como
`OPERATIONAL_ERROR` sem envio e fica fora de qualquer análise de comportamento do
modelo. Não há retry, replay nem reexecução dentro da C1-v2.

O comando que excedeu o tempo não é identificável: o código de falha é
sanitizado e o S42 não registra a observação que falhou.

## Correção posterior

O commit `6906c88` tirou a observação remota da janela entre `TRANSPORT_STARTED` e
o POST: dentro do incremento o guard faz só verificações locais, e a observação
remota roda antes de cada claim
([contrato](s51-b-c1-gcp-live-resumability-v1.md#entrypoint-versionado-por-documento-validado-offline-test_only)).
Só o driver mudou; produtor, ledger e lote estão inalterados, e o desfecho do rank
2 permanece como registrado.

## Estado e pendências

- Lote C1-v2: 2 de 23 checkpoints (rank 1 `SUCCEEDED` nos três agentes; rank 2
  A05 `OPERATIONAL_ERROR` sem envio); 4 tentativas no ledger; 21 documentos
  restantes.
- Readback das 00:22Z: VM `TERMINATED`, zero operações, firewall esperado e
  scheduling residual 00:45Z/STOP, que bloqueia o próximo plano S43 até uma
  Recovery A própria ou até a limpeza proposta na
  [reavaliação operacional](s51-b-c1-operational-scheduling-batching-review-v1.md).
- A forma de execução dos ranks 3–23 está em decisão
  ([viabilidade do batching](s51-b-c1-batching-feasibility-v1.md)).

## Limitações

Duas sessões, nenhuma geração; a causa raiz da falha SSH e o comando exato do
timeout não são determináveis com a evidência preservada. Nenhuma métrica
científica decorre deste registro.
