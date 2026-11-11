# S51-B C1 — runtime privado GCP v1

Estado: `GCP_ADAPTER_READY_TEST_ONLY / C1_GENERATION_NOT_EXECUTED`.

## Problema e limite da evolução

O runner C1 publicado verificava o processo generativo pelo `/proc` e pelos
sockets do host do operador. Esse contrato continua sendo o perfil
`LOCAL_PRIVATE_ACADEMIC` v1. A máquina local não dispõe de margem segura para os
pesos, KV cache de 32.768 tokens e buffers do `gpt-oss-20b`.

O perfil prospectivo `GCP_PRIVATE_VM_ACADEMIC` permite representar uma sessão na
VM privada histórica, sem reinterpretar a autorização local. Ele não muda o
E23, A05/A06/A08, prompts, parsers, tokenizer, ledger, retry ou fallback. A
adaptação fica isolada em S51-B C1; S41/S42/S43/S49 permanecem inalterados.

## Destino e ambiente

O contrato v2 aceita somente:

- projeto `aries-llm`;
- zona `us-central1-a`;
- instância `aries-llm-dev`;
- instance ID `6304499999093095626`;
- canal `SSH_IAP` com host remoto `127.0.0.1` e porta `8080`;
- modelo `gpt-oss-20b-MXFP4.gguf` com o SHA-256 já fixado;
- binário guest e commit b11429 já vinculados pelos contratos S41/S42.

Endpoint público, Vertex AI, API de terceiro, proxy, destino arbitrário e
transmissão externa continuam proibidos. `external_destinations` deve permanecer
vazio. A transferência privada para a VM fixa é uma operação específica, não uma
permissão genérica de GCP.

O perfil também exige ausência de logs de payload, persistência de documentos,
telemetria de conteúdo, snapshots de payload, treinamento e fine-tuning. Somente
resultados privados vinculados ao corpus podem ser persistidos.

## Autorizações separadas

`s51-protocol-a-c1-authorization-v1` continua exclusivo do ambiente local. O
schema `s51-protocol-a-c1-authorization-v2` acrescenta destino, ambiente,
retenção, suplemento de direitos e vínculo à autorização local histórica.

Um objeto `DRAFT_NON_EXECUTABLE` documenta preparação, mas o runner o rejeita.
Uma futura autorização de escopo deve ser `APPROVED_FOR_EXECUTION_SCOPE`; ainda
assim, não admite uma sessão. O schema independente
`s51-protocol-a-c1-gcp-execution-authorization-v2` deve vincular decisão humana,
sessão única, desafio, chave e host key, argumentos do túnel, firewall, runtime,
modelo, shutdown plan, watchdog lease e os mesmos limites 3/69/1.575.382.

## Verificação remota

O verificador GCP não aceita um dicionário de evidência nem callback fornecido
pelo chamador. Ele lê um artefato de sessão selado e então:

1. revalida prazo, desafio, sessão, target, retenção, shutdown e watchdog;
2. valida o par SSH e o arquivo de host keys;
3. confere PID, start ticks e cmdline do túnel local já pertencente à sessão;
4. consulta a identidade GCE, estado `RUNNING`, operações e firewall pela
   boundary fixa de S42;
5. executa por SSH/IAP uma sonda guest fixa, sem texto documental;
6. confere serviço `aries-llm`, PID/start ticks, argumentos, executável carregado,
   GGUF, commit, listener loopback e alias do modelo;
7. usa apenas `GET /health` e `GET /v1/models` pelo túnel autenticado.

A prova inicial calcula o SHA-256 integral do GGUF. Antes de cada transporte, a
sonda revalida PID, start ticks, argumentos, executável e witnesses físicos. Uma
mudança encerra a admissão antes da factory, claim ou transporte. O processo SSH
local nunca é tratado como identidade do `llama-server` guest.

## Execução, orçamento e shutdown

> **Atualização (revisão arquitetural de 11/11/2026).** O caminho desta entrega em
> que `run_c1(test_only=False)` executava os 23 documentos numa única sessão GCP foi
> substituído pela unidade de uma sessão por documento
> ([retomada GCP LIVE](s51-b-c1-gcp-live-resumability-v1.md)). `run_c1()` agora
> recusa GCP LIVE com `S51_C1_GCP_LIVE_REQUIRES_DOCUMENT_SESSION` antes de qualquer
> leitura de decisão, runtime, pacote ou ledger; o adaptador de runtime e o gate por
> transporte continuam em uso pelo incremento documental. O perfil local v1 e o
> modo TEST_ONLY com escopo v2 permanecem. Ver
> [revisão arquitetural](s51-b-c1-architecture-review-v1.md).

O runner C1 mantém A05 → A06 → A08 e o roteamento condicional. O
`LlamaCppTokenCounter` e `Preflight.operational()` continuam obrigatórios. O
ledger SQLite reserva tentativa e orçamento antes do transporte, preserva
tentativas incertas e não oferece replay, retry ou fallback.

O adaptador não inicia ou encerra a VM. Ele exige evidência de uma sessão já
aberta pelo supervisor, watchdog armado e guard de shutdown independente. A
futura camada operacional deve reutilizar S41/S42/S43 para scheduling, START,
túnel, STOP e confirmação `TERMINATED`; falha de confirmação permanece incidente.

## Direitos

O suplemento privado GCP é aditivo. Ele limita os 23 documentos aos campos
congelados, atribuição e condições das fontes, uso acadêmico privado e A08
estritamente extrativa. O provedor não recebe permissão para treinamento,
publicação ou redistribuição. E23 e seus RightsRecords históricos não são
modificados.

## Validação offline e próximos gates

Fixtures autorais comprovam compatibilidade local, destino fixo, rejeição de
identidades e endpoints divergentes, direitos incompletos, draft não executável,
mudança do processo e bloqueio anterior a factory/claim. Nenhum comando GCP, SSH,
IAP ou HTTP real foi executado.

Antes de uma sessão física ainda são necessários: readback GCE atual, janela e
planos temporais, autorização v2 de escopo efetiva, autorização de execução
separada, sessão supervisionada, chave/host key, firewall, runtime guest, modelo,
watchdog e shutdown comprovados. Só então uma decisão humana própria pode admitir
o lote. Isso continua distinto de validação científica do Protocolo A.
