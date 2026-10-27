# S49 — revisão de confiabilidade operacional pós-v11

## Escopo e decisão

Revisão em 27/10/2026 sobre `470a70b57b26592c596eb67d14482699e47000c8`,
`main == origin/main`, árvore inicialmente limpa. O Quality 40530065092 é evidência
da baseline publicada, não desta revisão. Nenhum código de produção, configuração,
modelo, parser, contrato científico ou plano histórico foi alterado.

**GO apenas para revisão do gate de recuperação A; NO-GO para sessão B.**
Recovery Plan novo preparado e reaberto, aprovação A pendente. Não foram criados
dossiê v12, janela, autorização B, START_INTENT ou outputs de agentes. Não houve
mutação GCP, SSH/IAP ou geração. O commit deste incremento é local; publicação
depende de autorização Git independente.

## Evidência histórica preservada

A [forense v11](s49-pregraph-forensic-v11.md) permanece válida: nove logs com
falha DNS em 558 arquivos SDK, dos quais 553 eram consultas describe. A primeira
exceção após `active-seen` não foi preservada; não se atribui a ela uma causa
específica nem se atribuem todas as consultas a um único processo.

O deferredStop levou 132,912 s; o readback confirmou TERMINATED às
14:40:54,647875 UTC, depois do teto de 14:40. O verificador original de `073eaf6f`,
em snapshot de código separado, reabriu novamente a v11 como
`SHUTDOWN_UNCONFIRMED`, zero calls, `operational_shutdown_verified=false`.
Os 248 arquivos do inventário histórico continuam byte a byte inalterados.
Uma nova observação administrativa não transforma esse resultado em sucesso.

## Observação limitada da conectividade

Seis rodadas, separadas por 30 s, entre 18:21:06,187689 e 18:23:38,467405 UTC.
Processo diagnóstico local único; timeouts explícitos; nenhuma repetição de
mutação. Evidências seladas privadas incluem timestamps, categorias, latências,
PID e timeout de cada amostra. Não contêm tokens ou credenciais.

| Verificação | Amostras | Resultado | Latência mínima–máxima |
|---|---:|---|---|
| DNS via resolver do sistema, três hosts por rodada | 18 | 18 resolvidas | 0,002243–0,102990 s |
| HTTPS HEAD na raiz pública da API Compute | 6 | TLS e HTTP respondidos; 404 | 0,304573–0,324394 s |
| Describe autenticado pelo boundary GCloud existente | 6 | identidade válida, TERMINATED | 1,955929–2,585249 s |

Hosts DNS: `compute.googleapis.com`, `oauth2.googleapis.com` e
`cloudbilling.googleapis.com`. Timeout DNS 5 s; curl conexão 5 s/total 10 s,
processo limitado a 12 s; describe 15 s. HTTP 404 na raiz é resposta de rota,
não falha TLS e não comprova autorização administrativa. Esta foi demonstrada
pelas leituras autenticadas, separadamente. Não foram observados timeout DNS,
falha TCP/TLS, HTTP 401/403/429 ou erro API nesta amostra. O boundary canônico
sanitiza falhas CLI em códigos genéricos; uma falha futura nele exigiria evidência
diagnóstica suplementar, sem deduzir DNS de todo timeout ou código não zero.

Host usa `systemd-resolved` em modo stub; DNS do link padrão, sem DNS-over-TLS
nem DNSSEC suportado conforme status observado. Rede ativa Wi-Fi, loopback e
bridges locais; oito rotas. Nenhuma conexão VPN aparece no inventário NetworkManager;
isso não exclui toda forma de túnel externo. Sem variáveis de proxy reconhecidas
e sem proxy configurado no gcloud; projeto correto e conta configurada. Leituras
autenticadas demonstram acesso de leitura, não todas as permissões de mutação.
Endereços, conta e rotas detalhados permanecem privados.

**DNS_ADMIN_CONNECTIVITY_ACCEPTABLE**, exclusivamente para avançar à revisão A:
critério desta observação foi seis rodadas distribuídas, todos os resolves e
describes válidos, sem falha TLS ou timeout. A amostra de aproximadamente 152 s
não comprova estabilidade durante 40 minutos, não explica a origem da falha v11
e não concede aprovação operacional. Resolver, Wi-Fi, upstream, VPN/proxy
transitórios e indisponibilidade externa continuam hipóteses não demonstradas.
Nenhuma configuração de rede foi alterada. Antes de A e de qualquer futura B,
repetir preflight atual; falha relevante implica NO-GO, sem retries LIVE novos.

