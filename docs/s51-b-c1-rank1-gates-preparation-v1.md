# S51-B C1 — preparação dos gates B1–B7 do rank 1

Estado em 11/11/2026, `main` em `c7c4530` (CI aprovado): **NO-GO**. Esta etapa
reduziu B1–B7 a decisões humanas e verificações operacionais; não executou GCP,
`gcloud`, túnel, inferência ou transmissão do E23, nem criou autorizações. Os
valores privados ficam em `data/s51-b-c1-rank1-preparation-20261111-v1/`
(`preparation-status.json`, `b5-expected-tunnel.json`, `dossier-proposal.json`).
Base: [preparação do rank 1](s51-b-c1-rank1-operational-readiness-v1.md).

## A. Estado atual

Comprovado offline: identidades completas iguais às congeladas (produtor
`04aaa145b0bd771eb8fff1e82980d4be08cd8f68d89e68192c58f9d66b5a6a4f`, vínculo
`2200b1607c11419a9ad1590c219376e69394415e7144460730359abb48122568`, driver
`a526c220452fedb23be0f571cac8e1d4b74728883c2af83667d04376486acf56`, E23
`67009260c71c8417f5ab971d4efdcc8dc6e5c8dd33df623db46cf57b9f0f7c89`, rank 1
`s51v2-sci-014`); preflight exato do A05 (1.890 tokens); v1 local e suplemento de
direitos válidos até 06/01/2027; argv esperado do túnel derivado. Pendente: as
decisões B1–B4, a estabilização do `gcloud` (B5), o dossiê (B6) e o readback (B7).

## B. B5 — identidade do túnel

| | Argv esperado | Argv observado |
| --- | --- | --- |
| Origem | código congelado + launcher do snap + caminhos do dossiê | `/proc/<pid>/cmdline` do túnel aberto pelo S42 |
| Quando | antes da sessão; fixado na decisão de execução | só durante a sessão real, após prontidão SSH/HTTP |
| Quem compara | — | `_validate_session()` no driver |

Derivação offline (sem executar `gcloud`): `PinnedCloud.ssh()` do driver mais o
sufixo S42, conferido literalmente em `extensions/s42_p/control.py`, precedido do
prefixo do launcher. Com o Python embarcado do snap, o launcher define
`CLOUDSDK_PYTHON_SITEPACKAGES=1` e não acrescenta `-S`:

```text
/snap/google-cloud-sdk/724/platform/bundledpythonunix/bin/python3
/snap/google-cloud-sdk/724/lib/gcloud.py compute ssh aries-llm-dev
--project=aries-llm --zone=us-central1-a --tunnel-through-iap --quiet
--ssh-key-file=<chave> --strict-host-key-checking=yes
--ssh-flag=-oBatchMode=yes --ssh-flag=-oConnectTimeout=10
--ssh-flag=-oUserKnownHostsFile=<known_hosts privado>
-- -N -o ExitOnForwardFailure=yes -o ServerAliveInterval=5
-o ServerAliveCountMax=2 -L 127.0.0.1:8080:127.0.0.1:8080
```

Para o layout proposto (`data/s51-c1-rank1-inputs-v1/known_hosts`, chave GCE
local), o hash esperado é `adb92402c1cf4081acd766eb402a581eb0dd9c56bd825244e6c09690dc209700`.
Ele muda se mudarem os caminhos, a revisão do snap, o ambiente (`CLOUDSDK_PYTHON`,
`CLOUDSDK_PYTHON_ARGS`, `CLOUDSDK_USE_GOCLOUD`), o S42 ou o driver. Hashes do
launcher, do Python embarcado e do `gcloud.py` estão registrados no arquivo privado.

Dependem de observação: que o encadeamento `snap run` → `snap-wrapper.sh` →
`bin/gcloud` → Python preserve o mesmo PID e produza exatamente esse argv. Uma
execução local de `gcloud` só confirmaria o prefixo do launcher; não prova o
comando do túnel. Se divergir, a sessão aborta antes de qualquer claim.

Procedimento:

1. Offline (feito): derivação e registro.
2. Operador, com sua decisão: `sudo snap refresh --hold google-cloud-sdk`
   (snapd 2.78) durante a campanha; conferir `snap list google-cloud-sdk` (revisão
   724) antes de cada sessão; liberar com `sudo snap refresh --unhold google-cloud-sdk`
   ao fim. Não migrar para `google-cloud-cli` durante a campanha.
3. Na montagem do dossiê: copiar o `known_hosts` sem alteração para o caminho
   proposto, recalcular o hash com os caminhos finais e fixá-lo na decisão B2.
4. Na sessão: o driver compara o observado com o esperado.

## C. Autorizações B1–B4

