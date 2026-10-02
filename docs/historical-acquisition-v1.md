# Aquisição histórica — v1 (S16)

Estratégia **historical-acquisition-v1**, destinada à obtenção de candidatos para o
estudo S15, antes de qualquer label. Fonte canônica de queries e parâmetros:
[config/historical-acquisition-v1.json](../config/historical-acquisition-v1.json).
Consulta de aquisição não é gold nem estratégia de revisão sistemática validada.
Não usa baseline, score, predição ou avaliação científica para recuperar/selecionar.

## Auditoria de consultas antes da execução

| Local / mecanismo | Categoria | Uso e limite |
|---|---|---|
| docs/development.md, ingest pubmed --query | development/smoke query: antimicrobial resistance[Title/Abstract] | Demonstração técnica, sem janela/negativos; não promovida a consulta científica |
| tests/test_pubmed.py e testes HTTP | synthetic-query e valores de teste | ENGINEERING ONLY; não executados como estratégia do estudo |
| PubMedCollector / CLI ingest | Consulta explícita do chamador; sem default | Biblioteca técnica; nenhuma estratégia científica embutida |
| RSSCollector / ECDC News feed | Feed oficial sem query temática | Universo finito de itens retornados; não há filtro AMR nem histórico presumido |
| config/historical-acquisition-v1.json | acquisition queries / scientific-study acquisition v1 | Queries do estudo versionadas prospectivamente em S16; execução limitada e auditável |
| Português/SciELO/OPAS/ANVISA ou modelos/alertas | future query | Nenhuma consulta implementada/executada nesta fase |

## Recorte e desenho de recuperação

Publicação 2025-01-01 a 2026-08-31 inclusive, English. **Sem filtro geográfico**:
ECDC é estrato institucional, não limite geográfico do fenômeno. Clarificação do
recorte S15, sem mudar taxonomia/label guide. Preservar datas literais/parciais;
DP do PubMed é apenas filtro de recuperação, pois pode combinar publicação impressa
e eletrônica. Elegibilidade compara depois a data canônica preservada pelo parser;
não troca publicação por collected_at.

PubMed é particionado em 20 meses e quatro mecanismos de aquisição. A query exata
é `(expressão temática) AND english[Language] AND início:fim[Date - Publication]`;
random_source omite expressão temática. Sem filtro de geografia, humanos/animais,
tipo editorial, texto livre ou disponibilidade de abstract.

- amr_enriched combina MeSH e títulos/abstracts: resistência, fenótipo, genes/
  mecanismos e stewardship; não exige a expressão literal AMR. Cobre eixos S15 sem
  pretender exaustividade lexical nem ontologia nova.
- hard_negative recupera infecção, zoonose, outbreak, One Health, vacinação,
  antibióticos e microbiologia; **não usa NOT AMR** nem atribui irrelevância.
- random_source não usa tema, dentro do recorte de idioma/data.
- boundary recupera One Health, esgoto, resistoma, uso e genes; nunca atribui incerteza
  científica ao item só pela query.

Para cada célula, captura uma vez os primeiros 100 IDs ordenados por pub_date e
registra total, tradução, warnings, IDs e hash da resposta. Escolhe até 3 IDs por
SHA-256 de seed/estrato/mês/PMID. A amostra é desse **frame limitado**, não aleatória
de todo o PubMed; a limitação pode favorecer datas recentes de cada mês. Não chamar
cobertura completa ou representativa. Mesmos artefatos permitem replay; a base remota
muda, portanto repetir a query no futuro pode retornar outro frame.

Sobreposição preserva todas as origens; prioridade fixa dos estratos S15 atribui
uma célula por identidade, sem quota de label. IDs selecionados são buscados em
lotes de 50 com EFetch; limite previsto 240 registros antes de deduplicação. Sem
paginação por queries refeitas sobre índice mutável. Batching tem offset/IDs e
fingerprints registrados. Até 90 tentativas HTTP PubMed, incluindo retries, preserva
limite operacional da sessão; orçamento esgotado é execução parcial, não zero eventos.

## ECDC: universo e limite histórico

