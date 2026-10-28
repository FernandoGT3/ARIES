# S49 pós-v15 — observação do supervisor e checkpoints privados

## Decisão e limites

A [forense v15](s49-v15-supervisor-forensics.md) permanece inconclusiva quanto à
causa da interrupção. A05 tem evidência histórica parcial de geração, A06 apenas
envio e A08 não iniciou. Não existem checkpoints retrospectivos nem recibo final
S41 reconstruído. As evidências originais exigem seu software original.

O supervisor continua em **foreground**, sob o entrypoint `s49.operational_driver`.
Não se introduziu um serviço persistente, reinício, `nohup` ou autorização para
continuar após a perda do operador. Um observador filho separado usa `spawn` e
um Pipe exclusivo: não recebe chave, payload, credenciais ou capacidade GCP. Sua
janela termina no teto absoluto aprovado, com máximo de 2.700 segundos; registra
no máximo uma observação a cada cinco segundos, além de início e término.

O observador nasce após o preflight e gate temporal, antes do claim e scheduling.
Os registros ficam em diretório privado exclusivo derivado do audit (`-observer`),
fora do dossiê selado e dos resultados. Cada registro é selado e append-only.
O primeiro registro deve ser persistido antes do sinal READY. Falha do observador
ou mudança do PPID do supervisor veta os gates seguintes. O controlador S41 mantém
STOP/cleanup; não se alteraram watchdog, contratos S41–S48 ou reservas 300/240 s.

## Processo, ownership e cancelamento

| Componente | Ciclo de vida e evidência | Limite |
| --- | --- | --- |
| Invocador/terminal | Dono da interação; supervisor em foreground | Uma desconexão não equivale necessariamente a sinal POSIX; comportamento depende do launcher. |
| Supervisor S41 no driver | PID/PPID/PGID/SID capturados; mudança de PPID veta novas operações nos gates | Cancelamento não é instantâneo durante I/O bloqueante; SIGKILL não executa finally. |
| Observador separado | Pipe exclusivo, identidade do supervisor e sessão/hash, timestamps, presença do PID e último canal aberto | Presença não prova progresso; PID pode estar zombie. Filho não pode obter `waitpid`/exit status do pai. |
| Workers S41 | Uma chamada condicional por worker, timeout/cancelamento/IPC existentes | Morte abrupta do supervisor pode deixar a chamada corrente terminar ou expirar; não autoriza outra chamada. |
| Watchdog S42 | Processo separado já existente, limitado ao lease e START_INTENT | Sobrevive à morte isolada do supervisor; depende do host e acesso administrativo. |
| gcloud/SSH | Grupos próprios, cleanup S42 preservado | Morte abrupta de todo o controlador pode impedir cleanup imediato; exige auditoria operacional. |
| GCE/guest | STOP absoluto e timer guest aprovados | Proteções independentes do launcher; não constituem prova de TERMINATED sem readback. |

`SUPERVISOR_CHANNEL_LOST` significa EOF observado, **não identifica** SIGKILL,
OOM, fechamento voluntário ou causa do término. `exit_code` e `termination_signal`
permanecem nulos quando não observáveis. Os testes que são pais do subprocesso
conseguem observar códigos negativos para sinais; isso não é transferido como
certeza para os recibos operacionais. `SUPERVISOR_REPORTED_FINISH` registra o que
o supervisor informou; o verificador do observador exige separadamente recibos
S41 e administrativos para atestar shutdown.

Se o observador morrer ou falhar ao gravar, a ausência de recibo agregado impede
alegar observação completa. O supervisor detecta processo morto nos gates e aborta.
Se supervisor e observador morrerem juntos, os eventos anteriores podem sobreviver,
mas a causa continua inconclusiva. Fechar a interação normal após o término não
reinicia nada. Perda de conexão real com o ambiente do operador não foi ensaiada;
os testes locais reproduzem EOF, sinais e troca de PPID, sem inferir comportamento
de todos os clientes SSH/IDE.

Uma futura execução totalmente independente do launcher exigiria outra decisão:
um dono externo capaz de observar exit status, canal explícito de revogação,
expiração, cleanup e supervisão do próprio dono. Essa mudança não foi implementada.
Esta observabilidade não remove os bloqueios operacionais nem autoriza v16.

## Checkpoints por agente

`graph/agent-checkpoints/{classification,extraction,summarization}.json` é criado
somente depois de `protocol.parse` e da verificação de acesso/transporte. Inclui
plano, proveniência, completion, access/usage, contexto e upstream, timestamp,
resultado validado, referências e hash do checkpoint predecessor. A gravação
exclusiva é imediatamente reaberta; falha impede avançar ao próximo agente.

`CONTRACT_VALIDATED` não significa relevância científica, aceitação humana ou
sessão concluída. O campo `session_shutdown=NOT_ATTESTED` é obrigatório. Em
SIMULATED, `endpoint_sent=false` continua explícito. Não se converte um checkpoint
em `graph/result.json`, `graph/receipt.json`, journal completo ou recibo S41.
A perda em A06 preserva A05 quando sua gravação foi confirmada, sem fabricar A06.

O leitor exige digest esperado fornecido pelo auditor, vínculo ao plano/software,
revalidação do snapshot, geração/acesso e parser. Não executa retriever, classificador
ou grafo. Selos locais detectam alteração em relação ao digest esperado; não são
assinaturas externas e não substituem a guarda privada de hashes confiáveis.
Os checkpoints não provam que o contexto foi causalmente útil nem qualidade RAG.

