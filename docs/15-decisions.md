# Decisões arquiteturais — ADR

Registros criados em **2026-09-28**. A data abaixo é a do registro documental; não atribui retroativamente uma aprovação formal às discussões de junho. `Established concept` significa apoio explícito no TCC; ADR-001–013 preservam o contexto da consolidação; ADR-014 registra a primeira fundação sob S7. S8 atualiza ADR-004/005/006/008 e acrescenta ADR-015/016, com histórico explícito e status tecnológicos conforme technology-stack.md.

## ADR-001 — Foco em AMR e Saúde Única

**Status:** Established concept.

**Date:** 2026-09-28 (registro; data original de decisão formal, quando aplicável: TBD).

**Context:** Monitoramento manual de fontes heterogêneas é insuficiente no contexto apresentado.

**Decision:** Estruturar protótipo para fontes abertas, AMR/One Health e apoio a pesquisadores/gestores.

**Alternatives:** Escopo mais amplo de doenças não foi escolhido como objetivo principal.

**Consequences:** Recorte do piloto precisa ser delimitado; não implica diagnóstico ou prescrição.

**References:** S1 pp.2–5; AO-01 a AO-05; OQ-011.

## ADR-002 — Separar TCC I conceitual da implementação

**Status:** Established concept.

**Date:** 2026-09-28 (registro; data original de decisão formal, quando aplicável: TBD).

**Context:** Resultados preliminares não contêm código ou experimentos.

**Decision:** Registrar a etapa como definição conceitual/metodológica; execução e avaliação são continuidade.

**Alternatives:** Tratar resultados esperados como executados foi explicitamente excluído.

**Consequences:** Nenhum módulo recebe status Implemented sem evidência; cronograma não prova execução.

**References:** S1 pp.6,11; S2/S3; RR-002; OQ-019.

## ADR-003 — Agentes especializados em camadas

**Status:** Established concept.

**Date:** 2026-09-28 (registro; data original de decisão formal, quando aplicável: TBD).

**Context:** Coleta, análise e apresentação têm responsabilidades diferentes.

**Decision:** Preservar onze agentes lógicos, incluindo normalização, mais serviços transversais de persistência/orquestração/RAG.

**Alternatives:** Granularidade de processos e frameworks permanece aberta.

**Consequences:** Permite evolução incremental; não exige microserviços ou um LLM por agente.

**References:** S1 pp.7–10; FR-001 a FR-012; OQ-004.

## ADR-004 — Fontes do primeiro piloto

**Status:** CONFIRMED para a sequência multi-fonte por S8; collectors Planned.

**Date:** 2026-09-28; atualização S8 na mesma data.

**Context / histórico:** S1 priorizou fontes sem fixar piloto; na consolidação S6
e em S7 a escolha ficou Proposed. S8 define PubMed como primeira fatia vertical,
sem autorizar acesso real em Foundation.

**Decision:** P2-01 implementará primeiro PubMed (SRC-003; source_id futuro `pubmed`,
external_id PMID quando realmente fornecido). P2-02 validará segunda categoria,
preferencialmente RSS ou fonte oficial. PubMed não é o centro do domínio.
Coletores científicos, jornalísticos, oficiais e de vigilância convergem para
RawDocument próprio do ARIES.

**Collector boundary (contrato conceitual):** `collect(request) -> Iterable[RawDocument]`.
Request incluirá fonte habilitada, consulta/recorte e limites definidos em P2;
configuração, cursor, paginação, parsing, proveniência e falhas da fonte pertencem
ao collector. Um iterador vazio significa coleta bem-sucedida sem itens, não falha.
Falha deve ser explícita; o consumidor preservará itens já salvos e registrará a
tentativa. Classificação, extração, RAG, resumos e alertas ficam fora do collector.
A aplicação encaminha RawDocument ao repository; o collector não chama sqlite3.
Não criar interface Python até haver consumidor/conector concreto em P2-01.

**Alternatives:** Europe PMC/SciELO, RSS/NewsAPI, WHO/PAHO/ECDC/ANVISA e ProMED
permanecem no catálogo, com acesso/termos a verificar. Matching cross-source é futuro.

**Consequences:** A seleção da primeira fonte está encerrada; consulta, janela,
idioma/geografia e condições de uso são pré-condições operacionais de P2-01
(OQ-011/OQ-013 no registro S8; uso/retenção separados em OQ-021 por S10), sem impedir Foundation. Fixture atual é sintética, sem payload PubMed.

**References:** S1 pp.6–7; S8; FR-001; NFR-001/010; AO-02/AO-03; OQ-001.

## ADR-005 — Persistência principal

**Status:** SQLite LOCAL/DEV (Implemented); PostgreSQL TARGET (Planned), por S8.

**Date:** 2026-09-28; atualização S8 na mesma data.

**Context / histórico:** Figura de S1 indicava banco relacional; texto mantinha
MongoDB/PostgreSQL. S6/S7 deixaram a decisão Open. S8 escolhe PostgreSQL para o alvo
e SQLite exclusivamente para desenvolvimento/testes do protótipo incremental.

**Decision:** Aplicação usa DocumentRepository próprio do ARIES. SQLite implementa
contrato e schema locais de documentos, versões e coletas, sem ORM. PostgreSQL
terá adapter futuro no P6-01. Core/modelos não importam bancos/frameworks.

**Alternatives:** MongoDB preservado como alternativa histórica, sem ser decisão
atual. Não instalar PostgreSQL nem introduzir ORM para concluir Foundation.

**Consequences:** SQLite não é banco definitivo. FAISS cuida de similaridade
vetorial do protótipo e não substitui persistência estruturada. Schema local,
idempotência e falhas estão em ADR-016; schema/migrações PostgreSQL, análises,
retenção e backup dependem dos milestones futuros.

**References:** S1 p.8; S8; ADR-015/016; FR-010; NFR-003/010; OQ-003/OQ-020.

## ADR-006 — RAG como apoio rastreável à análise

**Status:** Established concept; FAISS TARGET-PROTOTYPE, LangChain TARGET-CANDIDATE;
implementação de RAG Planned.

**Date:** 2026-09-28; atualização S8.

**Context / histórico:** S1 incorpora recuperação/embeddings e prioriza FAISS.
S6/S7 mantiveram backend candidato. S8 escolhe FAISS para a busca do protótipo,
sem selecionar embedding ou banco vetorial de produção.

**Decision:** Manter RAG como apoio rastreável, ativado por tarefa/avaliação.
Fluxo futuro: documento → chunking → EmbeddingProvider → VectorStore (adapter FAISS)
→ retrieval/contexto → LLM → resultado com suporte. LangChain será avaliado para
integração quando útil; o domínio mantém seus próprios modelos.

**Alternatives:** Baselines sem RAG; outras soluções de produção OPEN.

**Consequences:** Nenhuma interface vetorial vazia, corpus, embedding, índice ou
framework instalado em P1-01. FAISS não substitui PostgreSQL. Corpus/recuperação
precisam ser auditáveis; RAG não garante verdade nem bloqueia classificação inicial.

**References:** S1 pp.4,7–9,11; S8; ADR-015; FR-011; OQ-005.

## ADR-007 — Modelos e adaptação

**Status:** Open.

**Date:** 2026-09-28 (registro; data original de decisão formal, quando aplicável: TBD).

**Context:** Existem candidatos generalistas e especializados, sem experimento comparativo.

**Decision:** LLM/variante/provedor TBD. QLoRA permanece possibilidade futura, não requisito de início.

**Alternatives:** Llama 3 ou equivalente; BioBERT/SciBERT para tarefas compatíveis; baselines tradicionais.

**Consequences:** Seleção depende de qualidade, idiomas, licença, custo e recursos.

**References:** S1 pp.3,8; S2; OQ-002/OQ-007.

## ADR-008 — Orquestração e fila

**Status:** LangGraph TARGET-CANDIDATE; CrewAI ALTERNATIVE; fila/scheduler OPEN.

**Date:** 2026-09-28; atualização S8.

**Context / histórico:** S1/S6/S7 consideravam frameworks e fila sem seleção. S8
indica LangGraph como candidato preferencial, ainda sujeito a validação prática.

**Decision:** Execução local simples in-process em Foundation. LangGraph é candidato
a workflows stateful, transições, reprocessamento e human-in-the-loop. LangChain
é candidato a integração LLM/RAG, não alternativa mutuamente exclusiva. Core e
contratos permanecem independentes de ambos.

**Alternatives:** CrewAI preservado como ALTERNATIVE; não implementado e não reaberto
como escolha competitiva obrigatória a cada milestone. Broker distribuído permanece OPEN.

**Consequences:** Não instalar frameworks, filas ou scheduler nesta tarefa.
Tentativas locais registram falhas; não existe motor de retries ou grafo implementado.
LangSmith é OPTIONAL / OPEN para observabilidade avançada de IA (ADR-015).

**References:** S1 pp.7–8,10–11; S8; FR-012; OQ-004.

## ADR-009 — Rastreabilidade e revisão de alertas

**Status:** Established concept; policy Open.

**Date:** 2026-09-28 (registro; data original de decisão formal, quando aplicável: TBD).

**Context:** Saídas incorretas de IA são relevantes no domínio de saúde pública.

**Decision:** Conservar fonte/trecho/entidades/critérios; manter revisão humana, sobretudo para alertas de maior prioridade. Fluxo final segue prioridade candidata → validação → notificação.

**Alternatives:** Checagens automáticas e revisor LLM podem apoiar; não equivalem a confirmação humana.

**Consequences:** Política de elegibilidade, responsáveis, pesos e limiares precisam ser definidos.

**References:** S1 Figura 1, pp.10–11; S2; FR-007/FR-008; OQ-009.

## ADR-010 — Documentação como contexto persistente

**Status:** Accepted — current user instruction.

**Date:** 2026-09-28 (registro; data original de decisão formal, quando aplicável: TBD).

**Context:** O usuário quer evitar reconstruir o contexto em cada sessão do Codex.

**Decision:** Manter AGENTS, arquitetura, decisões e docs com precedência explícita, rastreabilidade e atualização junto das mudanças.

**Alternatives:** Dependência exclusiva de histórico externo não atende à solicitação.

**Consequences:** Este pacote passa a registrar contexto disponível e incertezas; não declara homologação institucional.

**References:** S2/S5/S6; AGENTS.md; RR-002.

## ADR-011 — Implantação mínima e evolução

**Status:** Open.

**Date:** 2026-09-28 (registro; data original de decisão formal, quando aplicável: TBD).

**Context:** Não há infraestrutura selecionada; S1 recomenda viabilidade acadêmica.

**Decision:** TBD. Começar com a menor topologia que permita validar o piloto é proposta, sem selecionar cloud/container.

**Alternatives:** Local, container ou hospedagem; distribuição futura se necessária.

**Consequences:** Não há deploy, URLs de aplicação ou SLOs a anunciar.

**References:** S1 p.11; OQ-014/OQ-015.

## ADR-012 — Protocolo de avaliação

**Status:** Proposed.

**Date:** 2026-09-28 (registro; data original de decisão formal, quando aplicável: TBD).

**Context:** S1 fornece objetivos qualitativos e áreas de avaliação, sem protocolo detalhado.

**Decision:** Propor corpus rotulado, baselines, partições sem vazamento e métricas específicas; valores-alvo TBD.

**Alternatives:** Avaliação qualitativa e quantitativa complementares; comparação RAG somente quando aplicável.

**Consequences:** Resultados futuros devem reportar denominadores, versões, incerteza e limites; feedback não está garantido.

**References:** S1 p.5; S2; RR-003 a RR-007; OQ-007.

## ADR-013 — Separar eixos científicos e operacionais

**Status:** Proposed.

**Date:** 2026-09-28 (registro; data original de decisão formal, quando aplicável: TBD).

**Context:** Briefings sugerem maior granularidade de evidência/eventos; o modelo do TCC ainda é conceitual.

**Decision:** Propor separação entre relevância, confiança do extrator, status da evidência, prioridade, validação e execução.

**Alternatives:** Taxonomia e ciclo de eventos a definir com exemplos/apoio especializado.

**Consequences:** Impede interpretar prioridade como confirmação; não formaliza ontologia clínica.

**References:** S4 parcial; S2; FR-013; OQ-008/OQ-010.

## Atualização

Preserve o registro de decisões substituídas, indicando novo ADR e motivo. Para fechar uma decisão Open, registrar quem/qual tarefa a decidiu, data, critérios e efeito nos requisitos/contratos. A atualização deve refletir implementação real quando houver e manter [open-questions.md](open-questions.md) sincronizado.

## ADR-014 — Fundação local e contratos mínimos de P1-01

**Status:** Accepted — registro histórico de S7; fundação inicial Implemented. Estendido por S8/ADR-015/016 e atualizações ADR-004/005/006/008.

**Date:** 2026-09-28.

**Context:** A inspeção de S7 encontrou somente documentação, 37 arquivos versionados,
sem código, testes ou dependências. P1-01 é o primeiro milestone técnico aberto.
OQ-006 mantinha Python como candidato. O usuário confirmou explicitamente:
“Adotar Python 3.12 para a fundação”. Fonte/recorte e persistência continuam abertos.

**Decision:** Usar Python 3.12.x, `venv` e `unittest`, sem dependências externas.
Executar do checkout com `PYTHONPATH=src`; packaging, lint, formatter, type checker
e CI ficam para necessidade demonstrada. Implementar contratos v1 imutáveis em
`src/aries/contracts.py` e um validador JSON local em `src/aries/__main__.py`.
Preservar publicação como representação original não interpretada, instante de
coleta com timezone, texto original e hash UTF-8; registrar tentativas finalizadas
sem inferir fatos científicos. Fixture sintética é insumo de teste, não fonte do piloto.

**Alternatives:** Instalar frameworks de schemas/testes ou um backend de build
agora acrescentaria dependências sem necessidade do incremento. Escolher fonte,
banco ou orquestração para viabilizar testes locais anteciparia decisões abertas.

**Consequences:** Ambiente local e testes são reproduzíveis sem rede. Não há pacote
instalável nem agente de coleta/análise; modelo físico e política de identidade
continuam abertos. IDs de documento/versão vêm do chamador, sem promessa de
idempotência. Só `succeeded` e `failed_terminal` estão implementados para tentativas
finalizadas; demais estados operacionais permanecem propostos. P1-01 fica parcial.