Somente feed oficial News/Press confirmado no [diretório](https://www.ecdc.europa.eu/en/rss-feeds).
Sem query AMR, sem parâmetros de paginação inventados. Todos os itens disponíveis
até o limite entram no inventário; a origem de aquisição é random_source. Os outros
estratos ECDC exigem desenho de aquisição/curadoria documentado; não são fabricados
por classificador. A configuração S15 (36 PubMed/24 ECDC, 21/18/15/6 por estrato)
permanece intacta; ausência de células não autoriza relaxar quotas.

A documentação oficial consultada não demonstra arquivo/paginação RSS para toda
a janela. Consultar interfaces oficiais é auditoria, não autorização para substituir
RSS por resultados de busca web ou scraping de HTML. Cobertura real será descrita
por datas/contagens observadas, com lacuna histórica explícita.

## Governança e artefatos

Direitos por item/snapshot, separados de mecanismo de recuperação. Sem autorização
individual de armazenamento, somente referências/metadata mínima, com título/corpo
omitidos também da metadata. Nenhum payload XML real é escrito por padrão. Hash da
resposta e do conteúdo observado preservam auditoria sem copiar texto protegido.
Esse snapshot RawDocument de referência é explicitamente uma projeção governada,
não abstract integral; sua preparação conserva ausência de texto, sem conteúdo inventado.
Direitos de armazenamento interno não autorizam automaticamente display de anotação,
redistribuição, publicação ou envio de pacote textual.

Queries/metadata de aquisição são privadas do coordenador. Texto de anotação somente
com direitos registrados para o item e artefato exato; export ainda exige redistribuição
S15. Não salvar corpus/abstracts no Git. Direitos desconhecidos ficam desconhecidos,
sem concluir que toda a fonte permite/proíbe uso. Condições gerais:
[NCBI](https://www.ncbi.nlm.nih.gov/home/about/policies/) e
[ECDC](https://www.ecdc.europa.eu/en/ecdc-intellectual-property-notices).

## Evidência e limitações da primeira execução S16

Plano fixado antes da aquisição, sem labels humanos. Executado em 2026-10-01
00:33:15–00:34:32 UTC (30/09/2026 local). 80 ESearch + 5 EFetch + 1 RSS, zero
retries/erros; 250 referências persistidas, 0 elegíveis. **Historical Pool = PARTIAL;
Calibration Candidate Set = NOT CREATED.** [Recibo/hashes/contagens/comandos](development.md#aquisição-histórica--s16).

Todos os 80 frames atingiram 100 IDs; totais remotos variaram de 1.714 a 381.844
por consulta, com sobreposição possível (não somar como documentos únicos). Não
foi percorrido todo resultado. O sort favorece a ordenação do índice, que pode
combinar data eletrônica/impressa; não garante data canônica no mês consultado.
Apesar de traduções de query sem warnings, 134 PubMed tinham publicação canônica
fora da janela, 3 sem data interpretável e 5 idioma declarado fora do recorte.
Isso registra uma discrepância entre recuperação e metadata, sem corrigir datas,
atestar causa de cada caso ou promover matches a elegibilidade. A origem mantém
query/partição, enquanto período descritivo usa a data do próprio registro.

ECDC retornou 10 itens de julho–setembro/2026; 6 temporalmente no recorte, mas todos
sem direitos registrados. Diretório RSS, Newsroom e catálogo de data products foram
investigados; nenhum histórico News RSS/API completo foi confirmado. Nenhum scraping
substituto, paginação inventada ou reclassificação artificial de estratos foi feito.
Todos os 10 são random_source; mesmo com direitos, faltariam as outras células e
quantidade ECDC. [Auditoria oficial](04-data-sources.md#auditoria-histórica-de-aquisição--s16).

O orçamento/frames são estratégia operacional limitada desta versão, não garantia
de obter 60. Ampliação requer nova versão de plano/execução e preservação de recibos,
sem consultar labels/modelo. Direitos por item e acesso histórico oficial ECDC são
bloqueios reais. Corpus principal, splits, anotação, agreement, avaliação e P5 não
foram executados. Quotas S15 permanecem byte a byte; sampler v1.1 apenas acrescenta
parsing de meses numéricos emitidos pelo parser PubMed, com a mesma política de
intervalos inclusivos/conservadores e grouping/ordenação do sampler S15.

## Continuidade S17 — sem reescrever a execução S16

O [método S17](eligibility-reaudit-v1.md) substitui o gate temporal local por
evidência dp/pdat para este estudo e acrescenta direitos por artefato/reauditoria.
A tarefa autoriza investigação e adapter HTML ECDC limitado às interfaces oficiais;
não estende RSS a arquivo histórico. Recibos e snapshots S16 acima permanecem
inalterados, inclusive sua interpretação da época. Estado corrente: 251
materializados/27 elegíveis, calibração NOT CREATED. Não usar o comando select
histórico v1 sobre a vista S17; integração futura deve conservar algoritmo/quotas.

## Ampliação S18 dos frames existentes

[historical-expansion-v1.json](../config/historical-expansion-v1.json) amplia de 3
para 10 o prefixo dos frames deficitários PubMed, preservando seed, queries e universo
S16. Não altera esta configuração histórica nem reexecuta descoberta. Integração
com direitos e sampler no [método S18](governed-expansion-v1.md); aquisição real e
replay em [development.md](development.md#expansão-governada--s18).
