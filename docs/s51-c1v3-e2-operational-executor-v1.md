# S51-B C1-v3 — E2 operacional: decisão, executor de sessão e campanhas (v1)

**Status: IMPLEMENTADO E TESTADO OFFLINE; publicado em `a97d0c8` (Quality
`43603656183` success, 14/11/2026); nenhuma sessão LIVE.**

Esta entrega completa a parte operacional da E2. Ela continua sem autorizar
inferência, operação GCP, despesa, Q-v2, P·r1 ou A08-iso.

Vínculos:

- [pré-registro E1](s51-c1v3-preregistration-e1-v1.md), seções 7, 8, 14 e 18;
- [ADR-052](15-decisions.md#adr-052--produtor-c1-v3-em-pacote-próprio-com-fases-a06a08-e-variantes-de-validação);
- núcleo E2 em `00f88f5`;
- [E3](s51-c1v3-e3-vf-regression-v1.md) em `b5ade8c`.

## 1. Componentes

Todos ficam em `extensions/s51_b_c1v3/`. O F (`s51_b_c1_diagnostic`) é importado e
nunca modificado.

| Módulo | Papel | Reaproveitado |
| --- | --- | --- |
| `decision.py` | Decisão humana por fase (`A06`, `A08`, `A08_ISO`), derivada das evidências e vinculada por hash | F `RETENTION`, `batch_binding`, `Registry`; `phases`, `prompts`, `validation` |
| `session.py` | Uma sessão de até 3 itens independentes de uma fase | S41 `supervised_run`; o controle C1 S42/S43 via `DiagnosticControl` do F; F `DiagnosticInputs`/`DiagnosticWorkload` e `_send` (uma transmissão, retenção privada, desfecho pelo parser C1-v2, isto é, o veredito P); `LiveExecutor` S49 com preflight exato; `verify_gcp_runtime` |
| `campaign.py` | Montagem de campanha a partir de uma leitura administrativa, prontidão (dry-run) e execução das vagas em ordem | Padrão ADR-050 do pacote C1 e da campanha F: `assembly`, `Window`, `Budget`, `safety`, `session_cleanup`, `build_lease` |
| `driver.py` | Entrypoint versionado `python -m s51_b_c1v3.driver` (prontidão por padrão; LIVE só com `--execute-live`) | Igual ao driver F |

O que foi reproduzido, e não importado, é só o que liga o F à sua própria autorização:

- o gate do dossiê (decisão C1-v3, hash do E1, assinatura C1-v3);
- a reconstrução da requisição (`decision.rebuild`);
- o propósito da aprovação S41;
- a linha de referência lógica;
- o nome do entrypoint.

## 2. Decisão C1-v3

**Vínculos:** E1 (`dcd3087d…`), assinatura do produtor C1-v3, produtor C1-v2
(`3e823d85…`), E23, lote C1-v2 selado, autorização GCP e especificação do preflight
exato.

**Conteúdo:**

- população (P13 ou P7);
- itens com chave, rank, prompt, `request_sha256`, `upstream_sha256`, variantes e
  tokens exatos;
- grupos de até 3, em ordem de execução;
- 1 envio por item, zero retry, zero fallback;
- retenção privada e diretório de registry próprio.

**Derivação, nunca digitação:**

- **`A06`:** as 13 requisições H1 com o A05 selado da C1-v2.
- **`A08_ISO`:** as 7 requisições H3 sobre o A06 selado da C1-v2.
- **`A08`:** o passo offline sobre as respostas retidas pelo registry da fase A06. As
  quatro variantes produzem `plan_a08` (pares distintos por documento e hash, na ordem
  variante → rank). A fase exige:
  - toda a fase A06 tentada (`C1V3_A06_PHASE_NOT_FINISHED` se algum item não foi
    reivindicado);
  - plano `READY` (≤ 39 pares, ≤ 3 por documento);
  - **teto derivado**: ≤ 2 pares por documento e 13 + pares ≤ 52. Qualquer excesso
    indica invariante quebrado e para a fase (`C1V3_DERIVED_CEILING_DIVERGENCE`).

**Validação:** `validate` recalcula tudo e recusa qualquer divergência. Os casos são:
expirada, revogada, população diferente, E1, produtor, lote ou preflight alterados,
itens, grupos ou tokens diferentes.

## 3. Requisições acima dos limites

- **Quando:** antes de qualquer claim. Para cada requisição, mede-se o número exato de
  tokens de entrada e de caracteres das mensagens.
- **Limites:** 4.096 tokens; 16.000 caracteres (orçamento S49).
- **Par A08 acima do limite:**
  - não entra em nenhum grupo e nunca é reivindicado;
  - fica em `blocked`, com status `A08_BLOCKED_INPUT_LIMIT`, tokens, caracteres, limite
    violado, documento e variantes;
  - nada é compactado, truncado, resumido ou removido;
  - o resultado A06 e a rastreabilidade ficam intactos.
- **A06 ou A08-iso acima do limite:** a decisão inteira é recusada
  (`C1V3_A06_INPUT_LIMIT`, `C1V3_A08_ISO_INPUT_LIMIT`), porque o E1 não prevê requisição
  parcial nessas fases.

**Elegibilidade (E1, seção 8):** pares cortados por orçamento aprovado (`--max-pairs`)
ficam em `not_evaluated` (`A08_NOT_EVALUATED_BUDGET`). Toda variante com par bloqueado
ou não avaliado vai para `ineligible_variants`.

**Leitura do bloqueio:** é um desfecho operacional (nenhuma resposta obtida; classe 0
do E1, "par não executado"), nunca uma rejeição científica. Isso aplica a regra 0 do E1;
**não há incompatibilidade material com o pré-registro**.

## 4. Executor de sessão

Para cada item, em ordem:

1. Reconstrução da requisição e conferência do hash e do upstream.
2. Preflight exato, que deve coincidir com os tokens da decisão.
3. Reserva da sessão (≤ 3 chamadas; tokens ≤ teto da autorização GCP).
4. Observação remota antes do claim (exceto no primeiro item).
5. Checagem do runtime GCP.
6. Claim exclusivo.
7. Marca de transporte.
8. Uma transmissão.
9. Retenção privada (0600, escrita única) da resposta bruta, usage, duração e hash.
10. Desfecho pelo parser C1-v2 (veredito P).

Estados:

- **Falha antes do claim:** a sessão para e o item fica `NOT_CLAIMED`.
- **Falha de transporte:** só aquele item é consumido (`OPERATIONAL_ERROR`) e a sessão
  para.
- **`CLAIMED`, `UNCERTAIN` e `RESPONSE_RETAINED` sem desfecho:** ficam consumidos e
  valem como `FALHA_OPERACIONAL` no passo offline.
- **Retry:** nenhum item reivindicado é reenviado.
- **Encerramento:** scheduling, watchdog, STOP, `TERMINATED` e limpeza do scheduling
  próprio seguem o controle C1 existente.

S42 exige três slots de chamada. Um grupo menor repete o último documento, como o
controle C1 faz com A05/A06/A08 de um documento.

## 5. Campanhas

**Montagem:**

- uma vaga por grupo pendente, mais uma reserva opcional;
- a reserva só é usada para repetir um grupo abortado antes do primeiro claim (no
  máximo uma vez por grupo, se aprovada);
- até 3 itens por sessão.

**Continuação de grupo interrompido** (`session.pending_selection`, a partir do produtor
`9eabc416…`). A sessão seleciona o primeiro grupo da decisão que ainda tem itens nunca
reivindicados e envia **somente** esses itens, na ordem da decisão. Assim, uma campanha
nova continua um grupo interrompido depois de algum claim, como permite o E1 (seção 14).
Regras:

- grupos, ordem e requisições vêm da decisão e não mudam;
- item reivindicado, em qualquer estado, nunca é selecionado de novo (zero retry); o
  registry e o ledger também recusam o segundo claim e o segundo débito;
- grupo com todos os itens reivindicados nunca é reaberto;
- dentro de uma campanha o comportamento é o anterior: uma sessão que termina com
  claims parciais para a campanha para revisão;
- o `Registry` do F não foi alterado; a seleção fica só no pacote C1-v3.

Antes dessa correção (produtor `b7f6c0c1…`, campanhas `a06-v1`, `a06-v2` e `a06-v3`), um
grupo com qualquer claim era pulado por inteiro (`C1V3_GROUP_NOT_PENDING`); por isso o
r22 ficou sem execução depois do erro operacional do r21. As decisões e campanhas
históricas continuam vinculadas à assinatura antiga e reproduzíveis em `18da076`.

**Prontidão:** `assemble_campaign` termina com a prontidão (dry-run), que reabre cada
vaga como o driver. `python -m s51_b_c1v3.driver` sem `--execute-live` repete essa
prontidão de forma independente, sem nuvem.

**Ordem das fases:** A06 → passo offline → decisão A08 → campanha A08. A08-iso tem
decisão e campanha próprias.

## 5a. Escopo de execução e ledger agregado

A [proposta de escopo](s51-c1v3-execution-scope-proposal-v1.md) e `scope.py` acrescentam
um escopo único da condição, com estes tetos (E1):

- 85 chamadas no total: A06 13, A08 39, A08-iso 7, r2 26;
- 36 vagas;
- 435.200 tokens;
- fases autorizadas explícitas e vagas autorizadas (`authorized_slots` ≤ 36).

Funcionamento:

- **Decisões:** cada decisão de fase guarda o hash do escopo.
- **Sessão:** antes de cada claim, a sessão debita o item no ledger agregado, sob
  `flock` exclusivo. O débito nunca é estornado e não pode ser repetido.
- **Campanha:** a campanha reserva todas as suas vagas no escopo, até `authorized_slots`.
- **Auditoria:** `reconcile` separa débito, claim, transporte, resposta retida e
  desfecho, sem tratar débito como inferência. Transporte iniciado sem resposta retida
  é `remote_execution` = `UNKNOWN`, nunca "não executado".
- **Emissão:** `python -m s51_b_c1v3.scope` (com `--dry-run` só pré-visualiza) deriva as
  contagens anteriores dos registros selados.

## 6. Testes offline

| Arquivo | Testes |
| --- | --- |
| `tests/test_s51_c1v3_operational.py` | 13 |
| `tests/test_s51_c1v3_scope.py` | 10 |
| `tests/test_s51_c1v3_selection.py` | 6 |
| `tests/test_s51_c1v3.py` | 37 |

Todos aprovados.

Entradas: lote C1-v2 sintético autoral, fronteiras GCP falsas da C1/F e trabalhador
HTTP sintético. Guarda, contadores, registry e o ciclo S41/S42/S43 são reais.

Cobertura:

- as duas fases e o A08-iso de ponta a ponta, com um envio por item, na ordem dos
  grupos;
- continuação de grupo interrompido: grupo inteiro pendente, grupo parcial (só o item
  nunca reivindicado), grupo consumido nunca reaberto, recusa de novo claim/débito,
  interrupção antes e depois do claim e concorrência (um único vencedor);
- grupo curto (3 + 1): o preenchimento dos slots S42 não gera envio, claim, resposta,
  token ou item a mais; as sessões registram 3 e 1 chamadas;
- retenção 0600 e hash do desfecho;
- um START/STOP e uma limpeza de scheduling por sessão;
- lote C1-v2 byte a byte intacto;
- pares A08 deduplicados a partir das respostas retidas;
- requisições A08 acima do limite bloqueadas antes do claim (o registry A08 nem é
  criado), com tamanho exato da requisição integral, upstream A06 intacto e variantes
  inelegíveis;
- corte por orçamento;
- A06/A08-iso acima do limite recusados;
- fase A08 recusada sem A06 concluída e na divergência do teto derivado;
- decisões inválidas, expiradas, revogadas ou adulteradas recusadas, inclusive E1
  alterado;
- aborto antes do claim repetido só se aprovado;
- falha de transporte consome só o item, sem retry;
- contagem de tokens alterada recusa a campanha antes de qualquer mutação;
- estados interrompidos (`CLAIMED`, `UNCERTAIN`, `RESPONSE_RETAINED`) contam como falha
  operacional, e o r1 fica incompleto;
- prontidão do driver sem START; entrypoint versionado exigido;
- assinaturas C1-v2 (`3e823d85…`), sessão C1 (`4ace3c45…`) e F (`db2b775a…`)
  inalteradas.

## 7. Prontidão e pendências

**O que existe:** o software está pronto para uma futura campanha. Nada foi executado
e nenhuma decisão real foi emitida.

**O que falta, antes de qualquer LIVE, cada item com autorização própria:**

1. Decisão C1-v3 real (fase A06), com escopo, tetos, retenção e validade (E1, seção
   18, item 4).
2. Orçamento.
3. Por fase:
   - leitura administrativa;
   - montagem;
   - prontidão;
   - decisão de execução;
   - autorização S43 e limpeza.
4. O Q-v2 estágio A selado antes da fase A06 (E1, seção 7.1). Isso é o E4.

## 8. Limitações

- **Tokens nos testes:** vêm de um preflight fixo. As contagens reais vêm do
  `LlamaCppTokenCounter` local, já usado no E2/E3.
- **Respostas nos testes:** são autorais. Nenhum teste comprova o comportamento do
  modelo.
- **A08 sobre o A06 real:** o tamanho real das requisições A08 da P·r1 depende das
  respostas A06 reais. O bloqueio por tamanho pode tornar variantes inelegíveis; isso é
  resultado operacional a relatar, não a contornar.
