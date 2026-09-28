# ARIES — Monitoramento de AMR com agentes e LLMs

Base documental inicial do **Sistema de Agentes e LLMs para Monitoramento Inteligente de Notícias sobre Resistência Antimicrobiana**, TCC de Luiz Fernando de Cristo Moloni, Bacharelado em Ciência da Computação da UNIFESP, orientado pelo Prof. Marcos Gonçalves Quiles.

O sistema proposto pretende apoiar pesquisadores e gestores do **Instituto ARIES — Antimicrobial Resistance Institute of São Paulo** na triagem de notícias, publicações científicas e fontes oficiais sobre resistência antimicrobiana (AMR), considerando saúde humana, animal e ambiental (One Health / Saúde Única). O problema é o volume e a heterogeneidade de informação, que dificultam acompanhamento manual, identificação de eventos e verificação de evidências.

Neste repositório, “ARIES” identifica o contexto institucional e o projeto de software do TCC. O trabalho homônimo de Wattamwar e Akwafuo é uma referência bibliográfica; não há evidência de que este sistema seja sua implementação ou tenha vínculo com seus autores.

## Project Status

Consolidação documental: **2026-09-28**. Fonte acadêmica principal: PDF com data de capa **2026-06-17**, 13 páginas; data de revisão não informada.

| Dimensão | Situação evidenciada |
|---|---|
| Arquitetura conceitual | Documentada no TCC: camadas, agentes especializados, persistência, RAG, avaliação e visualização. |
| Componentes implementados | Nenhum componente funcional consta neste pacote. O TCC declara ausência de implementação e experimentos; não foi fornecido código posterior. |
| Artefatos existentes aqui | Documentação, decisões, questões abertas, regras para agentes e diretórios documentados. |
| Componentes planejados | Coleta, pré-processamento, classificação, extração, normalização de entidades, sumarização, priorização, validação e apresentação. |
| Decisões pendentes | Stack final, fontes do piloto, contratos, dataset de avaliação, critérios de alerta, infraestrutura e cronograma atualizado. |

Um prazo no cronograma não comprova conclusão. “Consolidado” neste pacote pode significar **decisão conceitual**, nunca implementação implícita. Consulte [fontes e convenções](docs/00-context-sources.md) e [auditoria](docs/context-audit.md).

## Objetivos

- Monitorar fontes abertas relevantes para AMR e Saúde Única.
- Classificar relevância e extrair entidades e eventos com proveniência verificável.
- Produzir resumos e candidatos a alerta priorizados, sujeitos a revisão.
- Avaliar classificação, qualidade dos resumos e utilidade dos alertas; obter feedback de especialistas quando possível.
- Preservar a ligação entre objetivos acadêmicos, requisitos, decisões e futura implementação.

## Funcionamento conceitual

Coletores especializados alimentam o pré-processamento. A análise classifica relevância, extrai e normaliza entidades/eventos, resume o conteúdo e propõe prioridade. Validação/revisão antecede a liberação de notificações. Persistência acompanha todo o fluxo; RAG pode fornecer contexto recuperável às tarefas de análise. O scheduler coordena execuções e reprocessamentos. A topologia de processos, workers e filas permanece aberta.

Uma notícia é evidência de que uma informação foi publicada; não confirma, por si, um surto. Uma saída de LLM é resultado computacional a verificar, não fato científico.

## Stack preliminar

**Nenhuma tecnologia de implementação foi formalmente selecionada.** O TCC prioriza alternativas; versões e contratos ainda são TBD.

| Categoria | Alternativas documentadas | Status |
|---|---|---|
| Linguagem | Python é uma proposta desta consolidação, compatível com o ecossistema considerado | Candidate |
| Coleta | RSS, NewsAPI, PubMed API, Europe PMC e scraping controlado | Candidate |
| Orquestração de agentes | LangChain/LangGraph ou CrewAI | Candidate |
| LLM | Llama 3 ou equivalente | Candidate |
| PLN biomédico | BioBERT ou SciBERT; spaCy/scispaCy | Candidate |
| Embeddings / integração | Sentence Transformers; Hugging Face Transformers | Candidate |
| Persistência principal | MongoDB ou PostgreSQL | Open |
| Busca vetorial | FAISS para arquitetura mínima | Candidate |
| API interna, fila, cloud e deployment | TBD | Open |

Motivações, limites e alternativas estão em [technology-stack.md](docs/technology-stack.md). FAISS é uma biblioteca de busca vetorial, não uma decisão por um banco completo de produção.

## Organização

| Local | Uso |
|---|---|
| [AGENTS.md](AGENTS.md) | Instruções operacionais para Codex e outros agentes de programação. |
| [ARCHITECTURE.md](ARCHITECTURE.md) | Visão arquitetural, diagramas, fronteiras e fluxo. |
| [CONTRIBUTING.md](CONTRIBUTING.md) | Como trabalhar, validar e documentar mudanças. |
| [docs/01-project-overview.md](docs/01-project-overview.md) | Escopo, objetivos acadêmicos e mapa da documentação. |
| [src/README.md](src/README.md) | Mapa proposto de módulos; nenhum módulo implementado. |
| [tests/README.md](tests/README.md) | Estratégia dos futuros testes. |
| [scripts/README.md](scripts/README.md) | Lugar reservado para automações futuras. |
| [config/README.md](config/README.md) | Política de configuração; contratos pendentes. |
| [data/README.md](data/README.md) | Proveniência, dados locais e fixtures. |
| [notebooks/README.md](notebooks/README.md) | Experimentos futuros e reprodutibilidade. |

## Como iniciar o desenvolvimento

1. Leia `AGENTS.md`, `ARCHITECTURE.md` e os registros de decisão aplicáveis.
2. Consulte o [roadmap](docs/14-roadmap.md), os [requisitos](docs/03-requirements.md) e as [questões abertas](docs/open-questions.md).
3. Comece por **P1-01: contrato do piloto e ambiente mínimo**, após resolver somente suas dependências. Não instale todas as tecnologias candidatas.
4. Ao implementar, registre stack/versões, comandos de instalação, execução e teste, contratos e resultados no mesmo conjunto de alterações.

**Não há comando de execução, instalação ou teste do sistema nesta versão.** Não há manifesto de dependências, CLI, API, migrations ou containers. `.env.example` é somente uma proposta comentada.

Exemplo de instrução futura ao Codex:

```text
Leia AGENTS.md, README.md e ARCHITECTURE.md. Consulte P4-01 em
docs/14-roadmap.md e FR-003 em docs/03-requirements.md. Verifique as
dependências do agente de classificação e execute o próximo item aberto
que estiver pronto. Não trate componentes conceituais como existentes.
```

## Documentação detalhada

O índice completo está em [01-project-overview.md](docs/01-project-overview.md). Consulte especialmente [fontes](docs/04-data-sources.md), [agentes](docs/05-agent-system.md), [avaliação](docs/10-evaluation.md), [rastreabilidade](docs/traceability.md) e [referências](docs/references.md).

Esta é a base inicial solicitada para o repositório; não representa homologação institucional ou aprovação acadêmica que não esteja registrada nas fontes.
