# S51-B C1 — retomada documental entre sessões GCP LIVE

Estado local: `C1_GCP_LIVE_RESUMABILITY_READY_TEST_ONLY / C1_GENERATION_NOT_EXECUTED`.

Esta evolução conecta o runner C1, o ledger SQLite, os checkpoints documentais e
as evidências operacionais GCP já existentes. Ela não abre uma VM, não instancia
`LiveExecutor`, não materializa autorização e não transforma a API TEST_ONLY em
LIVE. As provas desta entrega usam somente corpus, executores, runtime e cloud
sintéticos.

## Unidade de execução

A primeira versão admite exatamente um documento, no próximo rank contíguo do
E23, por sessão GCP. A05 sempre é a primeira tentativa; A06 e A08 continuam
condicionadas ao resultado upstream. O ledger preserva os limites de três chamadas
por documento, 98.304 tokens por sessão documental, 69 tentativas e 1.575.382
tokens agregados.

Cada sessão exige autorização GCP v2 de escopo, suplemento de direitos 23/23,
decisão de execução própria, evidência de sessão supervisionada, runtime/GGUF
atestado e `Preflight.operational()` com contador exato. A função LIVE não contém
flag TEST_ONLY e rejeita executor cujo modo não seja `LIVE`.

## Abertura, checkpoint e fechamento

1. Reabrir corpus, autorizações e direitos; validar a decisão da sessão.
2. Executar o preflight operacional e verificar runtime, túnel e guest pelo gate
   GCP confiável antes do claim de sessão.
3. Reabrir checkpoints e ledger; exigir que toda sessão anterior esteja
   `TERMINATED` e que o próximo rank seja contíguo.
4. Persistir intent e claim exclusivo da sessão no mesmo ledger SQLite.
5. Executar somente o documento corrente pelo runner e pelo transporte S49.
6. Persistir resultado, claims finais, checkpoint encadeado e recibo científico.
7. Manter a sessão em `AWAITING_SHUTDOWN_CONFIRMATION` até o supervisor encerrar.
8. Reabrir lease, start intent, done e terminal do watchdog S42; fazer readback
   administrativo independente de identidade, `TERMINATED`, operações e firewall.
9. Persistir readback e recibo terminal; somente então marcar a sessão
   `TERMINATED` e admitir o próximo documento.

As quatro evidências de supervisão são copiadas para um envelope privado selado
e vinculadas ao recibo terminal. Assim, a reabertura posterior valida lease,
start intent, done e terminal S42 sem depender da permanência do diretório externo
usado pelo supervisor. O claim SQLite precede a criação do diretório da sessão;
uma interrupção nesse intervalo permanece visível como sessão incerta, sem abrir
espaço para uma segunda sessão concorrente.

O checkpoint científico não comprova shutdown. O recibo terminal não comprova
resultado científico. Os dois vínculos são necessários para continuar o lote.

## Matriz de estados

| Estado | Evidência durável | Retomada automática |
| --- | --- | --- |
| `RESUMABLE` | Prefixo contíguo; todas as sessões anteriores `TERMINATED` | Próximo rank pode ser submetido após novos gates e autorização |
| `AWAITING_SHUTDOWN_CONFIRMATION` | Checkpoint e recibo científico presentes; shutdown ainda não confirmado | Bloqueada |
| `SCIENTIFIC_EVIDENCE_PENDING_LEDGER` | Checkpoint e recibo científico completos; transição do ledger interrompida | Somente reconciliação local seguida do fechamento; nenhum transporte |
| `FINALIZATION_EVIDENCE_PENDING_LEDGER` | Readback e recibo terminal completos; transição final do ledger interrompida | Somente reconciliação local do ledger; nenhum transporte |
| `BLOCKED_UNCERTAIN_SESSION` | Claim de sessão sem checkpoint completo | Bloqueada para revisão humana |
| `BLOCKED_UNCERTAIN_ATTEMPT` | Claim de agente sem checkpoint correspondente | Bloqueada; tentativa permanece consumida |
| `COMPLETE` | 23 checkpoints, sessões e recibos terminais reabertos | Nenhuma execução adicional |

