# Stack tecnológica — implementação local e arquitetura-alvo

Base tecnológica: **S8**, conclusão de P1-01 em 2026-09-28; especializações
posteriores S9–S29 identificadas abaixo.
Histórico acadêmico: S1 e ADR-001–014. Não atribuir decisões de S8 ao TCC I.
A escolha tecnológica e o estado de implementação são eixos separados.

## Vocabulário de status tecnológico

| Status | Significado |
|---|---|
| CONFIRMED | Decisão arquitetural estabelecida; não implica que toda capacidade esteja implementada. |
| LOCAL/DEV | Tecnologia empregada apenas no desenvolvimento/protótipo incremental local. |
| TARGET | Tecnologia planejada para a arquitetura-alvo; implementação em milestone próprio. |
| TARGET-PROTOTYPE | Escolha para uma capacidade do protótipo, sem definir produção. |
| TARGET-CANDIDATE | Candidato preferencial, sujeito a validação prática antes de confirmação. |
| OPEN | Escolha ainda não tomada. |
| OPTIONAL | Capacidade não necessária ao funcionamento central. |
| ALTERNATIVE | Alternativa registrada à tecnologia preferencial. |

`Implemented`, `Planned` e `COMPLETED` descrevem evidência de entrega, não status
tecnológico. Os termos históricos Selected/Candidate/Open nos registros S1–S7
não prevalecem sobre esta tabela. CONFIRMED nunca é sinônimo de instalado.

## Decisões atuais

S42-M/ADR-045 especializa LangGraph e FAISS apenas na extensão offline.
`langchain-core` e LangSmith são transitivas fixadas. S43-M passa a consumir
SystemMessage/HumanMessage e RunnableLambda em agentes com transporte SIMULATED;
não significa inferência LLM real ou observabilidade remota. Core continua stdlib.
[Contrato contextual](contextual-multiagent-offline-v1.md).

**Frontend S39-UI / ADR-042:** React, TypeScript, Vite, Tailwind, Router, TanStack
Query, Lucide, Radix Dialog e Zod CONFIRMED para a fundação de apresentação.
Node/npm LOCAL/DEV para build/testes; não altera runtime Python stdlib. Versões
exatas e justificativas em [frontend/README](../frontend/README.md). Hospedagem
integrada/auth/deploy OPEN; frameworks de agentes e demais candidatos não mudam.

| Role | Technology | Status | Implemented Now? |
|---|---|---|---|
| Core/domain | Python 3.12 | CONFIRMED | Sim: contratos próprios, CLI, port e adapter local. |
| Ambiente/testes | venv/pip, pytest preservando unittest | LOCAL/DEV | Sim; dependências de engenharia fixadas, core Python somente biblioteca padrão. |
| Qualidade/CI | Ruff, mypy, GitHub Actions | CONFIRMED por S9 | Checks locais passam, workflow configurado; CI remoto P2-02 VERIFIED para e75126a e P3-01 VERIFIED para 61d6349 (estado final documental; implementação 3fd4f31); engineering foundation P4 VERIFIED para 46e1f66, sem conclusão científica (development.md). |
| LLM integration | LangChain | TARGET-CANDIDATE; langchain-core usado em S43-M | Mensagens/adapter SIMULATED; integração de modelo real pendente. |
| Embeddings/RAG integration | LangChain quando útil | TARGET-CANDIDATE | Não. |
| Multi-agent orchestration | LangGraph | CONFIRMED S42-M/ADR-045 | Sim, grafo funcional offline in-process; sem LLM. |
| AI observability | LangSmith | OPTIONAL / OPEN | Dependência transitiva S42-M; tracing explicitamente desativado. |
| Alternative framework | CrewAI | ALTERNATIVE | Não. |
| Prototype vector search | FAISS | CONFIRMED S42-M / LOCAL/DEV | Sim, recuperação lexical autoral; sem embeddings externos ou geração RAG. |
| Local structured persistence | SQLite / sqlite3 | LOCAL/DEV | Sim: DocumentRepository (ARIE/1) e PreparedDocumentRepository (ARIP/1), arquivos locais separados. |
| Target structured persistence | PostgreSQL | TARGET | Não. |
| Executor machine-only | Port Python próprio local/self-hosted, sem fallback | CONFIRMED por S26/ADR-034 | Contratos S26 e adapter CPU técnico S27; plano concreto e preflight local. |
| Runtime local de inferência técnica | llama.cpp b11429 CPU / bubblewrap 0.9.0 | LOCAL/DEV por S27 | Sim, preflight S27 e driver de benchmark S28 isolados. |
| Modelo LLM/provider vencedor | A decidir por benchmark; SmolLM2-1.7B/Qwen2.5-1.5B candidatos | OPEN / candidatos LOCAL/DEV | Dois GGUF Q4_K_M provisionados; nenhum vencedor ou passe real. |
| Modelo NLP/NER | A decidir; BioBERT/SciBERT/spaCy/scispaCy no histórico | OPEN | Não. |
| Modelo de embeddings | A decidir; Sentence Transformers/Transformers no histórico | OPEN | Não. |
| Banco vetorial de produção | A decidir | OPEN | Não; FAISS não fecha produção. |
| Fila distribuída, scheduler, cloud/deploy | A decidir quando necessário | OPEN | Não. |
| API consultiva local / frontend | HTTP stdlib S38 / React + TypeScript S39 | CONFIRMED; operação LOCAL/DEV | Consulta e dashboard implementados; deploy/auth OPEN. Notificações não implementadas. |
| Packaging instalável | A decidir quando necessário | OPEN | Não; execução pelo checkout. |
| Raw/Object storage | A decidir | OPEN | Não; SQLite preserva somente snapshots canônicos locais. |
| Adaptação QLoRA | Possibilidade futura | OPTIONAL / OPEN | Não. |

