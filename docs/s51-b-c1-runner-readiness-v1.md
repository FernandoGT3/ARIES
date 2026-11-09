# S51-B C1 — prontidão funcional local do runner

Estado local: `READY_FOR_LOCAL_REVIEW / C1_GENERATION_NOT_AUTHORIZED`.

O incremento é aditivo em `extensions/s51_b_c1/`. Ele não altera o adaptador C0,
os contratos S49, o corpus E23 ou seus pacotes históricos. A demonstração desta
etapa usa somente fixtures autorais e executores sintéticos injetados; nenhuma
inferência, transmissão, indexação, RAG ou operação GCP foi executada.

## Autorização e fronteira de executor

`s51-protocol-a-c1-authorization-v1` vincula corpus, request, relatório, 23
documentos, campos permitidos, validade, modelo, runtime e limites. Trata-se de
uma decisão humana auditável, não de uma assinatura criptográfica.

`run_c1()` recebe uma fábrica que devolve o protocolo `s49.executor.Executor`.
O runner não instancia `LiveExecutor`. Em TEST_ONLY, aceita somente executores
`SIMULATED`. Fora de TEST_ONLY, a autorização C1 e `test_only=False` não bastam:
o runner reabre de um caminho privado uma decisão humana operacional separada,
selada e com referência própria. Ela vincula autorização C1, corpus, request,
relatório, 23 documentos e campos, operações, ambiente local privado, identidades
do runtime/modelo, hash dos argumentos, porta e todos os limites. Decisão ausente,
expirada, revogada, incompatível ou uma evidência sintética do contrato antigo
bloqueia antes da criação do pacote, do ledger e da fábrica de executor.

O chamador não injeta o verificador nem fornece um dicionário de runtime. O runner
chama diretamente `verify_local_runtime()`, persiste a decisão e a evidência no
pacote e repete a verificação imediatamente antes de cada fábrica/claim/transporte.
PID, instante inicial do processo, argumentos, executável, GGUF e porta formam uma
identidade de processo estável; mudança entre o gate inicial e o transporte falha
fechada.

## Ledger SQLite

Cada claim usa `BEGIN IMMEDIATE` e, na mesma transação, verifica a identidade
`corpus/documento/agente`, o total de tentativas e a soma conservadora de tokens,
então persiste a tentativa e a reserva. A chave primária abrange corpus,
documento e agente. A configuração de limites também é persistida e deve ser
idêntica na reabertura.

O preflight ocorre antes do claim. Uma falha nessa etapa produz
`PREFLIGHT_FAILED`, não reserva tokens e não chama a fábrica ou o executor. Após
o claim, o estado `TRANSPORT_STARTED` é persistido imediatamente antes de
`Executor.invoke()`. Sucesso, resposta inválida e erro operacional encerram a
mesma tentativa sem liberar sua reserva. Reentrada encontra a chave existente e
falha; não há replay, retry ou fallback automáticos.

Os testes usam conexões SQLite distintas concorrentes. Eles demonstram que
somente uma conexão obtém uma identidade disputada. Na disputa de orçamento, uma
reserva é aceita e persistida; a outra é rejeitada porque ultrapassaria o teto
agregado. Uma nova instância do ledger conserva claims, estados, limites e reservas.

## Persistência e reabertura

O pacote C1 contém autorização, plano, snapshot do ledger, resultados e recibo.
Todos os JSON são selados por `s39_p.storage`. O recibo verifica hashes físicos,
identidade do produtor e hash físico do banco SQLite. `reopen_c1()` também:

- revalida autorização, corpus e ordem dos 23 documentos;
- confere planos, hashes lógicos e identidades dos resultados;
- compara o snapshot selado ao estado corrente do SQLite;
- exige correspondência completa entre cada resultado e seu claim;
- rejeita claims extras, claims ausentes, adulteração e estados incompatíveis;
- nunca reexecuta agentes.

## Gate de runtime

O gate prospectivo não depende do nome do executável. Ele exige listener TCP em
loopback, resolve PID, identidade inicial do processo, executável e o único GGUF
indicado por argumento explícito de modelo no `/proc`. Calcula hashes do binário,
GGUF e argumentos e os compara às identidades autorizadas. Assim, nomes como
`llama-server` ou outros binários são irrelevantes sem identidade física válida;
um arquivo GGUF meramente presente no sistema não satisfaz o gate. Argumentos de
túnel, proxy, RPC ou endpoint remoto são rejeitados, e host/porta explícitos devem
corresponder ao listener loopback autorizado.

O caminho e suas rejeições foram testados apenas com estado de sistema sintético.
Isso comprova o encadeamento e o fail-closed do contrato, mas não comprova um
listener generativo real, executável físico aprovado, GGUF efetivamente carregada
ou sessão C1 executável.

## Limites desta prontidão

A interface futura com `Executor` está demonstrada; a execução real continua
bloqueada. Antes de uma C1 generativa serão necessários autorização e evidência
de execução próprias, runtime local fisicamente validado, contador exato real,
orçamento definitivo e revisão do pacote de execução. Esta entrega não concede
essas condições e não processa o E23.

## Verificação prospectiva do contador operacional

A revisão local posterior à publicação reproduziu, com fixtures e runtime
simulado, a passagem de um `TokenPreflight` genérico com contagem arbitrária até
a fábrica de executor. A correção local exige o tipo concreto `Preflight`,
revalida sua especificação e chama `Preflight.operational()` antes do runtime,
da criação do pacote e do ledger. O gate é repetido antes de cada contagem;
contadores fictícios, subclasses e métodos de instância substituídos não são
aceitos no caminho operacional. TEST_ONLY preserva seus contadores sintéticos.

Esta correção não inicia o modelo nem materializa decisões operacionais. Sua
publicação é independente da prontidão de direitos, runtime físico e orçamento
do lote. Autorizações administrativas prospectivas não alteram os RightsRecords
históricos nem suprem direitos de terceiros não demonstrados.
