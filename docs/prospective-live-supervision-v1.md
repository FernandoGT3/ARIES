# S41-P — comparação prospectiva e supervisão LIVE controlada

## Extensão de admissão prospectiva usada pelo S49

O callback opcional `before_claim` valida a janela sem efeitos, antes do preflight
e imediatamente antes das escritas exclusivas. No caminho opt-in, rejeição após
preflight fecha somente os recursos próprios do controlador, sem iniciar a VM.
A ausência do callback preserva o caminho histórico. Nenhum estado novo foi criado.

Após tentativa de abertura, `NOT_OPENED` só é aceito com aborto, motivo presente
e zero chamadas: o controlador concreto prova `claimed=false`, ou seja, nenhum
START_INTENT emitido por ele. Se houve claim, mesmo que start tenha resposta
incerta, o controlador deve solicitar STOP e comprovar TERMINATED; ausência dessa
prova continua SHUTDOWN_UNCONFIRMED. Verificadores rejeitam NOT_OPENED associado a
gerações. Essa correção prospectiva não altera os recibos históricos.

**LIVE PILOT COMPLETE / VERIFIED; SCIENTIFIC VALIDATION PENDING.** Em 22/10/2026,
o fluxo abaixo foi executado com autorização específica sobre os três snapshots
autorais. O recibo privado reaberto registra três chamadas, três resultados S12
válidos, zero retry/fallback/erro operacional e encerramento `TERMINATED`. Essa
evidência posterior não reescreve o contrato originalmente entregue nem converte
os rótulos do modelo em referência científica.

