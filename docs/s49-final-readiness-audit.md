# S49 — auditoria final direcionada

## Pós-v18 — fechamento técnico verificado

[Auditoria de fechamento](s49-v18-technical-closure.md): artefatos originais,
checkpoints, journals, grafo, S41 e observador reabertos. Três agentes SUCCEEDED
LIVE; resultado COMPLETE/TERMINATED; 9.251 tokens e 666,428511 s. Novo readback
confirma VM desligada, zero operações e scheduling residual preservado. CLI null
reproduzido como erro de apresentação, sem alterar produção ou resultados.
Recovery A e publicação requerem aprovações próprias. A09 e ciência pendentes;
[proposta metodológica](scientific-evaluation-post-v18-proposal.md) preparada,
sem corpus novo, anotação ou inferência. Os registros seguintes são históricos.

## Pós-v16 — RCA A06

[RCA e limites](s49-a06-contract-rca-v16.md): v16 comprovou A05 LIVE válido, A06 LIVE com resposta
contratualmente inválida e A08 SKIPPED; supervisor e readback confirmaram
TERMINATED. Fields literais e uncertainty null foram reproduzidos offline.
Instrução S49 explícita e códigos sanitizados preservam parser/proveniência;
históricos imutáveis. Recovery A e publicação dependem de aprovações próprias;
nenhuma v17 ou nova LIVE autorizada. Registros seguintes são históricos.

## Revisão de confiabilidade pós-v11 — 27/10/2026

[Relatório operacional](s49-operational-reliability-review.md): seis rodadas
DNS/HTTPS/admin sem falhas e readback atual TERMINATED/zero operações, scheduling
consumido de 14:38:30Z/STOP preservado. Reserva de 90 s insuficiente historicamente;
180 s acomoda o observado com folga pequena, 240 s recomendados prospectivamente
e verificados offline sem alteração de produção. Recovery Plan privado pronto,
autorização A pendente; GO apenas para esse gate, B NO-GO. Os 248 arquivos
históricos e o resultado original v11 permanecem intactos. Nenhuma nova LIVE.

## Correção temporal pós-v8 — 26/10/2026

Estado: **TEMPORAL GATE CORRECTED / VERIFIED OFFLINE; NEW AUTHORIZATION PENDING**.
A operação v8 não será repetida. Nenhum modelo, prompt, parser, parâmetro, contrato
científico ou mecanismo de recuperação semântica foi alterado.

### Causa e limite da evidência histórica

O operador acionou o entrypoint antes da janela: S41 iniciou às
14:29:36.767064 UTC para start mínimo 14:30:00 UTC. A execução prematura foi um
erro de ordenação, não uma autorização para antecipar. O relato inicial atribuiu
o bloqueio a SESSION_START_NOT_YET_AUTHORIZED; a reprodução determinística corrige
essa atribuição: S42.open verifica DEADLINE_MISMATCH **antes** de start_gate.

S41 calculou min(deadline absoluto, início + 2310 s), resultando em
15:08:06.767064; subtraindo a reserva de 300 s, obteve STOP 15:03:06.767064.
S43 exigia STOP 15:03:30.000000. A condição de S42 falhou antes de describe/start_gate
e START_INTENT. O recibo não preservou a primeira exceção: o finally converteu
NOT_OPENED em UNCONFIRMED e substituiu o motivo. Portanto, esta é a primeira
rejeição **reproduzível pelo código e timestamps**, não stderr recuperado.

O recibo v8 reaberto com o verificador do commit original 8eeef2c continua
SHUTDOWN_UNCONFIRMED / calls=0 / sem resultados de agentes. Não foi corrigido
retroativamente. A evidência administrativa independente confirma ausência de
start/SSH/geração e VM TERMINATED; não converte o recibo em sucesso LIVE.

### Sequenciamento

| Ponto | Antes | Agora |
| --- | --- | --- |
| Entrada concreta | Preflight permitia preparação antes do início | Preflight de planejamento continua read-only; execute exige janela e reserva |
| Exclusividade antes da mutação | Não havia claim local antes de set-scheduling | execution-intent exclusivo antes de scheduling; nenhuma repetição após incerteza |
| Autorização S41 | Output/used-marker antes do gate temporal | Callback antes do preflight e novamente antes das escritas |
| Armamento | Watchdog podia sobreviver a rejeição pré-start | Limpeza do processo próprio no caminho prospectivo sem claim |
| Abertura | Falha pré-start aparentava shutdown incerto | ABORTED/NOT_OPENED somente sem calls e com prova de ausência de claim |
| START_INTENT/start incerto | STOP obrigatório | Preservado; teste concreto confirma STOP mesmo após timeout de start |
| Regeneração | Proibida | Proibida; nenhum retry/fallback novo |

A reserva é local e append-only, não exactly-once distribuído. Rejeição antes da
janela não cria output, audit, used-marker, execution-intent ou resultado e não
espera automaticamente. Uma falha depois da reserva permanece consumida para
revisão, mesmo sem start. Não se apagam marcas para obter nova tentativa.

### Matriz de regressão e prontidão

