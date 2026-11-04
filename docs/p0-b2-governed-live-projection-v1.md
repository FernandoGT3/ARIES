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
