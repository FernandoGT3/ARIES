# Pipeline de dados

## Caminho prospectivo S48

Admissão/grant S48 → snapshot S11 → chunks literais → embeddings MiniLM CPU →
FAISS semântico → mensagens S43 → mesmos nós LangGraph → validação → envelope
privado → consulta. [Contrato e limites](s48-semantic-rag-v1.md).
Direitos são revalidados antes de indexação, consulta, consumo e exibição;
expiração/revogação permite somente auditoria sanitizada. Queries preservam o
snapshot integral. Reabertura usa vetores persistidos para conferir ranking e
contratos, sem preparação, embeddings, FAISS ou agentes. Sem coleta nova ou
indexação automática de corpus histórico.

## Ramo prospectivo S47 offline

Admissão explícita RawDocument/RightsRecord → preparação S11 → grafo S42/S44 →
recuperação lexical não consumida → baseline → extração → A07 opcional → resumo →
S34 → envelope privado exclusivo → CLI read-only. [Contrato](s47-offline-integration-v1.md).
A07 não altera PreparedDocument nem extração; falhas/ausências são preservadas.
Não há aquisição de rede ou reprocessamento na consulta; S35/S37 históricos intactos.

## Ramo funcional S42-M

Admissão autoral S37 revalidada → grafo com preparação S11 → recuperação FAISS →
baseline S12 → extração S32 → resumo S33 → prioridade S34 → validação técnica →
envelope privado → consulta sem análise. [Políticas e contratos](functional-multiagent-graph-v1.md).
Contexto recuperado não altera PreparedDocument nem resultados da baseline.
Falhas de domínio interrompem dependentes; RAG falho fica explícito e independente.
Nenhuma modificação da sequência ou dos bundles históricos.

## Ramo experimental S39-P

Admissão de fixtures autorais com RawDocument + RightsRecord → preparação S11
persistida uma vez → plano verificável → métodos separados → attempts/recibo
privados → consulta sem preparar/classificar. Consulta revalida direitos e
snapshots; alteração de entrada ou falha inesperada invalida o lote. Falha esperada
de um método não apaga resultado do outro. Reabertura GCP preserva resultado e
timestamp anteriores, sem inferência. Não fabrica items S31 nem converte bundles.
[Fluxo e limitações](experimental-classifier-comparison-v1.md).

S37-P acrescenta o ramo funcional: admissão persistida (raw + items, sem exigir
classificação) → plano prospectivo determinístico → preparação S11 → baseline S12
→ extração S32 → resumo S33 → triagem S34 → bundle privado. Direitos, integridade
e exclusões são revalidados antes/depois da execução e nas consultas. Falha esperada
interrompe o documento; corrupção/erro inesperado invalida o lote. Sem coleta nova
ou nova análise em consulta. [Contrato](functional-prospective-selection-v1.md);
S35/S36 preservados.

Continuidade histórica S22: seleção S21 existente → reabertura histórica/vista auditada
→ [pacotes internos A/B e mapping privado](annotation-packages-v1.md) → verificação
e readiness → checkpoint humano futuro. Não chama aquisição, seletor ou classifier;
não gera respostas, agreement, freeze ou avaliação. As seções S15–S21 abaixo
preservam os estados históricos das respectivas execuções.

