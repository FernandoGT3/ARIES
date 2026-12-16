# Contribuição

## Ponto de partida

Leia [AGENTS.md](AGENTS.md), [arquitetura](ARCHITECTURE.md), [fontes do contexto](docs/00-context-sources.md) e [roadmap](docs/14-roadmap.md). Foundation inclui port/repositório SQLite LOCAL/DEV e testes offline; pipeline de vigilância e tecnologias-alvo ainda não estão implementados.

## Fluxo de uma mudança

1. Registre problema, requisito, item do roadmap e resultado esperado.
2. Confira o estado real dos arquivos e decisões abertas. Preserve alterações existentes.
3. Explique escolha nova relevante em [ADR](docs/15-decisions.md), com origem e alternativas.
4. Implemente somente o incremento autorizado; documente contratos e configuração.
5. Valide comportamento e domínio com testes proporcionais, conforme [tests/README.md](tests/README.md).
6. Atualize documentação, rastreabilidade e changelog no mesmo conjunto de alterações.

## Ambiente

Python 3.12.x, venv/pip, Ruff, mypy e pytest preservando unittest (S9/ADR-017). Runtime sem terceiros; ferramentas fixadas em requirements-dev.txt. Execute os checks de [development.md](docs/development.md), iguais ao workflow GitHub Actions. Suíte padrão bloqueia rede; smoke PubMed é manual e separado. Packaging e infraestrutura continuam abertos.

## Dados e experimentos

Use somente fontes e dados cujo acesso/uso tenham sido conferidos. Mantenha originais, versões e procedência; exclua dados sensíveis de fixtures e logs. Uma nova fonte precisa da ficha em [04-data-sources.md](docs/04-data-sources.md) e de critérios de teste. Um experimento precisa de objetivo, conjunto de avaliação, baseline, versões e resultados verificáveis; não misture ajuste e teste final.

## Checklist da revisão

- Problema e comportamento resultante claros; requisito e fase identificados.
- Mudança compatível com arquitetura ou ADR explicitando sua evolução.
- Proveniência, incerteza, campos ausentes e falhas preservados.
- Testes/comandos realmente executados e limitações informados.
- Sem credenciais, corpus bruto privado, resultados inventados ou dependências não registradas.
- Documentação, exemplos e links consistentes com o que existe.

O código é distribuído sob Apache-2.0 e a documentação sob CC BY 4.0 (ver [README](README.md#licença)). Não há convenção de branches, template de PR ou responsáveis por aprovação formal definidos. Essas decisões constam nas questões abertas; não são obstáculos para revisão local autorizada.
