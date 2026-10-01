# Fontes do contexto e convenções

## Escopo da consolidação

Data de corte: **2026-09-28**. Esta base consolida o que pôde ser efetivamente lido/recuperado; não afirma acesso integral a todas as conversas ou anexos do Projeto ChatGPT. Não foi fornecido repositório de implementação. O inventário acessível da pasta TCC apresentou somente o prompt de consolidação, além do PDF disponibilizado diretamente nesta sessão. Buscas adicionais não localizaram slides, artigos completos ou pareceres do orientador.

## Inventário de evidências

| ID | Fonte | Data / alcance | Uso e limite |
|---|---|---|---|
| S1 | `TCC I - Luiz Fernando de Cristo Moloni.pdf`, 13 páginas; título interno “Sistema de Agentes e LLMs para Monitoramento Inteligente de Notícias sobre Resistência Antimicrobiana” | Capa: 17/06/2026; revisão não informada | Texto integral extraído; figura p.8 e cronograma p.12 inspecionados visualmente. Fonte primária acadêmica. |
| S2 | Instrução do usuário para esta consolidação | 28/09/2026 | Autoriza documentação completa, regras operacionais e propostas explicitamente identificadas; proíbe preencher lacunas e implementar funcionalidades. |
| S3 | Histórico recuperado de conversas de junho | 12, 17, 18, 19 e 27/06/2026 | Sínteses de recuperação, não transcrições integrais. Reitera ausência de implementação no TCC I; tecnologias e fontes são alternativas. |
| S4 | Histórico recuperado de briefings científicos | 09, 11, 18 e 25/09/2026 | Usuário pediu separar evidência consolidada e inicial. Extensões de modelo de eventos e prioridades são sugestões anteriores do assistente; não decisões aprovadas. Conteúdo de 25/09 incompleto. |
| S5 | Histórico de preparação para Codex | 28/09/2026 | Intenção de transferir conhecimento ao Git. O uso ocasional de “AIRES” é normalizado para ARIES nesta base, conforme S1/S2. |
| S6 | `Texto colado.txt`, prompt de consolidação | 28/09/2026 | Lido integralmente; reproduz a solicitação e exemplos a validar. Não é evidência independente de decisões passadas. |
| S7 | Tarefa atual de primeira implementação incremental e resposta sobre OQ-006 | 28/09/2026 | Autoriza o menor incremento de P1-01; usuário confirma Python 3.12 para a fundação. Evidência técnica em ADR-014, código e testes. Não é aprovação acadêmica ou do piloto científico. |
| S8 | Instrução anexada para concluir P1-01 — Foundation | 28/09/2026 | Define dois horizontes, statuses tecnológicos, Python CONFIRMED, SQLite LOCAL/DEV, PostgreSQL TARGET, identidade/fingerprint, PubMed como primeira fatia e limites sem ingestão real. Implementação e verificações registradas em ADR-015/016. |
| S9 | Instrução anexada para P2-01 — Minimum Ingestion / PubMed Vertical Slice | 28/09/2026 | Autoriza baseline Ruff/mypy/pytest/CI, consulta configurável, ingestão PubMed e smoke pequeno separado. Não valida query científica nem autoriza etapas posteriores. ADR-017/018. |
| S10 | Instrução anexada para saneamento documental e P2-02 — Multi-source ingestion validation | 29/09/2026 | Autoriza collector RSS genérico e validação PubMed + RSS no mesmo pipeline/SQLite; proíbe P3-01, IA e push automático. Divide OQ-013/OQ-021; CI real verificado por run. |
| S11 | Instrução anexada para verificar CI final P2-02 e executar P3-01: preparação | 29/09/2026 | Autoriza preparação determinística, contrato derivado, lineage, persistência mínima e CLI/testes offline. Proíbe P4-01, modelos/tradução e push automático. ADR-020. |
| S12 | Instrução anexada para P4-01: classificação e auditoria Unicode/CI P3 | 29/09/2026 | Autoriza tarefa/guia experimental, schemas, protocolo/harness e baseline de engenharia no cenário sem corpus. Proíbe modelos/treino/P5/push automático. Não é aprovação científica. ADR-021. |
| S13 | Instrução anexada de fechamento e saneamento de P4-01, com continuação autorizada | 29–30/09/2026 | Autoriza auditoria de SHAs/CI P3, política de imutabilidade do guia, métricas explícitas, testes e commit/push/CI do fechamento. Proíbe iniciar P4-01B, anotação/corpus humano, modelos ou P5. Mantém P4 parcial; extensão de ADR-021. |
| S14 | Instrução anexada P4-01B — Scientific classification protocol / Corpus & Annotation | 30/09/2026 | Autoriza protocolo provisório, contratos/pacotes/import offline, histórico de adjudicação e governança. Proíbe modelos/P5, coleta automática, ciência sem corpus humano e commit/push automático. ADR-022; não é aprovação científica. |
| S15 | Instrução humana anexada “Human checkpoint closure and scientific calibration preparation” | 30/09/2026 | Decide OQ-007/008/011/012/014/021 no estudo; revisores, fronteira, amostragem, metas e governança. Autoriza infraestrutura mínima, candidato real somente se elegível/permitido e commit/push/CI. Proíbe ciência inventada, modelo final e P5. ADR-023. |
| S16 | Instrução anexada “Historical Eligible Pool Acquisition and Calibration Candidate Construction” | 30/09/2026 | Autoriza aquisição real governada, pool histórico, seleção somente com 60 elegíveis, reposição prospectiva, commit/push/CI. Veda anotação/avaliação científica e P5. ADR-024; não confere direitos individuais. |
| V8 | NCBI E-utilities/PubMed Help/policies; ECDC RSS/Newsroom/data products/IP; NIST proporções | Consulta S16, 30/09–01/10/2026 UTC | Fontes oficiais de acesso/limites e proposta estatística; links canônicos em historical-acquisition-v1.md, 04-data-sources.md e 10-evaluation.md. |
| V7 | NCBI policies; ECDC intellectual property notices e RSS feeds | Consulta 30/09/2026 | Reconsulta oficial para S15; condições gerais não conferem direitos individuais. [Catálogo](04-data-sources.md#governança-e-disponibilidade-para-calibração--s15). |
| V6 | ECDC RSS feeds / intellectual property notices; RSS Advisory Board; Python XML docs | Consulta 29/09/2026 | Fonte oficial e condições no catálogo; formato RSS 2.0 conferido diretamente; smoke separado documentado em development.md. Não seleciona recorte AMR. |
| V5 | NCBI/NLM, documentação E-utilities e políticas de uso | Consulta 28/09/2026 | Verificação oficial atual registrada em [fontes](04-data-sources.md#verificação-oficial-de-acesso-pubmed--s9). Não equivale a execução live. |
| V1 | OMS, página sobre resistência antimicrobiana | Consulta 28/09/2026 | Apoio externo à definição de domínio; não comprova decisões do TCC. Link em `references.md`. |
| V2 | OMS, página One Health | Consulta 28/09/2026 | Apoio externo à definição de domínio. Recuperação por busca; abertura direta indisponível. |
| V3 | NCBI, Entrez Programming Utilities Help | Consulta 28/09/2026 | Confirma documentação oficial de E-utilities; nenhum conector testado. |
| V4 | Europe PMC, RESTful Web Service | Consulta 28/09/2026 | Confirma página oficial da API por busca; abertura direta retornou indisponibilidade. Contrato não foi homologado. |

O PDF e as transcrições não são redistribuídos neste pacote. As referências a páginas são à ordem física do PDF, começando em 1. O artefato original permanece como fonte do usuário; arquivos e links pessoais transitórios não são dependências operacionais do repositório.

## Mapa de leitura de S1

| Páginas | Evidência |
|---|---|
| 1 | Autor, título, orientador, instituição e data nominal. |
| 2–4 | Motivação, AMR/One Health, literatura e objetivo geral. |
| 4–5 | Cinco objetivos específicos; método em revisão, desenvolvimento e avaliação. |
| 6 | Declaração explícita de ausência de implementação/experimentos; fontes consideradas. |
| 7–8 | Camadas, RAG, onze agentes, tecnologias candidatas e Figura 1. |
| 9–11 | Discussões, limites, rastreabilidade, revisão humana e evolução incremental. |
| 12 | Cronograma histórico de 2026. |
| 13 | Doze entradas bibliográficas. |

## Semântica de status

| Termo | Significado |
|---|---|
| Established concept | Intenção/estrutura sustentada explicitamente por S1 ou instrução atual. Não prova implementação. |
| Proposed | Proposta técnica ou metodológica documentada, sem aprovação final. Identificar se veio do TCC, do histórico ou desta consolidação. |
| Candidate | Tecnologia/fonte em consideração. |
| Open / TBD | Escolha ou informação necessária ainda não determinada. |
| Planned | Entrega futura, sem evidência de conclusão. |
| Implemented | Código existente identificado, com validação registrada e alcance explícito. Fundação, ingestão e preparação possuem entregas verificadas; classificação experimental parcial em S12 não implica validação científica ou conclusão do pipeline-alvo. |
| Selected | Tecnologia cuja escolha tenha evidência explícita e alcance definido. Python 3.12, venv e unittest estão selecionados para a fundação local (S7/ADR-014). |
| TODO | Trabalho documental ou técnico necessário para preencher lacuna identificada. |

Prioridades P0/P1/P2 são **propostas desta consolidação** para ordenar trabalho: essencial ao piloto, próximo incremento e evolução. Não são aprovação acadêmica nem níveis clínicos de urgência.

## Tratamento de divergências

Instrução explícita atual governa o escopo de trabalho. Para fatos históricos, preservar a evidência original e preferir decisão posterior somente quando claramente identificada como decisão. Uma sugestão recente do assistente não substitui uma decisão documentada. O PDF tem data nominal; não é possível estabelecer a ordem exata de todas as revisões.

A hierarquia operacional para agentes está em [AGENTS.md](../AGENTS.md). Divergências específicas ficam em [context-audit.md](context-audit.md); escolhas arquiteturais em [15-decisions.md](15-decisions.md). Todas as decomposições adicionais — IDs, contratos, modelo de dados, métricas detalhadas e fases técnicas — são propostas editoriais desta consolidação quando S1 não as define.

## Status tecnológicos atuais (S8)

CONFIRMED, LOCAL/DEV, TARGET, TARGET-PROTOTYPE, TARGET-CANDIDATE, OPEN, OPTIONAL e
ALTERNATIVE são definidos em [technology-stack.md](technology-stack.md). São eixos
distintos dos estados de implementação e da procedência histórica desta seção.
Selected/Candidate/Open em documentos históricos não substituem as decisões atuais.

## S17 — origem das decisões atuais

Instrução humana explícita de 2026-10-01 autoriza reauditoria temporal/direitos e
investigação histórica oficial ECDC, proíbe seleção N=60 e fecha relevance-ci-v1.
Não atribuir essas decisões ao TCC I. [ADR-025](15-decisions.md#adr-025--evidência-temporal-direitos-e-quatro-populações),
[método e contagens](eligibility-reaudit-v1.md) e
[execução verificável](development.md#reauditoria-de-elegibilidade--s17) distinguem
software, materialização, elegibilidade e ciência não executada. S7–S16 preservados.
