# S49 pós-v11 — falha pré-grafo e confiabilidade do encerramento

## Escopo e resultado histórico

Auditoria offline de 27/10/2026, baseline
`073eaf6f3d5dd63dd0acf41ff6005f4472af474b`. Sessão privada
`s49-live-graph-20261027T140000Z-v11`: **ABORTED / GRAPH NOT STARTED /
VM TERMINATED AFTER HARD DEADLINE**. Nenhum worker ou POST comprovado; zero
chamadas de geração. O recibo S41 continua `SHUTDOWN_UNCONFIRMED`, sem alteração.
Não houve nova consulta GCP, scheduling, START, SSH, inferência ou autorização
nesta investigação. TERMINATED é observação histórica, não atestado atual.

## Evidências e causa

O último marco do controlador é `active-seen.json`: prova observação de estado
não TERMINATED, não prova RUNNING validado. A operação START concluída na GCE
não substitui `running_gate`. Não existem recibos de validação RUNNING, SSH,
health, guest ou grafo na execução v11.

Uma fonte adicional foi recuperada: logs locais preexistentes do SDK gcloud.
O inventário privado registra hashes dos arquivos e somente ação, horário,
status HTTP e presença de categoria DNS, sem copiar logs brutos para o Git.
Entre 11:00 e 11:40:01 BRT há 558 arquivos: 553 consultas `describe`, um start,
um set-scheduling e três outras ações. Nove logs registram explicitamente
`NameResolutionError` para `compute.googleapis.com`, com falha temporária de
resolução de nomes, propagada como `ConnectionError`. O primeiro deles começa
11:02:22.628998 BRT; outro comprova a mesma categoria às 11:35:43.
Esses arquivos podem incluir watchdog e consultas do operador; não é possível
atribuir cada processo ao supervisor sem PID/parent PID correspondente.

A consulta 11:00:43.920640 contém HTTP 200. A consulta seguinte,
11:00:47.452402, termina sem resposta ou exceção registrada; seguem consultas
com intervalos próximos do timeout de 15 segundos. **Falha DNS no acesso à API
administrativa durante a sessão é comprovada.** Timeout da primeira consulta
pós-active-seen é a hipótese mais sustentada, mas a exceção exata daquela
consulta não foi preservada. Não atribuímos retrospectivamente um código exato
ao recibo nem afirmamos qual componente de rede causou a falha DNS.

Não há comando `instances.stop` nos logs locais examinados. O código exige uma
leitura válida de identidade antes de solicitar STOP; falhas contínuas nessa
leitura impedem o envio seguro. Isso é compatível com os recibos
`ADMIN_QUERY_FAILED` e `stop_response=UNCONFIRMED`, que não provam aceitação do
STOP. A operação independente GCE `deferredStop` foi efetivamente observada.

## Linha temporal (UTC, 27/10/2026)

| Evidência | Horário | Interpretação |
|---|---|---|
| Intent exclusivo operacional | 14:00:20.481207 | Reserva local, não START |
| Preflight | 14:00:36.644079 | Gates anteriores ao open |
| START_INTENT | 14:00:39.435709 | Inicialização reivindicada uma vez |
| Inserção da operação START | 14:00:42.759 | Pedido administrativo |
| Operação START concluída | 14:00:57.474 | Não comprova running_gate |
| GCE deferredStop iniciado | 14:38:31.278 | Proteção administrativa efetiva |
| Teto rígido | 14:40:00 | Limite de sucesso, não extensível |
| Recibo S41 encerrado | 14:40:01.021595 | SHUTDOWN_UNCONFIRMED |
| DeferredStop concluído | 14:40:44.190 | 44,190 s após teto |
| Readback independente TERMINATED | 14:40:54.647875 | 54,647875 s após teto |

O deferredStop demorou 132,912 s. Da inserção do START à conclusão do stop foram
2.401,431 s; esse intervalo estreito não representa todo o envelope operacional.
Desde START_INTENT até o primeiro readback TERMINATED foram **2.415,212166 s**.
O recibo S41 mede 2.253,281207 s monotônicos contra 2.364,247667 s civis entre
seus timestamps (diferença aproximada de 110,966 s). Suspensão local ou ajuste
de relógio são hipóteses; não há telemetria suficiente para escolher uma delas.
Nenhum desses cálculos transforma a sessão em sucesso dentro dos 40 minutos.

