# Questões abertas

Na consolidação todas as questões estavam abertas. S7 iniciou Foundation; S8 encerra as decisões de P1-01 conforme ADR-004/005/006/008/015/016. Esta página preserva IDs/histórico e separa decisões CLOSED das pendências OPEN de fases posteriores. Responsáveis/prazos não registrados continuam **TBD**. Fechar uma questão exige registrar evidência/decisão e atualizar ADRs e documentos dependentes.

## OQ-001 — Quais fontes e consultas compõem o piloto?

**Contexto / histórico:** Lista de S1 não fixava a primeira fonte; S8 decide.

**Decisão encerrada:** PubMed é a primeira fatia vertical de P2-01. A arquitetura
é multi-fonte; P2-02 validou RSS de notícias oficiais em S10/ADR-019. Ver ADR-004. source_id/external_id são gerais; não há core PubMed.

**Status:** CLOSED no alcance de Foundation. Consultas e recorte pertencem a OQ-011;
acesso técnico foi conferido em P2-01/OQ-013; uso/retenção seguem OQ-021. Nenhum conector
ou acesso real foi implementado em P1-01.

## OQ-002 — Qual modelo de linguagem será usado inicialmente?

**Contexto:** S1 cita Llama 3 ou equivalente, sem variante/provedor.

**Alternativas:** Modelo candidato de S1 ou equivalente comparado com baseline; execução local ou serviço conforme restrições.

**Impactos:** Afeta qualidade, custo, privacidade e hardware.

**Informações necessárias:** Corpus, tarefas, idiomas, licença, recursos e resultados de comparação.

**Status:** Open.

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

**Contexto:** Critérios qualitativos constam em S1; corpus e metas ausentes.

**Alternativas:** Documentos anotados do recorte escolhido; comparação temporal ou partições por evento/fonte conforme pergunta.

**Impactos:** Validade de métricas, esforço humano e interpretação de resultados.

**Informações necessárias:** Acesso, rotuladores, guia, tamanho/estratos, partições e metas prévias.

**Status:** Open.

## OQ-008 — Quais rótulos e eixos de evidência/estado serão usados?

**Contexto:** Relevância e confiança ainda não têm taxonomia formal.

**Alternativas:** Classificação binária ou multiclasses com abstenção; estados de evidência separados dos estados operacionais.

**Impactos:** Saída dos agentes, métricas e significado do alerta.

**Informações necessárias:** Exemplos positivos/negativos/ambíguos e definição especializada de pertinência AMR.

**Status:** Open.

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

**Contexto:** AMR/One Health é amplo e tradução é mencionada sem idiomas.

**Alternativas:** Recorte inicial restrito e expansões planejadas, a definir pelo objetivo acadêmico.

**Impactos:** Volume, representatividade e necessidade de modelos/tradução.

**Informações necessárias:** Pergunta de pesquisa operacional e cobertura das fontes acessíveis.

**Status:** Open.

## OQ-012 — Quem usa, revisa e administra o sistema?

**Contexto:** S1 menciona pesquisadores/gestores e feedback quando possível.

**Alternativas:** Papéis de pesquisa, revisão e administração; arranjo concreto TBD.

**Impactos:** Controle de acesso, responsabilização e fluxo humano.

**Informações necessárias:** Pessoas/equipe disponíveis e autorização para uso/compartilhamento.

**Status:** Open.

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

**Contexto:** Nenhum SLO, orçamento ou threshold definido.

**Alternativas:** Metas de piloto antes de escala, dimensionadas por experimento.

**Impactos:** Escolha de modelos, infraestrutura e critérios de conclusão.

**Informações necessárias:** Volume alvo, orçamento, prazo e tolerância a erros/atrasos.

**Status:** Open.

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

**Status:** OPEN. Split from historical OQ-013 during P2-02 preparation.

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

## Bloqueadores do primeiro incremento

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

## Resolução técnica S9 e decisões residuais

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

## Checkpoint S14 — infraestrutura P4-01B, decisões humanas pendentes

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
