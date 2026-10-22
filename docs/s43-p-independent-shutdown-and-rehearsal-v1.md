# S43-P — encerramento independente e ensaio sem geração v1

## Encerramento operacional — 22/10/2026

**NO-GENERATION REHEARSAL VERIFIED / VM TERMINATED.** A sessão
`s43-p-no-generation-rehearsal-20261022T153000Z` reabriu seus planos e autorizações,
recuperou o scheduling anterior e aplicou `terminationTime=15:48:30Z`/STOP. Houve
um único `START_INTENT` e uma única inicialização. O timestamp derivado GCE foi
verificado, SSH/IAP ficou pronto na terceira tentativa transitória, loading HTTP
503 foi observado e os dois GETs permitidos terminaram em HTTP 200 autenticado com
modelo `gpt-oss-20b`.

Modelo, runtime, binário e timer guest foram atestados. STOP confirmou
`TERMINATED` em 287,434203 s desde o claim; túnel e processos foram encerrados, não
restou operação zonal pendente e 24 artefatos selados foram reabertos.
`generation_calls=0`. O scheduling consumido continua configurado e requer plano de
recuperação próprio. Esta evidência encerra o ensaio, não concede autorização S41,
não valida classificação e não promove A09 ou qualquer gate científico.

## Contrato temporal do watchdog validado antes do scheduling — checkpoint histórico

A sessão de 2026-10-22 às 10h45 BRT recuperou o scheduling anterior e aplicou
`terminationTime=14:03:30Z`/STOP, mas terminou em `NO_GO_BEFORE_START` com
`WATCHDOG_NOT_ARMED`. A VM permaneceu `TERMINATED`; não houve `START_INTENT`,
start, SSH, HTTP ou geração. O lease usava o STOP principal `13:58:30Z` como
deadline do watchdog e o teto `14:05Z` como confirmação, intervalo de 390 s que o
contrato S42 limita a 300 s. Autorizações e scheduling dessa sessão permanecem
consumidos e os recibos privados não são reescritos.

Os dois controles agora preservam semânticas distintas. O controlador principal
continua com `stop_at=planned_stop`, enquanto o watchdog independente usa
`stop_at=terminationTime` e `finish_at=hard_success_deadline`; no caso observado,
o intervalo passa a 90 s. O GCE mantém o mesmo `terminationTime` absoluto com ação
STOP. O limite interno de 300 s do watchdog não foi ampliado.

`s42_p.watchdog.build_lease()` é a construção canônica compartilhada pelo ensaio e
pelo adaptador de manutenção. O mesmo `validate_lease()` roda durante o preflight,
na confirmação imediatamente anterior a `set-scheduling`, antes do armamento e no
processo destacado. O hash validado é comparado ao lease reconstruído e ao lease
entregue ao processo. Prazo inválido, divergência ou reserva insuficiente falham
antes da mutação; o armamento real ainda precisa produzir `watchdog-ready.json` e
permanecer vivo antes de `START_INTENT`.

Essa correção foi verificada somente offline com o entrypoint concreto e fronteiras
externas simuladas. Nova execução requer publicação/Quality, recuperação própria do
scheduling consumido, dossiê v2 e autorizações novas; não autoriza piloto LIVE.

## Integração de preflight e janela temporal S41/S43

A tentativa operacional de 2026-10-22 terminou em `NO_GO_BEFORE_START`. O
scheduling aprovado foi aplicado, mas nenhum `START_INTENT`, start, SSH, HTTP ou
geração ocorreu. Dois defeitos de composição foram comprovados: o entrypoint
escolhia `audit/` dentro do diretório que o próprio contrato de armazenamento
protegia; e a compatibilidade dos limites S41/S43 era verificada somente depois de
`set-scheduling` e depois de armar o watchdog. Os recibos privados e a autorização
consumida permanecem imutáveis.

O dossiê prospectivo v2 vincula um diretório de execução privado irmão. Dossiê,
planos e aprovações continuam no diretório protegido; lease, auditoria,
`START_INTENT`, shutdown e resultado nascem somente no diretório de execução, que
deve ser novo, inexistente e independente. Caminho interno ao dossiê, symlink,
output existente ou diretório fora de `data/` falham antes de qualquer comando
mutável. Dossiês v1 históricos continuam legíveis, mas não são reescritos.

