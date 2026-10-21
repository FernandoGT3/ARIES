# Template privado — dossiê S43-P de ensaio sem geração v1

**Este arquivo é um modelo público não executável.** Copie-o para armazenamento
privado e substitua todos os campos `REQUIRED` antes de calcular o hash. Não
versione a cópia preenchida. Este template não representa aprovação.

## Identificação

| Campo | Valor |
| --- | --- |
| session_id | REQUIRED |
| dossier_schema | s43-no-generation-rehearsal-dossier-v1 |
| created_at_utc | REQUIRED |
| expires_at_utc | REQUIRED |
| responsible_operator | REQUIRED |
| purpose | SSH/IAP, guest/readiness e shutdown; zero geração |

## Recurso e estado anterior

| Campo | Valor |
| --- | --- |
| project | aries-llm |
| zone | us-central1-a |
| instance | aries-llm-dev |
| expected_instance_id | 6304499999093095626 |
| observed_self_link | REQUIRED |
| observed_state | REQUIRED — deve ser TERMINATED |
| prior_scheduling_sha256 | REQUIRED |
| prior_baseline_scheduling_sha256 | REQUIRED |
| recovery_plan_sha256 | REQUIRED |
| concurrent_session_check | REQUIRED |

## Tempo, custo e limites

| Campo | Valor |
| --- | --- |
| start_not_before_utc | REQUIRED |
| termination_time_utc | REQUIRED |
| planned_stop_utc | REQUIRED |
| maximum_vm_seconds | REQUIRED — máximo 3600 |
| shutdown_reserve_seconds | REQUIRED — 60 a 300 |
| provider_delay_seconds | 30 |
| maximum_cost_usd | REQUIRED |
| cost_rate_source_and_date | REQUIRED |
| maximum_generation_calls | 0 |
| retries_or_fallback | 0 |

## Software e controles esperados

| Campo | Valor |
| --- | --- |
| repository_commit | REQUIRED |
| S41_plan_sha256 | REQUIRED |
| S42_config_sha256 | REQUIRED |
| shutdown_plan_sha256 | REQUIRED |
| local_forward | 127.0.0.1:18080 → 127.0.0.1:8080 |
| expected_guest_contract | s43-guest-timer-v1 |
| expected_timer_sha256 | REQUIRED |
| expected_service_sha256 | REQUIRED |
| model_sha256 | REQUIRED |
| runtime_commit | REQUIRED |
| binary_sha256 | REQUIRED |
| firewall_sha256 | REQUIRED |
| prompt_or_parser | NOT USED FOR GENERATION |

## Direitos e dados

Nenhum texto será enviado ao modelo e nenhum POST de geração será executado. Se o
plano S41 exigir reabrir os três snapshots autorais para seus gates estruturais,
registre aqui suas referências de direitos sem incluir conteúdo:

| snapshot_id | rights_reference | integrity_sha256 | state |
| --- | --- | --- | --- |
| REQUIRED | REQUIRED | REQUIRED | REQUIRED |

## Autorizações vinculadas

### Recuperação administrativa

| Campo | Valor |
| --- | --- |
| approval_schema | s43-expired-scheduling-recovery-approval-v1 |
| recovery_plan_sha256 | REQUIRED |
| allow_clear_expired_scheduling | REQUIRED |
| approved_by/reference/expires_at/revoked | REQUIRED |

Essa aprovação permite somente remover o scheduling consumido em `TERMINATED` e
confirmar a baseline limpa. Não permite start, SSH ou aplicação do novo prazo.

### Ensaio sem geração

| Campo | Valor |
| --- | --- |
| approval_schema | s43-independent-shutdown-approval-v1 |
| approved_plan_sha256 | REQUIRED |
| approved_by | REQUIRED — declaração real do responsável |
| approval_reference | REQUIRED |
| approval_expires_at | REQUIRED — após termination_time |
| allow_set_scheduling | REQUIRED |
| allow_start | REQUIRED |
| allow_stop | REQUIRED |
| revoked | REQUIRED |

A mesma decisão humana do ensaio também deve produzir a projeção operacional S42,
vinculada ao hash exato do `Config`, com `allow_start_stop=true`. Essa projeção não
é uma terceira autorização independente e não amplia o escopo do plano S43.

No `Config` do ensaio, `authorization_path` deve apontar para esta aprovação S43.
Não criar nem reutilizar aprovação S41 LIVE: o plano e os snapshots S41 são apenas
referências estruturais reabertas, e o schema S43 deve continuar incompatível com
`run_session()`.

## Evidência de implantação antes do GO

- [ ] scheduling anterior inspecionado e sem limite preexistente;
- [ ] `terminationTime` e ação `STOP` aplicados em `TERMINATED`;
- [ ] readback administrativo exato, sem alteração das demais propriedades;
- [ ] timer guest instalado em manutenção protegida e VM novamente TERMINATED;
- [ ] hashes, active/enabled e próximo disparo guest reabertos;
- [ ] chave/known_hosts/OS Login/firewall/permissões confirmados;
- [ ] watchdog local e reserva de shutdown confirmados;
- [ ] aprovação válida e hash do dossiê conferidos;
- [ ] recuperação e ensaio aprovados separadamente pelos hashes efetivos;
- [ ] plano de encerramento e contato operacional disponíveis.

Qualquer caixa ausente determina **NO-GO**.

## Resultado esperado e recibos privados

Registrar início conservador antes do pedido de start, estados administrativos,
tentativas SSH sanitizadas, atestação guest, health/model identity, ausência de
POST, cleanup, pedido de stop, `TERMINATED`, duração e hashes dos recibos. Não
registrar chave, token, corpo privado ou stderr bruto.

## Interrupção e rollback

Erro de identidade, scheduling, timer, autorização, SSH permanente, autenticação,
guest, health, deadline, watchdog ou cleanup encerra novas operações e inicia stop.
Rollback de scheduling é proibido enquanto a VM estiver ativa ou incerta. Após
`TERMINATED`, exigir aprovação, limpar os dois campos e reabrir o hash anterior.

## Resultado da revisão

| Gate | Estado | Evidência |
| --- | --- | --- |
| Technical | REQUIRED | REQUIRED |
| Operational/financial | REQUIRED | REQUIRED |
| Rights/privacy | REQUIRED | REQUIRED |
| Specific authorization | REQUIRED | REQUIRED |

Estado pré-aprovação obrigatório: **PLANNED / LIVE NOT AUTHORIZED**.
