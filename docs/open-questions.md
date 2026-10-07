# Questões abertas

Na consolidação todas as questões estavam abertas. S7 iniciou Foundation; S8 encerra as decisões de P1-01 conforme ADR-004/005/006/008/015/016. Esta página preserva IDs/histórico e separa decisões CLOSED das pendências OPEN de fases posteriores. Estado atual das seis decisões científicas: S15/ADR-023 nas respectivas seções. As seções históricas S7–S14 descrevem aquele momento, não reabrem decisões posteriores. Responsáveis/prazos não registrados continuam **TBD**. Fechar uma questão exige registrar evidência/decisão e atualizar ADRs e documentos dependentes.

## OQ-001 — Quais fontes e consultas compõem o piloto?

**Contexto / histórico:** Lista de S1 não fixava a primeira fonte; S8 decide.

**Decisão encerrada:** PubMed é a primeira fatia vertical de P2-01. A arquitetura
é multi-fonte; P2-02 validou RSS de notícias oficiais em S10/ADR-019. Ver ADR-004. source_id/external_id são gerais; não há core PubMed.

**Status:** CLOSED no alcance de Foundation. Consultas e recorte pertencem a OQ-011;
acesso técnico foi conferido em P2-01/OQ-013; uso/retenção seguem OQ-021. Nenhum conector
ou acesso real foi implementado em P1-01.

## OQ-002 — Qual modelo de linguagem será usado inicialmente?

**Contexto:** S1 cita Llama 3 ou equivalente, sem variante/provedor.

**Alternativas históricas:** Modelo candidato de S1 ou equivalente comparado com baseline; execução local ou serviço conforme restrições.

**Impactos:** Afeta qualidade, custo, privacidade e hardware.

**Informações necessárias:** Corpus, tarefas, idiomas, licença, recursos e resultados de comparação.

**Status atual: RESOLVED / DECIDED em S29/ADR-037.** Modelo inicial: **gpt-oss-20b**,
por decisão explícita do projeto; não vencedor S28. Prontidão do ambiente PENDING,
sem reabrir a escolha. [Contrato S29](gpt-oss-20b-execution-and-readiness-v1.md).

**Histórico S28:** PARTIALLY RESOLVED / ESCALATION REQUIRED em S28/ADR-036.
S27 congelou candidatos/plano; S28 executou e verificou 240 tentativas sintéticas:
NO_ELIGIBLE_WINNER, nenhum modelo escolhido. Qwen 44/120 respostas válidas,
SmolLM2 0/120; ambos violaram mínimos, além de custos incompletos por VRAM UNKNOWN.
Política local/self-hosted e requisitos S26/S27 preservados. Segunda fase maior
NOT EXECUTED: capacidade do host para gpt-oss-20b não demonstrada; artefato exato,
preflight e novo plano/âncora permanecem pendentes. Não fechar OQ-002 por preferência
ou escolher o menos reprovado. [Resultado e limites S28](machine-model-benchmark-and-selection-v1.md).
Context gate dos 60 PENDING; nenhum passe A/B ou label real. Não implica liberação
humana nem avaliação científica.

## OQ-003 — Qual será a persistência principal e o armazenamento bruto?

**Contexto / histórico:** S1 mantinha MongoDB/PostgreSQL; S8 decide dois horizontes.

**Decisão encerrada:** SQLite LOCAL/DEV, usando sqlite3 padrão e DocumentRepository;
PostgreSQL TARGET para persistência estruturada. Texto bruto e metadados locais são
snapshots JSON preservados em SQLite. Identidade/versões/observações: ADR-016.

**Status:** CLOSED quanto a tecnologia e persistência da Foundation (ADR-005/015/016).
Schema/migrações PostgreSQL entram no P6-01; armazenamento de outros formatos,
retenção/backup e operação continuam dependentes de OQ-021/OQ-015.

## OQ-004 — Como orquestrar tarefas, agenda e reprocessamentos?

**Contexto:** Workflows futuros terão estado, reprocessamento e intervenção humana.

**Decisão atual:** LangGraph TARGET-CANDIDATE; CrewAI ALTERNATIVE; execução local
in-process. LangChain é complementar para integração LLM/RAG, não concorrente
obrigatório de LangGraph. Nenhum framework foi instalado (ADR-008/015).

**Status:** OPEN para confirmação prática do LangGraph, scheduler, concorrência,
retomada durável e necessidade/tecnologia de fila distribuída. O candidato
preferencial já foi registrado e não será chamado CONFIRMED sem validação.

