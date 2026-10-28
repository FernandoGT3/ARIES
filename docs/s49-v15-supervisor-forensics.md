# S49 pós-v15 — forense do supervisor e confiabilidade da execução generativa

## Escopo e integridade

Auditoria offline da sessão privada `s49-live-graph-20261028T125000Z-v15`, em
28/10/2026. Baseline de código da sessão: `8fa35ba8bb3039be238134ef9bba2b2e41844cb4`;
fingerprint de software reaberto **antes da correção prospectiva**:
`26ba13e3291dda379fe334300fa320a0592179f21c95bfed637df6dc05c393b3`.
O dossiê reaberto corresponde a
`f3bef277319c7ccb63462d29cc3721a3a6087df0986fe9bf8ba9c064336bb65e`.
Foram inventariados 77 arquivos em três diretórios privados: 76 JSON selados
reabriram individualmente; o outro é `REVIEW.md`. Os 17 eventos de diagnóstico
são sequenciais, com hash individual e vínculo ao Graph Plan
`5e9910dd5478045b7a5a595cc64106aea08f15db7fdb1eed1e45b74d642c967d`.
**Não existe recibo final do journal**, logo não há verificação agregada completa.
Nenhum arquivo histórico foi editado ou reconstituído.

Os registros administrativos privados do operador, posteriores à perda do
supervisor, atestam STOP/readback independente: VM numérica
`6304499999093095626` `TERMINATED` às 13:02:37 UTC, zero operações pendentes,
firewall observado inalterado e scheduling `2026-10-28T13:26:00Z/STOP` ainda
configurado. `done.json` foi gravado após essa confirmação para o watchdog
independente; não há `watchdog-result.json` de STOP automático. O fechamento do
operador é **evidência de recuperação**, não substitui
o recibo S41 que o supervisor não emitiu. Duração conservadora registrada:
711,511 s; faturamento efetivo não observado.

## Linha do tempo comprovada

| UTC | Evidência preservada | Interpretação limitada |
| --- | --- | --- |
| 12:50:45 | `start-intent.json` | Uma solicitação de start foi reivindicada. |
| 12:51:17 | lifecycle `RUNNING` | A VM exata iniciou. |
| 12:52:56 | readiness/guest | Endpoint e identidade foram verificados. |
| 12:53:19 | A05 `request_sent` | Uma requisição de geração foi enviada. |
| 12:55:29 | A05 HTTP 200, body, completion, `worker_result`, exit 0 | Resposta generativa observada; usage 2.897/269/3.166 tokens. |
| 12:55:29–31 | A06 `attempt_started`, worker PID 1203120, conexão e `request_sent` | Segunda tentativa lógica e envio; sem resposta comprovada. |
| 12:55:48 | Último `observed-*` administrativo | Não mede diretamente a vida do supervisor depois desse instante. |
| 12:59:00 | Verificação posterior: supervisor ausente | Limite superior da ausência observada; instante e mecanismo de saída desconhecidos. |
| 13:02:37 | Readback e `done.json` do operador | `TERMINATED`; watchdog recebeu sinalização de conclusão. |

O worker A05 tinha PID 1199442 e exit code 0. Os diagnósticos não guardaram PID,
PPID, PGID ou SID do **supervisor**, nem o exit code dele. Não há stdout/stderr,
traceback, sinal, coredump ou resultado de A06 persistidos. A consulta local ao
journal de kernel no intervalo não encontrou mensagem de OOM; isso não exclui
outras formas de término ou um evento não registrado. A interrupção da interação
de controle é uma correlação temporal, **não uma causa comprovada**.

## Timeouts e caminho esperado

`s37_gcp.transport.HttpTransport` configura o socket com `read_timeout=180` após
a conexão. É um limite de operação bloqueante de I/O, não um deadline absoluto
iniciado pelo evento `request_sent`. Se `getresponse()` ou a leitura excederem o
limite, o worker transforma `TimeoutError` em `READ_TIMEOUT`, envia diagnóstico e
erro via Pipe e fecha o canal. Já `s41_p.supervision.attempt()` inicia um relógio
monotônico **antes de `worker.start()`** e verifica o teto de 185 s entre chamadas
ao guard e polls de até 50 ms. Se ele expirar, registra `ATTEMPT_DEADLINE`, tenta
terminar o worker, confirma sua saída, e a exceção segue para S49. Não foram
persistidos instantes monotônicos de início desses dois contadores na v15.

