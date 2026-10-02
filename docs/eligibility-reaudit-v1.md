# S17 — Reauditoria temporal, direitos e eligible pool

**Estado:** infraestrutura IMPLEMENTED; pool PARTIAL; calibração NOT CREATED.
Continuidade de P4-01B, conforme [ADR-025](15-decisions.md#adr-025--evidência-temporal-direitos-e-quatro-populações).
Decisões humanas explícitas da tarefa S17 em 2026-10-01, posteriores a S16;
não são resultados do TCC I nem homologação científica. Guia/protocolo seguem
READY FOR CALIBRATION / NOT FROZEN. Anotação e avaliação NOT PERFORMED;
agreement NOT CALCULATED; P4-01 parcial e P5-01 NOT STARTED.

## Semântica temporal e conflito resolvido

Para este estudo, publicação PubMed significa **Date of Publication `[dp]` / `[pdat]`**,
na janela inclusiva 2025-01-01–2026-08-31. S16 filtrava localmente a data preferida
pelo parser (`JournalIssue/PubDate`, fallback `ArticleDate`); esse filtro podia
contradizer o índice usado na recuperação. S17 corrige o **gate de elegibilidade**,
sem reescrever datas ou snapshots S16. O [guia oficial PubMed](https://pubmed.ncbi.nlm.nih.gov/help/#publication-date-dp)
descreve as duas tags e as diferenças entre datas editoriais e de entrada.

A CLI reconsulta lotes de até 50 PMIDs com `(ID[pmid] OR …) AND
2025/01/01:2026/08/31[dp]`. Exige resposta completa, IDs pertencentes ao lote,
tradução com a janela/tag explícita e ausência de warnings. Preserva query,
tradução, IDs, hashes de respostas, tentativas e instantes. `publication-evidence-v1`
registra todos os `PubDate`, `ArticleDate`, `PubMedPubDate`, `DateCompleted` e
`DateRevised`, com caminho XML, atributos e partes literais. EDAT/Entrez, revisão,
coleta e processamento nunca substituem publicação. O índice remoto é mutável;
replay usa recibos preservados, não promete que uma reconsulta futura seja idêntica.

O resultado distingue CONSISTENT_IN_WINDOW, CONSISTENT_OUT_OF_WINDOW,
QUERY_PDAT_VS_LOCAL_DATE_CONFLICT, AMBIGUOUS_PUBLICATION_DATE,
MISSING_PUBLICATION_DATE e UNSUPPORTED_DATE_FORMAT. Conflito não apaga evidência:
o pertencimento confirmado à janela dp governa o estudo, e a data editorial
incompatível continua registrada. Ausência/falha de verificação não significa
resultado negativo. Para ECDC, `article:published_time` com dia no offset original
é confrontado com RSS `pubDate`; `og:updated_time` é preservado separadamente.

### Explicação quantitativa dos 138 casos S16

Todos os **250 registros S16** foram reauditados. Dos 240 PubMed, 103 passavam no
filtro local S16, 134 eram excluídos por intervalo e três por formato não suportado.
A reconsulta confirmou os **240 na janela dp**, com 137 conflitos entre o gate antigo
e a semântica decidida. São 137 correções de elegibilidade temporal, **zero datas
originais corrigidas** e zero PMIDs com pertencimento dp pendente ou fora da janela.

Os 138 `PUBLICATION_OUT_OF_SCOPE` S16 se decompõem exatamente em:

- **128 PubMed**: data editorial inteiramente fora; todos têm `ArticleDate` dentro
  da janela. A distinção entre publicação eletrônica e data da edição explica o conflito.
- **6 PubMed**: data local somente `2026`, intervalo anual que ultrapassava agosto.
  Um também tem ArticleDate dentro; cinco não têm ArticleDate dentro. Não se inventa
  dia/mês: a precisão anual permanece e a inclusão é sustentada pelo recibo dp.
- **4 ECDC**: publicação em setembro de 2026 confirmada na página oficial; continuam fora.

Os **três formatos não suportados**, fora desse total de 138, eram `2026 Sep-Oct`,
`2026 Nov-Dec` e `2026 Jul-Aug 01`; todos têm ArticleDate dentro e confirmação dp.
Persistem seis datas editoriais anuais e três formatos locais não interpretados;
não se deve confundir essa precisão local com falta de verificação do índice.

## Direitos por item e artefato

[Implementação](../src/aries/reaudit/rights.py) preserva PMID/PMCID, identificadores,
rights_source, URI de licença, texto de licença disponível, locator, hash da
resposta, checked_at e decisão derivada vinculada ao `observed_sha256` e ao snapshot
preparado. **Estar no PMC não significa pertencer ao Open Access Subset nem ter
permissão de reutilização.** A filiação ao subset não é afirmada por esta auditoria;
a licença JATS do artigo e seu alcance textual são verificados independentemente.

O [antigo OA Web Service](https://pmc.ncbi.nlm.nih.gov/tools/oa-service/) foi desativado
em agosto de 2026. A primeira tentativa OAI-PMH encontrou incompatibilidade de
schema no parser; nenhuma permissão foi concedida a partir da falha. A execução
final usa **EFetch `db=pmc` em lotes**, interface admitida pelo
[PMC para recuperação automatizada](https://pmc.ncbi.nlm.nih.gov/tools/developers/).
Full text recebido transitoriamente é descartado; só título/abstract PubMed
com autorização demonstrada são persistidos. Nenhum HTML PMC é raspado.

Allowlist explícita de URIs estruturadas em `permissions/license`: CC BY e CC BY-NC,
versões 3.0/4.0. Não classifica licença pela presença de palavras como “open”.
Outras licenças, links ausentes ou ambíguos permanecem desconhecidos/não suportados.
Confronta identidade PMID e texto PubMed/JATS: NFC/whitespace, ponto terminal do
título e, para abstracts estruturados, conteúdo ordenado de seções/parágrafos.
Verifica que as seções reconstruam exatamente o texto PubMed antes da comparação.
Não remove negações, altera conteúdo ou aceita correspondência temática aproximada.
Divergência textual permanece ARTIFACT_MISMATCH, mesmo havendo licença conhecida.

CC BY-NC permite nesta política apenas armazenamento/exibição/anotação **acadêmicos
internos não comerciais**, com atribuição; `redistribution=null`. Não é proibição
universal da licença, mas ausência de autorização genérica de publicação pelo ARIES.
CC BY registra atribuição, link/origem e transformação NFC/whitespace; nenhum corpus
é publicado. As condições continuam aplicáveis ao uso, conforme
[CC BY](https://creativecommons.org/licenses/by/4.0/) e
[CC BY-NC](https://creativecommons.org/licenses/by-nc/4.0/).

ECDC: avalia por página canônica o tipo News, identidade editorial e referência ao
[aviso de propriedade intelectual](https://www.ecdc.europa.eu/en/ecdc-intellectual-property-notices).
A autorização se limita ao **título e abstract/description editorial do ECDC**,
sob a regra de titularidade padrão e CC BY 4.0 do aviso, revisada nesta sessão.
Preserva hash da página e dos termos. Não coleta corpo integral, citações do corpo,
fotos, figuras, logos, anexos ou material de terceiros sob essa autorização.
Páginas sem comprovação desse escopo permanecem reference_only. Resumo editorial
não é prometido como artigo completo; suficiência científica será julgada na futura
anotação, sem usar relevância para admitir/excluir documentos agora.

Resultado final: 103/240 PubMed têm PMCID. Licença reconhecida em 64 (43 CC BY 4.0,
21 CC BY-NC 4.0); 42 falham no confronto de artefato, **22** têm texto autorizado
(13 BY, nove BY-NC). Outros 39 vinculados ao PMC: 36 sem URI suportada e três
BY-NC-ND não implementados; 137 sem PMCID. ECDC: oito resumos autorizados entre 11
páginas; três sem titularidade editorial confirmada. **30** permissões internas
confirmadas; **221 reference_only**. Direito de redistribuição pública não é gate
de elegibilidade para anotação interna.

## ECDC histórico: mecanismo e limite observado

Search oficial foi investigado primeiro, seguido do Newsroom e seu link “See all
updates”. Inspecionados formulário, categoria News 1307, sort/date, itens por página,
facetas e paginação. Robots e termos foram consultados antes da execução. O caminho
oficial `/en/search` foi permitido pelas regras observadas; não se usou caminho
alternativo para contornar restrições. O adapter usa apenas URLs oficiais, GET,
User-Agent ARIES, timeout 20 s, até duas tentativas transitórias, uma requisição/s,
até oito páginas/célula e 100 tentativas por execução. HTTP 401/403/429/TLS encerra
host; não segue redirects nem contorna autenticação/CAPTCHA.

Queries de aquisição prospectivas: antimicrobial resistance / infection / vazio /
One Health, para amr_enriched / hard_negative / random_source / boundary. Não são
labels. Quotas permanecem byte a byte. Cursores só são seguidos quando retornados
pela página oficial e mantendo filtros; conteúdo do item é revalidado pela página
canônica. Datas continuam recortadas localmente; nenhum parâmetro de data/API foi
inventado para completar a cobertura.

**Resultado:** o Search devolveu HTTP 200, mas `s` vazio e paginação sem os filtros
enviados. SEARCH_FILTER_NOT_APPLIED interrompeu esse percurso antes de aceitar
resultados. Newsroom retornou seis ocorrências de links, cinco identidades; quatro
já estavam em S16, uma nova notícia de **2026-10-01**, fora da janela. Seu link de
arquivo aponta ao mesmo Search; não há arquivo histórico independente confirmado.
Os 10 itens antigos e esse novo foram materializados/reauditados. Seis ECDC estão
temporalmente dentro da janela; cinco têm direitos suficientes. **Cobertura histórica
2025–agosto/2026 continua PARTIAL**, não houve novos documentos históricos elegíveis.
RSS permanece atual/incremental. Nenhuma quota foi relaxada ou estrato fabricado.

## Quatro populações e elegibilidade

| Population | Total | PubMed | ECDC |
|---|---:|---:|---:|
| Discovered occurrences, S16 + Newsroom S17 | 8016 | 8000 | 16 |
| Discovered unique identities | 7269 | 7258 | 11 |
| Materialized current documents | 251 | 240 | 11 |
| Eligible pool | 27 | 22 | 5 |
| Calibration sample | 0 | 0 | 0 |

As 8010 ocorrências S16 eram **7268 identidades únicas**, não 8010 documentos.
Contagens de resultados remotos de queries sobrepostas não são somadas como universo
único. Reconsulta dos mesmos IDs para auditoria não é nova descoberta amostral.
Materialized inclui referência sem texto e item fora da janela. Eligible exige
fonte, idioma, temporalidade, identidade, lineage, preparação íntegra e permissões
internas; não usa label, baseline, score, interesse ou futuro resultado científico.

251 snapshots verificados; 251 componentes conhecidos, zero duplicatas extras por
identidade/ID externo/corpo exato/grupo conhecido. Componentes transitivos incluem
inelegíveis e grupos do pool anterior. Reference-only não permite afirmar ausência
de duplicação textual ou semântica desconhecida. O relatório conserva dimensões por
fonte, estrato, idioma, situação temporal, direitos, integridade e razões de exclusão.

**224 documentos únicos excluídos; 452 ocorrências de razões sobrepostas:** 221
storage não confirmado + 221 annotation display não confirmado + cinco fora da
janela + cinco idioma fora do recorte (quatro fre, um por). Não somar razões como
número de documentos. São 30 itens com direitos, dos quais três ECDC fora da janela.

| Célula | Elegíveis | Quota futura | Déficit |
|---|---:|---:|---:|
| PubMed / amr_enriched | 6 | 13 | 7 |
| PubMed / hard_negative | 4 | 11 | 7 |
| PubMed / random_source | 10 | 9 | 0 |
| PubMed / boundary | 2 | 3 | 1 |
| ECDC / amr_enriched | 0 | 8 | 8 |
| ECDC / hard_negative | 0 | 7 | 7 |
| ECDC / random_source | 5 | 6 | 1 |
| ECDC / boundary | 0 | 3 | 3 |

Faltam **34 posições nas células**, embora a diferença agregada 60−27 seja 33,
porque existe um PubMed random_source excedente. Ready to Select N=60 = **NO**.
Mesmo com ≥60, déficits/grupos cruzando células impediriam anunciar prontidão.
S17 apenas diagnostica capacidade; não ordena/escolhe os 60 nem chama export_package.

## Contratos, replay e limites de integração

[reaudit/](../src/aries/reaudit/__init__.py) separa temporal, direitos, transporte,
adapters, persistência de artefatos e relatório. Runtime sem dependências novas.
`eligibility-audit-item-v1` referencia raw/prepared exatos, permissão, origens,
resultado temporal, evidência de direitos e hash integral. `reaudit-index-v1` conserva
pool S16, software, instantes, recibos e seus hashes. ExecutionRecord registra a
fase; limitação de cobertura é falha parcial explícita, não ausência de eventos.
`eligibility-funnel-v1` valida snapshots/permissões/recibos e reproduz contagens offline.
Hashes detectam alterações, não autenticam declarações ou garantem precisão jurídica.

Raw e Prepared S16 são preservados; novo conteúdo autorizado recebe versão imutável
no adapter SQLite existente. Sem migração ARIE/1 ou ARIP/1. Artefatos reais ficam em
`data/` ignorado, diretórios 0700 e JSON 0600; logs só contadores/códigos. A primeira
execução OAI e as tentativas intermediárias são preservadas localmente como tentativas
superadas; somente os artefatos finais indicados em [development.md](development.md#reauditoria-de-elegibilidade--s17)
fundamentam o relatório atual.

Sampler S15/v1.1, quotas, baseline e evaluator v2 permanecem inalterados. O pool v1
histórico continua reproduzindo a regra S16: **não usar `historical select` sobre
S16 para selecionar o pool S17**. Uma tarefa futura de seleção deverá consumir a
vista validada S17 e incorporar sua evidência temporal ao contrato de entrada do
sampler, preservando ordenação/grupos/quotas. Nesta sessão não existe manifesto de
60, pacote A/B, gold, anotação, agreement, split, métrica científica ou modelo novo.

## Continuação S18

Este documento conserva o método/resultados S17. [S18](governed-expansion-v1.md)
versiona direitos por fonte + override, expande os frames e integra a vista auditada
ao sampler sem migrar os artefatos anteriores. O comando histórico de relatório
continua reproduzindo S17; `aries.expansion report` emite funil v2 e diagnóstico.
A seleção real permanece fora do escopo e depende de novo checkpoint humano.
