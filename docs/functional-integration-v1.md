# Integração funcional offline — S35-P

Read model experimental `functional-integration-v1`, Python 3.12/stdlib, JSON
privado. Integra FR-003/004/006/007/010, NFR-001/002/004/005/006/007 e AO-04/AO-05.
Não cria banco analítico, serviço distribuído ou novo método científico. Contratos,
regras e métodos S11/S12/S31–S34 permanecem intactos; não requer nova ADR de stack.

## Fluxo e fronteiras

`aries.functional_pipeline` oferece dois modos distintos:

- `OFFLINE_PIPELINE_EXECUTION`: reabre o bruto exato, executa Preprocessor,
  RuleBaselineClassifier, RuleExtractor, ExtractiveBaseline e ConservativePrioritizer.
  Cada componente valida seu contrato. Nenhuma análise anterior é simplesmente
  renomeada como execução nova.
- `EXISTING_RESULTS_CONSOLIDATION`: valida os bundles S31–S34, recibos, hashes,
  direitos, métodos e evidências; associa resultados por prepared_id, rejeitando
  duplicados ou conjuntos diferentes. Não chama os métodos de análise.

O seletor inicial é uma execução S31 válida: seu loader existente reabre os oito
snapshots, direitos por artefato e exclusões históricas. Esta versão depende de
uma classificação S31 anterior válida para vincular o conjunto; não é um comando
genérico para documentos recém-admitidos ainda sem execução S31. Falha nesse gate
aborta antes de gerar saída. Nenhum filtro por label é aplicado.

A preparação é **reprodução controlada**: recalcula o PreparedDocument a partir
do RawDocument com `created_at` do snapshot original e exige igualdade integral.
Não altera a data histórica nem a apresenta como instante da nova execução.
A classificação é executada novamente com timestamp atual. Os três estágios
seguintes recebem os novos resultados, com referências validadas. Os bancos são
abertos somente leitura; não há cópia ou nova persistência dos documentos brutos.

## Contrato e persistência

`FunctionalAnalysisResult` reúne document_id/version, prepared_id, fonte/URL/datas
disponíveis, referência aos direitos e cinco etapas. A preparação guarda
PreparedReference; as demais guardam seus contratos anteriores completos, uma
vez por documento. Não copia o corpo integral bruto/preparado. O resumo retém os
trechos e a projeção textual definida no contrato S33, sem nova transformação.

Etapas usam SUCCEEDED, FAILED ou SKIPPED, result e error_code. Ausência legítima
continua no contrato interno: abstenção, NO_SUPPORTED_EXTRACTION ou estado do
sumarizador. Falha operacional tem resultado nulo, código de etapa e sucessores
SKIPPED; jamais se torna irrelevant ou score 0. Falhas esperadas interrompem apenas
o documento; erros inesperados abortam a execução. A fila reutiliza a ordenação e
o contrato S34, com falhas em lista separada e `alert_authorized=false`.

Saída em diretório novo, independente, privado (700; arquivos 600):

| Arquivo | Conteúdo |
| --- | --- |
| results.json | Read models ordenados por prepared_id |
| queue.json | Fila experimental S34; sem revisão humana realizada |
| summary.json | Fontes, labels, extrações, resumos, scores, erros e hash lógico |
| receipt.json | Modo, UUID da execução, início/fim, duração total/por etapa, inputs, software e hashes de saída |

O recibo vincula a execução a todos os documentos pelo hash de results.json e
às durações pelo prepared_id. Consolidação não possui tempos individuais de
análise recém-executada: seu mapa de durações por etapa é vazio; apenas o tempo
da consolidação é medido. Etapa pulada em execução tem duração null.

Hash lógico cobre itens e fila ordenados, retirando somente created_at da
classificação, como o próprio hash S12. Tempos, UUID, pasta e recibo ficam fora.
PreparedReference preserva o snapshot histórico completo. Replays podem ter
results.json diferentes por timestamp de classificação, com mesmo hash lógico.
Hashes detectam inconsistências; não são assinatura/autenticação contra adulteração
coordenada de todos os arquivos por alguém com acesso ao workspace.

