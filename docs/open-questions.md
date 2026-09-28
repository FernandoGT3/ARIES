# Questões abertas

Todas as questões abaixo têm **Status: Open** na data de consolidação (2026-09-28). Alternativas incluem opções históricas e propostas explicitamente identificadas; nenhuma resposta foi escolhida artificialmente. Responsável final por decisão e prazo: **TBD**. Fechar uma questão exige registrar evidência/decisão e atualizar ADRs e documentos dependentes.

## OQ-001 — Quais fontes e consultas compõem o piloto?

**Contexto:** S1 traz lista ampla e um grupo priorizado.

**Alternativas:** Uma ou poucas fontes dentre RSS, NewsAPI, PubMed e Europe PMC; demais fontes após avaliação.

**Impactos:** Define coletor inicial, licença, cobertura e fixtures.

**Informações necessárias:** Acesso disponível, conteúdo permitido, idiomas, janela temporal e pergunta experimental.

**Status:** Open.

## OQ-002 — Qual modelo de linguagem será usado inicialmente?

**Contexto:** S1 cita Llama 3 ou equivalente, sem variante/provedor.

**Alternativas:** Modelo candidato de S1 ou equivalente comparado com baseline; execução local ou serviço conforme restrições.

**Impactos:** Afeta qualidade, custo, privacidade e hardware.

**Informações necessárias:** Corpus, tarefas, idiomas, licença, recursos e resultados de comparação.

**Status:** Open.

## OQ-003 — Qual será a persistência principal e o armazenamento bruto?

**Contexto:** Texto oferece MongoDB/PostgreSQL; figura indica relacional.

**Alternativas:** MongoDB ou PostgreSQL; local de documentos e índice derivado a definir separadamente.

**Impactos:** Contratos, migrações, auditoria e complexidade operacional.

**Informações necessárias:** Padrões de consulta, tamanho, concorrência, retenção e ambiente mínimo.

**Status:** Open.

## OQ-004 — Como orquestrar tarefas, agenda e reprocessamentos?

**Contexto:** Scheduler é conceitual; framework e fila não selecionados.

**Alternativas:** LangChain/LangGraph ou CrewAI; execução modular simples é proposta desta consolidação; distribuição posterior se necessária.

**Impactos:** Controle de falhas, dependências e custo de operação.

**Informações necessárias:** Frequência, duração, paralelismo e necessidade de retomada durável.

**Status:** Open.

## OQ-005 — Qual desenho de recuperação e índice vetorial será usado?

**Contexto:** RAG é conceitual, FAISS priorizado para mínimo.

**Alternativas:** FAISS candidato; outros backends somente após requisitos; baseline sem RAG para comparação.

**Impactos:** Curadoria, reindexação, custo e qualidade do contexto.

**Informações necessárias:** Corpus elegível, modelo de embedding, idiomas, chunking, atualização e avaliação.

**Status:** Open.

## OQ-006 — Qual linguagem, versão e ambiente de desenvolvimento?

**Contexto:** Não há linguagem formalmente escolhida em S1.

**Alternativas:** Python proposto nesta consolidação; outras escolhas requerem justificativa e compatibilidade.

**Impactos:** Dependências, testes, contratação de interfaces e reprodutibilidade.

**Informações necessárias:** Recursos de execução, requisitos do modelo e convenções da equipe.

**Status:** Open.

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

## OQ-013 — Quais condições de uso e retenção de dados?

**Contexto:** Fontes públicas têm contratos variados; política não fornecida.

**Alternativas:** Guardar conteúdo permitido ou somente metadados/referências quando exigido; prazos TBD.

**Impactos:** Corpus, RAG, auditabilidade, compartilhamento e remoção.

**Informações necessárias:** Termos por fonte/documento, dados pessoais e necessidades de pesquisa.

**Status:** Open.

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

**Contexto:** PDF nominal de junho traz etapas futuras; nenhum código ou parecer posterior foi fornecido.

**Alternativas:** Atualizar planejamento conforme evidência real, preservando cronograma histórico.

**Impactos:** Prioridades, prazos e interpretação de entregas.

**Informações necessárias:** Situação atual do TCC II, feedback explícito do orientador e eventual código existente.

**Status:** Open.

## OQ-020 — Quais contratos formais de agentes, dados e configuração?

**Contexto:** S1 não define schemas; este pacote propõe atributos lógicos.

**Alternativas:** Contratos tipados/estruturados compatíveis com a linguagem selecionada; schemas físicos após decisão.

**Impactos:** Integração, testes, evolução de versões e idempotência.

**Informações necessárias:** Exemplos reais/fixtures, requisitos de consulta, estados e decisões OQ-003/OQ-006/OQ-008.

**Status:** Open.

## Bloqueadores do primeiro incremento

P1-01 depende do alcance mínimo de OQ-001, OQ-003, OQ-006 e OQ-020. Recorte e fixtures dependem também de OQ-011/OQ-013. Não é necessário resolver cloud, dashboard ou fine-tuning para estabelecer o primeiro fluxo local. As escolhas científicas de rótulos/corpus precisam ser feitas antes da avaliação da classificação.
