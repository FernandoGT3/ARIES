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
