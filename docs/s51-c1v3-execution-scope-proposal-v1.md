# S51-B C1-v3 — proposta de escopo de execução (v1)

**Status: PROPOSTA.** Nenhum escopo real foi emitido. Não há autorização GCP nova,
operação na nuvem nem inferência.

Implementação offline em `extensions/s51_b_c1v3/scope.py`. Fontes de verdade:

- o [pré-registro E1](s51-c1v3-preregistration-e1-v1.md), seção 18;
- a [ADR-052](15-decisions.md#adr-052--produtor-c1-v3-em-pacote-próprio-com-fases-a06a08-e-variantes-de-validação),
  item 8.

## 1. Alcance do teto anterior de 69 tentativas

O que os contratos internos permitem verificar:

- **Onde o 69 vive:** `max_attempts_aggregated` da autorização GCP v2 de escopo
  (`S51-C1-E23-GCP-EXECUTION-SCOPE-…-V1`, propósito
  `S51_PROTOCOL_A_EXPLORATORY_GCP_PRIVATE`). O esquema C1 o limita a 69 (23 documentos
  × 3 agentes).
- **Onde é aplicado:** só pelo ledger de lote da C1 (`BatchAttemptLedger`,
  `1 ≤ max_attempts ≤ 69`). Ninguém soma tentativas de fora desse ledger.
- **F3:** usou a mesma autorização com registry próprio. Suas 12 tentativas nunca
  entraram no ledger da C1.

**Reconciliação histórica** (contadores distintos, não somáveis no mesmo ledger):

| Contador | Valor | Onde está registrado |
| --- | --- | --- |
| Tentativas da C1-v2 no `BatchAttemptLedger` | 43 | Ledger de lote da C1 |
| Teto técnico desse ledger | 69 | Esquema e ledger C1 |
| Tentativas F3 | 12 | Registry próprio do F, **fora** do `BatchAttemptLedger` |
| Tentativas históricas realizadas sob a mesma autorização GCP | 55 | Soma dos dois registros acima; não é o consumo do ledger |

**Alcance técnico × alcance administrativo:**

- **Técnico:** o contador que aplica o 69 cobre só o ledger da C1. Nele restam 26 de 69.
- **Administrativo:** a autorização GCP v2 tem propósito genérico do Protocolo A e
  registra os direitos de transmissão do E23. O código não permite afirmar se o seu
  69 era também um teto de governança para outras campanhas.
- **Consequência:** o fato de o código só limitar a C1 **não** autoriza novas campanhas
  além desse número. A C1-v3 exige uma **autorização adicional explícita** (seção 5),
  que aprova o volume próprio sem reinterpretar nem reiniciar o teto anterior.

O registro anterior fica **preservado sem alteração**. O escopo C1-v3 o cita como
antecessor (`PRESERVED_NOT_RESET`, com 43, 69, 12 e 55 separados).

Como o esquema C1 não admite mais de 69 e o código C1 não pode mudar (assinatura
selada), o teto da C1-v3 fica no **escopo C1-v3**, com ledger agregado próprio.

## 2. Escopo C1-v3

**Vínculos** (conferidos a cada uso; qualquer divergência recusa):

| Vínculo | Valor |
| --- | --- |
| Pré-registro | E1 `dcd3087d…` |
| ADR | ADR-052 |
| Produtor C1-v3 | Assinatura atual, recalculada (`binding.implementation`) |
| Produtor C1-v2 | `3e823d85…` |
| Corpus | E23 `67009260…` |
| Populações | P13 e P7 |
| Q-v2 estágio A | Selo `442e8678…` e inventário `d136c7ff…` (hash de arquivo) |
| Autorização GCP | v2 por hash: projeto, VM, runtime e modelo já aprovados; válida até 06/01/2027 |
| Retenção | 0600, escrita única, nada no lado remoto, fora do Git |
| Retry / fallback | 0 / falso |

**Tetos (E1, seção 18), que nunca são redistribuídos:**

| Teto | Valor |
| --- | --- |
| Chamadas no total | 85 |
| A06 | 13 |
| A08 | 39 |
| A08-iso | 7 |
| r2 | 26 |
| Vagas de sessão, reservas incluídas | 36 |
| Tokens reservados | 435.200 |

A R·r2 está fora do teto e exigiria autorização adicional. Cada fase continua precisando
da própria decisão.

## 3. Contabilidade agregada (implementada offline)

Mínimo necessário, reaproveitando o registry e o armazenamento existentes:

1. **Cobrança antes do claim.** Cada item é cobrado no ledger do escopo antes do claim
   no registry da fase. A cobrança grava a fase, a chave, o `request_sha256`, os tokens
   exatos, a sessão e o instante.
2. **Soma entre fases.** O saldo é a soma de A06, A08, A08-iso e r2 ligados ao mesmo
   escopo, reconstruída dos arquivos selados.
3. **Conferência atômica.** Sob `flock` exclusivo, o ledger confere o total, o subteto da
   fase e os tokens, e só então grava. Duas sessões nunca gastam a mesma última chamada.
4. **Recusas antes de qualquer envio:** `C1V3_SCOPE_CALLS_EXHAUSTED`,
   `C1V3_SCOPE_PHASE_EXHAUSTED` e `C1V3_SCOPE_TOKENS_EXHAUSTED`.
5. **Sem liberação.** A cobrança nunca é estornada: claim falho depois da cobrança,
   transporte incerto e item interrompido continuam consumidos. A segunda cobrança do
   mesmo item é recusada (`C1V3_SCOPE_ITEM_ALREADY_CHARGED`), o que mantém o zero retry.
6. **Vagas.** A montagem de cada campanha reserva todas as suas vagas, inclusive a
   reserva, contra o menor valor entre `authorized_slots` do escopo e o limite de 36.
   Com a autorização inicial só da A06, `authorized_slots` = 6 (cinco grupos e uma
   reserva).
7. **Auditoria** (`reconcile`). Para cada item debitado, o relatório distingue:
   - débito no escopo;
   - claim no registry;
   - transporte iniciado;
   - resposta retida;
   - desfecho.

   Cada linha traz também `remote_execution`, a execução remota conhecida:

   | `remote_execution` | Evidência | Leitura |
   | --- | --- | --- |
   | `NOT_SENT` | sem marca de transporte | nada saiu do processo; inferência não executada |
   | `UNKNOWN` | transporte iniciado, sem resposta retida | o modelo pode ter executado; **desfecho remoto desconhecido** |
   | `RESPONSE_RETAINED` | resposta retida | inferência executada |

   Os estados possíveis são `CHARGED_NOT_CLAIMED`, `CLAIMED_NO_TRANSPORT`, `UNCERTAIN`,
   `RESPONSE_RETAINED_NO_OUTCOME`, `OPERATIONAL_ERROR_NOT_SENT`,
   `OPERATIONAL_ERROR_REMOTE_UNKNOWN` e `SENT_<desfecho>`. Um erro operacional depois do
   início do transporte (por exemplo, perda da conexão) é
   `OPERATIONAL_ERROR_REMOTE_UNKNOWN`, nunca "não executado".

   O resumo separa `charged`, `claimed`, `transport_started`,
   `inferences_with_retained_response`, `not_sent`, `remote_outcome_unknown` e
   `outcome_not_recorded`. Só `RESPONSE_RETAINED` conta como inferência executada
   conhecida, só `NOT_SENT` como não executada, e `UNKNOWN` não entra em nenhuma das
   duas. Claims sem débito aparecem como anomalia. Nada é devolvido ao saldo
   (`refunds` = 0) e nada se torna reenviável, qualquer que seja o estado.
8. **Fases autorizadas.** O escopo lista as fases aprovadas. Cobrar uma fase ainda não
   autorizada é recusado (`C1V3_SCOPE_PHASE_NOT_AUTHORIZED`), e a decisão dessa fase
   também.
9. **Integridade:**
   - **concorrência:** `flock` exclusivo em torno de conferência e escrita (teste com 6
     processos `spawn` disputando a última chamada; só um vence);
   - **interrupção:** a cobrança é um arquivo selado de escrita única, gravado antes do
     claim;
   - **adulteração:** qualquer arquivo alterado recusa a leitura do ledger.
10. **Vínculos das decisões.** Cada decisão de fase guarda o hash do escopo e é recusada
   se passar do subteto da fase (`C1V3_DECISION_OUTSIDE_SCOPE`) ou expirar depois do
   escopo.

## 4. Orçamento (não aprovado)

A tarifa de USD 0,268/h é **histórica**, não confirmada como atual. Os tetos de tokens e
chamadas **não são** limite automático de faturamento.

**Fase A06:**

| Nível | Chamadas | Sessões | VM | Tokens | USD |
| --- | --- | --- | --- | --- | --- |
| Esperado | 13 | 5 | ≈ 55 min | 29.676 de entrada + saída efetiva | ≈ 0,25 |
| Pior caso histórico | 13 | 6 (reserva) | ≈ 75 min | 42.988 reservados | ≈ 0,34 |
| Pior caso contratual | 13 | 6 | ≈ 5 h (6 × 50 min) | 42.988 | ≈ 1,34 |

**Condição C1-v3 inteira** (E1, seção 18):

| Nível | Chamadas | Sessões | VM | Tokens | USD |
| --- | --- | --- | --- | --- | --- |
| Esperado | ≈ 62 | ≈ 24 | ≈ 4,4 h | ≈ 186 mil | ≈ 1,2 |
| Pior caso histórico | 85 | 36 | ≈ 7,5 h | 435.200 | ≈ 2,0 |
| Pior caso contratual | 85 | 36 | ≈ 30 h (36 × 50 min) | 435.200 | ≈ 8,0 |

**O que efetivamente interrompe:**

- por sessão: `terminationTime`/STOP do GCE, watchdog local independente e prazo S41;
- vagas finitas por campanha, contadas no escopo;
- preflight exato antes de cada chamada;
- teto de chamadas e tokens conferido no claim, por fase e no total;
- zero retry.

**Limitações:**

- não há medição nem corte de cobrança;
- o custo de VM depende do tempo real até o STOP;
- a tarifa pode ter mudado;
- o pior caso contratual supõe que todas as vagas vão até o `terminationTime`.

## 5. Instrumento de autorização adicional da C1-v3 (para aprovação posterior)

O escopo **é** o instrumento. É emitido como `HUMAN_DECISION` em `data/` e só depois de
aprovado. Campos:

| Item | Conteúdo |
| --- | --- |
| Relação com a autorização GCP v2 | `gcp_relation` cita a v2 por referência e hash, e não a consome nem a reinterpreta |
| Reutilizado da v2 | Direitos de transmissão do E23; projeto, VM, firewall e destino; identidade do runtime; identidade do modelo; limites por sessão (3 chamadas, 98.304 tokens); retenção |
| Não reutilizado | Tentativas e tokens do ledger de lote da C1 |
| Volume adicional aprovado | 85 chamadas (A06 13, A08 39, A08-iso 7, r2 26), 36 vagas, 435.200 tokens |
| Orçamento | Teto declarado em USD, com tarifa histórica identificada como não confirmada e `billing_cutoff` = falso |
| Validade | `received_at` ≤ uso < `expires_at` ≤ validade da v2 (06/01/2027) |
| Encerramento e controle | `terminationTime`/STOP do GCE, watchdog local, prazo S41, vagas finitas, preflight exato, ledger agregado, zero retry |
| Fases e vagas | `authorized_phases` = `["A06"]` e `authorized_slots` = 6; A08, A08-iso e r2 entram por emenda própria |

**Se a v2 não puder ser reutilizada:** se a revisão humana concluir que o 69 da v2 era
um teto administrativo global, ou que o seu propósito não cobre a C1-v3, a proposta
passa a ser uma **nova autorização GCP v2 para a C1-v3**, com os mesmos direitos e
identidades. O seu campo de 69 vale só para o ledger C1, e o volume de 85 continua
aprovado no escopo. Nesse caso, a v2 atual não é declarada suficiente.

**Emendas.** Habilitar A08, A08-iso ou r2 exige um escopo novo (`reference` própria),
emitido depois de autorização humana, com o **mesmo `ledger_directory`**. O saldo
continua sendo a soma de todos os débitos já gravados; nunca é reiniciado. Hoje essa
continuidade do diretório é conferida na revisão humana, não pelo código.

**Emissão** (somente depois da aprovação). O comando lê os registros selados e deriva
as contagens anteriores (43 tentativas no ledger C1, teto 69, 12 do F3, 55 no total);
nada é digitado à mão. Com `--dry-run`, só mostra o escopo e não grava nada:

```bash
PYTHONPATH=src:extensions:experimental python -m s51_b_c1v3.scope [--dry-run] \
  --corpus <E23 congelado> --corpus-sha256 <hash lógico do E23> \
  --c1-batch <lote C1-v2> --c1-ledger <ledger C1-v2> \
  --gcp-authorization <autorização GCP v2> --f-authorization <autorização F> \
  --stage-a <estágio A selado> --ledger data/<ledger novo do escopo> \
  --authorized-phases A06 --authorized-slots 6 --budget-usd <teto declarado> \
  --expires-at <≤ 2027-01-06T16:15:56Z> --approved-by <responsável> \
  --reference <referência> --provenance <origem da aprovação> --output data/<arquivo novo>
```

O arquivo de saída precisa ser novo. O comando não contata nuvem, não monta campanha e
não autoriza geração. A pré-visualização de 15/11 sobre os registros reais reproduziu
43/69/12/55 e não gravou arquivos.

## 6. Pendências antes de emitir a autorização efetiva

1. Revisão humana do alcance administrativo do 69 (seção 1) e escolha entre reutilizar a
   v2 ou emitir uma nova (seção 5).
2. Aprovação do instrumento: escopo C1-v3 com `authorized_phases` = `["A06"]`,
   `authorized_slots` = 6, orçamento declarado e validade.
3. Publicação desta implementação, com CI verde. A assinatura do produtor C1-v3 inclui
   `scope.py` e as alterações de decisão, sessão e campanha. Decisões futuras ficam
   vinculadas a ela.
4. Em seguida, a sequência da [proposta A06](s51-c1v3-e5-a06-decision-proposal-v1.md).
