# P0-B2-T — projeção governada LIVE e multiconsulta

## Escopo

`p0-b2-governed-live-projection-v1` é uma composição prospectiva do caminho S49.
Ela não cria executor, StateGraph, índice, parser, persistência ou aprovação. O
documento primário e cada fonte do índice precisam ser autorais e possuir
`PROCESS_LIVE=true` e `TRANSMIT=true` para o mesmo destino privado. A projeção
preserva as decisões completas e seus hashes, liga cada chunk à decisão da fonte,
vincula snapshot, índice e estratégia
e continua com `operational_approval=false` e `execution_authorization=false`.

Uma decisão `TEST_ONLY` permite testar os contratos com fixtures, mas é rejeitada
pela fronteira LIVE do `GraphWorkload`. Uma futura sessão exige, separadamente,
direitos HUMAN_DECISION, plano S49, autorização operacional B, Recovery A quando
aplicável e todos os gates S41/S42/S43.

O recibo B histórico `s49-live-session-authorization-v1` permanece restrito à
composição exata de documento primário e uma fonte contextual. A composição P0-B2
usa `s49-live-session-authorization-v2`: além de preservar `input_sha256` e
`grant_context_sha256` para os dois primeiros elementos, adota em ordem a lista
completa e exata de sete artefatos do plano — documento, três fontes contextuais,
estratégia MultiQuery, projeção de direitos e preflight de tokens. Artefato ausente,
extra, alterado ou divergente entre plano e recibo falha antes de acesso cloud. A
versão v2 não aceita comprimentos arbitrários e não concede aprovação por si só.

## Recuperação

`s49-multi-query-strategy-v1` sela o tokenizador WordPiece fixado, o encoder
MiniLM/ONNX, o índice, `Policy` e a marca de contexto não confiável. A execução
opcional usa `MultiQuery.online_local()` sobre o mesmo `SemanticRetriever` e o
hook `strategy` já existente em `s48.graph.execute()`. O caminho sem essa opção
continua usando a recuperação simples histórica.

O plano e o bundle do grafo persistem a identidade da estratégia. A reabertura
reconstrói `MultiQuery` sem search, encoder ou FAISS e verifica segmentação, provas
S48 por segmento, RRF, chunks, hashes e contexto persistido. Alteração de política,
tokenizador, índice, segmento ou chunk falha fechada.

## Preflight de tokens

`s49-exact-token-preflight-v1` vincula contador, modelo `gpt-oss-20b`, hash do
modelo, commit do runtime, template, janela de 32.768 tokens, saída reservada de
1.024 e reasoning `low`. O `LiveExecutor` mantém os limites históricos de 16.000
caracteres, bytes conservadores, três chamadas, 60.000 tokens acumulados e zero
retry/fallback. Quando fornecido, o preflight exato ocorre antes de consumir a
tentativa e volta a ocorrer para A06/A08 com o upstream efetivo.

Um contador controlado `TEST_ONLY` sempre retorna
`S49_EXACT_TOKEN_PREFLIGHT_PENDING`; não pode produzir PASS nem autorizar LIVE.
Esse era o estado do checkpoint P0-B2-T. Prospectivamente,
`s49-llama-cpp-exact-token-counter-v1` confere o GGUF integral, a árvore e o
binário b11429, a versão/commit e o template embutido. O subconjunto Jinja S49
sem ferramentas foi comparado ao template real extraído do GGUF; a contagem usa
o próprio `llama-tokenize`, com especiais, roles, delimitadores, data UTC e
reasoning `low`, sem geração. Apenas a classe verificada atravessa
`Preflight.operational()`; um objeto que declara `exact=True` continua bloqueado.

O driver versionado exige runtime/GGUF privados, reconstrói o contador e compara a
identidade com o plano antes de cloud. Payload, modelo, runtime, template ou
identidade divergente falham fechados. A política SIMULATED de 32K não foi
transportada para LIVE; a reserva de 1.024 cobre conjuntamente reasoning e final.

## Evidência local e limites

Fixtures autorais atravessam o único grafo com multiconsulta e reabrem sem nova
recuperação. Regressões cobrem direitos ausentes/revogados/destino divergente,
estratégia adulterada, bloqueio TEST_ONLY, janela de contexto, payload e identidade
do contador, ausência total de acesso cloud antes do gate e caminho histórico.
Não houve documento real, transmissão externa, geração, endpoint, GCP, PREPARE,
INDEX, S50 ou S51. O índice R1 e os seis documentos P0-B1-D não são admitidos por
este contrato.