## Readback e recuperação proposta

Leitura administrativa de 28/10/2026 às 13:55:38 UTC confirmou a identidade exata
por `GCloud.describe`, VM TERMINATED e zero operações zonais pendentes. Scheduling
residual: `2026-10-28T13:26:00Z/STOP`. Fingerprints observados:

- Scheduling: `a88e8c844b015b203fe929d3e450b1fbe40e5fdf915cad7c63f9dd54e420e5cd`.
- Baseline projetada: `b3427bce8b65a2b6413fdd34685cf9d80b2ef1d5565d8489d97efb50559f0373`.
- Firewall: `bb298e7033e7823aad0a8935524f7b750cc442d752057b821eea060472471254`.
- Readback selado: `f1dc9a8d6868d4ed8c98ad90ca19048b2ebd4472caee4e2ef553c293053602a4`.
- Recovery Plan proposto: `8da2ead857ae095d2911184a6d34c1544fc1c8b8f7526e4f51875cf4cfdd4bea`.

Plano gerado por `prepare_scheduling_recovery`, reaberto e validado offline.
**A PENDING**: nenhuma autorização efetiva criada, nenhuma remoção executada.
Nova leitura de identidade, TERMINATED, concorrência, firewall e fingerprint é
obrigatória imediatamente antes da eventual mutação autorizada. Não há janela B.

## Condições para continuidade

Publicação e Quality CI exigem autorização própria. Recuperação A exige aprovação
específica do plano acima e revalidação atual. Só depois da baseline limpa e da
engenharia aprovada cabe preparar dossiê independente, janela e quatro recibos de
B. HTTP 180 s, worker 185 s, modelo/parâmetros, três chamadas condicionais, ausência
de retry/fallback e gates científicos permanecem inalterados.

## Matriz de evidências offline

| Item | Estado | Evidência e limite |
| --- | --- | --- |
| RCA v15 | INCONCLUSIVE | Nenhuma evidência nova identifica o sinal ou a causa do desaparecimento. |
| Observador separado | PASS offline | `observer.py`; início, identidades, canal, deadline absoluto, perda e verificação de selos. Bootstrap descontado do prazo. |
| Supervisor normal | PASS offline | Entrypoint real, fronteiras TEST ONLY, fechamento do observador e recibo S41. |
| SIGHUP/SIGTERM/SIGKILL durante A06 | PASS offline | Pai do teste observa -1/-15/-9; observador registra EOF inconclusivo, sem inventar o sinal. |
| Launcher encerrado | PASS offline | Launcher intermediário morto no teste; gate veta continuidade e S41 executa cleanup sintético. |
| Falha do observador | PASS offline | Morte e escrita exclusiva conflitante; gate/READY falham, recibo incompleto não é aceito. |
| Checkpoint A05 antes da perda em A06 | PASS offline | Completion, usage, parser e resultado reabertos; A06/A08 não fabricados. |
| Adulteração/escrita de checkpoint | PASS offline | Digest esperado e parser rejeitam alterações; falha de gravação impede downstream. |
| Recibo final/journal ausente | PASS offline | `SESSION_RECEIPT_UNAVAILABLE` e verificador do journal continuam fail-closed. |
| Watchdog e limites S41/S42/S43 | Preservados | Código não alterado; regressões existentes incluídas na suíte. |
| Desconexão real de cliente/IDE | NOT TESTED | Proxies locais não comprovam o comportamento do ambiente interativo real. |
| Recuperação A | READY FOR REVIEW | Readback e plano selados; aprovação e execução ainda pendentes. |
| v16/LIVE/ciência | NOT AUTHORIZED | Nenhuma sessão, inferência ou promoção criada. |

Regressões dirigidas finais: `tests/test_s49.py` e `tests/test_s49_temporal.py`,
**112 passed**. A fixture de concorrência foi corrigida para fornecer o hash real
do plano ao `spawn`, preservando a asserção de uma única mutação simulada. A
checagem de arquivos da consulta agora abrange recursivamente os checkpoints.
Não houve redução de gates para fazer testes passarem.

Fingerprint prospectivo final:
`6538f74322a9269cff351ea1d966e6d3489d66c42ccc40fe202ac33ef73cdc74`.
Review privado efetivo:
`a3bc06ec34c37e0e6db4a39a5691b265c564ee0898be18de155a39e616b68347`.
A revisão anterior foi preservada e substituída prospectivamente; o Recovery
Plan e o readback não foram reescritos. Planos LIVE históricos não aceitam este
software novo. A consulta final do grafo não atesta automaticamente arquivos
suplementares de checkpoint: eles exigem seu leitor e digest esperado próprios.

Suíte completa final: **2.283 passed, 1 skipped, 82 subtests passed**, em 318,13 s.
Skip: modelo local S48 opt-in ausente. Ruff, formatação (427), mypy core (142) e
cinco módulos alterados, compileall, pip check, links locais (1.494) e diff check
passaram. Os 77 arquivos históricos mantiveram seus hashes e os 76 JSON selados
reabriram individualmente; isso não cria os recibos agregados ausentes da v15.

Estado: `S49 SUPERVISOR OBSERVABILITY VERIFIED OFFLINE / AGENT CHECKPOINT POLICY
DEFINED / RECOVERY A READY FOR REVIEW / HISTORICAL V15 PRESERVED / LIVE NOT AUTHORIZED`.
Publicação Git/CI e aprovação A continuam separadas e pendentes.
