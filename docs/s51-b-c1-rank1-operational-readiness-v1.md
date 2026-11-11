# S51-B C1 — preparação operacional do rank 1 v1

Estado: `SOFTWARE_READY / OPERATIONAL_NOT_READY / AUTHORIZATION_NOT_READY /
EXPERIMENT_DESIGN_READY / LIVE_NOT_EXECUTED`. Recomendação: **NO-GO** até os gates
da seção 15. Observação de 11/11/2026; nenhuma VM, túnel, inferência, chamada GCP
ou transmissão do E23 ocorreu nesta preparação. Os insumos privados ficam fora do
Git; aqui constam somente identidades e estados.

Registro histórico do rank 1. O driver foi depois generalizado para o próximo rank
do mesmo lote, com dossiê `s51-c1-document-operational-dossier-v2` e resultado
`DOCUMENT_SESSION_COMPLETED`; o dossiê v1 e `RANK1_SESSION_COMPLETED` citados abaixo
valem somente para as sessões do rank 1
([continuidade](s51-b-c1-gcp-live-resumability-v1.md#continuidade-entre-ranks)).

## 1. Estado Git e integração

O PR #8 foi integrado na `main` pelo merge `5bde59c`, com head aprovado `f7f1aab`
e checks `push`/`pull_request` aprovados nesse head. O workflow do push em
`5bde59c` ([run 43027044867](https://github.com/FernandoGT3/ARIES/actions/runs/43027044867))
**falhou** em `test_session_evidence_derives_from_supervised_tunnel` com
`S51_C1_GCP_SESSION_EVIDENCE_INVALID` (2.973 aprovados, 1 falha). A causa estava
na fixture, não na produção (seção 1.1). A preparação usa exclusivamente a
implementação integrada; esta etapa acrescenta testes e documentação, sem mudar
código de produção.

### 1.1 Falha do CI na `main`

O teste iniciava um processo local e lia `/proc/<pid>/cmdline` logo após o
`Popen`. O Linux acorda o processo pai antes de publicar o argv do filho em
`exec()`; nessa janela o `cmdline` é vazio (249 de 300 leituras imediatas numa
medição local). A fixture fixava então o hash de um argv vazio na decisão de
execução sintética, e `_validate_session()` rejeitava corretamente a divergência
em `tunnel_arguments_sha256`. O validador não foi alterado. A fixture agora deriva
o hash do argv exato e espera, por no máximo 5 s, que o processo o publique; a
regressão `test_session_evidence_rejects_hash_of_unpublished_argv` prova que um
hash capturado durante o `exec()` é recusado. A produção não tem essa corrida: o
driver só lê o túnel depois da prontidão SSH/IAP e do health, segundos após o
início do processo. Produtor, vínculo de software do dossiê, driver e contratos
não mudaram.

### Identidades congeladas (`5bde59c`)

| Item | Identidade |
| --- | --- |
| Produtor `runner_implementation()` | `04aaa145b0bd771eb8fff1e82980d4be08cd8f68d89e68192c58f9d66b5a6a4f` (11 arquivos) |
| Vínculo de software do dossiê (`driver.implementation()`) | `2200b1607c11419a9ad1590c219376e69394415e7144460730359abb48122568` (210 arquivos) |
| Driver `extensions/s51_b_c1_operational/driver.py` | `a526c220452fedb23be0f571cac8e1d4b74728883c2af83667d04376486acf56` |
| Entrypoint | `python -m s51_b_c1_operational.driver` |
| Transporte S37 (`transport.py` / `config.py`) | `c81a86a7…` / `1fe84d8a…` |
| S49 `executor.py` / `protocol.py` / `token_preflight.py` | `8d9cfe17…` / `f8fd39ab…` / `753bd18e…` |
| Software S42 vinculado à config | `fb4bb087…` |
| Pacotes S41 / S42 / S43 | `8cddef46…` / `06d0a797…` / `4bfd261f…` |
| Corpus E23 | `67009260c71c8417f5ab971d4efdcc8dc6e5c8dd33df623db46cf57b9f0f7c89`, 23 documentos |
| Rank 1 | `s51v2-sci-014` |
| Modelo / runtime / binário | GGUF `27cd6c43…5901`, commit `d8123504…`, binário `8b78022d…` |
| Configuração de inferência | `bb01084f…`, alias `gpt-oss-20b`, `http://127.0.0.1:8080`, contexto 32.768 |

Contratos: autorização v1, v2, execução GCP v2, suplemento de direitos, evidência
de sessão e de runtime, manifesto retomável, checkpoint documental, recibos
científico, de readback, terminal e de supervisão, dossiê
`s51-c1-rank1-operational-dossier-v1` e `s49-exact-token-preflight-v1`. Prompts e
parsers são os de `extensions/s49/protocol.py`, inalterados desde `3868119`. Fluxo
A05 → A06 → A08 condicional, `context.chunks` vazio (sem RAG).

## 2. P1 — tentativa consumida sem envio

### Sequência real

1. O runner faz o preflight exato e a checagem de reserva da sessão; falha aqui é
   `PREFLIGHT_FAILED`, sem claim.
2. Re-verifica o runtime remoto; mudança aborta antes do claim.
3. Obtém o executor, faz `ledger.claim` (reserva `prompt + 1024`) e
   `mark_transport_started`.
4. `LiveExecutor.invoke()`: guard da sessão (S41, watchdog, observação S42, tempo
   para a tentativa), tetos S49, limite em bytes, preflight exato, `calls += 1`.
5. `attempt()` do S41: guard de novo e `worker.start()`. **O HTTP só pode começar
   dentro desse worker.**
6. `Exception` vira `OPERATIONAL_ERROR` (consumida); `KeyboardInterrupt`/`SystemExit`
   deixa `TRANSPORT_STARTED` (incerta); resposta vira `SUCCESS` ou
   `INVALID_RESPONSE`.

Reprodução offline com o `LiveExecutor` real e worker sintético
(`test_p1_transport_boundary_with_real_live_executor`):

| Cenário | Envio | `calls` | Ledger | Lote |
| --- | --- | --- | --- | --- |
| Gate antes do envio | não | 0 | `OPERATIONAL_ERROR` | checkpoint selado |
| Interrupção antes do envio | não | 0 | `TRANSPORT_STARTED` | `BLOCKED_UNCERTAIN_ATTEMPT` |
| Gate durante o transporte | sim | 1 | `OPERATIONAL_ERROR` | checkpoint selado |
| Interrupção durante o transporte | sim | 1 | `TRANSPORT_STARTED` | bloqueado |
| Interrupção após a resposta | sim | 1 | `TRANSPORT_STARTED` | bloqueado |

Em todos há exatamente uma tentativa A05, nenhuma etapa seguinte e retomada
recusada nos estados incertos.

### Decisão: alternativa A (preservar)

- A identidade `corpus/documento/agente` é chave primária do ledger. Depois do
  claim, o agente não pode ser executado de novo sem violar "uma tentativa,
  zero retry". A alternativa B só mudaria o rótulo, não recuperaria a tentativa.
- Mover a marcação para dentro do executor alteraria contratos publicados do S49
  e do runner e abriria a possibilidade de envio não contabilizado se a ordem
  marcação/worker falhar.
- Antecipar o gate para antes do claim transforma falhas de gate em
  `BLOCKED_UNCERTAIN_*`, travando o lote sem ferramenta de recuperação.

**Risco residual:** um gate determinístico (prazo, revogação, watchdog perdido,
tempo insuficiente) consome a tentativa daquele agente sem envio; uma interrupção
manual antes do envio deixa a tentativa incerta. **Mitigação:** janela
dimensionada ao pior caso (seção 6), comando iniciado na abertura da janela,
nenhuma revogação durante a sessão e nenhuma interrupção manual. Envio e consumo
são distinguíveis: `calls` do recibo S41 conta envios, o ledger conta tentativas, e
o código do gate fica no recibo S41 e na linha `scientific-reference.json`.

## 3. P2 — estados bloqueados

Decisão: **nenhuma alteração de código e nenhuma ferramenta nova agora.**
`finalize_gcp_live_session()` já reconcilia, de forma idempotente e sem executor
ou mutação cloud, uma sessão cujo shutdown foi confirmado pelo S42 e cuja
evidência do watchdog chegou atrasada
(`test_p2_late_watchdog_terminal_is_reconciled_by_existing_finalizer`). Os
bloqueios restantes exigem decisão humana por desenho. Como não há comando
versionado de finalização isolada, uma reconciliação depende de decisão própria e
de um comando revisado; ela só afeta o rank seguinte, que já exige nova
autorização.

Bloqueio residual demonstrado: se o S42 não grava `done.json`
(`SHUTDOWN_UNCONFIRMED`), a sessão permanece bloqueada mesmo que o watchdog pare a
VM depois (`test_p2_shutdown_unconfirmed_by_s42_stays_blocked_even_if_watchdog_stops`).
A reserva de 300 s entre o STOP lógico e o GCE STOP supera o maior atraso
observado (132,9 s); isso é uma margem observada em poucas sessões, não uma
probabilidade estimada. A evidência é preservada.

## 4. Runbook de incidentes

Regras gerais: somente leitura; não editar ledger, hashes, recibos ou artefatos
selados; não reexecutar tentativa; preservar o diretório da sessão, o audit S42 e
o ledger; cada ação além de leitura exige decisão humana registrada.

1. **Identificar o estado.** Ler `entrypoint-result.json` e `receipt.json` do S41;
   reabrir o lote com `reopen_gcp_live_resumable()`.
2. **Reunir evidências.** `lifecycle.json`, `first-failure-*`, `shutdown-*`,
   `start-intent.json`, `active-seen.json`, `done.json`, `watchdog-terminal.json`,
   `watchdog-result.json`, `c1-session.json`, recibo científico e checkpoint.
3. **Verificar somente leitura.** Readback administrativo da instância exata
   (estado, operações pendentes, scheduling e firewall), sem START, STOP ou SSH.
4. **Classificar.**

| Estado | Evidência típica | Ação |
| --- | --- | --- |
| VM não `TERMINATED` após o teto | readback | Incidente S43: STOP somente com autorização S43 própria |
| `SHUTDOWN_UNCONFIRMED` | sem `done.json` | Manter bloqueio; confirmar `TERMINATED` por readback; decisão humana |
| `FINALIZATION_UNCONFIRMED` | `done.json` presente, terminal ou readback pendente | Manter bloqueio; se terminal `COMPLETED` e readback limpo, decisão humana pode autorizar `finalize_gcp_live_session()` por comando revisado |
| `AWAITING_SHUTDOWN_CONFIRMATION` | checkpoint sem recibo terminal | Igual ao anterior |
| `SCIENTIFIC_EVIDENCE_PENDING_LEDGER` / `FINALIZATION_EVIDENCE_PENDING_LEDGER` | recibos completos, ledger atrasado | Reconciliação local pelo finalizador, sem executor |
| `BLOCKED_UNCERTAIN_ATTEMPT` | tentativa `TRANSPORT_STARTED`, ou tentativas finais sem checkpoint | Distinguir pelo ledger; manter bloqueio; nunca reexecutar; decisão humana sobre o registro do documento |
| `BLOCKED_UNCERTAIN_SESSION` | sessão sem tentativas | Manter bloqueio; decisão humana |

5. **Manter o bloqueio** enquanto faltar qualquer evidência terminal válida ou
   houver tentativa incerta.
6. **Decisão humana** obrigatória para qualquer reconciliação, para a forma de
   registrar um documento com tentativa incerta e para retomar o lote.
7. **Reconciliar** somente com evidência selada completa (lease, start intent,
   done, terminal `COMPLETED`) e readback `TERMINATED` sem operações; o
   finalizador revalida tudo e falha fechado.
8. **Preservar** todos os artefatos e registrar a decisão em pacote privado novo.

## 5. Infraestrutura

| Item | Documentado | Observado | Necessário |
| --- | --- | --- | --- |
| Projeto/zona/instância | `aries-llm`, `us-central1-a`, `aries-llm-dev`, ID `6304499999093095626` | readback de 10/11 (Recovery A, 18:48Z): `TERMINATED`, zero operações, scheduling limpo | readback atual imediatamente antes da sessão |
| Máquina | `e2-standard-8`, 32 GiB, `pd-balanced` 80 GB | preflight de 10/11 | revalidado pelo S42 |
| Runtime | `llama-server` b11429, `127.0.0.1:8080` | verificação física de 10/11: commit, binário, GGUF, argumentos `2ea5c477…`, alias | revalidado na sessão (sonda completa) |
| Firewall | ingress SSH só do IAP, egress negado para a tag | `bb298e70…` em 10/11 | readback atual |
| SSH/IAP | OS Login, chave local | identidade pública `4184e1a2…`; host key `b930dee3…` igual ao arquivo local atual | cópia privada do `known_hosts` no dossiê |
| Túnel | `-L 127.0.0.1:8080:127.0.0.1:8080`, host key fixada | hash histórico `72b0a0a1…` **não reutilizável** (porta 18080, outro construtor) | hash novo; ver bloqueio B5 |
| Endpoint externo | proibido; a NIC tem NAT externo, não é endpoint do modelo | listener só em loopback | revalidado pela sonda guest |
| Watchdog | S42, processo separado, leitura parcial corrigida em `603d720` | incidente de finalização de 10/11 corrigido | lease novo por janela |

O `gcloud` local é o snap `google-cloud-sdk` (revisão 724, atualizada
automaticamente em 11/11/2026; o pacote está marcado como substituído por
`google-cloud-cli`). O `cmdline` do túnel inclui o caminho da revisão; uma
atualização entre a autorização e a sessão altera o hash e aborta a sessão antes
de qualquer claim.

## 6. Modelo, tokenizador e orçamento

Preflight operacional real executado localmente (`LlamaCppTokenCounter`,
`Preflight.operational()`, sem rede nem geração): rank 1 A05 com **1.890 tokens**
de prompt e 1.024 de reserva; inicialização do contador 32,8 s (hash integral do
GGUF), contagem 0,6 s. A06/A08 são contados na sessão com o upstream efetivo.
Tetos: 3 chamadas e 98.304 tokens por sessão, 69 tentativas e 1.575.382 tokens no
agregado. O maior limite em bytes S49 do E23 (A05) é 9.575, longe de 32.768.

### Janela (pior caso autorizado)

| Fase | Limite |
| --- | --- |
| Boot, `RUNNING`, timestamp GCE, SSH/IAP, health | ≤ 300 s |
| Primeira observação S42 (sonda completa) | ≤ 180 s |
| Verificação completa C1 do runtime | ≤ 180 s |
| Por etapa: sonda C1 ≤ 30 s, observação S42 ≤ 15 s, tentativa ≤ 185 s | ≤ 690 s (3 etapas) |
| Persistência e margem | 60 s |
| **Ativo, pior caso** | **≈ 1.410 s** |

Janela proposta: abertura T; STOP lógico T+25 min (1.500 s); GCE STOP/watchdog
T+30 min (reserva de 300 s; maior atraso histórico 132,9 s); teto de confirmação
T+34 min (240 s); incidente até T+39 min. O comando deve começar na abertura: o
gate do driver só exige `boot + tentativa` restantes, e o guard por tentativa
consome a tentativa se faltar tempo (P1).

Custo: até ~30 min de VM ativa; à tarifa histórica não reconfirmada de
US$ 0,268/h, cerca de US$ 0,14 por sessão, sem disco, rede ou impostos. O teto
financeiro é decisão humana; o precedente S43 usou US$ 1,00 por sessão.

## 7. Matriz de autorizações

| Gate | Contrato | Responsável | Estado em 11/11 | Validade | Bloqueio | Próxima ação |
| --- | --- | --- | --- | --- | --- | --- |
| Escopo local | autorização v1 | responsável humano | válida (revalidada offline) | até 06/01/2027 | não | nenhuma; limita toda a campanha |
| Direitos GCP | suplemento v1 | responsável humano | válido 23/23 | direitos do E23 até 06/01/2027 | não | nenhuma |
| Escopo GCP | autorização v2 | responsável humano | `DRAFT_NON_EXECUTABLE`; recusada como executável | 06/01/2027 | **sim** | nova decisão `APPROVED_FOR_EXECUTION_SCOPE` |
| Sessão rank 1 | execução GCP v2 | responsável humano | não materializada | definida na decisão | **sim** | decisão com sessão, desafio, chave, host key, túnel, firewall, runtime, modelo, plano de shutdown e lease |
| Shutdown | autorização S43 | responsável humano | não materializada | janela | **sim** | aprovar plano e janela |
| Operações | aprovação S42 | responsável humano | não materializada | janela | **sim** | aprovar config/start/stop |
| Orçamento | `Limits`/config | responsável humano | não definido | sessão | **sim** | fixar teto por sessão |

A autorização de exibição C0 no portal não autoriza processamento generativo C1.
Nenhuma decisão foi criada nesta preparação.

## 8. Dossiê do rank 1 e dry-run

Registro privado `data/s51-b-c1-rank1-preparation-20261111-v1/preparation-status.json`
com estado `BLOCKED_PENDING_HUMAN_DECISIONS_AND_SESSION_INPUTS`. Disponíveis:
identidades congeladas, preflight exato, cadeia v1/direitos válida e identidades
físicas históricas do runtime. Faltam: v2 aprovado, decisão de sessão, plano e
autorização S43, config e aprovação S42, teto financeiro, hash do túnel, cópia
privada do `known_hosts`, desafio e readback atual. O dossiê não foi materializado
e **o dry-run não foi executado**, porque ele exige o dossiê completo.

## 9. Procedimento da primeira sessão (não executar sem autorização)

**Antes:** conferir `main` em `5bde59c` e as identidades da seção 1; reabrir as
autorizações; readback somente leitura; congelar a atualização do snap do
`gcloud`; montar o dossiê e rodar
`python -m s51_b_c1_operational.driver <dossiê> <sha256> --tokenizer-runtime <dir> --model <gguf>`
até `READINESS_PASS`; diretórios de saída novos e disjuntos; responsável
operacional presente durante toda a janela. Critérios de não início: qualquer gate
falho, janela já aberta há mais de 2 min, operação GCE pendente.

**Durante:** o mesmo comando com `--execute-live`, somente via `python -m`.
S41 supervisiona; S42/S43 controlam VM, túnel e STOP; a sessão C1 é derivada do
túnel próprio; um único `LiveExecutor`; o ledger registra cada agente. Não
interromper manualmente; em perda de controle, deixar watchdog e GCE agirem.

**Depois:** `entrypoint-result.json` com `RANK1_SESSION_COMPLETED`; recibo terminal,
checkpoint e recibo científico com hashes encadeados; reabertura canônica com
`next_rank = 2`; usage, durações por fase e estados por agente registrados;
readback final `TERMINATED`. **Parar no rank 1.**

## 10. Avaliação do resultado

- **Conformidade técnica:** hashes, identidades, direitos, contratos, reabertura.
- **Resultado operacional:** estados por agente, tentativas, tokens estimados,
  reservados e reais, duração por fase, falhas, shutdown.
- **Observação qualitativa:** comportamento textual dos agentes, sem métricas.
- **Avaliação científica:** somente com referência independente e protocolo
  próprio. C0 não é ground truth; nada de precision/recall/F1 contra C0; um
  documento não sustenta conclusão comparativa.

## 11. Continuidade a partir do rank 2

Cada sessão exige rank contíguo, sessão anterior `TERMINATED` com recibo
terminal, reabertura do ledger sem tentativa incerta, orçamento restante, nova
decisão de sessão, direitos e janela vigentes, runtime revalidado e shutdown
independente. Não há execução em lote automática; a campanha termina antes de
06/01/2027 ou exige renovação das autorizações.

## 12. Integração futura no portal

Somente depois de resultados C1 reais, reabertos e com direitos de exibição
verificados: projeção read-only própria (sem adaptar o contrato C0), estados por
agente, recibos e limitações, e comparação C0 × C1 apenas com denominadores
explícitos. Nenhuma alteração de interface nesta etapa.

## 13. Testes e verificações desta preparação

- P1: 5 cenários com o `LiveExecutor` real; P2: reconciliação tardia e bloqueio
  residual; demais garantias pelos testes C1 existentes.
- Correção da fixture do túnel e regressão do argv não publicado; os testes de
  evidência de sessão repetidos sem falha.
- Regressões S41–S51 no modo do CI (`PYTHONPATH=src`): 896 aprovados, 1 ignorado
  (opt-in de modelo local). Ruff, format, links e `git diff --check` aprovados.
- Preflight exato real do rank 1 e revalidação offline da cadeia de autorizações.
- Dependem da sessão real: readback atual, sonda guest, túnel, watchdog, STOP e
  inferência.

## 14. Bloqueios remanescentes

- B1 autorização v2 executável; B2 decisão de sessão do rank 1; B3 plano e
  autorização S43; B4 aprovação S42 e teto financeiro; B5 hash do túnel exato, com
  a atualização do snap `gcloud` congelada antes de fixá-lo; B6 dossiê e dry-run;
  B7 readback atual.

### Decisão sobre B5

Solução mais simples que preserva o contrato: **derivar o hash do argv exato**,
como a fixture corrigida faz, em vez de reutilizar o valor histórico ou abrir uma
sessão só para observá-lo. Depois do encadeamento de `exec` do snap, o processo do
túnel expõe
`<CLOUDSDK_ROOT_DIR>/platform/bundledpythonunix/bin/python3 [-S] <CLOUDSDK_ROOT_DIR>/lib/gcloud.py`
seguido de `compute ssh …`, com os argumentos de `PinnedCloud.ssh()` e o sufixo
`-N … -L 127.0.0.1:8080:127.0.0.1:8080` do S42. Hoje `CLOUDSDK_ROOT_DIR` é
`/snap/google-cloud-sdk/724`.

1. **Estabilizar o `gcloud`** (ação do operador, fora do repositório): suspender a
   atualização automática do snap `google-cloud-sdk` durante a campanha, registrar
   a revisão (hoje 724) e não migrar para `google-cloud-cli` antes do fim da
   campanha. A revisão é conferida imediatamente antes de cada sessão.
2. **Derivar o argv esperado** a partir do código congelado (`PinnedCloud.ssh()` e o
   sufixo S42), dos caminhos privados do dossiê e do prefixo do launcher da revisão
   registrada, e calcular seu hash. Uma execução local de `gcloud` (por exemplo
   `--version`) só pode confirmar o prefixo do launcher; **não prova** o comando
   final do túnel e não substitui a observação.
3. **Fixar o hash esperado** na decisão de execução da sessão.

**Argv esperado × argv observado.** O esperado é derivado e fixado antes da
sessão. O observado só existe durante a sessão real: `session_evidence()` lê
`/proc/<pid>/cmdline` do túnel aberto pelo S42, depois da prontidão, e
`_validate_session()` compara os dois. Nenhuma evidência anterior à sessão é
tratada como argv observado.

Se a derivação divergir, a sessão aborta em `S51_C1_GCP_SESSION_EVIDENCE_INVALID`
antes do incremento C1: sem claim de sessão, sem tentativa e com STOP
supervisionado, consumindo apenas a decisão de sessão e minutos de VM. Não é
necessário código novo.

A preparação campo a campo de B1–B7 está em
[gates do rank 1](s51-b-c1-rank1-gates-preparation-v1.md).

## 15. Recomendação

**NO-GO** para a sessão real neste momento. O software está pronto e congelado,
com a falha do CI da `main` corrigida localmente e ainda não publicada; a sessão
fica admissível somente quando a correção estiver na `main` com CI verde, B1–B7
forem resolvidos, o dossiê passar no dry-run e a janela seguir a seção 6.