A fonte temporal aprovada é o `ShutdownPlan` S43 e o teto do dossiê. A projeção
possui quatro instantes distintos:

| Marco | Semântica |
| --- | --- |
| `start_not_before` | primeiro instante em que `START_INTENT` pode ser criado |
| `planned_stop` / `stop_at` | início lógico do shutdown solicitado pelo controlador |
| `terminationTime` / deadline S41 | fallback administrativo absoluto que inicia STOP |
| teto operacional / `finish_at` | último instante para confirmar `TERMINATED` com sucesso |

O plano estrutural S41 do ensaio deve usar `deadline_utc=terminationTime`,
`session_seconds=terminationTime-start_not_before` e
`shutdown_reserve_seconds=terminationTime-planned_stop`. O controle S42 deriva
`stop_at` do STOP planejado e `finish_at` do teto operacional S43. A janela de
incidente posterior serve somente a acompanhamento; nunca transforma ausência de
`TERMINATED` no teto em sucesso. Essa projeção não altera o contrato S41 LIVE de
geração.

O executor agora cria o controle antes de preparar a mutação e executa, sem gravar
outputs, hashes, autorizações, Config, plano S41, projeção temporal, output novo,
identidade, baseline, orçamento, credenciais locais, concorrência e firewall. Só
depois `AdministrativeShutdownGuard` pode produzir e executar `set-scheduling`.
Após o readback, o preflight repete os gates sujeitos a mudança, cria o diretório
de execução e arma o watchdog. Erro determinístico deixa contadores de scheduling,
start e geração em zero; falha depois de `START_INTENT` mantém STOP e confirmação
obrigatórios.

## Correção do contrato de prontidão administrativa

A referência REST do Compute Engine separa a configuração solicitada
`scheduling.terminationTime` do valor derivado output-only
`resourceStatus.scheduling.terminationTimestamp`. A implementação anterior lia
`terminationTimestamp` na raiz, caminho inexistente no schema oficial. Fixtures
com o mesmo erro mascaravam a incompatibilidade. Esse defeito explica por que um
payload GCE conforme seria visto como ausente; o payload bruto da manutenção
abortada não foi preservado e não permite afirmar se houve qualquer condição
adicional naquela leitura.

O guard agora lê somente o caminho oficial e produz três resultados distintos:

- `TERMINATION_TIMESTAMP_NOT_OBSERVED` quando o campo derivado ainda não aparece;
- `TERMINATION_TIMESTAMP_INVALID` para estrutura ou RFC 3339 inválidos;
- `TERMINATION_TIMESTAMP_MISMATCH` para instante válido diferente do plano.

Representações com offset ou precisão diferentes são equivalentes somente quando
normalizam para o mesmo instante UTC. A documentação define o campo ao entrar em
RUNNING, mas não garante visibilidade atômica na primeira resposta. Por prudência,
somente `NOT_OBSERVED` admite nova observação, sem criar janela: o mesmo orçamento
de boot, deadline global e reserva de shutdown continuam vigentes. Autorização e
watchdog são revalidados em cada ciclo. Nenhum SSH pode começar antes de `VERIFIED`.
Erros inválidos/divergentes e qualquer mudança de identidade, ação ou scheduling
continuam permanentes e fail-closed.

O diário append-only aceita `ADMIN_READINESS` com allowlist fixa: estado, caminho,
presença, resultado, sequência de observação e segundos disponíveis. Timestamp
observado, resposta completa, credenciais e stderr não são persistidos. Essa
correção foi verificada somente com respostas REST sintéticas; revalidação
operacional exige novo plano/hash e autorização.

## Recuperação append-only após a manutenção abortada

A manutenção de 2026-10-21 foi executada por um heredoc privado efêmero. O loop de
boot gravava `latest-boot-state.json` a cada consulta. A primeira observação STAGING
foi criada com exclusividade; a segunda tentou o mesmo caminho e foi corretamente
recusada por `storage.save`. O erro ocorreu dentro da mesma sessão, não por resíduo
anterior. O código efêmero não era `GcpSessionControl.record()`, que já usa UUID.

