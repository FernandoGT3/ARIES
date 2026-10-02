# Fontes de dados

## Escopo e status

Catálogo multi-fonte. PubMed foi implementado em S9; S10 acrescenta RSS 2.0 genérico e valida ECDC/SRC-009. Demais integrações continuam candidatas. S1 p.6 apresenta uma lista ampla; pp.7–8 priorizam RSS, NewsAPI, PubMed API, Europe PMC e scraping controlado. S8/ADR-004 define PubMed como primeira fatia de P2-01 em uma arquitetura multi-fonte; o acesso técnico foi verificado em S9; a estratégia científica das consultas permanece OPEN. Fontes mencionadas somente no histórico/exemplos estão identificadas separadamente em cada ficha.

URLs documentais não são endpoints implementados. Autenticação, frequência e termos não documentados permanecem TBD; não se presume acesso anônimo, gratuito ou licença aberta. Toda periodicidade deve ser compatível com a fonte e o objetivo de avaliação. A verificação externa V3/V4 localizou documentação, mas não testou integração.

## Critérios propostos para habilitar uma fonte

Confirmar pertinência AMR/One Health, publicador original, estabilidade do identificador, acesso permitido, campos disponíveis, limites/autenticação, licença por conteúdo, frequência, cobertura de idiomas/tempo, riscos de duplicação e custo. Criar fixture autorizada e teste de coleta/normalização. Registrar decisão em OQ-001 e ADR-004. Nenhuma ficha autoriza contornar autenticação, paywall ou bloqueio de acesso.

## SRC-001 — RSS de portais oficiais e jornalísticos

**Tipo:** Mecanismo de distribuição; a fonte editorial é cada portal.

**URL/API:** feeds concretos não identificados em S1; S10 verifica o feed ECDC de notícias na seção final.

**Método de acesso:** Leitura de feeds, prevista em S1.

**Formato:** RSS 2.0 UTF-8 implementado em S10; Atom/RSS 1.0 futuros. Description não é full text.

**Autenticação:** Depende do feed. ECDC verificado sem credenciais; demais feeds exigem conferência.

**Frequência esperada:** TBD — nenhuma cadência numérica foi definida no projeto.

**Dados coletados:** Itens, links, datas e metadata disponíveis. S10 implementa o mapeamento RSS e verifica três itens ECDC, sem versionar conteúdo real.

**Limitações:** Feed pode conter só resumo; duplicação e cobertura dependem do portal.

**Licença / termos de uso:** TBD — registrar versão, URL e condições aplicáveis a conteúdo, armazenamento e redistribuição.

**Confiabilidade:** Avaliar por publicador e item, não pelo protocolo RSS.

**Prioridade:** Grupo priorizado em S1, pp.6–7; feeds finais Open.

**Status:** RSSCollector genérico Implemented em S10/P2-02; source-id/URL configuráveis, testes offline e smoke ECDC PASSED.

## SRC-002 — NewsAPI

**Tipo:** Agregador de notícias.

**URL/API:** TBD — endpoint/plano não registrados em S1.

**Método de acesso:** API considerada em S1; contrato a verificar.

**Formato:** TBD — contrato não validado.

**Autenticação:** TBD — confirmar na documentação/contrato da fonte antes da implementação.

**Frequência esperada:** TBD — nenhuma cadência numérica foi definida no projeto.

**Dados coletados:** Metadados de notícia, origem e conteúdo permitido pelo contrato. Coleta planejada; nenhum dado foi coletado nesta consolidação.

**Limitações:** Cobertura, histórico, disponibilidade do texto e limites do plano TBD.

**Licença / termos de uso:** TBD — registrar versão, URL e condições aplicáveis a conteúdo, armazenamento e redistribuição.

**Confiabilidade:** Agregação não valida editorialmente cada notícia.

**Prioridade:** Priorizada em S1, pp.6–7; uso no piloto Open.

**Status:** Candidate; não implementada.

## SRC-003 — PubMed

**Tipo:** Base bibliográfica científica; primeira fatia técnica, não fonte central.

**Status:** Collector Implemented em S9/ADR-018; evidência offline e status live em
[development.md](development.md). Recorte do estudo CLOSED em S15/OQ-011; queries S16 versionadas e aquisição histórica limitada em [historical-acquisition-v1.md](historical-acquisition-v1.md).

**Acesso:** ESearch/EFetch XML oficiais. Query fornecida pelo chamador, email/tool
identificam o cliente e chave opcional vem do ambiente. Sem scraping, PMC ou full text.

