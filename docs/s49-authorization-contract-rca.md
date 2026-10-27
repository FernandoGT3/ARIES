# S49 — convergência do contrato de autorização pós-v13

## Escopo e resultado histórico

A sessão `s49-live-graph-20261027T203000Z-v13` permanece imutável como
`NO_GO_BEFORE_MUTATION`: zero scheduling, START, SSH/IAP ou geração; A05/A06/A08
não executados; readback independente confirmou a VM exata `TERMINATED`, zero
operações e baseline limpa. A autorização B foi encerrada com a tentativa e não
pode ser reutilizada. Esta correção não reabre nem reinterpreta a v13.

## Causa-raiz

O caminho contratual é:

`Dossier → ShutdownPlan.authorization_reference → shutdown-authorization.reference → validate_authorization → preflight → operational_driver`.

`prepare_shutdown_plan` recebe a referência do preparador prospectivo, sela-a no
`ShutdownPlan` e inclui esse valor no fingerprint do plano. A função
`validate_authorization` exige igualdade literal entre plano e recibo. Ela não
interpreta estados, prefixos ou sufixos.

Na v13, o preparador privado gravou
`s49-live-graph-20261027T203000Z-v13:B:EXPLICIT_APPROVAL_PENDING`. Ao registrar a
aprovação humana, a emissão manual do recibo substituiu o sufixo por
`EXPLICIT_APPROVAL`. Nenhum gerador versionado produz essa segunda string. A
divergência foi, portanto, introduzida na emissão manual do recibo, não no
comparador nem no runtime S43.

Historicamente, `PENDING` era parte de uma referência opaca estável, apesar do
nome ambíguo. O estado efetivo sempre vinha da existência, validade, expiração e
revogação do recibo separado. A v11 comprova o contrato anterior: plano e recibo
usaram literalmente a mesma referência terminada em `PENDING`. Remover ou
normalizar o sufixo reduziria a segurança e invalidaria fingerprints históricos.

O preflight TEST ONLY da v13 não detectou o defeito porque usou aprovações
efetivas apenas em memória e não reabriu os quatro recibos que seriam usados pelo
entrypoint. O preflight LIVE detectou a incompatibilidade antes de
`execution-intent`, cloud mutation ou consumo S41. A autorização foi classificada
como consumida por decisão operacional conservadora da sessão, não por criação de
um marcador `used-*`.

## Correção prospectiva

`s49.authorization` adiciona três fronteiras versionadas:

1. `prospective_reference(session_id)` produz para planos novos a referência
   neutra e imutável `...:B:AUTHORIZATION_BINDING_V1`; não cria aprovação.
2. `shutdown_authorization_receipt(...)` só pode ser chamado após uma decisão
   humana fornecida pelo operador e copia literalmente a referência selada no
   plano. A validação exata S43 continua obrigatória.
3. `validate_bundle(...)` reabre sessão B, grant/grafo, aprovação S42 e autorização
   de shutdown. Confere sessão, dossiê, hashes, software, grant, limites,
   principal, expiração e consumo prévio antes de qualquer leitura cloud,
   diretório de output, claim, scheduling ou START.

O `preflight` S49 chama essa validação antes de instanciar a fronteira GCP. Não há
normalização, equivalência por prefixo, reparo automático ou aprovação fictícia.
Checkpoint `PENDING` não substitui recibo efetivo. Um marcador `used-*` bloqueia a
reutilização antes da operação.

### Fluxo anterior e corrigido

| Etapa | Antes | Depois |
|---|---|---|
| Referência prospectiva | texto livre do preparador | helper neutro recomendado para planos novos |
| Emissão do shutdown receipt | montagem manual sujeita a transformação | cópia literal do plano por helper versionado |
| TEST ONLY | aprovações em memória podiam ocultar divergência serializada | arquivos temporários reais reabertos e cruzados |
| Preflight | validações distribuídas; erro ainda era pré-mutation | bundle completo validado antes até da consulta cloud |
| Consumo | S41 cria `used-*` após claims | marcador prévio também bloqueia o preflight |
| Comparador S43 | igualdade literal | igualdade literal preservada |

## Regressões obrigatórias

Os testes cobrem: referência idêntica; `PENDING` versus valor transformado;
adulteração; sessão de outra versão; hash divergente; aprovação ausente;
checkpoint prospectivo sem aprovação; autorização já consumida; principal
divergente; e fluxo TEST ONLY correto com recibos temporários efetivos. Em todos
os casos inválidos, a fronteira cloud não é consultada e não surgem output, audit
ou `execution-intent`.

As regressões temporais e do entrypoint continuam exercitando o mesmo
`s49.operational_driver`, supervisor S41, controles S42/S43, grafo e shutdown.
Isso é prova offline de engenharia, não inferência LIVE.

## Continuidade v14

Um eventual dossiê v14 deverá ser independente, usar o novo fingerprint de
software e a referência neutra produzida pelo helper. Antes de solicitar B, seus
quatro recibos efetivos deverão ser materializados em diretório privado e passar
por `validate_bundle` sem fronteiras LIVE. A decisão humana continua obrigatória;
o helper não a cria nem a presume.

A janela, hashes e autorização B v14 permanecem indefinidos. Baseline GCP deve
ser revalidada somente por leitura; a recuperação A não deve ser repetida se o
scheduling continuar limpo. Modelo, prompt, parser, RAG, parâmetros e gates
científicos permanecem inalterados.

**Estado:** `S49 AUTHORIZATION CONTRACT RCA COMPLETED / EXACT REFERENCE VALIDATION VERIFIED / HISTORICAL V13 PRESERVED / LIVE NOT AUTHORIZED`.
