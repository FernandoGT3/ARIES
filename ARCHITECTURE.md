# ARIES Architecture

## Architecture Overview

**Estado: arquitetura conceitual; nenhum componente funcional implementado neste pacote.** Base: S1, pp.6–11, incluindo Figura 1; convenções em [00-context-sources.md](docs/00-context-sources.md).

O sistema é composto por agentes lógicos especializados, organizados em coleta, pré-processamento, inteligência/análise, persistência/comunicação, avaliação/feedback e alertas/visualização. Um componente de orquestração agenda coleta, dispara etapas e permite reprocessamentos. A arquitetura considera RAG como apoio à análise textual e à ligação entre respostas e evidências.

“Multiagente” descreve a divisão de responsabilidades. Número de processos, workers, serviços, modelos e máquinas não está definido. A implementação mínima pode executar módulos no mesmo processo; essa é uma proposta de simplificação, não escolha formal.

## Architectural Goals

| Objetivo | Base e implicação |
|---|---|
| Modularidade e evolução | S1, pp.7,10: substituir/testar componentes separadamente. |
| Rastreabilidade e justificabilidade | S1, pp.7,11: ligar alerta à fonte, trecho, entidades e critérios. |
| Escalabilidade incremental | S1, pp.9–11: começar com arquitetura mínima; expandir mediante necessidade. |
| Auditabilidade | S1, Figura 1 e p.11: preservar análises e histórico de notificações. |
| Reprodutibilidade | Detalhamento proposto para viabilizar AO-05: versionar dados, configuração e modelos. |
| Desacoplamento e independência de fornecedores | Proposta desta consolidação: contratos de domínio separados de SDKs e mecanismos de transporte. |

Não foram definidos throughput, latência, disponibilidade, orçamento ou escala de produção.

## System Layers

Diagrama de relações conceituais. A seta tracejada representa persistência/recuperação; não implica serviço implantado. A ordem entre tarefas individuais está em Data Flow e em [06-data-pipeline.md](docs/06-data-pipeline.md).

```mermaid
flowchart TD
    S["Notícias, ciência e fontes oficiais"] --> C["Coletores especializados"]
    O["Orquestração"] --> C
    C --> P["Pré-processamento"]
    C -.-> D["Documentos, metadados e histórico"]
    P --> A["Classificação, extração e normalização"]
    A --> U["Sumarização e prioridade candidata"]
    U --> V["Validação e revisão"]
    V --> N["Alertas e visualização"]
    V --> F["Feedback e pedido de reprocessamento"]
    F --> O
    P -.-> D
    A -.-> D
    V -.-> D
    N -.-> D
    D -.-> R["Índice vetorial e recuperação"]
    R -.-> A
    R -.-> U
```

| Camada | Fronteira |
|---|---|
| Data Sources | Sistemas externos e documentos com condições próprias de acesso e uso. |
| Collection | Obtém conteúdo/metadados e registra proveniência; não decide veracidade epidemiológica. |
| Preprocessing | Limpa, deduplica, traduz quando necessário e padroniza texto, preservando original. |
| AI / NLP Analysis | Classifica relevância; extrai, normaliza e resume; propõe prioridade. |
| Validation | Confere formato, evidências e conteúdo; mantém revisão humana, especialmente para maior prioridade. |
| Persistence / Communication | Preserva documentos, resultados, versões, histórico e estado das tarefas. Mecanismos físicos abertos. |
| Alerting / Visualization | Apresenta evidência e estado de validação; controla publicação/notificação conforme política futura. |
| Orchestration / Feedback | Controla periodicidade, dependências, falhas e reprocessamento; não decide fatos científicos. |

## Components

Os agentes A01–A11 estão presentes conceitualmente em S1, pp.7–8. IDs e contratos são organização proposta nesta base. **Todos estão Planned**, sem interface implementada. A especificação individual completa, incluindo dependências, falhas, validação e tecnologias possíveis, está em [05-agent-system.md](docs/05-agent-system.md).

