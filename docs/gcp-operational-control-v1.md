# Controle operacional mínimo GCP — S42-P

## Encerramento independente e ensaio sem geração — S43-P

**OPERATIONAL MAINTENANCE AND NO-GENERATION REHEARSAL VERIFIED; LIVE PILOT READY
FOR AUTHORIZATION / A09 PENDING REAL INFERENCE.** A extensão
[S43-P](s43-p-independent-shutdown-and-rehearsal-v1.md) mantém S42 como boundary
administrativo e acrescenta gates prospectivos sem efeitos ao importar ou testar.

Em 22/10/2026, o ensaio independente percorreu realmente o boundary: uma única
inicialização, timestamp derivado GCE, SSH/IAP pronto na terceira tentativa
transitória, loading 503, dois GETs autenticados, identidade do modelo/runtime,
timer guest e STOP confirmado em `TERMINATED`. Nenhuma geração ocorreu. Essa
evidência substitui o estado histórico de ensaio pendente, sem provar qualidade do
modelo. O piloto S41 posterior passou pelo preflight final offline com os artefatos
efetivos, sem mudar seus fingerprints; requer
recuperação do scheduling consumido e autorizações hash-bound antes de qualquer
mutação ou POST de geração.

`s43_p.operational.GcpMaintenancePort` implementa o protocolo de manutenção por
composição das fronteiras S42/S43 existentes. O entrypoint
`python -m s43_p <diretório-privado>` somente reabre e valida artefatos; a opção
explícita `--execute-live` exige autorização hash-bound, janela/reserva, fingerprint
de software e firewall, ausência de operações concorrentes e scheduling exato.
Após `START_INTENT`, qualquer falha percorre STOP e exige `TERMINATED`. SSH/SCP usa
argumentos estruturados, IAP, BatchMode e host key estrita; somente o instalador e
as duas unidades fixas são transferidos. A sonda completa confirma runtime, modelo,
binário, segurança e timer. Essa integração está verificada apenas com GCP/guest
simulados neste checkpoint; não constitui implantação real.

Em sessão independente posterior, o mesmo entrypoint foi executado realmente sob
novo dossiê privado e limites de 1200 s/US$ 1/uma inicialização/zero geração. O
readback em `RUNNING` confirmou o timestamp derivado; SSH/IAP ficou pronto na
terceira tentativa limitada e a sonda integral aprovou modelo, runtime, binário,
segurança e timer instalado. STOP e readback externo confirmaram `TERMINATED`, sem
operação pendente. O scheduling absoluto permanece associado à sessão encerrada.
Esses fatos verificam a manutenção protegida, não o ensaio nem inferência LIVE.

Em 2026-10-21, o comando de scheduling foi executado e reaberto realmente sob plano
específico. A inicialização única abortou em STAGING antes de SSH por colisão de
recibo privado; stop confirmou TERMINATED. Nenhum timer guest ou ensaio foi
executado, e essa autorização não pode ser reutilizada.

Uma segunda manutenção autorizada alcançou RUNNING, mas abortou antes de SSH com
`TERMINATION_TIMESTAMP_MISMATCH`; stop confirmou novamente TERMINATED, com zero
geração e sem instalação guest. A auditoria offline posterior comprovou que o
guard lia o campo derivado na raiz. O schema REST oficial o publica em
`resourceStatus.scheduling.terminationTimestamp`. O payload bruto histórico não
foi preservado, portanto não é possível concluir se também houve ausência ou
propagação tardia naquela resposta.

O orquestrador daquela operação era um heredoc privado: seu polling reutilizava
`latest-boot-state.json`, embora o storage seja exclusivo. O caminho versionado
`s43_p.maintenance` agora usa um evento sequencial por observação, deriva `latest`
do diário e bloqueia segundo start após `START_INTENT`. Testes cobrem concorrência,
retomada, falhas, deadlines, watchdog, SSH e shutdown, sem processo externo.

O claim de `START_INTENT` é agora a criação exclusiva do primeiro evento, antes do
pedido ao provedor. O teto do dossiê começa no início mínimo autorizado para esse
pedido e inclui a janela até `terminationTime`, 30 s de tolerância do provedor e
60 s de confirmação local. A proposta anterior sem margem foi supersedida. Readback
somente leitura confirmou TERMINATED e o scheduling expirado esperado; nenhuma
mutação ou autorização ocorreu nessa validação.