## Pós-v4 — journal do token preflight (correção local)

A v4 de 04/11/2026 permanece ABORTED/GRAPH_INCOMPLETE, com A05
OPERATIONAL_ERROR/EXECUTOR_FAILED, A06/A08 SKIPPED, zero chamadas gerativas e
TERMINATED. SSH/IAP, health/modelo e recuperação foram observados. O diagnóstico
original preservou ContractError/UNCLASSIFIED_ERROR, sem a mensagem específica.
Não é possível recuperar retroativamente essa mensagem.

O produtor histórico emite `token_preflight`, mas seu journal não aceita esse
estágio. A reprodução offline com o request A05 persistido, contexto original e
contador exato confirmou `INVALID_DIAGNOSTIC_STAGE`, zero tentativas e zero
transporte. O payload tem 10.152 caracteres, reserva conservadora de 11.432 bytes
(incluindo as reservas do executor), 3.699 tokens exatos e saída reservada de
1.024. Cabe em 16.000 caracteres, 32.768 tokens de contexto e 60.000 tokens por
sessão. Isso confirma um defeito suficiente para explicar a falha e compatível
com os recibos; não transforma o código sanitizado histórico em mensagem observada.

Prospectivamente, o journal aceita `token_preflight` e valida uma evidência com
campos fechados: contagens inteiras e limites, identidade fixa do contador,
hashes de payload/renderização, data UTC e flags de tokenização sem geração.
A prova recebe hash próprio e é revalidada na reabertura. Prompts, streams,
reasoning, credenciais e campos arbitrários são rejeitados na evidência; extras
do envelope de diagnóstico não são persistidos. Estágios desconhecidos continuam
falhando e `INVALID_DIAGNOSTIC_STAGE` ganha classificação explícita.

Regressões portáveis interceptam o transporte e verificam a ordem
`token_preflight → attempt_started → executor_error`, consumo de uma tentativa
na falha simulada de transporte e ausência de retry. Não comprovam LIVE nem
concedem direitos ou aprovação operacional. Eventos históricos sem token preflight
continuam válidos; bundles antigos exigem seu produtor original por fingerprint.
A correção não altera parser, agentes, RAG, limites ou gates S41/S42/S43.
Publicação e qualquer sessão posterior dependem de autorizações próprias.

Validação local desta correção: `pytest` em `test_s49_diagnostics.py`,
`test_p0_b2_live_projection.py`, `test_s49.py` e `test_s49_authorization.py`:
169 passes e um bloqueio ambiental de socket no sandbox. O teste de loopback
isolado passou após liberação do socket local (resposta sintética, sem modelo).
Ruff check/format globais, mypy canônico e do módulo alterado, compileall e
`git diff --check` passaram; 1.589 links/âncoras sem problemas. A suíte completa
do repositório não foi reexecutada. Os 68 arquivos inventariados da v4 permaneceram
idênticos; o journal histórico também foi reaberto pelo verificador atualizado.

## Pós-v5 — contrato de geração A06 (correção local)

A v5 permanece `ABORTED / GRAPH_INCOMPLETE / TERMINATED`: A05 foi aceito, A06
realizou uma chamada LIVE e foi rejeitado, e A08 ficou `SKIPPED`, sem retry ou
fallback. A reprodução com o parser original identifica primeiro
`mentions[4].quote=""`, com `field=prepared_text`; removido somente esse objeto
em cópia de análise, a rejeição seguinte é a citação parafraseada de um evento,
ausente do documento. Sem esses dois objetos, os quatro mentions literais restantes
passam no parser original. A completion histórica não foi reparada nem reclassificada.

Isso difere da v16: o request v5 já continha o contrato
`s49-explicit-source-fields-v2`, e todos os `field` observados eram canônicos. O
modelo desobedeceu as regras já expressas para citações não vazias/literais e para
eventos sustentados. Não há defeito demonstrado no localizador ou no parser, que
falharam fechados. Prospectivamente, `s49-explicit-source-fields-v3` acrescenta
somente exemplos sintéticos mínimos de formato válido e inválido, inclusive arrays
vazios, citação vazia/parafraseada e evento sem mention ligada. Não cria evidência,
coerção, reparo, retry ou alteração dos contratos científicos.