O caminho prospectivo versionado é `s43_p.maintenance.MaintenanceOrchestrator`.
`AppendOnlyEventLog` grava `event-NNNNNN.json` por criação atômica exclusiva. Uma
colisão concorrente reabre todos os envelopes, avança a sequência e nunca ignora um
evento; `event_id` duplicado, lacuna, envelope inválido ou falha de disco encerram o
fluxo. O último estado é derivado da sequência, sem arquivo `latest`. Apenas schemas
de payload sanitizados são aceitos; comandos, stderr e respostas administrativas
arbitrárias não entram no diário.

O start é consumido por criação exclusiva de `START_INTENT` como primeiro evento.
Dois processos não podem obter a mesma sessão: somente um cria `event-000001.json`;
uma reabertura ou concorrente falha antes do pedido ao provedor. Depois do start,
qualquer falha passa pelo shutdown;
somente `TERMINATED` é confirmação. O componente não importa Classifier nem oferece
geração. O adaptador operacional concreto `s43_p.operational.GcpMaintenancePort`
usa os limites, GCloud, SSH/IAP, watchdog e atestação existentes; dados privados
permanecem fora do Git.

### Adaptador e entrypoint concretos

O entrypoint versionado `python -m s43_p <diretório-privado>` é somente preparação
por padrão. `--execute-live` não cria autorização: reabre dossiê, plano e aprovação
hash-bound, confere fingerprints de software/firewall, orçamento, relógio, reserva,
identidade, `TERMINATED` e concorrência antes da primeira mutação. Ele aplica o
scheduling pelo guard, exige readback independente e só então arma o watchdog e
entrega o controle ao `MaintenanceOrchestrator`.

O executor independente do ensaio reabre ainda a Config e calcula, pela mesma
função usada por S42, o fingerprint da listagem completa e não vazia de regras do
projeto. Esse gate ocorre antes de `set-scheduling`; o preflight mantém a
revalidação imediatamente anterior ao start. Respostas em array e wrapper `items`
são normalizadas e ordenadas. Filtro manual que resulte em `[]` é erro de plano,
não evidência válida de uma política sem regras.

`GcpMaintenancePort` implementa todos os métodos do protocolo com componentes
existentes. O start é único; o timestamp derivado precede SSH; o probe `sudo -n`
prova acesso estrito; SCP por IAP transfere somente instalador e unidades fixas para
staging derivado do hash do plano. O instalador versionado é executado sem shell
local livre e a sonda completa confirma modelo, runtime, binário, segurança,
active/enabled, prazo monotônico e hashes. STOP e confirmação administrativa não
dependem do SSH. Uma resposta incerta de scheduling admite apenas readback, nunca
repetição cega. O watchdog independente usa `terminationTime` como fallback e o
orquestrador continua responsável pelo stop planejado anterior.

Testes offline percorrem entrypoint, adaptador concreto e orquestrador com apenas
as fronteiras GCP/guest substituídas. Sucesso e falha confirmam recibos, zero
geração e shutdown. Essa evidência não afirma execução real ou timer instalado.

### Evidência operacional da manutenção

Em 2026-10-21, sessão privada nova executou o adaptador concreto com uma única
inicialização e zero geração. O guard confirmou
`resourceStatus.scheduling.terminationTimestamp` na primeira observação em
`RUNNING`. SSH/IAP apresentou dois estados transitórios sanitizados e ficou pronto
na terceira tentativa limitada. A instalação e a sonda integral atestaram as duas
unidades pelos hashes do plano. STOP confirmou `TERMINATED`, reforçado por readback
administrativo independente; nenhuma operação zonal permaneceu pendente. Os 28
eventos e seus hashes ficam privados. O scheduling absoluto continua configurado e
requer transição própria para remoção. O ensaio independente e LIVE não ocorreram.

## Transição explícita do scheduling expirado

`SchedulingRecoveryPlan` vincula a identidade numérica exata, o hash do plano
consumido, o prazo vencido, o fingerprint completo do scheduling observado e seu
baseline. `recovery_command()` só prepara a limpeza quando a VM está TERMINATED, a
configuração ainda é idêntica, o prazo está vencido e uma nova autorização específica
e vigente permite `allow_clear_expired_scheduling`. Não há execução implícita.