`GCloud.scheduling_command()` e `clear_scheduling_command()` produzem comandos
estruturados para o recurso fixo. `AdministrativeShutdownGuard` só libera a
representação de aplicação após identidade/TERMINATED, scheduling anterior limpo,
fingerprints intactos, prazo GCE válido, ação STOP e autorização exata por hash.
O comando continua sem execução. Aplicação futura deve ser seguida por `describe`
independente; `terminationTime`, ação, ausência de duração e propriedades restantes
devem coincidir. Em RUNNING, o output-only
`resourceStatus.scheduling.terminationTimestamp` também deve coincidir após
normalização RFC 3339.

Ausência desse campo derivado é o único estado que admite polling administrativo
adicional. O polling compartilha o orçamento de boot e `stop_at`, reabre
autorização/watchdog/deadline e permanece antes de SSH. Campo presente inválido ou
divergente, identidade/scheduling incorretos e payload estruturalmente inválido
abortam imediatamente. Recibos registram apenas presença, resultado, contador e
tempo restante; não persistem a resposta administrativa.

Prazo consumido e vencido não é sobrescrito. `SchedulingRecoveryPlan` exige a VM
TERMINATED, identidade e fingerprints exatos e autorização nova de limpeza. O
readback posterior deve ser o baseline sem campos de término; somente esse estado
permite preparar/aplicar um novo `ShutdownPlan`. A transição não concede LIVE.

As unidades versionadas `aries-session-stop.timer/service` fixam desligamento
gracioso em boot + 55 minutos. A sonda prospectiva exige active/enabled,
`NextElapseUSecMonotonic` dentro do limite e hashes dos arquivos instalados. O timer
histórico de quatro horas permanece distinto. O instalador novo não foi executado.
Sua ausência inicial é permitida somente na manutenção destinada a instalá-lo; após
a instalação, a atestação integral é obrigatória. O ensaio nunca aceita ausência.

`GovernedRehearsalControl` adiciona esses gates aos pontos de preflight, imediatamente
antes do start e durante observação. `run_no_generation_rehearsal()` usa apenas
preflight/open/observe/close; não usa `run_session()`, Classifier ou POST de geração.
O plano e os snapshots S41 permanecem gates estruturais, mas o subclassificador
substitui apenas o gate de aprovação: reabre a autorização S43 por caminho privado
em cada verificação. Esse schema não habilita `run_session()` e uma revogação não
fica escondida em memória. `s43_p.rehearsal_operational` fornece o entrypoint
concreto, dry-run por padrão, com recuperação administrativa e ensaio como ações
separadas. Para o ensaio, `Config.local_port=18080` produz o forward
`127.0.0.1:18080:127.0.0.1:8080`; a prontidão usa somente os dois GETs permitidos
e registra loading observado ou não observado. Importação e testes continuam sem
efeitos; execução real ainda depende de dossiê e autorizações novos.

## Correção de prontidão SSH/IAP — S43-P

Após o ensaio abortado, o controlador deixa de tratar `RUNNING` como prontidão
SSH. O mesmo deadline monotônico de `boot_seconds`, já limitado por `stop_at`,
abrange polling administrativo, estabelecimento SSH/IAP e readiness autenticado.
Não há nova janela depois que a VM alcança RUNNING.

Tentativas SSH transitórias usam espera progressiva de 1, 2, 4 e no máximo 5
segundos enquanto houver orçamento. Connection refused, timeout de conexão/banner
e backend IAP indisponível são transitórios. Autenticação, host key, porta local,
forwarding, diagnóstico inválido ou falha desconhecida interrompem imediatamente.
No health, somente `GET /health` com HTTP 503, conteúdo JSON e o payload exato
`{"error":{"code":503,"message":"Loading model","type":"unavailable_error"}}`
documentado pelo llama.cpp no commit de runtime fixado produz `MODEL_LOADING`
transitório. A igualdade é integral; nenhuma busca por substring é usada. O registro
sanitizado versionado contém health 200, sem corpo 503, e não sustenta estruturas
alternativas. Qualquer outro
503, HTTP 500, 401/403, payload 200 inesperado ou identidade de modelo divergente
interrompe imediatamente. Isso não cria retry de geração LLM.