**Dados:** PMID, título, abstract disponível, datas literais, idiomas e metadata
bibliográfica. [Mapeamento e limites](09-data-model.md#evolução-p2-01--contratos-v2).

**Confiabilidade:** Indexação não confirma conclusões nem implica revisão por pares.
Abstract não é artigo completo; ausência de abstract é válida.

**Uso:** Acesso técnico conferido abaixo; licença de cada conteúdo e política geral
de retenção/redistribuição permanecem OQ-021. Fixtures locais são sintéticas.

## SRC-004 — Europe PMC

**Tipo:** Base e agregador de literatura científica.

**URL/API:** [RESTful Web Service](https://europepmc.org/RestfulWebService), V4; endpoint da operação TBD.

**Método de acesso:** API considerada em S1.

**Formato:** TBD por operação; formatos não homologados.

**Autenticação:** TBD — confirmar na documentação/contrato da fonte antes da implementação.

**Frequência esperada:** TBD — nenhuma cadência numérica foi definida no projeto.

**Dados coletados:** Metadados, resumos e texto integral quando disponível e permitido. Coleta planejada; nenhum dado foi coletado nesta consolidação.

**Limitações:** Sobreposição com PubMed; acesso a metadados não garante licença do texto integral.

**Licença / termos de uso:** TBD — registrar versão, URL e condições aplicáveis a conteúdo, armazenamento e redistribuição.

**Confiabilidade:** Distinguir artigo, preprint e outros tipos.

**Prioridade:** Priorizada em S1, pp.6–7.

**Status:** Candidate; documentação localizada, integração não testada; não implementada.

## SRC-005 — SciELO

**Tipo:** Coleção/plataforma de publicações científicas.

**URL/API:** TBD — serviço e coleção a selecionar.

**Método de acesso:** API/exportação/scraping: TBD, verificar opção permitida.

**Formato:** TBD.

**Autenticação:** TBD — confirmar na documentação/contrato da fonte antes da implementação.

**Frequência esperada:** TBD — nenhuma cadência numérica foi definida no projeto.

**Dados coletados:** Metadados e conteúdo científico permitido. Coleta planejada; nenhum dado foi coletado nesta consolidação.

**Limitações:** Coleções, idiomas, cobertura e permissões variam; contrato TBD.

**Licença / termos de uso:** TBD — registrar versão, URL e condições aplicáveis a conteúdo, armazenamento e redistribuição.

**Confiabilidade:** Avaliação por artigo e contexto de publicação.

**Prioridade:** Considerada em S1 p.6; ordem do piloto Open.

**Status:** Candidate; não implementada.

## SRC-006 — ProMED

**Tipo:** Vigilância baseada em relatos e fontes abertas.

**URL/API:** [Página registrada no TCC](https://www.promedmail.org/about-promed); API/feed TBD; URL histórica não homologada nesta consolidação.

**Método de acesso:** TBD — confirmar condições atuais de acesso automatizado.

**Formato:** TBD.

**Autenticação:** TBD — confirmar na documentação/contrato da fonte antes da implementação.

**Frequência esperada:** TBD — nenhuma cadência numérica foi definida no projeto.

**Dados coletados:** Relatos, comentários, datas, locais e referências originais quando disponíveis. Coleta planejada; nenhum dado foi coletado nesta consolidação.

**Limitações:** Disponibilidade, autenticação e condições de reprodução não verificadas.

**Licença / termos de uso:** TBD — registrar versão, URL e condições aplicáveis a conteúdo, armazenamento e redistribuição.

**Confiabilidade:** Preservar distinção entre relato, comentário e confirmação citada.

**Prioridade:** Considerada em S1 pp.3,6; ordem do piloto Open.

**Status:** Candidate; não implementada.

## SRC-007 — HealthMap

**Tipo:** Sistema agregador de vigilância epidemiológica.

**URL/API:** TBD — interface de acesso a dados não definida em S1.

**Método de acesso:** TBD; não assumir API aberta.

**Formato:** TBD.

**Autenticação:** TBD — confirmar na documentação/contrato da fonte antes da implementação.

**Frequência esperada:** TBD — nenhuma cadência numérica foi definida no projeto.

**Dados coletados:** Registros agregados de eventos, localização, data e origem, se permitido. Coleta planejada; nenhum dado foi coletado nesta consolidação.

**Limitações:** Pode republicar fontes já coletadas; independência da evidência precisa ser verificada.

**Licença / termos de uso:** TBD — registrar versão, URL e condições aplicáveis a conteúdo, armazenamento e redistribuição.

**Confiabilidade:** Deriva das fontes subjacentes; rastrear até a publicação original.

**Prioridade:** Considerada em S1 pp.2–3,6.

**Status:** Candidate; não implementada.

## SRC-008 — PAHO / OPAS

**Tipo:** Organização internacional; publicações oficiais.

**URL/API:** TBD — seção, feed ou API específicos.

**Método de acesso:** APIs/RSS/scraping controlado são possibilidades gerais de S1, não acesso confirmado por fonte.

**Formato:** TBD — selecionar publicação concreta.

**Autenticação:** TBD — confirmar na documentação/contrato da fonte antes da implementação.

**Frequência esperada:** TBD — nenhuma cadência numérica foi definida no projeto.

**Dados coletados:** Boletins, relatórios, comunicados e metadados pertinentes. Coleta planejada; nenhum dado foi coletado nesta consolidação.

**Limitações:** Periodicidade, revisões e formatos podem variar por produto.

**Licença / termos de uso:** TBD — registrar versão, URL e condições aplicáveis a conteúdo, armazenamento e redistribuição.

**Confiabilidade:** Fonte institucional; verificar data, escopo e afirmação original.

**Prioridade:** Considerada em S1 p.6.

**Status:** Candidate; não implementada.

## SRC-009 — ECDC

**Tipo:** Agência de saúde pública; publicações oficiais.

**Status:** Fatia News/press releases via RSS 2.0 **Implemented** em S10/P2-02,
source_id=ecdc_news; smoke live PASSED. Outros produtos/formatos continuam Candidate.

**Acesso e condições:** [verificação oficial RSS ECDC](#verificação-oficial-rss-ecdc--s10--p2-02)
centraliza URL, método, formato, data, autenticação, termos, frequência e limitações.

**Dados:** metadados e description do feed; sem abrir páginas/PDFs. Fonte institucional
não confirma automaticamente afirmações. Recorte AMR/One Health e periodicidade
permanecem OPEN. Origem no catálogo: S1 p.6; escolha técnica de feed: S10.

## SRC-010 — WHO / OMS

**Tipo:** Organização internacional; publicações oficiais.

**URL/API:** [Página temática AMR](https://www.who.int/health-topics/antimicrobial-resistance), V1; produto/API de ingestão TBD.

**Método de acesso:** TBD — página temática é referência, não endpoint de integração escolhido.

**Formato:** TBD.

**Autenticação:** TBD — confirmar na documentação/contrato da fonte antes da implementação.

**Frequência esperada:** TBD — nenhuma cadência numérica foi definida no projeto.

**Dados coletados:** Publicações e comunicados pertinentes; conjunto efetivo TBD. Coleta planejada; nenhum dado foi coletado nesta consolidação.

**Limitações:** Revisões e diferentes produtos não devem ser tratados como eventos idênticos.

**Licença / termos de uso:** TBD — registrar versão, URL e condições aplicáveis a conteúdo, armazenamento e redistribuição.

**Confiabilidade:** Fonte institucional; verificar evidência e data de cada afirmação.

**Prioridade:** Considerada em S1 p.6.

**Status:** Candidate; não implementada.

## SRC-011 — ANVISA

**Tipo:** Agência governamental; publicações oficiais.

**URL/API:** TBD — seção, feed ou API específicos.

**Método de acesso:** TBD — acesso automatizado permitido a confirmar.

**Formato:** TBD.

**Autenticação:** TBD — confirmar na documentação/contrato da fonte antes da implementação.

**Frequência esperada:** TBD — nenhuma cadência numérica foi definida no projeto.

**Dados coletados:** Alertas, boletins e outros documentos pertinentes ao piloto. Coleta planejada; nenhum dado foi coletado nesta consolidação.

**Limitações:** Formato e frequência por tipo de publicação ainda abertos.

**Licença / termos de uso:** TBD — registrar versão, URL e condições aplicáveis a conteúdo, armazenamento e redistribuição.

**Confiabilidade:** Fonte institucional; manter contexto regulatório e escopo do comunicado.

**Prioridade:** Considerada em S1 p.6.

**Status:** Candidate; não implementada.

## SRC-012 — GDELT

**Tipo:** Agregador de notícias e eventos.

**URL/API:** TBD — produto e API a escolher.

**Método de acesso:** TBD — S1 descreve a base, sem contrato de ingestão.

**Formato:** TBD.

**Autenticação:** TBD — confirmar na documentação/contrato da fonte antes da implementação.

**Frequência esperada:** TBD — nenhuma cadência numérica foi definida no projeto.

**Dados coletados:** Notícias/metadados relevantes conforme produto selecionado. Coleta planejada; nenhum dado foi coletado nesta consolidação.

**Limitações:** Dados derivados não confirmam eventos; deduplicação e cobertura precisam de avaliação.

**Licença / termos de uso:** TBD — registrar versão, URL e condições aplicáveis a conteúdo, armazenamento e redistribuição.

**Confiabilidade:** Rastrear publicador original; não atribuir certeza ao agregador.

**Prioridade:** Discutida na fundamentação S1 p.3; não está no grupo técnico mais priorizado.

**Status:** Candidate / prioridade Open; não implementada.

## SRC-013 — CDC

**Tipo:** Agência governamental; informação de saúde pública.

**URL/API:** [Página citada em S1 p.13](https://www.cdc.gov/antimicrobial-resistance/data-research/facts-stats/index.html); produto/API de ingestão TBD.

**Método de acesso:** TBD — referência bibliográfica não estabelece conector.

**Formato:** TBD.

**Autenticação:** TBD — confirmar na documentação/contrato da fonte antes da implementação.

**Frequência esperada:** TBD — nenhuma cadência numérica foi definida no projeto.

**Dados coletados:** Informação institucional sobre AMR, se incluída no piloto. Coleta planejada; nenhum dado foi coletado nesta consolidação.

**Limitações:** A página citada não é necessariamente uma fonte de eventos ou feed.

**Licença / termos de uso:** TBD — registrar versão, URL e condições aplicáveis a conteúdo, armazenamento e redistribuição.

**Confiabilidade:** Fonte institucional; preservar limites do conteúdo.

**Prioridade:** S1 p.13 e exemplos S2; não confirmado como fonte inicial de ingestão.

**Status:** Open — referência confirmada; integração não definida; não implementada.

## SRC-014 — Crossref

**Tipo:** Infraestrutura/agregador de metadados científicos.

**URL/API:** TBD — contrato não presente em S1.

**Método de acesso:** TBD.

**Formato:** TBD.

**Autenticação:** TBD — confirmar na documentação/contrato da fonte antes da implementação.

**Frequência esperada:** TBD — nenhuma cadência numérica foi definida no projeto.

**Dados coletados:** Possível enriquecimento bibliográfico; escopo a validar. Coleta planejada; nenhum dado foi coletado nesta consolidação.

**Limitações:** Metadados bibliográficos não substituem evidência no texto.

**Licença / termos de uso:** TBD — registrar versão, URL e condições aplicáveis a conteúdo, armazenamento e redistribuição.

**Confiabilidade:** Avaliar qualidade/completude do registro e publicação original.

**Prioridade:** Mencionada no histórico resumido S3/S2; sem prioridade aprovada.

**Status:** Candidate / confirmar uso; não implementada.

## SRC-015 — Semantic Scholar

**Tipo:** Agregador e ferramenta de descoberta científica.

**URL/API:** TBD — contrato não presente em S1.

**Método de acesso:** TBD.

**Formato:** TBD.

**Autenticação:** TBD — confirmar na documentação/contrato da fonte antes da implementação.

**Frequência esperada:** TBD — nenhuma cadência numérica foi definida no projeto.

**Dados coletados:** Possível descoberta/enriquecimento de publicações. Coleta planejada; nenhum dado foi coletado nesta consolidação.

**Limitações:** Cobertura, políticas de acesso e duplicação TBD.

**Licença / termos de uso:** TBD — registrar versão, URL e condições aplicáveis a conteúdo, armazenamento e redistribuição.

**Confiabilidade:** Publicação original continua sendo a evidência.

**Prioridade:** Mencionada no histórico resumido S3/S2.

**Status:** Candidate / confirmar uso; não implementada.

## SRC-016 — OpenAlex

**Tipo:** Catálogo/agregador de informação científica.

**URL/API:** TBD — contrato não presente em S1.

**Método de acesso:** TBD.

**Formato:** TBD.

**Autenticação:** TBD — confirmar na documentação/contrato da fonte antes da implementação.

**Frequência esperada:** TBD — nenhuma cadência numérica foi definida no projeto.

**Dados coletados:** Possível descoberta e metadados bibliográficos. Coleta planejada; nenhum dado foi coletado nesta consolidação.

**Limitações:** Cobertura, atualização e regras de acesso TBD.

**Licença / termos de uso:** TBD — registrar versão, URL e condições aplicáveis a conteúdo, armazenamento e redistribuição.

**Confiabilidade:** Metadados não validam resultados científicos.

**Prioridade:** Mencionada no histórico resumido S3/S2.

**Status:** Candidate / confirmar uso; não implementada.

## SRC-017 — Google News

**Tipo:** Agregador/descoberta de notícias.

**URL/API:** TBD — acesso automatizado não definido.

**Método de acesso:** TBD; não presumir API pública ou permissão de scraping.

**Formato:** TBD.

**Autenticação:** TBD — confirmar na documentação/contrato da fonte antes da implementação.

**Frequência esperada:** TBD — nenhuma cadência numérica foi definida no projeto.

**Dados coletados:** Possíveis links e metadados de notícias relevantes. Coleta planejada; nenhum dado foi coletado nesta consolidação.

**Limitações:** Duplicação, mudanças de acesso e condições de uso a verificar.

**Licença / termos de uso:** TBD — registrar versão, URL e condições aplicáveis a conteúdo, armazenamento e redistribuição.

**Confiabilidade:** Avaliar publicador original e fontes citadas.

**Prioridade:** Mencionada no histórico resumido S3/S2.

**Status:** Candidate / confirmar uso; não implementada.

## SRC-018 — EpiWATCH

**Tipo:** Sistema de vigilância por fontes abertas; referência de pesquisa.

**URL/API:** TBD — S1 utiliza estudo sobre o sistema, sem endpoint de dados.

**Método de acesso:** TBD; não assumir disponibilidade de integração.

**Formato:** TBD.

**Autenticação:** TBD — confirmar na documentação/contrato da fonte antes da implementação.

**Frequência esperada:** TBD — nenhuma cadência numérica foi definida no projeto.

**Dados coletados:** Possíveis sinais/relatos apenas se acesso e uso forem acordados. Coleta planejada; nenhum dado foi coletado nesta consolidação.

**Limitações:** Estudo científico sobre sistema não estabelece acesso aos seus dados.

**Licença / termos de uso:** TBD — registrar versão, URL e condições aplicáveis a conteúdo, armazenamento e redistribuição.

**Confiabilidade:** Preservar origem e nível de confirmação de cada relato.

**Prioridade:** Referência em S1 p.2; integração só sugerida no histórico.

**Status:** Open — referência consolidada; integração não estabelecida; não implementada.

## Metadados mínimos propostos

Identidade da fonte/publicador, ID externo, URL original e de aquisição, data de publicação conhecida, instante da coleta, idioma, tipo de documento, versão/hash do conteúdo, licença/status de uso e relação com fontes republicadas. Campos ausentes devem permanecer explicitamente desconhecidos. Ver [09-data-model.md](09-data-model.md).

## Lacunas

Além de PubMed e do feed ECDC verificado, portais/feeds concretos, consultas científicas, janela temporal e condições por integração continuam **TBD**. Não é possível deduzir esses contratos apenas da presença do nome de uma fonte no TCC.

## Insumo local de testes (S7)

A [fixture sintética](../tests/fixtures/README.md) testa contratos de P1-01 sem
fonte externa. `synthetic-local` não é ficha SRC nem coletor e não é evidência de acesso externo. OQ-001 foi resolvida por decisão S8;
recorte e uso real permaneciam OQ-011/OQ-013 (histórico; uso/retenção agora OQ-021). Nenhum endpoint ou condição de acesso foi homologado em S7.

## Collector boundary e múltiplas categorias (S8)

Ciência (PubMed/Europe PMC/SciELO), notícias (RSS/NewsAPI), fontes oficiais
(WHO/PAHO/ECDC/ANVISA) e vigilância (ProMED/fontes aprovadas) são categorias do
alvo. Payload específico → collector → RawDocument é a fronteira canônica.
Responsabilidades e contrato conceitual mínimo: [ADR-004](15-decisions.md#adr-004--fontes-do-primeiro-piloto).

`source_id` identifica a origem concreta: `pubmed` corresponde a SRC-003; um futuro
feed RSS terá ID próprio do publicador/feed, não apenas `rss`. `external_id`
conserva o identificador estável da fonte (PMID real quando fornecido pelo PubMed).
Repository resolve dupla externa e retorna ID interno canônico. URLs/hash não
são identidade primária. Não há matching entre fontes nesta fase.

## Verificação oficial de acesso PubMed — S9

Consulta em **2026-09-28**, antes da implementação HTTP. Fontes primárias:

| Fonte oficial | Condição verificada / aplicação |
|---|---|
| [NCBI: E-utilities In-Depth](https://www.ncbi.nlm.nih.gov/sites/books/NBK25499/) (revisão indicada: 04/03/2026) | ESearch em `https://eutils.ncbi.nlm.nih.gov/entrez/eutils/esearch.fcgi`: db, term, retmode; retstart/retmax delimitam IDs. PubMed limita ESearch aos primeiros 10000 resultados. EFetch em `https://eutils.ncbi.nlm.nih.gov/entrez/eutils/efetch.fcgi`: db, lista id e retmode=xml. Para listas acima de cerca de 200 IDs recomenda POST. Incluir tool e email; caracteres da query precisam de URL encoding. |
| [NCBI: Usage Guidelines](https://www.ncbi.nlm.nih.gov/sites/books/NBK25497/) e [guia NCBI E-Utilities](https://eutilities.github.io/site/API_Key/usageandkey/) | Até 3 requisições/s por IP sem chave; padrão até 10/s com api_key. Grandes trabalhos nos fins de semana ou 21h–5h Eastern nos dias úteis. Registro de tool/email é incentivado; exigido para restaurar acesso bloqueado. Apenas enviar parâmetros não comprova registro. Não foi enviado email de registro nesta tarefa. History/batching é recomendado para grandes volumes. |
| [NCBI: políticas de uso e disclaimer](https://www.ncbi.nlm.nih.gov/home/about/policies/) | Exibir aviso NCBI; abstracts podem ter copyright de autores/editoras. Acesso público não autoriza redistribuição irrestrita. O ARIES mostra link do aviso no help e na execução. Nenhum corpus real é versionado. |
| [NLM: elementos PubMed XML](https://www.nlm.nih.gov/bsd/licensee/data_elements_doc.html) e [datas de publicação](https://www.nlm.nih.gov/bsd/licensee/elements_article_source.html) | Tags exportadas distinguem datas, estrutura do resumo e metadata bibliográfica. Preservar componentes disponíveis e sua origem, sem completar mês/dia. A documentação histórica de elementos não é tratada como garantia de schema completo atual. |

**Escolhas locais do ARIES, não limites alegados da NCBI:** até 1000 registros por
execução, lotes de 1–100 (padrão 20), query obrigatória até 2000 caracteres. ESearch
captura uma lista limitada uma vez; EFetch percorre lotes dessa lista. `limited` na
saída explicita recorte. Não usa History/EDirect nem oferece coleta exaustiva.

Padrão 2 requisições/s, configurável até o limite verificado segundo presença de
chave. Limitador é por instância sequencial: operador deve coordenar outros processos
que compartilham IP/chave. Execuções grandes devem respeitar os horários oficiais;
este protótipo não implementa scheduler. Timeout socket 20 s (máximo configurável 60),
resposta até 8 MiB, HTTPS fixo, redirects rejeitados. Timeout não é deadline total.

Não foi encontrada receita específica de backoff nas páginas NCBI consultadas.
Política local: até 3 tentativas, backoff exponencial a partir de 1 s; somente
falhas de rede/timeout e HTTP 408/429/500/502/503/504. TLS, demais HTTP, parsing,
resposta parcial e erro de contrato não são repetidos automaticamente. Retry-After
numérico ou HTTP-date é respeitado conforme [RFC 9110](https://www.rfc-editor.org/rfc/rfc9110.html#name-retry-after);
se exigir mais de 60 s, encerra como recuperável, sem repetir antes do prazo.
Mensagem de erro XML/HTTP 200 é SOURCE_ERROR, nunca coleta vazia. Bloqueio 403 é
terminal: não contorna controles, não segue outros hosts e não insiste.

**Limite da verificação:** consultar documentação não comprova disponibilidade da
API nem resultado científico. Registro de execução live separado em development.md.

## Verificação oficial RSS ECDC — S10 / P2-02

Verificado em **2026-09-29** (V6), antes do smoke. Fonte escolhida: **ECDC,
News/press releases**, SRC-009 distribuída pelo mecanismo SRC-001; source_id
configurado **ecdc_news**, transport **rss**. Não é feed exclusivo de AMR:
seleção de relevância/cobertura científica continua OQ-011 OPEN.

| Item | Evidência / condição |
|---|---|
| Diretório oficial | [ECDC RSS feeds](https://www.ecdc.europa.eu/en/rss-feeds), atualizado em 29/01/2026; link News/press releases. |
| Endpoint oficial | [ECDC news feed](https://www.ecdc.europa.eu/en/taxonomy/term/1307/feed). Não derivado de scraping. |
| Formato | GET retornou 200, application/rss+xml; charset=utf-8, RSS 2.0, 10 itens e 7681 bytes em 2026-09-29T13:22:21Z. |
| Acesso/autenticação | Feed público indicado para assinatura; acesso observado sem autenticação. Nenhuma chave/conta utilizada. |
| Limites/frequência/SLA | Rate limit numérico, frequência garantida e SLA: **TBD / NOT DOCUMENTED** nas páginas consultadas. Uma consulta pelo serviço de navegação retornou 429; verificação direta posterior retornou 200. Isso não estabelece limite oficial. |
| Licença | [ECDC intellectual property notices](https://www.ecdc.europa.eu/en/ecdc-intellectual-property-notices): salvo indicação contrária, material cujo copyright pertence ao ECDC é CC BY 4.0. Exige atribuição ao ECDC, link da licença e indicação de modificações. Conteúdo de terceiros está excluído dessa permissão geral. |
| Armazenamento/redistribuição | Permissão de reprodução/adaptação/distribuição conforme as condições acima; direitos de terceiros devem ser conferidos por item. Prazo local de retenção e política específica para arquivo de feeds: **TBD / NOT DOCUMENTED**. OQ-021 mantém governança aberta. Smoke local não publica corpus. |
| Limitações | Janela finita de itens, possível mudança/remoção; não prova completude histórica, pertinência AMR, independência de evidência ou confirmação epidemiológica. Description é conteúdo do feed, nunca presumido full text; links não são visitados. |

Política **local**, não atribuída ao ECDC: uma resposta por execução manual,
max-records limita itens mapeados (não bytes baixados), timeout socket padrão 20 s
(máximo 60 s), resposta até 2 MiB. Até 3 tentativas para rede/timeout ou
408/429/500/502/503/504, com backoff 1/2 s e Retry-After; espera acima de 60 s
encerra como recuperável, sem repetir antes do prazo. Redirects são rejeitados,
não seguidos. 403 é terminal. Sem agendamento, polling ou consultas concorrentes;
ETag/Last-Modified e polling condicional: FUTURE. Demais condições por feed devem
ser verificadas pelo operador antes de configurar uma nova origem.

Parser conforme [RSS 2.0](https://www.rssboard.org/rss-specification), com subset
explicitado no [modelo RSS](09-data-model.md#mapeamento-rss--p2-02). Atom/RDF RSS 1.0
continuam futuros. [Proteções e limites XML da biblioteca padrão](https://docs.python.org/3.12/library/xml.html)
orientam limites locais de bytes, profundidade e nós, recusa de DTD/entidades e
UTF-8 obrigatório. Nenhum XML é executado ou resolve recursos externos.

## Governança e disponibilidade para calibração — S15

OQ-021 CLOSED como política por item/artefato, **direitos individuais ainda não
confirmados**. [Protocolo canônico](classification-annotation-protocol-v1.md#direitos-e-redistribuição--oq-021-closed-como-política).
S15 reconsultou em 2026-09-30 as [políticas NCBI](https://www.ncbi.nlm.nih.gov/home/about/policies/):
abstracts podem ter direitos de autores/publishers; acesso via PubMed não concede
licença uniforme de redistribuição. As [condições ECDC](https://www.ecdc.europa.eu/en/ecdc-intellectual-property-notices)
estabelecem CC BY 4.0 para conteúdo de titularidade ECDC salvo indicação contrária,
com atribuição e demais condições; conteúdo de terceiros requer exame específico.
Nenhuma dessas regras gerais foi convertida em permissão de cada item.

A [página oficial RSS](https://www.ecdc.europa.eu/en/rss-feeds) aponta News/Press e
conteúdo recente, sem demonstrar API de arquivo histórico. O collector existente
lê um feed finito; não implementa recuperação de 2025–agosto/2026. Não foi feito
scraping, inventado endpoint/paginação ou iniciado novo lote nesta sessão.

Auditoria local read-only S15, preservando datas literais dos smokes:

| Pool local | Quantidade | Publicação registrada | Elegíveis pela janela |
|---|---|---|---|
| PubMed | 3 snapshots | 2027 Jul 23; 2027 Mar; 2027 Feb | 0 |
| ECDC News | 3 snapshots | 28, 21 e 16 de setembro de 2026 | 0 |

Datas futuras do PubMed não foram corrigidas/inferidas; aqui apenas determinam
exclusão temporal. Nenhum PreparedDocument científico ou direito individual do
estudo foi registrado. **Calibration Corpus = NOT CREATED.** Necessário obter pool
histórico permitido/reproduzível, inclusive negativos e random source, e registrar
queries/universo/condições por artefato. Direitos gerais não resolvem essa lacuna.
Português/SciELO/OPAS/ANVISA ficam para validação externa versionada. Seções S9/S10
acima descrevem o histórico técnico e de governança, sucedido por esta política.

## Auditoria histórica de aquisição — S16

[Estratégia canônica](historical-acquisition-v1.md): queries de smoke não são queries
do estudo. PubMed usa ESearch mensal e EFetch por IDs, com API oficial, sem scraping;
traduções, warnings, contagens, frames e limites ficam no recibo. [E-utilities](https://www.ncbi.nlm.nih.gov/sites/books/NBK25499/)
documenta paginação/limite de busca PubMed; [PubMed Help](https://pubmed.ncbi.nlm.nih.gov/help/)
explica idioma e publicação, incluindo datas impressas/eletrônicas. O filtro remoto
não substitui validação conservadora da data/idioma canônicos preservados pelo parser.
Não houve mudança retroativa desses parsers para aumentar elegibilidade.

Reconsultados diretório [RSS](https://www.ecdc.europa.eu/en/rss-feeds),
[Newsroom](https://www.ecdc.europa.eu/en/news-events),
[data dashboards/databases](https://www.ecdc.europa.eu/en/data-dashboards-and-databases)
e [condições de propriedade intelectual](https://www.ecdc.europa.eu/en/ecdc-intellectual-property-notices).
Essas interfaces não demonstraram, nesta auditoria, arquivo RSS/API News que recupere
toda a janela. Newsroom HTML e produtos de dados não foram convertidos em conectores
ou autorização de scraping. Isso não prova inexistência de uma interface oficial;
ela permanece por confirmar com documentação aplicável.

Execução S16: feed atual retornou 10 itens, publicação 2026-07-28 a 2026-09-28;
6 dentro da janela, 4 fora. Nenhum item do feed observado cobre 2025/janeiro–junho
2026. Todos pertencem ao mecanismo random_source; os demais estratos ECDC estão
vazios. PubMed adquiriu 240 registros em frames limitados, sem cobertura exaustiva.
Direitos individuais não registrados: todos os 250 snapshots são reference_only,
0 elegíveis. Metadados/datas, hashes e totais em
[development.md](development.md#aquisição-histórica--s16). Sem filtro geográfico.

## Reauditoria vigente S17

A decisão S17 usa dp/pdat como publicação do estudo PubMed. Licenças por artigo PMC
via JATS/EFetch e direitos limitados de resumos editoriais ECDC são registrados por
artefato; filiação PMC não prova Open Access Subset/reutilização. O antigo PMC OA Web
Service está desativado. Search e Newsroom ECDC foram auditados com regras de acesso;
filtros ignorados impedem confirmar cobertura histórica. RSS continua incremental.
O [documento canônico S17](eligibility-reaudit-v1.md) registra interfaces, fontes
oficiais, limites, direitos, datas e resultados, substituindo as interpretações S16
explicitamente indicadas sem apagar sua evidência histórica.

## Estado S18 — fontes e expansão governada

Políticas `pubmed-pmc-text-v1` e `ecdc-editorial-summary-v1` resolvem direitos por
artefato, com override completo e quatro permissões independentes. Regras, evidência
oficial e exceções no [método S18](governed-expansion-v1.md#direitos-por-fonte-e-por-artefato).
415 PMIDs já descobertos foram materializados: 655 PubMed/11 ECDC no pool atual.
Nenhuma descoberta nova nem extensão para full text. ECDC: nova consulta aos termos
via ferramenta web recebeu HTTP 429; chamadas posteriores ao host foram interrompidas.
Search/listagens não ganharam cobertura histórica validada. Não houve endpoint inventado,
bypass ou ajuste de quotas. [Evidência e limites](development.md#expansão-governada--s18).

## Investigação de capacidade S19

Search, Newsroom, AMR, One Health, sitemap HTML descoberto e diretório RSS oficiais
foram consultados. Categoria 1307 é mais ampla que notícias: filtro local ct-news,
reconfirmado no item. Algumas respostas aplicaram parâmetros, outras os ignoraram
inclusive em cursores retornados pela própria fonte. S19 observou 62 HTTP 200,
nenhum novo 429; isso não invalida o bloqueio histórico S18 nem comprova exaustão.
[Método](ecdc-historical-capacity-v1.md) e [recibos/resultados](development.md#capacidade-histórica-ecdc--s19).
ECDC_CAPACITY_UNRESOLVED; não substituir déficit por PubMed, PDFs ou outra fonte.