| Gate | Estado | Evidência |
| --- | --- | --- |
| Antes, exatamente no início, depois e expiração | PASS offline | test_actual_window_boundaries_before_side_effects; relógio controlado |
| Reserva insuficiente | PASS offline | gate antes de qualquer claim/mutação |
| Ordem de rejeição v8 | PASS offline | test_v8_earlier_stop_precedes_start_gate |
| Duas invocações simultâneas | PASS offline | somente uma reserva e uma tentativa de scheduling; nenhuma repetição cega |
| Supervisor sem start | PASS offline | ABORTED/NOT_OPENED; cancelamento e limpeza próprios |
| Recibo falseando NOT_OPENED após geração | PASS offline | re-selagem não contorna o verificador |
| Start aceito com resposta incerta | PASS offline | CLI concreta registra START_INTENT, STOP e TERMINATED, zero transporte |
| CLI → S41 → S42/S43 → spawn → grafo/parser | PASS TEST ONLY | preflight/open/close reais, fronteiras cloud/guest/HTTP/embeddings substituídas |
| Caminho legado S41 | PASS offline | sem callback mantém a rejeição pré-open histórica |
| VM/scheduling/firewall | PASS read-only | 26/10 15:27:37 UTC, identidade exata, TERMINATED, zero operações |
| Recuperação pós-v8 | PENDING | scheduling vencido 15:08:30Z/STOP presente; nova aprovação A obrigatória |
| Sessão futura | PENDING | fingerprints novos, proposta independente e aprovação B |
| Inferência válida A05/A06/A08 | PENDING | testes controlados não são inferência real |
| Ciência/A09 | NÃO PROMOVIDOS | nenhuma avaliação científica ou novo resultado LIVE |

O fingerprint administrativo observado é
8260d240c9ae488de826f70b2911e084d70802a573a97adafb8e47dcb7b7b5f8.
A baseline sem os campos consumidos permanece
b3427bce8b65a2b6413fdd34685cf9d80b2ef1d5565d8489d97efb50559f0373.
Firewall canônico observado: bb298e7033e7823aad0a8935524f7b750cc442d752057b821eea060472471254.
A baseline limpa é uma projeção para o próximo plano: **não foi restaurada**.

Os históricos v3–v8 foram fingerprintados antes do trabalho; a conferência final
é registrada em development. Novos planos devem incorporar os arquivos S41/S42/S49
alterados, jamais substituir verificadores antigos para forçar aceitação.
O workflow Quality permanece Python/frontend, sem deploy ou operações GCP.
Publicação de engenharia e autorização LIVE são decisões distintas.


## Regressão integrada do entrypoint após v5

`test_versioned_module_driver_through_spawn_and_transport` inicia o comando real
`python -m s49.operational_driver` em subprocesso isolado. O harness
`tests/s49_driver_boundary.py` substitui administração/controle cloud, embeddings
e resposta HTTP por fronteiras TEST ONLY; sockets externos e criação de GCloud
falham fechados. O supervisor S41, `spawn`/Pipe, grafo, parser, persistência e
verificador são reais. Três workers distintos percorrem A05/A06/A08; falha de
transporte interrompe downstream; wrapper inseguro falha antes de efeitos; nova
execução não abre outra sessão nem gera novamente. Nenhuma inferência real é
demonstrada por essa prova.

A lacuna era a falta dessa composição em um único teste, não um novo defeito
comprovado no runtime publicado. Não houve alteração de código de produção,
modelo, prompt, parser ou contrato. O preflight dos artefatos prospectivos v6 foi
exercitado separadamente com baseline administrativa projetada e aprovações de
teste somente em memória; autorizações efetivas continuam PENDING. O readback
administrativo de 25/10 às 19:42 UTC confirmou a VM exata TERMINATED, scheduling
consumido de 16:38:30Z/STOP, zero operações pendentes e billing ativo.

| Critério | Estado | Evidência e limite |
| --- | --- | --- |
| Entrypoint → spawn → grafo → parser → persistência | PASS offline | Comando versionado e três filhos; respostas controladas |
| Wrapper e reutilização | PASS offline | Bloqueio antes de nova abertura/geração |
| Falha de transporte | PASS offline | A06/A08 SKIPPED, fechamento pelo supervisor |
| Planos v6 e projeção temporal | PASS TEST ONLY | Artefatos efetivos; aprovação real ausente |
| Recuperação e nova sessão | PENDING | Duas autorizações novas obrigatórias |
| A05/A06/A08 LIVE válidos | PENDING | v5 permanece abortado; v4 inválido preservado |
| Avaliação científica | PENDING | Sem anotações, métricas ou promoção de gates |

O dossiê v6 é independente dos planos consumidos. A leitura selada das entradas
antigas para validação prospectiva não equivale a revalidar os recibos antigos
com fingerprints atuais. Publicação e execução permanecem dimensões separadas.

## Resultado posterior v5

A prontidão offline não se converteu em convergência LIVE. A sessão v5 foi
iniciada por wrapper efêmero apesar do contrato exigir o entrypoint versionável;
o `spawn` reimportou o wrapper e falhou antes do transporte. A05 ficou
`EXECUTOR_FAILED`, A06/A08 `SKIPPED`, VM `TERMINATED`. A correção posterior
rejeita esse launcher antes de qualquer mutação. Parecer atual: engenharia
parcial publicável; **S49 LIVE CONVERGENCE NOT VERIFIED**.

## Reauditoria pós-LIVE v4 e correção prospectiva

A sessão v4 executou A05 LIVE, transmitiu dois chunks e recebeu resposta do
`gpt-oss-20b`. O par contextual retornado não correspondia aos pares enviados nem
a outro campo/hash dos chunks; `INVALID_CONTEXT_REFERENCE` interrompeu o grafo,
A06/A08 ficaram `SKIPPED` e `TERMINATED` foi confirmado. Recibos privados não
foram modificados.

