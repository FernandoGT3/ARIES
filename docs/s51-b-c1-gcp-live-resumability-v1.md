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

Ainda não há um CLI C1 público que componha todo o ciclo operacional. A primeira
sessão real não pode usar wrapper efêmero: seu dossiê deverá apontar para um
entrypoint versionado e revisado que invoque o supervisor existente, chame
`run_gcp_live_increment()` como workload do rank 1 e, somente após o fechamento
S42/S43, chame `finalize_gcp_live_session()`. Esse entrypoint não deverá conter
uma implementação própria de cloud, autorização, transporte ou shutdown.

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