Checkpoint sem recibo, claim sem checkpoint, checkpoint sem claim, estado não
terminal, autorização alterada, runtime/lease divergente, adulteração ou lacuna
de rank falham de forma fechada. Ausência de resposta não libera tentativa. Não
há replay, retry, fallback nem retomada no meio de A05/A06/A08.

## Fronteiras de interrupção

- Antes do claim de sessão, uma falha de autorização, preflight ou runtime não
  consome tentativa científica.
- Depois do claim de sessão e antes do claim do agente, a sessão fica incerta e
  impede nova sessão.
- Depois de `TRANSPORT_STARTED`, a tentativa permanece consumida mesmo sem
  resposta ou parser.
- Depois do parser e antes do checkpoint, claims finais sem checkpoint bloqueiam
  a continuidade.
- Depois do checkpoint, a falta do recibo científico é uma falha de integridade.
- Depois do recibo científico, uma interrupção antes da transição do ledger
  permite somente reconciliar a evidência selada durante o fechamento; não chama
  executor nem repete qualquer tentativa.
- Depois do recibo científico e antes do shutdown, o próximo rank permanece
  bloqueado.
- Depois do recibo terminal, uma interrupção antes da transição do ledger permite
  apenas reconciliar evidências já persistidas; não chama executor nem cloud.

## Requisitos para a primeira sessão real

Ainda são necessários um dossiê temporal próprio, janela humana, autorização GCP
v2 efetiva e vigente, decisão operacional exclusiva da sessão/rank, orçamento
financeiro, planos S41/S42/S43, watchdog e shutdown, credenciais SSH/IAP privadas,
runtime físico revalidado, `LlamaCppTokenCounter` exato e revisão do comando
versionado que fará a chamada ao coordenador. A primeira autorização deve limitar
a sessão ao rank 1 e a um único documento.

Nenhuma dessas condições foi criada ou consumida nesta entrega. O E23, a C0, os
prompts A05/A06/A08, o modelo, o GGUF, os parsers, os direitos e as evidências
históricas permanecem inalterados.

## Limite do coordenador e entrypoint operacional

O coordenador não inicia nem encerra recursos. S41/S42/S43 continuam proprietários
de janela, START, watchdog, STOP e confirmação `TERMINATED`; esta extensão apenas
consome suas evidências seladas depois de executar um documento pelo executor S49.
Os estados `OPEN`, `CHECKPOINTED` e `TERMINATED` no mesmo ledger das tentativas
são o claim transacional entre processos. Identidade de runtime, resultado
científico e shutdown continuam derivados dos respectivos artefatos, sem uma
segunda implementação desses contratos.

### Entrypoint versionado por documento (validado offline, TEST_ONLY)

`python -m s51_b_c1_operational.driver <dossiê> <sha256-do-dossiê>
--tokenizer-runtime <dir> --model <gguf>` é dry-run por padrão: reabre o dossiê
`s51-c1-document-operational-dossier-v2` e todos os gates sem chamada cloud e
responde `READINESS_PASS` com o rank admitido. Somente `--execute-live` executa, e somente quando o
próprio módulo é o `__main__` (mesma regra do S49 contra wrappers efêmeros).

A composição não acrescenta supervisor, ledger, guard, transporte ou contador:

1. `Inputs.refresh()` reabre dossiê, plano, autorização GCP v2, decisão de
   execução, suplemento de direitos, config S42, shutdown plan S43, projeção
   temporal, preflight exato, host key, desafio e o vínculo de software; é chamado
   em cada gate do S41/S42 (`load_plan`, aprovação, janela). O corpus E23 é
   inspecionado integralmente uma vez; a cópia em memória, que é a transmitida,
   permanece vinculada ao hash do plano.
2. Antes de qualquer mutação, `admit_batch()` reabre o lote em leitura
   (`reopen_gcp_live_resumable()`): no rank 1, lote e ledger não podem existir; nos
   seguintes, devem existir, estar `RESUMABLE` com `next_rank` igual ao rank do
   plano, todas as sessões anteriores `TERMINATED`, sessão corrente inédita no
   ledger e último checkpoint e manifesto iguais aos vinculados no plano. Auditoria
   e saída são novas por sessão e disjuntas do plano, do corpus, do lote e do
   diretório da decisão de execução (onde o S41 grava o claim `used-*`); lease do
   watchdog igual ao autorizado; nenhuma operação GCE pendente.