Stderr é drenado continuamente por thread local enquanto o processo existe. A
captura mantém apenas códigos conhecidos, contagem, indicador de excesso e uma
cauda temporária mínima para reconhecer marcadores divididos; a cauda é apagada
ao EOF. Mais de 64 KiB torna o diagnóstico inválido e permanente, mas a drenagem
continua para evitar bloqueio do pipe. Nenhum texto bruto é retornado ou persistido.
Cada grupo de processo criado pelo controle é finalizado antes de nova tentativa.
Processo ativo é encerrado em deadline, perda do watchdog ou exceção; `close()`
mantém stop e confirmação TERMINATED.

A correção possui somente validação offline. Evidência manual fornecida pelo
operador sustenta a hipótese de prontidão tardia, mas não substitui novo ensaio
autorizado. Nenhum start, túnel real, health real ou inferência ocorreu nesta
alteração.
[Registro sanitizado do diagnóstico manual](s43-p-manual-ssh-iap-recovery-v1.md)
distingue as observações posteriores dos recibos e da sessão S43-P abortada.

## Auditoria final offline de prontidão — S43-P

Auditoria de 2026-10-20 separa capacidade de software de evidência operacional:

| Ponto | Resultado | Limite restante |
| --- | --- | --- |
| A — HTTP 503 | VERIFIED OFFLINE | Revalidar a sequência real loading → ready no próximo ensaio sem geração |
| B — watchdog/host | OPERATIONAL VERIFICATION REQUIRED | Watchdog depende do host; timer guest de quatro horas não garante a janela de até 60 minutos |
| C — SSH automatizado | OPERATIONAL VERIFICATION REQUIRED | Diagnóstico manual não prova a combinação exata de chave, known_hosts, usuário OS Login, `sudo -n`, porta e Bearer usada pelo controle |
| D — stderr/processos | PARTIALLY VERIFIED | Drenagem, limite, grupos e cleanup são verificados offline; cancelamento solicitado durante `open()` é observado somente depois da chamada limitada, enquanto watchdog/deadline continuam ativos |

O software está apto a embasar a preparação de um novo plano, mas a execução
LIVE continua bloqueada. Antes de qualquer geração, um ensaio autorizado e sem
inferência deve usar exatamente o comando automatizado e comprovar: host key
conhecida sob verificação estrita; chave privada aprovada; identidade OS Login;
`sudo -n` para a sonda fixa; bind loopback; Bearer autenticado em `/health` e
`/v1/models`; identidade do modelo; watchdog; stop e `TERMINATED`.

Também é obrigatório escolher e demonstrar uma proteção de desligamento de janela
curta independente do host local. A alternativa deve ser aprovada em tarefa própria;
uma possível reutilização proporcional é reconfigurar e verificar prospectivamente
o timer guest existente para a janela aprovada. Não houve mudança de systemd,
infraestrutura, IAM ou GCP nesta auditoria.

## Fechamento offline dos gates técnicos — S43-P