## OQ-005 — Qual desenho de recuperação e índice vetorial será usado?

**Decisão encerrada:** FAISS TARGET-PROTOTYPE para a primeira busca semântica do
protótipo, sem substituir PostgreSQL. LangChain é TARGET-CANDIDATE para integração
quando útil; EmbeddingProvider/VectorStore são fronteiras conceituais (ADR-006/015).

**Status:** Backend do protótipo CLOSED; permanecem OPEN modelo/dimensão de
embeddings, chunking, corpus elegível, parâmetros de retrieval, confirmação prática
de LangChain e backend vetorial de produção. Não há RAG/índice implementado.

## OQ-006 — Qual linguagem, versão e ambiente de desenvolvimento?

**Contexto / histórico:** Python começou como candidato; o usuário confirmou
Python 3.12 localmente em S7 e o core/domain em S8.

**Decisão:** Python 3.12 CONFIRMED; modelos próprios do ARIES. venv/unittest e
sqlite3 da biblioteca padrão são suficientes à Foundation, sem dependências externas.

**Status:** CLOSED (ADR-014/015). [Comandos](development.md) verificados com CPython
3.12.3 / SQLite 3.45.1. S9/ADR-017 confirma Ruff, mypy, pytest e GitHub Actions (configurados e verificados
localmente). Packaging continua OPEN; isso não reabre a linguagem.

## OQ-007 — Qual corpus e protocolo de avaliação?

**Status atual:** CLOSED — desenho S15, margens da calibração revistas prospectivamente em S20/ADR-028. As oito células deixam de ser hard constraints; N=60, margens 36/24 e 21/18/15/6 preservados. [Decisão e método](calibration-design-v2.md).

**Decisão:** Calibração de 60 documentos reais, dupla anotação independente; principal mínimo 600 adjudicados, seleção inicial ~360 PubMed/~240 ECDC, estratos de aquisição e futuro split 60/20/20 por grupos. Sem quota de labels. Corpus, freeze e splits reais ainda não existem.

Origem: instrução humana S15, 2026-09-30, ADR-023. Regras canônicas no
[protocolo](classification-annotation-protocol-v1.md) e [guia](classification-task-v1.md).

**Histórico anterior à decisão S15:**

**Contexto:** Critérios qualitativos constam em S1; corpus e metas ausentes.

**Alternativas:** Documentos anotados do recorte escolhido; comparação temporal ou partições por evento/fonte conforme pergunta.

**Impactos:** Validade de métricas, esforço humano e interpretação de resultados.

**Informações necessárias:** Acesso, rotuladores, guia, tamanho/estratos, partições e metas prévias.

**Status histórico:** Open.

## OQ-008 — Quais rótulos e eixos de evidência/estado serão usados?

**Status atual:** CLOSED — relevância documental do TCC (S15).

**Decisão:** Binária relevant/irrelevant com abstenção separada. Informação substantiva AMR/AMU, sem exigir expressão literal; One Health genérico sem relação material é irrelevant. Evidência insuficiente/ambígua é needs_review. Não decide ontologia, estados epidemiológicos ou prioridade de alertas; não afirma validação externa.

Origem: instrução humana S15, 2026-09-30, ADR-023. Regras canônicas no
[protocolo](classification-annotation-protocol-v1.md) e [guia](classification-task-v1.md).

**Histórico anterior à decisão S15:**

**Contexto:** Relevância e confiança ainda não têm taxonomia formal.

**Alternativas:** Classificação binária ou multiclasses com abstenção; estados de evidência separados dos estados operacionais.

**Impactos:** Saída dos agentes, métricas e significado do alerta.

**Informações necessárias:** Exemplos positivos/negativos/ambíguos e definição especializada de pertinência AMR.

**Status histórico:** Open.

## OQ-009 — Como priorizar, revisar e liberar alertas?

**Contexto:** S1 cita fonte, geografia, patógeno e impacto; requer cuidado humano.

**Alternativas:** Regras explícitas ou modelo avaliado; revisão universal do piloto ou revisão conforme política de risco.

**Impactos:** Carga de revisão, atraso, responsabilidade e risco de divulgação.

**Informações necessárias:** Usuários, disponibilidade de revisores, critérios de prioridade, elegibilidade, pesos e thresholds.

**Status:** Open.

## OQ-010 — Quais vocabulários e regras de normalização/eventos?

**Contexto:** Normalização é agente conceitual, sem ontologia definida.