3. `execution-intent.json` exclusivo, scheduling S43 com readback independente e
   então `s41_p.workflow.run()` com `DocumentControl` (S43 sobre S42) e
   `DocumentWorkload`; a admissão do lote é refeita no `before_claim` do S41 e logo
   antes do incremento. As três vagas S42 projetam A05/A06/A08 de um único
   documento.
4. Dentro da sessão aberta, `session_evidence()` deriva PID, start ticks e hash dos
   argumentos exclusivamente do túnel pertencente ao controle S42; um processo
   diferente, morto ou um watchdog perdido falham fechados.
5. Uma única instância `LiveExecutor` S49 atende os três agentes, com o mesmo teto
   de chamadas/tokens da sessão; o ledger S51 continua a autoridade de tentativas e
   orçamento. O S41 recebe uma linha de referência ao checkpoint selado.
6. Somente com shutdown S42 `TERMINATED`, o driver reabre o lote; se houver
   checkpoint aguardando shutdown, espera de forma limitada o terminal do watchdog
   e chama `finalize_gcp_live_session()`. Shutdown não confirmado nunca finaliza e
   mantém o próximo rank bloqueado.

O pacote `s51_b_c1_operational` fica fora de `runner_implementation()`, de modo
que uma correção operacional entre sessões não invalida o manifesto do lote. O
fingerprint do produtor mudou uma única vez nesta revisão, de
`aa86c0df94ec0ad8743bcd010790a9abc36bcea7cbc62031d599d3b45ddcdc82` (prontidão de
`a9db863`) para `04aaa145b0bd771eb8fff1e82980d4be08cd8f68d89e68192c58f9d66b5a6a4f`,
somente porque `run_c1()` passou a recusar GCP LIVE (ver
[revisão arquitetural](s51-b-c1-architecture-review-v1.md)). Nenhum lote foi
criado com o produtor anterior. O dossiê vincula, por
sessão, o produtor, S41/S42/S43, o próprio driver e o núcleo/transporte S37 de
`s39_p.storage.software()`, como a linhagem S47–S49; o vínculo é recalculado em
cada gate porque os workers `spawn` do S49 reimportam esses arquivos.

Classificação de tentativas: gates anteriores ao claim do agente (autorização,
runtime, preflight, janela) não consomem tentativa. O runner marca
`TRANSPORT_STARTED` antes de `invoke()`; por isso um gate de ciclo de vida que
falha dentro do executor (watchdog perdido, prazo, autorização revogada, tempo
insuficiente) consome a tentativa como `OPERATIONAL_ERROR`, mesmo sem envio,
sem retry. Nesse caso o workload devolve ao S41 `ABORTED` com o código
sanitizado do gate, em vez de `COMPLETE`; `calls` do recibo S41 conta envios
iniciados pelo executor, e o ledger conta tentativas consumidas.

Fronteira da tentativa (corrigida após o rank 2 da C1-v2, em 12/11/2026). Naquela
sessão, a observação remota do S42 (describe, firewall, sonda guest por SSH, health)
rodava dentro do guard do executor, depois de `TRANSPORT_STARTED`; um timeout de
`gcloud` consumiu o A05 sem nenhuma chamada HTTP ao modelo. Agora, durante o
incremento (`DocumentControl.attempt_window`), o guard do executor faz somente
verificações locais: aprovações e plano reabertos, watchdog e túnel vivos, prazo e
tempo para a tentativa. A observação remota roda antes de cada claim: a do A05 antes
de o incremento reivindicar a sessão, e uma falha ali encerra o S41 `ABORTED` com o
código sanitizado, sem sessão nem tentativa; a do A06/A08 roda na factory do
executor, antes do claim do estágio. Uma falha nesse ponto não é levantada (dentro
do incremento, isso deixaria a sessão reivindicada sem checkpoint e bloquearia o
lote): ela é adiada para o guard e consome só aquele estágio, como antes. Falhas de
envio ou incertas continuam conservadoras. Mudança restrita ao driver: o produtor
C1-v2 `3e823d85…`, o ledger e o lote não mudam; o software vinculado ao dossiê muda,
então cada sessão nova exige dossiê novo. Limite remanescente do produtor: a
verificação de runtime por SSH que o runner faz antes de cada claim, se falhar, deixa
o lote `BLOCKED_UNCERTAIN_*` sem tentativa consumida.

