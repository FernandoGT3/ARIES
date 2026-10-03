# S19 — Capacidade histórica ECDC News/Press

Continua [S18](governed-expansion-v1.md), no alcance P4-01B / FR-002,
NFR-002/004/005/007 e RR-007 (AO-03/AO-05). Método prospectivo
[ADR-027](15-decisions.md#adr-027--capacidade-histórica-ecdc-e-exaustão-controlada).
Os resultados da execução são registrados separadamente em
[development.md](development.md#capacidade-histórica-ecdc--s19).

## Universo, interfaces e limites

News/Press ECDC, inglês, publicação 2025-01-01–2026-08-31 inclusive, sem geografia.
Não inclui relatórios, datasets, PDFs ou outras instituições. RSS continua incremental.
Search, Newsroom, AMR, One Health, sitemap HTML e diretório RSS oficiais foram
investigados. O sitemap foi descoberto em link público; nenhuma rota XML presumida.
Newsroom aponta à busca pública. Páginas temáticas são apoio à descoberta da
interface, não mecanismos alternativos para mudar os estratos.

O Search observado aplica categoria 1307, mas seus resultados incluem eventos e páginas de outros tipos (landing/standard).
O frame registra todos os artigos listados e filtra localmente **ct-news**. Categoria
1307 sozinha não comprova News/Press. `ecdc-listing-v2` aceita os tipos públicos
observados na listagem ampla e não materializa tipos diferentes de ct-news.
Isso é um **filtro operacional herdado de S17**, não equivalência comprovada com toda
a categoria editorial News/Press. A presença de landing/standard/outros tipos nas
listagens aceitas gera SOURCE_SCOPE_UNVERIFIED e impede declarar insuficiência;
um tipo desconhecido também impede exaustão. Eventos têm marcador próprio, mas
não foi inventada uma taxonomia editorial para classificar os demais tipos. A primeira tentativa v1 permanece replayável
com sua interpretação conservadora de categoria, sem alterar recibos antigos. Materialização reconfirma `ct-news full`,
`og:type=News` e identidade canônica. O resumo editorial permanece o artefato S17;
corpo completo, imagens, anexos e conteúdo de terceiros não são incorporados.

## Método de enumeração pré-especificado

[Configuração](../config/ecdc-capacity-v1.json): até 300 tentativas HTTP compartilhadas
entre preflight, paginação e itens; até 30 páginas por query; pelo menos 2 s entre
requisições, serial, timeout 20 s. Mesmo transporte/identificação ARIES S17. No máximo
duas tentativas para erros transitórios; backoff/Retry-After limitado a 60 s.
401/403/429/TLS interrompe o host sem nova tentativa, troca de identidade ou bypass.
O teto aceito por OfficialClient passa a 300; default S17=100 e chamadas anteriores
permanecem iguais. Limites locais operacionais, não limites declarados pela fonte.

1. Consultar robots e termos; preservar recibos e regras. Termos devem manter links
   CC BY 4.0 esperados; isso não elimina a verificação de exceções por artefato.
2. Percorrer as quatro queries S17 literalmente: antimicrobial resistance, infection,
   vazio e One Health. Nenhuma adaptação semântica ou classificador. Espaços usam `%20`, como nos cursores oficiais, em lugar de `+`;
   o valor decodificado da query não muda. Usar formulário e parâmetros públicos já observados: s, categoria, 25 itens e date_DESC.
3. Validar eco dos controles, categoria, quantidade, página ativa e próximo cursor.
   Seguir somente Next efetivamente recebido, com mesmos filtros e página +1.
   Parâmetros ignorados geram FILTER_NOT_APPLIED; ordem incorreta, repetição, página
   não comprovada e orçamento esgotado ficam como limitações, nunca exaustão.
4. Extrair somente URL, tipo e data da listagem. Preservar instantes, hashes,
   parâmetros, primeira/última identidade, período, contagem e ligação ao recibo HTTP.
   Não guardar HTML/texto editorial das listagens. Canonicalizar somente resolução de
   link relativo e remoção de fragmento; rejeitar query em identidade e host/caminho
   fora da fonte. A página individual deve confirmar o URL canônico exato.
5. Término válido por query: última página oficial com paginação validada; ou página
   cujas notícias têm todas as datas conhecidas anteriores a 2025, sob date_DESC
   comprovado e ordem decrescente observada dentro/entre páginas. O segundo caso é
   exaustão do recorte histórico sob a ordenação da interface, não de todo o site.
   Datas desconhecidas e notícias conhecidas no recorte ausentes do frame geral
   impedem declarar exaustão suficiente. Não se para ao encontrar 19 ou fechar quotas.
6. Deduplicar URLs antes de materializar. Datas desconhecidas exigem inspeção; datas
   claramente fora do intervalo permanecem referências de descoberta, não candidatos.
   Publicação individual usa article:published_time S17, nunca updated/coleta/cache.
7. Materializar novos URLs candidatos em ordem lexical determinística, somente após
   concluir/interromper a descoberta; direitos artifact-rights-v2 antecedem qualquer
   persistência textual. Unknown/aviso específico continua reference_only. A API
   `acquire(..., overrides=(ContentPermission(...),))` aceita overrides completos
   somente para source/external ID/hash observado exatos; hashes de outros artefatos
   não se aplicam. Nenhum override real foi criado nesta sessão. Reutilizar
   snapshots já auditados, sem refazer seus downloads nem reescrever sua evidência.

A fonte e o índice são mutáveis: ordenação observada não prova estabilidade global
ou que o Search indexe cada conteúdo editorial existente. A conclusão refere-se ao
frame oficial verificável sob o método, não a uma revisão sistemática universal.

## Estratos, sobreposição e entrada auditada

Origens de aquisição são unidas por identidade e a precedência **existente** S15 é
amr_enriched → hard_negative → random_source → boundary. A enumeração geral pode
absorver todos os matches de boundary; isso é efeito do desenho/precedência, não
prova de inexistência de conteúdo One Health. Não excluir matches de random_source
nem priorizar boundary silenciosamente. Eventual revisão depende de checkpoint humano.

Novos itens reutilizam eligibility-audit-item-v2 e reaudit-index-v1. O adapter S19
primeiro revalida a vista S18 completa e os novos itens, depois aplica um overlay
aditivo de origens aos candidatos em memória. Raw, Prepared, permissões, datas,
recibos, grupos, versões e índices históricos não são alterados. O hash do frame
integra source_artifacts da nova vista. Esse overlay não é migração do sampler.
Não usar diretamente expansion report como vista S19: ele não aplica o overlay.

O diagnóstico chama AuditedSamplerInput.diagnose, com os mesmos gates, seed, ranking,
ordem greedy, quotas e componentes transitivos S18. Não chama select/export e não
emite os IDs finais N=60. `selected_count=0`, `Calibration Sample=NOT_CREATED`.

## Contratos e vereditos

- official-listing-receipt-v1: metadados estruturados sem título/corpo, controles e
  cursor; vinculado ao hash/instante/URL do recibo HTTP. Unknown fields são rejeitados.
- ecdc-historical-frame-v1: configuração, baseline, software, políticas de acesso,
  índices das listagens, términos e falhas; hash integral. Replay recompõe origens,
  duplicatas e exaustão, sem refazer HTTP. Hashes detectam alterações, não autenticam
  declarações; sem HTML integral o replay valida projeções, não reexecuta o parser real.
- ecdc-capacity-report-v1: contagens de descoberta, candidatos, pendências,
  materializados, permissões internas, elegíveis e capacidade por célula. Capacidade
  do sampler é limitada pela quota; não equivale ao total elegível.

**SUFFICIENT** exige todas as células ECDC atendidas pela vista auditada. Pode ser
prova de limite inferior sem exaustão. READY exige também todas as células PubMed;
seleção continua dependente de novo checkpoint humano.

**INSUFFICIENT / SOURCE_CAPACITY_INSUFFICIENT** exige todas as quatro enumerações
suficientemente exaustivas, candidatos materializados ou já auditados, gates aplicados,
sem falhas/pendências temporais, lacunas conhecidas ou ambiguidade do escopo editorial,
e déficit persistente. Refere-se
à capacidade elegível sob os direitos e desenho vigentes; não redefine S15.

**UNRESOLVED** aplica-se quando nenhuma prova acima é possível; bloqueio de acesso
força esse estado. Falta observada não é inexistência. Nenhum resultado implica
anotação, agreement, avaliação científica, congelamento do guia ou início de P5.

## Limite das alternativas oficiais já observadas

A inspeção offline dos metadados preservados encontrou: sitemap HTML, 197 URLs únicas
no conjunto de links, apenas um link sob news-events e nenhum Next; Newsroom, cinco
links de notícia e link de arquivo para o próprio Search; AMR, nenhum link de notícia
nesse conjunto; One Health, quatro links e nenhum Next. O diretório RSS anuncia o
feed News/Press, sem cursor histórico comprovado. Contagens são da projeção dos links,
não prova de ausência de mecanismos em todo o site ou conteúdo renderizado via JS.
Nenhuma dessas observações sustenta enumeração histórica independente/exaustiva.
Não inferir sitemap XML, API ou outras rotas não descobertas; não repetir rede apenas
para transformar uma limitação em certeza negativa. As páginas iniciais de investigação
não integram automaticamente o frame de aquisição validado nem suas contagens.

## Continuidade prospectiva S20

[ADR-028 / desenho marginal](calibration-design-v2.md) responde à viabilidade da
calibração sobre o pool já elegível. Não muda este método, os três vereditos ou a
conclusão factual S19 ECDC_CAPACITY_UNRESOLVED. As quotas e o diagnóstico acima
continuam reproduzíveis como histórico S15–S19; células deixam de ser hard constraints
somente na calibração futura v2, por decisão humana explícita.