## Reconstrução das fronteiras

| Fronteira / função | Entrada e saída exigidas | Evidência v11 / bloqueio possível |
|---|---|---|
| `s49.operational_driver` → `operational.execute` | Dossiê/hash, exclusividade, autorização | Intent e preflight persistidos |
| `s41_p.workflow.run` | Plano/grant, consumo exclusivo, `control.open` | Recibo final, sem attempts |
| S42/S43 `preflight` / `start_gate` | Identidade, scheduling, watchdog, deadline | Gates anteriores ao START concluídos |
| `GcpSessionControl.open` → `GCloud.change` | START_INTENT antes do comando async | START observado; comando bounded, não conclusão implícita |
| Loop `describe` / `running_gate` | Estado RUNNING e timestamp GCE conforme | Última evidência active-seen; leitura até 15 s por comando, boot até 300 s |
| `open_tunnel` / `health` | SSH estrito; health/model discovery autenticados | Não alcançados com evidência; compartilham orçamento de boot |
| `observe` / guest probe | Identidade runtime/GGUF, timer, firewall | Não comprovados; probe limitado pela reserva |
| `GraphWorkload.execute` | Controle aberto, worker/Pipe/grafo existente | Não iniciado; journal de geração ainda não criado |
| `close` → `stop_confirm` | STOP quando identidade verificável; polling TERMINATED | Leitura falha, polling até teto, sem aceitação de STOP comprovada |
| Watchdog / GCE deferredStop | Encerramento independente | Watchdog sofre mesmo acesso local; GCE executou stop tardio |

`open` historicamente capturava qualquer exceção e chamava `close` antes de
repassá-la. Esse cleanup pode ocupar todo o prazo restante. Se ele próprio lança
exceção, substitui a original. Mesmo quando a original chega ao S41, o `finally`
substitui status e reason por `SHUTDOWN_UNCONFIRMED`. A perda de causa é um defeito
reproduzido no código, separado da falha DNS observada. Não foram 40 minutos de
inferência: o fluxo e os registros sustentam polling de encerramento prolongado,
com origem exata da primeira exceção ainda indeterminada.

## Correções prospectivas mínimas

- Auditoria S42 existente recebe eventos privados selados de start solicitado e
  aceito, estados observados, RUNNING validado, tentativa SSH, readiness HTTP/modelo
  e observação guest. Aceitação async não é chamada de operação concluída.
- Máximo de 128 eventos de lifecycle, com vocabulário interno; não há payload,
  traceback, credenciais, prompt ou resposta. A primeira falha é persistida antes
  de cleanup, com etapa, categoria, START reivindicado e último estado conhecido.
- Falha de persistência/cleanup não substitui a exceção original; categorias
  saneadas secundárias são preservadas, inclusive no suplemento S41 quando possível.
- S41 oferece `diagnostics=True`, habilitado pelo executor S49. `lifecycle.json`
  é um suplemento selado vinculado ao plano e ao hash do recibo S41, preservando
  o schema histórico. Separa primeira falha, reason anterior ao shutdown e falha
  de cleanup. O verificador S49 reabre o suplemento quando presente e distingue
  `VERIFIED` de `NOT_RECORDED`. Ausência não prova diagnóstico íntegro.
- A leitura de boot é limitada também pelo orçamento restante dessa etapa;
  resposta após esse limite não prova prontidão dentro do prazo.
- `stop_confirm` rejeita confirmação recebida no/depois do deadline, inclusive
  TERMINATED tardio, e distingue STOP aceito de estado final confirmado.

O armazenamento indisponível ou a perda completa do host podem impedir o último
registro. Selos detectam adulteração, não são assinatura externa nem garantia de
exactly-once distribuído. A causa permanece em memória se sua persistência falhar;
o suplemento só existe se o processo e o armazenamento sobreviverem ao cleanup.
Readback independente posterior continua separado; nunca reescreve o recibo S41.
Não foram alterados grafo, modelo, prompts, parser, direitos ou limites de geração.
Fingerprints novos invalidam planos antigos; reabertura histórica usa código original.