## Responsabilidades e substituição

LangChain e LangGraph são complementares: o primeiro é candidato a adaptar
modelos, structured outputs, prompts, providers, embeddings e retrievers; o segundo
coordena workflow, estado, transições, reprocessamento e human-in-the-loop.
A confirmação prática de ambos continua aberta. CrewAI permanece alternativa.
O core não usa tipos de nenhum desses frameworks.

SQLite é um adapter local substituível pelo futuro adapter PostgreSQL através de
DocumentRepository e PreparedDocumentRepository. PostgreSQL destina-se a documentos/metadados, resultados,
entidades/eventos, alertas, execuções e histórico conforme os milestones. FAISS
é um índice derivado de vetores para similaridade/recuperação; não substitui essas
responsabilidades, identidade ou auditoria. EmbeddingProvider/VectorStore são
fronteiras conceituais, sem interfaces Python vazias em P1-01.

MongoDB continua documentado como alternativa histórica de S1/ADR-005, não é o alvo
atual. APIs/feeds continuam específicos por collector. PubMed é apenas a primeira
fatia de P2-01; a arquitetura contempla ciência, notícias, fontes oficiais e vigilância.

## Evolução e versões

Introduzir adapters/frameworks apenas quando houver uso e teste concretos, com
versões/dependências reproduzíveis e critérios de qualidade/custo. Não há APIs de
framework homologadas nesta fase. Ver [ADR-015](15-decisions.md#adr-015--dois-horizontes-e-fronteiras-tecnológicas),
[arquitetura](../ARCHITECTURE.md), [ambiente](development.md) e [roadmap](14-roadmap.md).

S9/ADR-017/018 acrescenta baseline de engenharia e cliente PubMed em urllib/ElementTree. Não altera status dos frameworks/modelos/bancos-alvo; runtime sem biblioteca HTTP externa.

S11/ADR-020 acrescenta preparação determinística e persistência de derivados locais,
com stdlib e sem dependência nova. Todos os status tecnológicos acima permanecem.

S26 decide política/arquitetura do executor, não tecnologia concreta: OQ-002 PARTIALLY
RESOLVED. [Procedimento prospectivo](machine-executor-and-model-selection-v1.md)
precede benchmark e escolha de modelo/runtime/quantização. LangChain/LangGraph e
demais tecnologias candidatas mantêm seus estados. Nenhuma dependência instalada.

## S27 — runtime local de engenharia

S27/ADR-035 especializa LOCAL/DEV: **llama.cpp b11429 CPU**, bubblewrap 0.9.0
existente e dois GGUF Q4_K_M oficiais provisionados. Modelos **CANDIDATES /
PREFLIGHTED**, nunca vencedor confirmado. Sem dependência Python nova: core stdlib
e requirements-dev intactos. Pesos/runtime/evidências privados e ignorados.
[Versões e limites](machine-executor-candidate-provisioning-v1.md). LangChain/LangGraph,
bancos, embeddings e demais tecnologias mantêm seus estados.

## S28 — driver de benchmark

[ADR-036](machine-model-benchmark-and-selection-v1.md): mesmo runtime/quantização
LOCAL/DEV S27, driver Python stdlib próprio e verificador independente. Nenhuma
dependência nova, provider remoto, framework de agentes ou modelo principal confirmado
pela mera execução. Hardware/VRAM/custos incompletos permanecem explícitos.

## S29 — decisão do modelo e gates de prontidão

gpt-oss-20b CONFIRMED como modelo inicial por decisão do coordenador; operacionalização ainda PENDING. llama.cpp b11429 CPU LOCAL/DEV reutilizado, compatibilidade documentada; geração gpt-oss não validada. GGUF ggml-org MXFP4 é conversão, não artefato OpenAI oficial. VM privada permitida, provider/região OPEN. Runtime Python continua stdlib.
[Contrato e limites S29](gpt-oss-20b-execution-and-readiness-v1.md).