| Gate | Campo | Valor conhecido | Evidência | Pendência | Decide |
| --- | --- | --- | --- | --- | --- |
| B1 v2 | escopo, corpus, request, report, documentos, modelo, runtime, ambiente, destino, retenção, limites | presentes no rascunho `5952f0ac…` | validação offline do rascunho | — | — |
| B1 v2 | `status` / `execution_authorized` | `DRAFT_NON_EXECUTABLE` / `false` | rascunho | `APPROVED_FOR_EXECUTION_SCOPE` / `true` | responsável |
| B1 v2 | `approved_by`, `reference` (≠ v1), `received_at`, `provenance` | proveniência atual só autoriza preparação | rascunho | nova manifestação | responsável |
| B1 v2 | `expires_at` | 06/01/2027 (limitado pela v1 e pelos direitos) | v1 | confirmar | responsável |
| B2 execução | direitos, runtime, argumentos, modelo, chave SSH, host key, firewall, limites, `execution_once` | ver `dossier-proposal.json` | verificação física de 10/11 e arquivos locais | revalidados na sessão | — |
| B2 execução | túnel | esperado `adb92402…` | B5 | recalcular com caminhos finais | operador |
| B2 execução | `approved_by`, `reference`, `received_at`, `expires_at`, `provenance`, `authorization_sha256`, `session_id`, `challenge_sha256`, `shutdown_plan_sha256`, `watchdog_lease_sha256` | — | — | todos | responsável |
| B3 S43 | janela, `prepared_at`, plano a partir de readback `TERMINATED` limpo | proposta na seção F | contratos S43 | aprovar | responsável |
| B3 S43 | autorização: `approved_by`, `reference`, `expires_at` ≥ GCE STOP, `maximum_cost_usd`, `allow_*` | — | — | todos | responsável |
| B4 S42 | modo, recurso, firewall, porta, software, tempos, `prompt_tokens` | ver proposta | contratos S42 | — | — |
| B4 S42 | `api_key_path`, `minimum_available_bytes`, `permissions_evidence`, `cost_evidence`, `cost_bound_usd` | — | — | definir | operador/responsável |
| B4 S42 | aprovação: `approved_by`, `reference`, `expires_at`, `allow_start_stop` | — | — | todos | responsável |
| B4 orçamento | `budget_usd`, `margin_usd` | recomendados 1,00 / 0,25 | seção F | aprovar | responsável |

## D. Dossiê B6

`dossier-proposal.json` (`PROPOSAL_NOT_APPROVED_NOT_EXECUTABLE`) contém cada campo
como `KNOWN` (com evidência) ou `PENDING` (com motivo e responsável), o layout de
diretórios (grants separados das saídas, que o S41 exige) e os hashes completos.
A materialização depende de B1–B4, do hold do snap e de B7; `plan_sha256`,
`config_sha256` e o lease derivam desses valores. Nenhum dry-run foi executado.

## E. Readback B7

Somente leitura, com autorização para chamadas administrativas, imediatamente
antes de preparar o plano S43 (os mesmos comandos do S42):

```text
gcloud compute instances describe aries-llm-dev --project=aries-llm --zone=us-central1-a --quiet --format=json
gcloud compute operations list --project=aries-llm --filter="zone:(us-central1-a) AND status!=DONE" --quiet --format=json
gcloud compute firewall-rules list --project=aries-llm --format=json --quiet
```

Verificar: `TERMINATED`, scheduling limpo (sem `terminationTime`,
`instanceTerminationAction`, `maxRunDuration`), `e2-standard-8`, discos
`PERSISTENT`, OS Login ativo, zero operações pendentes e firewall `bb298e70…`.
Runtime, GGUF, serviço `aries-llm`, listener, alias e host key só podem ser
observados com a VM em execução: são verificados dentro da sessão pela sonda S42
e pela verificação C1 (e pelo `--strict-host-key-checking`). A evidência de
10/11/2026 é histórica e não substitui essas verificações.

## F. Orçamento e janela

| Proposta | STOP lógico | GCE STOP | Confirmação | Incidente | Ativo | Folga sobre o pior caso (1.410 s) |
| --- | --- | --- | --- | --- | --- | --- |
| Anterior | T+25 | T+30 | T+34 | T+39 | 1.500 s | 90 s |
| **Recomendada** | **T+30** | **T+35** | **T+39** | **T+44** | **1.800 s** | **390 s** |

Ambas passaram em `prepare_shutdown_plan`, na projeção temporal S41/S43 e nos
limites S42 (sessão ≤ 3.600 s, reserva 60–300 s). A recomendada não custa mais no
caso normal, porque o S41 encerra a VM ao fim do workload; ela reduz o risco de
uma tentativa ser consumida por tempo insuficiente (P1). O comando deve começar
até T+2; o gate do driver o recusaria depois de T+21,9.

Referências observadas (não garantias): verificação física de 10/11 com
`RUNNING` verificado 195 s após o START e 392,6 s de VM ativa; maior atraso de STOP
132,9 s, contra reserva de 300 s.