O runtime fixado documenta JSON schema/grammar, mas o adaptador S49 publicado usa
somente `response_format=json_object`; a combinação de schema nativo com o modelo,
reasoning e contador exato não foi exercitada. Por isso constrained decoding não é
introduzido nesta correção delimitada. Parser, RAG, FAISS, MultiQuery, direitos,
limites e S41/S42/S43 permanecem inalterados. Nova publicação, Recovery A e sessão
LIVE exigem autorizações próprias.

## Pós-v6 — vínculo prospectivo da evidência Recovery A

A v6 permanece encerrada em NO-GO antes de qualquer mutação: o preflight inerte
concluiu seus gates locais/administrativos, mas o driver exigiu um
`recovery-result.json` não montado no diretório da sessão. Foram zero scheduling,
START, SSH/IAP, chamadas e consumption; os quatro recibos B v6 não são reutilizáveis
em outra janela.

A causa combina montagem incompleta e contrato inconsistente. O driver inerte
aceitava qualquer objeto local com `status=RECOVERED` após o preflight, enquanto o
caminho LIVE não aplicava esse gate. `s49-prior-recovery-evidence-v1` passa a ser
parte hash-bound do próximo dossiê P0-B2 e reabre a Recovery A histórica completa:
plano, autorização consumida, manifesto físico/lógico, resultado, readback anterior
e readback independente posterior. Identidade da instância, scheduling observado,
baseline limpa, firewall, hashes, expiração histórica e ausência de START/geração
são conferidos sem reutilizar a aprovação A.

O `preflight()` compartilhado pelos modos inerte e LIVE valida essa prova antes de
cloud. Em seguida, o readback administrativo atual precisa continuar `TERMINATED`,
sem concorrência, com firewall e scheduling limpo compatíveis com o novo Shutdown
Plan; o comando de scheduling é apenas construído e validado nessa etapa, sem ser
executado. Evidência ausente, adulterada, vinculada a outro plano/instance ID ou
com scheduling residual falha fechada. A v6 e todos os seus artefatos históricos
permanecem inalterados; nova sessão exige novo fingerprint, dossiê, janela e B.

## Pós-v7 — consistência temporal canônica antes da revisão B

A v7 permanece `NO_GO_BEFORE_MUTATION / ZERO LIVE CALLS`: o gate LIVE rejeitou
`SESSION_DEADLINE`, sem criar intent, consumir recibos B ou realizar mutação GCP.
Consultas administrativas somente leitura são distintas: o readback independente
posterior confirmou a VM `TERMINATED` e o scheduling limpo. A
reconstituição identificou a causa no script privado efêmero
`/tmp/build_p0_b2_v7.py`: ele passou a `session.prepare()` os `Limits` reabertos
do plano v6, preservando `deadline_utc=2026-11-05T13:16:00Z`, mas construiu
Shutdown Plan, watchdog e dossiê v7 com G=`2026-11-05T15:06:00Z`. O preparador
validou cada artefato isoladamente e registrou `GO_FOR_B_REVIEW`, sem chamar
`s43_p.rehearsal.validate_temporal_projection()`. Não existe saída terminal
preservada que sustente o PASS inerte anteriormente relatado.

Prospectivamente, `bind_temporal_limits()` deriva `session_seconds`, reserva e
deadline do mesmo Shutdown Plan explícito. A prontidão offline reabre plano,
shutdown, watchdog e dossiê persistidos, aplica o validador S41/S43 já canônico e
confere t0/L/G/H, hashes e vínculos antes de B ou cloud. Essa prontidão não espera
t0, não admite uma sessão LIVE, não consome autorização e não cria arquivos. O
preflight LIVE reutiliza a mesma validação e mantém os gates temporais existentes.

O driver sem `--execute-live` agora produz um único JSON terminal
`READINESS_PASS` com exit code 0, ou `FAIL` com o código contratual e exit code 2.
Processo interrompido, ausência de stdout terminal ou exit code diferente de zero
não constituem PASS. A v7, seus planos e seus quatro recibos B permanecem
imutáveis; nenhuma correção retroativa é admitida. Nova sessão exige janela,
dossiê e autorizações próprios após publicação independente desta evolução.