A reauditoria de 2026-10-20 partiu do commit
`824dd00c252ffe73549bef6d7c917a62d36b6f9b`. O runtime fixado
`d81235049384534c167caea52b85a694f6103d14` documenta para `GET /health`, durante
o carregamento, HTTP 503 com o envelope `error` completo acima. A biblioteca
binária preservada contém os marcadores `Loading model` e `unavailable_error`.
A evidência sanitizada versionada não contém corpo 503. O contrato fixado sustenta
somente o envelope integral, sem afirmar qual resposta ocorreu na sessão anterior.
[Contrato `/health` do runtime fixado](https://github.com/ggml-org/llama.cpp/blob/d81235049384534c167caea52b85a694f6103d14/tools/server/README.md#api-endpoints).

O transporte reconhece apenas o envelope integral acima, com tipos, chaves e valores
exatos. Envelope parcial, chave adicional, tipo de conteúdo divergente, 503
desconhecido, 401/403 e identidade divergente falham fechado. Apenas readiness pode
repetir `MODEL_LOADING` dentro do orçamento de boot; POST de geração conserva zero
retry.

### Encerramento independente recomendado

O desenho proporcional recomendado possui três camadas:

1. manter supervisor, watchdog destacado e inibidor de suspensão locais;
2. em tarefa autorizada, substituir o timer guest de quatro horas por proteção curta,
   vinculada ao plano e anterior à reserva de encerramento administrativo; a sonda
   deverá verificar atividade e próximo disparo, não apenas uma string estática;
3. configurar, enquanto a VM estiver `TERMINATED`, `instanceTerminationAction=STOP`
   com `terminationTime` absoluto igual ao deadline aprovado. Essa é a menor defesa
   administrativa independente do host e do guest para contar a janela desde o
   pedido inicial de start.

`maxRunDuration` conta a partir de `RUNNING`, portanto deixa de fora a fase anterior.
Se for usado em vez de `terminationTime`, essa lacuna e até 30 segundos documentados
para início do stop automático precisam entrar no orçamento. A configuração de
limite requer VM desligada e é alteração de scheduling: demanda tarefa, plano e
autorização próprios. Nada foi aplicado nesta auditoria.
[Limite de runtime do Compute Engine](https://docs.cloud.google.com/compute/docs/instances/limit-vm-runtime)
e [referência `set-scheduling`](https://docs.cloud.google.com/sdk/gcloud/reference/compute/instances/set-scheduling).

Riscos residuais: o timer guest não atua se guest/systemd falhar; o stop agendado
depende do control plane e pode iniciar com atraso; perda local de rede impede a
confirmação imediata de `TERMINATED`; nenhuma camada garante corte financeiro
instantâneo. O timer guest deve disparar antes do limite administrativo, deixando
reserva para desligamento gracioso. A verificação futura deverá ler de volta o
scheduling, confirmar o timer no guest, provocar o encerramento em ensaio sem
geração e confirmar administrativamente `TERMINATED`.

### Ensaio de equivalência SSH/IAP sem geração

Não usar `run_session()`. Um driver específico de ensaio deverá chamar os limites
de `SessionControl` em `try/finally`, sem invocar o classificador, e reproduzir
exatamente:

1. reabrir plano/hash e autorização próprios; conferir VM/ID/estado e a proteção
   administrativa absoluta antes do start;
2. conferir `ssh_key_path` como arquivo regular, sem symlink, owner local e modo
   restrito; conferir host key conhecida e identidade POSIX do OS Login sem exibir
   chaves;
3. executar a sonda fixa com o mesmo `gcloud compute ssh`, IAP, chave explícita,
   `BatchMode=yes`, `StrictHostKeyChecking=yes` e `sudo -n`;
4. abrir o mesmo forward `127.0.0.1:8080:127.0.0.1:8080`, com
   `ExitOnForwardFailure=yes`, keepalive e porta local previamente livre;
5. fazer GET autenticado com Bearer em `/health` e `/v1/models`; admitir somente o
   envelope integral transitório no orçamento de boot, depois exigir HTTP 200
   `{"status":"ok"}` e identidade única `gpt-oss-20b`;
6. comprovar timer guest, watchdog e scheduling administrativo; fechar somente o
   grupo de processo próprio, solicitar stop e confirmar `TERMINATED`;
7. guardar apenas recibos privados, hashes e códigos sanitizados.

O ensaio manual anterior não satisfaz essa equivalência. Esse procedimento exige
novo dossiê e autorização e não foi executado nesta tarefa.

### Processos e cancelamento

A drenagem contínua limita estado a marcadores conhecidos, 64 KiB, contagem e flags;
a cauda efêmera é apagada. Excesso ou falha de leitura falha fechado. O túnel nasce
em sessão própria, é encerrado por `killpg`, e a captura é finalizada em substituição,
deadline, exceção e fechamento. O stop administrativo é tentado mesmo se a limpeza
local falhar. Nenhuma deficiência adicional justificou refatoração.

O cancelamento S41 durante `open()` continua observado depois que a chamada limitada
retorna; boot, comandos, watchdog e reserva de shutdown mantêm o limite. Isso é risco
residual conhecido e deve ser exercitado no ensaio, sem alteração oportunista dos
contratos S41/S42.

| Gate | Evidência offline | Estado | Risco residual | Decisão |
| --- | --- | --- | --- | --- |
| HTTP 503 | Runtime fixado e testes do envelope integral exato | CLOSED OFFLINE | Sequência real ainda não reobservada | GO para ensaio sem geração |
| Encerramento independente | Limitações das camadas identificadas; desenho recomendado | OPEN | Scheduling e timer curto não implantados/verificados | NO-GO LIVE |
| SSH automatizado | Comando/contratos auditados; procedimento exato definido | OPEN | Equivalência operacional não demonstrada | NO-GO LIVE |
| Stderr/processos/cancelamento | Testes de drenagem, grupos, deadline e cleanup | CLOSED OFFLINE / OPERATIONAL EXERCISE PENDING | Cancelamento durante `open()` é diferido e limitado | GO para ensaio sem geração |

Sequência futura: implementar e testar offline a nova atestação do timer/scheduling;
configurar as duas proteções em manutenção autorizada; emitir novo plano/hash para
ensaio sem geração; demonstrar equivalência SSH e encerramento; somente então criar
um dossiê LIVE separado. Até lá, o veredito é **NO-GO LIVE**.

## Revisão prospectiva S43-P — 2026-10-20

O controle admite agora planos de até 3600 segundos, sempre vinculados a nova
aprovação S41 e aprovação operacional do hash Config. A reserva de desligamento
continua entre 60 e 300 segundos. Isso não amplia autorizações ou recibos antigos.
O teto é por plano; para o piloto S43-P o dossiê divide o limite acumulado de
60 minutos em ensaio de 1200 s e piloto de 2400 s, ambos incluindo shutdown.
O responsável aceitou o limite acumulado e US$ 5, aprovou os dossiês/hashes e a
concessão específica. Após start externo e tentativa bloqueada, a retomada reservou
13 minutos para aquela sessão e fixou 20 minutos de ensaio + 27 de piloto.
Ensaio real abortou por SSH/IAP (255), antes de guest/geração; stop/TERMINATED
foram confirmados. Nova tentativa exige novo plano/autorização, sem reutilizar
marcas de uso. O inibidor local temporário evita suspensão ordinária, não falha
de energia/rede. LIVE PENDING; não houve atestação guest atual bem-sucedida.
[Registro e limites](development.md#preparação-operacional--s43-p).

O texto abaixo preserva o fechamento histórico S42-P.

**IMPLEMENTED / VERIFIED OFFLINE; LIVE NOT AUTHORIZED.** Extensão independente
em [extensions/s42_p](../extensions/s42_p/control.py), aplicando
[ADR-044](15-decisions.md#adr-044--supervisão-prospectiva-separada-do-registro-s39)
e o [contrato S41](prospective-live-supervision-v1.md). Não modifica infraestrutura,
transporte, parser, registry S39 ou método científico. Não acrescenta dependências.
O [registro de desenvolvimento](development.md#controle-operacional-mínimo--s42-p)
separa evidências offline, administrativas e operacionais.

## Auditoria e reutilização

| Capacidade | Existente / evidência | Lacuna real | Ação mínima S42 |
| --- | --- | --- | --- |
| Identificação da VM | Receita GCP e sessões S37 | Nome não detecta recriação | Projeto/zona/selfLink e ID numérico fixos |
| Consulta de estado | gcloud describe | Saída estruturada e timeout | Fronteira JSON e consulta somente leitura |
| Inicialização | gcp.sh start | Vinculação a plano/limites e ownership | start assíncrono limitado, intenção antes do comando |
| Healthcheck | S37 readiness | Coordenação com túnel/guest | Reutiliza GET autenticado, sem geração |
| SessionControl | Interface S41 | Adaptador concreto ausente | GcpSessionControl, sem mudar S41 |
| Timeout | Supervisor S41 | Chamadas administrativas sem limite | subprocess timeout e deadline monotônico/UTC |
| Cancelamento | S41 worker/finally/Event | Encerramento da VM | close; run_session encaminha Event |
| Watchdog | Guest auto-stop de quatro horas | Janela curta e falha do supervisor | Processo local destacado antes do start |
| Desligamento | gcp.sh stop | Resultado incerto e idempotência | Uma solicitação por chamada e polling independente |
| TERMINATED | Consultas históricas S37 | Evidência administrativa por sessão | Timestamp, recurso, ID e proveniência privados |
| Custo | Limites S40/S41 | Estimativa operacional aprovada | Cost bound vinculado à configuração; não é Billing |
| Auditoria | Envelopes/hash S39 e recibos S41 | Controle computacional | Lease e recibos separados privados |

Reutilizam-se os comandos gcloud existentes, não o wrapper que carrega `.env` e
também oferece provisionamento/delete. Argumentos são listas, sem shell local.
A sonda remota é código fixo escapado com shlex; não incorpora documentos nem
argumentos de conteúdo. Não há Terraform, SDK, novo serviço ou deploy.

## Recurso e evidências

Allowlist: projeto `aries-llm`, zona `us-central1-a`, VM `aries-llm-dev`, ID
`6304499999093095626`. A consulta administrativa de 2026-10-19 confirmou esse ID,
nome, zona, e2-standard-8 e TERMINATED. A consulta pela CLI S42 às
20:35:27.128165 UTC confirmou identidade completa e TERMINATED. Isso não prova
saúde do endpoint, permissões de mutação ou configuração atual do guest.

Histórico: e2-standard-8, oito vCPUs/32 GiB, CPU sem GPU, disco persistente de
80 GB, serviço `aries-llm`, modelo gpt-oss-20b MXFP4, llama.cpp b11429.
Disco/memória/guest não foram reinspecionados nesta tarefa. Valores históricos
estão nos [registros v2](experimental-gcp-classifier-v2.md). Model SHA-256
`27cd6c432c7672cb812a92f611cf3ba7bbc35928262bb1e1253ff4ee6ae35901`, tamanho
12.109.566.624 bytes; commit runtime
`d81235049384534c167caea52b85a694f6103d14`; binário
`8b78022d1ac134110e707d87dc9b5087425e32585607ee60474b717759c43cb4`.
São identidades esperadas até confirmação em novo guest autorizado.

Permissões: leitura da instância e regras de firewall, start/stop da instância
exata, acesso SSH por OS Login administrativo e túnel IAP. A conta local deve
estar previamente autenticada; S42 não concede IAM, habilita APIs ou cria chaves.
Sucesso de describe não comprova start/stop. Evidência dessas permissões precisa
ser aprovada antes do ensaio. Requer gcloud instalado, Python 3.12 local e Python
compatível com hashlib.file_digest no guest, SSH com host key já confiada.

Referências oficiais dos comandos: [start](https://docs.cloud.google.com/sdk/gcloud/reference/compute/instances/start),
[stop](https://docs.cloud.google.com/sdk/gcloud/reference/compute/instances/stop)
e [SSH/IAP](https://docs.cloud.google.com/sdk/gcloud/reference/compute/ssh).
A operação assíncrona não é confirmação de estado final.

## Configuração privada e aprovações

`Config` é um contrato operacional próprio. Todos os campos são obrigatórios;
não há arquivo de autorização real ou orçamento criado por este incremento.

| Campos | Conteúdo exigido |
| --- | --- |
| plan_directory, plan_sha256, authorization_path, mode | No controle S42 padrão: plano S41 reaberto e aprovação S41 do hash/modo. No ensaio S43: mesmo plano estrutural, com `authorization_path` apontando exclusivamente para aprovação S43 do shutdown |
| resource, instance_id | Identidade exata fixa; não aceita outra VM |
| firewall_sha256 | Hash canônico da política completa e não vazia do projeto, normalizada por `firewall_fingerprint`; filtros por VPC não são aceitos como substituto |
| prompt_tokens | Três limites estimados aprovados, alinhados às entradas S41 |
| cost_bound_usd, cost_evidence | Estimativa conservadora completa e referência da metodologia/tarifa aprovada |
| permissions_evidence, guest_history_evidence | Evidências revisadas; referências não são prova automática |
| command_seconds, boot_seconds, probe_seconds | Timeouts positivos; máximos técnicos 15/300/180 segundos |
| minimum_available_bytes | Memória mínima aprovada, inteira e positiva |
| ssh_key_path, api_key_path | Caminhos privados locais; nenhum segredo em recibos |
| software | Hashes dos seis módulos S42, obtidos por software() |

O grant/RightsRecord e snapshots continuam revalidados por S41. A aprovação
operacional separada usa envelope `storage.save` S39, contendo exclusivamente:
`config_sha256=fingerprint(asdict(config))`, `approved_by`, `reference`,
`expires_at`, `revoked=false`, `allow_start_stop=true`. Deve ser preenchida pelo
responsável com evidências reais, não copiada das fixtures TEST_ONLY. Alterar
configuração ou software exige nova aprovação/hash. Arquivos locais não são
assinatura, autenticação institucional nem parecer jurídico.

S41 mantém limites de gerações/tokens, orçamento, política de falhas, zero retries,
zero fallback e entradas exatas. S42 acrescenta teto operacional de 1.200 segundos
e reserva de shutdown entre 60 e 300 segundos. São limites conservadores do
adaptador, não autorização e não alterações dos contratos S40/S41. O deadline
efetivo é o menor entre absoluto aprovado e janela local iniciada antes do start.
Tempo para armar o guard consome essa janela. Cada comando também é limitado.
O teto de 1.200 segundos não é uma exigência acadêmica definitiva: ampliar a janela
em sessão futura exige configuração nova, verificação de custos e autorização
vinculada ao plano/sessão. Disponibilidade orçamentária declarada não comprova saldo
GCP nem impõe teto automático de faturamento.

`preflight()` retorna observação de configuração histórica/estimativa quando a
VM está desligada: seu recibo declara HISTORICAL_ONLY e APPROVED_ESTIMATE_NOT_BILLING.
Não é medição de guest. `open()` só termina após verificação atual; `observe()`
então referencia o recibo medido. Ausência de evidência bloqueia a progressão.

Revisar regras aplicáveis, inclusive políticas hierárquicas, antes de aprovar o
hash do firewall. S42 compara a listagem completa do projeto, não implementa um
avaliador completo de políticas IAM/rede. Array e wrapper `items`, bem como a ordem
das regras, convergem para a mesma projeção. Conjunto vazio é baseline inválida;
adição, remoção ou mudança bloqueia conservadoramente até revisão. Nenhuma política
é modificada.

## Fluxo operacional implementado

1. Validar configuração/software, plano/hash, direitos/grant, aprovação S41 e
   aprovação operacional. Exigir VM exata TERMINATED, tipo esperado, discos
   persistentes, ausência de GPU/service account e OS Login habilitado.
2. Conferir firewall aprovado e arquivos de chave sem ler conteúdo para logs.
   Criar diretório privado novo, lease/hash e watchdog em processo independente;
   aguardar ack antes de permitir start. Flags de mutação são falsas por padrão.
3. Revalidar identidade/estado, registrar intenção exclusiva de start antes da
   chamada. Timeout pode significar start aceito: não concluir que a VM ficou off.
4. Polling limitado do boot. Abrir somente túnel próprio IAP/SSH com bind local
   127.0.0.1:8080, host key estrita, BatchMode e ExitOnForwardFailure.
5. Sonda de leitura verifica serviço, PID/binário carregado, hashes GGUF/runtime,
   flags, autenticação por arquivo, permissões da chave, listener loopback,
   restrições systemd, memória e timer. Reutilizar readiness autenticado S37.
6. Observar periodicamente, sem repetir hash de 12 GB: PID/inode/tamanho/mtime
   devem permanecer iguais. Cache máximo de cinco segundos; gates continuam
   revalidados. Isso detecta drift ordinário, não adulteração por administrador
   hostil com acesso root. S41 continua responsável pelo worker e resultados.
7. Encerrar túnel próprio e solicitar stop do recurso exato. Polling administrativo
   independente confirma TERMINATED ou reporta SHUTDOWN_UNCONFIRMED. Falha local
   de limpeza é registrada sem impedir tentativa de desligamento.

`run_session(..., enable_live=False, cancel=None)` conecta diretamente o supervisor
S41 ao controle e à mesma chave/plano aprovados. Nenhum exemplo executável de
start/inferência é fornecido aqui; esta função não foi executada em LIVE.
Para ensaio sem inferência, futuro operador usa apenas preflight/open/close em
try/finally, sob aprovação própria. Nunca chamar run_session nesse ensaio.

## Watchdog, incerteza e limites

Processo local em sessão própria, separado do supervisor e do worker. Lease
imóvel vincula identidade, configuração, plano e deadlines. Sem start-intent,
não toca GCP. Com intenção e deadline vencido, consulta/solicita stop/confirma,
salvando recibo privado. done.json válido impede nova ação após stop confirmado.
Se o supervisor morrer, o guard aguarda o deadline original; não o estende.
Ack comprova processo iniciado, não permissão cloud de stop.

Estado inicialmente TERMINATED depois de resposta incerta de start não é tomado
automaticamente como prova de encerramento: exige observação ativa anterior ou
transição observada no polling. STOPPING, aceitação do stop, túnel fechado ou
fixture TERMINATED nunca são confirmação administrativa real. Nova chamada de
close pode tentar novamente após resultado incerto, dentro do prazo. Após
confirmação, close é idempotente e não toca uma nova sessão.

**Limitações:** perda do host local, de credenciais ou da rede pode impedir tanto
supervisor como watchdog. Timer histórico de quatro horas é defesa adicional,
não satisfaz sozinho a janela de vinte minutos. Timeout de subprocesso SSH não
garante cancelamento imediato de uma sonda remota; ela é somente leitura. A
interrupção do worker/HTTP também não prova cancelamento da geração no servidor;
o stop da VM é o mecanismo final. Não existe garantia absoluta de custo.

Exigir uso exclusivo da VM durante a lease e até resolver shutdown incerto.
Consulta de ID antes de comando por nome reduz risco de recurso substituído,
mas não é transação atômica compare-and-stop da GCP. Não iniciar sessões externas
concorrentes ou assumir que uma VM já ligada pode ser apropriada. Se confirmação
falhar, registrar incidente, consultar administrativamente e obter encerramento
do recurso autorizado; nunca anunciar sucesso. Não há delete/resize/reset.

## Evidências, privacidade e testes

Recibos privados novos: lease, watchdog-ready, start-intent, active-seen,
observed, shutdown, done e watchdog-result, com envelope/hash S39. Sem texto de
documentos, prompt, chave ou exceção arbitrária. Custos são estimativas aprovadas;
tokens/tempos observados continuam nos recibos S41. Nenhuma consulta Billing.

```sh
PYTHONPATH=src PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 .venv/bin/python -m pytest -q tests/test_s42_p.py
MYPYPATH=src:extensions:experimental .venv/bin/mypy extensions/s42_p
```

Somente consulta administrativa, se autorizada e com credenciais existentes:

```sh
PYTHONPATH=src:extensions:experimental .venv/bin/python -m s42_p
```

Essa CLI não oferece start/stop/túnel. Imprime apenas identidade, estado,
timestamp e proveniência. Salvar saída em diretório privado quando usada em
auditoria operacional. Detalhes dos [testes](../tests/test_s42_p.py) e resultados
estão em development; testes do controle não chamam inferência ou cloud.

| Nível | Evidência S42 | Limite |
| --- | --- | --- |
| A — offline | Gates, falhas, deadlines, shutdown simulado, watchdog destacado | Não comprova operação GCP |
| B — leitura real | Identidade e TERMINATED pela API administrativa | Não comprova guest, start/stop, permissões ou orçamento |
| C — operacional | NOT PERFORMED / NOT AUTHORIZED | Requer autorização específica; não implica inferência |

## Continuidade e GO/NO-GO

S43-P pode preparar uma sessão, mas não está READY FOR LIVE. Responsável deve
aprovar plano/hash, direitos, orçamento/limites e evidências operacionais reais;
operador deve conferir IAM, firewall, chaves/host key, porta local livre, mecanismo
de stop e risco residual do host. Depois, ensaio autorizado sem inferência deve
demonstrar boot, guest/health, watchdog, stop e TERMINATED com recibos reais.
Investigar incompatibilidades sem retentar gerações ou mudar protocolo v2.
Inferência requer autorização separada e resultados desse ensaio.

S42-M pode avançar independentemente; não implementado nem bloqueado por S42-P.
S19 UNRESOLVED; S24 PENDING/Ready=NO; Label Guide NOT FROZEN; S28
NO_ELIGIBLE_WINNER; S29 modelo decidido; S30 READY_FOR_MACHINE_PASSES=NO;
A07 pendente; OQ-009 aberta; P4 parcial; P5 científico NOT STARTED.
Nenhum processamento dos oito/60, ampliação de allowlist, ciência, frontend ou RAG.


## Limites observados no encerramento S49 v11

A [auditoria pós-v11](s49-pregraph-forensic-v11.md) demonstrou falhas DNS locais
nas consultas administrativas e deferredStop GCE de 132,912 s. O mínimo legado
de 90 s não garante confirmação dentro do teto. Antes de outra sessão, revisar
uma reserva de pelo menos 180 s, preservando o teto aprovado; a proposta não
altera scheduling nem planos históricos e não é garantia de latência da GCP.
`stop_confirm` rejeita leitura TERMINATED recebida no/depois do deadline.
Diagnósticos prospectivos preservam primeira falha antes do cleanup no audit
existente e em suplemento S41, sem alterar o schema dos recibos históricos.
