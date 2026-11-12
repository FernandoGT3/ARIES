# S51-B C1-v2 — piloto do pacote de sessões, ranks 3–5 v1

Estado: `EXECUTED / PACK_STOPPED_FOR_REVIEW / RANK4_RECONCILED / BATCH_RESUMABLE_RANK5`.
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

## Pacote seguinte: ranks 5–7 (preparação, não autorizado)

O mesmo runbook acima, com estas diferenças:

- **Versão:** `main` no commit que incluir esta documentação, que contém a
  prevenção de `74158f7`. O vínculo de software muda, então os dossiês são novos.
- **Recovery A:** não é necessária. As duas sessões do piloto limparam o próprio
  scheduling; a leitura de 17:36Z mostrou a VM `TERMINATED` e zero operações.
- **Leitura limpa:** nova, no máximo 30 min antes da montagem. Precisa mostrar o
  scheduling no baseline `b3427bce…`, sem `terminationTime`.
- **Pacote:** `--pack-id r5-r7-v1 --first-rank 5 --last-rank 7 --slots 4`, com os
  demais parâmetros do piloto. Documentos: `s51v2e-sci-017`, `s51v2-off-011`,
  `s51v2s-nws-sd-010`.
- **`gcloud`:** a revisão 724 está retida até 13/11/2026 às 15:02Z. Executar antes
  disso ou renovar o hold, e recalcular o hash do túnel.
- **Ambiente privado, tokenizador, chaves e host key:** os mesmos já verificados.
- **Critério de aceite adicional:** as três sessões terminam
  `DOCUMENT_SESSION_COMPLETED` **sem** reconciliação, o que confirma em LIVE a espera
  pelas operações antes do finalizador, e o lote fica `RESUMABLE` no rank 8.
- **Depois do pacote:** aplicar os gatilhos R1–R5
  ([definição](s51-b-c1-c1v2-extraction-quality-review-v1.md#5-gatilhos-de-revisão-humana-r1r5))
  e só então ampliar os pacotes.
