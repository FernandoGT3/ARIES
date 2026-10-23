# S44-M — classificação contratual no LangGraph existente

Extensão prospectiva [S47](s47-offline-integration-v1.md): execução explícita
RULE_BASELINE exige o tipo baseline exato; normalização é opt-in e validada à parte.
Defaults SIMULATED/HISTORICAL_REPLAY e persistência sintética histórica preservados.
Não há novo transporte LIVE. Resultados anteriores exigem software original.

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

Essa política pertence ao ramo S44 e antecede S47; não altera o default S42, no
qual irrelevância e abstenção seguem pela sequência histórica. As duas rotas S44
pulam componentes downstream, mas não têm o mesmo significado: abstenção permanece
incerteza e cria revisão semântica PENDING; irrelevância mantém resultado auditável
sem revisão automática. Executar A06/A08 após abstenção neste ramo exigiria decisão
metodológica própria. S47 apenas reutiliza essas rotas.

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

## S45-D — exceções e persistência privada

A auditoria reproduziu um defeito S44: após falha de extração, a validação tentava
abrir um resultado nulo. O validador agora aceita somente a etapa falha explícita,
revalida todos os predecessores bem-sucedidos e exige dependentes SKIPPED. Também
preserva a falha de preparação e rejeita incoerências de status/identidade.
Nenhum nó ou aresta foi acrescentado ao StateGraph S42.

[persistence.py](../extensions/s44_m/persistence.py) compõe `execute` com o storage
privado S39/S37. O plano é gravado exclusivamente antes da execução. Seu hash liga
raw, referência, prepared, classificador, cenário sintético e software; é também
execution_id. Um resultado concluído é reaberto e validado, nunca executado de
novo. Diretório incompleto ou plano diferente falha fechado e exige revisão do
operador; não há retry automático após crash. A criação exclusiva do diretório
impede dois executores de adquirirem a mesma tentativa. Isso não promete execução
exactly-once distribuída ou recuperação automática de disco parcial.

A API persistida aceita somente `LlamaClassifier` v2 com `SyntheticTransport`
concreto; não aceita transporte HTTP real. Cenários distintos têm planos distintos.
O `Classifier` injetável da API de grafo permanece um port de confiança do chamador,
não uma sandbox de transporte. Testes bloqueiam rede externamente.

O registro de revisão mantém execução, documento, referência preparada disponível,
modelo esperado, proveniência, evidências, motivo e status PENDING/NOT_REQUIRED.
Abstenção gera SEMANTIC_REVIEW; falhas geram TECHNICAL_FAILURE. Irrelevante mantém
seu resultado auditável sem processamento posterior. `human_decision=null` e
`scientific_validation=NOT_PERFORMED`; não é HumanAnnotation nem validação A07.

Uso offline: `persist(private_directory, raw, reference, classifier,
prepared=prepared)`; inputs autorizados e armazenamento sob `data/` ignorado.
`reopen(directory, raw, reference, expected_plan)` valida sem classifier, grafo,
retriever ou nova geração. Não usar esse bundle como formato S35/S38: a identidade
experimental permanece distinta e nenhuma UI foi alterada.

### Auditoria S45-F

A reabertura privada exige também igualdade de proveniência entre plano e
resultado. Recalcular o envelope não permite trocar SIMULATED por HISTORICAL_REPLAY.
Os hashes detectam corrupção e os vínculos detectam inconsistências; não são
assinaturas nem protegem contra um operador capaz de substituir todo o conjunto.
Uma execução concorrente sobre diretório incompleto falha sem reinvocar o grafo.
A exclusividade é local por diretório, não exactly-once distribuído.