Base: S1, pp.7–11. Responsabilidades e fluxo geral são conceituais; os contratos, estados e regras operacionais abaixo são **Proposed**. S9 implementa PubMed e S10 valida RSS 2.0 no mesmo fluxo: coleta/parsing → RawDocument → validação → repository/SQLite. A CLI local de S8 permanece disponível; S11 implementa a preparação determinística descrita na seção final. Etapas analíticas abaixo continuam propostas. Ver [contratos v1](09-data-model.md#contratos-v1-da-fundação-local).

## Etapas e artefatos

| Etapa | Responsável | Entrada → saída | Condição/decisão |
|---|---|---|---|
| Catálogo/descoberta de fontes | Configuração + responsável pelo piloto | Candidato → ficha de fonte habilitada | Proposta operacional; termos, recorte e acesso conferidos. |
| Ingestion | A01–A03 | Consulta/configuração → documento e ocorrência de coleta | Identidade da fonte e resultado da tentativa preservados. |
| Raw storage | Persistência | Conteúdo permitido → referência imutável/versão | Retenção do conteúdo depende das condições de uso. |
| Deduplication | A04 + persistência | Identificadores/hash → vínculo repetição/versão | Duplicado não precisa perder a ocorrência de coleta. |
| Cleaning | A04 | Conteúdo bruto → texto limpo | Preservar números, negações, nomes e fonte. |
| Normalization textual | A04 | Texto → representação consistente | Diferente da normalização semântica de entidades. |
| Language detection / translation | A04 | Texto → idioma e versão traduzida se necessária | Original e transformação vinculados; tecnologias TBD. |
| Relevance classification | A05 | Texto preparado → pertinência/evidência | Rótulos finais TBD; erro não é negativo. |
| Entity extraction | A06 | Texto pertinente → menções/atributos | Trechos de suporte obrigatórios. |
| Event extraction | A06 | Afirmações → eventos candidatos | Não inferir confirmação nem agrupar por semelhança apenas. |
| Entity normalization / enrichment | A07 + recuperação opcional | Menções/contexto → conceitos/vínculos candidatos | Vocabulário e enriquecimentos devem indicar origem. |
| Summarization | A08 | Documento/análises → resumo | Citações, qualificadores e dados ausentes preservados. |
| Prioritization | A09 | Evidências/resumo → prioridade candidata | [S34-P](functional-prioritization-v1.md): triagem experimental 0/1/2 implementada; política/threshold operacional TBD. |
| Validation | A10 | Resultado/evidências → decisão/feedback | Segue prioridade candidata, como na Figura 1. |
| Persistence da decisão | Persistência | Decisão versionada → estado recuperável | Persistência também ocorre nas etapas anteriores. |
| Alerting / visualization | A11 | Resultado elegível → apresentação/registro de entrega | Canal e elegibilidade são decisões abertas. |

O exemplo de fluxo do pedido colocava validação antes de priorização. Aqui, a revisão final segue a Figura 1 de S1: **prioridade candidata → validação → notificação**. Checagens automáticas de formato/evidência continuam distribuídas pelas etapas. Essa diferença foi registrada na auditoria.

## Identidade, deduplicação e idempotência

**CONFIRMED e implementado no alcance local:** identidade interna document_id
independente da fonte; dupla externa (source_id, external_id) preferencial quando
conhecida; content_sha256 complementar e determinístico, nunca identidade primária.
Regras canônicas em [modelo de dados](09-data-model.md#persistência-local-da-foundation)
e ADR-016. Replay não duplica documento/snapshot, e nova coleta conserva seu instante.
Mudança de conteúdo/metadados exige novo token de versão; versões antigas permanecem.

Mesma fonte/ID externo resolve para identidade interna existente. Sem ID externo,
replay depende do ID interno fornecido. Mesmo hash em identidades diferentes não
funde documentos. Sem matching cross-source, semântico ou por embeddings em P1-01.
Republicações não constituem automaticamente evidência independente.

Nova análise/modelo deverá referenciar documento/versão existente, sem duplicar a
identidade documental. Isso é direção para fases analíticas, ainda não implementadas.
Idempotência de notificações depende de decisão/versão/destino e permanece futura.

## Lineage e metadados

Preservar cadeia fonte → aquisição → versão bruta → versão preparada → análise → trechos → evento candidato/resumo → prioridade → validação → apresentação. A recuperação RAG acrescenta IDs e versões dos trechos consultados. Cada transformação registra componente e configuração utilizados.

Tempos conceituais distintos: `published_at`, `collected_at`, `processed_at`, `event_time`, `validated_at`, `notified_at`. Um valor pode ser intervalo, data sem hora ou desconhecido; não converter indiscriminadamente tudo em um timestamp preciso. Para instantes conhecidos, UTC é proposta de representação interna; conservar timezone original quando fornecido.

## Status de processamento

Proposta operacional, independente do estado epidemiológico do evento:

| Estado proposto | Significado |
|---|---|
| pending | Etapa pronta/aguardando execução. |
| running | Tentativa em curso. |
| succeeded | Contrato da etapa atendido. Não significa afirmação científica confirmada. |
| failed_retryable | Falha transitória elegível a nova tentativa limitada. |
| failed_terminal | Falha que requer correção/intervenção. |
| needs_review | Saída incerta, conflito ou requisito de revisão humana. |
| skipped | Etapa não aplicável, com motivo explícito. |

Para a CLI existem succeeded/failed_terminal/failed_retryable e persistência local de documentos. Demais estados, transições e persistência de execuções do pipeline continuam TBD. Estado do documento, da execução, da validação e do evento não devem compartilhar um único campo ambíguo.

## Erros, retries e retomada

Persistir tentativa e motivo. Timeouts/indisponibilidade podem permitir retry conforme política da fonte; credencial inválida ou contrato incompatível exige correção. Usar backoff e limites a definir; não insistir indefinidamente. Documento sem conteúdo utilizável deve ficar recuperável para inspeção. Não chamar falha de extração de “nenhum evento”.

Proposta: retomar da primeira etapa afetada e invalidar apenas saídas dependentes. Reprocessamento não apaga versões históricas nem reaproveita automaticamente aprovação humana. Filas distribuídas não são condição para implementar esse contrato lógico.

## Critérios do primeiro fluxo verificável

Uma fixture/fonte do piloto entra com procedência, gera versão preparada, produz classificação/extração auditável e conserva estados de erro. Repetição não duplica a entidade. O teste deve demonstrar rastreabilidade e tratamento de campos ausentes antes de qualquer notificação real. Critérios quantitativos e acesso às fontes: OQ-001, OQ-007 e OQ-008.

## Execução técnica implementada em P2-01

Query/limites → ESearch (lista limitada de IDs) → EFetch em lotes → parser da fonte
→ RawDocument v2 → aplicação de ingestão → DocumentRepository → SQLite/recibos.
Erro/retentativa HTTP e finalização por fonte são explícitos. Busca vazia bem-sucedida
é distinta de resposta parcial/erro. Saves prévios sobrevivem a falhas posteriores;
replay aproveita identidade/versão conforme ADR-016. Nenhuma etapa linguística ou
inferência é executada. [Mapeamento](09-data-model.md#evolução-p2-01--contratos-v2)
e [reprodução](development.md) centralizam limites e comandos.


## Validação P2-02

RSSSource/FeedRequest → GET de feed → parser RSS 2.0 → RawDocument v2 → **mesmo
ingest()** → **mesmo DocumentRepository** → **mesmo SQLite/schema 1**. Nenhuma lógica
por source_id no consumidor. Requests específicos geram somente metadata pública
para ExecutionRecord; detalhes HTTP/XML permanecem nos adapters de coleta.

[Integração multi-fonte](../tests/test_multisource.py) verifica identidade composta,
mesmo hash/ID externo sem fusão, replay com novas observações e atualização sem
apagar versões. Falha posterior conserva saves anteriores e marca a execução.
Summary permanece original_text com escopo feed_summary; não é preparação, full
text ou análise. Raw/Object Storage = OPEN; SQLite salva apenas o mapeamento canônico.

## Preparação implementada — P3-01 / S11

```text
RawDocument snapshot (DocumentRepository, versão explícita)
    → Preprocessor.prepare
    → PreparedDocument
    → PreparedDocumentRepository (SQLite derivado separado)
```

PreparationService faz seleção/leitura/save e registros de execução. Preprocessor
transforma somente dados, sem imports de collectors, banco, HTTP ou branch por fonte.
PubMed e RSS usam a mesma implementação. Contratos, chaves e fingerprints estão no
[modelo preparado](09-data-model.md#prepareddocument--p3-01); decisão ADR-020.

Política fixa **preprocessing-v1 / preparation-default-v1**:

1. Ausência permanece None, inclusive título. Não substituir abstract/summary por título.
2. Somente quando há markup literal: converter subset HTML simples e balanceado
   (b/strong/i/em/a/span, p/div/li/ul/ol/blockquote/h1–h6 e br). Blocos/quebras
   viram newlines; texto e entidades HTML ficam no resultado; atributos de
   formatação/links não entram no texto. Não visitar URLs nem executar conteúdo.
3. Tags desconhecidas, tabelas, sub/sup/math, scripts, comentários, declarações ou
   markup malformado conservam **todo o campo literal** com warning. Isso evita
   achatar `10<sup>3</sup>` para `103` ou perder semântica não suportada. O resultado
   é texto, não HTML sanitizado para renderização; futura UI deve tratá-lo como texto.
4. Aplicar Unicode NFC, CRLF/CR → LF, whitespace restante (exceto LF) → espaço, remover espaços
   nas bordas de linhas/campo e limitar sequências de newlines a duas. NFC preserva
   distinções de compatibilidade como µ/μ e expoentes; NFKC não é aplicado.
5. Preservar case, acentos, pontuação, negação, números, datas, unidades e tokens.
   **Cleaning != semantic simplification.** Sem stopword removal, stemming,
   lematização, tradução, correção científica ou normalização de entidades.
6. Idioma: retirar whitespace externo e normalizar casing somente no padrão simples
   idioma de 2–3 letras com região opcional (2 letras/3 dígitos). `PT-br` → `pt-BR`;
   `eng` e `por` permanecem assim, sem equivalência ISO inventada. Valores fora do
   subset permanecem literais com language:unmapped; ausência vira None/unknown.
   Não é validação completa do registro BCP 47 nem detecção de idioma.

O algoritmo usa a biblioteca padrão, conforme
[HTMLParser](https://docs.python.org/3.12/library/html.parser.html) e
[unicodedata](https://docs.python.org/3.12/library/unicodedata.html), consultados em
2026-09-29. Versões Python/UCD são registradas. HTMLParser não valida balanceamento;
o subset local exige balanceamento e preserva o campo quando não pode convertê-lo.

| Escopo de deduplicação | Estado |
|---|---|
| Replay de coleta e identidade documental determinística | IMPLEMENTED em ADR-016, reutilizado sem segunda estratégia. |
| Replay de preparação da mesma versão/transformação/configuração | IMPLEMENTED em ADR-020; UNCHANGED, sem novo derivado artificial. |
| Event deduplication | NOT IMPLEMENTED / OUT OF SCOPE de P3-01. |
| Semantic / near-duplicate / cross-source deduplication | NOT IMPLEMENTED / OUT OF SCOPE; OPEN/FUTURE. |

Fingerprint igual não elimina documento nem representa confirmação independente.
Data de publicação/coleta fica no snapshot; nenhuma data de evento é inferida.
Idioma científico primário decidido em S15/OQ-011: English; preparação continua geral. **Language detection = PLANNED / FUTURE;
Translation = PLANNED / FUTURE**, sempre como transformação derivada rastreável.


## Classificação experimental — P4-01 / S12

Extensão funcional S31-P: collectors existentes → conferência de direitos e exclusão
histórica → raw experimental → PreparationService → ClassificationService/baseline
→ JSON por execução. Modo offline reabre o mesmo workspace e revalida origem,
direitos e exclusão; não acessa rede. [Comandos e resultados](development.md#classificação-funcional-offline--s31-p).
Não alimenta anotação, evaluator, seleção S21 ou passes A/B.

PreparedDocument exato → Classifier → ClassificationResult. Serviço valida também
a origem RawDocument; corpus/guia e avaliação ficam separados do classificador.
Rótulos binários com fronteira metodológica definida em S15, abstenção sem label, erros sem resultado; [guia](classification-task-v1.md).
Nenhum encaminhamento a extração, descarte automático ou notificação é implementado.

Corpus schema/validator + predições explícitas → Evaluation (sem executar classifier).
Fixtures sintéticas exercitam esse fluxo, não são gold científico. Resultados e
ExecutionRecord saem em JSON, sem tabela analítica ou alteração em ARIE/1 e ARIP/1.
P3 continua com **UNICODE_NORMALIZATION = NFC**, mesma política/fingerprints/replay.
P4-01 parcial; anotação, split real e experimento científico pendentes. Metas prospectivas decididas em S15.

## Fluxo de referência humana — S14 / P4-01B

Seleção explícita de PreparedDocuments → manifesto candidato de referências →
export cego por revisor → anotação independente importada/validada → adjudicação
fornecida por humano → bundle imutável/versionado. Originais não são sobrescritos;
modelo/baseline ficam fora desse caminho. Corpus candidato não é gold. Grupos,
splits após freeze, metas e experimento são etapas futuras descritas no
[protocolo canônico](classification-annotation-protocol-v1.md). Referência desconhecida,
anotação faltante ou sem permissão é falha explícita, nunca negativo.

Schemas e regras em [modelo](09-data-model.md#corpus-e-anotações-independentes--s14).
Nenhuma coleta, mudança de NFC, transformação, evento, modelo ou execução científica.

## Preparação da calibração — S15

Pool curado + raw/prepared exatos + direitos por artefato + plano versionado →
seleção determinística N=60 sem labels → pacote cego A/B → dupla submissão →
closure/agreement pré-consenso → consenso humano → grouping → freeze → revisão
de leakage → split futuro. O plano não faz coleta, detecção/tradução ou inferência.
Direitos internos desconhecidos excluem da seleção; export textual requer também
redistribuição confirmada. Déficit não gera manifesto completo nem dispara coleta.

Sampler compara source/external ID/URL/publicação com raw e fingerprint/idioma com
prepared; conserva precisão das datas e metadados originais. Grupos transitivos por
identidade, externo por fonte, hash de corpo e relação curada evitam selecionar
membros duplicados; não fundem documentos/eventos. As definições e limitações ficam
no [protocolo](classification-annotation-protocol-v1.md). Raw/preparação/NFC e
relevance-evaluation-v2 não mudam. Nenhum fluxo científico real foi executado.

## Aquisição histórica governada — S16

Fluxo separado do classifier: queries/feed versionados → respostas transitórias dos
clientes oficiais → governança do conteúdo observado → RawDocument permitido ou
projeção reference_only → Preprocessor NFC → PreparedDocument exato → pool/relatório
objetivo → sampler S15. Queries e estratos não viram labels. `historical acquire`
é explícito/opt-in; o recibo conserva execuções, tentativas, lotes e hashes. Falha
parcial preserva os registros já persistidos e nunca significa ausência de eventos.

A governança ocorre antes da primeira gravação: desconhecido/negado para storage
omite título, corpo e metadata textual, marcando a projeção. Referências e ausência
de texto continuam rastreáveis. Direitos posteriores exigem nova aquisição/snapshot,
sem reescrever bruto/preparado anterior. Identidade por fonte/ID, deduplicação,
ARIE/1 e ARIP/1 permanecem iguais. Agrupamento conhecido usa identidade/ID externo,
corpo exato não vazio ou relação explícita; referência vazia não une todos os itens.
Texto indisponível impede examinar duplicidade textual desconhecida; não há grouping
semântico automático. [Contratos](09-data-model.md#pool-histórico--s16) e
[estratégia/limites](historical-acquisition-v1.md).

## S17 — ramo de reauditoria antes da amostragem

Pool S16 → reconsulta oficial/recibos → evidência temporal dp/pdat e direitos por
artefato → projeção governada ou nova versão textual autorizada → preparação NFC
existente → vista de elegibilidade validada → relatório de déficits. Sem classifier,
labels ou seleção N=60. Referências/cópias S16 permanecem auditáveis em bancos locais
versionados; nenhuma migração física. [Contratos e limites](eligibility-reaudit-v1.md).
O comando histórico v1 não consome esta nova vista; sua futura integração ao sampler
deverá preservar algoritmo, grupos/quotas e evidência temporal aceita em S17.

## S18 — continuação do ramo auditado

Baseline S17 validado → déficit por célula → plano determinístico dos frames S16 →
EFetch/dp/licença → política por fonte + override → raw permitido/referência → NFC →
`audited-sampler-input-v1` → diagnóstico de capacidade. Reconsultas não incrementam
identidades descobertas. A integração futura mencionada em S17 está implementada
no adapter S18; o comando histórico continua reproduzindo sua entrada original.
Sem classifier/labels ou criação de amostra. [Contratos](governed-expansion-v1.md).

## S19 — frame histórico ECDC antes de materializar

Listagem → ocorrências → URLs únicas → metadados e origens prospectivas → candidatos
no recorte → materialização com direitos S18 → temporalidade/integridade → entrada
auditada → capacidade. Datas fora do recorte ficam na descoberta; desconhecidas
exigem inspeção. Origens novas são overlay versionado sem reescrever snapshots.
[Contratos e replay](ecdc-historical-capacity-v1.md); não existe seleção automática.

## S20 — diagnóstico exato sem aquisição ou seleção

Artefatos privados S16–S19 → adapter S19 com overlay → elegibilidade/grupos transitivos
→ conjuntos de células por componente → prova exata das margens v2 → contagens/hash.
A saída não inclui IDs de amostra e não alimenta automaticamente select/export,
anotação ou classifier. Falha de artefato é incomplete, não inviabilidade. A vista e
os snapshots anteriores não são reescritos. [Método](calibration-design-v2.md).

## S21 — seleção com opt-in e verificação independente

Artefatos S19 + prova S20 → recomposição/validação → elegíveis na ordem histórica
→ candidato + residual sem seu componente → solver exato → aceitar/rejeitar →
manifesto lógico → recibo de execução/software → reabertura/verificação.
Somente candidatos posteriores participam do residual; rejeição não elimina
alternativas posteriores do mesmo componente. Saída exclusiva privada; falha deixa
evidência incompleta, nunca amostra parcial válida. [Método](calibration-selection-v2.md).
Não há aquisição, reprocessamento de snapshots ou fluxo automático para pacotes.

## S23 — ramo pré-anotação e integração

Pacotes S22 verificados → dossiê/checkpoint PENDING → decisão humana futura explícita
→ resposta fornecida por reviewer → mapping privado → HumanAnnotation existente.
[Contrato S23](preannotation-checkpoint-and-response-integration-v1.md) exige APPROVED antes do import oficial e preserva lote original,
histórico, PreparedReference e evidências. O fluxo real para em PENDING; não há
entrega, resposta, fechamento, agreement, avaliação ou nova aquisição.

## S24 — permutação privada antes de liberar a rodada

S20/S21/S22/S23 reabertos → decisão humana REJECTED da configuração anterior →
plano privado/pacotes v2 → verificador independente → novo checkpoint PENDING.
[Contrato](reviewer-presentation-and-human-governance-v1.md). Não altera a ordem canônica S21, mapping, snapshots ou
projeções S22; modifica somente apresentação. Sem aquisição, seleção ou respostas.

## Ramo paralelo S25 — provisório

S24 validado → requests A/B na ordem já existente → executor futuro isolado →
contrato machine-only → import/verificação → diagnóstico agregado. O ramo
[provisório](provisional-machine-labeling-v1.md) termina em dados de desenvolvimento;
nenhuma aresta automática para HumanAnnotation, consenso, evaluator ou gold.
Nesta execução o fluxo terminou em requests verificados, sem inferência/labels.

## Trilha prospectiva S26 — anterior aos passes reais

[Executor/procedimento](machine-executor-and-model-selection-v1.md): fixtures independentes
→ plano concreto congelado → futuro benchmark local autorizado → decisão/ADR de modelo
→ somente depois inputs S25 → executor → raw response/proveniência → validator S25.
O fluxo executável atual limita-se às fixtures de engenharia; não lê os 60 para
selecionar modelo, não chama evaluator e não altera aquisição/preparação/SQLite.
Direitos S22/S25 e autorização futura precedem inferência; nenhum fallback remoto.

## S28 — ramo de benchmark separado do corpus

Plano S27 preservado → testes/probes S28 → binding/âncora/replay → casos sintéticos
fixos → subprocessos locais isolados → stdout/stderr/proveniência privados →
aceitação e ranking → verificação independente. Sem coleta ou transformação dos
60; sem importação S25 ou fluxo para anotação/evaluator.
[Método e limites](machine-model-benchmark-and-selection-v1.md).

## S29 — decisão do modelo e gates de prontidão

Decisão S29 → identidade esperada do artefato → capacidade local BLOCKED → ambiente privado PENDING → futuro provisionamento/preflight → tokenização exata dos inputs S25 → binding/âncora. Nenhum passe A/B nesta sequência foi executado. Dados S21/S24 intactos; nenhuma nova aquisição.
[Contrato e limites S29](gpt-oss-20b-execution-and-readiness-v1.md).

## Complemento S43-M — integração contextual offline

S43-M prepara seis fixtures uma vez e conserva snapshots exatos entre
baseline/contexto/controle negativo. Contexto → mensagens → respostas →
validação → envelope privado são etapas rastreadas. Recuperação inválida
interrompe dependentes; nenhum fallback silencioso.
[Contrato e limites](contextual-multiagent-offline-v1.md).