| Gate | Estado | Evidência | Limite |
| --- | --- | --- | --- |
| Causa raiz | PASS | resposta/contexto privados + reprodução do parser | Par inventado/recalculado; motivo interno do modelo não observável |
| Allowlist explícita | PASS offline | `s49.protocol.request/context_references` | Ainda requer nova prova LIVE |
| Gate pré-POST | PASS offline | `GraphPorts.invoke/verify_access` | Não é mecanismo de reparo |
| Parser fail-closed | PASS | desconhecida, ID/hash divergentes, duplicada, ausente e malformada rejeitadas | Nenhum fuzzy matching |
| Boundary real | PASS offline | `LiveExecutor → spawn → HttpTransport` em loopback | Resposta controlada, sem modelo/GCP |
| Rota A05/A06/A08 | PASS offline | suíte S49 e regressões S41–S49 | A06/A08 LIVE continuam pendentes |
| Persistência/reabertura | PASS offline | recibos exclusivos e consulta sem análise | Software novo invalida planos anteriores |
| Histórico v4 | PASS | hashes/recibos privados preservados | Correção não revalida saída v4 |

Parecer: **READY_FOR_NEW_LIVE_AUTHORIZATION**, condicionado a novo Recovery Plan,
dossiê, fingerprints, janela, grant reaberto e aprovações independentes. Prontidão
técnica não concede autorização operacional.

## Matriz de divergências documentais do fechamento

| Divergência | Estado anterior | Correção corrente | Preservação |
| --- | --- | --- | --- |
| Publicação S48 | trechos correntes ainda diziam que dependia de recibo externo | PUBLISHED / CI VERIFIED em `1a339819…`, Quality 40048511800, jobs `quality`/`frontend` success | evidência local e limites científicos S48 intactos |
| S49 v3 | podia ser confundido com ausência genérica de LIVE | abortado antes de resposta confirmada por falha de reimportação | autorização/recibos consumidos e imutáveis |
| S49 v4 | chamada real podia ser confundida com classificação aceita | chamada, POST, resposta produzida e recebida comprovados; parser e persistência válida falharam | `INVALID_CONTEXT_REFERENCE`, A06/A08 `SKIPPED`, shutdown preservados |
| Referência contextual | instrução v1 não isolava a allowlist canônica | protocolo `s49-exact-context-reference-v2`, cópia literal e gate pré-POST | parser continua fail-closed, sem reparo |
| Identidades | risco de ler adaptador como modelo | `s49-contextual-llama` = adaptador; `gpt-oss-20b` = modelo; llama.cpp = backend | identificadores persistidos não renomeados |
| A08 | risco de leitura abstrativa ou como S33 | sumarização extrativa orientada por LLM | método histórico S33 e evidências literais separados |
| Autorizações | hashes antigos podiam parecer reutilizáveis | v3/v4 `CONSUMED`; nova sessão `PENDING` até aprovações hash-bound | nenhum grant antigo é reaberto implicitamente |

## Auditoria pré-v4 (histórica)

Data: 2026-10-24. Escopo exclusivamente local; sem recuperação administrativa,
start, SSH/IAP, geração, commit, push ou CI remoto. Autorizações mantidas pendentes.
Baseline Git `1a339819383fab8bb90aa1146a2faec5859112ae` em main; correções S49
estão no working tree, índice vazio. [Contrato](s49-generative-convergence-v1.md).

## Matriz técnica

PASS significa conferência offline; não significa autorização nem execução LIVE.

| Ponto | Estado | Evidência de código/teste | Contrato e limite |
| --- | --- | --- | --- |
| 1. Semântica RAG | PASS | s48.graph.access_effect vs s49.graph.GraphPorts; test_complete_same_graph_reopen_and_no_rag | S49 RAG e proveniência: false refere-se ao envio; S48 instrumenta acesso textual distinto |
| 2. A08 | PASS | s49.protocol.parse; test_complete_literal_summary_blocks_negation_removal | S49 Agentes: extrativa orientada por modelo, não paráfrase nem método S33 |
| 3. Identidade | PASS | s49.protocol.configuration/parse; test_worker_model_identity_mismatch | Adaptador s49-contextual-llama; pesos gpt-oss-20b; backend llama.cpp; identidades não renomeadas |
| 4. Shutdown consolidado | PASS após correção | s49.verification.inspect/bundle_summary; test_supervisor_resealed_inconsistencies_rejected | Recibo final obrigatório; PENDING do bundle não é closure; simulação não prova VM encerrada |
| 5. Referências contextuais | PASS | GraphPorts.verify_access, SyntheticExecutor, testes de modo/adulteração | Citações da demo têm proveniência SIMULATED, não inferência real |
| 6. Plano LIVE | PASS para artefatos; autorização PENDING | session.reopen, operational.preflight, fingerprints e projeção temporal | Dossiê substituído prospectivamente após correção; TEST ONLY não concede aprovação |
| 7. Privacidade/integridade | PASS | inventário antes/depois, storage.seal/private, diff/índice | Históricos preservados; software original arquivado; dados privados ignorados |
| 8. Aceite por agente | PASS | agents(), testes de parada/falha, query sem análise | A05/A06/A08 separados; downstream SKIPPED ou evidência indisponível explicitamente |

## Deficiência comprovada e correção mínima

A consulta CLI anterior retirava o estado do grafo sem oferecer seleção do recibo
supervisor ou resumo por agente. O verificador supervisor S49 conferia COMPLETE,
mas não revalidava observações de identidade/orçamento, ordenação temporal,
coerência SHUTDOWN_UNCONFIRMED e igualdade de chamadas em sessão completa.
Recibos resealados com contagem reduzida ou observação de runtime divergente
podiam passar por essas verificações omitidas, mesmo que os hashes fossem válidos.