**Alternativas:** Regras/dicionários e vocabulários adequados a validar; linking por modelo somente avaliado.

**Impactos:** Ambiguidade, agrupamento de eventos e métricas de extração.

**Informações necessárias:** Taxonomia, granularidade geográfica/temporal, genes/mecanismos/hospedeiros e regras de correferência.

**Status:** Open.

## OQ-011 — Qual recorte de idiomas, geografia, períodos e temas?

**Status atual:** CLOSED — recorte do estudo principal (S15).

**Decisão:** English, PubMed e ECDC News/Press RSS, publicação 2025-01-01 a 2026-08-31 inclusive, seis dimensões AMR. Português/fontes latino-americanas ficam para validação externa com corpus/protocolo próprios. Queries de aquisição, pool histórico e execução ainda precisam ser registrados; não foram inventados.

Origem: instrução humana S15, 2026-09-30, ADR-023. Regras canônicas no
[protocolo](classification-annotation-protocol-v1.md) e [guia](classification-task-v1.md).

**Histórico anterior à decisão S15:**

**Contexto:** AMR/One Health é amplo e tradução é mencionada sem idiomas.

**Alternativas:** Recorte inicial restrito e expansões planejadas, a definir pelo objetivo acadêmico.

**Impactos:** Volume, representatividade e necessidade de modelos/tradução.

**Informações necessárias:** Pergunta de pesquisa operacional e cobertura das fontes acessíveis.

**Status histórico:** Open.

## OQ-012 — Quem usa, revisa e administra o sistema?

**Status atual:** CLOSED PARA O PROTOCOLO ATUAL (S15).

**Decisão:** Reviewer A: Luiz Fernando de Cristo Moloni; reviewer B: Prof. Marcos Gonçalves Quiles, também supervisor metodológico. Revisão independente seguida de two_reviewer_consensus; sem terceiro especialista. Pendência sem consenso fica needs_expert_adjudication, fora de gold/test. Painel futuro exige nova versão. Não fecha papéis de operação/alertas nem comprova participação já realizada.

Origem: instrução humana S15, 2026-09-30, ADR-023. Regras canônicas no
[protocolo](classification-annotation-protocol-v1.md) e [guia](classification-task-v1.md).

**Histórico anterior à decisão S15:**

**Contexto:** S1 menciona pesquisadores/gestores e feedback quando possível.

**Alternativas:** Papéis de pesquisa, revisão e administração; arranjo concreto TBD.

**Impactos:** Controle de acesso, responsabilização e fluxo humano.

**Informações necessárias:** Pessoas/equipe disponíveis e autorização para uso/compartilhamento.

**Status histórico:** Open.

<a id="oq-013--quais-condições-de-uso-e-retenção-de-dados"></a>

## OQ-013 — PubMed technical access

**Status:** CLOSED — acesso técnico verificado em S9, 2026-09-28; escopo separado por S10 em 2026-09-29.