Após futura limpeza, `verify_recovered()` exige readback TERMINATED com scheduling
igual ao baseline e sem `terminationTime`, ação ou `maxRunDuration`. Somente então um
novo `ShutdownPlan`, com outro prazo e outra autorização, pode ser aplicado e
reaberto. A autorização consumida não atende o schema de recuperação. VM ativa,
identidade divergente, mudança concorrente ou ausência de readback bloqueiam a
transição. O rollback histórico permanece preservado; novos ciclos devem usar o
procedimento explícito.

**Estado histórico anterior à segunda manutenção:** ORCHESTRATOR RECOVERED /
VERIFIED OFFLINE — NEW MAINTENANCE AUTHORIZATION PENDING; GUEST TIMER, REHEARSAL
AND LIVE BLOCKED.

Auditoria final dos gates em 2026-10-21: a proposta de 1200 s foi invalidada porque
colocava `terminationTime` exatamente no teto. `maximum_vm_seconds` começa no
instante mínimo autorizado para solicitar o start, não em RUNNING. Um plano de
manutenção deve manter, dentro desse teto, a janela até `terminationTime`, os 30 s
de tolerância para o início do stop pelo provedor e 60 s locais para confirmar o
estado. Para teto de 1200 s, a janela máxima até `terminationTime` é 1110 s; início
tardio reduz o tempo restante. Não confirmar TERMINATED até o teto é incidente.

A manutenção pode começar com o timer prospectivo ausente porque sua finalidade é
instalá-lo sob scheduling GCE e watchdog já validados. Depois da instalação, o
orquestrador exige o contrato, os dois hashes, active/enabled e prazo monotônico no
teto de 55 min + 1 s. O ensaio posterior continua a exigir essa atestação antes do
start. Aprovações de recuperação e shutdown possuem schemas e hashes distintos;
nenhuma delas é uma autorização S41 LIVE ou concede geração.

Registro operacional posterior: um plano específico aplicou/readback real do prazo
GCE/STOP. A única inicialização autorizada chegou a STAGING, mas abortou antes de
SSH por tentativa de sobrescrever recibo privado imutável. Shutdown confirmou
TERMINATED; zero geração, timer guest não instalado e ensaio não executado. Esta
evidência não altera os contratos prospectivos abaixo nem autoriza repetição.

Este contrato prepara as proteções que faltam antes de um novo ensaio operacional
S43-P. Ele não é um plano executável, não contém aprovação, não implanta systemd,
não modifica a VM e não autoriza inferência. Os checkpoints e recibos S37–S43
permanecem imutáveis.

## 1. Escopo e decisões preservadas

A extensão `extensions/s43_p/` compõe S41/S42 sem alterar Classifier,
ClassificationResult, prompt/parser v2, modelo, runtime ou métodos científicos.
Ela prepara:

1. um prazo GCE absoluto por `terminationTime` e
   `instanceTerminationAction=STOP`;
2. um timer systemd guest relativo ao boot, fixado em 55 minutos;
3. um ensaio S42 diagnóstico que chega a SSH/IAP, guest probe e readiness, mas não
   importa classificador nem chama geração.

O watchdog local S42 continua ativo. Cada camada cobre uma falha diferente e
nenhuma, isoladamente, prova encerramento:

| Camada | Independência | Limite residual |
| --- | --- | --- |
| Prazo administrativo GCE | host local e guest | o início do stop pode atrasar até 30 s; exige API de controle disponível e confirmação posterior |
| Timer guest 55 min | host local, SSH/IAP e processo de inferência | não cobre falha total do guest/systemd; é um teto fixo, não autorização reutilizável |
| Watchdog S42 | worker principal | depende do host, energia, rede, credenciais e processo local |

O estado seguro final é observado somente quando a instância exata aparece como
`TERMINATED`. Aceitação de comando, `STOPPING` ou disparo do timer não bastam.

## 2. Contrato HTTP 503 consolidado

No runtime fixado, somente `GET /health`, HTTP 503, Content-Type JSON e o envelope
exato abaixo produzem `MODEL_LOADING` transitório:

```json
{"error":{"code":503,"message":"Loading model","type":"unavailable_error"}}
```

