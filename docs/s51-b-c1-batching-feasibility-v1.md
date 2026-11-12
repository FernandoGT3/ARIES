# S51-B C1 — viabilidade do batching antes da conclusão do E23 v1

Estado: `DECIDED_A2 / IMPLEMENTED_OFFLINE / NOT_EXECUTED_LIVE`. O responsável aprovou
a alternativa A2 em 12/11/2026; implementação e verificação em
[pacote de sessões](s51-b-c1-session-pack-v1.md) e
[ADR-050](15-decisions.md#adr-050--pacote-de-sessões-pré-autorizadas-e-limpeza-do-scheduling-da-própria-sessão).
O texto abaixo é a avaliação que fundamentou a decisão.
Base `6906c88`; evidência privada lida somente em modo leitura em 12/11/2026.
Substitui a decisão sobre batching da
[reavaliação operacional](s51-b-c1-operational-scheduling-batching-review-v1.md)
(seções 0, 6 e 11). Nenhuma VM, inferência, Recovery A, alteração de contrato ou
de artefato selado.

## 0. Decisão proposta

| Pergunta | Resposta |
| --- | --- |
| Uma VM, um modelo carregado e um túnel podem atender vários documentos na C1-v2 **sem mudar o produtor**? | **Não.** O ledger só reivindica a sessão do documento seguinte depois que a anterior está `TERMINATED`, e `TERMINATED` exige VM parada, comprovada por leitura administrativa (seção 2). |
| Existe batching sem mudar o produtor? | **Sim, no nível operacional:** um *pacote de sessões pré-autorizadas*. Um único ato humano aprova N sessões concretas, que o driver executa em sequência, uma VM por documento, com limpeza automática do scheduling entre elas (seção 3). |
| Reutilizar a VM vale uma nova condição antes de terminar o E23? | **Não recomendado.** Economiza ≈1,2–1,6 h em toda a conclusão do E23, mas exige produtor novo (C1-v3), novo lote desde o rank 1 e reexecução dos ranks 1–2 (seção 4). |
| Recomendação | Implementar o pacote de sessões + limpeza do scheduling, sem mudar o produtor; validar com um primeiro pacote de 3 documentos; concluir os 21 em pacotes de 7. Reutilização de VM fica para o modo operacional, que terá workload e ledger próprios. |

## 1. Esclarecimentos

### 1.1 Teto de 20 documentos × capacidade da janela de 5 h

Três unidades diferentes, que a avaliação anterior misturou sob o nome "sessão":

| Termo | Definição | Limite |
| --- | --- | --- |
| Execução de monitoramento | Uma rodada (seg/qua/sex) | ≤5 h; admite ≤20 documentos da fila |
| Sessão física | Um boot da VM: modelo, túnel, watchdog, scheduling e STOP | ≤ ~50 min (seção 1.3) |
| Execução documental | Um documento: claim, A05→A06→A08, checkpoint, recibos | 1–3 chamadas |

O 20 é um **teto de admissão** (quantos documentos uma rodada pode tirar da fila).
As 5 h são um **teto de tempo**. O que a rodada conclui é o menor entre os dois e o
tamanho da fila; o restante continua pendente para a rodada seguinte.

Capacidade de uma janela de 5 h, por forma de execução:

| Forma | Tempo por documento (observado / pior caso) | Capacidade em 5 h | Restrição ativa para 20 |
| --- | --- | --- | --- |
| Uma VM por documento, em sequência | ≈11,7 min / ≈18,5 min | ≈25 / ≈16 | o teto de 20 (observado); o tempo (pior caso) |
| VM reutilizada, até 6 documentos por boot (3 no pior caso) | ≈6,5 min / ≈15 min | ≈45 / ≈19 | o teto de 20 (observado); o tempo, por pouco (pior caso) |

Mesmo sem reutilizar a VM, 20 documentos cabem em 5 h nas condições observadas
(≈3,9 h). A reutilização só faz diferença no pior caso contratual e na quantidade
de boots.

### 1.2 Tentativas consumidas sem envio: política experimental × operacional

**Experimental (E23/C1-v2, vigente):** a tentativa é consumida quando o runner faz
o claim no ledger e marca `TRANSPORT_STARTED`, antes de `invoke()` (P1, alternativa
A). Desde `6906c88`, a observação remota não roda mais nessa janela. Ainda podem
consumir sem envio: gates locais dentro da tentativa (autorização revogada,
watchdog ou túnel perdidos, prazo ou tempo insuficiente) e a falha da observação
anterior ao claim de A06/A08, adiada para o guard. Uma falha da verificação de
runtime do produtor depois do claim da sessão deixa o lote `BLOCKED_UNCERTAIN_*`,
sem consumir. Esses desfechos ficam selados, sem retry. São relatados como
resultado operacional ("tentativa consumida sem envio", distinguível por `calls`
no recibo S41), contam no denominador de desfechos operacionais e ficam fora de
qualquer análise do comportamento do modelo. Exemplo: o rank 2
([registro](s51-b-c1-c1v2-rank2-sessions-v1.md)).

**Operacional (futura, não implementada):** a tentativa só conta quando o envio
pode ter começado (worker iniciado). Uma falha anterior ao envio devolve o
documento à fila com estado próprio (por exemplo, `RELEASED_NOT_SENT`), até um
número fixo de devoluções antes de revisão humana. Falha depois do envio não tem
retry automático e vai para revisão. Isso exige um ledger operacional com esse
estado; não se aplica ao ledger do E23.

### 1.3 Por que sessões físicas de ≈50 min

- O timer do guest (`s43-guest-timer-v1`, `OnBootSec=55min`) desliga a VM 55 min
  depois do boot do SO, independentemente do host e da rede. É a última camada de
  proteção.
- S42 e S43 limitam a sessão a 3.600 s, e o S43 exige reserva de 60–300 s entre o
  STOP lógico e o `terminationTime`. O STOP leva 140–152 s até `TERMINATED`.
- Para que o STOP supervisionado termine antes do timer do guest e nenhuma
  inferência seja cortada por desligamento não supervisionado:
  `terminationTime ≤ START + ~50 min` e STOP lógico `≤ START + ~45 min`.

Os 50 min são **teto**, não duração-alvo: toda sessão para assim que o trabalho
termina (o rank 1 usou 10,4 min de uma janela de 35 min). Na C1-v2 a janela de
35 min cobre o pior caso de um documento (≈1.410 s ativos). Com reutilização de
VM, 45 min até o STOP lógico comportam 3 documentos no pior caso
(293 + 3 × 725 = 2.468 s); de 4 a 6, só com corte de admissão. Elevar o teto
exigiria reinstalar o timer no guest e mudar S42/S43 sem necessidade.

### 1.4 Três chamadas do rank 1 × `documents_per_session = 1`

| Unidade | No E23/C1-v2 | Rank 1 | Rank 2 (00:10Z) |
| --- | --- | --- | --- |
| Documento | Um PreparedDocument do E23 (rank, `candidate_id`) | `s51v2-sci-014` | `s51v2-sci-006` |
| Caso experimental | Documento × condição; um checkpoint | 1 | 1 |
| Chamada de inferência | Uma tentativa por agente; A06/A08 dependem do A05 | 3 (A05/A06/A08) | 1 reservada, 0 enviadas |
| Sessão lógica S51 | Linha em `live_sessions`; um documento | 1 | 1 |
| Sessão física | Um boot (S41 + S42/S43) | 1 | 1 (mais 1 abortada antes do claim) |

`documents_per_session = 1` limita **documentos**, não chamadas. Os três slots do
S42 e o `max_calls = 3` do S41/S49 são os três agentes do mesmo documento (o driver
passa `[doc, doc, doc]`). Com vários documentos por boot, seriam até 3k chamadas.

## 2. Sessão física × execução documental no produtor C1-v2

A separação proposta só seria viável sem mudar o produtor se nenhum contrato do
produtor amarrasse a execução documental ao ciclo de vida da VM. Não é o caso:

| Acoplamento | Onde | Efeito |
| --- | --- | --- |
| Uma sessão S51 ativa por vez | `ledger.claim_live_session`: recusa se houver sessão não `TERMINATED` (`S51_C1_LIVE_SESSION_ALREADY_ACTIVE`); exige rank = terminadas + 1 | O documento k+1 espera o k chegar a `TERMINATED` |
| `TERMINATED` só com VM parada | `finalize_gcp_live_session`: exige `done.json`, terminal `COMPLETED` do watchdog do lease da sessão e leitura administrativa nova com `TERMINATED`, zero operações e firewall | Não há `TERMINATED` com a VM ligada |
| Incremento só em `RESUMABLE` | `run_gcp_live_increment`: depois do checkpoint, o lote fica `AWAITING_SHUTDOWN_CONFIRMATION` | O incremento seguinte é recusado até o shutdown |
| Manifesto selado | `documents_per_session: 1` gravado e exigido em `_reopen` | Mudar é mudar o produtor |
| Decisão por sessão | `kind == "HUMAN_DECISION"`, lease, plano S43, túnel e desafio vinculados | Uma decisão gerada por software não é decisão humana |

Os demais limites não bloqueiam por si: o `LiveExecutor` aceita uma instância por
documento; a decisão de execução não vincula rank (só `session_id`, lease e plano
S43); várias decisões podem apontar para o mesmo lease. Mas os três primeiros
acoplamentos bastam: **na C1-v2, cada documento exige o seu próprio shutdown
confirmado.** A leitura de shutdown pré-existente aceita por `finalize` só pode
ser produzida pelo próprio `finalize`; escrevê-la por fora seria fabricar evidência.

**Alternativa A do pedido (reutilizar a VM sem mudar o produtor): inviável.**

## 3. Alternativa A2 — pacote de sessões pré-autorizadas (produtor intacto)

O que se repete hoje em cada documento não é o boot: são as decisões humanas, a
montagem, a Recovery A e as esperas. No dia 11–12/11, o intervalo entre janelas foi
de 70–150 min para ≈10 min de VM; a montagem e o dry-run levaram ≈1 min
(assembler privado). O restante foi espera forçada pela expiração do scheduling
(24–30 min), a Recovery A e a margem escolhida para abrir a janela.

### Desenho

1. Um assembler versionado gera, a partir de **uma** leitura limpa, N *slots* de
   sessão concretos, cada um com seus artefatos atuais: plano do driver, config e
   aprovação S42, plano e autorização S43, autorização de limpeza do scheduling,
   lease, desafio e decisão de execução `HUMAN_DECISION` com `session_id` próprio.
   Um manifesto do pacote lista todos os hashes.
2. **Um único ato humano aprova o pacote**, isto é, cada decisão concreta listada.
   As decisões continuam humanas e verdadeiras; muda só a forma de entrega.
3. Cada slot tem janela absoluta própria:
   `início_k = T0 + (k − 1)·Δ`, `terminationTime_k = início_k + 3.000 s`, com
   Δ ≈ 12 min. **Corte de admissão por slot, mais forte que o gate atual (boot +
   uma tentativa):** só iniciar se `STOP lógico − agora ≥ 300 s de boot + 785 s
   de documento no pior caso`. Isso absorve um atraso acumulado de até ≈27 min;
   além disso, o slot é recusado antes de qualquer mutação e o pacote para, sem
   consumir tentativa.
4. O driver executa os slots em sequência, num único processo (contador exato
   inicializado uma vez). Cada slot reutiliza o caminho atual
   (`execute()` → S41 → S42/S43 → incremento → `bind_shutdown`), aplicado ao
   **próximo rank pendente** dentro da faixa aprovada, seguido da limpeza do
   scheduling da própria sessão.
5. Regras de parada: continua só se o slot terminar `DOCUMENT_SESSION_COMPLETED`
   (qualquer desfecho científico selado), lote `RESUMABLE` no rank seguinte e
   limpeza `CLEARED`. Qualquer `SHUTDOWN_UNCONFIRMED`, `FINALIZATION_UNCONFIRMED`,
   `BLOCKED_*` ou limpeza não confirmada para o pacote e segue o runbook.
   Opcional, se aprovado no pacote: repetir o mesmo rank num slot reserva quando a
   sessão abortou **antes** do claim da sessão S51 (`calls = 0`, lote inalterado,
   `TERMINATED`, limpeza `CLEARED`), no máximo uma vez por rank. Foi o que se fez à
   mão no rank 2.

### O que muda

| Componente | Mudança | Produtor C1-v2 |
| --- | --- | --- |
| `s43_p/session_cleanup.py` (novo) | Limpeza do scheduling da própria sessão (seção 5) | intocado |
| `s51_b_c1_operational/driver.py` | Dossiê v3 com faixa de ranks e manifesto do pacote no lugar do hash do checkpoint anterior; laço de slots; regras de parada | intocado |
| Assembler versionado | Gera pacote e manifesto; hoje existe só como ferramenta privada TEST_ONLY | intocado |
| Governança | Decisão registrada: aprovação em pacote; cada decisão vale para "o próximo rank pendente na faixa", não para um estado do lote fixado por hash | — |

S41, S42, S43 `safety.py`/`recovery_operational.py`, executor S49, ledger,
`gcp_resumability`, manifesto, checkpoints e recibos não mudam. A comparabilidade
C0 × C1-v2 fica intacta.

### O que não elimina

Um boot e um STOP por documento: ≈5 min de VM fixos por documento (≈1,7 h nos 21) e
a exposição de um boot por documento à falha de prontidão SSH (1 em 4 boots C1 até
agora). O responsável continua presente durante todo o pacote, pela regra atual.

## 4. Alternativa B — VM reutilizada, versão experimental nova

Menor conjunto de mudanças:

| Componente | Mudança | Natureza |
| --- | --- | --- |
| `s51_b_c1/ledger.py` | Sessão física (lease) com várias sessões lógicas: admitir o claim de k+1 quando k está `CHECKPOINTED` no mesmo lease | produtor |
| `s51_b_c1/gcp_resumability.py` | Incremento admitido nesse estado; `finalize` liga um shutdown a k checkpoints; manifesto `documents_per_session > 1` | produtor |
| S41/S42 | Perfil multidocumento aditivo (até 3k chamadas e slots) sem alterar o perfil histórico | contrato operacional |
| Driver | Workload com k incrementos por boot e corte de admissão | operacional |
| S43 | Nenhuma: k ≤ 3 no pior caso cabe em 45 min | — |

Consequências:

- O fingerprint do produtor muda: o lote C1-v2 só reabre com um commit anterior à
  mudança (por exemplo `6906c88`), como a C1-v1 com `c7c4530`. A continuação vira uma **condição nova, C1-v3**, com
  manifesto, ledger, lote e decisão de escopo próprios.
- **B1 (recomendado, se B for escolhido):** C1-v3 completa desde o rank 1. Reexecuta
  os ranks 1–2 (≈11 min de VM e ≈10 mil tokens de um teto de 1,58 milhão). A C1-v2
  fica preservada como condição distinta e encerrada (rank 1 `SUCCEEDED`, rank 2
  `OPERATIONAL_ERROR` sem envio), relatada como piloto, como a C1-v1. O
  `s51v2-sci-006` ganharia uma tentativa real, mas isso não pode ser o motivo da
  troca: a decisão precisa ser registrada antes de qualquer resultado dos ranks
  3–23, e ambos os resultados dos ranks 1–2 são relatados.
- **B2 (não recomendado):** lote C1-v3 começando no rank 3 sobre o prefixo da
  C1-v2. Mistura dois produtores no mesmo corpus e ainda exige mais mudança no
  produtor.
- C0 × C1-v3 continua comparável (mesmo E23, ordem, fluxo, prompts, parsers,
  modelo, sem RAG). C1-v2 e C1-v3 nunca se somam.
- Diferença operacional a registrar, não verificada: com `--parallel 1` e cache de
  prompt, os documentos seguintes rodam com o servidor aquecido. O mesmo já ocorre
  entre A05, A06 e A08 do mesmo documento.
- Risco: a mudança cai no núcleo de continuidade científica (ledger e finalização),
  a parte mais sensível do código, e exige nova prontidão.

## 5. Correção do scheduling para o desenho escolhido

Igual à [seção 3 da reavaliação](s51-b-c1-operational-scheduling-batching-review-v1.md#3-frente-a--menor-correção-segura),
com dois ajustes para o pacote:

- A autorização de limpeza é um artefato por slot dentro do pacote, válido até o
  `terminationTime` do slot.
- A limpeza é obrigatória entre slots: o plano S43 do slot seguinte foi preparado
  sobre a leitura limpa (`previous_scheduling_sha256`), e `verify_rolled_back()`
  exige o retorno exato a esse hash. Se a limpeza não for confirmada, o
  `application_command()` do slot seguinte recusa antes de qualquer mutação, e o
  pacote para.

Nos dois desenhos (A2 e B), a limpeza é pré-requisito.

## 6. Quantificação para os 21 documentos restantes

Parâmetros medidos (reavaliação, seção 5): por boot F ≈ 293 s; por documento
r ≈ 35 s + 98,5 s por agente; mais 60–90 s locais por sessão (preflight S41,
scheduling, limpeza, finalização). `m̄ = 3` agentes por documento (observado no
rank 1); com `m̄ = 2`, os tempos caem ≈15–25%.

| | C: sessões manuais (hoje) | C + limpeza | **A2: pacotes** | B: k = 3 (C1-v3) | B: k ≤ 6 (C1-v3) |
| --- | --- | --- | --- | --- | --- |
| Documentos executados | 21 | 21 | 21 | 23 (refaz 2) | 23 (refaz 2) |
| Boots | 21 | 21 | 21 | 8 | 4 |
| VM | 3,64 h | 3,64 h | 3,64 h | 2,76 h | 2,44 h |
| Duração das execuções | — | — | ≈4,1 h (3 × ≈1,4 h) | ≈2,9 h | ≈2,5 h |
| Calendário estimado | 25–50 h (70–150 min/doc observados) | ≈12–16 h (sem espera forçada) | 3 pacotes; ≈1,5 h cada | depende da implementação | idem |
| Atos de decisão humana | 21 sessões + 21 Recovery A | 21 | 3 (+ registro de governança) | 2–3 + escopo C1-v3 | 1–2 + escopo C1-v3 |
| Recovery A | 21 | 0 (falha → runbook) | 0 | 0 | 0 |
| Produtor C1-v2 | intacto | intacto | **intacto** | novo (C1-v3) | novo (C1-v3) |
| Implementação | nenhuma | pequena | média: driver, limpeza, assembler | grande: produtor, S41/S42, driver | grande |
| Custo de VM (US$ 0,268/h, não reconfirmado) | ≈0,98 | ≈0,98 | ≈0,98 | ≈0,74 | ≈0,65 |

Ganho de B sobre A2 nos 21 documentos: ≈0,9–1,2 h de VM e ≈1,2–1,6 h de execução,
uma única vez, mais 13–17 boots a menos. Custo: nova condição, reexecução dos ranks
1–2, mudança no núcleo científico e nova prontidão. O ganho de A2 sobre C é de
ordem diferente: de 21–42 atos de decisão e 12–50 h de calendário para 3 atos e
≈4–5 h.

## 7. Recomendação e sequência

1. **Feito:** registro das sessões do rank 2 ([registro](s51-b-c1-c1v2-rank2-sessions-v1.md)).
2. **Feito offline após aprovação:** limpeza (`s43_p/session_cleanup.py`), dossiê v3,
   laço de slots e montador versionado, com testes e ADR-050
   ([contrato](s51-b-c1-session-pack-v1.md)). Pendentes: commit e CI.
3. Recovery A do residual 00:45Z pelo runbook atual (a limpeza só vale para sessões
   novas).
4. Primeiro pacote: ranks 3–5, com um slot reserva. Critério: três sessões
   encadeadas sem intervenção, cada uma com limpeza `CLEARED` e o lote `RESUMABLE`
   no rank seguinte.
5. Ranks 6–23 em pacotes de 6–7, com 1–2 slots reserva.
6. Reutilização de VM (desenho B) no modo operacional, com workload, ledger e perfil
   S41/S42 próprios, sem tocar a C1.

Escolher B no lugar de A2 é decisão científica do responsável: só se justifica se a
economia de ≈1–1,5 h e de boots valer uma C1-v3 com reexecução dos ranks 1–2.

## 8. Limitações

Um só documento completo sustenta o custo por agente; a taxa de falha de boot vem de
4 boots. O calendário de C é observado em um dia; o de A2 é estimado. A aceitação,
pelo GCE, da limpeza antes da expiração e o encadeamento de slots ainda não foram
observados ao vivo. Esta avaliação não autoriza sessão, pacote, Recovery A nem
mudança de governança.
