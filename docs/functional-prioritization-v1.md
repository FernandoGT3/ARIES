# Priorização funcional conservadora — S34-P

A09/FR-007, NFR-001/002/004/005/007/008 e AO-04/AO-05. Fatia experimental
compatível com ADR-009: prioridade candidata antecede revisão e eventual liberação.
OQ-009 permanece aberta para operação/alertas; esta política não decide risco sanitário.
Sem nova stack ou ADR: port próprio, stdlib e JSON privado como S32/S33.

## Método prospectivo

`conservative-review / amr-evidence-v1`, fixado antes da demonstração real.
Consome PreparedDocument, ClassificationResult, ExtractionResult e SummaryResult
existentes. Valida todas as referências, mas classificação/resumo não determinam
o score. Evidências são as menções/eventos S32 confrontados com o texto preparado.

| Score | Estado | Regra |
| --- | --- | --- |
| 0 | NO_SUPPORTED_SIGNAL | Nenhuma menção da categoria resistance suportada pelo extrator limitado |
| 1 | AMR_MENTION_REVIEW | Ao menos uma menção resistance; nenhum evento elegível para 2 |
| 2 | AMR_EVENT_CANDIDATE_REVIEW | Ao menos um evento diretamente AMR, afirmativo na gramática limitada e ligado a menção resistance local |

Score máximo por documento, sem soma por repetição, contagem de fontes ou reputação.
Humanos/animais/ambiente, antimicrobiano isolado, fonte oficial e label irrelevant
não alteram a regra. Ausência de menções não comprova ausência de AMR.

Compatibilidade prospectiva S32: somente `rule-extractor / limited-en-v1`.
Para 2, exigir resistance_detection ou surveillance com menção resistance ligada
e contida no mesmo span. Conferir novamente a cláusula literal com a gramática
S32 (somente leitura dos padrões, sem reexecutar extração); qualifiers originais
negation/uncertainty devem ser not_detected e a cláusula não pode capturar negação
ou incerteza. Outbreak sozinho nunca é diretamente AMR na gramática S32 atual,
mesmo com menção de resistência em outra sentença. Negados/incertos permanecem no
registro de eventos com motivo de exclusão da categoria 2; podem receber 1 pela
menção lexical, sem afirmar ocorrência. Surveillance descreve vigilância relatada,
não detecção de doença. not_detected vale apenas no alcance da gramática.

## Contrato e fila

PriorityAssessment mantém PreparedReference, hashes dos três resultados anteriores,
método/versão, decisão estruturada, IDs de menções e eventos, qualificadores e
motivos. IDs resolvem para spans literais verificados da extração original. Origem,
URL/datas e direitos acompanham a avaliação no contexto validado do workflow.
result_id depende de inputs/método; result_sha256 cobre o conteúdo lógico completo.

`signal_candidate=true` e `requires_human_review=true` somente para scores 1/2;
`review_priority` é ordinal de triagem e `alert_authorized=false` é invariável.
Score 0 fica consultável, fora da fila indicada para revisão futura; não é revisão
humana realizada nem confirmação negativa. Fila decrescente por score, desempate
lexicográfico por prepared_id. Resultados completos ordenados por prepared_id.
Falha operacional: PROCESSING_ERROR, assessment=null, sem score 0 fictício; lista
separada de falhas. Entradas/bundles inválidos abortam antes de criar saída.

Workflow reabre S31/S32/S33, valida direitos/exclusões e hashes/recibos/contexto em
modo somente leitura. Nenhuma etapa anterior é reexecutada. Saída nova independente:
results.json, queue.json, summary.json, receipt.json; permissões privadas 700/600.
Recibo guarda timestamps/duração e hashes; pasta/tempo não entram no hash lógico.
CLI `python -m aries.prioritization --help`, execução/inspeção offline; exemplos e
resultados observados em [development](development.md#priorização-conservadora-de-sinais--s34-p).

## Limitações

Vocabulário inglês e gramática S32 restritos; não há normalização ontológica nem
interpretação de contexto entre sentenças, refutação posterior ou confirmação
independente. Um evento sintaticamente afirmativo continua candidato experimental.
Score 1 inclui genes/expressões da categoria lexical resistance, sem equiparar gene,
fenótipo, infecção ou transmissão. Menções repetidas são localizações rastreáveis,
não evidências independentes. Nenhum score estima gravidade, probabilidade ou urgência.
Utilidade/recall/precisão da fila exigem avaliação independente futura; testes
sintéticos demonstram caminhos técnicos, não resultados epidemiológicos.
S19 UNRESOLVED, S24 PENDING/Ready=NO, guia NOT FROZEN, P4 parcial, P5 científico
NOT STARTED; S28 sem vencedor, S29 modelo decidido, S30 READY=NO preservados.