Custo: VM ativa típica de 10–15 min e máxima até o GCE STOP (35 min). À tarifa
histórica não reconfirmada de US$ 0,268/h para `e2-standard-8`, de US$ 0,05 a
0,16 por sessão. A tarifa atual não pode ser confirmada sem consulta externa.
Custos adicionais: disco `pd-balanced` de 80 GB cobrado continuamente, IP externo
enquanto a VM roda, IAP sem custo próprio. Recomendação: `cost_bound_usd` 0,25,
`margin_usd` 0,25, `budget_usd` 1,00 e S43 `maximum_cost_usd` 1,00 por sessão.
Interromper (não iniciar) se o readback não estiver limpo, se o snap não estiver
na revisão registrada ou se a janela já tiver passado de T+2.

## G. Decisões do responsável

1. **B1:** aprovar o escopo GCP v2 como executável, ou manter rascunho (sessão
   impossível).
2. **B5:** autorizar o hold do snap `google-cloud-sdk` na revisão 724 durante a
   campanha, ou migrar antes para `google-cloud-cli` e rederivar o argv (adia a
   sessão).
3. **B3/F:** escolher a janela (recomendada T+30/T+35) e a data T.
4. **B4:** aprovar os tetos financeiros (recomendados acima) e a configuração S42.
5. **B7:** autorizar as três consultas administrativas somente leitura antes de
   preparar o plano S43.
6. **B2:** emitir a decisão de execução da sessão do rank 1 depois de 1–5, com os
   hashes finais.

## H. Prontidão

| Estado | Situação |
| --- | --- |
| `SOFTWARE_READY` | Sim (`c7c4530`, CI aprovado) |
| `OPERATIONAL_READY` | Não (B5 hold, B7 readback) |
| `AUTHORIZATION_READY` | Não (B1–B4, B2) |
| `EXPERIMENT_READY` | Desenho pronto; dossiê não materializado |
| `LIVE_NOT_EXECUTED` | Sim |

Sequência para o dry-run real: decisões 1, 2, 4 e 5 → readback (B7) e hold do
snap → plano S43 e config S42 com a janela escolhida → aprovações S43 e S42 →
copiar `known_hosts`, recalcular o hash do túnel e o lease → decisão B2 →
materializar o dossiê → `python -m s51_b_c1_operational.driver <dossiê> <sha256>
--tokenizer-runtime <dir> --model <gguf>` até `READINESS_PASS`. A execução LIVE
exige uma autorização posterior e separada.

## Execução das etapas A e B (11/11/2026)

Com a aprovação do responsável para as operações técnicas e as condições acima:

- **B7 executado:** três consultas administrativas somente leitura às 14:5x UTC.
  Instância `aries-llm-dev` (`6304499999093095626`) `TERMINATED`, `e2-standard-8`,
  disco persistente, OS Login ativo, scheduling limpo (igual à baseline), zero
  operações pendentes, firewall `bb298e70…`. Sem mutação, START, STOP ou SSH.
- **B5:** snap `google-cloud-sdk` 586.0.0, revisão 724. O hold de 48 h exige a
  senha de `sudo` do operador (não contornada). `known_hosts` copiado sem alteração
  para o caminho definitivo privado; hash esperado final do túnel
  `adb92402c1cf4081acd766eb402a581eb0dd9c56bd825244e6c09690dc209700`
  (`EXPECTED_NOT_OBSERVED`), válido só com a revisão 724 retida.
- **B1 materializado:** novo registro v2 `APPROVED_FOR_EXECUTION_SCOPE`
  (`a6df6d7b…`), validado pelo contrato, com proveniência da aprovação observada e
  sem editar o rascunho. Não autoriza sessão, START ou inferência.
- **B2/B3/B4/B6:** dependem do instante absoluto T. Um montador privado compõe, a
  partir de T, o plano S43, os limites, a config S42 (orçamento aprovado), o lease,
  a decisão do rank 1, as aprovações S42/S43 e o dossiê. Num ensaio `TEST_ONLY`,
  descartado depois, o dry-run do driver retornou `READINESS_PASS`; isso prova a
  montagem, não a prontidão real.

Estado: **NO-GO**. Para o dry-run real faltam o hold do snap e a definição de T;
a execução LIVE continua exigindo autorização própria.

### Fechamento das etapas A e B

- Hold do snap aplicado pelo operador às 15:02:03Z: revisão 724 retida até
  13/11/2026 15:02:02Z.
- T fixado pelo responsável: **2026-11-11T18:30:00Z**. Janela: STOP lógico 19:00Z,
  GCE STOP 19:05Z, confirmação 19:09Z, incidente 19:14Z.
- Registrados em nome do responsável, com a proveniência desta conversa e seu
  consentimento: decisão de execução da sessão do rank 1, aprovação S43 e
  aprovação S42, todas vinculadas a essa janela, ao orçamento aprovado e ao hash
  esperado do túnel.
- **Dry-run real** às 15:04:23Z, sem `--execute-live`: `READINESS_PASS`. Nenhuma
  saída criada e nenhuma chamada GCP.

A sessão LIVE **não está autorizada**. Se autorizada, o comando deve começar entre
18:30Z e 18:32Z (o gate do driver recusa depois de 18:51,9Z), após conferir a
revisão 724 do snap e repetir o readback B7. Depois do teto de 19:09Z, o dossiê
expira e exige nova janela e novas decisões.
