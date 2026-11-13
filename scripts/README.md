# Scripts de desenvolvimento

`python scripts/check_links.py` valida destinos e âncoras dos links Markdown locais
em arquivos versionados e não ignorados pelo Git, sem rede. Retorna 1 ao encontrar
problemas. Incluído no CI; não verifica URLs externas nem referências bibliográficas.

A ingestão live usa a CLI explícita, descrita em [development.md](../docs/development.md).
Não há scheduler, indexação ou experimento automático. Código da aplicação permanece
em src; scripts não devem embutir credenciais nem iniciar coleta implicitamente.

S27 acrescenta `inventory_s27_host.py` (inventário Linux por allowlist),
`run_s27_preflight.py` (opt-in do probe técnico isolado), `freeze_s27_plan.py`
(plano/replay privado, sem modelo) e `verify_s27_history.py` (reabertura offline e
preservação). Inputs privados e comandos exatos em
[development — S27](../docs/development.md#provisionamento-prospectivo-de-candidatos--s27).
Nenhum script S27 baixa modelos automaticamente, executa benchmark ou lê os 60
para escolher candidato. O preflight exige ambiente capaz de criar namespaces;
falha de isolamento bloqueia execução, sem fallback.

S28: `run_s28_benchmark.py` separa probes/freeze/run/verify com opt-in explícito.
`reopen_s28_predecessor.py` reabre S27 no software histórico em cópia temporária;
`verify_s28_history.py` verifica fingerprints anteriores, bancos e proteção dos
artefatos privados. O inventário Linux S27 é reutilizado com saída nova S28.
[Comandos S28](../docs/development.md#benchmark-local-prospectivo--s28). A execução
recusa sobrescrever resultados; verificação/replay não executam inferência.

## S29 — decisão do modelo e gates de prontidão

S29: inventory_s29_host.py coleta inventário; prepare_s29_readiness.py registra capacidade/estado pendente; preflight_s29_model.py é probe artificial opt-in; verify_s29_readiness.py verifica offline; reopen_s29_predecessors.py reabre S20–S28 sem inferência. Nenhum script executa A/B.
[Contrato e limites S29](../docs/gpt-oss-20b-execution-and-readiness-v1.md).

## S51-B C1-v2 — análises offline e revisão Q

`s51_c1v2_offline_analysis.py` reproduz, só por leitura, as análises posteriores ao
encerramento da C1-v2. O C0 e a C1-v2 são reabertos pelos validadores canônicos
(`reopen_deterministic`, `reopen_gcp_live_resumable`), o hash lógico do corpus é
conferido e o pareamento é verificado. Não há inferência, rede, GCP, claim no ledger
nem escrita em artefato selado. Os caminhos privados são sempre argumentos; nada
privado entra no Git, e as saídas gravadas exigem destino fora do repositório ou
ignorado pelo Git. Rodar a partir da raiz do repositório, com o `.venv` do projeto:

```bash
E23="--corpus data/s51-a-v2-enriched-e23-freeze-20261107-v1 --corpus-sha256 67009260c71c8417f5ab971d4efdcc8dc6e5c8dd33df623db46cf57b9f0f7c89 --c1-batch data/s51-c1v2-rank1-20261111T2030Z-v1-batch --c1-ledger data/s51-c1v2-rank1-20261111T2030Z-v1-ledger.sqlite"
.venv/bin/python scripts/s51_c1v2_offline_analysis.py compare $E23 --c0 data/s51-protocol-a-deterministic-baseline-20261107-v1
.venv/bin/python scripts/s51_c1v2_offline_analysis.py f0 $E23
```

(Em zsh, expandir a variável com `${=E23}`.)

- `compare`: resumo JSON determinístico da [comparação pareada](../docs/s51-b-c0-c1v2-comparison-v1.md).
  Com `--rows <arquivo privado>`, grava também o detalhe por documento.
- `f0`: reconstrução das requisições com falha e dos controles, como no
  [F0](../docs/s51-b-c1-c1v2-f0-request-reconstruction-v1.md).
- `q-prepare`: gera as fichas da etapa 1 da [revisão Q](../docs/s51-b-c1-c1v2-q-review-protocol-v1.md),
  com `--protocol docs/s51-b-c1-c1v2-q-review-protocol-v1.md`, `--protocol-sha256 <sha256sum
  do arquivo commitado>`, `--output <diretório privado novo>` e, opcionalmente,
  `--include-a05`. A geração congela o protocolo.
- `q-reveal`: com `--c0` e o mesmo `--output`, sela as fichas completas da etapa 1 e
  só então gera as da etapa 2, com o contraste S32/C0.

- `judge-prepare`, `judge-check` e `judge-seal`: revisão Q automatizada pelo Claude Code
  ([protocolo](../docs/s51-b-c1-c1v2-q-judge-protocol-v1.md)). `judge-prepare` exige
  `--protocol docs/s51-b-c1-c1v2-q-judge-protocol-v1.md`, `--instructions
  docs/s51-b-c1-c1v2-q-judge-instructions-v1.md`, os SHA-256 dos dois arquivos
  commitados e `--output <diretório privado novo>`; gera os lotes com `PACKAGE.md` e
  `LAUNCH.txt`. Cada lote é avaliado num contexto novo do Claude Code (subagente que
  não herda a conversa, ou sessão nova) com o texto exato do `LAUNCH.txt`.
  `judge-check` valida as saídas sem escrever nada; `judge-seal` congela os julgamentos
  quando todos os lotes são válidos; depois disso, `judge-check` recusa julgamento
  alterado. O script não chama modelo algum.
- `judge-reveal`: com `--c0`, o mesmo `--output` e `--reveal-output <diretório privado
  novo>`, só roda depois de `require_sealed`. Revalida selo, manifesto, pacotes, saídas
  e os 32 julgamentos (e o `seal-record.json`, se existir), reabre C0 e C1-v2 pelos
  validadores canônicos, liga códigos a documentos só pelo manifesto e grava, uma
  única vez, `compiled.json`, `a05.csv`, `a06.csv`, `a08.csv`, `backlog.csv` e
  `reveal-manifest.json`. A citabilidade das omissões do A06 é conservadora
  (`POTENTIAL_MODEL_OMISSION`, `POTENTIAL_CONTRACT_LIMITATION`, `NEEDS_REVIEW`), e o
  backlog traz hipóteses `HYPOTHESIS_NOT_VERIFIED`. Concordância não é acurácia.
- `f4`: diagnóstico offline das respostas retidas pelo F3
  ([resultados](../docs/s51-b-c1-c1v2-f4-diagnosis-results-v1.md)).
  - **Argumentos:** `--diagnostic-authorization`, `--gcp-authorization`, opcionalmente
    `--campaign` (confere o executor F1) e `--q-root` (confere o selo e a revelação Q),
    e `--f4-output <diretório privado novo>`.
  - **Integridade:** reabre claims, respostas, desfechos, fechamentos de sessão e
    recibos S41; qualquer divergência recusa tudo (`F4_EVIDENCE_REJECTED`).
  - **Reparse:** reaplica o parser C1-v2 e o `failure()` sem flexibilizar regra
    nenhuma.
  - **Saída:** análise descritiva por elemento, classificação (`REPRODUZIDO`,
    `DIVERGENTE`, `PRIMEIRA_OBSERVAÇÃO`, `SEM_OBSERVAÇÃO_DIAGNÓSTICA`) e hipóteses, num
    compilado escrito uma única vez. Não chama modelo nem GCP.

Testes: `tests/test_s51_c1v2_offline_analysis.py`, sobre o lote sintético de 23
documentos das fixtures autorais. Não é infraestrutura de avaliação: não calcula
métricas supervisionadas e não substitui os relatórios.