A partir de `request_sent` de A06 às 12:55:31, 180/185 s indicam
aproximadamente 12:58:31/12:58:36, mas **não são instantes de disparo
comprovados**. O relógio de 185 s começou antes desse evento; o de socket pode
ser reiniciado por operações de leitura. O guard também pode atrasar o próximo
poll. Nenhum evento `READ_TIMEOUT`, `ATTEMPT_DEADLINE`, `worker_exit`,
`executor_error` ou `graph_error` de A06 sobreviveu. Portanto, A06 não pode ser
classificado como timeout, resposta inválida ou falha do modelo.

Com o supervisor vivo, o erro de A06 deve produzir `OPERATIONAL_ERROR` na etapa,
A08 `SKIPPED`, resultado e recibo do grafo, journal selado, referência do grafo,
STOP/`TERMINATED`, recibo S41 e verificação independente. O teste integrado
`a06_worker_timeout` atravessa o entrypoint `s49.operational_driver`, grafo,
worker `spawn`, Pipe e supervisor reais, com fronteiras cloud/modelo/embedding
TEST ONLY. Ele confirma esse caminho sem retry. A v15 terminou com
`graph/plan.json` e `graph/index.json`, mas sem `graph/result.json`,
`graph/receipt.json`, `diagnostics/receipt.json`, `graph-reference.json`,
`receipt.json` ou `lifecycle.json`; não houve fechamento regular comprovado.

## Hipóteses e ciclo de vida

| Hipótese | Evidência a favor | Evidência faltante / conclusão |
| --- | --- | --- |
| Perda do processo controlador ou sinal recebido pelo supervisor | A ausência de recibos é reproduzida offline ao enviar SIGHUP, SIGTERM ou SIGKILL ao processo do entrypoint depois de A06 `request_sent`; o watchdog de S42 é um processo separado. | A v15 não registrou PID/PGID/SID, sinal, exit code ou vínculo do launcher ao terminal. **Possível, não comprovada.** |
| Timeout HTTP ou de worker | A06 estava aguardando resposta e 180/185 s são próximos à verificação posterior. | Nenhum evento de erro ou cleanup; reprodução com supervisor vivo emite esses eventos e recibos. **Não comprovada como causa do desaparecimento.** |
| Falha de guest, túnel, OOM ou host local | Podem encerrar ou bloquear processos. | Nenhum status de processo, stderr, memória ou evento causal preservado. Kernel local sem OOM observado no intervalo. **Indeterminada.** |
| Falha na persistência após A06 | Persistência final depende do retorno do grafo. | Não há `persistence_error`; o último evento é anterior ao resultado de A06. **Sem evidência positiva.** |

O driver é executado em foreground e não instala handlers para SIGHUP/SIGTERM.
`try/finally` de S41 cobre exceções Python, como KeyboardInterrupt, mas não
SIGKILL nem o comportamento padrão de término por SIGHUP/SIGTERM. Somente os
subprocessos gcloud/SSH e o watchdog usam sessões próprias. Assim, a arquitetura
**não garante** que o supervisor sobreviva à perda da sessão invocadora. Perder
apenas a conexão do cliente não necessariamente gera um sinal: o efeito depende
do launcher, terminal e gerenciador de processos, que não foram registrados na
v15. Um supervisor órfão também poderia continuar novas chamadas; desacoplá-lo
sem ownership e cancelamento limitados ao plano seria inseguro. O watchdog
independente preserva um limite externo de STOP, mas não produz recibo do grafo.

## Persistência e verificação

Os eventos A05 provam resposta HTTP, completion e usage transmitidos pelo worker,
mas não contêm o texto final nem o `ClassificationResult` validado. O avanço para
A06 indica que a rota aceitou A05 em memória; não cria, sozinho, um resultado A05
independentemente reabrível. Há cinco níveis distintos: evento de geração por
agente, checkpoint individual selado, resultado do grafo, recibo final S41 e
avaliação científica. A v15 comprova somente o primeiro para A05. A08 não iniciou.

