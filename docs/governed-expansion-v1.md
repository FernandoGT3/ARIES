# S18 — Expansão governada e entrada auditada do sampler

Continuação de [S17](eligibility-reaudit-v1.md), no alcance P4-01B. S17 permanece
história verificável em `5a3d00a` (implementação) e `7b08fbb` (registro final).
[ADR-026](15-decisions.md#adr-026--política-por-fonte-e-entrada-auditada-do-sampler)
formaliza os novos contratos. As quotas, seed, fontes, inglês, janela inclusiva
2025-01-01–2026-08-31 e ausência de filtro geográfico de S15 permanecem iguais.

## Direitos por fonte e por artefato

`artifact-rights-v2` em [policy.py](../src/aries/reaudit/policy.py) resolve uma política
versionada por fonte e, quando fornecido, um override completo por item. Não é
parecer jurídico nem licença universal para uso acadêmico. O override liga
source/external ID/hash do artefato observado, evidência e instante; false e unknown
não são preenchidos novamente pela política. O consumidor Python pode fornecer
`ContentPermission` a `resolve_rights(..., override=...)` por um resolver de AuditStore.
A CLI S18 usa somente a evidência oficial automática; não cria overrides reais.

Quatro dimensões continuam independentes: `internal_storage`, `internal_display`,
`annotation_display` (anotação interna) e `redistribution`. As três primeiras devem
ser true para elegibilidade; a última pode permanecer false/unknown. Sem autorização
de armazenamento, `govern` persiste somente a projeção `reference_only`, antes de
qualquer gravação textual. A decisão registra versão/hash da política, evidência do
item, override, licença, escopo, condições, locator, instante e hash observado.

- PubMed: metadados/citação não licenciam título/abstract. PMCID sozinho não concede
  direito. JATS oficial PMC deve identificar o PMID exato, fornecer licença estruturada
  CC-BY ou CC-BY-NC 3.0/4.0 e corresponder ao título/abstract PubMed segundo a comparação
  NFC/whitespace S17. CC-BY-NC permite as três dimensões internas do estudo não comercial;
  redistribuição permanece desconhecida. Licença desconhecida/incompatibilidade textual
  mantém referência. Full text consultado transitoriamente nunca integra o corpus nem
  é salvo. [Interface e condições PMC](https://pmc.ncbi.nlm.nih.gov/tools/developers/).
- ECDC: a regra cobre somente título e description/abstract editorial cuja titularidade
  ECDC e ligação aos [termos oficiais](https://www.ecdc.europa.eu/en/ecdc-intellectual-property-notices)
  foram verificadas no item. Canonical/og:url, tipo News, site editorial, classe do
  artigo e hash da página/termos precisam acompanhar a evidência. Avisos específicos
  em metadados copyright/rights/license suspendem a concessão automática e requerem
  revisão; um override pode restringir o item mesmo diante da regra da fonte. Não
  autoriza corpo completo, imagens, logos, anexos, citações ou material de terceiros.
  Os metadados são evidência técnica limitada, não prova universal de titularidade.

Itens novos usam `eligibility-audit-item-v2`. Itens v1 S17 são relidos sem reescrita;
suas concessões individuais não são estendidas a outros documentos.

## Expansão prospectiva

[historical-expansion-v1.json](../config/historical-expansion-v1.json) amplia o prefixo
por frame de 3 para 10, somente nos estratos PubMed com déficit recomputado pelo
sampler. O frame é a lista já recebida por ESearch S16, até 100 IDs por estrato/mês;
não é uma alegação de cobertura de todo PubMed. Nenhuma nova query de descoberta.
A ordem continua `(sha256([seed, stratum, month_start, PMID]), PMID)`. Mantêm-se
queries, particionamento mensal e ordenação da fonte. IDs já materializados são
excluídos; sobreposições mantêm todas as origens selecionadas, com precedência fixa
dos estratos S15. Não há classifier, score, LLM, interesse textual ou label na escolha.

`materialization-expansion-plan-v1` registra baseline da vista/índices, diagnóstico,
IDs já materializados, hashes do pool e recibo de aquisição, configuração, origens e
hash do próprio plano. Antes da rede, a CLI recompõe o plano e exige igualdade.
Lotes de até 50 recebem confirmação dp, EFetch PubMed e, quando aplicável, EFetch PMC.
Orçamento compartilhado de 60 requests, uma por segundo, timeout 20 s, uma tentativa
por chamada nesta execução; erros/bloqueios ficam explícitos e não autorizam bypass.
Novo diretório privado, criação exclusiva, recibos e software snapshot conservam
linhagem. Reconsulta não é nova descoberta. Falhas não viram ausência de documentos.

## Vista auditada e diagnóstico

[annotation/audited.py](../src/aries/annotation/audited.py) recompõe a entrada a partir
dos snapshots locais e recibos, verifica hash/identidade/lineage, PreparedDocument
exato, temporalidade auditada, fonte/idioma/estrato, quatro permissões, integridade e
relações conhecidas. A expansão também precisa reproduzir seu baseline e origens.
`PublicationGate` conserva publicação original e exige recibo dp PubMed, ou evidência
editorial ECDC/fallback RSS explicitamente identificado. Não substitui datas por coleta.

`audited-sampler-input-v1` / `audited-eligibility-v1` contém hashes dos candidatos,
evidências e índices, não cópias de textos. Isso preserva o limite de leitura JSON de
1 MiB; os itens ficam nos arquivos individuais existentes. Validar a entrada exige
os artefatos referenciados. Hashes locais detectam alterações; não são assinaturas.

O diagnóstico usa o mesmo algoritmo greedy `calibration-sampler-v1.1`: ordem fixa
das células, seed/ranking e um candidato por componente transitivo, inclusive relações
através de inelegíveis. Não procura uma otimização alternativa para fechar quotas.
Calcula capacidade e déficits, mas não exporta IDs selecionados, manifesto ou pacotes;
`selected_count=0` e `Calibration Sample=NOT_CREATED`. Total >=60 não basta se uma
célula tiver déficit. A contagem elegível é anterior à aplicação das quotas/grupos.

A API futura `view.select(...)` produz `corpus-manifest-v3` com versão/hash da vista;
S18 só a exercita em fixtures sintéticas. Reposição prospectiva v3 exige a vista
compatível e registra os hashes anterior/novo em `calibration-replacement-v2`.
Leitura/serialização/hash de manifests v1/v2 e reposição v1 continuam compatíveis.
Não migrar arquivos históricos. A CLI `aries.expansion` deliberadamente oferece
apenas `plan`, `pubmed` e `report`; a seleção real depende de novo checkpoint humano.

## Limites científicos e operacionais

Quatro populações: discovered (occurrences e unique), materialized, eligible e
calibration. Estratos de aquisição não são labels. Guia `relevance-guide-v1` segue
READY FOR CALIBRATION / NOT FROZEN. Anotação e avaliação NOT PERFORMED, agreement
NOT CALCULATED, gold/split não criados, P4-01 PARTIALLY IMPLEMENTED, P5-01 NOT STARTED.
Wilson `relevance-ci-v1` é DECIDED / PRE-SPECIFIED por S17, sem aplicação real;
[política canônica](10-evaluation.md#política-de-ic95--decisão-s17). Evaluator v2 intacto.

Comandos, observação de bloqueio ECDC, resultados e hashes desta execução estão em
[development.md](development.md#expansão-governada--s18). Dados reais permanecem
privados/ignorados pelo Git; testes usam somente exemplos SYNTHETIC / ENGINEERING ONLY.