Correção limitada a verification.py/__main__.py: reutilizar Observation/Limits S41,
validar os vínculos da sessão, expor os estados por nó e separar grafo de encerramento.
Regressões cobrem adulteração com hashes recalculados (observações, shutdown,
contagem e tempo), irrelevância/abstenção com downstream SKIPPED e consulta de
bundle sem recibo. Não há mudança de prompt, parser, parâmetros, executor,
grants históricos, infraestrutura ou StateGraph.

Os outros esclarecimentos são documentais. S49 não prometia a medição textual S48;
não adicionar retroativamente `accessed` aos recibos. A identidade do adaptador
não nomeia pesos Meta Llama. A08 conserva o método s49-llm-evidence-summary.

## Planos e preservação

O dossiê anterior de hash
`d3e39cb1915bc48a7b2163391d49f22d2b1ce1655139881bbf9da8e9e995f24d`
fica **OBSOLETO PARA EXECUÇÃO** pela mudança do fingerprint de software, mantendo
seus bytes e ausência de aprovação. Não foi consumido. Uma cópia privada dos
233 arquivos de software anteriores permite a reabertura das demonstrações antigas
sem contornar o gate de fingerprint. Novo dossiê/planos são artefatos independentes;
qualquer aprovação futura deve usar exclusivamente os novos hashes.

Janela ainda proposta: 24/10 às 14h BRT/17h UTC; STOP17:33:30,
terminationTime17:38:30, teto17:40, incidente17:45. Uma inicialização, até2400s,
US$1, até três chamadas, zero retries/fallback. Mesma fonte e contexto autorais;
grants locais não autorizam envio externo automaticamente. Tarifa atual não
reconfirmada. Readback de 11:54 UTC é histórico desta preparação, não prova do
estado no momento de uma mutação futura. Não houve nova consulta GCP nesta auditoria.

## Parecer