O verificador continua a rejeitar a sessão incompleta. A regressão revelou que
`s49.verification.inspect()` deixava escapar `FileNotFoundError` se o recibo S41
faltasse. A correção prospectiva transforma somente essa ausência em
`ContractError(SESSION_RECEIPT_UNAVAILABLE)`. Não cria recibos, não reinterpreta
A05 nem permite sucesso. Os testes de perda do supervisor mostram que eventos
individuais podem sobreviver sem recibo agregado; SIGKILL pode impedir até o
último evento. Checagem de hash por arquivo não equivale à completude do journal.
O fingerprint prospectivo de software após a correção é
`1da3b7fcfae3bf103df53ae8596dcb9901ab680d9f1dace23d1c1bbea04eda8f`;
o dossiê v15 permanece vinculado ao fingerprint original e não pode ser
reutilizado com esse software.

Antes de uma v16, recomenda-se uma decisão separada sobre: (1) registro sanitizado
append-only de PID/PPID/PGID/SID, código de saída e sinal por um **observador
externo** com stdout/stderr limitados; (2) propriedade do supervisor quando o
cliente desaparece, com expiração, revogação e veto de novas chamadas; (3)
checkpoint por agente após validação contratual, selado e reaberto sem criar
`graph/result.json` prematuro. Essas mudanças exigem testes de perda do launcher,
falha de escrita e shutdown; não foram implementadas sem causa-raiz comprovada.

## Validação offline e privacidade

Regressões dirigidas S49/S41/S42/S43: **285 passed**. Quatro casos suplementares
confirmaram SIGHUP/SIGTERM/SIGKILL no processo do entrypoint após A06
`request_sent` e a atuação isolada do watchdog S42; todos passaram. Suíte backend
completa: **2.277 passed, 1 skipped, 82 subtests passed**. O skip é o teste
opt-in de modelo local S48. Ruff check/format (424 arquivos), mypy do core (142
fontes) e do verificador S49, compileall, `pip check`, 1.491 links/âncoras e
`git diff --check` passaram. O teste de socket local exigiu execução fora da
restrição de rede do sandbox; não houve acesso GCP. A verificação SHA-256 dos 77
arquivos históricos v15 não encontrou alterações. Os diretórios privados seguem
ignorados por `data/*`; a revisão dos arquivos versionáveis não encontrou chaves,
recibos, autorizações ou payloads privados.

## Recuperação administrativa futura e continuidade

O último readback independente da v15 confirmou `TERMINATED` e scheduling
`2026-10-28T13:26:00Z/STOP`, não baseline limpa. Sua projeção selada de scheduling
tem fingerprint `a88e8c844b015b203fe929d3e450b1fbe40e5fdf915cad7c63f9dd54e420e5cd`;
a baseline projetada, removendo somente os três campos de sessão, é
`b3427bce8b65a2b6413fdd34685cf9d80b2ef1d5565d8489d97efb50559f0373`.
O firewall observado foi
`bb298e7033e7823aad0a8935524f7b750cc442d752057b821eea060472471254`.
Esses fingerprints são históricos e exigem readback atualizado antes de qualquer
operação. A proposta é gerar um **novo**
Recovery Plan S43 a partir de readback administrativo atualizado, vinculando
projeto `aries-llm`, zona `us-central1-a`, instância numérica
`6304499999093095626`, fingerprint do scheduling observado, firewall e baseline
esperada. Uma autorização A específica deverá preceder a única remoção permitida;
depois, readback independente deverá comprovar `TERMINATED`, zero operações e
ausência de `terminationTime`, `instanceTerminationAction`, `maxRunDuration`.
Nenhum plano executável ou aprovação foi criado nesta auditoria; nenhum comando
GCP, SSH ou geração foi executado. V14/v15 e autorizações consumidas não são
fallback. Nova v16 exige engenharia publicada/Quality quando aprovada, recuperação
A concluída, novo dossiê/fingerprints/janela e autorização B independente.

**Estado:** `S49 V15 SUPERVISOR RCA INCONCLUSIVE / ADDITIONAL EVIDENCE REQUIRED /
ADMINISTRATIVE RECOVERY PENDING / LIVE NOT AUTHORIZED`. A05 é evidência
generativa parcial; convergência A05/A06/A08 e avaliação científica não foram
verificadas.
