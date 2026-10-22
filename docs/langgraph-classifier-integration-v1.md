# S44-M — classificação contratual no LangGraph existente

**INTEGRATED OFFLINE / LIVE IN LANGGRAPH NOT EXECUTED / SCIENTIFICALLY NOT
EVALUATED.** Esta extensão injeta a interface `Classifier` no `StateGraph` S42 já
publicado. Ela não cria outro orquestrador, não abre sessão GCP e não altera os
artefatos S41–S43.

## Reutilização e fronteiras

`extensions/s44_m/graph.py` chama `s42_m.graph.build(overrides=...)`, preservando a
topologia:

`preparation → retrieval → classification → extraction → summarization → prioritization → technical_validation`

O nó de classificação recebe qualquer implementação do protocolo `Classifier`.
Os testes atravessam o `LlamaClassifier`, prompt e parser S37-v2 reais, substituindo
somente o transporte por `SyntheticTransport`. Portanto comprovam compatibilidade
contratual offline e não uma nova inferência LIVE. A operação LIVE continua sob
`s41_p.workflow.run()` e os controles S42/S43; integrar os dois planos exige uma
sessão futura autorizada, não uma string de proveniência.

Uma extensão irmã foi usada para não modificar os módulos S42-M/S43-M incluídos nos
fingerprints de resultados históricos. Isso mantém seus bundles reabríveis e não
duplica agentes: preparação, recuperação, extração, resumo e prioridade são as
implementações existentes.

## Roteamento e estados

| Resultado contratual | Rota | Etapas posteriores |
| --- | --- | --- |
| `classified/relevant` | `FORWARD_RELEVANT` | Extrator S32, resumo S33 e prioridade S34 executados |
| `classified/irrelevant` | `STOP_IRRELEVANT` | Permanecem `SKIPPED` |
| `abstained` | `STOP_ABSTAINED` | Permanecem `SKIPPED`; não vira irrelevante |
| Resposta inválida | `STOP_FAILURE` / `INVALID_RESPONSE` | Falha explícita; nenhum rótulo |
| Timeout/transporte/executor | `STOP_FAILURE` / `OPERATIONAL_ERROR` | Falha explícita; nenhum rótulo |

Cada resultado preserva `PreparedReference`, razão, spans literais, identidade do
classificador/configuração e hash S12. O envelope S44 acrescenta proveniência,
estado, rota e telemetria do transporte. Em testes, modelo/runtime são apenas
identidades **esperadas**; campos observados permanecem nulos.

## RAG e plano de controle

O recuperador FAISS lexical S42 ainda executa como nó independente e é validado,
mas mantém `consumed_by_classifier=false`. S44 não apresenta esse contexto como
RAG usado pela classificação. S43-M continua sendo a prova offline distinta de
consumo contextual simulado.

O grafo é plano de processamento. Autorização, scheduling, boot, watchdog,
readiness, shutdown e custo pertencem ao plano de controle S41/S42/S43. Este módulo
rejeita proveniência `LIVE`; uma integração operacional futura deverá receber
prova verificável da execução supervisionada, sem reimplementar esses controles.

## Validação e limites

O validador técnico reabre os contratos e confere linhagem raw/prepared, retrieval,
identidade do classificador, hash do resultado, decisão/rota e cadeia das etapas
posteriores. Não chama classificador, grafo ou retriever durante a revalidação.

Os testes cobrem relevante, irrelevante, abstenção, resposta inválida, timeout,
falha inesperada, adulteração de rota e bloqueio de proveniência LIVE. Não há rede,
GCP, geração real, persistência de corpus, alerta autorizado ou avaliação
científica neste incremento.