**Decisão/evidência:** ESearch/EFetch XML oficiais implementados em P2-01/ADR-018.
Identificação por email/tool, API key opcional; limites oficiais de 3 requisições/s
por IP sem chave e 10/s com chave no padrão. O protótipo usa 2/s, até 1000 registros,
lotes até 100 e retries limitados. Registro de tool/email junto à NCBI não foi realizado.
[Documentação NCBI/NLM e condições técnicas](04-data-sources.md#verificação-oficial-de-acesso-pubmed--s9).
[Smoke de 2026-09-28](development.md#live-smoke-test): ESearch/EFetch e replay PASSED,
3 documentos, 3 snapshots e 6 observações; identificação somente no ambiente.

**Histórico:** a questão reunia acesso e governança. A parte de licença, retenção
e redistribuição foi transferida para OQ-021, sem inferir permissão uniforme.

## OQ-014 — Quais metas de volume, latência, custo e qualidade?

**Status atual:** CLOSED — metas pré-experimento classificatório (S15).

**Decisão:** Recall relevant prioritário, condicionado a precisão/cobertura; targets e IC prospectivos estão no protocolo canônico. FN cost > FP cost sem razão numérica. Nenhum resultado atual. Método estatístico `relevance-ci-v1` foi decidido e pré-especificado em S17/ADR-025 (Wilson bilateral 95%, sem continuidade), ainda sem aplicação real; SLO/latência/orçamento gerais continuam não definidos.

Origem: instrução humana S15, 2026-09-30, ADR-023. Regras canônicas no
[protocolo](classification-annotation-protocol-v1.md) e [guia](classification-task-v1.md).

**Histórico anterior à decisão S15:**

**Contexto:** Nenhum SLO, orçamento ou threshold definido.

**Alternativas:** Metas de piloto antes de escala, dimensionadas por experimento.

**Impactos:** Escolha de modelos, infraestrutura e critérios de conclusão.

**Informações necessárias:** Volume alvo, orçamento, prazo e tolerância a erros/atrasos.

**Status histórico:** Open.

## OQ-015 — Onde e como executar o protótipo?

**Contexto:** Não há cloud, SO ou ambiente aprovados.

**Alternativas:** Execução local, containers ou hospedagem; propostas a decidir conforme necessidade.

**Impactos:** Rede, dados, segredos, operação e recursos computacionais.

**Informações necessárias:** Disponibilidade de máquinas/serviços, custos e governança.

**Status:** Open.

## OQ-016 — Qual interface e canal de notificação?

**Contexto:** Dashboard/relatório/notificação são conceitos de S1.

**Alternativas:** Relatório ou dashboard; canais de envio TBD; Streamlit/Grafana somente candidatos do histórico.

**Impactos:** Usabilidade, entrega, permissões e testes.

**Informações necessárias:** Jornada de pesquisadores, públicos/destinos e necessidade de interação.

**Status:** Open.

## OQ-017 — Qual licença do código e política de contribuição/publicação?

**Contexto:** A entrega deve poder entrar em Git, sem licença definida.

**Alternativas:** Licença e governança a escolher pelo titular/equipe; não presumir código aberto.

**Impactos:** Redistribuição, contribuição e publicação.

**Informações necessárias:** Titularidade, regras acadêmicas/institucionais e intenção do autor.

**Status:** Open.

## OQ-018 — Quais materiais e referências faltam recuperar?

**Contexto:** Slides, pareceres e vários autores citados no histórico não estão anexados.

**Alternativas:** Completar somente a partir dos documentos originais ou fontes bibliográficas verificadas.

**Impactos:** Fundamentação e rastreabilidade histórica.

**Informações necessárias:** Beamer/relatórios originais, Kaur & Butt, Zhou, BioCaster, referência GDELT e verificação bibliográfica.

**Status:** Open.

## OQ-019 — Qual cronograma e status acadêmico atuais?

**Contexto:** PDF nominal de junho traz etapas futuras. S7/S8 têm código/testes locais; não houve parecer docente ou atualização formal do cronograma acadêmico.

**Alternativas:** Atualizar planejamento conforme evidência real, preservando cronograma histórico.

**Impactos:** Prioridades, prazos e interpretação de entregas.

**Informações necessárias:** Situação atual do TCC II, feedback explícito do orientador e eventual código existente.

**Status:** Open.

## OQ-020 — Quais contratos formais de agentes, dados e configuração?

**Decisão encerrada para Foundation:** RawDocument e ExecutionRecord próprios do
ARIES, identidade interna independente, dupla externa (source_id, external_id),
SHA-256 complementar, DocumentRepository e adapter SQLite, configuração local
explícita por CLI. Collector boundary definido em ADR-004, sem interface sem uso.

**Status:** CLOSED para P1-01 (ADR-015/016). O modelo canônico, identidade e
persistência local não continuam abertos por inércia. S9/ADR-018 fecha os contratos técnicos de consulta/collector e lote da fatia PubMed,
com RawDocument/ExecutionRecord v2 compatíveis e testes offline. S10/ADR-019 valida
a fronteira com PubMed + RSS sem mudar schemas. Schemas de classificação,
entidades, eventos e alertas dependem das respectivas fases/OQ-008/OQ-010.

**Evidência:** [modelo/contratos](09-data-model.md), [testes](../tests/README.md),
[ambiente](development.md).

## OQ-021 — PubMed content licensing, retention and redistribution

**Status atual:** CLOSED COMO POLÍTICA DE GOVERNANÇA DO ESTUDO (S15).

**Decisão:** Direitos por item/artefato, distinguindo exibição interna, armazenamento interno e redistribuição. Unknown não autoriza texto em export/corpus público; armazenamento desconhecido admite apenas referência. Preservar evidência/histórico/atribuição; retenção/remoção obedecem condições individuais. Permissões de cada item ainda pendentes. Não decide licença do código, object storage, prazos universais ou autoriza publicação.

Origem: instrução humana S15, 2026-09-30, ADR-023. Regras canônicas no
[protocolo](classification-annotation-protocol-v1.md) e [guia](classification-task-v1.md).

**Histórico anterior à decisão S15:**

**Status histórico:** OPEN. Split from historical OQ-013 during P2-02 preparation.

**Contexto:** acesso técnico encerrado em OQ-013 não resolve direitos do conteúdo.
Metadata bibliográfica, abstracts e full text têm condições distintas; direitos
podem pertencer a autores/publishers. PubMed não implica uma licença uniforme.

**Informações necessárias:** condições por fonte/documento e tipo de conteúdo;
retenção/remoção local, permissões de redistribuição, artefatos que podem ser
armazenados/compartilhados, dados pessoais, atribuição e tratamento de correções.
Raw/Object Storage = OPEN; formato, backend e política de retenção futura precisam
respeitar essas condições. SQLite LOCAL/DEV e fixtures sintéticas não encerram isso.

**Alcance:** começa no PubMed, preserva as pendências de governança multi-fonte da
OQ-013 histórica. Cada novo feed tem condições próprias no catálogo; não herda
licença do PubMed. Responsável e prazos: TBD. Ver OR-004, NFR-007, OQ-015/OQ-017 e
[catálogo de fontes](04-data-sources.md).

## Bloqueadores históricos do primeiro incremento

P1-01 não tem bloqueador aberto no escopo de Foundation definido em S8. Tecnologias
TARGET-CANDIDATE continuam candidatas; sua confirmação não é critério de fechamento.

S9 separa capacidade técnica de query e estratégia científica: OQ-011 continua
OPEN e não bloqueia o collector configurável. Interface, limites e acesso técnico
PubMed foram verificados; payload/identidade/versão/lote estão implementados. Verificação live passou e está registrada em development.md. OQ-021 continua OPEN para retenção,
licença por conteúdo, redistribuição e outras fontes. Raw/object storage permanece OPEN. Modelos LLM/NLP/NER/embeddings, confirmação de LangChain e
LangGraph, backend vetorial de produção, cloud/deploy, filas e observabilidade
avançada permanecem OPEN. LangSmith é OPTIONAL / OPEN; CrewAI é ALTERNATIVE.

Não há aprovação científica, corpus rotulado ou cronograma acadêmico atualizado
implícitos no fechamento técnico da Foundation.

## Resolução técnica S9 e decisões residuais naquele marco

**CLOSED no escopo técnico:** Ruff/mypy/pytest/CI, contrato Collector, consulta
configurável, identidade PMID, parsing e lotes PubMed, persistência e replay testados
offline. ADR-017/018; P2-01 concluído com smoke real separado.

**OPEN:** estratégia científica AMR/One Health (OQ-011), conjunto final de fontes,
raw/object storage, LLM, embedding/NLP/NER, confirmação prática de LangChain/LangGraph,
backend vetorial de produção, scheduler, filas, cloud/deploy, governança e demais
questões futuras. Nenhum sucesso técnico de query pode fechar avaliação científica.


## Resolução S10 — P2-02

Boundary de coleta heterogênea validado por testes no mesmo SQLite e RSS live PASSED.
OQ-013 CLOSED no alcance técnico; OQ-021 OPEN recebe a governança antes agregada.
ID P2-02 é canônico; P3-01: preparação ainda era futuro em S10 e foi implementado no alcance descrito abaixo em S11. Atom/ETag/Last-Modified,
matching cross-source e novas fontes não foram decididos como próximos entregáveis.
Raw/Object Storage = OPEN; não houve escolha de bucket/backend ou retenção.


## Resolução técnica S11 — P3-01

ADR-020 encerra somente contrato PreparedDocument, política determinística versionada,
replay e persistência derivada local, vinculada ao snapshot bruto. A04/FR-002 permanecem
parciais no escopo conceitual completo. Não foi necessário escolher modelo, ontologia,
framework ou recorte científico. Não se reabre OQ-003: SQLite LOCAL/DEV e PostgreSQL
TARGET continuam decididos; arquivo derivado local não é schema/migração de produção.

**OPEN / FUTURE:** idiomas/queries/recorte OQ-011, governança OQ-021, formatos de
raw/object storage, tradução/detecção futura, corpus/rótulos OQ-007/008, ontologia
OQ-010, NLP/LLM/embeddings, confirmação de LangChain/LangGraph, backend vetorial de
produção, scheduler/filas e deploy. Packaging e operação permanecem abertos.
Ao final de S11, P4-01: classificação era o próximo milestone, ainda sem implementação; seu avanço parcial em S12 está registrado abaixo.


## Situação científica após S12 — P4-01 parcial

[Guia relevance-guide-v1](classification-task-v1.md) e ADR-021 definem somente
infraestrutura/taxonomia **PROVISIONAL / EXPERIMENTAL**. Não encerram questões
científicas nem equivalem a aprovação por especialista. Reutilizam IDs existentes:

- OQ-007 OPEN: corpus humano permitido, amostra, adjudicação, grupos/splits e protocolo final.
- OQ-008 OPEN: validar taxonomia binária/abstenção e fronteira One Health sem AMR.
- OQ-011 OPEN: recorte científico, idiomas do piloto e queries; PT/EN são limite do baseline de engenharia.
- OQ-012 OPEN: responsáveis/revisores/adjudicador competentes, não identificados nesta tarefa.
- OQ-014 OPEN: metas e custo de falsos negativos; nenhum peso/threshold arbitrário.
- OQ-021 OPEN: licenças/retenção/redistribuição do futuro corpus e resultados.
- OQ-002/004/005/010/015 OPEN nos respectivos alcances: modelos, frameworks, embeddings, ontologia e operação.

OQ-020 ganha contratos técnicos ClassificationResult/Classifier/LabeledExample no
alcance S12; schemas analíticos futuros não são presumidos concluídos. Nenhuma OQ
nova duplicada. Corpus científico NOT AVAILABLE; avaliação científica NOT PERFORMED.

## Fechamento S13, antes de P4-01B

A imutabilidade de versão após primeiro uso humano e as convenções de métricas v2
estão formalizadas na extensão de ADR-021. Não encerram OQ-007/008/011/012/014/021:
corpus, taxonomia científica, recorte, revisores, metas e governança seguem OPEN.
Guia atual NOT FROZEN; nenhuma anotação humana, coleta de corpus ou seleção de modelo.
Em S13, P4-01B permanecia futura; a infraestrutura posterior está registrada em S14 abaixo.
P4-01 PARTIALLY IMPLEMENTED.

## Checkpoint histórico S14 — infraestrutura P4-01B, decisões então pendentes

OQ-007/008/011/012/014/021 continuam **OPEN**, sem nova OQ duplicada. Infraestrutura
de corpus/anotação em ADR-022 não responde à pergunta científica. Pendências concretas:

- OQ-007: universo e plano amostral, N/racional, negativos/casos difíceis, alcance
  da dupla anotação, protocolo aceito e futura política de grupos/splits; temporal é alternativa.
- OQ-008: validar taxonomia, evidência e fronteira One Health sem AMR explícita.
- OQ-011: idiomas/competência de revisão, fontes, período, tema e queries do estudo.
- OQ-012: responsáveis, revisores/adjudicador, atribuições e pseudônimos; processo
  institucional/consentimento somente se aplicável, ainda TBD.
- OQ-014: metas, tolerância/custo de FN, justificativa/responsável/data antes do teste final.
- OQ-021: direitos por fonte/item, acesso interno, exibição autorizada, redistribuição,
  retenção e publicação; nenhum corpus real foi exportado/publicado.

[Checkpoint completo](classification-annotation-protocol-v1.md#checkpoint-humano).
Guia e protocolo PROVISIONAL / EXPERIMENTAL — NOT FROZEN; primeira anotação humana
real válida congelará significado, com artefato/instante preservados. Não há annotation
real ou agreement. Próximo passo exige decisões humanas, não modelo/P5.

## Resolução S15 — checkpoint humano encerrado

OQ-007/008/011/012/014/021 CLOSED nos escopos explícitos acima. Human Study Design
DECIDED; engenharia de seleção/consenso/agreement implementada. P4-01 permanece
PARTIALLY IMPLEMENTED. Sem corpus de calibração elegível, anotação, agreement real,
freeze científico ou avaliação. Primeiro uso humano congelará semanticamente v1;
aprovação para o principal depende do gate de calibração. Próximo: pool histórico
permitido e direitos individuais, depois dupla anotação. Modelo/OQ-002, tecnologias
candidatas, ontologia, alertas, operação e licença do código não foram decididos.

## Continuidade S16 — bloqueios operacionais demonstrados

As decisões S15 continuam CLOSED no mesmo alcance. Aquisição versionada executada,
mas Historical Pool PARTIAL: 250 referências, 0 elegíveis; calibração NOT CREATED.
Permanecem direitos individuais de armazenamento/exibição/anotação, cobertura
histórica/interface oficial ECDC e formação verificável de seus estratos de aquisição,
além da ampliação do frame PubMed se necessária. Não relaxar recorte/quotas para
preencher déficit. Sem filtro geográfico, conforme clarificação S16/OQ-011.

OQ-014 mantém metas; a [proposta de IC95%](10-evaluation.md#política-de-ic95--proposta-s16)
exige definição de unidade/população, dependência/grupos e aprovação metodológica
antes do teste final. Não reabre targets nem bloqueia engenharia/calibração. Sem
seleção de modelo/framework, nova ontologia, split ou início de P5.

## Resolução S17 — temporalidade e política de IC

OQ-011: critério de publicação PubMed do estudo explicitamente dp/pdat; não reabrir
janela/idioma/fontes ou trocar por EDAT/coleta. OQ-014: `relevance-ci-v1` Wilson
bilateral 95%, sem continuidade, é ACCEPTED por decisão humana S17, substituindo
o checkpoint de escolha S16. [Política](10-evaluation.md#política-de-ic95--decisão-s17).
Limites amostrais/dependência devem acompanhar interpretação futura, sem fingir
que a decisão continua aberta. OQ-021 permanece fechada como política; S17 confirma
direitos internos em 30 artefatos específicos, não em fontes inteiras.

Bloqueios operacionais no fechamento S17: 221 referências sem autorização textual suficiente;
Search histórico ECDC devolveu filtros não aplicados; 34 posições faltantes por
célula. [Diagnóstico](eligibility-reaudit-v1.md). Seleção N=60 expressamente não
executada; tarefa futura precisa integrar a vista de elegibilidade S17 ao sampler.
Modelo, ontologia, infraestrutura-alvo, licença do código e decisões não afetadas
continuam abertas. Sem avaliação/annotation/agreement científicos ou início P5.

## Estado histórico S18 — bloqueios operacionais

A integração auditada requerida em S17 está implementada; a expansão elevou o pool
para 67 elegíveis. PubMed não tem déficit de quota; faltam 19 posições ECDC.
HTTP 429 observado impediu prosseguir nas consultas ECDC nesta sessão; filtros
históricos ainda não estão validados. [Evidência](development.md#expansão-governada--s18).
Não reabre recorte, quotas, guia, OQ-014/relevance-ci-v1 ou escolhas S15/S17.
ADR-026 formaliza política por fonte + override e entrada auditada; permissões
individuais desconhecidas continuam referência. Novo checkpoint é necessário para
selecionar N=60, após atendimento das células. Modelo/ontologia/infraestrutura/licença
do código continuam nos estados anteriores; nenhuma avaliação científica executada.

## Estado histórico S19 — capacidade não resolvida

[Método S19](ecdc-historical-capacity-v1.md): filtros/cursor do Search inconsistentes;
36 novos elegíveis, mas exaustão não comprovada. Déficit ECDC 8 AMR + 3 boundary,
READY=NO. Ausência observada não demonstra inexistência. Precedência S15 preservada:
random_source antecede boundary, o que pode absorver sobreposições numa enumeração
geral completa. Não modificar o desenho para eliminar esse efeito silenciosamente.
Não reabre decisões S15–S18; próximos bloqueios são paginação histórica verificável
e capacidade sob as regras vigentes. Nenhuma amostra, anotação ou avaliação criada.

## Estado histórico S20 — capacidade marginal provada, seleção pendente

A instrução humana S20 resolve explicitamente a revisão metodológica da calibração
por ADR-028. Não reabre OQ-008/011/012/014/021 nem transforma aquisições em labels.
[Prova exata](calibration-design-v2.md): FEASIBLE sobre a vista S19; nenhum déficit
marginal/conhecido de grupos impede existência. S19 continua UNRESOLVED quanto à
capacidade histórica ECDC, com cobertura/escopo editorial limitados.

Bloqueio seguinte: novo checkpoint humano para selecionar, integração executável
v2 que preserve ranking/gates e artefatos auditados, depois conferência dos pacotes
antes de qualquer rodada humana. S20 não implementa essa seleção nem a autoriza.
Relações semânticas desconhecidas e representatividade continuam limitações.
Modelo/ontologia/infraestrutura/operação/licença permanecem abertos; ciência não executada.

## Estado histórico S21 — seleção concluída, preparação humana pendente

A tarefa S21 forneceu o checkpoint exigido por S20. Seleção N=60 criada/verificada
com ranking e margens preservados, [ADR-029](calibration-selection-v2.md).
Bloqueio operacional para uso humano: pacotes compatíveis com resultado v2 e revisão
pré-anotação ainda não executados; requerem próximo incremento autorizado. Não
reabre OQ-007/008/011/012/014/021 nem congela o guia. Cobertura ECDC permanece
UNRESOLVED, com viés de disponibilidade/direitos e relações semânticas desconhecidas.
Modelo, ontologia, operação, tecnologias candidatas e licença do código continuam
abertos. P4 parcial/P5 não iniciado; ciência não executada.

## Estado histórico S22 — preparação técnica concluída

[Pacotes internos/ADR-030](annotation-packages-v1.md) preparados/verificados; não há
decisão metodológica bloqueadora identificada para esta geração. A/B preservam
allowlist/identidade/ordem existente, com limites de cegamento documentados. Próximo
checkpoint deve revisar pistas contextuais e autorizar entrega/rodada, incluindo
integração explícita de respostas ao mapping novo. Ready for Human Annotation=NO.
Não reabre as decisões S15–S21. Guia NOT FROZEN, ciência não executada, P4 parcial/P5
não iniciado. Cobertura ECDC UNRESOLVED, modelos, ontologia, operação e licença do
código continuam pendentes. Direitos não equivalem a autorização de publicação.

## Estado histórico S23 — decisão humana ainda pendente

[ADR-031/ponte S22→HumanAnnotation](preannotation-checkpoint-and-response-integration-v1.md) resolve a integração técnica.
Não foi necessária nova política de annotation_id: contrato existente recebe/valida
código opaco obrigatório; nenhum generator é introduzido. Dossiê PENDING pronto
para revisão contextual/decisão humana separada. Ainda não há autorização de
entrega/rodada, ACL por reviewer ou registry global de imports; histórico completo
depende do coordenador. Correções/novas rodadas e ligação científica posterior a
fechamento/agreement precisam de tarefa explícita; não converter mapping em
CandidateManifest. Modelo/ontologia/operação/licença e cobertura ECDC permanecem
abertos nos seus alcances anteriores. Ciência não executada, guia NOT FROZEN.

## Estado histórico S24 — confirmação humana operacional pendente

[ADR-032/método](reviewer-presentation-and-human-governance-v1.md) decide prospectivamente ordens por slot sem reabrir
membership, margens ou guia. Designações S15 são históricas: confirmar Reviewer B
real/código operacional, independência dos dois e orientação igual concluída;
confirmar enquadramento institucional/ético quando aplicável antes da decisão
sobre o novo checkpoint. Não inventar pessoa/ACL/CAAE ou presumir dispensa CEP.
S24 implementa somente checkpoint v2 PENDING: futura decisão/import v2 exigem
continuidade explícita, sem adaptar v1 silenciosamente. S19 UNRESOLVED não bloqueia
a calibração selecionada, mas limita afirmações de cobertura/representatividade.
Guia NOT FROZEN, ciência não executada; demais questões abertas preservadas.

## Estado histórico S25 — B confirmado, liberação humana pendente

A instrução do coordenador encerra identidade/intenção operacional de B/Prof. Marcos
Gonçalves Quiles. [ADR-033](provisional-machine-labeling-v1.md) posterga formalização
institucional enquanto houver apenas engenharia machine-only; não é waiver nem
dispensa. Volta a bloquear antes de entrega/coleta humana/uso externo ou operacional
conforme determinação institucional aplicável. S24 PENDING/Ready=NO. Políticas de
independência/orientação/segregação DECIDED; cumprimento real ainda não demonstrado.
OQ-002 e executor isolado seguem OPEN; nenhum modelo/provider escolhido.
Labels reais NOT CREATED, guia NOT FROZEN; futura decisão/import v2 em tarefa própria.

## Estado S26 — política decidida, modelo ainda aberto

OQ-002 parcialmente resolvida; gates/benchmark/ranking/proveniência pré-especificados.
[ADR-034/método](machine-executor-and-model-selection-v1.md). Próximo bloqueio técnico:
provisionamento autorizado, licença/artefatos/runtime fixados, evidência de isolamento
local, preflight e plano concreto congelado antes dos resultados. Nenhum candidato
real foi testado/escolhido; nenhuma inferência nos 60. Formalização e liberação humana
S24 permanecem pendentes no alcance S25, sem waiver. Demais OQs não afetadas intactas.