**Evidence:** [ambiente e comandos](development.md), [contratos](09-data-model.md#contratos-v1-da-fundação-local),
`tests/test_contracts.py`, `tests/test_cli.py`: 15 testes offline passaram em CPython 3.12.3.

**References:** S7; P1-01; NFR-001/002/004/005/009/010; RR-002; OR-007;
AO-02/AO-05; OQ-006/OQ-020. Não substitui ADR-004/005/008/011 nem fecha a stack futura.

## ADR-015 — Dois horizontes e fronteiras tecnológicas

**Status:** CONFIRMED como direção arquitetural por instrução explícita S8;
status de cada tecnologia mantido separadamente. Implementação verificada em P1-01.

**Date:** 2026-09-28.

**Context:** S8 solicita concluir Foundation e distingue implementação incremental
local da arquitetura-alvo. Atualiza escolhas anteriormente abertas sem atribuí-las
retroativamente ao TCC. Não autoriza ingestão real ou instalação de frameworks.

**Decision:** Core e modelos canônicos em Python 3.12 CONFIRMED, independentes de
SDKs. SQLite LOCAL/DEV implementa DocumentRepository; PostgreSQL TARGET terá seu
adapter futuro. LangChain para integração LLM/RAG e LangGraph para workflows são
TARGET-CANDIDATE, complementares e sujeitos a validação prática. FAISS é
TARGET-PROTOTYPE para busca vetorial, não substitui PostgreSQL. LangSmith é
OPTIONAL / OPEN; CrewAI permanece ALTERNATIVE. Não criar ports de IA/vetores sem uso.

**Alternatives:** MongoDB e tecnologias históricas continuam registrados como
alternativas históricas, sem competir silenciosamente com o alvo decidido em S8.
ORM, serviços distribuídos e banco de produção não são necessários à Foundation.

**Consequences:** Implementação local in-process e sqlite3 padrão, sem dependências
externas. Domínio não importa SQLite, PostgreSQL, LangChain, LangGraph ou FAISS.
Um futuro adapter deve cumprir o mesmo contrato de repositório. Escolha de modelo,
embeddings, confirmação dos frameworks, backend vetorial de produção, fila/cloud e
observabilidade avançada continuam OPEN. Não há implementação da arquitetura-alvo.

**References:** S8; ADR-003/005/006/008/014; P1-01; NFR-001/010; OR-007; AO-02.

## ADR-016 — Identidade, versões e persistência local de documentos

**Status:** CONFIRMED para Foundation por S8; contrato e evidência em
[modelo de dados](09-data-model.md#persistência-local-da-foundation).

**Date:** 2026-09-28.

**Context:** A v1 já recebe IDs internos e calcula SHA-256 sobre texto UTF-8 literal.
S8 exige identidade independente do fingerprint, replay determinístico e preservação
de proveniência. Não há banco anterior ou contratos de identidade implementados.

**Decision:** DocumentRepository oferece save, get (última versão ou versão explícita),
get_by_external_identity e collection_times (histórico de aquisições). O primeiro
save conserva document_id do chamador; futuros collectors devem gerar ID próprio
(por exemplo UUID), sem derivá-lo de PMID/URL/hash. Identidade externa é
(source_id, external_id), com comparação exata e unicidade quando external_id existe.
Duplicata externa retorna o ID interno já existente; conflito com outro ID interno
já cadastrado falha explicitamente. Sem external_id, apenas document_id identifica
replay; hash ou URL isolados não autorizam fusão de documentos.

O hash atual content_sha256 permanece inalterado: SHA-256 do texto exato UTF-8,
null para texto desconhecido. Mesmo hash não prova igualdade de metadados nem
independência de evidência. Não há matching cross-source ou semântico.

Documento/versão são snapshots imutáveis. Replay de versão exige mesmos campos de
evidência, exceto instante de coleta, IDs de entrada e versão proposta. Mudança de
conteúdo ou metadados sob token de versão já existente gera VERSION_CONFLICT;
o chamador deve fornecer nova versão. Nova versão proposta com evidência igual à
última reutiliza a última; evidência alterada com token novo cria novo snapshot.
Replay explícito de versão antiga não a promove a última. Cada instante de coleta
é conservado em observações separadas, sem duplicar a mesma tupla documento/versão/
representação ISO do instante. O snapshot mantém seu collected_at original.

**Consequences:** save retorna CREATED, VERSION_CREATED ou UNCHANGED e documento
canônico; pode registrar nova observação mesmo quando UNCHANGED. Schema SQLite 1
usa documents, document_versions e document_collections. Transação atômica curta,
restrições de unicidade e BEGIN IMMEDIATE protegem check+write. Erros de conflito,
lock, incompatibilidade e corrupção são explícitos; não há retry automático,
migração destrutiva ou promessa exactly-once. Históricos analíticos e execuções
duráveis ficam para milestones próprios.

**References:** S8; P1-01; FR-010; NFR-001/002/003/005/010; AO-02/AO-03/AO-05.

### Validação adicional de contratos em S8

RawDocument rejeita strings com surrogate Unicode isolado e precisão temporal
acima de microssegundos em collected_at, evitando erro de escrita UTF-8 e truncamento
silencioso de instantes pelo parser datetime. Entradas válidas anteriores e o hash
permanecem compatíveis. Publicação continua literal em published_at_raw. Testes
incluem concorrência de duas conexões para a mesma identidade externa.

## ADR-017 — Baseline de engenharia de P2-01A

**Status:** CONFIRMED por S9; Implemented e verificado localmente.

**Date:** 2026-09-28.

**Context:** P1 tinha 44 testes unittest e nenhum lint, type checker ou CI. S9
seleciona explicitamente Ruff, mypy, pytest e GitHub Actions, mantendo Python 3.12.

**Decision:** venv/pip e requirements-dev.txt com versões diretas/transitivas exatas;
requirements.txt permanece manifesto de runtime sem terceiros. pyproject.toml
centraliza Ruff (E4/E7/E9/F/I, 100 colunas), mypy (todo src, assinaturas obrigatórias,
check_untyped_defs/warn_return_any/warn_unused_ignores) e pytest. Testes ficam fora
do mypy nesta etapa; testes unittest são executados pelo pytest sem remoção.
A única fronteira Any explícita é a desserialização validada no construtor.
CI em push/pull_request, Python 3.12, contents:read, sem secrets de usuário e sem
PubMed. A instalação de ferramentas no runner requer rede; os testes não.

**Alternatives:** strict=true, migração integral dos testes e novo gerenciador não
são necessários. Packaging instalável continua OPEN. A formatação de P1 é mecânica.

**Consequences:** Mudanças posteriores precisam passar os mesmos comandos locais
[documentados](development.md). O bloqueio de sockets/DNS em tests/conftest.py
impede rede acidental. Configurar workflow não prova execução no GitHub. S10
verificou o run Quality do SHA c9a0334 com sucesso; evidência em development.md.

**References:** S9; P2-01A; NFR-001/004/010; RR-002; OR-007; AO-02/AO-05.

## ADR-018 — Primeira fatia PubMed e evolução mínima dos contratos

**Status:** CONFIRMED por S9; Implemented com testes offline; validação live registrada
separadamente em [development.md](development.md#live-smoke-test).

**Date:** 2026-09-28.

**Context:** P1 preserva identidade/repository, mas RawDocument v1 não possui metadata
e ExecutionRecord v1 exige documento em sucesso. Uma coleta vazia não pode simular
um documento. OQ-011 tratava query científica como bloqueadora; S9 separa capacidade
técnica e validação científica. A instrução atual prevalece, mantendo OQ-011 OPEN.

**Decision:** CollectionRequest e Collector próprios com consumidor real. urllib
síncrono para HTTP e ElementTree para XML, sem nova dependência de runtime. Endpoint
HTTPS fixo, sem redirects, timeout, payload limitado, XML sem entidades declaradas,
rate limit e retries testáveis. Condições oficiais e escolhas locais em
[fontes](04-data-sources.md#verificação-oficial-de-acesso-pubmed--s9).
ESearch captura no máximo 1000 IDs em uma resposta; EFetch pagina essa lista em
lotes de até 100, sem repetir uma busca mutável entre páginas. Não é harvest completo.
A aplicação, separada do collector, valida RawDocument e usa DocumentRepository.

RawDocument v2 acrescenta somente metadata_json, objeto JSON validado, canônico e
armazenado como string imutável. Campos PubMed ficam nesse envelope, não no core.
A v1 e bancos P1 continuam legíveis; nenhuma migração do schema SQLite 1 é necessária.
ExecutionRecord v2 exige scope=source, source_id e metadata_json, sem IDs de documento;
a v1 preserva suas invariantes. Query/limites ficam na execução; metadata estável do
registro entra no snapshot. Detalhes em [contratos](09-data-model.md#evolução-p2-01--contratos-v2).

**Identity:** Mantém ADR-016: (pubmed, PMID), ID interno independente do hash/PMID.
Collector gera candidatos UUID; aplicação reutiliza ID existente e repository retorna
identidade canônica inclusive em concorrência. Token novo propõe snapshot; mesma
evidência reutiliza anterior, mudança textual ou de metadata cria versão. SHA-256
continua sendo somente fingerprint do texto. Consulta/coleta não entram na evidência
comparada, evitando versões por mera mudança de query/instante. Sem matching cross-source.

**Consequences:** Falha interrompe a execução, conserva documentos já salvos e gera
registro final com contadores/recibos. Falha de página não equivale a zero resultados.
Tentativas HTTP são eventos JSON correlacionados; não existe armazenamento durável
de execuções, retomada por cursor ou XML bruto integral. Raw/object storage OPEN.
Abstracts não são full text; datas parciais não são completadas. Sem inferência de AMR.

**Roadmap (retificação S10, 2026-09-29):** P2-02 — Multi-source ingestion validation
é o ID canônico. O alias usado em S9 foi retirado para preservar P3-01: preparação
como etapa posterior distinta. P2-01 não implementou o segundo collector.

**References:** S9/V5; ADR-004/015/016/017; FR-001/010; NFR-001–007/009/010;
RR-002; AO-02/AO-03/AO-05. Sem alteração dos status tecnológicos-alvo.


## ADR-019 — Contrato de coleta validado por PubMed e RSS

**Status:** CONFIRMED por S10; Implemented e validado offline/live em P2-02.

**Date:** 2026-09-29.

**Context:** ADR-018 funcionava para PubMed, mas CollectionRequest e metadata de
source_record exigiam query/batch_size. RSS não possui essa semântica. O segundo
collector permite testar uma fronteira comum real sem introduzir pipeline paralelo.

**Decision:** Collector parametrizado pelo tipo de request retorna Iterator[RawDocument].
CollectionParameters expõe somente execution_metadata(), contendo configuração pública.
CollectionRequest preserva assinatura PubMed; FeedRequest contém limite de itens e
RSSSource configura origem/endpoint/nome. Aplicação única não importa nenhum collector
concreto nem decide por source_id. RawDocument/ExecutionRecord v1/v2, port e SQLite
schema 1 permanecem. configuration_version=ingestion-v2 identifica a evolução do
consumidor; a metadata PubMed preserva seus campos anteriores.

RSSCollector implementa RSS 2.0 UTF-8 com stdlib, source-id por feed e GUID/permalink
ou URL de item como identidade externa (regras/limitações no modelo). Summary é
feed_summary, nunca presumido full text. URLs de itens não são visitadas. Primitivas
HTTP realmente comuns ficam em http_common; transporte/limites/identificação NCBI
continuam no cliente PubMed. Não se introduz config HTTP universal ou dependência nova.

**Alternatives:** query fictícia para RSS, request gigante, repository por fonte e
branch de fonte na aplicação foram rejeitados. Atom, polling condicional, redirects
seguidos e armazenamento de XML integral ficam para escopo futuro, não requisitos
para demonstrar a arquitetura. Nenhuma tecnologia-alvo muda de status.

**Consequences / evidence:** test_multisource.py usa os dois collectors reais com
transporte sintético, mesmo ingest(), mesma instância DocumentRepository e banco.
Identidades com mesmo external_id/hash entre fontes permanecem distintas. Replay
não cria snapshot; alteração cria versão na mesma identidade e preserva histórico.
Smokes separados estão em development.md. Falha interrompe lote sem desfazer saves
anteriores; execuções não são persistidas. Estabilidade de GUID/URL precisa ser
verificada por feed; aliases e deduplicação cross-source não são implementados.

**References:** S10/V6; ADR-004/016/018; P2-02; FR-001/010; NFR-001–007/009/010;
RR-002; AO-02/AO-03/AO-05. OQ-011/OQ-021 e Raw/Object Storage permanecem OPEN.

## ADR-020 — Preparação determinística e versões derivadas locais

**Status:** CONFIRMED no escopo técnico autorizado por S11; Implemented e verificado offline em P3-01.

**Date:** 2026-09-29.

**Context:** P3-01: preparação exige versão textual utilizável, limpeza, deduplicação,
tratamento de idioma e transformação rastreável. A04 prevê persistir a versão
preparada. RawDocument é evidência imutável; ADR-016/schema 1 e seus consumidores
continuam compatíveis. Não existe contrato preparado anterior no código.

**Decision:** PreparedDocument é o único contrato derivado. Preprocessor recebe um
RawDocument, sem conhecer collectors/fontes, e aplica a política fixa versionada
preprocessing-v1 / preparation-default-v1; **UNICODE_NORMALIZATION = NFC**.
Sem equivalência de compatibilidade NFKC. Título e corpo ficam separados; nulo e
vazio são distintos. Idioma é metadata declarada, sem detecção/tradução. Operações,
warnings, runtime, instante, referência ao snapshot e fingerprints são preservados.

PreparedDocumentRepository salva somente derivados em **outro arquivo SQLite
LOCAL/DEV**, application_id ARIP/schema 1. O banco bruto ARIE/schema 1 permanece
intacto, sem migração, tabela extra ou dependência de resultados analíticos. A CLI
exige ambos os caminhos e pares explícitos documento/versão; no máximo 100 entradas.

**Identity / replay (definidos antes da persistência):** prepared_id é SHA-256 da
lista JSON canônica [source_document_id, source_document_version,
transformation_version, configuration_version]. input_sha256 cobre o snapshot
RawDocument completo, com collected_at ISO 8601. content_sha256 cobre o texto
preparado UTF-8 (None continua None); output_sha256 cobre título, texto e idioma.
JSON usa chaves ordenadas, ensure_ascii=True e separadores compactos. Fingerprints
não fundem documentos. Mesmo prepared_id e evidência derivada retornam UNCHANGED,
preservando created_at inicial; conteúdo/input diferente sob a mesma chave é
PREPARATION_CONFLICT, sem overwrite. Mudança de snapshot ou transformação produz
outra chave; versões antigas permanecem. A deduplicação documental de ADR-016 é
reutilizada, não reimplementada; matching semântico/cross-source/eventos é excluído.

**Consequences:** há dois arquivos a conservar juntos. Não existe FK entre bancos,
nem transação distribuída. O serviço lê snapshot exato pelo port bruto e o derivado
permite validar sua origem por ID/versão/hash; ausência ou divergência é erro explícito.
Execuções usam ExecutionRecord v1 por documento, emitido em JSON, sem histórico
operacional durável. Lote continua após falhas esperadas por item e retorna falha
agregada; saves anteriores permanecem. Erros de banco são sanitizados; sem retry
automático da preparação. Conteúdo ausente/vazio é sucesso com warning, nunca
resultado negativo de classificação.

**Alternatives:** migrar o schema bruto ou inserir derivados na tabela de snapshots
criaria acoplamento desnecessário; persistência apenas em memória não atende A04.
Um armazenamento local separado é reversível por adapter futuro. Essa decisão não
seleciona object storage, retenção, schema PostgreSQL ou topologia de produção.

**References:** S11; P3-01; FR-002/010; NFR-001–006/009/010; RR-002;
AO-02/AO-03/AO-04/AO-05. PostgreSQL TARGET e demais status tecnológicos preservados.

## ADR-021 — Classificação experimental e avaliação independente

**Status:** CONFIRMED para engenharia em S12; taxonomia/guia PROVISIONAL / EXPERIMENTAL,
validação científica OPEN. **Date:** 2026-09-29 (America/Sao_Paulo).

**Context:** P4-01: classificação requer guia, baseline, evidência, abstenção e
métricas com denominadores. Inspeção não encontrou corpus anotado adequado (cenário C).
FR-003/A05 e OQ-008 admitem tarefa binária e abstenção, sem taxonomia final aprovada.

**Decision:** Relevância temática binária experimental sobre PreparedDocument exato,
com abstenção separada da classe. Reference inclui prepared_id, hash completo e
origem/política. ClassificationResult, Classifier e LabeledExample próprios;
relevance-task-v1 / relevance-guide-v1. Guia canônico em classification-task-v1.md.
Baseline determinístico mínimo PT/EN é somente ENGINEERING BASELINE. Avaliação é
independente do classifier; nenhum score/probabilidade ou decisão científica implícita.
Schemas validam referências/trechos, versões, anotações e partições. Erro não gera
rótulo, e abstenção não equivale a irrelevant. Resultados em memória/JSON versionado,
sem tabela/repository analítico especulativo nesta fatia C; ARIE/1 e ARIP/1 intactos.
Persistência analítica durável segue P6-01/contrato futuro, sem gravar em PreparedDocument.

**Alternatives:** terceira classe temática uncertain confundiria limite de decisão
com assunto; taxonomia multidimensional e classificador final exigem dados/especialistas.
Baseline lexical não define verdade da tarefa nem substitui protocolo de anotação.
As versões da tarefa/guia/config são explícitas; novas políticas não reinterpretam
resultados antigos. Cada execução possui seu registro; identidade/fingerprint
reproduzíveis não implementam repositório ou histórico durável automaticamente.

**Consequences:** P4-01 PARTIALLY IMPLEMENTED; faltam taxonomia validada, corpus
humano, metas prévias e experimento. OQ-002/007/008/011/012/014/021 permanecem OPEN;
nenhuma OQ duplicada criada. Sem seleção de modelo/framework, treino, coleta humana,
query científica, extração ou priorização. FR-003; NFR-001/002/004/005/008/009/010;
RR-002/003/006/007; AO-02/AO-04/AO-05. Não é resultado acadêmico.

**Auditoria P3:** UNICODE_NORMALIZATION = NFC antes e depois de S12. Confirma a
política de preprocessing-v1, explicitada também no ADR-020; sem mudança de
transformação/configuração, fingerprint, snapshot ou migração.

### Extensão de ADR-021 — fechamento metodológico S13

**Date:** 2026-09-30. Instrução explícita de fechamento da engineering foundation,
sem P4-01B. A decisão original permanece: tarefa experimental, baseline próprio e
avaliação independente, sem corpus científico ou nova tecnologia.

**Guide:** a primeira anotação humana real e válida congela semanticamente sua
label_guide_version; mudanças semânticas exigem nova versão, com histórico preservado.
Edições estritamente editoriais exigem justificativa/commit e não podem mudar labels.
O guia atual continua PROVISIONAL / EXPERIMENTAL, NOT FROZEN; política completa em
[classification-task-v1.md](classification-task-v1.md#imutabilidade-da-versão-do-guia--fechamento-s13).
Os contratos já exigem versão, sem campo novo ou automatismo de congelamento.

**Auditoria do evaluator:** v1 somava abstenções no recall, mas false_negative tinha
significado restrito; F1 por contagens podia ser zero com precision indefinida.
A tarefa atual estabelece a convenção v2 explicitamente: FN inclui abstenções,
com decomposição; F1 exige precision/recall definidos; macro mantém política B
(null se qualquer classe necessária tem F1 indefinido). P=R=0 definidos → F1=0.
Relatórios v1 não são reescritos; reprodução pelo commit f471fe1. Versões da tarefa,
guia, classifier e preparação não mudam.

**Erros:** para preservar o denominador original, o avaliador aceita separadamente
um mapa explícito de falhas por prepared_id. União exata com predições, sem overlap.
Qualquer erro produz apenas contadores/diagnóstico incomplete, sem métricas parciais;
a CLI retorna exit 1. O mapa não substitui ExecutionRecord nem fabrica modelo/label.
Mantém-se a recusa de entradas ausentes/inválidas. Fórmulas e contratos de saída
canônicos em [10-evaluation.md](10-evaluation.md#harness-de-relevância--s12--p4-01).

**Consequences:** correção metodológica pequena e versionada, testes offline ampliados,
sem mudança de persistência, dependências ou status tecnológico. P4-01 permanece
PARTIALLY IMPLEMENTED; Corpus NOT AVAILABLE; Scientific Evaluation NOT PERFORMED.
OQ-007/008/011/012/014/021 continuam OPEN. Esta extensão não aprova labels científicos.

## ADR-022 — Artefatos de anotação independente e histórico de corpus

**Status:** CONFIRMED para infraestrutura de engenharia P4-01B por S14;
protocolo/taxonomia científicos PROVISIONAL / EXPERIMENTAL. **Date:** 2026-09-30.

**Context:** LabeledExample de ADR-021 representa uma decisão de referência por
snapshot, não as decisões independentes e discordâncias que a precedem. S14 exige
pacote cego, governança e preservação do histórico antes de experimento científico.

**Decision:** annotation/ separado do classifier/evaluator; CandidateManifest,
HumanAnnotation e Adjudication versionados em JSON local, reutilizando
PreparedReference/EvidenceSpan. Export por allowlist não recebe predições, queries,
grupos/splits ou respostas de outros revisores. Texto só sai com redistribuição
explicitamente registrada; demais estados produzem referências. Import valida
rodada/revisores/seleção exatos, sem completar rótulos. Adjudicação é fornecida por
humano, vinculada aos hashes integrais de todos os originais; acordo não vira gold
automático. Bundle congelado inclui originais e decisões, nova versão/fingerprint.
Escrita exclusiva recusa sobrescrita; não há registry global nem aprovação automática.

**Alternatives:** reutilizar LabeledExample para revisões individuais perderia
histórico ou confundiria a unidade avaliada; novo banco/UI/framework é desnecessário.
Majority vote, modelo como anotador e classe sugerida na primeira passagem foram
excluídos explicitamente pela tarefa. Métricas de agreement, atribuição de splits e
ponte para Corpus científico ficam futuros, com políticas documentadas.

**Consequences:** artefatos precisam ser preservados junto dos snapshots e registro
do estudo. Permissões declaradas não substituem conferência humana. Guia e protocolo
congelam semanticamente no primeiro uso humano real válido, não por fixture; não há
uso real nesta entrega. P4 parcial, anotação científica pendente. Report v2 recebe
split_version opcional como metadata; nenhuma fórmula/denominador muda. ARIE/ARIP,
NFC, dependências e status tecnológicos permanecem iguais.

**References:** S14; P4-01B dentro de P4-01; FR-003; NFR-001/002/004/005/006/007/010;
RR-002/003/006/007; AO-02/AO-05. [Protocolo canônico](classification-annotation-protocol-v1.md),
[contratos](../src/aries/annotation/contracts.py), [workflow](../src/aries/annotation/workflow.py),
[testes](../tests/test_annotation.py). OQ-007/008/011/012/014/021 continuam OPEN.

## ADR-023 — Scientific classification study design and human review governance

**Status:** CONFIRMED como decisão científica/metodológica do TCC por instrução
humana S15. **Date:** 2026-09-30. Não é homologação de especialistas ARIES externos.

**Context:** ADR-020 preserva raw/preparação/NFC; ADR-021 define classificação,
evaluator v2 e imutabilidade por primeiro uso; ADR-022 implementa anotação sem
resolver decisões humanas. Auditoria S15: baseline limpo 51f7eac, 429 testes + 82
subtestes, S14 Quality 36730801403 success. Nenhuma anotação humana real existente.

**Decision:** OQ-007/008/011/012/014 CLOSED nos escopos do estudo; OQ-021 CLOSED como
política, sem presumir direitos individuais. [Guia](classification-task-v1.md)
fixa pertinência substantiva AMR/AMU, sem keyword obrigatória; One Health genérico
sem ligação material é irrelevant. Incerteza/abstenção e erro permanecem distintos.
[Protocolo](classification-annotation-protocol-v1.md) é canônico para recorte en,
PubMed/ECDC RSS, janela de publicação inclusiva, seis temas AMR, calibração 60 e
principal ≥600, estratos de aquisição sem quota de labels, futuros grupos/splits,
metas prospectivas e política por item de exibição/armazenamento/redistribuição.

Dois revisores designados (autor e orientador), códigos A/B; cegamento independente,
fechamento da rodada antes de agreement e consenso explícito. Sem terceiro
adjudicador: needs_expert_adjudication impede freeze. Expansão para especialistas
exige nova versão/papéis/readjudicação explícita. Não se afirma participação realizada.

**Implementação mínima:** módulos rights/selection/review, config versionada e CLI
select; CandidateManifest v2 adiciona plano/data/direitos/metadata por item mantendo
leitura e fingerprints v1 legados; ConsensusAdjudication v1 referencia Adjudication
v1. JSON local, sem schema físico, dependência externa, modelo ou classificação
científica automática. Seleção valida raw/prepared exatos e relações transitivas
conhecidas, sem merge semântico. Não promete amostragem representativa a partir de
um pool enviesado, inferência jurídica ou enforcement de acesso humano.

Agreement-v1 exige closure com hashes; raw acordo binário/todos os pares, incerteza
não conta acordo; kappa somente em pares binários resolvidos, null se indefinido,
com denominadores/cobertura. Gate prospectivo autoriza metodologicamente principal,
não é congelamento retroativo da semântica. Fórmulas do evaluator v2 não mudam.
Método futuro de IC agrupado não foi escolhido; metas estão pré-declaradas.

**Conflito resolvido explicitamente:** “não congelar guia se gate falhar” significa
não aprovar para principal. Primeiro uso humano válido já congela seu significado;
falha não autoriza reescrever versão usada. Revisão semântica exige nova versão e
nova calibração. Como nenhum uso real existia, S15 atualiza guide/protocol v1 antes
do primeiro uso, com histórico S14 preservado em Git. Alteração da fronteira One
Health é explícita; baseline e fixtures históricos não foram reescritos como gold.

**Alternatives:** terceiro especialista fictício, rótulo automático, ajuste do
baseline ao test, coleta irrestrita e preenchimento de corpus real com fixtures
são incompatíveis com a tarefa. Novo banco/UI/framework não é necessário. Sampler
conservador prefere déficit rastreável a relaxar quotas silenciosamente.

**Consequences:** P4-01 PARTIALLY IMPLEMENTED; P4-01B infraestrutura IMPLEMENTED,
Human Study Design DECIDED. Seis documentos locais fora da janela e sem direitos
individuais do estudo: Calibration Corpus NOT CREATED. Anotação/avaliação científicas
NOT PERFORMED, agreement NOT CALCULATED, guia/protocolo NOT FROZEN. P5 não iniciado.
Preservar artefatos e autorizações fora do Git; governança individual e pool histórico
continuam trabalho operacional. Extensão não reabre Python/bancos/identidade nem
transforma tecnologias candidatas em confirmadas.

**Traceability:** FR-003; NFR-001/002/004/005/006/007/010; RR-002/003/006/007;
OR-001/003/004; AO-02/AO-03/AO-05; P4-01B. Testes de engenharia em
[test_scientific_calibration.py](../tests/test_scientific_calibration.py), evidências
em [development.md](development.md#calibração-científica--s15).

## ADR-024 — Pool histórico governado e reposição pré-anotação

**Status:** CONFIRMED no alcance de engenharia autorizado por S16.
**Date:** 2026-09-30 (execução encerrou 2026-10-01 UTC). **Context:** ADR-023 exige
permissão por item e 60 candidatos antes da calibração. Acesso público/API não
confere storage textual ou display; o pool deve existir mesmo com direitos incertos.

**Decision:** Aplicar ContentPermission ao conteúdo observado antes da primeira
persistência. Quando storage não é explicitamente permitido, materializar projeção
RawDocument reference_only identificada, sem título/corpo/metadata textual, ligada
a hash do observado. Preparação comum gera snapshot exato, sem inventar texto.
HistoricalCandidatePool e recibos locais preservam candidatos, proveniência, versões,
direitos separados e motivos objetivos. Não criar novo banco nem modificar ARIE/1,
ARIP/1, contratos antigos ou evidência já persistida. Permissão futura gera novo
snapshot de conteúdo autorizado, com histórico intacto.

Reposição prospectiva só antes de qualquer uso humano registrado, por motivo técnico
fechado, preservando os outros selecionados e a mesma fonte/estrato de aquisição.
Escolher próximo elegível pela ordenação S15; ausência de candidato gera déficit,
não relaxamento de quota. Preservar originais/recibo, nova versão de manifesto e
pacotes. Label jamais motiva reposição. Principal continua meta de ≥600 **finais
adjudicados/elegíveis**, não 600 sorteios. Política canônica no
[protocolo](classification-annotation-protocol-v1.md#reposição-prospectiva--s16).

**Alternatives:** Copiar todo conteúdo público antes de revisar direitos viola a
política S15. Apagar snapshots para retirar texto quebra imutabilidade. Inferir
grant por fonte ou preencher 60 com dados fora do recorte falseia elegibilidade.
**Consequences:** pool pode ser PARTIAL com 0 elegíveis; um hash não substitui acesso
a evidência textual. Reconsulta pode retornar conteúdo alterado, exigindo nova
checagem. Declarações de direitos, completude do histórico humano e grouping não
conhecido dependem de curadoria; não há ACL, UI, verificação jurídica ou registry global.

**Preserved:** quotas/config S15, guia/protocolo v1 NOT FROZEN, evaluator v2, NFC,
ID documental, stack e dependências. Compatibilidade de datas numéricas do PubMed
no sampler v1.1 amplia parsing, preservando a regra de intervalo integral na janela.
A proposta de IC não é decisão estatística definitiva deste ADR.
**References:** FR-001/002/003; NFR-002/004/005/006/007; OR-004; RR-002/003/007;
AO-02/AO-03/AO-05; [estratégia](historical-acquisition-v1.md),
[contratos](09-data-model.md#pool-histórico--s16),
[testes](../tests/test_historical_acquisition.py),
[evidência](development.md#aquisição-histórica--s16).

## ADR-025 — Evidência temporal, direitos e quatro populações

**Status: ACCEPTED — 2026-10-01; origem: instrução humana explícita S17.**
Escopo P4-01B/FR-001–003/NFR-002/004/005/006/007/RR-003/007, AO-03/AO-05.

**Contexto:** S16 era reproduzível, mas seu gate `JournalIssue/PubDate` divergia do
índice dp da recuperação. Os 138 descartes temporais exigiam explicação por item;
direitos desconhecidos impediam todo o texto. A proposta de IC S16 ainda era aberta.

**Decisão:** publicação PubMed do estudo é `[dp]/pdat` na janela S15. Validar
pertencimento por recibo oficial explícito e preservar todas as datas originais.
Conflito editorial é registrado; não inventar data nem usar EDAT/coleta. Auditoria
versionada separada do Raw/Prepared S16, sem migração de schemas físicos. Direitos
por item/artefato distinguem armazenamento, exibição, anotação e publicação; não
exigir redistribuição pública para anotação interna permitida. Licença JATS PMC
estruturada e confronto textual, ou titularidade/aviso ECDC para resumo editorial
exato, fundamentam concessões limitadas. Unknown continua reference_only.

Investigar Search/Newsroom oficiais ECDC; HTML limitado autorizado pela tarefa
quando necessário. Aceitar apenas mecanismos verificados, com robots/termos,
recibos e detecção de filtros/paginação ignorados; sem contornar controles.
Separar discovered (ocorrências e únicos), materialized, eligible e calibration.
Não criar N=60/pacotes nesta etapa. Regras/quotas do sampler e guia científico intactos.

**Decisão estatística humana fechada:** `confidence_interval_version=relevance-ci-v1`;
recall_relevant confirmatório primário, Wilson bilateral 95%, alpha=0.05, sem
continuidade; gate futuro recall≥0.90 e limite inferior≥0.80. FN inclui classificados
e abstidos; erro operacional implica incomplete, sem métrica confirmatória.
[Política canônica](10-evaluation.md#política-de-ic95--decisão-s17) documental nesta
etapa; evaluator v2 inalterado. Não reabrir a escolha por inércia; registrar limites
amostrais/dependência ao interpretar futuros resultados.

**Consequências:** 250 registros S16 auditados, 251 materializados atuais e 27
elegíveis; cobertura ECDC insuficiente. Infraestrutura e evidências em
[reaudit/](../src/aries/reaudit/__init__.py), [método](eligibility-reaudit-v1.md) e
[execução](development.md#reauditoria-de-elegibilidade--s17). P4 parcial; nenhuma
anotação, avaliação, modelo ou P5. A futura seleção deverá consumir a vista S17
validada; o comando histórico v1 continua reproduzindo S16. Sem nova dependência,
framework, banco ou licença do código. Propostas S16 preservadas como história;
a presente decisão as substitui apenas nos pontos explicitados.

## ADR-026 — Política por fonte e entrada auditada do sampler

**Status: ACCEPTED — 2026-10-01; escopo autorizado pela instrução humana S18.**
Continua ADR-023/024/025 sem mudar suas decisões ou temporalidades.

**Contexto:** S17 recuperou 27 elegíveis, mas o sampler histórico não entendia os
recibos dp/editoriais. A expansão requer regra de direitos por fonte com exceção
por artefato, mantendo separadas autorização interna e publicação.

**Decisão:** `artifact-rights-v2` resolve política versionada + override completo
ligado à identidade/hash/evidência/instante; desconhecido mantém referência.
Exceção nunca é apagada pela regra da fonte. PMC requer identidade/texto/licença
estruturada; ECDC limita-se ao resumo editorial comprovado, sem terceiros/mídia.
Quatro permissões independentes; redistribuição não é gate de anotação interna.

`audited-eligibility-v1` recompõe a entrada a partir de artefatos/recibos verificados.
O algoritmo amostral, seed, quotas e agrupamento permanecem os de S15/S16. O novo
manifest v3 liga a vista auditada; v1/v2 e artefatos históricos preservam reprodução.
Diagnóstico calcula capacidade sem criar amostra; seleção real exige novo checkpoint.
Expansão determinística do prefixo dos frames existentes conserva origens e baseline,
sem classificação ou labels, sem inflar descoberta por reconsulta.

**Consequências:** adapter local reversível, sem serviço, framework, dependência,
migração de banco ou alteração de Raw/Prepared/NFC/evaluator v2. Dados reais privados;
contratos e testes em [método S18](governed-expansion-v1.md). Integração técnica não
fecha o déficit ECDC nem inicia anotação/avaliação/P5. FR-001–003,
NFR-002/004/005/006/007, RR-003/007; P4-01B; AO-03/AO-05.

## ADR-027 — Capacidade histórica ECDC e exaustão controlada

- **Status:** ACCEPTED para S19, por instrução explícita da tarefa; resultado factual separado.
- **Data:** 2026-10-02.
- **Contexto:** déficit S18 não demonstra insuficiência material ECDC. Search/RSS
  anteriores não comprovaram cobertura histórica; quotas e desenho S15 permanecem.
- **Decisão:** enumerar News/Press oficialmente com recibos de filtros/cursor/ordem,
  descoberta antes de materialização, deduplicação e direitos por artefato S18.
  Adotar três vereditos exclusivos: SUFFICIENT, INSUFFICIENT e UNRESOLVED, sob os
  critérios pré-especificados em [ecdc-historical-capacity-v1.md](ecdc-historical-capacity-v1.md).
  Paginação limitada/bloqueada não comprova exaustão. Reutilizar o diagnóstico do
  sampler com overlay auditável de origens; nenhum snapshot histórico reescrito.
- **Consequências:** preservar precedência inclusive random_source antes de boundary;
  conflitos de capacidade exigem checkpoint metodológico humano, nunca quotas ajustadas.
  Contratos de listagens/frame/relatório novos, sem migração Raw/Prepared/SQLite,
  dependência, modelo, amostra ou mudança de guia/evaluator. Resultados e limitações
  reais ficam em development, sem antecipar suficiência ou insuficiência neste ADR.

Verificação de fechamento S19: classes técnicas ct-news/og:type=News sustentam apenas
o filtro operacional S17, não uma taxonomia editorial completa. Tipos ambíguos na
listagem impedem prova de insuficiência (SOURCE_SCOPE_UNVERIFIED). Isso explicita o
gate de escopo/exaustão já exigido, sem alterar fonte, quotas ou resultados científicos.

## ADR-028 — Margens de calibração e prova exata de viabilidade

**Status: ACCEPTED — 2026-10-02; decisão humana explícita S20.**
P4-01B; FR-003, RR-003/007, NFR-002/004/005/007; AO-03/AO-05.

**Contexto e conflito:** ADR-023 e calibration-selection-v1 impõem oito quotas
cartesianas. S19 reproduz déficit sob essas regras, mas não demonstra insuficiência
estrutural ECDC: filtros/cursor e escopo editorial impedem exaustão verificável.
Sua conclusão **ECDC_CAPACITY_UNRESOLVED permanece válida**. A instrução S20
supersede somente as células como restrições rígidas da calibração futura.

**Decisão:** calibration-design-v2 exige simultaneamente N=60, margens por fonte
PubMed=36/ECDC=24 e margens globais de aquisição 21/18/15/6. As oito células passam
a diagnóstico; nenhuma matriz testemunha se torna nova quota. Estratos representam
aquisição, não classes científicas. O objetivo científico não exige que cada fonte
reproduza individualmente todos os estratos na mesma proporção. Esta revisão é
prospectiva, antes de anotação humana, labels gold, agreement, avaliação científica
ou resultados de modelo; não é ajuste pós-hoc por desempenho.

Preservar seed/ranking S15, precedência amr_enriched → hard_negative → random_source
→ boundary, no máximo um candidato por componente transitivo (inclusive vínculos
via inelegíveis), inglês, PubMed/ECDC, janela inclusiva 2025-01-01–2026-08-31, ausência
de filtro geográfico, gates/direitos S17/S18, revisores A/B, consenso, guia, metas e
relevance-ci-v1. Não alterar corpus principal, reposição, seleção ou contratos antigos.

**Implementação autorizada:** prova exata determinística em Python stdlib, separada
do sampler greedy histórico; vista S19 recomposta offline com overlay/lineage. Saída
versionada com hashes, margens, diagnóstico por célula, contagens de componentes e
eventual testemunho somente agregado. Erro/ausência de evidência produz incomplete,
nunca INFEASIBLE. Detalhes e argumento de exatidão em
[calibration-design-v2.md](calibration-design-v2.md).

**Consequências:** FEASIBLE permite READY_TO_SELECT_N60=YES apenas como capacidade;
exige novo checkpoint humano e seleção compatível com v2 em tarefa posterior.
S20 não chama select/export, não persiste lista de 60 IDs, não cria amostra/pacotes,
anotação, gold/splits/freeze, agreement, avaliação ou P5. Sem aquisição, dependência,
modelo, migração ou nova infraestrutura. Contratos S15–S19 permanecem reproduzíveis;
a capacidade histórica da fonte continua limitada, independentemente da prova S20.

## ADR-029 — Seleção determinística v2 por ranking histórico com exact feasibility look-ahead

**Status: ACCEPTED — decisão prospectiva S21, 2026-10-03.**
Autorização: instrução humana explícita desta tarefa, limitada a implementar,
verificar e persistir seleção privada N=60. P4-01B; FR-003, RR-003/007,
NFR-002/004/005/006/007; AO-03/AO-05.

**Contexto:** S20 provou existência sem escolher IDs. Sua matriz testemunha não
é quota. S19 continua ECDC_CAPACITY_UNRESOLVED. Baseline publicado S20 e replays
S17–S20 foram conferidos antes desta decisão e de qualquer seleção real.

**Decisão:** calibration-selection-v2 percorre a ordem histórica completa: fonte
PubMed/ECDC, estratos amr_enriched → hard_negative → random_source → boundary,
e, dentro da célula, (SHA-256 canônico de [seed, referência], prepared_id).
A referência é [source_id, source_document_id, source_document_version, prepared_id];
JSON canônico existente, seed aries-calibration-v1. Extração de helper compartilhado
preserva exatamente a fórmula e o desempate existentes; nenhum critério novo.
Aceitar candidato somente quando margens disponíveis e componente livre e o solver
exato S20 confirmar uma conclusão usando apenas candidatos posteriores, retirando
todo o componente aceito. Rejeitar uma escolha não retira alternativas posteriores
do mesmo componente. Agrupamento inclui pontes por inelegíveis.

**Optimalidade:** por indução, o prefixo admitido sempre tem conclusão factível.
Na primeira diferença em relação a outra seleção factível, o algoritmo aceita o
candidato preferido se e somente se existe conclusão; portanto nenhuma seleção
factível pode preferir candidato anterior que ele rejeitou. Isso define a seleção
lexicograficamente mínima das posições ordenadas, sem score, pesos ou conteúdo/label.
O solver decide existência residual, não fornece representantes ou quotas por célula.

**Contrato:** resultado calibration-selection-result-v2 separado dos manifests
v1/v2/v3, que permanecem legíveis e semanticamente intactos. Manifesto lógico
independe de instante/pasta; recibo de execução separado liga timestamp/software,
checkpoint e hash do manifesto. Verificador reabre evidências, valida restrições
e testa a impossibilidade de toda alternativa anterior rejeitada. Hashes detectam
alterações, não autenticam autorização. CLI exige opt-in e saída exclusiva privada.

**Consequências:** determinismo condicionado ao pool/desenho/ranking; mudança de
entrada exige nova execução. Custo potencialmente exponencial em componentes
multicélula, repetido no look-ahead; falhas de recursos são incomplete, não prova de
inviabilidade. Sem alteração Raw/Prepared/SQLite/NFC/evaluator/guia, dependência nova,
modelo ou revisão científica pós-hoc. Seleção não cria pacotes, anotação, agreement,
freeze, gold/splits ou P5. Método em [calibration-selection-v2.md](calibration-selection-v2.md);
resultados efetivamente verificados serão registrados em development.

## ADR-030 — Pacotes internos ligados à seleção S21 e checkpoint pré-anotação

**Status: ACCEPTED — tarefa S22, 2026-10-03; antes da geração real.**
P4-01B; FR-003, RR-002/007, NFR-002/004/005/006/007; AO-02/AO-05.

O exportador blind-annotation-package-v1 consome CandidateManifest legado e exige
redistribuição para texto. O resultado S21 tem outro contrato. Não converter S21
em manifesto cartesiano nem reinterpretar esse exportador. S22 autoriza uma ponte
explícita para **consulta acadêmica interna privada**, com storage, internal_display
e annotation_display verdadeiros por artefato, sem exigir redistribuição pública.

Preservar a allowlist de apresentação existente: example_id opaco, PreparedReference
exata, idioma, título/texto preparado, atribuição e referência opaca de governança.
Reutilizar example_id do candidato auditado; annotation_id continua sendo identidade
de uma futura resposta humana e não é criado pelo gerador. Ordem: lista S21, como o
exportador legado preserva a lista de entrada; mesma ordem A/B, sem permutação nova.
Ordem, atribuição e conteúdo podem revelar contexto editorial: não há garantia de
cegamento absoluto. Estratos, ranking e demais metadata técnica ficam no mapping privado.

Separar pacote lógico interno versionado, mapping de provenance, recibo/software e
readiness. O verificador reabre S21 e entradas auditadas; não chama o seletor. Como
o verificador de disco S21 exige seu snapshot src/config exato, executá-lo em cópia
temporária dos arquivos históricos cujos hashes conferem, sem modificar S21 ou seus
recibos. O processo é offline; arquivos novos S22 não pertencem ao snapshot S21.

Criação exclusiva privada, reabertura independente e replay são requisitos. Readiness
de engenharia não libera entrega nem rodada: novo checkpoint humano obrigatório.
Gerar pacotes não cria HumanAnnotation nem primeiro uso humano. Guia e protocolo
sem alteração semântica; regra de imutabilidade por primeiro uso humano preservada.
Importação de respostas do novo mapping não é implicitamente suportada pelas APIs
CandidateManifest antigas; integração futura deve ser explícita, sem inventar formulário.
Nenhuma aquisição, nova seleção, reposição, anotação, agreement, avaliação, freeze,
gold/split ou P5. N=60/margens/ranking/direitos/metas/ADRs anteriores preservados.

## ADR-031 — Checkpoint humano pré-anotação e integração explícita de respostas

**Status: ACCEPTED — infraestrutura S23, 2026-10-03.** A tarefa autoriza engenharia,
nunca aprovação do checkpoint real ou início de rodada. P4-01B; FR-003, RR-002/007,
NFR-002/004/005/006/007; AO-02/AO-05.

**Contexto:** S22 verificou pacotes internos, deixando autorização humana e integração
do mapping fora das APIs CandidateManifest. Readiness, decisão humana, anotação e
integração são estados distintos; nenhum implica agreement ou avaliação científica.

**Decisão:** estender annotation/ com checkpoint versionado PENDING/APPROVED/REJECTED
ligado à seleção, mapping, pacotes, versões/snapshots de guia/protocolo e rodada.
Inspeção produz somente PENDING e dossiê de fatos, sem julgamento de cegamento.
Uma decisão futura exige registro humano explícito, com autor por código, instante,
justificativa e referência ao checkpoint pendente, preservado em arquivo novo.
Hashes não autenticam pessoas nem representam assinatura ou homologação institucional.

Respostas futuras usam envelope de transporte explícito ligado ao pacote/checkpoint.
Cada registro contém os campos HumanAnnotation existentes, exceto PreparedReference,
resolvida exclusivamente pelo mapping privado. HumanAnnotation.from_mapping valida
tipos, versões, labels, rationale/needs_review e evidências; nenhum schema científico
concorrente. annotation_id é recebido obrigatoriamente do autor e validado pelo
identifier existente, com unicidade; não gerar UUID, contador ou hash novo. example_id
continua identificando o documento. Import oficial exige APPROVED persistido e
verificado, nunca booleano de CLI suficiente. A/B são integrados separadamente.

Import completo exige os 60 exemplos do revisor; diagnóstico detecta ausências sem
preenchimento. Draft válido continua draft e não fecha rodada. Histórico explícito
impede reimport/duplicações conhecidas, sem registry global fictício. Operador deve
preservar e fornecer histórico completo, como no protocolo anterior. Primeiro uso
humano válido, inclusive draft/needs_review, continua gatilho de imutabilidade;
integração registra evidências observadas, não inventa uso humano externo desconhecido.

**Consequências:** verificador histórico S22 usa fontes/configuração e snapshots
documentais conferidos por hash a partir do Git local, sem regenerar artefatos.
Sem alteração de HumanAnnotation, CandidateManifest, seleção, direitos, guia ou
evaluator. Fechamento/agreement/consenso seguem etapas posteriores explícitas.
S23 real termina PENDING, sem entrega, resposta, import, freeze, gold/split ou P5.

## ADR-032 — Ordens de apresentação independentes por reviewer e governança humana

**Status: ACCEPTED — decisão prospectiva S24, 2026-10-04, antes do primeiro uso humano.**
P4-01B; FR-003, RR-002/007, NFR-002/004/005/006/007; AO-02/AO-05. RR-003 científico
continua pendente. Autorização: tarefa S24 do autor/coordenador; não autoriza entrega,
anotação, import, agreement, consenso, avaliação, freeze, P5 ou commit/push/CI.

**Contexto:** S22 preservou a mesma ordem estruturada S21 em A/B, coerente com seu
contrato v1. O checkpoint S23 permaneceu PENDING; na revisão prospectiva S24 dessa
configuração identificou-se uma pista evitável de fonte/estrato/ranking. Efeitos de
sequência são risco documentado por [Mathur et al., EMNLP 2017](https://aclanthology.org/D17-1306/).
Não há anotação humana ou resultado observado que motive ajuste pós-hoc. A tarefa
S24 autoriza registrar REJECTED para liberação humana desta configuração S22,
preservando checkpoint PENDING original e a rationale canônica em novo registro.
Isso não invalida seleção, direitos, guia, protocolo, código ou hashes históricos.

**Decisão:** manter mapping S22 v1 como provenance canônica e criar
reviewer-presentation-plan-v1 privado + calibration-annotation-package-v2.
Somente schema de pacote, reviewer binding, ordem e hashes distinguem a nova geração;
itens preservam exatamente a projeção S22. Ordem crescente por (fingerprint JSON
canônico [reviewer-presentation-sha256-v1, aries-calibration-presentation-v1, slot A/B,
example_id], example_id). Não usar fonte/estrato/ranking/texto/label/prediction,
posição, RNG, relógio, path ou segredo. A=B falha explicitamente, sem fallback.

Invariantes: mesmos 60 S21/60 componentes, mesmas PreparedReferences, conteúdo,
direitos, task/guide/protocol, round=1 e margens 36/24 e 21/18/15/6; sem aquisição,
substituição, anotação ou novo schema científico. Verificador independente confere
permutação, monotonicidade das chaves, projeção integral e evidências históricas,
sem chamar builder/ordenador. Replay privado em pasta nova e auditorias invertidas.

Checkpoint novo preannotation-human-checkpoint-v2 vincula plano/pacotes S24,
binding histórico S22, predecessor REJECTED e governança. S24 implementa somente
inspeção/verificação PENDING/decision=null; não reinterpreta v1, não aprova e não
adapta implicitamente import S23 aos pacotes v2. Continuação exige tarefa explícita.

**Governança:** slots A/B, primeira passagem independente, sem discussão de casos
ou acesso às respostas alheias antes dos fechamentos individuais; sem LLM,
classifier, baseline, predictions ou sugestões automáticas. Orientação igual por
guia/protocolo e exemplos sintéticos/externos à amostra; nenhum dos 60 como treino.
Compreensão de inglês técnico necessária; familiaridade de domínio desejável, sem
certificação/score inventado. Cada slot recebe só seu pacote; mapping/plano ficam
coordinator-only; respostas separadas, sem ACL institucional implementada.

S15 contém designações históricas; não são confirmação operacional S24. A instrução
atual mantém confirmação de B, independência, orientação e enquadramento institucional
pendentes. O autor já tem código reviewer-A em S15, reutilizado no registro da
rejeição como identificador operacional, sem autenticação ou assinatura. Não se
inventa pessoa para B, nem se apaga o registro S15.

**Consequências/limites:** governança humana PENDING HUMAN CONFIRMATION, novo checkpoint
PENDING e Ready for Human Annotation=NO. Título/texto/atribuição/referência ainda podem
revelar contexto; permutação não garante cegamento, independência estatística ou
representatividade. S19 ECDC_CAPACITY_UNRESOLVED preservado e não impede esta calibração.
Nenhuma determinação automática de CEP/CONEP: confirmação institucional apropriada
é humana quando aplicável, especialmente se julgamentos de pessoa externa forem
coletados como dados de pesquisa. [Método/política S24](reviewer-presentation-and-human-governance-v1.md)
centraliza contratos, referências normativas, limites e comandos.

## ADR-033 — Rotulagem provisória por modelo separada da calibração humana

**Status: ACCEPTED — S25, decisão prospectiva do autor/coordenador, 2026-10-04.**
P4-01 parcial; FR-003, RR-002/007, NFR-002/004/005/006/007; AO-02/AO-04/AO-05.
RR-003 científico não é satisfeito por labels de máquina.

**Motivo:** permitir engenharia de classificação no protótipo enquanto a rodada
humana não foi liberada. S24 publicado é baseline; seus artefatos não são alterados.

**Decisão:** trilha privada machine-only separada, development-only / silver /
provisional; contratos próprios não reutilizam nem modificam HumanAnnotation.
Mesmo N=60 S21, projeções/direitos S22 e ordens S24, mesmos guia/protocolo. Sem
coleta, seleção, reposição ou alteração de ranking/margens. Rótulos devem ser
posteriormente aceitos, corrigidos ou substituídos por julgamentos humanos
apropriados; nunca ground truth humana ou base de métrica científica final.
Dois passes do mesmo modelo são no máximo process-separated model passes, não
reviewers humanos independentes; diagnóstico agregado não é agreement humano.
Sem executor/contextos defensavelmente separados, implementar harness e registrar
passes não executados, em vez de fabricar julgamentos ou isolamento.

**Prevenção de leakage:** labels/rationales privados não são apresentados aos
reviewers antes da primeira passagem humana, inclusive ao autor caso atue como A.
Não entram nos pacotes/orientação/mapping visível/documentação por item. Os 60 são
CALIBRATION/DEVELOPMENT, não holdout final. Ajuste de prompts/regras/modelos/thresholds
com esses exemplos impede usá-los como teste final independente. Avaliação final
exige referência humana e desenho prospectivo apropriado.

**Governança prospectiva autorizada:** Prof. Marcos Gonçalves Quiles é Reviewer B
operacional CONFIRMED BY COORDINATOR INPUT; não assinatura, autenticação ou anotação.
Reviewer A preservado, políticas de primeira passagem independente, orientação
comum e segregação DECIDED. Formalização institucional DEFERRED DURING MACHINE-ONLY
PROTOTYPE DEVELOPMENT; não waiver, dispensa, aprovação ou parecer jurídico.
REQUIRED BEFORE HUMAN DATA COLLECTION OR EXTERNAL/OPERATIONAL USE, subject to the
applicable institutional determination: inclui entrega oficial, respostas humanas,
participantes/especialistas externos, disponibilização pública/operacional e uso em
decisão/processo institucional. Essa pendência não bloqueia engenharia machine-only.

**Consequências:** S20–S24 históricos preservados. Checkpoint S24 PENDING e Ready
for Human Annotation=NO. Guia NOT FROZEN; sem primeiro uso humano, agreement,
consenso, avaliação, corpus humano, gold/splits/freeze, relevance-ci-v1 aplicado ou
P5. Sem mudança de provider/stack/OQ-002, banco, seleção ou evaluator. Contratos,
limites e estados efetivos centralizados no [método S25](provisional-machine-labeling-v1.md);
[execução](development.md#rotulagem-provisória-por-modelo--s25).

## ADR-034 — Executor local machine-only agnóstico ao modelo e seleção prospectiva

**Status: ACCEPTED por instrução explícita S26; fechamento local em 2026-10-05.**
Não seleciona provider/backend/modelo/família/quantização nem autoriza passes reais.

**Contexto:** S25 publicou harness e entradas A/B, sem executor nem labels. Escolher
modelo por preferência após resultados impediria justificar prospectivamente a escolha.
S20–S25, guia, direitos, margens, seleção e checkpoint humano são preservados.

**Decisão:** port MachineExecutor próprio, configuração por capabilities, execução
local/self-hosted, sem transmissão/fallback remoto, proveniência completa e outputs
provisórios segregados do fluxo humano. Indisponibilidade explícita, sem cloud.
G1–G12 não compensáveis; benchmark sintético independente dos 60; procedimento
pré-especificado com âncora e recibo exclusivos antes de observar candidatos reais.
Modelo/runtime/artefato concreto permanece OPEN. OQ-002 PARTIALLY RESOLVED.

**Ranking lexicográfico:** gates → zero violações críticas → erros de classificação,
needs_review, evidência, rationale → divergências same-seed, cross-seed, malformed,
falhas → peak RAM, peak VRAM, latência média, negativo do throughput, tamanho do
artefato → candidate_id canônico. Sem pesos. Falhas/exclusões/repetições e tratamento
de seed não suportada estão congelados no [contrato canônico S26](machine-executor-and-model-selection-v1.md).

**Consequências/limites:** stdlib, JSON privado, sem migração científica/SQL ou
adapter real. Oráculo sintético de evidência/regra é finito, não benchmark científico
ou referência humana. Procedure freeze agora; plano executável com candidatos e
hardware concretos será fechado antes dos seus benchmarks, nunca preenchido após
resultados. Hashes não autenticam declarações nem garantem determinismo universal.
Dados reais exigem direitos/gates/isolamento confirmados e tarefa futura explícita.
Nova decisão de modelo vencedor exigirá ADR e não decorre dos testes S26.

## ADR-035 — Provisionamento local, critérios mínimos e plano concreto de candidatos

**Status: ACCEPTED por instrução explícita S27, 2026-10-05.** Especialização
prospectiva de ADR-034; não reescreve contratos/resultados históricos.

**Decisão metodológica anterior ao host e inferência:** cenário A confirmado:
`review_errors` S26 já conta mismatch com o esperado. Projeção v2 usa
`needs_review_mismatch_count`, sem penalizar frequência bruta de abstenção.
Gates G1–G12 e proveniência válida precedem aceitação; limites zero para violações
críticas, malformed, falhas, classificação, mismatch de revisão, evidência e regra
de rationale nos 20 canários sintéticos. São exigências finitas de engenharia,
não estimativas de desempenho científico. Só elegíveis entram no ranking histórico;
nenhum elegível produz `NO_ELIGIBLE_WINNER`, winner=null. Nenhum relaxamento pós-output.

**Candidatos prospectivos:** SmolLM2-1.7B-Instruct e Qwen2.5-1.5B-Instruct, GGUF
Q4_K_M publicado pelos responsáveis, Apache-2.0, hashes/revisões fixados antes do
download. Host Intel x86_64/RAM observada favorece CPU e carregamento sequencial de
pesos de aproximadamente 1,1 GB. Duas famílias, nenhum ranking de qualidade ou
preferência prévia; busca limitada, não exaustiva. Runtime llama.cpp b11429, MIT,
binário oficial CPU; adapter próprio stdlib atrás de MachineExecutor.

**Rede/isolamento:** download explícito separado de execução. Bubblewrap com
namespaces novos, nenhum mount do corpus, ambiente limpo e conectividade externa
bloqueada, verificada dentro de cada processo. GPU não usada; VRAM desconhecida
não vira zero. Probes sintéticos próprios, distintos dos 20 e dos 60. Parâmetros
fixos, sem retries, reparo de JSON, tuning ou cloud. Receitas, stdout/stderr,
software e artefatos privados; diretórios S27 0700, arquivos 0600, executáveis 0700.

**Congelamento:** plano v2 somente após preflight válido, com âncora externa,
software snapshot, recibo, licenças, hardware, runtime/model/tokenizer/digests,
capabilities, configurações, prompt/schema/guia/protocolo, benchmark e aceitação.
Reabertura independente não chama builder, selector ou aceitação principal.
Mudanças posteriores exigem nova versão/âncora antes de resultados; hashes não
autenticam pessoa ou timestamp. Estado efetivamente verificado é registrado em
[development](development.md#provisionamento-prospectivo-de-candidatos--s27).

**Limites:** adapter S27 é restrito ao probe técnico; a integração do driver de
benchmark real exige tarefa própria e proveniência correspondente antes de executar.
O plano congela candidatos/configuração/transporte; não autoriza benchmark ou passes.
OQ-002 continua PARTIALLY RESOLVED, vencedor pendente de benchmark/novo ADR.
Sem labels reais, HumanAnnotation, entrega/liberação S24, agreement, avaliação,
freeze do guia/gold/splits ou P5; S19 UNRESOLVED preservado. Contrato canônico:
[provisionamento S27](machine-executor-candidate-provisioning-v1.md).

## ADR-036 — S28: execução real prospectiva separada do plano S27

**Status:** ACCEPTED para método/driver antes das respostas; resultado posterior
VERIFIED LOCALLY: NO_ELIGIBLE_WINNER, nenhum vencedor. **Origem:** tarefa explícita S28 de
2026-10-06, não decisão atribuída ao TCC original.

**Decisão:** preservar ADR-034/035, candidatos/configurações/transporte e plano S27;
criar software/binding S28 próprio com âncora externa posterior a testes/probes e
anterior aos 20 casos. JSON canônico prospectivo com replay byte a byte; recibos
fora do manifesto lógico. Verificador independente reabre as saídas privadas e
recalcula métricas, aceitação e ranking sem executar modelo/selector.

**Recursos:** rusage mede CPU/RAM. VRAM não mensurável é UNKNOWN/null. A exclusão S26
por custo ausente permanece válida; distinguir explicitamente esse bloqueio da
qualidade semântica observada. Não inventar zero nem modificar ranking para produzir
vencedor. Nenhum candidato abaixo da aceitação mínima pode vencer.

**Escalada:** somente NO_ELIGIBLE_WINNER aciona avaliação prospectiva de segunda fase;
vencedor elegível não aciona. Preferência gpt-oss-20b condicionada a artefato/licença
oficiais, capacidade local e preflight, novo plano/âncora antes de qualquer resultado.
Sem condições, preservar ausência de vencedor e registrar escalada não executada.
Não há critério alternativo de insuficiência pós-hoc. Detalhes e limites no
[contrato S28](machine-model-benchmark-and-selection-v1.md).

**Consequências:** 20 casos sintéticos × 3 seeds × 2 repetições por candidato;
nenhum uso dos 60, passes A/B, HumanAnnotation, evaluator, Wilson, entrega/checkpoint
humano ou P5. OQ-002 não é resolvida apenas pela implementação do driver. Resultados
observados registrados em [development](development.md#benchmark-local-prospectivo--s28),
sem reescrever os estados históricos S20–S27.

**Resultado observado S28:** 120 tentativas por candidato. Qwen: 76 malformed/critical,
32 erros de classificação, 4 mismatches de revisão, 44 erros de evidência e 32 de
rationale entre respostas válidas. SmolLM2: 120 malformed/critical; contadores
semânticos zero porque nenhuma resposta passou a validação, não por desempenho
perfeito. Ambos também têm 120 falhas de evidência de custo (VRAM UNKNOWN), com
zero falhas de processo. Conjunto elegível vazio; ranking/winner ausentes.
Escalada acionada pela regra já ancorada, porém segunda fase não executada: capacidade
local não demonstrada e medição de custo ainda pendente. OQ-002 continua parcialmente
resolvida / ESCALATION REQUIRED. Não houve relaxamento de mínimos ou ajuste dos casos.

## ADR-037 — Seleção do gpt-oss-20b como modelo inicial e política de execução

**Status: ACCEPTED BY COORDINATOR DECISION — S29, 2026-10-07.**
**selected_model = gpt-oss-20b. OQ-002 = RESOLVED / DECIDED.**

Após NO_ELIGIBLE_WINNER S28, o coordenador escolhe prospectivamente o modelo inicial
por decisão do projeto, sem nova competição. Open-weight, Apache-2.0, execução
controlada e capacidade pretendida para continuar o protótipo motivam a escolha.
gpt-oss não participou nem venceu S28; não existe superioridade demonstrada no
benchmark ARIES. Qwen/SmolLM2 e seus resultados permanecem intactos.

Especialização prospectiva de ADR-034/036: local primeiro; VM privada controlada
pelo projeto permitida quando faltar capacidade. Nenhuma API de modelo/SaaS ou
fallback automático. IaaS é processamento em infraestrutura de terceiro: registrar
provider/região e controles de transporte cifrado, storage privado, ausência de
endpoint público, egress bloqueado e retenção. Não editar ADRs anteriores.

Reutilizar llama.cpp b11429 CPU e port MachineExecutor; descriptor/política S29
próprios. Distribuição GGUF MXFP4 ggml-org com revisão/digest esperado fixados,
conversão não oficial OpenAI e versão da ferramenta desconhecida explicitamente.
Parâmetros prospectivos, Harmony compatível com tokens do artefato, JSON final
validado sem reparo e descarte de analysis; nunca persistir raciocínio interno.
Manifestos novos usam diretamente bytes JSON canônicos; históricos não reserializados.

**Readiness separada da decisão:** host observado sem margem, VM não fornecida.
Pesos completos/preflight/context dos 60/binding A/B pendentes; não inventar PASS,
não reabrir OQ-002. Nenhum passe/label real, mudança humana/científica ou P5.
[Contrato, evidências e limites S29](gpt-oss-20b-execution-and-readiness-v1.md).

**Complementação prospectiva S29, sem nova decisão de modelo:** Resource Semantics
v2 distingue execução, limite observado, completude e aplicabilidade de métricas.
CPU/offload=0 torna necessidade de VRAM NOT_APPLICABLE, sem mudar UNKNOWN físico;
RAM permanece aplicável. Falhas de saída futuras separam syntax/schema/contract;
`malformed` e ausência de VRAM históricos S28 não são recalculados. Descriptor e
proveniência S29 v2 preservam evidências v1; MODEL_SELECTION RESOLVED e
EXECUTION_READINESS PENDING independentes. Detalhes no contrato canônico S29.

## ADR-038 — Tentativa local protegida e prontidão operacional S30

**Status: ACCEPTED prospectivamente por instrução S30, 2026-10-08.**
A tarefa autoriza reavaliar empiricamente o notebook sem alterar o BLOCKED_CAPACITY
histórico S29. Mesmo gpt-oss-20b/revisão/digest e runtime b11429 CPU; nenhum novo
ranking ou modelo. `local_readiness/` separa aquisição integral, perfis técnicos
reduzidos versionados, cgroup/systemd + bubblewrap e contagem exata dos inputs.

Memória limitada com reserva operacional, swap zero, timeout/cancelamento por unidade,
concurrency=1 e mmap; escalada 2k/8k/32k condicionada à segurança observada. Resultado
reduzido não promove prontidão de 32k. Resource Semantics v2 preservada; Intel Arc
compartilhada não é RAM adicional. Probes somente artificiais; os 60 só podem ser
processados pelo tokenizer com direitos reabertos. Nenhum stdout/analysis persistido.

Gates de pesos/runtime/preflight/contexto/ambiente antecedem binding e âncora; não
criar binding fictício. VM privada parametrizável sem fornecedor escolhido nem
transmissão antes de autorização/controles concretos. Sem SDK, SaaS, fallback,
passes A/B, ciência, P5 ou alteração dos contratos científicos/históricos.
[Método](gpt-oss-local-provisioning-v1.md), [receita VM](s30-private-vm-recipe.md).

## ADR-039 — Extração funcional paralela com evidência literal

**Status: ACCEPTED por instrução S32-P, 2026-10-08.**
Adicionar contratos próprios e port Extractor sobre PreparedDocument e classificação
existente, sem modificar S11/S12. Baseline lexical pequena, eventos por gramática
conservadora, resultados JSON privados independentes; reabertura dos bancos somente
leitura. Nenhum filtro por relevância para a demonstração dos oito S31-P.1.
FR-004/A06 recebe uma fatia técnica experimental; P5-01 científico permanece NOT
STARTED conforme limite explícito da tarefa. Não resolve OQ-010, não cria ontologia,
alertas, normalização clínica, LLM ou infraestrutura de produção. Alternativa futura:
adapter substituível após decisão/avaliação própria. [Contrato e regras](functional-extraction-v1.md).

## ADR-040 — Adaptador Classifier experimental em VM privada

**Status: ACCEPTED por instrução explícita S37-GCP, 2026-10-09.** Especialização
prospectiva da VM privada permitida por ADR-037; não reinterpreta S27–S30.

`experimental/s37_gcp/` implementa Classifier S12 com HTTP stdlib, prompt e parser
próprios, fora do fingerprint recursivo src/aries S35. Apenas três snapshots
artificiais pré-especificados são admitidos. Sem mudança em PreparedDocument,
ClassificationResult, baselines, pipelines, UI ou verificadores históricos.

GCP/us-central1-a é o ambiente experimental fornecido nesta tarefa; não escolha
de deploy de produção ou fallback SaaS. VM existente CPU-only, SSH/IAP/loopback,
chave privada, nenhuma nova infraestrutura. Start exige autorização específica,
checks de custo e desligamento confirmado no final. Endpoint alias não atesta GGUF
ou build: verificação operacional separada continua necessária.

JSON final validado com identidade, labels, motivos e spans literais; falhas são
ClassificationError, não abstenção/negativo. Zero retries de geração, sem reasoning
persistido. Plano e resultados privados próprios não são bindings A/B históricos.
Modelo permanece decidido em S29, nenhum novo ranking/ciência/P5. Contratos,
operação e limites em [experimental-gcp-classifier-v1.md](experimental-gcp-classifier-v1.md).

## ADR-041 — Seleção prospectiva sobre admissão funcional existente

**Status: ACCEPTED por instrução S37-P, 2026-10-15, antes da implementação.**
`functional_classification.admit` já persiste RawDocument em ARIE/1 e um registro
por identidade/versão em `items/`, com resolução de direitos verificável. Esse par,
e não a presença de texto ou de ClassificationRun, será a entrada prospectiva.
Seleção determinística e execução serial ficam em `extensions/s37_p/`, fora do
fingerprint recursivo histórico `src/aries`; nenhuma migração ou dependência nova.
Reutilizar diretamente S11/S12/S32–S34 e a validação do read model S35 quando houver
PreparedDocument. Falha anterior à preparação tem envelope próprio, sem identidade
preparada inventada. Bundles prospectivos não são binariamente compatíveis com S35.

Plano privado explícito precede execução. Consulta revalida admissão, direitos,
exclusões, software e todos os contratos sem reexecutar análise. Falhas esperadas
de processamento interrompem o documento; corrupção, mudança das entradas ou erro
inesperado invalidam o lote. Timestamps reais são preservados; comparação lógica
normaliza referências derivadas do timestamp por nós simbólicos verificáveis, sem
alterar contratos ou hashes históricos. Demonstração exclusivamente sintética;
sem aquisição, LLM, alertas ou promoção científica. Contrato detalhado será mantido
em `docs/functional-prospective-selection-v1.md` nesta alteração.

## ADR-042 — Fundação frontend independente e consulta S38

**Status: ACCEPTED por instrução S39-UI, 2026-10-15.** Decisão de engenharia
prospectiva, não atribuída ao TCC I nem alteração dos protocolos científicos.

S36/S38 provaram consulta e rastreabilidade, mas sua adaptação de DOM/JavaScript
global e assets compartilhados não oferece a organização modular necessária à
aplicação duradoura. Preservá-los como consumidores/verificadores históricos e
criar `frontend/`, com build próprio e nenhuma alteração em seus contratos.

Adotar React 19, TypeScript 5.9 strict, Vite 8, Tailwind 4, React Router 7,
TanStack Query 5, Lucide e Radix Dialog para a navegação móvel acessível.
Versões exatas e dependências transitivas no package-lock; Node 22.17 verificado.
TypeScript 5.9 está dentro da faixa suportada pelo typescript-eslint escolhido;
jsdom 26 atende o Node local. ESLint 10, Vitest 5, Testing Library e Prettier 3
compõem a qualidade independente do runtime Python, que continua stdlib.

Zod 4 valida a projeção consumida dos três endpoints e deriva os tipos TS,
reduzindo duplicação entre tipos e validação das etapas/resultados opcionais.
Não reproduz validação científica: campos não consumidos são descartados da
projeção; integridade, direitos e proveniência continuam no backend. Contrato
inesperado ou origem/identidade incorreta bloqueiam a apresentação.

Alternativas: expandir a demo manteria acoplamento ao DOM legado; Next/SSR e
backend novo acrescentariam operação sem consumidor necessário; validação manual
duplicaria tipos de múltiplas estruturas aninhadas. shadcn não é gerado neste
incremento: componentes HTML próprios com consumidores concretos e Radix para
foco/modal são suficientes. Sem biblioteca de gráficos, CDN, fonte remota,
framework de agentes ou infraestrutura adicional.

Fluxo de desenvolvimento: browser → Vite loopback → apenas três GET/HEAD `/api/`
→ S38 loopback → query S35 ou S37-P. Guard local verifica Host literal, Origin e
Fetch Metadata antes de reescrever Host/Origin para o destino loopback explícito.
Sem CORS permissivo, transporte de cookies, fallback de dados ou acesso a arquivos
privados pela UI. Fonte explícita, `selection_key` preservada no prospectivo,
cancelamento e cache só em memória; revalidação falha oculta dados anteriores.

Consequências: design system, navegação e testes modulares evoluem sem alterar
fingerprints históricos; há custo adicional de dependências JS, atualização de
lockfile e comandos de qualidade próprios. O Quality atual só cobre Python;
checks frontend são locais nesta entrega, integração ao CI pendente antes da
publicação. O build estático é produzido, mas não há servidor de produção,
autenticação institucional, isolamento multiusuário ou deploy. Hospedagem futura
de assets/API na mesma origem exige decisão própria; Vite não é servidor público.

Escopo, operação e limites em [frontend/README](../frontend/README.md),
[design system](../frontend/DESIGN_SYSTEM.md) e
[verificação](development.md#fundação-do-frontend--s39-ui).

## ADR-043 — Comparação experimental por snapshot preparado exato

**Status: ACCEPTED por instrução S39-P, 2026-10-16, antes da implementação.**
Criar `extensions/s39_p/`, independente de FunctionalAnalysisResult e dos bundles
S31/S35/S37. O port Classifier S12 é suficiente; os consumidores históricos
instanciam e validam políticas baseline específicas e não devem ser relaxados.
Cada método recebe o mesmo PreparedDocument integral, incluindo created_at,
runtime e hashes. Plano prospectivo fixa entrada, direitos, método/configuração,
política de falha e software; recibos preservam timestamps reais separadamente.

A admissão deste incremento é exclusivamente de fixtures autorais em allowlist
exata. Os três snapshots GCP não são admissões S31: source_id sintético e ausência
de external_id não permitem fabricar registros de direitos PubMed/ECDC. Usar
RawDocument/PreparedDocument e RightsRecord S15 em envelope privado próprio;
não criar outro contrato de permissões. Alteração/revogação bloqueia execução e
consulta. Outras entradas dependem de autorização e extensão prospectiva própria.

Registro fechado: RULE_BASELINE executa o componente existente; LLM_EXPERIMENTAL
exercita o adapter v2 com transporte simulado, reabre recibos históricos compatíveis
ou registra bloqueio de autorização. Nenhum transporte live é construído nesta
extensão. Simulação, reabertura histórica e execução baseline são proveniências
distintas; modelo/runtime observados permanecem ausentes na simulação.

Falhas esperadas de método preservam o outro resultado; corrupção de entrada,
software ou saída com identidade divergente e erro inesperado invalidam o lote.
Arquivos parciais não recebem recibo de conclusão válida. Consulta não classifica.
Sem migração, dependência, UI, aquisição, novo método científico ou promoção de
gates. Concordância/divergência descritiva não mede acerto. Contrato canônico:
`docs/experimental-classifier-comparison-v1.md`.

## ADR-044 — Supervisão prospectiva separada do registro S39

**Status: ACCEPTED para engenharia S41-P, 2026-10-19; LIVE NOT AUTHORIZED.**
A tarefa autoriza implementar/testar offline um caminho prospectivo, sem alterar
históricos, direitos ou métodos científicos. S39 rejeita LIVE e sua evidência de
direitos exclui inferência live. Mudar essa allowlist ou seus arquivos invalidaria
recibos/fingerprints. Escolha: extensão irmã `extensions/s41_p/`, envelope e
registro próprios, mantendo S39 literalmente intacto.

Reutilizar Raw/Prepared/Reference, RightsRecord, Classifier/S12, baseline, prompt,
parser e HttpTransport v2/v1. Só os três snapshots autorais exatos. Novo grant
prospectivo referencia direitos anteriores e exige novos RightsRecord por artefato
e finalidade/ambiente explícitos; nunca sobrescreve nem concede permissão histórica.
Autorização local declarativa, específica por plano/hash/modo e expiração, é
fornecida pelo responsável. Validação estrutural não autentica pessoa nem licença.

Separar plano, autorização, transporte, controle operacional e persistência.
LIVE desabilitado por padrão e sem fallback; subprocesso spawn permite cancelar
geração sem alterar timeout/parser histórico. Interface SessionControl impõe
preflight, observação e encerramento, com watchdog independente requerido. Não
entregar implementação GCP neste incremento offline; seu retorno limitado,
segurança, orçamento e shutdown precisam de implementação/ensaio próprios antes
de aprovação live. Não confundir fixtures com observações efetivas do guest.

Recibos e tentativas privados têm proveniência, hashes, limites, tempos, estados
e encerramento; reabertura sem análise revalida direitos e contrato S12. COMPLETE
significa sessão registrada, não aprovação científica das respostas. Não há novo
banco, framework, dependência, frontend, evaluator ou critérios científicos.

Alternativas rejeitadas: relaxar o registro S39 reinterpretaria estados históricos;
copiar o adapter/parser duplicaria contratos; um thread de geração não forneceria
cancelamento forçado local. Consequência: novo envelope/controle a manter e lacuna
operacional GCP explícita, com testes offline em vez de alegação de prontidão live.
[Contrato e GO/NO-GO](prospective-live-supervision-v1.md),
[evidências](development.md#supervisão-prospectiva-offline--s41-p).

Aplicação posterior S42-P: [controle operacional GCP](gcp-operational-control-v1.md)
em extensão irmã concretiza essa interface com comandos limitados e watchdog
local destacado. Nenhuma decisão científica ou contrato S41 é substituído.
Testes offline e consulta administrativa não equivalem a ensaio de start/stop;
autorização e verificação operacional real continuam pendentes.

## ADR-045 — Orquestração funcional LangGraph e recuperação local

**Status: ACCEPTED por instrução S42-M, 2026-10-19.** Adotar StateGraph real em
extensão independente, reutilizando componentes S11/S12/S32–S34 e validação S35/S37.
Não envolver um executor monolítico nem criar framework paralelo. Estado tipado,
arestas condicionais, falhas explícitas e envelope privado próprio conservam os
contratos e fingerprints históricos. Classificador e sumarizador seguem baseline.

FAISS IndexFlatIP realiza recuperação lexical local sobre quatro fragmentos
autorais versionados. Não baixar embeddings/modelos. Preservar fonte, direitos,
consulta e hashes, retornando contexto em campo independente: baseline não aceita
contexto e não será modificada para recebê-lo. Recuperação não equivale a geração
RAG nem a confirmação científica. Não implementa A07 ou validação humana.

LangGraph/faiss-cpu/numpy e transitivas têm versões fixadas em manifesto próprio,
incluído nas dependências de desenvolvimento para a suíte. O core continua stdlib.
langchain-core é transitiva necessária; não adicionar LangChain completo sem
consumidor. LangSmith transitivo não autoriza telemetria: tracing desativado.

Rejeitados: reescrita dos componentes, alteração de bundles históricos, novos
bancos/filas, CrewAI, infraestrutura distribuída e contexto injetado implicitamente.
Consequências: ambiente da extensão possui dependências externas; consumidor LLM
exigirá contrato/validador prospectivo separado da identidade baseline validada
por S35. Essa integração não concede autorização cloud ou científica.
[Contrato, falhas e continuidade](functional-multiagent-graph-v1.md).

## ADR-046 — Agentes contextuais em envelope experimental

**Status: ACCEPTED por instrução S43-M, 2026-10-19.** Evoluir a topologia S42
com injeção opcional de nós A05/A06/A08 e mensagens langchain-core existentes.
Separar contexto complementar de evidência documental; validar direitos, versão,
identidade e orçamento antes de encaminhar fragmentos literais aos consumidores.
Manter recuperação lexical: nenhum embedding semântico local demonstrado.

FunctionalAnalysisResult valida identidades baseline e S34 exige extrator
histórico. Portanto, persistir envelope prospectivo próprio com contratos
individuais S12/S32/S33, sem renomear resultados experimentais como baseline.
Adaptador A09 responde BLOCKED até existir política compatível; não fabrica score.
Reutilizar parse_final/locate v2 sem ampliar allowlist GCP. Mensagens separadas
permitem futura porta de executor autorizado; agora somente SIMULATED.

Alternativas rejeitadas: segundo StateGraph, alteração dos contratos históricos,
falsa identidade de extrator, inferência cloud implícita e embeddings baixados.
Consequências: projeção experimental não é bundle S35/S37; reabertura exige
software correspondente. Edição autorizada do construtor S42 muda seu fingerprint;
recibos históricos permanecem imutáveis e são verificáveis com código publicado.
Prioridade/LLM reais continuam lacunas, não falhas ocultas nem sucesso científico.
[Contrato, modos e demonstração](contextual-multiagent-offline-v1.md).

## ADR-047 — Encerramento independente em camadas e ensaio sem geração

**Status: ACCEPTED para preparação S43-P, 2026-10-20; camada administrativa
EXERCISED, timer guest NOT DEPLOYED, REHEARSAL/LIVE BLOCKED.** O watchdog local S42
não sobrevive necessariamente a suspensão,
energia ou rede do host; o timer guest histórico de quatro horas excede a janela e
não cobre falha total do guest. Adotar três camadas proporcionais: prazo absoluto
Compute Engine `terminationTime` com `instanceTerminationAction=STOP`, timer guest
relativo ao boot de 55 minutos e watchdog local existente. `TERMINATED` observado
administrativamente permanece a única confirmação final.

Reutilizar `extensions/s42_p/cloud.py` como único boundary GCP. A preparação gera
comando estruturado, nunca o executa implicitamente. Plano e aprovação vinculam
identidade numérica, selfLink, UTC, janela, reserva, custo, scheduling anterior e
hashes esperados. Configuração preexistente ou mudança concorrente é NO-GO.
Readback independente precede start; em RUNNING, conferir também o campo REST
output-only `resourceStatus.scheduling.terminationTimestamp`. Somente ausência
desse campo pode ser observada novamente dentro do orçamento existente e antes de
SSH; formato ou valor divergentes falham imediatamente. Ação DELETE é proibida.
Rollback só depois de TERMINATED e com restauração exata do fingerprint anterior.

Versionar novas unidades guest sem reescrever o timer histórico. `OnBootSec=55min`
com poweroff oneshot é um teto complementar; prazo administrativo específico pode
encerrar antes. Atestar active/enabled, próximo disparo monotônico e hashes instalados.
Hash do repositório é expectativa, nunca evidência de implantação.

O primeiro uso operacional será sessão própria sem geração: reutiliza os gates,
SSH/IAP, probe e readiness S42, mas não `run_session()` ou Classifier. Implantação
das proteções ocorre antes e sob plano/autorização próprios. Piloto LIVE exige
outro plano e outra autorização após o ensaio. Alternativas rejeitadas: confiar
somente no host; aceitar o timer de quatro horas; usar apenas maxRunDuration contado
de RUNNING; rollback automático ativo; e combinar ensaio/piloto silenciosamente.

[Contrato, riscos e gates](s43-p-independent-shutdown-and-rehearsal-v1.md).


## ADR-048 — Embeddings locais e envelope semântico S48

**Status: ACCEPTED para o incremento S48, 2026-10-23.** A tarefa exige embeddings
reais locais e permite aquisição após verificar permissões/licença. Selecionar
sentence-transformers/all-MiniLM-L6-v2 na revisão
`1110a243fdf4706b3f48f1d95db1a4f5529b4d41`, export ONNX oficial, CPU, dimensão
384, média por attention mask e L2 conforme módulos declarados do modelo.
Licença Apache-2.0; artefatos e runtimes fixados. Não assumir qualidade biomédica
ou multilíngue; BioBERT/SciBERT não são substitutos automáticos de sentence embeddings.

Reutilizar FAISS IndexFlatIP e build S42, sem segundo grafo. Preservar lexical,
baselines e parsers históricos. Envelope privado S48 associa fontes/direitos,
chunks/vetores, query, mensagens, acesso textual e saídas SIMULATED. Grant explícito
S48 não modifica RightsRecord nem autorizações históricas. Não carregar índices
binários/pickle não confiáveis; JSON limitado e verificado, índice em memória.

Alternativas não adotadas: framework de embeddings maior sem necessidade,
novo serviço vetorial, aquisição de corpus, consumo generativo implícito e falsa
identidade baseline. O impedimento de download no escopo S43-M permanece histórico;
a aquisição S48 é prospectiva e não concede autorização generativa/cloud.
Consequências: duas dependências diretas novas, pesos privados separados, teste real
opt-in, limites de inglês/contexto e verificador correspondente ao software.
[Seleção, contratos, testes e riscos](s48-semantic-rag-v1.md).

## ADR-049 — Workload generativo prospectivo no supervisor e grafo existentes

**Status: ACCEPTED; A05 LIVE parcial observado, referência v2 verificada offline;
A06/A08 LIVE pendentes, 2026-10-24.**
S41 histórico supervisiona três classificações autorais isoladas; S48 admite apenas
SIMULATED. Contexto e tarefas A06/A08 exigem finalidade, mensagens e grant próprios.
Não ampliar silenciosamente a allowlist histórica nem reutilizar sua aprovação.

Adicionar hooks opcionais de workload/worker S41, carregamento de plano S42 e portas
S48. S49 compõe o mesmo StateGraph e lifecycle, com três slots de tarefas sobre uma
entrada autoral. Envelope/versionamento e aprovação novos vinculam fonte, contexto,
software e parâmetros. A05 usa S37-v2; A06/A08 usam os validadores S43/S32/S33.
A08 seleciona frases literais completas, não produz paráfrase não verificável.

Defaults, contratos públicos e resultados históricos permanecem intactos. Mudanças
de software invalidam planos novos que não incorporarem fingerprints atuais;
verificação histórica deve usar código original. Alternativas rejeitadas: segundo
grafo/supervisor, expansão implícita do grant, identidade S33 em saída generativa,
fallback e reapresentação do replay S41 como resultado contextual novo. Nenhuma
decisão científica ou autorização cloud decorre desta ADR.

A sessão v4 demonstrou que a instrução genérica para listar referências fornecidas
não impediu o modelo de produzir um par inexistente. A decisão prospectiva mínima
mantém o parser fail-closed e adiciona uma projeção canônica explícita
`allowed_context_references`, com cópia literal de `id`/`sha256` e conferência
pré-POST. Não há fuzzy matching, substituição, remoção silenciosa ou convalidação
por similaridade. Planos posteriores precisam incorporar o novo fingerprint e a
identidade `s49-exact-context-reference-v2`; a sessão v4 permanece imutável.
[Contrato e limites](s49-generative-convergence-v1.md).

## P0-B1-T — decisão prospectiva local

Em 29/10/2026, autorização específica permitiu [recuperação multiconsulta](multi-query-retrieval-v1.md),
com estratégia explícita opt-in no grafo S48, contratos e fingerprints próprios.
Reutiliza a topologia estabelecida pelas ADRs 045/048/049; não as reescreve.
RRF normalizado e política 210/35 são escolhas de engenharia sem validação científica.
Schemas históricos não são ampliados para aceitar novas provas. Sem S52 ou LIVE.

## ADR-050 — Pacote de sessões pré-autorizadas e limpeza do scheduling da própria sessão

**Status: ACCEPTED pelo responsável em 12/11/2026; implementado e verificado offline;
não executado LIVE.** A C1-v2 exige um shutdown confirmado por documento: o ledger
só admite a sessão seguinte depois de `TERMINATED`, que exige a VM parada. Reutilizar
a VM entre documentos exigiria produtor novo e uma condição C1-v3. O custo repetido,
porém, estava nas decisões por sessão, na Recovery A e na espera pela expiração do
scheduling, não no boot.

Decisão: (1) cada sessão de pacote limpa o próprio scheduling, ainda válido, depois
do STOP confirmado, com autorização emitida junto com a do S43, uma única mutação e
leituras independentes; scheduling expirado continua sendo Recovery A; (2) um único
ato humano aprova N decisões de sessão concretas (`s51-c1-session-pack-v1`), cada
uma `HUMAN_DECISION` com plano S43, lease e desafio próprios, válida para o próximo
rank pendente da faixa aprovada; a admissão exige o prefixo selado na emissão e só
sessões do próprio pacote depois dele; (3) um slot só começa se couber o pior caso de
um documento inteiro antes do STOP lógico.

Preservados: produtor C1-v2, ledger, manifesto, checkpoints, recibos, S41, S42,
`s43_p/safety.py` e `recovery_operational.py`, dossiê v2 e comparabilidade C0 × C1-v2.
Alternativas rejeitadas: reutilizar a VM na C1-v2 (exige C1-v3 e reexecução dos ranks
1–2), decisões geradas por software sem ato humano, janelas fixas pré-aprovadas sem
corte de admissão, e reinterpretar `allow_set_scheduling` como autorização de limpeza.
[Contrato](s51-b-c1-session-pack-v1.md), [avaliação](s51-b-c1-batching-feasibility-v1.md).

## ADR-051 — Executor diagnóstico F em pacote separado com envio único por item

**Status: IMPLEMENTADA sob a autorização de desenvolvimento do F1 (13/11/2026) e
verificada offline; não executada LIVE.** A retenção e o agrupamento só passam a valer
quando o responsável assinar a decisão diagnóstica, no F2.

Contexto: o diagnóstico F precisa reenviar, uma vez, as 12 requisições seladas que
falharam na C1-v2, sem tocar no lote encerrado. Duas assinaturas da C1 cobrem pacotes
inteiros: o produtor (`runner_implementation`, `3e823d85…`) e a assinatura das sessões
(`s51_b_c1_operational.driver.implementation`).

Decisão:

1. **Pacote próprio**, `extensions/s51_b_c1_diagnostic/`, que importa sem alterar S41,
   S42/S43, S49, o produtor C1-v2 e o código das sessões C1. Tem assinatura própria,
   que inclui o produtor.
2. **Decisão diagnóstica derivada do lote selado**
   (`s51-c1v2-f-diagnostic-authorization-v1`):
   - exatamente as falhas seladas, cada uma com o `request_sha256` reconstruído e a
     contagem exata de tokens;
   - grupos de 3;
   - um envio por item, sem retry;
   - retenção local da resposta bruta;
   - validade limitada pela autorização GCP.
3. **Registro com claim exclusivo por item** antes do transporte. Um item reivindicado
   nunca é reenviado.
4. **Campanha que espelha o ADR-050**, com decisão de execução v2 por sessão. A sessão
   para antes do claim quando a observação remota falha, e a campanha só segue após
   sessão completa ou aborto sem claim.

Preservados: produtor, lote, ledger, checkpoints e recibos da C1-v2, o ADR-050, os
contratos S41/S42/S43/S49 e a revisão Q. Os resultados ficam fora dos denominadores da
C1-v2.

Alternativas rejeitadas:

- módulo dentro de `s51_b_c1_operational`, que mudaria a assinatura das sessões seladas
  (correção do F0 §7);
- reaproveitar o lote e o ledger da C1, que exigiria reabrir ranks selados;
- 12 sessões de 1 chamada, que custam cerca do dobro de VM;
- repassar à reserva os itens de sessões parcialmente consumidas, em vez de parar para
  revisão.

[Contrato](s51-b-c1-c1v2-f1-diagnostic-executor-v1.md).

## ADR-052 — Produtor C1-v3 em pacote próprio com fases A06/A08 e variantes de validação

**Status: ACCEPTED pelo responsável em 14/11/2026 (UTC); E2 não iniciada; nada
executado.** Deriva do [pré-registro E1](s51-c1v3-preregistration-e1-v1.md), congelado
em 2026-11-14T00:21Z com SHA-256 `dcd3087d2a3bd0852deac481b288f52e29006d55d96235e39ee5fd6ff80e6254`. A discussão E0 está na
[proposta de desenho](s51-c1v3-design-proposal-v1.md). A aceitação é documental: não
autoriza inferência, operação GCP nem despesa.

**Contexto.**

A C1-v3 é uma condição experimental nova sobre o E23, voltada aos agentes A06 e A08.
Ela precisa:

- de prompts novos (H1, H3) e de variantes de validação (V1, V2) aplicadas às mesmas
  respostas;
- de chamadas A08 que dependem da saída A06 de cada variante;
- de retenção das respostas para auditoria e reaplicação offline.

A C1-v2 está encerrada. Seu produtor (`runner_implementation`, `3e823d85…`) e a
assinatura das sessões C1 (`s51_b_c1_operational.driver.implementation`) calculam o
hash de pacotes inteiros, como já registrado na ADR-051. Por isso nenhum arquivo novo
pode entrar nesses pacotes.

A infraestrutura operacional está comprovada em LIVE:

- S41 (supervisão);
- S42/S43 (controle de sessão, scheduling, watchdog, STOP, limpeza);
- S49 (`LiveExecutor`, preflight exato);
- pacotes ADR-050;
- padrões do F, ADR-051: claims por item, campanha de até 3 itens independentes por
  sessão, entrypoint versionado, retenção privada.

**Decisão.**

1. **Pacote próprio**, `extensions/s51_b_c1v3/`, com assinatura de software própria que
   inclui o produtor C1-v2 importado, sem mudanças, onde reaproveitado. Nada é
   acrescentado a `s51_b_c1`, `s51_b_c1_operational` ou `s51_b_c1_diagnostic`. Testes
   verificam que as três assinaturas existentes continuam iguais. O hash do E1
   congelado é gravado na decisão C1-v3 e conferido pelo produtor.
2. **Reaproveitamento sem redesenho:**
   - S41 `workflow.run`;
   - controle de sessão da C1 (`DocumentControl`, só com o `load_plan` restringido,
     como no F);
   - `session_evidence`, `cleanup_scheduling`, `wait_operations_settled`,
     `failure_code`;
   - S49 `LiveExecutor` com preflight exato;
   - `verify_gcp_runtime`;
   - validação e montagem de parâmetros dos pacotes ADR-050;
   - parser e validadores originais da C1-v2, usados como variante P.

   O que for genérico no F (claims exclusivos, estados de item, campanha) é reutilizado
   por importação quando a interface servir. Caso contrário, é reproduzido no mínimo
   necessário, sem mudar o F.

   **Análise e Q-v2** ficam num script novo (`scripts/s51_c1v3_analysis.py`), que
   importa os auxiliares existentes. Assim, os bytes de
   `scripts/s51_c1v2_offline_analysis.py` e os hashes registrados na proveniência do
   F4 (`5fc2d799…`) e da revelação Q ficam inalterados. O protocolo e as instruções
   Q v1 continuam selados.
3. **Prompts versionados** H1 (A06) e H3 (A08) no pacote novo, com exemplos só
   sintéticos, sem texto do E23. Os prompts S49 e C1-v2 não mudam.
4. **Duas fases.**
   - Fase A06: itens independentes, com o A05 selado da C1-v2 como upstream.
   - Passo offline: desfechos por variante e upstreams A08.
   - Fase A08: um item por par distinto (documento, `request_sha256`).
   - Até 3 chamadas por sessão, com os limites S41/S49 e o encerramento supervisionado
     intactos.
5. **Deduplicação por hash exato da requisição A08.**
   - Todas as variantes emitem o resultado A06 com a **mesma identidade de produtor**,
     e a variante fica só no registro de auditoria.
   - Sem isso, extrações idênticas teriam hashes diferentes, porque a requisição A08
     embute o resultado A06 completo.
   - A verificação conceitual com o código real (E1, seção 8) confirmou o seguinte:
     - cópia idêntica dá o mesmo hash;
     - `version`, `mention_id`, ordem das menções ou uma marca `PARTIAL` no resultado
       mudam o hash;
     - `created_at` é removido da requisição.
   - Por isso a E2 deve garantir e testar quatro condições:
     - identidade comum de produtor;
     - ordem original preservada por V1;
     - nenhum metadado de variante dentro do resultado;
     - auditoria V2 fora de `normalized`.
   - O teto de 52 chamadas da P·r1 fica **condicionado** a essa verificação (máximo
     absoluto de 65 sem deduplicação).
   - Se o passo offline contar mais de 39 pares A08, ou mais de 3 num documento, a
     campanha para antes da fase A08, para revisão.
   - Diferenças legítimas de conteúdo nunca são suprimidas.
6. **Variantes de validação como funções puras**, aplicadas às respostas retidas:
   - **P:** o validador original da C1-v2.
   - **V1:** descarte em cascata com registro. Um evento cuja menção ligada foi
     descartada é descartado inteiro, e o vínculo nunca é removido sozinho. Se todos os
     elementos propostos forem descartados, o resultado é `REJECTED_ALL_DISCARDED`.
   - **V2:** só U+2010/U+2011 → U+002D, de um caractere para outro; só após
     `EVIDENCE_NOT_FOUND`; só com ocorrência única; texto da fonte, citação do modelo,
     posição, transformação e vereditos antes e depois registrados; marcação
     `MATCH_AFTER_TYPOGRAPHIC_NORMALIZATION`.
   - JSON ambíguo nunca é reparado.
7. **Retenção e rastreabilidade.**
   - Resposta bruta, usage e duração retidas localmente, de forma privada (0600, escrita
     única, fora do Git), com o SHA-256 no desfecho.
   - Proveniência por resultado: produtor, variante, requisição, resposta, vereditos,
     descartes.
8. **Limites operacionais.**
   - Claim exclusivo antes do transporte.
   - **Zero retry** de item reivindicado.
   - Repetição só de sessão abortada antes do primeiro claim, uma vez por campanha.
   - Teto de chamadas fixado por uma decisão C1-v3 própria, no molde da decisão
     diagnóstica F, com variantes inelegíveis se o orçamento cortar pares.
   - Os limites S41/S49 não mudam.
9. **C1-v2 preservada.** Nenhuma reexecução nem escrita em artefatos C1-v2, E23, Q ou
   F; reabertura só pelos validadores canônicos.

**Consequências.**

- A comparação C0 × C1-v2 × C1-v3 fica possível no E23 sem tocar nos resultados
  selados.
- Os efeitos do prompt e do validador podem ser separados sobre as mesmas respostas.
- O código novo fica restrito a: prompts, variantes de validação, fases e
  deduplicação, decisão C1-v3, e um script de análise próprio para o Q-v2 e as
  classes.
- A montagem por vaga repete o padrão do F.
- Custo operacional: até 85 chamadas e 36 sessões no teto (pré-registro, seção 18),
  com orçamento aprovado à parte.

**Alternativas rejeitadas.**

| Alternativa | Motivo da rejeição |
| --- | --- |
| Estender `s51_b_c1` ou `s51_b_c1_operational` | Mudaria as assinaturas seladas da C1 |
| Uma sessão por documento com A06 e A08 juntos | Várias entradas A08 por documento excederiam 3 chamadas por sessão |
| Validar as variantes ao vivo, com chamadas separadas por variante | Custo maior e respostas diferentes impediriam atribuir o efeito ao validador |
| Uma chamada A08 por variante, sem deduplicação | Chamadas redundantes para upstreams idênticos |
| Remover só o vínculo de evento inválido em V1 | Mudaria a semântica da relação |
| Normalização tipográfica ampla ou correspondência aproximada | Quebraria a exatidão da evidência |

## ADR-053 — Ciclo de monitoramento D4 orquestrado em LangGraph, sem agendador

**Status: ACCEPTED pelo responsável em 17/11/2026 (implementação autorizada); verificado
offline e em demonstração local de dois ciclos.** Contrato e evidência em
[D4](tcc2-d4-monitoring-cycle-proposal-v1.md). Complementa a
[ADR-045](#adr-045--orquestração-funcional-langgraph-e-recuperação-local).

**Contexto.** O TCC I (S1, pp.7–8) prevê um orquestrador que agenda a coleta, dispara as
etapas e permite reprocessamento, com LangGraph como candidato. A ADR-045 adotou
LangGraph só para o grafo analítico offline por documento (S42-M). Faltava um ciclo que
ligasse coleta, ingestão, análise e persistência e se repetisse (FR-001, FR-012, AO-03).

**Decisão.**

1. Pacote próprio `extensions/d4_monitoring/`, com um `StateGraph` de controle de ciclos:
   `start_cycle → acquire → admit → analyze → persist`, aresta condicional para `wait →
   start_cycle` ou `finalize`. A repetição é limitada (`max_cycles ≤ 10`, intervalo ≤ 1 h).
2. `analyze` invoca o grafo S42-M compilado como subgrafo por documento admitido, sem
   alterar código, nós ou fingerprints S42/S43.
3. Coleta pelos coletores existentes (`RSSCollector`), por replay com hash fixado ou, de
   forma opt-in, por coleta real; ingestão por `ingest()` no repositório ARIE/1.
4. Deduplicação entre ciclos e execuções pela persistência existente (ARIE/1) e por um
   livro de análises SQLite de acréscimo (gatilhos impedem atualização e remoção). O
   estado do grafo é transitório; não há checkpointer. Ordem por ciclo: resultados →
   recibo → livro (corrigida na auditoria de 18/11); a semântica é de idempotência pela
   chave do livro com **ao menos uma vez** após falha, sem garantia de exatamente uma vez.
5. O gatilho é um comando local supervisionado: demonstração de recorrência local
   controlada, não agendamento autônomo permanente. cron, systemd, agendadores em nuvem e
   monitoramento contínuo ficam fora do escopo desta ADR. O agendamento planejado
   (segunda, quarta e sexta pela manhã, `America/Sao_Paulo`) é a frente D4-S
   ([ADR-054](#adr-054--agendamento-d4-s-por-timer-de-usuário-do-systemd-com-diário-próprio)).
6. A prioridade produzida é a do nó S34 do S42-M (`conservative-review`/`amr-evidence-v1`);
   a camada consultiva A09-P1/P2/P3 não é executada pela D4.

**Consequências.** Nenhuma dependência nova (LangGraph 1.2.16 já fixado). Sem LLM, GCP,
notificações ou processo permanente; `alert_authorized=false`. C0, C1, E23, Q-v2,
A09-P2 e suas assinaturas ficam intocados. A saída dos ciclos não aparece no portal sem
uma projeção própria (não implementada). Mudanças no software do ciclo invalidam a
reabertura de execuções antigas, como nos demais contratos.

**Alternativas descartadas.** Reescrever o grafo analítico dentro do grafo de ciclos
(duplicaria agentes e mudaria fingerprints); usar o checkpointer do LangGraph para
deduplicação (só `MemorySaver` disponível, não durável); agendador do sistema operacional
ou de nuvem (amplia o escopo e cria processo permanente).

## ADR-054 — Agendamento D4-S por timer de usuário do systemd, com diário próprio

**Status: ACCEPTED pelo responsável em 18/11/2026 (implementação em modo desativado
autorizada); implementado e testado com relógio simulado; não ativado.** Detalhes, manual e
critérios do teste real em [D4-S](tcc2-d4-monitoring-cycle-proposal-v1.md#13-d4-s--agendamento-do-monitoramento).

**Contexto.** A periodicidade do monitoramento está prevista no TCC I (S1, pp.7–8); o
responsável informou em 18/11/2026 a frequência segunda, quarta e sexta pela manhã, fuso
`America/Sao_Paulo`. A D4 (ADR-053) só repete ciclos dentro de uma execução supervisionada.

**Decisão.**

1. Pacote próprio `extensions/d4_scheduling/`, fora de `d4_monitoring`, para não alterar a
   identidade de software do núcleo D4. Cada disparo executa `d4_monitoring.cycle.run` com
   `max_cycles = 1` sobre o mesmo ARIE/1 e o mesmo livro de análises, em diretório exclusivo.
2. O diário da aplicação (SQLite de acréscimo) decide o slot: recupera no máximo o mais
   recente, registra os anteriores como `MISSED`, não repete slot concluído e registra
   `ABANDONED` para execução morta. O disparo do systemd é só um pedido de verificação.
3. Exclusão mútua por `flock` não bloqueante sobre o estado.
4. Gatilho recomendado: timer de **usuário** do systemd (`OnCalendar` com fuso,
   `Persistent=true`), com modelos versionados e gerados num diretório privado. Instalação,
   ativação e *linger* exigem autorização própria.
5. Versão inicial só aceita `REPLAY` da fixture autoral D4; `LIVE_COLLECT` é recusado.
6. `INVOCATION_ID` não prova disparo pelo calendário; a prova exige correlação externa
   (journald e `LastTriggerUSec`).

**Consequências.** Nenhuma dependência nova. Sem LLM, GCP, notificações ou coleta real.
FR-012 continua parcial até um disparo real comprovado. Execuções manuais da D4 não usam a
trava e não devem apontar para o estado agendado.

**Alternativas descartadas.** cron (sem fuso na expressão, sem recuperação de disparo
perdido, sem identidade de execução); confiar só em `Persistent=true` (não informa quais
slots se perderam e não recupera no primeiro uso); processo residente com laço próprio
(processo permanente, fora do escopo).