| ID / componente | Responsabilidade | Entrada → saída | Relação principal |
|---|---|---|---|
| A01 Coletor de notícias | Capturar notícias e metadados de origem | Fonte/consulta → documento bruto | A04; persistência |
| A02 Coletor científico | Capturar registros científicos e conteúdo permitido | Fonte/consulta → registro/documento | A04; deduplicação bibliográfica |
| A03 Coletor oficial | Capturar boletins e publicações institucionais | Fonte/consulta → documento oficial | A04; preservação de versões |
| A04 Pré-processamento | Limpar, padronizar, deduplicar e tratar idioma | Documento bruto → versão preparada | A05; texto original preservado |
| A05 Classificação | Identificar pertinência ao recorte AMR/One Health | Texto preparado → classificação/evidência | A06 ou revisão/arquivo |
| A06 Extração | Extrair entidades, relações e eventos candidatos | Texto relevante → menções/eventos | A07; não confirma eventos |
| A07 Normalização de entidades | Resolver variantes com evidência e incerteza | Menções → conceitos candidatos | A08; vocabulário TBD |
| A08 Sumarização | Resumir sem perder qualificadores | Documento/análises → resumo com suporte | A09; A10 |
| A09 Priorização | Ordenar candidatos por critérios documentados | Evidências/resumo → prioridade justificada | A10; pesos TBD |
| A10 Validação/Revisão | Verificar e permitir decisão humana | Análises/candidato → validação/feedback | A11 ou reprocessamento |
| A11 Notificação/Visualização | Apresentar resultados elegíveis e histórico | Resultado validado/política → apresentação/envio | Pesquisadores/gestores; auditoria |

| Serviço transversal | Responsabilidade | Dependências e falhas esperadas | Estado |
|---|---|---|---|
| Orquestrador | Agendamento, dependências e controle de tarefas | Configuração, estado; atraso, tarefa duplicada ou interrompida | Conceitual; scheduler/framework TBD |
| Persistência | Identidade, versões, análises e auditoria | Acesso e contrato; escrita parcial, conflito e indisponibilidade | Conceitual; MongoDB/PostgreSQL abertos |
| Recuperação/RAG | Encontrar contexto rastreável para análise | Corpus permitido, embeddings e metadados; ausência, evidência obsoleta ou irrelevante | Conceitual; FAISS candidato |
| Avaliação | Comparar resultados com referência humana e baselines | Corpus/rotulagem/método; vazamento, cobertura insuficiente | Planejada; protocolo detalhado proposto |

As regras de negócio compartilhadas são: preservar origem; não confundir falha com negativo; não promover hipótese a fato; separar prioridade, confiança e validação; manter histórico de reprocessamento.

## Data Flow

1. Configurar uma fonte habilitada e o recorte de busca. Descoberta/gestão do catálogo é um detalhamento operacional proposto.
2. Coletar conteúdo e metadados. Registrar a ocorrência da coleta e, quando permitido, conteúdo bruto imutável. Armazenamento bruto explícito é uma proposta para realizar a rastreabilidade exigida por S1.
3. Identificar repetição/atualização, limpar e padronizar. Detectar idioma e traduzir apenas quando necessário, vinculando a transformação ao original.
4. Classificar relevância. Um item não pertinente conserva seu registro; um resultado incerto/falha não deve ser descartado como negativo.
5. Extrair entidades e eventos candidatos e normalizar conceitos. Enriquecimento por contexto não pode alterar silenciosamente o que a fonte afirma.
6. Gerar resumo e prioridade candidata. S1 considera fonte, geolocalização, patógeno e potencial impacto One Health, sem fórmula ou limiar definidos.
7. Validar conteúdo e evidências. No fluxo principal da Figura 1, a priorização antecede a validação; este pacote preserva essa ordem. Checagens automáticas locais podem ocorrer em qualquer etapa.
8. Persistir decisão, evidências e estado antes de notificar. A implementação de atomicidade e idempotência é TBD.
9. Exibir ou notificar conforme política elegível; registrar entrega e feedback. Reprocessar com nova versão de análise quando necessário.

```mermaid
flowchart TD
    D["Documento preparado"] --> C{"Classificação utilizável?"}
    C -->|"Não pertinente"| A["Registro preservado"]
    C -->|"Incerta ou inválida"| R["Revisão ou nova tentativa"]
    C -->|"Pertinente"| X["Extração e normalização"]
    X --> S["Resumo e prioridade candidata"]
    S --> V{"Validação"}
    V -->|"Corrigir"| R
    V -->|"Não elegível"| A
    V -->|"Elegível"| N["Persistir decisão e apresentar"]
    R --> C
```