Os formatos `{"status":"loading model"}` e
`{"error":{"message":"Loading model"}}` não possuem evidência versionada do
runtime aprovado e falham fechado. HTTP 401/403, identidade divergente, corpo
desconhecido e outros 503 também falham imediatamente. A repetição pertence à
readiness dentro do mesmo orçamento de boot; não existe retry de geração.

Referência primária do runtime:
[API endpoints do commit fixado](https://github.com/ggml-org/llama.cpp/blob/d81235049384534c167caea52b85a694f6103d14/tools/server/README.md#api-endpoints).

## 3. Prazo administrativo absoluto

A configuração candidata usa `gcloud compute instances set-scheduling` somente
para `aries-llm-dev`, projeto `aries-llm`, zona `us-central1-a` e instance ID
`6304499999093095626`. A ação permitida é exclusivamente `STOP`.

A documentação Compute Engine determina que uma instância existente deve estar
parada para atualizar scheduling, que o limite deve ficar entre 30 segundos e 120
dias e que o início da terminação pode atrasar até 30 segundos. O timestamp
absoluto é RFC 3339; ao iniciar,
`resourceStatus.scheduling.terminationTimestamp` deve refletir o prazo.
[Limites de runtime](https://docs.cloud.google.com/compute/docs/instances/limit-vm-runtime)
e [referência de set-scheduling](https://docs.cloud.google.com/sdk/gcloud/reference/compute/instances/set-scheduling).

### 3.1 Plano e fingerprint

`ShutdownPlan` registra:

- recurso/selfLink e instance ID fixos;
- horários UTC de preparação, início mínimo, stop planejado e terminação;
- janela máxima de 3600 s, reserva de 60–300 s e tolerância documentada de 30 s;
- hash do scheduling completo anterior e hash de suas propriedades não relacionadas
  ao limite;
- referência de autorização vinculada ao hash do plano;
- nomes, versão e hashes esperados das duas unidades guest.

Um plano só pode nascer de `TERMINATED` e de scheduling sem
`terminationTime`, `instanceTerminationAction` ou `maxRunDuration`. Configuração
preexistente exige revisão humana; ela não é sobrescrita.

O teto específico do dossiê é validado separadamente por
`validate_maintenance_window()`: `session_seconds + 30 s do provedor + 60 s de
confirmação <= maximum_vm_seconds`. O stop planejado permanece anterior ao prazo,
mas não substitui essa margem rígida.

### 3.2 Aplicação futura

Uma futura ferramenta autorizada deverá executar, nesta ordem:

1. descrever a instância e revalidar identidade numérica, selfLink, estado e o
   fingerprint integral capturado;
2. reabrir autorização específica, não revogada, ainda válida e vinculada ao hash;
3. confirmar prazo futuro, margem, custo e a ação `STOP`;
4. obter de `AdministrativeShutdownGuard.application_command()` o comando
   estruturado preparado;
5. executá-lo explicitamente pelo boundary GCP já existente;
6. descrever de novo a VM e exigir `terminationTime` exato, ação `STOP`, ausência
   de `maxRunDuration` e propriedades restantes sem alteração;
7. apenas então permitir start.

O módulo atual termina no passo 4: construir comandos não os executa. A alteração
administrativa, o readback e seus recibos continuam **NOT PERFORMED**.

### 3.3 Concorrência e rollback

Qualquer mudança entre a captura e a aplicação produz
`SCHEDULING_CONCURRENT_CHANGE`. Após o start, o controle reabre scheduling e exige
também `resourceStatus.scheduling.terminationTimestamp` igual ao prazo aprovado.

Rollback nunca ocorre durante estado ativo ou incerto. Depois de `TERMINATED`
confirmado, o guard pode preparar `--clear-termination-time` e
`--clear-instance-termination-action`; a restauração só é aceita se o scheduling
voltar exatamente ao hash anterior. Uma divergência permanece incidente aberto.

## 4. Timer guest curto

Os artefatos prospectivos são:

- `aries-gcp-endpoint/guest/systemd/aries-session-stop.timer`;
- `aries-gcp-endpoint/guest/systemd/aries-session-stop.service`;
- `aries-gcp-endpoint/guest/install_s43_safety.sh`.

O timer usa `OnBootSec=55min`, `AccuracySec=1s`, `RandomizedDelaySec=0` e
`Persistent=false`; o serviço oneshot solicita `systemctl poweroff`. O teto de 55
minutos antecede o máximo administrativo histórico de 60 minutos. Um plano menor
deve manter seu prazo GCE menor; o timer é o teto guest e nunca amplia a autorização.

O instalador é um artefato para uma futura janela autorizada. Ele instala somente
as duas unidades, recarrega systemd, habilita e inicia o timer, e exibe hashes e o
próximo disparo. Se o guest já tiver ultrapassado `OnBootSec`, a ativação poderá
disparar imediatamente; portanto a implantação deve ocorrer sob prazo GCE já
confirmado e terminar com stop administrativo.

O probe prospectivo falha fechado salvo se comprovar simultaneamente:

- contrato `s43-guest-timer-v1`, nomes e hashes esperados;
- unidade ativa e habilitada;
- `NextElapseUSecMonotonic` válido, futuro e no máximo boot + 55 min + 1 s;
- arquivos instalados iguais aos artefatos versionados.

Os hashes calculados localmente são expectativa de artefato. Somente hashes lidos
futuramente de `/etc/systemd/system` são evidência do guest. O timer histórico
`aries-auto-stop.timer` de quatro horas continua registro histórico e não satisfaz
este gate.

Expectativas desta versão:

- timer: `fed005df1af61896f3e79a72d511091bdf25a73c0763fb4763835192ff5e5c84`;
- serviço: `e0f79d3d6624c873f7c76f7e72ad626018d713a38a40bf06885cfc45de2fadfe`.

O contrato recalcula esses hashes dos artefatos locais; alterar uma unidade invalida
um plano anterior em vez de fazer a nova unidade herdar sua autorização.

## 5. Ensaio operacional sem geração

`run_no_generation_rehearsal()` chama apenas `preflight → open → observe → close`.
Não chama `run_session()` nem importa classificador. O entrypoint concreto
`python -m s43_p.rehearsal_operational <diretório-privado>` é dry-run por padrão;
`--recover-expired-scheduling` e `--execute-live` são mutuamente exclusivos,
desabilitados por padrão e exigem os respectivos planos e aprovações válidos.

O plano S41 e seus três snapshots são reabertos somente para reaproveitar limites,
identidades, direitos e gates estruturais do S42. O ensaio não aceita aprovação S41
LIVE: `authorization_path` aponta para a aprovação S43 vinculada ao
`ShutdownPlan`, reaberta em cada gate para observar alteração ou revogação. Esse
schema é rejeitado pelo executor S41 e, portanto, não autoriza `run_session()`, não
cria marcador `used-*` e não concede chamada ao modelo. O resultado registra
`generation_calls=0`. O gate imediatamente anterior ao start também exige que o
relógio UTC tenha alcançado `start_not_before_utc`; registrar esse instante no plano
sem impô-lo não concede início antecipado.

O `Config` do ensaio fixa a porta local 18080, distinta da porta remota 8080.
O controle HTTP chama exclusivamente `GET /health` e `GET /v1/models`, registra
somente códigos/estados sanitizados e distingue `OBSERVED` de `NOT_OBSERVED` para
o loading 503. HTTP 200 imediato é válido e não autoriza reiniciar o serviço para
forçar a transição. A aprovação operacional S42 e a aprovação S43 são projeções da
mesma autorização humana de ensaio, vinculadas respectivamente ao hash do `Config`
e ao hash do `ShutdownPlan`; não constituem uma terceira decisão humana.

### Fase 0 — implantação protegida

1. Novo dossiê, plano/hash, orçamento, prazo e autorização específicos.
2. VM exata confirmada `TERMINATED`; nenhuma sessão concorrente.
3. Prazo GCE/STOP aplicado e reaberto administrativamente.
4. Em janela de manutenção própria, instalar o timer sob o prazo GCE, atestá-lo,
   parar e confirmar `TERMINATED`.
5. Reabrir offline os recibos. Falha em qualquer item mantém NO-GO.

### Fase 1 — preflight do ensaio

- revalidar plano, direitos, software, orçamento, chave regular/restrita, known
  host, OS Login, firewall e watchdog;
- reabrir scheduling em `TERMINATED` e seus fingerprints;
- reservar shutdown antes do prazo administrativo.

### Fase 2 — start e SSH/IAP

- registrar timestamp antes da solicitação inicial de start;
- iniciar apenas a VM existente;
- aguardar `RUNNING` sem tratá-lo como prontidão SSH;
- usar chave explícita, IAP, `BatchMode=yes`, `StrictHostKeyChecking=yes`,
  `ConnectTimeout=10`, forward somente loopback e `sudo -n`;
- manter drenagem sanitizada e grupos próprios já implementados por S42.

### Fase 3 — atestação e readiness

- reabrir `resourceStatus.scheduling.terminationTimestamp` do GCE antes de SSH;
- comprovar timer guest, modelo/GGUF, binário, commit do runtime, serviço, memória,
  bind loopback e firewall;
- consultar `/health` e `/v1/models` com Bearer privado;
- exigir `gpt-oss-20b` e o contrato 503 estrito quando em loading;
- não executar POST, geração, classificação ou inferência.

### Fase 4 — encerramento e reabertura

Em sucesso, erro, timeout, watchdog perdido ou interrupção: fechar somente processos
da sessão, solicitar stop e confirmar `TERMINATED` antes do deadline. Preservar
recibos privados sanitizados, duração, estados e hashes. Depois, reabrir tudo
offline. Falta de confirmação é `SHUTDOWN_UNCONFIRMED`, nunca sucesso.

## 6. Gates GO/NO-GO

| Gate | Evidência exigida | Estado atual | Falha |
| --- | --- | --- | --- |
| HTTP 503 | envelope integral + testes | VERIFIED OFFLINE | abortar readiness desconhecida |
| Scheduling GCE | aplicação autorizada + readback exato | DEPLOYED / VERIFIED FOR CONSUMED MAINTENANCE PLAN | novo plano exige transição explícita do scheduling expirado |
| Timer guest | unidade instalada, ativa, habilitada, prazo e hashes | DEPLOYED / VERIFIED IN MAINTENANCE; REVALIDATION REQUIRED | não iniciar ensaio |
| SSH automatizado | configuração S42 exata observada na manutenção | MAINTENANCE VERIFIED / INDEPENDENT REHEARSAL REQUIRED | encerrar e confirmar stop |
| Guest/readiness | atestação completa, health e modelo | OPERATIONAL VERIFICATION REQUIRED | encerrar e confirmar stop |
| Ensaio sem geração | recibo reaberto + TERMINATED | NOT EXECUTED | piloto continua bloqueado |
| Piloto LIVE | plano e autorização posteriores próprios | LIVE NOT AUTHORIZED | zero geração |

## 7. Dossiê e privacidade

O [template prospectivo](s43-p-no-generation-rehearsal-dossier-template-v1.md)
possui campos obrigatórios sem valores inventados. Planos executáveis,
autorizações, caminhos de chaves, fingerprints administrativos observados e
recibos permanecem em armazenamento privado ignorado pelo Git. O Git contém apenas
contratos, artefatos esperados e testes sintéticos.

Ensaio sem geração e piloto LIVE são sessões diferentes. O primeiro não concede a
autorização do segundo. Sucesso técnico não mede accuracy, precision, recall, F1,
qualidade clínica, prontidão de alerta ou validade científica.

## 8. Estado final e continuidade

O software do ensaio concreto está **IMPLEMENTED / VERIFIED OFFLINE**. O scheduling
permanece associado a um plano já consumido. O timer foi implantado e atestado em
manutenção posterior, encerrada com **TERMINATED CONFIRMED**; deve ser revalidado,
sem reinstalação, no ensaio. O ensaio permanece **NOT EXECUTED** e o piloto
permanece **LIVE NOT AUTHORIZED / LIVE PENDING**.

Próxima etapa: preencher um novo dossiê privado, verificar seus valores e obter
aprovação por hash; recuperar o scheduling consumido, aplicar/readback do novo prazo
e revalidar o timer existente na sessão própria. Não combinar automaticamente essa
etapa com o piloto de três inferências.