Resultado `DOCUMENT_SESSION_COMPLETED` exige S41 `COMPLETE`, o checkpoint do rank
planejado selado pela sessão corrente, o prefixo de checkpoints inalterado e a
sessão corrente `TERMINATED` no ledger. Falha de transporte consome a tentativa e é desfecho documental, sem retry;
interrupção após `TRANSPORT_STARTED` fica `BLOCKED_UNCERTAIN_ATTEMPT`; watchdog
sem terminal fica `FINALIZATION_UNCONFIRMED`. Um STOP tardio que torna o S41
`ABORTED` ainda permite vincular o shutdown confirmado ao checkpoint selado.

#### Continuidade entre ranks

O plano do dossiê v2 vincula `rank`, `candidate_id` (posição da ordem congelada) e
`continuation` (`completed_documents`, hash do último checkpoint e do manifesto;
nulos no rank 1). A decisão humana de sessão vincula o lease do watchdog, que
vincula o hash desse plano; por isso cada decisão vale para um documento e um
estado do lote. Lote e ledger são os da campanha; dossiê, auditoria, supervisão e
saída são novos por sessão. O incremento continua a cargo de
`run_gcp_live_increment()`, e a finalização, de `finalize_gcp_live_session()`,
somente para a sessão corrente. Rank repetido, salto de rank, candidato divergente,
checkpoint adulterado, sessão anterior sem shutdown terminal, produtor ou lote
divergente, decisão vencida ou de outra sessão, saídas sobrepostas e sessão
concorrente falham antes de mutação. O scheduling residual da sessão anterior
bloqueia o S43 antes do novo scheduling. Com dossiê v2, removê-lo continua sendo uma
Recovery A com autorização própria. Com o dossiê v3 de um
[pacote de sessões](s51-b-c1-session-pack-v1.md), a própria sessão limpa o seu
scheduling, ainda válido, depois do STOP confirmado (ADR-050); scheduling expirado
continua sendo Recovery A.

A generalização mudou somente o pacote operacional: o produtor C1-v2
`3e823d85…` e os manifestos existentes continuam válidos. Dossiês v1 deixam de ser
aceitos pelo driver corrente, sem efeito sobre lotes já selados.

Validação: `tests/test_s51_b_c1_operational_driver.py`, somente fixtures autorais e
fronteiras sintéticas (cloud, tokenizer, HTTP); túnel representado por um processo
local real. Nenhuma VM, túnel real, inferência C1 ou transmissão documental. Não
há modo de finalização isolada: um `FINALIZATION_UNCONFIRMED` exige revisão humana
e decisão própria antes de qualquer reconciliação.

## Quadro experimental C0 × C1

| Dimensão | C0 | C1 |
| --- | --- | --- |
| Corpus e ordem | E23 congelado, 23 documentos | O mesmo E23 e a mesma ordem |
| Método | `RULE_BASELINE` determinística | `gpt-oss-20b`, GCP privada, sem RAG |
| Fluxo | A05 → A06 → A08 condicional | A05 → A06 → A08 condicional |
| Tentativas | Sem geração | Uma por agente/documento; zero retry/fallback |
| Evidência | Resultados C0 reabríveis | Ledger, usage, checkpoint e recibos por sessão |
| Interpretação | Baseline operacional, não gold | Condição experimental, não gold |

O relatório do Protocolo A deverá separar quatro blocos. **Conformidade técnica**
registra hashes, parser, literalidade, direitos e reabertura. **Resultado
operacional** registra estados por agente, chamadas, tokens, latências e falhas.
**Observação qualitativa** descreve padrões explícitos sem convertê-los em
acurácia. **Avaliação científica** só apresenta métricas quando houver referência
independente compatível e denominadores definidos. C0 não é referência gold;
precision, recall e F1 permanecem ausentes enquanto essa referência não existir.