**Estado da entrega original: IMPLEMENTED / VERIFIED OFFLINE; LIVE NOT AUTHORIZED.** Este contrato aplica o
[planejamento S40-P](experimental-llm-live-pilot-plan-v1.md) em extensão independente,
por [ADR-044](15-decisions.md#adr-044--supervisão-prospectiva-separada-do-registro-s39).
Há um caminho para o transporte HTTP original, bloqueado por padrão. Nenhuma
sessão real, autorização humana, limite financeiro aprovado ou controle GCP
concreto foi criado nesta entrega. Evidências em
[development.md](development.md#supervisão-prospectiva-offline--s41-p).

Atualização operacional histórica de 22/10/2026: S42 foi implementado e o ensaio S43 sem
geração verificou VM, shutdown, SSH/IAP, HTTP autenticado, modelo/runtime e timer.
Um novo dossiê S41 LIVE foi preparado para os mesmos três snapshots e reaberto no
preflight final com os artefatos efetivos. A execução continua não autorizada até
aprovação hash-bound da recuperação, do plano/grant, do shutdown e da Config
operacional. Essas aprovações foram depois concedidas e consumidas pelo piloto
concluído; não são reutilizáveis. Esta atualização não altera o contrato abaixo.

## Arquitetura e reutilização

`extensions/s41_p/` separa:

| Módulo | Responsabilidade |
| --- | --- |
| `contracts.py` | Limites explícitos, declaração de autorização, observação e interface SessionControl |
| `plan.py` | Plano privado, identidade, direitos, configurações e fingerprint |
| `supervision.py` | Worker isolado, adapter v2, transporte e cancelamento |
| `workflow.py` | Gates, baseline independente, limites, tentativas e encerramento |
| `verification.py` | Reabertura de arquivos e validação, sem análise ou controle cloud |

Fluxo: admissão sintética S39 persistida → evidência prospectiva de permissão →
plano/hash → autorização específica → preflight → baseline S12 → abertura
controlada → tentativas v2 → encerramento → recibo → consulta offline.

Reutiliza RawDocument, PreparedDocument/PreparedReference, RightsRecord,
Classifier/ClassificationResult/EvidenceSpan e a baseline sem modificar seus
contratos. Reutiliza parser, prompt, Settings e HttpTransport originais v2/v1.
Nenhuma dependência nova; Python 3.12 e biblioteca padrão. S39 continua rejeitando
LIVE em seu próprio registro. Os novos descritores LLM usam
`registry_version=s41-method-registry-v1`; não são recibos S39 nem bundles S35.

O fingerprint S39 cobre todo `experimental/`, mas não uma nova extensão irmã.
S41 acrescenta seus próprios `.py` ao mapa histórico, sem modificar o cálculo S39.
Após um resultado, alterações no software bloqueiam a reabertura sob outro código;
reabrir com a versão correspondente, sem reescrever planos antigos.

## Entradas e direitos

Somente os três snapshots originais de `s37_gcp.synthetic.documents()`, na ordem
original e com referências exatas, são aceitos. A quarta fixture S39 não é admitida.
Python/runtime, NFC, timestamps e hashes participam da identidade já existente.
Nenhum documento real, oito funcionais ou 60 científicos entra neste incremento.
Não há coleta, seleção de diretório ou preparação oportunista de novos textos.

O registro S39 original diz “No live inference” e permanece intacto. O programa
não transforma essa restrição em permissão. Exige um novo envelope privado
`s41-processing-grant-v1`, fornecido pelo responsável, contendo:

- `mode` (SIMULATED ou LIVE), `purpose=AUTHOR_SYNTHETIC_CLASSIFICATION_ONLY`,
  `reference` e `environment=aries-llm/us-central1-a/aries-llm-dev`;
- `predecessor_rights_sha256`, hash dos bytes do registro S39 preservado;
- `processing_allowed=true` explícito e `items`, um par de RightsRecord
  raw/prepared por entrada, na mesma ordem;
- direitos internos permitidos e hashes dos dois artefatos; `terms_reference` e
  `rights_notes` prospectivos distintos dos registros anteriores.

O envelope delimita finalidade e ambiente; não substitui RightsRecord S15 nem
altera os direitos históricos. Direitos e hashes são reabertos antes e durante a
execução e na consulta. A verificação jurídica das novas evidências e a resolução
expressa da restrição anterior cabem ao responsável. Texto diferente não prova
licença válida; o código verifica estrutura/declaração, não interpreta termos.
Fixtures de teste dizem TEST_ONLY e não constituem aprovação de uso real.

## Plano e autorização

`plan.build(admission, grant_path, output, mode=..., limits=...)` é offline e
retorna o hash canônico esperado. O plano inclui data, caminhos privados, hashes
dos arquivos de admissão, referências integrais, grant/hash, métodos/configurações,
limites, software e política zero retry/fallback. `plan.reopen()` revalida tudo.
O envelope tem `schema=s41-supervised-comparison-v1`; não migra versões anteriores.

`Limits` não possui valores implícitos: `max_calls` (1–3), `session_seconds`,
`attempt_seconds`, `shutdown_reserve_seconds`, `budget_usd`, `margin_usd`,
`max_total_tokens`, `deadline_utc` e `continue_invalid` são obrigatórios.
Números não finitos, booleanos como contagens e combinações incompatíveis são
rejeitados. A configuração original conserva saída máxima 1024 por geração;
o preflight reserva entrada estimada mais esse máximo para os três snapshots.
Para executar, a reserva de cancelamento deve ser pelo menos dois segundos,
além de tempo suficiente para o desligamento real demonstrado pelo controle.
Valores nos testes são fixtures, não aprovam os limites sugeridos em S40-P.

`Approval` exige referência, responsável identificado por declaração, hash exato
do plano, modo, finalidade, expiração UTC e `revoked=false`. É fornecido fora do
runner. `workflow.run()` recebe `expected_plan_sha256`, `authorization`, `control`
e, somente no caminho futuro LIVE, `enable_live=True` e `key_file`. O padrão
`False` rejeita LIVE antes do controle/transporte. Simulação exige sua própria
autorização e nunca serve como permissão para LIVE.

A declaração não autentica uma pessoa por assinatura: arquivos e implementação
do controle pertencem à fronteira confiável do operador local. A aprovação exige
revisão humana externa; não basta fabricar um JSON válido. Não há CLI que ligue VM.
Uma marca privada exclusiva `used-<hash-da-aprovação>.json` impede reutilizar a
mesma aprovação. Falha após a marca também consome a sessão; não há retry implícito.
Não apagar a marca para repetir: outra sessão exige nova aprovação/referência.

## Supervisão e fronteira operacional

`SessionControl` é uma interface obrigatória, separada do classificador:

| Operação | Obrigação da implementação futura |
| --- | --- |
| `preflight()` | Sem start/geração; verificar autorização operacional, ambiente parado, permissões, chave privada e margem financeira; fornecer evidências identificadas |
| `open(stop_deadline_utc)` | Armar mecanismo independente de encerramento antes do start autorizado; abrir somente túnel privado e verificar readiness/autenticação |
| `observe()` | Observar modelo/runtime/binário/configuração efetivos, recursos, tokens e limite conservador de custo; nunca atribuir configuração esperada a observação real |
| `close(deadline_utc)` | Interromper geração remota, fechar túnel próprio, solicitar stop e confirmar administrativamente TERMINATED dentro do prazo |

**Nenhuma implementação GCP dessas operações é entregue.** Testes usam controle
falso com proveniência SIMULATED. Seus estados TERMINATED não descrevem a VM real.
O controle futuro deve limitar a duração de todas essas chamadas: o supervisor
consegue matar o processo da geração, mas não garante retorno de um controle
defeituoso/bloqueado nem sobrevive sozinho à perda do host/SIGKILL. Watchdog externo,
cancelamento do servidor, confirmação administrativa e ensaios de falhas do controle
são bloqueadores LIVE, não fatos demonstrados pelas fixtures.

`Observation` vincula ambiente, SHA do GGUF, commit e hash binário do runtime,
configuração v2, contexto 32768, tokens de entrada por snapshot, teto estimado de
custo da sessão, flags de segurança/watchdog e referência da evidência. Esperados
reutilizam S37-GCP.1; não são novas medições. O preflight anterior ao boot deve
identificar sua evidência histórica e projeção conservadora; `observe()` após
abertura deve confirmar valores efetivos antes da primeira geração. `safe` reúne
checks documentados de memória, loopback, firewall, IAP, autenticação e ausência
de exposição; uma implementação real não pode retorná-lo sem verificá-los.

O runner verifica `custo_limite + margem <= orçamento`, token fit/total planejado,
identidades e watchdog antes de abrir e antes de cada tentativa. Durante espera,
revalida cancelamento/autorização/plano em polling e solicita nova observação a
cada segundo. Isso não mede faturamento: fonte/data/moeda da tarifa, compute,
disco/rede/impostos e margem devem sustentar a projeção no recibo operacional
privado referenciado. Orçamento GCP não é corte automático; tokens não são preço
por token. Sem evidência de custo e limite suficiente, não iniciar/continuar.

O relógio monotônico e o deadline UTC limitam a sessão a partir do início do
workflow após preflight (inclui baseline, boot, carregamento, geração e stop).
Nova tentativa exige tempo restante superior ao timeout e reserva de shutdown.
Há no máximo três tentativas, ordem fixa, sem retries ou fallback. O subprocesso
usa `spawn`; timeout/cancelamento termina, aguarda e, se necessário, mata o worker.
Isso fecha o cliente; interromper a computação remota é responsabilidade de close.

## Resultados, erros e encerramento

Cada método consome o mesmo snapshot integral e preserva resultado independente.
A baseline é executada primeiro, sem LLM, com descritor S39 original. Worker LIVE
constrói HttpTransport original (loopback fixado por Settings, chave privada,
sem proxy/redirect/retry) somente depois dos gates. Worker SIMULATED usa fixture,
com telemetry null: latência do processo simulado não é latência do modelo.
Não há seleção automática de endpoint/modelo ou alteração do prompt/parser.

| Estado | Significado |
| --- | --- |
| SUCCEEDED | Resultado S12 válido; pode ser abstenção válida |
| INVALID_RESPONSE | Saída rejeitada; nunca convertida em irrelevant |
| OPERATIONAL_ERROR | Timeout/transporte/processo/supervisão; resultado null |
| BLOCKED_AUTHORIZATION | Rejeição do adapter; resultado null |
| COMPLETE (sessão) | Todas as três tentativas registradas dentro dos limites e encerramento confirmado; não significa três resultados válidos |
| ABORTED (sessão) | Gate, erro, interrupção ou limite impediu completar |
| SHUTDOWN_UNCONFIRMED | Encerramento não confirmado; incidente pendente, inclusive STOPPING |

Erro operacional, gate ou identidade interrompem a sessão. INVALID_RESPONSE só
permite avançar se `continue_invalid=true` estava no plano. Em LIVE, usage ausente
ou acima da reserva também interrompe, mesmo com resultado contratual válido.
Motivos controlados são preservados; exceções arbitrárias viram SESSION_FAILED
sem texto potencialmente sensível. Cancelamento/limite durante worker gera linha
SUPERVISION_BLOCKED com motivo específico da sessão quando conhecido. Falhas de
disco/perda do host podem deixar arquivos parciais; ausência de recibo não é sucesso.

Mesmo falha parcial de `open()` entra em `finally/close`. Retorno diferente de
TERMINATED ou exceção no close produz SHUTDOWN_UNCONFIRMED. Exceder o limite total
produz ABORTED, mesmo que as respostas tenham sido válidas. Não se promete que
um finally Python substitua o watchdog ou a verificação administrativa.

## Artefatos e reabertura

Somente diretórios privados sob `data/` via storage S39: criação exclusiva,
diretórios 0700, arquivos 0600, envelopes canônicos/hash. Plano, grant, aprovação,
marca de uso, attempts e recibos permanecem fora do Git. Não se armazenam chaves
nem campos de raciocínio oculto; somente conteúdo final, resultado/erro e telemetria
efetivamente retornada. Recibo inclui tempos, arquivos/hashes, observações, modo,
cenário simulado (null em LIVE), encerramento e `scientific_evaluation=NOT_PERFORMED`.

`verification.inspect(output)` não prepara, classifica, transmite ou inicia
processos. Reabre direitos/autorização/plano, valida membros, tempos, métodos,
estados, hashes, identidade S12 e reprocessa somente o JSON final pelo parser
original para conferir o resultado/evidência. Hash lógico liga plano, modos,
estados e resultados; hashes de arquivo cobrem também tempos e conteúdo final.
O hash do plano inclui seus caminhos/data: não há promessa de invariância entre
planos criados novamente em diretórios diferentes.

Revogação ou mudança posterior de direitos/autorização bloqueia consulta, preservando
bytes anteriores para auditoria. Expiração é avaliada no instante inicial histórico
ao reabrir; execução verifica continuamente a validade corrente. AGREE/DISAGREE
somente compara decisão/rótulo de dois resultados válidos. Ausência/falha produz
NOT_COMPARABLE. Nenhum desses valores mede acurácia.

## Reprodução offline e GO/NO-GO

Na raiz, com dependências de desenvolvimento já instaladas:

```sh
.venv/bin/python -m pytest -q tests/test_s41_p.py
MYPYPATH=src:extensions:experimental .venv/bin/mypy extensions/s41_p
```

As fixtures criam admissão, grant e autorização TEST_ONLY em diretório temporário,
executam transportes simulados, reabrem recibos e verificam cancelamento. O teste
da conexão do worker LIVE substitui HttpTransport por fixture antes da chamada;
não é sessão real, não tem chave e não gera recibo de observação LIVE.

| Gate futuro | Responsável / evidência | Estado atual |
| --- | --- | --- |
| Código, contratos e regressões | Engenharia; testes/checks locais | Verificado offline |
| SessionControl concreto limitado, watchdog e shutdown | Operação; implementação revisada e ensaio S43-P | Verificado operacionalmente sem geração; deve ser reaberto no piloto |
| Identidade efetiva, readiness, chave, memória e rede privada | Operação; ensaio S43-P e novo preflight somente leitura | Verificado no ensaio; revalidação antes da primeira geração é obrigatória |
| Direitos prospectivos dos três snapshots exatos | Responsável pelo projeto; grant `b9c06d0...` | Grant reaberto; adoção explícita pelo novo dossiê ainda pendente |
| Tarifa, margem, orçamento USD e prazos | Responsável financeiro; limites do novo dossiê | Janela/limites preparados; aprovação pendente; faturamento real desconhecido |
| Plano/hash, software, política de falha e autorização de uma sessão | Responsável pelo experimento; dossiê privado novo | Preparado e reaberto; autorização hash-bound ausente |
| Avaliação científica | Governança acadêmica/protocolos vigentes | Não iniciada por este incremento |

Próximo passo: aprovar separadamente a recuperação do scheduling consumido e a
sessão LIVE específica, incluindo plano, grant, Config, janela e orçamento. Sem
essas decisões, manter LIVE NOT AUTHORIZED. Não reutilizar autorizações anteriores.

## Fronteira científica

A proposta exploratória independente de anotadores externos continua proposta
para discussão, sem parecer do orientador presumido. S15/S17/S24/S25 não mudam.
S19 UNRESOLVED; S24 PENDING/Ready=NO; Label Guide NOT FROZEN; S28 NO_ELIGIBLE_WINNER;
S29 modelo decidido; S30 READY_FOR_MACHINE_PASSES=NO; A07 pendente; OQ-009 aberta;
P4 parcial; P5 científico NOT STARTED. Não há avaliação, métricas, feedback humano,
LangGraph, RAG/FAISS, extração ou sumarização LLM, frontend ou alertas novos.