## Dependências e volume administrativo

| Componente existente | Polling/timeout | Dependência e limite |
|---|---|---|
| S42 `open` | describe até 15 s limitado pelo boot; pausa até 1 s | host, DNS, credenciais/API; RUNNING não basta para SSH |
| S42 `observe` | cache de 5 s; depois describe/firewall e probes | probe guest/health pode consumir orçamento próprio; não executado nesta revisão |
| S42 `change` | describe de identidade e comando assíncrono compartilham timeout | aceitação não é conclusão; describe pré-mutação não é redundância dispensável |
| S42 `close`/`stop_confirm` | comando configurado até 15 s, pausa de 1 s | uma solicitação STOP por invocação, leitura independente; janela monotônica e UTC |
| Watchdog local | arquivos locais a cada até 0,2 s antes do prazo; depois describe até 10 s e pausa de 1 s | não consulta API durante toda a espera; compartilha host/DNS/credenciais |
| GCE terminationTime/STOP | executado pelo provedor | independente do host, mas conclusão não garantida no instante configurado |
| Timer guest de 55 min | systemd desde boot | independente do host; depende do guest e excede janela experimental de 40 min |

Supervisor, watchdog após seu prazo e operador podem coincidir. Não há evidência
suficiente para atribuir as 553 leituras ou provar duplicação específica. Não se
reduziram gates nem se adicionaram caches/retries para mascarar falhas. Timeouts
em série gastam a reserva; `stop_confirm` limita cada leitura ao restante e rejeita
resposta recebida no/depois do teto. DNS indisponível pode impedir confirmação
mesmo quando GCE já desligou a VM: resultado permanece UNCONFIRMED até evidência
independente, sem reconstruir sucesso retroativo.

## Parecer sobre a reserva de shutdown