## Shutdown: decisão para uma futura sessão

**NO-GO operacional enquanto a margem não for revista.** O caso observado
refuta a suficiência empírica da reserva de 90 s: a GCE precisou 132,912 s para
concluir o stop e houve mais tempo para readback. Proposta mínima a revisar antes
de qualquer novo plano: antecipar o GCE STOP/watchdog para deixar **ao menos
180 s** até o mesmo teto rígido, sem ampliar 40 minutos ou reduzir limites de
saída. Isso acomoda esta observação mais uma margem; não é SLA nem garantia de
que outro stop terminará em 180 s. STOP lógico deve permanecer anterior à proteção.
O validador legado permite no mínimo 90 s; esta proposta não altera planos
selados nem concede autorização. Novo plano deverá demonstrar a reserva adotada.

O watchdog local não resolve perda de rede/DNS ou suspensão do mesmo host. O
GCE STOP é independente do host, mas sua conclusão é assíncrona. Timer guest de
55 min não garante janela de 40 min nem sobrevive a falha completa do guest.
Nenhum mecanismo garante matematicamente TERMINATED antes do teto: falta de
confirmação é incidente, mesmo que a VM termine depois. Não afrouxar identidade
nem repetir STOP/start cegamente para tentar obter sucesso.

Antes de nova operação: publicar correção somente após aprovação; revalidar
acesso administrativo e estabilidade da resolução DNS, estado e operações da VM;
preparar Recovery Plan/aprovação A se o scheduling histórico ainda existir;
novo dossiê com fingerprints, reserva justificada e aprovação B independente.
Não foi preparada nova janela. A05/A06/A08 LIVE válidos continuam não demonstrados;
A09 e avaliação científica não são promovidos.

## Validação e preservação

Regressões em `tests/test_s49_pregraph.py` e `tests/test_s49.py` exercitam primeira
falha, cleanup falho, sanitização, START/RUNNING separados, leitura administrativa,
polling sem convergência, SSH/health/guest, STOP incerto, STOPPING e confirmação
tardia. O teste integrado usa o módulo versionado, supervisor e spawn reais com
fronteiras externas TEST ONLY. Resultado final dos gates em
[development](development.md#s49--forense-pré-grafo-pós-v11).

A v11 foi reaberta com o verificador original de `073eaf6f`, extraído sem alterar
o checkout: `SHUTDOWN_UNCONFIRMED`, zero calls, nenhum grafo e
`operational_shutdown_verified=false`. O readback histórico posterior é uma
evidência distinta. Inventário anterior à correção cobre 248 arquivos privados;
sua comparação final não permite qualquer alteração retroativa.


## Matriz de fechamento

| Ponto | Estado | Limite |
|---|---|---|
| Falha de acesso administrativo DNS | COMPROVADA | Causa da rede/DNS e primeira exceção exata permanecem desconhecidas |
| Perda da primeira causa no cleanup/finally | CORRIGIDA OFFLINE | Falha completa de armazenamento/host ainda pode impedir evidência |
| Boot e observabilidade pré-grafo | VERIFIED OFFLINE | Não revalidados em GCP neste incremento |
| Encerramento v11 dentro do teto | FAIL HISTÓRICO | TERMINATED confirmado somente após o teto |
| Reserva futura de shutdown | PENDING REVIEW | Proposta de 180 s não é garantia nem autorização |
| Preservação histórica | PASS | 248 arquivos inalterados; verificador original da v11 |
| Convergência generativa LIVE | NOT VERIFIED | Nenhuma nova geração nesta tarefa |
| Avaliação científica | NOT PERFORMED | Nenhum gate promovido |

**S49 PRE-GRAPH FORENSIC RCA COMPLETED / SUPERVISOR DIAGNOSTICS VERIFIED OFFLINE /
SHUTDOWN RELIABILITY ASSESSED / LIVE NOT AUTHORIZED.** Conclusão da investigação
não significa recuperação da exceção específica que não foi gravada na v11.
