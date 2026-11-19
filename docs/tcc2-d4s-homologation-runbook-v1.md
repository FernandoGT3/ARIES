# TCC II — D4-S: roteiro da homologação supervisionada do agendamento (v1)

**Status:** PREPARADO em 18/11/2026 e revisado no mesmo dia (timer temporário com
`Persistent=false`); **não executado**. Nenhuma unidade foi instalada ou ativada, nenhum
disparo ocorreu e o *linger* continua desativado. A ativação temporária exige autorização
explícita do responsável. Base:
[D4-S](tcc2-d4-monitoring-cycle-proposal-v1.md#13-d4-s--agendamento-do-monitoramento) e
[ADR-054](15-decisions.md#adr-054--agendamento-d4-s-por-timer-de-usuário-do-systemd-com-diário-próprio),
commit `914cba1`.

**Calendário aprovado pelo responsável (18/11/2026):** segunda, quarta e sexta às 08:00,
`America/Sao_Paulo` — `OnCalendar=Mon,Wed,Fri *-*-* 08:00:00 America/Sao_Paulo`. Disparo
alvo da homologação: **sexta-feira, 20/11/2026, 08:00 -03 (11:00 UTC)**.

**Restrições:** só replay da fixture autoral `tests/fixtures/d4/amr-news.xml`, `REPLAY`, um
ciclo D4 por disparo, estado e diretórios dedicados, usuário comum, sessão aberta, *linger*
desativado. Proibidos: `LIVE_COLLECT`, LLM, GCP, notificações, E23, alteração de registros
selados, ativação permanente (`enable`), `loginctl enable-linger`, push, PR e GitHub Actions.

**Escopo da evidência:** este teste comprova o **disparo real pelo calendário** do systemd e a
execução de um ciclo D4-S por esse disparo. Ele **não valida** o comportamento operacional de
`Persistent=true`: o timer de homologação usa `Persistent=false`, e a política de recuperação
continua coberta só pelos testes simulados (`tests/test_d4_scheduling.py`). O modelo definitivo
(`extensions/d4_scheduling/systemd/aries-d4s.timer.in`) mantém `Persistent=true`.

## 1. Preflight (18/11/2026, 19:41 -03; somente leitura)

| Item | Resultado |
| --- | --- |
| Git | `HEAD = main = 914cba1`; `origin/main = e5dff82`; 1 commit local à frente; só `docs/s51-c1v3-execution-scope-proposal-v1.md` pendente entre os arquivos versionados |
| Commit D4-S | objeto íntegro (`git fsck` sem erros); sem diferença entre `914cba1` e a árvore em `d4_scheduling`, `d4_monitoring` e testes |
| `systemd --user` | gerenciador `running`; sessão gráfica ativa; systemd 255 |
| *Linger* | `Linger=no` |
| Unidades/timers de usuário | 2 timers alheios, de pacotes do sistema; nenhuma unidade `aries*` em `~/.config`, `/etc` ou `/usr/lib` |
| `~/.config/systemd/user/` | só vínculos de pacotes do sistema, nenhum do ARIES |
| Carimbos persistentes | `~/.local/share/systemd/` **não existe** |
| Processos D4/D4-S | nenhum |
| Caminhos | `.venv/bin/python` (Python 3.12); fixture com SHA-256 `b93ef679…6be5e` |
| Relógio | fuso do sistema `America/Sao_Paulo`, NTP ativo e sincronizado |

Inventário inicial normalizado: `data/d4s-homolog-20261120/preflight/inventory-initial.txt`
(gerado por `data/d4s-homolog-20261120/inventory.sh`, somente leitura; a verificação de
processos usa `pgrep` ancorado no executável Python para não casar com o próprio shell).

## 2. Perfil dedicado e unidades

Diretório privado `data/d4s-homolog-20261120/` (0700, fora do Git):

| Arquivo | SHA-256 | Papel |
| --- | --- | --- |
| `profile.json` | `7e81faab…883ed` | Perfil dedicado (identidade normalizada `68923691…09edb`) |
| `units/aries-d4s.service`, `units/aries-d4s.timer` | `11e5dc0f…`, `92016c26…` | Unidades **definitivas** geradas por `render-units` (`Persistent=true`); **não** usadas no teste |
| `make-homolog-units.py` | `42eebb4f…5869` | Derivação explícita das unidades de homologação a partir das definitivas |
| `units-homolog/aries-d4s-homolog-20261120.service` | `dd4521d7…853c` | Serviço temporário |
| `units-homolog/aries-d4s-homolog-20261120.timer` | `d30ab492…2efa` | Timer temporário |

**Perfil:** 08:00, `America/Sao_Paulo`, segunda/quarta/sexta; D4 em `REPLAY`, `max_cycles = 1`,
`interval_seconds = 0`, uma fonte (`d4_demo_news`): a fixture autoral com hash conferido;
direitos `D4S_HOMOLOGATION_AUTHORED_FIXTURE_ONLY_2026-11-18` só para ela. Estado
`data/d4s-homolog-20261120/state` e execuções `.../runs` **ainda inexistentes**; nenhum estado
de demonstração anterior é reutilizado. `alert_authorized = false` é imposto pelo código.

**Unidades de homologação.** `render-units` gera sempre os nomes e parâmetros definitivos; em vez
de mudar código ou modelos, o script privado `make-homolog-units.py` aplica às unidades geradas
transformações conferidas (cada substituição exige exatamente uma ocorrência):

| Transformação | Motivo |
| --- | --- |
| Nomes `aries-d4s-homolog-20261120.{service,timer}`; `Unit=` do timer aponta para esse serviço; `SyslogIdentifier` próprio | Não conflitar com futuras unidades definitivas |
| `Persistent=false` e `RandomizedDelaySec=0` | Nenhuma recuperação do slot de quarta 18/11 na ativação; nenhum atraso aleatório |
| `AccuracySec=1s` (definitivo: `1min`) | Janela de disparo de 1 s, compatível com a tolerância da seção 7 |
| Sem seção `[Install]` | Unidade `static`: `enable` não cria vínculo, então não há ativação permanente por engano |
| `ConditionPathExists=!…/data/d4s-homolog-20261120/state` no serviço | Um único ciclo: depois que o estado existir, novos disparos são pulados pelo systemd |

O serviço mantém o restante da unidade definitiva: `ExecStart` com o perfil dedicado e
`--origin systemd`, `Type=oneshot`, `UMask=0077`, `NoNewPrivileges=yes`,
`RestrictAddressFamilies=AF_UNIX` (sem rede IP), `TimeoutStartSec=30min`.

**Validações sem instalação:**

- `systemd-analyze --user verify` das duas unidades de homologação: sem avisos (saída 0;
  `preflight/systemd-verify-homolog.txt`); o mesmo para as definitivas.
- `systemd-analyze calendar` do `OnCalendar` do timer de homologação: "Next elapse: Fri
  2026-11-20 08:00:00 -03 (11:00 UTC)", depois 23/11 e 25/11.
- `check-calendar` do perfil: `agree: true`, primeiro slot `2026-11-20T08:00-03:00`.
- Perfil carregado: `REPLAY`, um ciclo, sem intervalo, fonte e direito únicos, estado e execuções
  inexistentes; sem diferença no núcleo D4 e na D4-S desde `914cba1`; nenhum processo D4.

**Compatibilidade da restrição de rede:** execução descartável em `data/d4s-sandbox-20261118/`
(estado próprio, ambiente mínimo, origem `MANUAL`, **não é evidência de agendamento**) emulando
`RestrictAddressFamilies=AF_UNIX`: concluiu um ciclo (3 processados); uma biblioteca tentou
criar um socket IPv6 na importação e tolerou a recusa.

## 3. Segurança do primeiro acionamento

1. **Próximo disparo:** sexta, 20/11/2026, 08:00 -03, se a ativação ocorrer antes disso.
2. **Carimbo anterior:** não existe. Com `Persistent=false` o systemd não usa nem cria carimbo.
3. **Recuperação imediata na ativação:** impossível por construção: sem `Persistent=true` não há
   recuperação de disparos perdidos; o próximo disparo é calculado a partir da ativação.
4. **Slot escolhido no disparo de 08:00:** estado vazio → a aplicação executa o slot mais recente,
   sexta 20/11 08:00, `ON_TIME`, sem `MISSED`. Quarta 18/11 nunca é executada (não há disparo
   antes de sexta e o diário começa vazio).
5. **Barreiras adicionais:** ativação com `start`, sem `enable` (e o timer, `static`, nem é habilitável);
   ativação entre 07:30 e 07:58; conferência imediata (B7) de que nada rodou; condição
   `ConditionPathExists=!state` limita a um único ciclo mesmo que o timer fique ativo depois.
6. **Interrupção segura:** `systemctl --user stop aries-d4s-homolog-20261120.timer` impede novos
   disparos; `systemctl --user stop aries-d4s-homolog-20261120.service` envia SIGTERM, a D4-S
   registra `INTERRUPTED`, a D4 grava `interrupted.json` e a trava é liberada; depois, seção 5.

Não se altera o diário nem se cria histórico artificial para marcar slots como concluídos.

## 4. Roteiro supervisionado (somente após autorização)

Na raiz do repositório:

```sh
cd "$(git rev-parse --show-toplevel)"   # raiz do repositório ARIES
H=data/d4s-homolog-20261120
U="$HOME/.config/systemd/user"
N=aries-d4s-homolog-20261120
export PYTHONPATH="$PWD/src:$PWD/extensions:$PWD/experimental:$PWD"
mkdir -m 700 "$H/observations"
```

### Antes das 08:00 (sexta, 07:30–07:58)

| Passo | Comando | Esperado |
| --- | --- | --- |
| B1 sessão e *linger* | `loginctl show-user "$USER" -p State -p Linger; systemctl --user is-system-running` | `State=active`, `Linger=no`, `running` |
| B2 código | `git rev-parse HEAD; git diff 914cba1 -- extensions/d4_scheduling extensions/d4_monitoring \| wc -l` | commit D4-S presente; `0` |
| B3 perfil, fixture, direitos | `sha256sum "$H/profile.json" tests/fixtures/d4/amr-news.xml; .venv/bin/python -m d4_scheduling check-calendar --profile "$H/profile.json"` | `7e81faab…`, `b93ef679…`; `agree: true`, primeiro `2026-11-20T08:00-03:00` |
| B4 estado exclusivo | `test ! -e "$H/state" && test ! -e "$H/runs" && echo OK` | `OK` |
| B5 concorrência | `pgrep -af '^[^ ]*python[0-9.]* -m d4_(scheduling\|monitoring)( \|$)' \|\| echo none` | `none` |
| B6 unidades | `sha256sum "$H"/units-homolog/*; systemd-analyze --user verify "$H"/units-homolog/$N.service "$H"/units-homolog/$N.timer; test ! -e "$U/$N.service" && test ! -e "$U/$N.timer" && echo OK` | hashes da seção 2; sem avisos; `OK` |
| B6a inventário | `"$H/inventory.sh" > "$H/observations/inventory-pre-install.txt"; diff "$H/preflight/inventory-initial.txt" "$H/observations/inventory-pre-install.txt"` | sem diferença |
| B6b relógio | `timedatectl show -p NTPSynchronized -p Timezone; date --iso-8601=seconds` | `yes`, `America/Sao_Paulo`, antes de 07:58 |

**Instalação e ativação temporárias** (não sobrescreve arquivos existentes; sem `enable`):

```sh
test ! -e "$U/$N.service" && test ! -e "$U/$N.timer" \
  && install -m 0644 "$H/units-homolog/$N.service" "$U/$N.service" \
  && install -m 0644 "$H/units-homolog/$N.timer" "$U/$N.timer"
systemctl --user daemon-reload
systemctl --user start "$N.timer"
date --iso-8601=ns | tee "$H/observations/activated-at.txt"
```

**B7 — nenhum processamento inesperado:**

```sh
{
  systemctl --user show "$N.timer" -p ActiveState -p UnitFileState -p LastTriggerUSec -p NextElapseUSecRealtime
  systemctl --user show "$N.service" -p ActiveState -p InvocationID -p ExecMainStartTimestamp
  systemctl --user list-timers "$N.timer" --no-legend
  test -e "$H/state" && echo UNEXPECTED_STATE || echo NO_RUN_YET
  test -e "$HOME/.local/share/systemd/timers/stamp-$N.timer" && echo STAMP_PRESENT || echo NO_STAMP
} | tee "$H/observations/pre-trigger.txt"
```

Esperado: timer `active`, `UnitFileState=static`, `LastTriggerUSec=` vazio,
`NextElapseUSecRealtime=Fri 2026-11-20 08:00:00 -03`; serviço `inactive` sem `InvocationID`;
`NO_RUN_YET`; `NO_STAMP`. Qualquer outro resultado → contingência C1. Se o relógio já passar de
08:00:00 na ativação, o próximo disparo será segunda 23/11: parar e limpar (C3); **nunca**
iniciar o serviço manualmente.

### Às 08:00

Manter a sessão aberta e o computador acordado (sem suspensão). Observação opcional:

```sh
journalctl --user -f -u "$N.service" -u "$N.timer" -o short-iso-precise
```

### Após o disparo (a partir de 08:02, com o serviço `inactive`)

```sh
O="$H/observations"
systemctl --user show "$N.timer" -p LastTriggerUSec -p LastTriggerUSecMonotonic \
  -p NextElapseUSecRealtime > "$O/timer-after.txt"
systemctl --user show "$N.service" -p InvocationID -p ExecMainStartTimestamp \
  -p ExecMainStartTimestampMonotonic -p ExecMainExitTimestamp -p ExecMainStatus -p Result \
  -p RestrictAddressFamilies -p ConditionResult > "$O/service-after.txt"
journalctl --user -u "$N.service" -u "$N.timer" -o short-iso-precise \
  --since "2026-11-20 07:25" > "$O/journal.txt"
journalctl --user -u "$N.service" -o json --since "2026-11-20 07:55" \
  | jq -c '{t: .__REALTIME_TIMESTAMP, inv: (._SYSTEMD_INVOCATION_ID // .USER_INVOCATION_ID), unit: (._SYSTEMD_USER_UNIT // .USER_UNIT), msg: .MESSAGE}' \
  > "$O/journal-invocations.jsonl"
.venv/bin/python -m d4_scheduling status --profile "$H/profile.json" > "$O/status.json"
.venv/bin/python - "$H/state/schedule.sqlite3" > "$O/schedule-journal.json" <<'EOF'
import json, sqlite3, sys
db = sqlite3.connect(f"file:{sys.argv[1]}?mode=ro", uri=True)
cols = ["seq", "slot", "event", "execution_id", "origin", "invocation_id", "kind", "at", "output", "next_slot", "detail"]
rows = db.execute(f"SELECT {', '.join(cols)} FROM events ORDER BY seq").fetchall()
print(json.dumps([dict(zip(cols, r)) for r in rows], indent=1, ensure_ascii=False))
EOF
ls "$H/runs" > "$O/runs.txt"
.venv/bin/python -m d4_monitoring reopen --state "$H/state" --output "$H/runs/$(ls "$H/runs")" > "$O/reopen.json"
```

`LastTriggerUSecMonotonic` aparece como intervalo (ex.: `2d 3h 1.234567s`) e
`ExecMainStartTimestampMonotonic` em microssegundos; a diferença entre os dois é a latência
timer → serviço. `systemctl show` dá o horário real com resolução de segundos; o journald
(`short-iso-precise`) dá microssegundos.

Correlação exigida (tudo no mesmo `INVOCATION_ID`):

- `LastTriggerUSec` do timer em 20/11 entre 08:00:00 e 08:00:05 -03, e
  `NextElapseUSecRealtime` já em segunda 23/11 08:00;
- início do serviço até 2 s depois do disparo (monotônicos) e linha "Starting/Started" do
  gerenciador no journald na mesma janela;
- `InvocationID` do serviço = `_SYSTEMD_INVOCATION_ID` das linhas do serviço =
  `USER_INVOCATION_ID` das mensagens do gerenciador = `invocation_id` dos eventos `STARTED` e
  `COMPLETED` do diário, com `origin = SYSTEMD_UNIT`;
- um `systemctl start` manual do serviço não altera o `LastTriggerUSec` do timer; por isso o
  disparo só conta com a correlação completa. `INVOCATION_ID` sozinho não prova calendário.

## 5. Desativação e limpeza (obrigatória, inclusive em falha, interrupção ou sem disparo)

Sempre parar antes de limpar e tocar só nas duas unidades do teste:

```sh
systemctl --user stop "$N.timer"
systemctl --user is-active "$N.service" || true          # inactive ou failed
systemctl --user stop "$N.service"                       # só tem efeito se ainda ativo
rm -- "$U/$N.service" "$U/$N.timer"
systemctl --user daemon-reload
systemctl --user reset-failed "$N.service" "$N.timer" 2>/dev/null || true
{
  systemctl --user list-unit-files 'aries*' --no-legend
  systemctl --user list-units 'aries*' --all --no-legend
  systemctl --user list-timers --all --no-legend | grep aries || echo "sem timer aries"
  test -e "$HOME/.local/share/systemd/timers/stamp-$N.timer" && echo STAMP_LEFT || echo "sem carimbo"
  loginctl show-user "$USER" -p Linger
} | tee "$H/observations/cleanup.txt"
"$H/inventory.sh" > "$H/observations/inventory-final.txt"
diff "$H/preflight/inventory-initial.txt" "$H/observations/inventory-final.txt" && echo INVENTORY_RESTORED
```

| Timer | Carimbo | Limpeza do carimbo |
| --- | --- | --- |
| Homologação (`Persistent=false`) | normalmente nenhum | conferir `sem carimbo`; se aparecer `STAMP_LEFT`, antes do `rm`: `systemctl --user clean --what=state "$N.timer"` (unidade parada) |
| Definitivo futuro (`aries-d4s.timer`, `Persistent=true`) | `~/.local/share/systemd/timers/stamp-aries-d4s.timer` | `systemctl --user stop aries-d4s.timer` e então `systemctl --user clean --what=state aries-d4s.timer`, **antes** de remover a unidade |

Nada de outras unidades é removido; diretórios em `~/.local/share/systemd/` só seriam removidos
se tivessem sido criados pelo teste e estivessem vazios (`rmdir`), o que não se espera com
`Persistent=false`. O estado, as execuções e as observações em `data/d4s-homolog-20261120/` são
preservados para análise acadêmica.

## 6. Contingências

| Caso | Ação | Registro |
| --- | --- | --- |
| C1 — disparo, estado ou carimbo inesperado após `start` (B7) | parar timer; deixar o serviço terminar ou pará-lo (SIGTERM → `INTERRUPTED`); seção 5 | processamento não planejado; homologação **reprovada**; estado preservado |
| C2 — falha do serviço (`Result` ≠ `success`, `FAILED` no diário) | seção 5; analisar `journal.txt` e o código no diário | falha; não aprovada |
| C3 — ativação em ou depois de 08:00:00, ou sem disparo até 08:10 (sessão encerrada, suspensão) | seção 5; **não** iniciar o serviço manualmente | **teste não concluído**; propor nova janela (segunda 23/11 ou quarta 25/11, 08:00) com nova autorização |
| C4 — disparo fora da janela (retomada de suspensão; `LastTriggerUSec` após 08:00:05) | seção 5 | não concluído; não conta como disparo pontual |
| C5 — logout antes das 08:00 | o timer não volta sozinho (sem `enable`); seção 5 no próximo login | não concluído |
| C6 — serviço preso | `systemctl --user stop "$N.service"` (limite `TimeoutStartSec=30min`) | `INTERRUPTED`; não aprovada |
| C7 — dúvida antes das 08:00 | não instalar, ou parar e limpar | adiamento com nova autorização |

Uma nova janela, se necessária, usa diretório e unidades próprios (por exemplo
`data/d4s-homolog-20261123/`, `aries-d4s-homolog-20261123.*`), porque o nome e a condição de
estado são datados. Nunca apagar registros da homologação, das demonstrações D4 ou registros
científicos para restaurar o ambiente.

## 7. Critérios objetivos de aprovação

Todos obrigatórios:

1. `check-calendar` e `systemd-analyze calendar` com 20/11/2026 08:00 -03; ativação antes de
   08:00:00 registrada em `activated-at.txt`.
2. B7 conforme: nenhum processamento, estado ou carimbo antes do horário.
3. `LastTriggerUSec` em [08:00:00, 08:00:05] de 20/11 (`AccuracySec=1s` mais folga de
   escalonamento); serviço iniciado até 2 s depois do disparo.
4. Correlação de `INVOCATION_ID` entre serviço, journald e diário, com `origin = SYSTEMD_UNIT`.
5. Diário: exatamente um `STARTED` e um `COMPLETED`, slot `2026-11-20T08:00-03:00`,
   `kind = ON_TIME`, `lateness_seconds` ≤ 60 (inclui a importação do Python), sem `MISSED`,
   `ABANDONED` ou `FAILED`.
6. Exatamente um diretório em `runs/`; um ciclo D4 `COMPLETED` com 3 observados, 3 processados,
   0 duplicados (estado novo), fonte única aprovada, `alert_authorized = false`.
7. `d4_monitoring reopen` íntegro sobre esse diretório.
8. Serviço com `RestrictAddressFamilies=AF_UNIX` (rede IP impossível) e `Result=success`;
   nenhuma notificação, LLM ou GCP (sem tais caminhos no código D4/D4-S).
9. Limpeza concluída: sem unidades `aries*`, sem carimbo, `Linger=no`, inventário final igual ao
   inicial.

Só com os nove itens o **disparo pelo calendário** da D4-S conta como homologado. Até lá o FR-012
continua **parcialmente** validado; depois, pode ser revisto só nesse alcance, porque a recuperação
com `Persistent=true` continua validada apenas por testes simulados. Monitoramento contínuo em produção continua fora do escopo.
