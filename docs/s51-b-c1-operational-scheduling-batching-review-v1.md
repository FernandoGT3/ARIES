# S51-B C1 — reavaliação operacional: scheduling residual, batching e monitoramento recorrente v1

Estado: `EVALUATION_ONLY / NO_CODE_CHANGE / NO_GCP_MUTATION / NO_INFERENCE`.
Base de código `33e90c8`. Evidência privada lida somente em modo leitura até
12/11/2026 00:26Z. Nenhuma VM, Recovery A, inferência, alteração de ledger,
checkpoint, recibo, manifesto, contrato ou fingerprint ocorreu nesta avaliação.
Os pacotes privados ficam fora do Git; aqui constam estados, contagens e tempos.

Atualização de 12/11/2026: a decisão sobre batching (seções 0, 6 e 11) foi
substituída pela [viabilidade do batching](s51-b-c1-batching-feasibility-v1.md),
que trata o batching antes da conclusão do E23. A exposição a falhas da seção 6
descreve o driver anterior a `6906c88`. As sessões do rank 2 têm
[registro próprio](s51-b-c1-c1v2-rank2-sessions-v1.md). As seções 2–5 (causa e
correção do scheduling, limites, medições) continuam válidas.

## 0. Decisão

| Horizonte | Decisão |
| --- | --- |
| **Corrigir agora** | Limpeza normal, auditada e autorizada *ex ante* do scheduling da própria sessão, depois de `TERMINATED` confirmado (seção 3). Novo módulo S43 + dossiê v3 do driver; produtor C1-v2 intocado. |
| **Manter inalterado** | E23/C1-v2 com um documento por sessão GCP (alternativa A) até o rank 23: produtor `3e823d85…`, manifesto, ledger, checkpoints, tetos, P1 e zero retry. |
| **Preparar** | Modo operacional como **janela de sessões limitadas** (≤ ~50 min de VM cada, documentos sequenciais, corte de admissão), com contratos próprios, depois do E23. |
| **Batching** | Substituído pela [viabilidade do batching](s51-b-c1-batching-feasibility-v1.md): pacote de sessões pré-autorizadas antes de continuar o E23, sem mudar o produtor; reutilização de VM só com nova condição. |

## 1. Estado observado antes da avaliação

Na data da avaliação, o Git registrava só o rank 1 da C1-v2. Os pacotes privados
mostram duas sessões posteriores do rank 2, agora com
[registro próprio](s51-b-c1-c1v2-rank2-sessions-v1.md):

| Sessão (janela) | Resultado S41 | `calls` | Documento | Lote |
| --- | --- | --- | --- | --- |
| C1-v1 rank 1 (18:30Z) | `COMPLETE`, 418,1 s | 1 | A05 `INVALID_RESPONSE` | lote C1-v1 encerrado |
| C1-v2 rank 1 (20:30Z) | `COMPLETE`, 624,6 s | 3 | A05/A06/A08 `SUCCEEDED` | `RESUMABLE`, rank 2 |
| C1-v2 rank 2 (23:00Z) | `ABORTED`, 215,8 s, `SSH_FAILURE_UNCLASSIFIED` na prontidão | 0 | sessão S51 não reivindicada | inalterado, rank 2 |
| C1-v2 rank 2 (00:10Z) | `ABORTED`, 349,3 s, `CLOUD_COMMAND_UNAVAILABLE_OR_TIMEOUT` | 0 | A05 `OPERATIONAL_ERROR` consumido **sem envio** | checkpoint 2 selado, `RESUMABLE`, rank 3 |

Consequências para esta avaliação:

- Restam **21** documentos (ranks 3–23), não 22.
- O rank 2 (`s51v2-sci-006`) é a primeira materialização do risco P1 da
  [preparação do rank 1](s51-b-c1-rank1-operational-readiness-v1.md#2-p1--tentativa-consumida-sem-envio):
  uma observação S42 dentro do gate do executor excedeu o tempo de comando
  18,8 s depois do claim, antes de qualquer HTTP. Pelo contrato, o documento fica
  selado e não é repetido.
- Foram quatro pacotes Recovery A em um dia: 20:09Z, 22:40Z, 23:36Z (claim sem
  mutação, exigiu novo pacote) e 23:40Z.
- A sessão das 00:10Z deixou `terminationTime` 00:45Z/STOP. **Com o código atual,
  o rank 3 ainda exige uma Recovery A** pelo runbook existente; a correção da
  seção 3 só vale prospectivamente.

## 2. Frente A — causa do scheduling residual

Cadeia confirmada no código e nas leituras de recuperação:

1. O driver aplica `set-scheduling --termination-time=<T+35 min>
   --instance-termination-action=STOP` antes do START
   ([driver](../extensions/s51_b_c1_operational/driver.py), `execute()` →
   `AdministrativeShutdownGuard.application_command()`).
2. O encerramento normal é `GcpSessionControl.close()` → `stop_confirm()` →
   `TERMINATED` + `done.json` ([S42](../extensions/s42_p/control.py)). Nenhuma etapa
   posterior ao `TERMINATED` toca o scheduling.
3. O GCE mantém `scheduling.terminationTime` na configuração da instância parada:
   todas as pré-leituras de Recovery A observaram `TERMINATED` com o horário da
   sessão anterior e ação `STOP`.
4. A sessão seguinte falha fechada em `prepare_shutdown_plan()` e
   `application_command()` com `PREEXISTING_SCHEDULING_REVIEW_REQUIRED`
   ([S43](../extensions/s43_p/safety.py)): scheduling desconhecido exige revisão.
   Esse bloqueio é correto e deve permanecer.
5. A única saída hoje é a Recovery A
   ([executor](../extensions/s43_p/recovery_operational.py)), que por contrato só
   aceita scheduling **expirado** (`RECOVERY_SCHEDULING_NOT_EXPIRED`) e exige nova
   autorização humana posterior.
6. `rollback_command()` e `verify_rolled_back()` existem e têm teste
   (`test_rollback_is_only_prepared_after_termination_and_verified_state`), mas
   nenhum entrypoint os chama. A exclusão foi uma decisão documental herdada do S43
   ("removê-lo continua sendo uma Recovery A com autorização própria, nunca parte
   do driver"), adequada a sessões espaçadas por dias, não uma restrição técnica.

Custo medido por sessão: espera forçada até a expiração de 24,0 min (rank 1),
30,0 min (rank 2, 23:00Z) e 28,2 min (rank 2, 00:10Z); pacote de revisão,
manifesto, autorização e leitura; executor de 17–39 s; 1 de 4 pacotes consumido
sem mutação. A VM está desligada nesse intervalo, portanto o custo é de
calendário e de decisão humana, não de computação.

## 3. Frente A — menor correção segura

**Correção pontual, sem supervisor, serviço ou mecanismo paralelo.** É uma etapa
final da composição existente, no mesmo processo do driver, depois do S41 e do
`bind_shutdown()`.

### Sequência proposta

```text
S41 retorna shutdown=TERMINATED (done.json S42 da sessão)
→ bind_shutdown() inalterado (recibo terminal S51, readback independente)
→ limpeza do scheduling da própria sessão:
   1. autorização de limpeza válida, vinculada ao hash do ShutdownPlan,
      não revogada, now < expires_at e now < termination_time_utc
   2. done.json e watchdog-terminal COMPLETED com o lease desta sessão
   3. operations() vazio; describe() TERMINATED; firewall igual ao plano;
      scheduling exatamente igual à proteção deste plano
      (rollback_command → verify_configured)
   4. claim atômico: storage.create(<dossiê>-scheduling-cleanup)
   5. pre-readback, intent e consumption (CONSUMED_BEFORE_MUTATION)
   6. comando executado uma vez; erro = UNCERTAIN, nunca repetido
   7. post-readback; verify_rolled_back → CLEARED, senão UNCONFIRMED
   8. manifesto; entrypoint-result ganha o campo scheduling_cleanup
```

### Requisitos atendidos

| Requisito | Como |
| --- | --- |
| 1. Nunca com VM ativa ou incerta | `rollback_command()` exige `TERMINATED`; pré e pós-leitura; operações pendentes recusam |
| 2. Watchdog e GCE até o shutdown | Só depois de `done.json` e do terminal `COMPLETED` do watchdog |
| 3. Somente após `TERMINATED` comprovado | Confirmação S42 + leitura administrativa nova |
| 4. Normal × Recovery A | Normal: plano da própria sessão, antes de `termination_time`, autorização prévia. Recovery A: plano consumido, scheduling expirado, autorização posterior |
| 5. No máximo uma mutação | Claim por `mkdir` atômico, consumo antes da mutação, sem repetição |
| 6. Readback independente | `operations`/`describe`/`firewall` depois do comando, como na Recovery A |
| 7. Falha mantém bloqueio | Não precisa de bloqueio novo: o S43 já recusa o próximo plano; o runbook segue com Recovery A após a expiração |
| 8. Recibos selados preservados | Somente arquivos novos em diretório próprio; checkpoint, recibo científico e terminal intocados |

### Local e contratos

- Novo módulo `extensions/s43_p/session_cleanup.py`: o S43 continua autoridade do
  scheduling. Reutiliza `AdministrativeShutdownGuard.rollback_command()`,
  `verify_rolled_back()`, `scheduling_evidence()`, `firewall_fingerprint()` e o
  formato de registros da Recovery A (`s43-own-scheduling-cleanup-*`).
- Não alterar `safety.py` (listado no `REQUIRED_SOFTWARE` dos ensaios históricos)
  nem `recovery_operational.py` (necessário para a Recovery A pendente do rank 3).
- Autorização separada `s43-own-scheduling-cleanup-approval-v1`, emitida junto com a
  autorização S43 antes da sessão: `schema`, `shutdown_plan_sha256`, `approved_by`,
  `reference`, `expires_at` (≤ `termination_time_utc`), `revoked`,
  `allow_clear_own_scheduling_after_terminated: true`, `maximum_mutations: 1`.
  Não reinterpretar `allow_set_scheduling`: a aprovação S43 tem conjunto exato de
  chaves e escopo explícito. Não pôr o campo na decisão de execução C1:
  `authorization.py` integra o produtor.
- Dossiê `s51-c1-document-operational-dossier-v3` vincula o hash dessa autorização.
  O schema v2 continua aceito e mantém o comportamento atual (sem limpeza), mas
  dossiês já montados precisam ser refeitos, porque o vínculo de software muda.
- Fora do escopo v1, com fallback para o runbook: sessão sem `done.json`
  (`NOT_OPENED` depois do scheduling, `SHUTDOWN_UNCONFIRMED`).

### Testes offline necessários

Recusa com `RUNNING`, `STOPPING`, estado desconhecido, operação pendente, sem
`done.json` ou sem terminal do watchdog, depois de `termination_time`, com
scheduling divergente e com autorização revogada, vencida ou de outro plano; segunda
invocação recusada pelo claim; erro do comando vira `UNCERTAIN` e a leitura decide;
pós-leitura divergente vira `UNCONFIRMED` e o próximo `prepare_shutdown_plan()`
continua recusando; sessão abortada na abertura (padrão das 23:00Z) também é
limpa; checkpoint, recibos e manifesto com hashes iguais antes e depois; dossiê v2
sem limpeza.

### Risco residual

A limpeza de um `terminationTime` **ainda futuro** numa VM `TERMINATED` não foi
observada ao vivo; as Recovery A sempre ocorreram após a expiração. O comando é o
mesmo já executado com sucesso três vezes neste dia. Se o GCE recusar, o resultado
é `UNCONFIRMED`, sem perda: bloqueio e Recovery A após a expiração.

**Ganho:** por sessão, −1 pacote Recovery A, −1 decisão humana posterior e −24 a
30 min de espera. O número de mutações fica igual (uma por sessão), mas autorizada
antes, junto com as demais.

## 4. Limites efetivos

| Limite | Local | Valor | Classe | Efeito sobre batching |
| --- | --- | --- | --- | --- |
| `Limits.max_calls` | S41 `contracts.py` | 1–3 | Estrutural (contrato S41 histórico) | Sessão S41 limitada a 3 chamadas |
| Tokens por slot | S41 `Observation.validate` | `len(prompt_tokens) == len(docs)`; soma + 1.024/slot ≤ teto | Estrutural | Slots fixos por plano |
| Janela e slots S42 | S42 `gates()` | `session_seconds ≤ 3600`; reserva 60–300 s; `len(docs) == 3` | Estrutural | O driver mapeia A05/A06/A08 de um documento nos 3 slots |
| Cadência de observação | S42 `observe()` | cache de 5 s; `describe` + firewall + sonda SSH + health | Estrutural (constante) | ≈17 observações por documento de 3 agentes |
| Tempos de comando | S42 `Config` | comando ≤15 s, boot ≤300 s, sonda ≤180 s | Estrutural (tetos), configuração (valores) | — |
| Sessão GCE | S43 `safety.py` | ≤3.600 s; reserva 60–300 s; só `STOP` | Estrutural | — |
| Timer do guest | S43 `s43-guest-timer-v1` | `OnBootSec=55min` instalado na VM | Estrutural físico | Toda sessão termina em ≤55 min após o boot |
| `LiveExecutor` | S49 `executor.py` | timeout ≤185 s; 1–3 chamadas **por instância**; ≤32.768 bytes | Estrutural por instância | Não bloqueia: uma instância por documento |
| Runtime | argumentos atestados | `--parallel 1`, contexto 32.768, 8 threads | Identidade do runtime | Sem concorrência; mudar altera a identidade |
| `max_calls_per_session ≤ 3`, `max_attempts_aggregated ≤ 69` | S51 `authorization.py` | 3 / 69 | Protocolo E23 (produtor) | — |
| `documents_per_session == 1` | S51 `gcp_resumability.py` | gravado no manifesto e exigido na reabertura | Protocolo E23 (produtor) | Bloqueio direto |
| Claim de sessão | S51 `ledger.py` | rank 1–23; todas as sessões anteriores `TERMINATED` | Protocolo E23 (produtor) | Impõe um boot por documento |
| Incremento | S51 `run_gcp_live_increment` | exatamente o próximo rank | Protocolo E23 (produtor) | — |
| Plano C1 | dossiê por sessão | 2.100 s, reserva 300 s, US$ 1,00/0,25, 98.304 tokens | Configuração | — |
| Driver | `s51_b_c1_operational` | `max_calls == 3`, tentativa ≤185 s, janela ≥ boot + tentativa | Configuração operacional (fora do produtor) | — |

O produtor (`runner_implementation()`) inclui **todo** `extensions/s51_b_c1/*.py`,
`s49` executor/protocolo/preflight, fontes S37/S37-v2 e `s43_m/agents.py`. Ficam
fora: `s41_p`, `s42_p`, `s43_p` e `s51_b_c1_operational`, vinculados por sessão no
dossiê.

## 5. Medições reais

| Fase | C1-v1 r1 | C1-v2 r1 | r2 23:00Z | r2 00:10Z |
| --- | --- | --- | --- | --- |
| Intent local → pedido de START (scheduling, gates) | — | 14,1 s | 37,1 s | 19,1 s |
| START → `RUNNING` verificado | 18,0 s | 18,9 s | 23,9 s | 16,1 s |
| `RUNNING` → túnel + health 200 com modelo | 100,4 s | 110,0 s | falhou em 28 s | 103,6 s |
| Timeouts de banner SSH (transitórios) | 2 | 1 | — | 2 |
| Primeira resposta 503 → 200 | 58,4 s | 77,4 s | — | 61,4 s |
| Observação completa (hash do GGUF) | 20,6 s | 21,9 s | — | 21,6 s |
| Verificação C1 do runtime + preflight até o claim A05 | 35,1 s | 34,6 s | — | 41,7 s |
| Inferência (A05 / A06 / A08) | 84,5 s | 75,3 / 57,1 / 72,7 s | — | — |
| Tentativa de ponta a ponta | 98,4 s | 94,1 / 80,5 / 93,1 s | — | falha após 18,8 s |
| Intervalo entre agentes | — | 14,1 / 13,8 s | — | — |
| Pedido de STOP → `TERMINATED` | 141,2 s | 140,3 s | 152,1 s | 141,5 s |
| Envelope S41 | 418,1 s | 624,6 s | 215,8 s | 349,3 s |

- Carregamento do modelo não é isolável: o primeiro 503 marca o túnel, não o
  início da carga; o intervalo `RUNNING` → 200 (100–110 s) soma boot do SO,
  `llama-server`, carga do GGUF e túnel.
- Observações S42 durante os agentes: uma a cada ≈16,5 s (17 no documento do rank
  1). Nas sessões C1: **1 falha em 27 observações**; na prontidão SSH, 1 sessão
  abortada em 4 boots e timeouts de banner transitórios em 3 de 3 boots concluídos.
  Amostras pequenas: servem para dimensionar riscos, não para estimar taxas.
- Recovery A: executor de 17 s, 39 s e 19 s; espera forçada de 24–30 min.
- Fora da VM: inicialização do contador exato 32,8 s (hash integral do GGUF) por
  dry-run e por execução.
- Custo: tarifa histórica **não reconfirmada** de US$ 0,268/h para `e2-standard-8`,
  aplicada ao tempo de START a `TERMINATED`; disco persistente cobrado
  independentemente e fora das estimativas. Não há exportação de billing.
- Não medidos: duração de A06/A08 em documentos irrelevantes, comportamento do
  `llama-server` ao longo de horas, cota GCE, variabilidade de banda IAP e preço
  atual.

## 6. Modelo quantitativo e comparação

```text
T_VM(n) = F + n · (r + m̄ · a)
F  ≈ 293 s  START → primeira observação (≈151 s) + fim do último agente → TERMINATED (≈142 s)
r  ≈ 35 s   verificação C1 do runtime por documento
a  ≈ 98,5 s por agente (inferência + gate na tentativa + intervalo), observado 80–98 s
m̄ = 1 + 2p, p = fração com A05 relevante; m̄ ∈ [1, 3]
pior caso contratual por documento: r + 3 · (185 + 30 + 15) = 725 s (+60 s persistência)
```

O rank 1 valida o modelo: `293 + 35 + 3 · 98,5 = 623,5 s` contra 624,6 s medidos.
`m̄ = 2` é hipótese ilustrativa (a C0 teve 11 relevantes em 23, mas C0 não prevê C1);
`m̄ = 3` cobre o caso observado.

| Documentos por sessão | VM, m̄ = 3 | VM, m̄ = 2 | Pior caso contratual | US$ (m̄ = 3) | Cabe em ≤55 min? |
| --- | --- | --- | --- | --- | --- |
| 1 | 624 s (10,4 min) | 525 s | 1.018 s | 0,046 | sim |
| 3 | 1.285 s (21,4 min) | 989 s | 2.468 s | 0,096 | sim |
| 10 | 3.598 s (60,0 min) | 2.613 s | 7.543 s | 0,268 | não / só com m̄ ≤ 2 |
| 20 | 6.903 s (115 min) | 4.933 s | 14.793 s (4,1 h) | 0,514 | não |

### Alternativas para 20 documentos (m̄ = 3)

| | A: 1 por sessão + limpeza | B: 3 por sessão | C: até 20 por sessão | D: 21 restantes do E23 numa sessão |
| --- | --- | --- | --- | --- |
| Sessões / boots | 20 | 7 | 1 (exige >1 h) ou 4 limitadas | 1 |
| VM | 12.470 s (3,46 h) | 8.661 s (2,41 h) | 6.903 s (1,92 h) ou 7.782 s (2,16 h) | 7.234 s (2,0 h); pior caso 4,3 h |
| US$ estimado | 0,93 | 0,64 | 0,51 / 0,58 | 0,54 |
| Decisões humanas | 20 dossiês (hoje +20 Recovery A) | 7 | 1 / 4, ou uma permanente | 1 |
| Observações S42 | ≈340, 17 por sessão | ≈340, 51 por sessão | ≈340 numa ou ~85 por sessão | ≈360 numa sessão |
| Raio de falha | 1 documento | 1 em curso + até 2 pendentes | 1 em curso + restantes pendentes | lote E23 inteiro |
| Mudança de código | Frente A | perfil multidocumento S41/S42, workload, ledger operacional | o mesmo + tetos/timer se >1 h | novo produtor, nova condição, reinício do E23 |
| Compatível com C1-v2 | **sim** | não | não | **não** |

A economia de VM do batching é de cerca de US$ 0,4 por execução de 20 documentos
(≈US$ 1,2/semana em três execuções). **O custo de VM não decide.** Decidem: as
etapas humanas por sessão, a viabilidade dentro da janela de 5 h e a exposição a
falhas.

### Exposição a falhas

No driver anterior a `6906c88`, toda falha de observação S42 encerrava a sessão e
consumia a tentativa em curso, com ≈17 observações por documento. Desde `6906c88`,
a observação remota roda só antes de cada claim (≈3 por documento), e a falha antes
do A05 encerra sem consumir; a tabela abaixo vale como limite superior. Com ≈17
observações por documento, a probabilidade de uma sessão de `n` documentos terminar
sem falha é `(1 − q)^(17n)`:

| q por observação | n = 1 | n = 3 | n = 10 | n = 20 |
| --- | --- | --- | --- | --- |
| 0,1% | 0,98 | 0,95 | 0,84 | 0,71 |
| 0,5% | 0,92 | 0,77 | 0,43 | 0,18 |
| 1% | 0,84 | 0,60 | 0,18 | 0,03 |

`q` é ilustrativo. Sessões longas só são viáveis se a falha for contida na
fronteira documental e os documentos não iniciados voltarem à fila. Em sentido
inverso, cada boot tem risco próprio na prontidão SSH (1 em 4 observado), que
cai com menos boots. Falha no boot custa tempo e decisão, não documento; falha
durante o processamento custa o documento no E23.

## 7. Capacidade por sessão e janela de 5 horas

Com os tetos atuais (sessão ≤3.600 s, timer do guest em 55 min), uma sessão
prática de 3.000 s com reserva de 300 s deixa ≈2.515 s para documentos.
**Corte de admissão:** iniciar o próximo documento só se
`planned_stop − agora ≥ 785 s` (pior caso de 725 s + 60 s de persistência),
**antes do claim**, para não consumir tentativa (P1).

| Cenário por documento | Documentos por sessão | Sessões em 5 h | Capacidade da janela |
| --- | --- | --- | --- |
| Observado, m̄ = 3 (330,5 s) | 6 | 5 | ≈30 |
| Hipótese m̄ = 2 (232 s) | 8 | 5 | ≈40 |
| Pior caso (785 s) | 3 | 5 | ≈15 |

O teto de 20 é a restrição ativa nas condições observadas; no pior caso
contratual, o tempo é a restrição e cerca de 5 documentos voltariam à fila da
execução seguinte. Uma sessão única de 5 h comportaria 20 documentos mesmo no pior
caso (4,1 h), mas exigiria novo timer no guest, tetos S42/S43 maiores e janelas de
exposição bem mais longas, sem ganho que justifique.

## 8. Compatibilidade com a C1-v2

- Qualquer alteração em `extensions/s51_b_c1/*.py` muda o produtor; a reabertura
  passa a falhar com `S51_C1_GCP_RESUMABLE_MANIFEST_INVALID`, o lote só reabre com
  o código antigo e a continuação exigiria uma C1-v3 desde o rank 1. Os ranks 1 e 2
  já selados não fariam parte dela.
- `documents_per_session == 1` está gravado no manifesto selado, e o ledger só
  admite nova sessão depois do `TERMINATED` da anterior: no E23, um documento por
  boot é contrato, não configuração.
- Possível não equivalência numérica, não verificada: com `--parallel 1` e cache
  de prompt do `llama-server`, documentos consecutivos no mesmo processo rodariam
  com servidor aquecido; temperatura 0 e seed 37 não garantem identidade bit a bit
  sob reutilização de cache. Batching seria uma condição experimental distinta.
- A Frente A não toca o produtor, o manifesto, o ledger, os checkpoints, os recibos,
  S41 ou S42. Muda somente o vínculo de software do dossiê, que já é refeito por
  sessão; dossiês v2 preparados e não executados deixam de ser aceitos
  (`C1_SOFTWARE_CHANGED`), como em toda alteração do driver.
- A comparabilidade C0 × C1-v2 (mesmo E23, ordem, fluxo, prompts, parsers e modelo,
  sem RAG) não é afetada pela Frente A. O rank 2 permanece `OPERATIONAL_ERROR`
  consumido; não deve ser repetido nem reinterpretado.

## 9. Contratos científicos × parâmetros operacionais

| Item | E23/C1-v2 (protocolo congelado) | Operação recorrente (parâmetro versionado) |
| --- | --- | --- |
| Entrada e ordem | E23 fixo, ordem congelada | Fila admitida por coleta, preparação e direitos |
| Documentos por boot | 1 | 1–20, com corte de admissão |
| Tentativas | Uma por agente, zero retry | Uma por agente; documento sem envio (`calls = 0`) volta à fila; nunca repetir após envio |
| Janela | Decisão por sessão (≈35 min) | Seg/qua/sex, ≤5 h, encerramento antecipado com fila vazia |
| Autorização | Decisão humana por sessão vinculada a rank e checkpoint | Autorização permanente por janela: tetos de documentos, horas de VM, tokens e US$, validade e revogação |
| Ledger | Ledger E23 (rank ≤23, ≤69 tentativas) | Ledger operacional por identidade de documento e execução |
| Fronteira de checkpoint | Documento concluído | Documento concluído |
| Falha de observação | Aborta e consome a tentativa | Encerra na fronteira documental e devolve os pendentes à fila |
| Modelo, prompts, parsers, runtime | Identidades congeladas | Mesmas identidades em perfil versionado |
| Avaliação | Protocolo A | Nenhuma alegação científica |

Infraestrutura compartilhável sem duplicação: supervisão S41, controle S42/S43,
watchdog, transporte S49, preflight exato, verificação do runtime e a limpeza da
Frente A. Não compartilhável: o produtor E23 (`gcp_resumability` e ledger são
específicos do E23). A operação precisa de workload e ledger próprios e de um
perfil S41/S42 multidocumento **aditivo**, sem alterar o caminho usado pela C1.

## 10. Frente C — scheduling recorrente

| Responsabilidade | Mecanismo | Existe? |
| --- | --- | --- |
| 1. Agendamento recorrente (seg/qua/sex) | Timer do host operador (por exemplo, timer systemd de usuário com `OnCalendar`, sem recuperação de disparos perdidos) chamando um entrypoint versionado | Não; OQ-004 continua aberta |
| 2. Proteção temporal da VM | Scheduling S43 + watchdog S42 + timer do guest, por sessão | Sim |
| 3. Encerramento normal | `close()` S42 + limpeza da Frente A | Parcial: falta a limpeza |
| 4. Recuperação excepcional | Runbook e Recovery A | Sim |
| Laço da janela | Sessões limitadas até a fila esvaziar ou o corte da janela | Não; composição pequena, sem supervisor novo |
| Fila de entrada | Coleta, PREPARE e direitos por artefato | Só offline/SIMULATED (`functional_batch`, `prospective_batch`) |

Solução mínima: timer no host + entrypoint versionado + autorização permanente
por janela + S41/S42/S43 existentes. Não é necessário Cloud Scheduler, fila
distribuída ou serviço novo. Bloqueios que não são técnicos: LIVE sem responsável
presente contraria a regra atual de operação; autorização permanente e teto
financeiro são decisões humanas; o host precisa estar ligado, com chave SSH e
`gcloud` congelado; a janela de 5 h deve ser medida a partir do disparo, nunca
recuperada depois.

## 11. Recomendação sobre batching

- **E23: descartar.** A alternativa D quebra o produtor, a ordem por sessão e a
  contenção de falhas; B e C também exigem novo produtor. A alternativa A com a
  Frente A conclui os 21 documentos com ≈3,6 h de VM (≈US$ 1) e sem novas peças.
- **Operação: adiar** até o fim do E23 ou desenvolver em pacote separado, sem tocar
  o caminho da C1. Forma recomendada: alternativa C como janela de sessões
  limitadas; B é o mesmo desenho com `n` pequeno. Processamento sequencial:
  `--parallel 1` e CPU sem GPU não dão ganho de concorrência medido.
- **Não elevar** tetos S41/S42/S43 nem o timer do guest para acomodar sessões de
  5 h: sessões de até ~50 min já comportam o volume pedido.

## 12. Plano incremental

0. **Antes do rank 3, sem código:** registrar as duas sessões do rank 2; decidir se
   o P1 continua válido diante do primeiro consumo sem envio; executar a Recovery A
   do residual 00:45Z pelo runbook atual, com autorização própria.
1. **Frente A:** `s43_p/session_cleanup.py`, dossiê v3 e testes da seção 3;
   documentação, commit e CI; montar o dossiê seguinte depois do CI. Critério de
   aceite: a sessão seguinte prepara o plano S43 a partir de uma leitura limpa, sem
   Recovery A.
2. **E23:** ranks 3–23 na alternativa A com limpeza; medir A06/A08 em mais
   documentos.
3. **Operação, depois do E23:** contratos de autorização permanente, ledger
   operacional, perfil S41/S42 multidocumento, política de falha de observação
   (incluindo cache maior que 5 s), corte de admissão; testes offline; piloto LIVE
   com 2–3 documentos; laço da janela; por último, o timer recorrente.

## 13. Limitações

Uma única sessão C1-v2 completa sustenta o custo por agente; boot e STOP têm
quatro amostras. Probabilidades de falha são ilustrativas. A tarifa não foi
reconfirmada e não há billing medido. A aceitação pelo GCE da limpeza antes da
expiração não foi observada. Esta avaliação não altera código, contratos ou
evidências, e não autoriza sessão, Recovery A ou mudança de governança.