## Consulta e segurança

`inspect` lista fonte, label, estados, score/revisão, fila e agregados. `show`
recebe document_id e fornece o detalhe ou uma evidência selecionada. Toda consulta
reabre inputs e direitos, verifica hashes/software, contratos e linhagem; não
chama prepare/classify/extract/summarize/assess. Mudança ou revogação dos direitos
bloqueia a consulta. Recibos de consolidação são também reconstruídos em leitura.

`--evidence-stage` aceita classification, mentions, events ou summarization;
`--evidence-index` seleciona uma evidência existente, não um intervalo arbitrário.
Offsets são índices Unicode em campo preparado, intervalo semiaberto [start,end).
Não são offsets no XML/HTML bruto. A referência ao bruto e a transformação S11
permitem rastrear a origem, sem inventar um mapa de coordenadas não implementado.

CLI destina-se a ambiente local privado, sem autenticação multiusuário. Acesso ao
terminal e aos arquivos deve continuar restrito. A consulta recusa divergência do
manifesto de software: reabertura futura exige o checkout compatível; não migra
resultados históricos silenciosamente. Direitos não autorizam publicação do corpus.

## Reprodução

Defina os caminhos/ID de execução privados no ambiente, sem versioná-los. Diretórios
de saída devem ser novos; pai existente. Exemplos:

```sh
PYTHONPATH=src .venv/bin/python -m aries.functional_pipeline run-offline \
  --workspace "$ARIES_S31_WORKSPACE" --classification-run "$ARIES_CLASSIFICATION_RUN" \
  --history-root "$ARIES_HISTORY_ROOT" --output "$ARIES_S35_OUTPUT"
PYTHONPATH=src .venv/bin/python -m aries.functional_pipeline consolidate \
  --workspace "$ARIES_S31_WORKSPACE" --classification-run "$ARIES_CLASSIFICATION_RUN" \
  --history-root "$ARIES_HISTORY_ROOT" --extraction-directory "$ARIES_S32_OUTPUT" \
  --summary-directory "$ARIES_S33_OUTPUT" --priority-directory "$ARIES_S34_OUTPUT" \
  --output "$ARIES_S35_CONSOLIDATED"
PYTHONPATH=src .venv/bin/python -m aries.functional_pipeline inspect "$ARIES_S35_OUTPUT"
PYTHONPATH=src .venv/bin/python -m aries.functional_pipeline show "$ARIES_S35_OUTPUT" \
  --document-id "$ARIES_DOCUMENT_ID"
PYTHONPATH=src .venv/bin/python -m aries.functional_pipeline show "$ARIES_S35_OUTPUT" \
  --document-id "$ARIES_DOCUMENT_ID" --evidence-stage mentions --evidence-index 0
```

Saídas JSON são privadas. Erros de CLI retornam PROCESSING_ERROR sanitizado e exit 1;
execução com falhas por documento também retorna exit 1. Uso inválido retorna 2.
Nenhum comando inicia coleta, modelo, avaliação científica ou notificação.

## Evidência e limites

[Demonstração e checks](development.md#integração-funcional-end-to-end--s35-p):
8 documentos (7 PubMed/1 ECDC), 1 relevant/7 irrelevant, 3 menções em 2 documentos,
0 eventos, 8 resumos/22 spans, scores 0/1/2 = 7/1/0, 1 candidato, 0 alertas e 0 erros.
Execução/replay/consolidação equivalentes. Exemplos públicos sem IDs ou texto real:
AMR lexical → score 1; ausência de extração → score 0; contexto ambiental isolado
→ score 0. Nenhuma dessas observações mede desempenho científico.

P4 parcial, P5 científico NOT STARTED, A07 pendente, OQ-009 operacional aberta;
S19 UNRESOLVED, S24 PENDING/Ready=NO, guia NOT FROZEN, S28 NO_ELIGIBLE_WINNER,
S29 gpt-oss-20b decidido, S30 READY_FOR_MACHINE_PASSES=NO. Sem passes A/B, LLM,
evaluator, humanos, agreement, gold/splits/freeze, RAG, GCP ou alertas.