A documentação oficial permite até 30 s adicionais para **iniciar** o stop, não
para completá-lo ([Compute Engine, consulta em 27/10/2026](https://docs.cloud.google.com/compute/docs/instances/limit-vm-runtime)).
Atraso real até início v11: 1,278 s; conclusão: 132,912 s; até readback: 10,457875 s.
Total observado desde terminationTime: 144,647875 s. Com tolerância de início
de 30 s e as duas latências históricas, cenário ilustrativo: 173,369875 s.
Não são percentis, SLA ou limites máximos comprovados.

| Reserva GCE → teto | Folga sobre observado | Folga sobre cenário de 173,370 s | Parecer |
|---|---:|---:|---|
| 90 s histórica | -54,648 s | -83,370 s | insuficiente na v11 |
| 180 s proposta inicial | 35,352 s | 6,630 s | acomoda observação, folga pequena para nova falha de leitura |
| 240 s recomendada | 95,352 s | 66,630 s | preferência conservadora para futura aprovação |

**Recomendação prospectiva: 240 s, ainda não adotada operacionalmente.** Mantém
40 min e antecipa o GCE STOP em 150 s perante a política de 90 s. Perde-se esse
tempo de processamento, sem ampliar chamadas, tokens ou custo autorizado. Os
contratos atuais já aceitam a projeção; não é necessário mudar produção.

Para início `t0` e teto absoluto `H=t0+2400`, exemplos relativos, sem propor data:

| Margem | S41 deadline = GCE/watchdog G | STOP lógico L = G−300 | Teto H |
|---|---:|---:|---:|
| 90 s | t0+2310 | t0+2010 | t0+2400 |
| 180 s | t0+2220 | t0+1920 | t0+2400 |
| 240 s | t0+2160 | t0+1860 | t0+2400 |

`Limits.session_seconds=G−t0`, `shutdown_reserve_seconds=300`, deadline S41=G;
janela S42 STOP=L, finish=H; lease stop=G, finish=H. A reserva G→H não é o campo
S41 L→G. `validate_temporal_projection`, `validate_maintenance_window` e
`validate_lease` aceitam os três casos, sem reproduzir DEADLINE_MISMATCH.
O supervisor passa G ao close final; o controlador limita-o também por H.
O watchdog pode continuar até H: uma confirmação posterior por ele não reescreve
um recibo S41 já UNCONFIRMED. Sucesso consolidado exige os recibos apropriados.

Boot de até 300 s mais três workers de 185 s somam 855 s, abaixo de L=1860 s
quando se inicia em t0. Isso não garante duração de guest/probes/persistência:
todos continuam sujeitos aos gates existentes. Início atrasado não desloca H;
reserva de boot insuficiente bloqueia. HTTP 180 s, worker 185 s, três chamadas
condicionais, 1.024 tokens de saída por chamada, 60.000 totais e zero retries/
fallback permanecem intactos. Até 40 min e US$ 1 continuam limites propostos
para revisão futura, não autorização nem corte automático de cobrança.

Stop superior a 240 s ou DNS indisponível continua podendo violar H. GCE e guest
são camadas independentes do host, não garantias absolutas. Não se propõe novo
serviço cloud: se o responsável não aceitar o risco residual, B permanece NO-GO
até decisão explícita sobre proteção administrativa adicional. Nenhum IAM,
systemd, watchdog, scheduling ou recurso foi alterado nesta revisão.

## Readback administrativo atual

Leituras sequenciais entre 18:23:38,468175 e 18:23:45,690007 UTC de 27/10/2026;
instância observada às 18:23:40,565313, operações às 18:23:41,858867 e firewall
às 18:23:43,848512. Não é snapshot transacional nem prova de exclusividade futura.

- Projeto `aries-llm`, zona `us-central1-a`, VM `aries-llm-dev`, ID
  `6304499999093095626`, `e2-standard-8`, identidade validada pelo boundary.
- TERMINATED, zero operações zonais pendentes observadas; billing ativo, sem
  consulta de saldo de créditos nem cálculo de gasto efetivamente faturado.
- `terminationTime=2026-10-27T14:38:30Z`, ação STOP, maxRunDuration ausente.
- Scheduling SHA-256: `c11bba229c5673a8b50df27748b4df2e24ab65c197d2d0582df072875cd360ac`.
- Baseline **projetada**, ainda não restaurada:
  `b3427bce8b65a2b6413fdd34685cf9d80b2ef1d5565d8489d97efb50559f0373`.
- Política completa de firewall SHA-256:
  `bb298e7033e7823aad0a8935524f7b750cc442d752057b821eea060472471254`.
- Readback lógico SHA-256:
  `3a3ff473b4030d429b079d21f7885e851e22d614b3147223b26998c910b27898`.

TERMINATED não significa baseline limpa: os campos consumidos continuam presentes.
O firewall coincide com a Config e o readback pós-v11 originais. Foi lido e
fingerprintado, sem alteração; nova comparação é obrigatória
antes/depois de eventual recuperação autorizada.

## Recovery Plan independente

Preparado pelo `prepare_scheduling_recovery` S43 a partir do readback e do
Shutdown Plan consumido v11, sem chamada mutativa. Plano e review privados
selados/reabertos, diretório 0700, arquivos 0600, fora do Git. Não foi criada
autorização efetiva nem marca de consumo.

- Recovery Plan SHA-256:
  `b2cd6fecba9bfce142c3e19e0663a86af9c3112350654fdaf784d6976f1bbd70`.
- Review SHA-256:
  `113a6835f1a9563af2e0b56c9f20b1e2b7e945da14dde7ab20112d527922f109`.
- Software S49 atual SHA-256:
  `0ea94a3d3850858a2c241c643aa30d6509f80fe7f89cb50dda71788d4f2c0150`.
- Shutdown Plan consumido v11 SHA-256:
  `7f7b0661f339d7554c79add0495d51459360d3231695ef38f3cf47d75feafd7c`.

A aprovação A deverá adotar o plano/review exatos e permitir **somente remover o
scheduling consumido indicado**, uma vez, sem start ou scheduling novo. Antes da
mutação: reabrir plano/approval, revalidar software, ID, TERMINATED, zero operações,
fingerprint atual e firewall; reivindicar exclusividade pelo caminho canônico.
Qualquer divergência bloqueia. Resultado incerto exige leitura, não retry cego.
Depois: readback independente, ausência dos três campos, fingerprint baseline
exato, firewall inalterado, TERMINATED e zero operações; selar/reabrir recibos e
consumo. Uma aprovação A não permite B nem resolve a margem de shutdown futura.

## Verificação offline e matriz final

Novos testes em `tests/test_s49_shutdown_policy.py` usam contratos reais e relógio
virtual: projeções 90/180/240 s; latências de 144,648/173,370/200/241 s;
confirmação no/depois do teto rejeitada, sem STOP duplicado quando STOPPING.
Regressões existentes cobrem início exato/atrasado, boot insuficiente, geração
simulada normal, DNS/admin pré-grafo, SSH/health, transporte, STOP incerto,
cleanup e preservação da primeira falha. Não executam cloud ou inferência real.

| Gate | Estado | Evidência / pendência |
|---|---|---|
| Conectividade limitada | PASS | 18 DNS, 6 HTTPS, 6 describes; revalidar antes de operar |
| Identidade/estado | PASS | readback atual; TERMINATED, zero operações observadas |
| Reserva prospectiva | PASS OFFLINE | 240 s recomendados; adoção por novo plano/aprovação pendente |
| Históricos | PASS | 248 hashes intactos, v11 reaberta no código original |
| Recuperação A | PENDING | plano pronto; aprovação específica e novo readback obrigatórios |
| Sessão B/v12 | NO-GO | recuperação não executada; sem plano, janela ou aprovação B |
| Convergência LIVE / ciência | NOT VERIFIED / NOT PERFORMED | nenhuma nova geração ou promoção |

Não houve evidência de defeito adicional que justifique refatorar o supervisor.
Checks executados nesta revisão: 412 regressões S41/S42/S43/S49 aprovadas,
incluindo 17 novos cenários temporais e integração do entrypoint com fronteiras
TEST ONLY. Na primeira execução, 309 passaram e um teste HTTP local foi impedido
pelo sandbox (`PermissionError` na criação do socket); esse caso passou isolado
com permissão de loopback, sem alterar o teste. Os outros 102 casos S43 passaram.
Ruff check/format (420 arquivos), mypy canônico (142 fontes) e extensões revisadas
(32 fontes), compileall, pip check, links (1.480, zero problemas) e diff check
passaram. Pip informou cache desabilitado por permissões, sem dependências quebradas.
Não foi repetida a suíte backend completa nem frontend: alteração restrita a
documentação e testes, sem mudança executável de produção. Nenhum CI remoto foi
disparado; contagens completas da baseline não são resultados novos.

## Adendo posterior — recuperação A e adoção prospectiva no v12

A recuperação A preparada neste checkpoint foi posteriormente autorizada,
executada uma única vez e consumida. Readback independente confirmou `TERMINATED`,
zero operações, ausência de `terminationTime`, `instanceTerminationAction` e
`maxRunDuration`, baseline
`b3427bce8b65a2b6413fdd34685cf9d80b2ef1d5565d8489d97efb50559f0373`
e firewall inalterado. O resultado histórico desta revisão, no qual A ainda era
PENDING, permanece correto para seu instante e não foi reescrito.

O dossiê v12 adota para revisão a política recomendada: `H=t0+2400`,
`G=H−240` e `L=G−300`. Isso não altera o runtime nem garante que a GCP conclua
STOP em 240 s. Nova observação limitada de aproximadamente 159 s teve 18/18 DNS,
6/6 HTTPS/TLS e 6/6 describes válidos; não comprova estabilidade durante a sessão.
Detalhes, fingerprints e decisão em
[S49 v12](s49-final-readiness-audit.md#s49-v12--prontidão-instrumentada-para-revisão-b).

## Adendo posterior — rollover v13

A v12 foi preservada e substituída somente prospectivamente por dossiê privado
v13 para 27/10/2026 às 17:30 BRT. A política continua `L=t0+1860`,
`G=t0+2160`, `H=t0+2400`: reservas de 300 s e 240 s, sem deslocamento por atraso.
Readback somente leitura às 20:15 UTC confirmou baseline limpa e VM `TERMINATED`;
preflight TEST ONLY e regressões temporais passaram sem mutação ou geração.
Autorização B continua pendente. Hashes e condições constam na
[auditoria v13](s49-final-readiness-audit.md#s49-v13--rollover-temporal-para-revisão-b).

## Adendo pós-v13 — autorização antes de cloud

V13 foi bloqueada por referência literal divergente no recibo privado, antes de
qualquer scheduling ou START. O readback final manteve a baseline limpa. A
correção prospectiva preserva o comparador S43 e antecipa a validação do bundle
serializado completo para antes da fronteira GCP. A política de shutdown 300/240 s
não mudou. Detalhes na [RCA](s49-authorization-contract-rca.md); v14 e LIVE não
foram autorizados.
