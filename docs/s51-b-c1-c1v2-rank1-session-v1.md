# S51-B C1-v2 — sessão LIVE do rank 1

Estado: `C1_V2_RANK1_COMPLETED / BATCH_RESUMABLE_NEXT_RANK_2 / RANK2_NOT_STARTED`.
Condição revisada C1-v2 ([revisão](s51-b-c1-c1v2-protocol-revision-v1.md)),
distinta da C1-v1 encerrada ([RCA](s51-b-c1-rank1-a05-rca-v1.md)). Artefatos e
recibos ficam em pacotes privados; aqui constam estados, contagens e identidades.

## Resultado operacional

Sessão `s51-c1-rank1-20261111T2030Z-real`, documento `s51v2-sci-014`, commit
`f61967e`, produtor `3e823d85…`, dossiê `e5d50dbb…`. Antes da sessão, uma Recovery A
autorizada removeu o scheduling residual da C1-v1 (uma mutação, `RECOVERED`), e o
readback B7 das 20:20Z aprovou todos os gates.

| Fase | UTC |
| --- | --- |
| START aceito / `RUNNING` | 20:30:39 / 20:30:58 |
| Túnel e health prontos / sonda guest | 20:32:48 / 20:33:09 |
| A05 → A06 → A08 | 20:33:44 → 20:38:40 |
| Shutdown confirmado / readback independente | 20:41:02 / 20:41:08 |

| Agente | Estado | Resultado | Tokens (entrada + saída) | Inferência |
| --- | --- | --- | --- | --- |
| A05 | `SUCCEEDED` | `classified/relevant/TOPIC_AMR`, 1 evidência literal | 1.718 + 203 | 75,3 s |
| A06 | `SUCCEEDED` | 0 menções, 0 eventos | 1.465 + 115 | 57,1 s |
| A08 | `SUCCEEDED` | `SUMMARIZED`, 3 trechos literais | 1.511 + 299 | 72,7 s |

Três chamadas, 5.311 tokens reais e 7.766 reservados; zero retry e zero fallback;
S41 `COMPLETE` em 624,6 s; watchdog `COMPLETED/ALREADY_CONFIRMED`; recibo terminal
`TERMINATED`; argv observado do túnel igual ao esperado. Reabertura em leitura:
`RESUMABLE`, `next_rank = 2`, 64 artefatos com hash registrado em privado. A06/A08
seguiram o envelope S49 sem contexto recuperado, o que antes era só risco previsto.

## A06 vazio — avaliação preliminar

- **Permitido pelo contrato:** a instrução manda devolver listas vazias quando não
  houver extração suportada, e o parser aceitou a resposta.
- **Evidência disponível:** pelo vocabulário determinístico S32 (contraste lexical,
  não verdade), o documento não contém microrganismo, antimicrobiano, resistência
  específica, local nem data; contém apenas termos genéricos ("resistance" 1×,
  "One Health" 2×, "surveillance" 3×, "animal" 3×, "livestock" 1×,
  "environmental" 1×). O C0 se absteve no A05 e não executou A06, portanto não há
  extração C0 para contrastar, e C0 não é referência.
- **Possível limitação do modelo:** algumas menções One Health e uma resistência
  genérica eram literais únicos e extraíveis; o vazio pode refletir postura
  conservadora diante das exigências de literalidade.
- **Insuficiente para concluir:** um documento, sem resposta bruta nem anotação
  independente.
- **Defeito técnico demonstrável:** nenhum.

Nenhum prompt ou parser foi alterado com base nesta observação.

## Limitações científicas

Conformidade técnica e resultado operacional não são qualidade. Sem referência
independente, não há precisão, revocação ou F1; um documento não sustenta
comparação C0 × C1-v2.

## Continuidade

O lote C1-v2 está `RESUMABLE` no rank 2. A sessão deixou o scheduling
`terminationTime` 21:05Z/STOP, que bloqueia a próxima sessão até uma Recovery A
própria, já preparada offline com o mesmo procedimento da recuperação de 20:09Z.
Insumos do rank 2: autorização da Recovery A, readback, novo T dentro do hold do
`gcloud` (até 13/11/2026 15:02Z, renovável), decisão de sessão do rank 2,
aprovações S42/S43, mesmo orçamento (0,25/0,25/1,00/1,00), dossiê com o mesmo
produtor e dry-run.

O entrypoint desta sessão aceitava somente o rank 1 (`C1_RANK1_ONLY`). Ele foi
generalizado depois, só no pacote operacional, para admitir o próximo rank do mesmo
lote e ledger com dossiê `s51-c1-document-operational-dossier-v2`, sem mudar o
produtor C1-v2 nem os artefatos desta sessão
([contrato](s51-b-c1-gcp-live-resumability-v1.md#continuidade-entre-ranks)). A
Recovery A preparada está vinculada ao plano consumido `3f53da8c…` desta sessão;
antes de executá-la, refazer o readback somente leitura (VM `TERMINATED`,
scheduling igual ao residual 21:05Z/STOP, zero operações, firewall) e emitir
revisão, manifesto e autorização a partir dele.