Esse segundo diagrama detalha estados propostos; não define a taxonomia final de rótulos nem os critérios humanos de elegibilidade. Retries limitados e correção sem nova inferência também são possíveis.

## Persistence

O texto do TCC prioriza **MongoDB ou PostgreSQL**. A Figura 1 nomeia um banco relacional. Isso não estabelece escolha final nem necessidade de usar ambos. Separar modelo lógico de tecnologia física resolve a leitura sem ocultar a divergência; ver ADR-005/OQ-003.

- **Documentos:** conteúdo original permitido, metadados e versões. Local físico, política de retenção e armazenamento de objetos: TBD.
- **Dados estruturados:** fontes, menções, eventos candidatos, análises, resumos, validações, alertas e execuções.
- **Vetores:** projeção derivada do corpus; FAISS é candidato para índice mínimo. Não substitui identidade, documentos, auditoria ou backup.
- **Histórico:** versões de conteúdo e processamento; modelos/prompts usados; evidências e estado das notificações.

O [modelo conceitual](docs/09-data-model.md) é proposta. Não há schema físico, migrations, escolha de transações ou garantia de consistência implementada.

## Orchestration

O scheduler é parte conceitual de S1. LangChain/LangGraph e CrewAI foram considerados para coordenação de agentes; não equivalem automaticamente ao scheduler de coleta, a uma fila durável ou ao transporte entre processos.

Workers, comunicação assíncrona, retries, controle de dependências e reprocessamento são necessidades a projetar. A Figura 1 inclui uma fila de mensagens; a discussão p.11 admite filas distribuídas como evolução. **Não há exigência consolidada de broker distribuído no primeiro piloto.**

Contrato operacional proposto: cada tarefa identifica documento/versão, etapa e configuração; mantém estado e tentativas; retries são limitados, diferenciam falhas transitórias e respeitam a fonte. A escrita repetida da mesma operação não deve multiplicar documentos ou notificações. Transporte, agendamento, backoff, timeout e estratégia de coordenação são TBD. “At least once” e “exactly once” não são garantias existentes.

## LLM Layer

LLMs são candidatos para classificação, extração, sumarização e apoio à priorização/revisão. Regras, parsers, dicionários e modelos discriminativos podem atender tarefas determinísticas ou servir de baseline. BioBERT e SciBERT são modelos de representação/encoders com tarefas específicas; não devem ser tratados como chatbots generativos prontos.

Separe adaptador de modelo, prompt versionado, schema de saída, validação e lógica de domínio. Uma revisão por outro LLM não substitui validação humana nem elimina alucinações. RAG fornece contexto citável quando necessário; as [estratégias de LLM](docs/07-llm-strategy.md) e [RAG](docs/08-rag-strategy.md) detalham propostas e experimentos.

## External Integrations

S1 prioriza RSS, NewsAPI, PubMed API, Europe PMC e scraping controlado quando necessário, e lista outras fontes relevantes. [04-data-sources.md](docs/04-data-sources.md) é o catálogo canônico. Endpoints não especificados, autenticação, limites, permissões e periodicidade estão TBD. Nenhuma integração foi testada neste pacote.

Uma organização citada não equivale a API disponível. RSS é mecanismo de acesso, não origem editorial. Informações de uma mesma publicação em múltiplos agregadores conservam uma ligação de procedência, sem multiplicar evidência independente.

## Deployment

Ambiente local, containers e cloud são alternativas a decidir, detalhadas em [13-deployment.md](docs/13-deployment.md). Nenhum provedor, GPU, sistema operacional, API web ou canal de notificação foi escolhido. Experiência profissional do autor em GCP não é evidência de escolha para este projeto.

## Future Architecture

O primeiro protótipo deve permitir validar o caminho coleta → preparação → classificação → extração, acrescentando persistência e evidência desde o início. Sumarização, prioridade, RAG, revisão e visualização entram incrementalmente, como em S1, pp.11–12.

Evoluções possíveis: corpus maior, múltiplos idiomas, índice vetorial com recursos operacionais adicionais, filas distribuídas, processamento concorrente, interfaces e acesso multiusuário. QLoRA, reranking e busca híbrida são alternativas a estudar; não compromissos do piloto. A escala futura depende da avaliação e de necessidade demonstrada. Consulte [roadmap](docs/14-roadmap.md) e [ADRs](docs/15-decisions.md).