**READY_FOR_AUTHORIZATION** no escopo técnico offline, condicionado aos checks
e hashes registrados no fechamento em [development](development.md#s49--auditoria-final-direcionada).
Não é GO operacional. Recuperação e sessão/grant exigem duas aprovações reais,
preflight efetivo atualizado, janela viável, baseline limpa/readback, segurança,
watchdog e reserva de shutdown. Atestação guest e sucesso de A05/A06/A08 somente
poderão ser declarados após operação autorizada. Nenhuma promoção científica.

## Resultado operacional posterior

A sessão autorizada `s49-live-graph-20261024T163000Z-v3` consumiu esta prontidão.
Recuperação, start único, proteção administrativa e shutdown funcionaram; o grafo
executou preparação/retrieval e incluiu contexto. O driver efêmero privado foi
reimportado por `multiprocessing spawn` sem guarda de entrypoint, e A05 falhou
`EXECUTOR_FAILED` antes de resposta confirmada. A06/A08 ficaram `SKIPPED`.
Supervisor e readback independente confirmaram `TERMINATED`. Assim, o parecer
prospectivo não vira sucesso retrospectivo: `LIVE GENERATION NOT VERIFIED`, sessão
e autorizações consumidas, sem publicação automática.

## Recuperação offline posterior da falha `spawn`

A inspeção do wrapper privado preservado confirmou a causa: ele analisava argumentos
e chamava `s49.operational.execute` no corpo do módulo. O target LIVE
`s49.executor.worker` já era de módulo, importável e recebia somente payload e
caminho da chave; não executava preflight. Ao criar o filho, `spawn` reimportou o
entrypoint privado e repetiu `execute → preflight`; o gate correto rejeitou o audit
existente com `OUTPUT_MUST_BE_NEW_AND_INDEPENDENT`.

A correção versionável adiciona `s49.operational_driver`, sem valores privados e
com guarda `__main__`. `SpawnSimulatedExecutor` comprova a mesma fronteira S41 em
modo offline: três PIDs filhos executam A05/A06/A08, enquanto A07/A09, persistência
e consulta permanecem no mesmo grafo/contratos. Instrumentação confirmou import
sem preflight, sem reserva de diretório e sem mutações. Casos negativos preservam
falha fechada para import inseguro, pickle, processo, IPC, timeout, cancelamento,
resposta inválida, audit existente e sessão reutilizada.

Todos os hashes prospectivos anteriores ficam inválidos pelo novo fingerprint de
software. Nenhum dossiê, Recovery Plan, Shutdown Plan, grant ou autorização novos
foi preparado nesta tarefa. Parecer atual: **READY_FOR_NEW_LIVE_AUTHORIZATION** no
escopo técnico offline; a autorização v3 continua `CONSUMED` e S49 LIVE continua
`NOT VERIFIED`.

## Matriz de fechamento FIX-01…FIX-18

| Gate | Estado | Evidência objetiva |
| --- | --- | --- |
| FIX-01 — reconstrução v3 | PASS | recibos privados reabertos e wrapper preservado inspecionado sem alteração |
| FIX-02 — causa mínima | PASS | reimportação do entrypoint sem guarda reproduz a chamada indevida de preflight |
| FIX-03 — import seguro | PASS | `s49.operational_driver` mantém execução sob `main()`/`__main__` |
| FIX-04 — target serializável | PASS | workers no escopo de módulo e regressões de pickle/importabilidade |
| FIX-05 — ausência de side effects | PASS | instrumentação de import confirma zero preflight, diretório ou mutação |
| FIX-06 — exclusividade | PASS | audit existente e sessão consumida continuam rejeitados |
| FIX-07 — supervisão S41 | PASS | executor simulado opt-in atravessa `s41_p.supervision.attempt()` real |
| FIX-08 — três subprocessos | PASS | A05/A06/A08 concluídos por três PIDs `spawn` distintos |
| FIX-09 — falhas fechadas | PASS | pickle, morte, EOF, IPC inválido, timeout e cancelamento cobertos |
| FIX-10 — regressões dirigidas | PASS | 468 passed, 1 opt-in skipped |
| FIX-11 — reabertura independente | PASS | bundle novo reaberto por subprocesso separado, sem reexecução |
| FIX-12 — históricos | PASS | recibos v3 permanecem imutáveis e exigem verificadores/fingerprints originais |
| FIX-13 — contrato | PASS | estados offline, LIVE não verificado e planos obsoletos explicitados |
| FIX-14 — rastreabilidade | PASS | causa, limites, proveniência e sequência A05/A06/A08 documentados |
| FIX-15 — privacidade | PASS | varredura sem segredos; `data/*` privado e fora do índice |
| FIX-16 — qualidade completa | PASS | 2.173 testes, Ruff, mypy, compileall, pip, links e diff aprovados |
| FIX-17 — fronteira operacional | PASS | zero GCP, SSH/IAP, HTTP real ou geração nesta recuperação |
| FIX-18 — estado final | PASS | recuperação offline verificada; nova autorização LIVE ainda necessária |

## Pós-v10 — investigação forense e diagnóstico prospectivo

A sessão `s49-live-graph-20261026T224500Z-v10` permanece **ABORTED /
GRAPH_INCOMPLETE / TERMINATED**, com uma tentativa lógica, zero retry/fallback.
Esta investigação é offline: não consulta nem modifica a GCP, não repete A e não
prepara outra janela. A baseline de software da execução foi
`7c486a8e8a6e0bb2404c1b5495bb159dd9c5eea4`.

### Evidência e limite da causa-raiz

Foram encontrados seis arquivos no output (recibo supervisor, referência do grafo,
plano, índice, resultado e recibo do grafo) e quatorze arquivos na auditoria
operacional. Não existem nesse conjunto log individual do worker, stderr do filho,
PID/exit code, resposta HTTP de geração ou recibo de POST. O verificador original
reabriu a v10 antes da alteração de software; uma cópia privada dos 234 arquivos
fingerprintados permite manter esse verificador sem substituir hashes históricos.
Os 214 arquivos históricos S49 existentes foram fingerprintados antes das edições.

| Fronteira | Evidência v10 | Conclusão |
| --- | --- | --- |
| Driver/S41 | plano/autorização vinculados, execution-intent, recibo supervisor | Comprovada; entrypoint versionado foi invocado |
| Start/SSH/HTTP de diagnóstico | START_INTENT, timestamp GCE, 503, 200, Bearer e modelo | Comprovada; não constitui POST generativo |
| Preparação/recuperação/grafo | plano, índice, trace e resultado persistidos | Comprovada |
| A05 executor | `calls=1`, tentativa construída, `ContractError`, duração 31,876598 s | Payload e reserva de tokens atravessados; slot incrementado |
| Spawn/Pipe | nenhum PID, código de saída ou evento do filho persistido | Não comprovada individualmente; `calls` é incrementado antes de `attempt()` |
| POST/resposta/usage | response/access nulos | Desconhecido, não prova de ausência de envio |
| Parser de tarefa | nenhuma resposta retornada por `consumer.invoke` | Não alcançado no fluxo normal do nó; validação de completion no filho é desconhecida |
| A06/A08 | SKIPPED, sem tentativa | Corretamente bloqueados |
| Persistência/shutdown | hashes reabertos; supervisor TERMINATED em 22:52:10 UTC | Comprovados; readback independente histórico confirmou a VM e zero operações pendentes |

**Causa operacional específica: indeterminada nos registros existentes.** A exceção
registrada é `ContractError`. `InferenceError` herda de `ClassificationError`, não
de `ContractError`; portanto não é correto atribuir diretamente esta evidência a
um timeout HTTP, rejeição do modelo ou erro retornado pelo worker. A janela de
31,877 s do nó também não demonstra expiração do limite de worker de 185 s.
Possibilidades compatíveis incluem gate reaberto no pai antes/durante o worker,
validação IPC ou validação de usage/Generation depois da resposta. Nenhuma delas
foi comprovada como causa histórica. O slot consumido tampouco prova que
`worker.start()` ocorreu. O relatório operacional anterior que dizia “worker
acionado” deve ser lido como chamada lógica ao executor, não como evidência de PID.

A causa da **perda de diagnóstico** é comprovada no código original: o nó S48
conserva apenas o nome da classe da exceção e `EXECUTOR_FAILED`; `LiveExecutor`
repropaga erros sem recibo específico; o supervisor cancela o filho em `finally`
sem persistir PID/exit code; o worker não publica marcos anteriores ao resultado.
Não se atribui a falha ao modelo nem se reconstrói artificialmente uma resposta.

### Correção mínima

`extensions/s49/diagnostics.py` mantém eventos privados exclusivos/selados e um
recibo separado vinculado ao hash do plano, etapa, agente e número da tentativa.
O supervisor S41 oferece callback opt-in; o comportamento histórico sem callback
continua usando o protocolo anterior. O mesmo Pipe transporta eventos pequenos
antes da mensagem final, sem criar outro executor/grafo. São registrados spawn,
gate do pai, timeout/IPC, exit code e eventual cancelamento pelo pai. Exit code
após cancelamento não é apresentado como término natural do filho.

O transporte S37 recebe observer opcional para conexão, request enviado, headers e
corpo recebido. “Request enviado” significa retorno de `connection.request`,
não confirmação de recebimento pelo backend. O worker distingue inicialização do
cliente, transporte e completion; o parser S49 registra sua própria rejeição.
Usage só é registrado quando observado e estruturalmente íntegro, inclusive se a
completion for rejeitada. Falhas de persistência do grafo permanecem falhas e
preservam eventos já gravados, quando o armazenamento continua disponível.

A sanitização utiliza códigos/tipos permitidos e campos tipados. Não grava
mensagens livres, traceback, Bearer, caminhos de chave, prompts, payloads, corpo
HTTP ou reasoning. Códigos desconhecidos viram `UNCLASSIFIED_ERROR`, preservando a
etapa e o tipo permitido. Até 256 eventos por sessão; exceder o limite falha
fechado. Falha do armazenamento pode impedir o fechamento do próprio journal:
ausência de recibo significa diagnóstico parcial, nunca integridade presumida.
Perda completa do pai/host ou do Pipe pode impedir a entrega do último evento;
não existe garantia de durabilidade distribuída.

O verificador exige o journal para resultados LIVE novos e revalida seus selos,
lista de arquivos e vínculo ao plano. Ele não transforma falha em sucesso. As
mudanças de fingerprint tornam os planos antigos incompatíveis com o software
novo; v3–v10 exigem os verificadores originais. Nenhuma autorização é reutilizada.

### Regressões e continuidade

Testes do entrypoint real atravessam supervisor, spawn/Pipe, grafo, parser,
persistência e reabertura, substituindo apenas fronteiras externas por TEST ONLY.
Cobrem sucesso, inicialização HTTP inválida, conexão, HTTP 403, timeout, JSON
inválido, saída abrupta do filho e falha ao persistir resultado depois de resposta
válida. Testes dirigidos cobrem EOF/Pipe, timeout do worker, gate do supervisor,
limpeza, sanitização e adulteração de hashes. Falha A05 mantém A06/A08 SKIPPED;
resultado parcial não promove A09. Recibos LIVE de fixtures temporárias de teste
não são evidência de inferência real. Resultados finais dos checks em
[development](development.md#s49--diagnóstico-offline-pós-v10).

Não houve readback GCP novo nesta investigação. O último estado efetivamente
observado em 26/10 foi TERMINATED, scheduling consumido `23:23:30Z/STOP`; isso não
atesta o estado atual. Próxima execução depende de: diagnóstico offline aprovado,
publicação autorizada/Quality, leitura administrativa atual, Recovery Plan e
aprovação A se o scheduling continuar presente, dossiê independente com software
atual, janela viável e autorização B. Não foi preparado novo plano nem concedida
prontidão operacional automática. Guia NOT FROZEN; avaliação científica NOT PERFORMED.

## Pós-v11 — falha pré-grafo e encerramento tardio

A [investigação dedicada](s49-pregraph-forensic-v11.md) recupera evidência DNS nos
logs locais, separa causa primária de cleanup e preserva o resultado histórico.
A v11 não executou grafo nem geração; o readback TERMINATED ocorreu após o teto.
Correções prospectivas exigem fingerprints novos e revisão da margem de shutdown.
Nenhuma recuperação, janela ou inferência nova foi autorizada nesta investigação.

## S49 v12 — prontidão instrumentada para revisão B

### Baseline e infraestrutura

Preparação em 27/10/2026 sobre `main == origin/main ==
9e467d81a4766b287f47d46ed059810509f4c2cb`, divergência 0/0 e árvore limpa antes
dos registros documentais. O software canônico S49 tem SHA-256
`0ea94a3d3850858a2c241c643aa30d6509f80fe7f89cb50dda71788d4f2c0150`.
A recuperação A pós-v11 permanece consumida: uma mutação, zero gerações e readback
independente SHA-256
`7c9f6f26c37e0223cc0da119c4b7f00c9016b22a5e747a893dd23bb5ad24c008`.

Seis rodadas entre 19:53:31 e 19:56:03 UTC produziram 18/18 resoluções DNS,
6/6 respostas HTTPS/TLS e 6/6 describes autenticados. Latências DNS observadas:
0,002456–0,155841 s; HTTPS total 0,295335–0,327440 s; describe
1,937476–2,104198 s. O 404 na raiz Compute é apenas evidência de transporte/TLS.
Readback final SHA-256
`75d7716fa19868b4abd7b49d1605431bf5a1f20a495e5659d24cb18228279fe4`
confirmou a VM exata `TERMINATED`, zero operações, billing ativo, scheduling
limpo e firewall
`bb298e7033e7823aad0a8935524f7b750cc442d752057b821eea060472471254`.
A amostra de cerca de 159 s não garante conectividade durante 40 min.

### Janela, dossiê e limites

Janela proposta, ainda não autorizada: 27/10/2026 às 22:30 UTC / 19:30 BRT.
STOP lógico 23:01, GCE STOP/watchdog/deadline S41 23:06, teto rígido 23:10 e
acompanhamento de incidente até 23:15 UTC. Assim, `L=t0+1860`, `G=t0+2160` e
`H=t0+2400`: 300 s entre L e G e 240 s entre G e H. Os validadores S41/S42/S43,
Shutdown Plan e watchdog aceitaram a projeção; atraso não desloca os marcos.

Dossiê privado: `data/s49-live-graph-20261027T223000Z-v12/`.

| Artefato | SHA-256 |
|---|---|
| Dossiê | `ff0fc2e301c788a792e4a11f5af1391a1707388db4c544c105b2fa59ad538514` |
| Shutdown Plan | `05b4b7292d063ac017f051b7aa24d088b64c73b6db14987b6ec959647cc21b37` |
| Config S42 | `9d400fbfb6e087a3f8e237545c7e393285af398146c2a2a726f128d20da7d8d7` |
| Graph Plan | `a4ac392ef7bada3f9317fd1866348fa222ada44eff54113b0f5822cf229ecbb5` |
| Watchdog lease | `143797540c1aa88e2d56ce6a7d7ece64bae986af95cbc54e5528d0b695c6fa65` |
| Diagnósticos | `fca12d07ca7538a83fbdd911e7e7ccb034c0a54fc57adec834f8d459d3670b07` |
| Entrada autoral | `84a0f40e1aa5befe145baafc19d18dd5508b6b2a651f2fd3999cacf41bc737d0` |
| Contexto do grant | `3b208af6d3b2113a7abb4c0ab40203ecccd41c0bf45625807ef653794d5168e0` |
| Índice/contexto | `2a06394fb04dbeca3eb2b799d3f44c4c1b69d36e0fd1873a23b829212f5bdfc9` |

Mantidos: `gpt-oss-20b`, temperatura 0, seed 37, 1.024 tokens de saída por
chamada, 60.000 totais, HTTP 180 s, worker 185 s, uma inicialização, até três
chamadas condicionais A05→A06→A08, zero retries/fallback, 40 min e US$ 1.
O orçamento não é corte automático de cobrança.

### Instrumentação, preflight e qualidade

O vínculo diagnóstico reutiliza lifecycle S41 e journal S49: primeira falha
separada de cleanup, eventos ausentes não viram sucesso e falha de persistência
permanece falha. As fronteiras cobrem preflight/start/RUNNING/SSH/health/modelo/
guest/grafo e attempt/spawn/Pipe/transporte/completion/parser/persistência. Os
eventos são privados, limitados, sanitizados e ligados ao Graph Plan; `request_sent`
não prova recebimento pelo backend.

O preflight dos artefatos efetivos passou com aprovações somente em memória e
fronteiras externas TEST ONLY, relógio virtual em 22:30:01 UTC, zero mutações,
zero arquivos de autorização e zero gerações. O lease observado coincidiu com o
artefato prospectivo. Regressões S41/S42/S43/S49: 392 passaram no sandbox; o único
teste que abre socket loopback foi bloqueado por `PermissionError` ambiental e
passou isoladamente com permissão de loopback, totalizando 393 cenários aprovados.
Isso não é evidência LIVE.

| Gate | Estado | Evidência / risco residual |
|---|---|---|
| Git/software | PASS | baseline publicada e fingerprint canônico atual |
| VM/baseline | PASS | TERMINATED, zero operações, scheduling limpo |
| DNS/admin | PASS limitado | 18/6/6 sem falha; amostra curta |
| Dossiê/hashes | PASS | selado e reaberto em diretório privado ignorado |
| S41/S42/S43 | PASS offline | projeção única sem `DEADLINE_MISMATCH` |
| Shutdown 240 s | PASS prospectivo | não garante término do STOP |
| Watchdog | PASS offline | lease G→H de 240 s, ainda não armado |
| Grant | PASS estrutural | adoção explícita B continua pendente |
| A05/A06/A08 | PASS de plano | inferência válida continua não demonstrada |
| Persistência/diagnósticos | PASS offline | falha completa de host ainda pode perder último evento |
| Privacidade/históricos | PASS | artefatos privados fora do Git; históricos não reescritos |
| Autorização B | PENDING | nenhum arquivo efetivo criado ou consumido |

Decisão: **READY_FOR_B_REVIEW**. Isso não significa autorização operacional.
Sem B explícita vinculada aos hashes, continuam proibidos scheduling, START,
SSH/IAP e geração. A05/A06/A08 LIVE válidos, convergência, A09 e avaliação
científica permanecem não comprovados.

## S49 v13 — rollover temporal para revisão B

### Preservação e baseline

A v12 permanece selada, sem autorização B, scheduling, START, SSH/IAP ou geração.
O rollover não altera seus arquivos nem converte sua prontidão em execução. A v13
usa o mesmo software publicado SHA-256
`0ea94a3d3850858a2c241c643aa30d6509f80fe7f89cb50dda71788d4f2c0150`,
entrada autoral, índice/contexto e grant; somente os artefatos dependentes da
sessão e dos tempos foram regenerados.

Seis amostras somente leitura entre 20:12:44 e 20:15:16 UTC de 27/10 produziram
18/18 resoluções DNS, 6/6 respostas HTTPS/TLS e 6/6 describes autenticados.
Readback final às 20:15:21 UTC, SHA-256
`b0d1bf54ea9b3ac33ff4e6d74b4150acfe150a95730dde5d933e5d44b5643677`,
confirmou VM `TERMINATED`, zero operações pendentes, billing ativo, scheduling
limpo e firewall
`bb298e7033e7823aad0a8935524f7b750cc442d752057b821eea060472471254`.
A amostra curta não prova disponibilidade durante 40 minutos.

### Janela e artefatos v13

Sessão proposta: `s49-live-graph-20261027T203000Z-v13`. Início mínimo 20:30 UTC
/ 17:30 BRT; STOP lógico 21:01 / 18:01; GCE STOP, watchdog e deadline S41 21:06
/ 18:06; teto rígido 21:10 / 18:10; acompanhamento de incidente até 21:15 /
18:15. Logo, `L=t0+1860`, `G=t0+2160` e `H=t0+2400`, preservando 300 s L→G e
240 s G→H. Atraso não desloca nenhum marco; reserva insuficiente bloqueia.

Dossiê privado ignorado pelo Git:
`data/s49-live-graph-20261027T203000Z-v13/`.

| Artefato | SHA-256 |
|---|---|
| Dossiê | `697da55ce56b7bf35ddb6be62383789624e37155e4ba9cc8ae95e55a3abaf744` |
| Shutdown Plan | `7bab9a840104355ed32495449060b7c76aa6524f7d534e7886421d711f3512b3` |
| Config S42 | `4bb69e34b2e0561b3cb6bea3db73156bfd8db74cd5bd8c1c92d8c8471cc92aa1` |
| Graph Plan | `6eca169f55d7e30492e4a854ccb7310085a33d0716d45453dc8b8d5a98156c5f` |
| Watchdog lease | `074be5638d3543fef31b69ed5c95e8ccfeb850384dc41b104df5bf9bb82e9ad8` |
| Diagnósticos | `2e6ce25dc5f83bf566e478dad04b6c8bf4470e504a85c7f180ad05e66a8b5c2e` |
| Checkpoint B pendente | `4bbe64a5ad730adcf4c46412ce1fdac350e2ce03176de16104a39dd6d03512f0` |
| Manifesto de hashes | `457f3b6c9f7ae640db88c56ba7df979aac040210ce36ad10868f6eb0ee3e838d` |
| Entrada autoral | `84a0f40e1aa5befe145baafc19d18dd5508b6b2a651f2fd3999cacf41bc737d0` |
| Contexto do grant | `3b208af6d3b2113a7abb4c0ab40203ecccd41c0bf45625807ef653794d5168e0` |
| Índice/contexto | `2a06394fb04dbeca3eb2b799d3f44c4c1b69d36e0fd1873a23b829212f5bdfc9` |
| Readback administrativo normalizado | `969f76ce9c94dc999c0fb47af0f5e878bf657e42586c827c7fb29d8c71de6273` |

Limites preservados: uma inicialização, até três chamadas condicionais
A05→A06→A08, `gpt-oss-20b`, temperatura 0, seed 37, 1.024 tokens de saída por
chamada, 60.000 totais, HTTP 180 s, worker 185 s, zero retries/fallback, até
40 minutos e US$ 1. O orçamento não é corte automático de faturamento.

### Verificação e decisão

O preflight dos artefatos efetivos passou com fronteiras externas e autorizações
somente em memória TEST ONLY: zero mutações, zero arquivos de autorização e zero
chamadas. Um primeiro recibo TEST ONLY preservado trazia por engano o rótulo de
schema v12; ele foi supersedido de modo append-only por
`s49-v13-test-only-preflight-v1`, sem efeito operacional. O verificador confirmou
248 hashes históricos, permissões 0700/0600, dossiê ignorado, ausência dos
diretórios de output/audit e autorização B `PENDING_NOT_CREATED`. Regressões
temporais dirigidas: 37 aprovadas. A primeira invocação do verificador fora da
venv falhou por ambiente antes de verificar; na venv canônica ele passou.

| Gate | Estado | Evidência / bloqueio |
|---|---|---|
| V12 e históricos | PASS | v12 intacta; 248 arquivos históricos idênticos |
| VM/baseline/firewall | PASS limitado | readback atual somente leitura; revalidar antes de operar |
| Projeção 300/240 s | PASS offline | horários absolutos; sem prorrogação |
| Planos/fingerprints | PASS | selados/reabertos e coerentes com software atual |
| Preflight prospectivo | PASS TEST ONLY | não concede autorização nem comprova LIVE |
| Privacidade | PASS | artefatos privados ignorados; output/audit ausentes |
| Autorização B | PENDING | nenhum arquivo efetivo criado ou consumido |
| Inferência LIVE/A09/ciência | NOT EXECUTED | zero chamadas e zero promoção |

Parecer: **READY_FOR_B_REVIEW enquanto os gates temporais aceitarem a reserva
restante; LIVE NOT EXECUTED**. Uma aprovação B deve adotar exatamente os hashes
v13, o grant `S49_AUTHOR_GRAPH_CLASSIFICATION_EXTRACTION_EVIDENCE_SUMMARY`, a
janela absoluta e os limites acima. Se a reserva deixar de ser admissível, a v13
expira sem execução e não pode ser reagendada automaticamente.

## Pós-v13 — convergência do contrato de autorização

A autorização v13 foi registrada antes da janela, mas o preflight canônico
rejeitou `SHUTDOWN_AUTHORIZATION_INVALID` antes de `execution-intent` ou qualquer
mutação. O plano continha a referência opaca `...EXPLICIT_APPROVAL_PENDING`; a
emissão manual do recibo a transformou em `...EXPLICIT_APPROVAL`. Readback
independente confirmou `TERMINATED`, zero operações, scheduling limpo e firewall
inalterado. Foram zero START, SSH e gerações; A05/A06/A08 não executados. A sessão
e autorização permanecem consumidas e imutáveis.

A [RCA dedicada](s49-authorization-contract-rca.md) comprova que a segunda string
não vem de código versionado. O comparador exato S43 permanece inalterado. O fluxo
prospectivo agora copia literalmente a referência do plano e valida os quatro
recibos reais, identidade, hashes, grant, limites, principal, expiração e consumo
antes de qualquer fronteira cloud. Planos novos usam binding neutro para evitar
que um rótulo de estado seja confundido com transformação autorizada. Nenhum
dossiê v14, janela, autorização ou operação LIVE foi preparado nesta correção.
