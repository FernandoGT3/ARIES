# Scripts de desenvolvimento

`python scripts/check_links.py` valida destinos e âncoras dos links Markdown locais
em arquivos versionados e não ignorados pelo Git, sem rede. Retorna 1 ao encontrar
problemas. Incluído no CI; não verifica URLs externas nem referências bibliográficas.

A ingestão live usa a CLI explícita, descrita em [development.md](../docs/development.md).
Não há scheduler, indexação ou experimento automático. Código da aplicação permanece
em src; scripts não devem embutir credenciais nem iniciar coleta implicitamente.
