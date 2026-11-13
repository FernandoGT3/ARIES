# S51-B C1-v2 — diagnóstico F: executor F1 (v1)

**Status: IMPLEMENTADO E VALIDADO em 13/11/2026 (commit `05d89c4`, CI verde na segunda
tentativa); NÃO EXECUTADO LIVE.** O F1 não usou VM, inferência, leitura ou mutação GCP.
A preparação administrativa do F2 foi concluída à parte, com autorizações próprias. O F3
foi executado e o F4 analisou as respostas retidas em 13/11/2026:
[resultados](s51-b-c1-c1v2-f4-diagnosis-results-v1.md).
Decisão registrada na [ADR-051](15-decisions.md#adr-051--executor-diagnóstico-f-em-pacote-separado-com-envio-único-por-item).

## 1. Objetivo e limites

O F reenvia uma única vez cada requisição selada que falhou na C1-v2. São as 12
reconstruídas no [F0](s51-b-c1-c1v2-f0-request-reconstruction-v1.md). A resposta bruta
é guardada localmente para que a causa exata seja obtida offline no F4.

O que o F não é:

- não é uma condição nova;
- não é retry da C1-v2, que continua [encerrada](s51-b-c1-c1v2-closure-v1.md);
- não reabre a revisão Q.

Nenhum rank selado é reexecutado no lote. Os resultados são diagnósticos e ficam fora
dos denominadores da C1-v2 (`results_scope`).

Alcance do que o F pode mostrar:

- **Mostra** se a mesma requisição falha da mesma forma uma vez e qual é a causa exata
  na resposta nova.
- **Não recupera** a resposta original, que a C1 não guardou. As requisições usam
  temperatura 0 e seed 37 (F0 §3), então é plausível que a resposta nova repita a
  original. Essa igualdade, porém, não pode ser verificada diretamente. O F4 pode
  comparar o `usage` novo com as observações de desempenho seladas no
  `scientific-receipt.json` de cada sessão C1; igualdade de tokens é indício, não prova.
- **Não estima** taxa de falha: há uma amostra por item.
- **Não diz** nada sobre os A06 válidos que voltaram vazios, principal achado do Q. Esse
  tema fica para a C1-v3.

## 2. Separação e reprodutibilidade

Duas assinaturas de software da C1 cobrem pacotes inteiros:

- **Produtor C1-v2:** `s51_b_c1.runner.runner_implementation()` calcula o hash de todos
  os `.py` de `extensions/s51_b_c1/` e de arquivos do S49, S37 e S43-M. O resultado é
  `3e823d85…`.
- **Assinatura de sessão:** `s51_b_c1_operational.driver.implementation()` calcula o
  hash de todos os `.py` de `extensions/s51_b_c1_operational/`. Os dossiês das sessões
  C1 gravam esse hash e o conferem a cada gate (`C1_SOFTWARE_CHANGED`).

Por isso o F fica em pacote próprio, `extensions/s51_b_c1_diagnostic/`. Ele importa
e reutiliza esses módulos sem alterar nenhum arquivo. Um teste confirma que nenhuma das
duas assinaturas inclui arquivos do F e que o produtor continua igual.

**Correção do F0 §7.** O F0 indicava `extensions/s51_b_c1_operational/` como local do
módulo, por ficar fora de `runner_implementation()`. Isso vale para o produtor, mas não
para a assinatura de sessão: o módulo ali mudaria o hash gravado nas sessões seladas.
O F0 §7 recebeu nota apontando para esta seção.

Vínculos verificados:

- **Assinatura do F.** `binding.implementation()` reúne o software base, o produtor,
  S41, S42, S43, o código operacional da C1 e o próprio F. É conferida a cada gate
  (`F_SOFTWARE_CHANGED`).
- **Produtor exigido.** A autorização diagnóstica grava `producer_sha256`, e toda
  reabertura exige que seja o atual (`F_PRODUCER_CHANGED`).
- **Lote C1 somente leitura.** O lote e o ledger da C1-v2 são lidos só pela reabertura
  canônica (`reopen_gcp_live_resumable`). O vínculo `c1_batch` (estado `COMPLETE`, 23
  documentos, hash do manifesto e do último checkpoint) é conferido na autorização, na
  montagem e antes de cada claim (`F_C1_BATCH_CHANGED`). Os testes confirmam que lote e
  ledger ficam idênticos byte a byte.
- **Requisição idêntica.** Cada requisição é reconstruída como no F0 (`rebuild`), com as
  saídas anteriores seladas, e precisa ter o `request_sha256` selado
  (`F_REQUEST_REBUILD_MISMATCH`). O F nunca monta uma requisição nova.

## 3. O que é reutilizado

| Peça | Origem, sem alteração | Uso no F |
| --- | --- | --- |
| Supervisão | S41 `workflow.run` | claim da decisão de execução, guard, recibos, fechamento |
| Controle de sessão | `DocumentControl` (S42/S43) | scheduling, lease do watchdog, túnel SSH/IAP, observação, STOP; só `load_plan` devolve os 3 documentos do grupo |
| Evidência e limpeza | `session_evidence`, `cleanup_scheduling`, `wait_operations_settled`, `wait_until`, `failure_code` | iguais aos pacotes |
| Execução | S49 `LiveExecutor` com preflight exato | no máximo 3 chamadas e 98.304 tokens por sessão, herdados da autorização GCP da C1-v2 como nos pacotes (o F0 §7 citava 60.000 por engano) |
| Runtime | `verify_gcp_runtime` | sonda completa antes do primeiro claim; identidade do processo conferida antes de cada envio |
| Protocolo | `c1v2_protocol.request` e `.parse`, `s49.protocol.http_payload` | requisição selada e parser canônico |
| Montagem | `Environment`, `Window`, `Budget`, `_validate_parameters`, constantes do pacote | mesmos parâmetros e validação do ADR-050 |
| Decisão por sessão | esquema `s51-protocol-a-c1-gcp-execution-authorization-v2` | validado por `validate_gcp_execution_authorization`, sem mudança |

Código novo, cerca de 1.900 linhas com docstrings, em seis módulos:

- `binding.py`: assinatura de software e entrypoint versionado.
- `authorization.py`: derivação dos itens, reconstrução, decisão diagnóstica e CLI.
- `registry.py`: claims por item, desfechos e retenção.
- `session.py`: entradas, controle, carga de trabalho e sessão.
- `campaign.py`: montagem, reabertura, execução em ordem e prontidão.
- `driver.py`: CLI de prontidão e de execução.

A montagem por vaga (cerca de 200 linhas) reproduz a do `assemble_pack`, que está
embutida no laço e presa ao lote da C1; extraí-la mudaria a assinatura de sessão.

## 4. Autorização diagnóstica

Esquema: `s51-c1v2-f-diagnostic-authorization-v1`, do tipo `HUMAN_DECISION`.

Os itens nunca são digitados à mão. `python -m s51_b_c1_diagnostic.authorization`
reabre o lote selado, deriva a lista e reconstrói cada requisição. Em seguida conta os
tokens exatos com o tokenizador real e grava a decisão com o nome e a proveniência de
quem a toma. É a lição do RCA da S49 v13 sobre recibos emitidos à mão.

Conteúdo da decisão:

- **`items`**: exatamente as falhas seladas (`INVALID_RESPONSE` ou `OPERATIONAL_ERROR`),
  em ordem de rank. Cada item traz chave `rNN-Axx`, documento, motivo selado,
  `request_sha256`, `prompt_tokens` e `output_reserve_tokens` exatos. Um item a mais, a
  menos ou alterado é recusado (`F_ITEMS_MISMATCH`).
- **`groups`**: partição dos itens em grupos de exatamente 3 (`F_GROUPS_INVALID`). O
  S42 supervisiona 3 entradas por sessão (`INPUT_COUNT`), e S41 e S49 admitem no máximo
  3 chamadas. A proposta é 4 × 3:
  - `r02-A05, r04-A06, r10-A06`
  - `r20-A06, r21-A06, r22-A06`
  - `r23-A06, r06-A08, r08-A08`
  - `r11-A08, r12-A08, r15-A08`
- **Limites**: `max_sends_per_item = 1`, `retry = 0`, sem fallback, e
  `max_total_tokens` igual à soma exata dos itens.
- **`retention`**: resposta bruta, `usage` e duração guardados localmente (privado,
  exclusivo, 0600, fora do Git); nada guardado no lado remoto, onde vale o
  `GCP_RETENTION` da C1. Assinar a decisão é aceitar essa retenção; a v1 não tem
  variante sem retenção.
- **`registry_directory`**: o registro compartilhado por todas as campanhas desta
  decisão.
- **Validade**: nunca posterior à autorização GCP de processamento (até 06/01/2027) e
  com referência própria.

A decisão diagnóstica não autoriza sessão nenhuma. Cada sessão ainda exige a decisão de
execução v2 emitida pela montagem da campanha.

## 5. Registro por item

O registro fica em `registry_directory`, dentro do `data/` privado. Todo arquivo é
escrito uma vez, de forma exclusiva, com permissão 0600:

- `items/<chave>/claim.json`: criado ao reivindicar o item, antes do transporte. A
  criação do diretório é o claim atômico, e um segundo claim falha
  (`F_ITEM_ALREADY_CLAIMED`). O claim confere o hash autorizado
  (`F_REQUEST_NOT_AUTHORIZED`), a contagem exata de tokens (`F_TOKEN_COUNT_CHANGED`) e o
  orçamento agregado (`F_TOKEN_BUDGET_EXCEEDED`).
- `transport.json`: marcado antes do envio.
- `response.json`: a resposta bruta (`final`), o `usage`, a duração e o hash da
  requisição. O S49 só devolve `final`; não existe raciocínio a guardar.
- `outcome.json`: `SUCCEEDED`, `INVALID_RESPONSE` ou `OPERATIONAL_ERROR`, com o motivo
  e o hash da resposta.
- `sessions/<id>.json`: o fechamento de cada sessão, com o estado do shutdown. O F4 só
  admite itens de sessões encerradas `TERMINATED`.

Estados possíveis de um item, cada um indicando onde uma interrupção parou:

- `NOT_CLAIMED`: nada aconteceu;
- `CLAIMED`: claim sem marca de transporte;
- `UNCERTAIN`: transporte marcado, sem resposta; pode ou não ter chegado ao modelo;
- `RESPONSE_RETAINED`: resposta guardada, desfecho não gravado; o parser pode ser
  reaplicado offline;
- o desfecho gravado.

Todo estado depois de `NOT_CLAIMED` consome o item: ele nunca é reenviado, e o grupo
deixa de estar pendente. Uma campanha nova não reaproveita itens restantes de um grupo
parcialmente consumido; isso exige nova decisão diagnóstica.

## 6. Sessão

Antes de qualquer mutação, e de novo antes do claim do S41, o F confere:

- o lote C1 inalterado;
- nenhum item do grupo reivindicado;
- cada requisição reconstruída com o hash autorizado;
- a contagem exata de tokens igual à autorizada.

Depois disso o fluxo é o de um documento C1:

1. scheduling protegido;
2. intenção de execução;
3. S41;
4. evidência do túnel;
5. observação;
6. sonda completa de runtime;
7. os 3 itens em sequência.

Para cada item: reconstrução, preflight exato, reserva da sessão, observação remota
(a partir do segundo), identidade do runtime, claim, marca de transporte, envio,
`verify_generation`, retenção e parser canônico.

Diferenças em relação à C1, todas para não gastar item:

- **Itens independentes.** Uma resposta inválida não interrompe a sessão; o item
  seguinte é enviado.
- **Falha remota antes do claim.** Se a observação remota falhar antes do claim de um
  item, a sessão para ali e o item fica `NOT_CLAIMED`. Na C1, a falha era adiada para o
  guard e consumia a etapa, porque o checkpoint do documento precisava ser fechado; o F
  não tem esse checkpoint.
- **Falha de transporte.** Uma falha depois do claim consome só aquele item
  (`OPERATIONAL_ERROR`), encerra a sessão e não é repetida.
- **Motivo da falha.** O motivo de `INVALID_RESPONSE` é gravado como a C1 o selou
  (`str(ContractError)`), para que o F4 compare igual com igual. O F0 §7 previa só o
  código de `s49.diagnostics.failure()` na execução. Com a resposta retida, esse código
  e os subcódigos exatos podem ser obtidos offline no F4.

## 7. Campanha

A montagem segue o ADR-050:

- uma leitura administrativa limpa;
- uma vaga por grupo pendente, mais uma reserva opcional;
- cada vaga com plano S43, lease, desafio, decisão de execução v2 e autorização de
  limpeza próprios;
- o manifesto `s51-c1v2-f-diagnostic-campaign-v1` lista as vagas por hash;
- a campanha não pode durar além da autorização diagnóstica
  (`F_CAMPAIGN_OUTLIVES_AUTHORIZATION`).

Cada vaga executa o primeiro grupo pendente. Regras de execução:

- **Continua** só depois de `DIAGNOSTIC_SESSION_COMPLETED` com o scheduling da própria
  sessão limpo.
- **Repete o grupo, uma vez, se aprovado**, quando a sessão abortou antes do primeiro
  claim: nada enviado e nada consumido. É o mesmo critério dos pacotes.
- **Para para revisão** em qualquer outro caso.
- **Termina** com `F_CAMPAIGN_COMPLETED` só quando nenhum grupo fica pendente e todo
  item tem desfecho `SUCCEEDED` ou `INVALID_RESPONSE`.

Isso é mais estrito do que o resumo dado ao responsável antes da implementação: uma
sessão que parou depois de algum claim não repassa os itens restantes à reserva; a
campanha para para revisão.

## 8. Verificação offline

`tests/test_s51_b_c1_diagnostic.py` tem 11 testes. Os limites externos são sintéticos,
como nos testes do driver e dos pacotes: nuvem, túnel, processo do watchdog,
tokenizador, sonda guest e worker HTTP. O lote C1 sintético de 23 documentos é gerado
pelo `run_gcp_live_increment` real, com 6 falhas injetadas (A05 operacional no rank 2,
dois A06 e três A08 inválidos).

O que os testes cobrem:

1. **Autorização** com exatamente as falhas seladas; recusa de item a mais, a menos ou
   alterado, de grupos inválidos, de retry, de retenção alterada, de validade além da
   autorização GCP, de produtor alterado e de lote alterado.
2. **Campanha completa**: prontidão offline sem START; cada item enviado uma vez, na
   ordem dos grupos; resposta retida em 0600 com hash no desfecho; motivo do parser
   gravado; um START e um STOP por sessão; scheduling limpo; vaga reserva sem uso; lote
   C1 idêntico byte a byte; nova campanha recusada (`F_NO_PENDING_GROUP`); segundo
   claim recusado.
3. **Aborto antes do claim**: repete o grupo só se aprovado, nos dois casos.
4. **Falha de transporte**: consome só o item, sem retry, e para para revisão.
5. **Falha de observação remota antes de um claim**: o item fica sem envio.
6. **Contagem de tokens alterada**: recusada antes de qualquer mutação, sem START e sem
   scheduling.
7. **Assinaturas**: o F fica fora das assinaturas da C1; o produtor está incluído na do
   F; o entrypoint versionado é exigido.
8. **CLI de prontidão**: seca, e recusa um hash de campanha errado.
9. **CLI da decisão diagnóstica**: deriva os mesmos itens e grupos, não sobrescreve a
   saída e recusa agrupamento inválido sem escrever nada.
10. **Interrupções**: cada ponto de parada deixa um estado próprio (`CLAIMED`,
    `UNCERTAIN`, `RESPONSE_RETAINED`); nenhum item reivindicado pode ser reivindicado
    de novo, e o grupo parcialmente consumido deixa de estar pendente.

Comandos e resultados:

| Comando | Resultado |
| --- | --- |
| `pytest tests/test_s51_b_c1_diagnostic.py` | 11 passed |
| `mypy` direto em `extensions/s51_b_c1_diagnostic` | sem erros (o mypy do CI cobre só `src`) |
| `ruff check`, `ruff format --check`, `mypy` (CI), `compileall`, `git diff --check` | sem erros |
| `pytest` (suíte completa, com os 11 testes do F1) | 3.110 passed, 2 skipped (opt-in) |

### CI Quality: deferido e depois verde

O commit `05d89c4` foi publicado em `origin/main`. Na
[execução 43492056206](https://github.com/FernandoGT3/ARIES/actions/runs/43492056206):

- o job `frontend` passou;
- o job `quality` foi cancelado ao atingir o `timeout-minutes: 30` do workflow
  (19:25:30–19:55:45Z), com o pytest em 97% e sem nenhuma falha até ali;
- os 11 testes do F1 passaram no CI (19:42:55–19:46:50Z);
- o mesmo job levou 15 e 25 minutos nos dois commits anteriores.

Por decisão do responsável em 13/11/2026, o CI ficou `DEFERRED / NON_BLOCKING` para o
F2; o workflow não foi alterado. A nova tentativa, sem mudança de código, passou: job
`quality` `success` na tentativa 2 (19:56:37–20:21:43Z, cerca de 25 minutos). O CI do
`05d89c4` está verde; o limite de 30 minutos continua apertado para a suíte atual.

### Verificação somente leitura contra o lote real (13/11/2026)

O E23 congelado (`67009260…`) e o lote C1-v2 real foram reabertos só pela reabertura
canônica, sem tokenizador, VM ou decisão diagnóstica. Resultado:

- lote `COMPLETE`, 23 documentos;
- manifesto `5a56e871…` e último checkpoint `4f265ecf…`;
- `failed_items` devolve exatamente os 12 itens do F0, em ordem de rank: 11
  `INVALID_RESPONSE` e 1 `OPERATIONAL_ERROR` (`r02-A05`);
- as 12 requisições reconstruídas têm o `request_sha256` selado;
- os 4 grupos propostos particionam os 12 itens;
- produtor `3e823d85…`;
- os 197 arquivos de corpus, lote e ledger ficaram com os mesmos SHA-256 antes e depois.

A contagem exata de tokens por item fica para a geração da decisão diagnóstica, no F2.

## 9. Próximos passos e decisões

### F2 — preparação

Cada etapa marcada como decisão ou como GCP exige autorização específica.

| # | Etapa | Natureza |
| --- | --- | --- |
| 1 | Renovar o hold da revisão 724 do `gcloud` (snap) e conferir revisão e hold | mudança no sistema local, não GCP |
| 2 | Recalcular `tunnel_arguments_sha256` a partir do comando de túnel esperado da revisão 724 | local |
| 3 | Escrever o ambiente privado (JSON sob `data/`) | local |
| 4 | Gerar a decisão diagnóstica pelo CLI, com o nome do responsável | local, decisão humana |
| 5 | Leitura administrativa: describe da instância, operações zonais e firewall | **leitura GCP** |
| 5a | Recovery A, só se a leitura mostrar scheduling residual | **mutação GCP**, autorização própria |
| 6 | Montar a campanha com a leitura de no máximo 30 minutos, `--label REAL` e `--t0` pelo menos 15 minutos depois | local, decisão humana (emite as decisões de execução) |
| 7 | Dry-run do driver, sem `--execute-live` | local, sem START nem scheduling |

**Gate de versão**, decidido em 13/11/2026 para não esperar o CI e hoje também
atendido pelo CI verde do `05d89c4`:

- commit `05d89c4` publicado e árvore sincronizada;
- testes locais e checks estáticos aprovados;
- fingerprint do produtor `3e823d85…` preservado;
- nenhuma divergência nos artefatos científicos selados;
- nenhum defeito funcional conhecido que comprometa a execução diagnóstica.

**Demais gates GO para o F3**, todos obrigatórios:

- hold renovado e hash do túnel recalculado;
- leitura limpa de no máximo 30 minutos: VM `TERMINATED`, sem `terminationTime`, zero
  operações e firewall `bb298e70…`;
- decisão diagnóstica revisada, com os 12 itens e o `max_total_tokens`;
- `F_CAMPAIGN_READINESS_PASS` com registro vazio;
- dry-run sem mutação;
- responsável presente durante a campanha, cerca de 1h40.

**NO-GO:**

- divergência de vínculo (produtor, manifesto `5a56e871…`, último checkpoint
  `4f265ecf…`);
- contagem de tokens diferente da autorizada;
- registro já existente;
- hold expirado;
- scheduling residual sem Recovery A.

### Depois do F2

1. **F3 — sessões LIVE.** `python -m s51_b_c1_diagnostic.driver <campanha> <sha>
   --execute-live`. São 4 sessões de 3 chamadas, mais a reserva, com cerca de 40
   minutos de VM. É mutação GCP com inferência e tem autorização própria.
2. **F4 — análise offline**, ainda não implementada. Um subcomando do script de
   análise:
   - aplica de novo o parser e o `failure()` às respostas retidas;
   - classifica cada item como `REPRODUZIDO`, `DIVERGENTE` ou `PRIMEIRA_OBSERVAÇÃO`
     (A05 do rank 2);
   - testa as hipóteses do Q (ranks 20 e 22, citações repetidas ou normalizadas, A08
     de formato ou unidade de frase);
   - compara o `usage` com as observações seladas.
