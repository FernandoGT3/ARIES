# S49 — auditoria final direcionada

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
