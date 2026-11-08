# Avaliação

## S51-A v2 E23 e primeira condição S51-B, 07/11/2026

O corpus real E23 do S51-A v2 foi congelado e reaberto com o hash lógico
`67009260c71c8417f5ab971d4efdcc8dc6e5c8dd33df623db46cf57b9f0f7c89`.
Sua composição é 3 NEWS, 10 SCIENTIFIC_ARTICLE e 10 OFFICIAL_COMMUNICATION,
selecionados deterministicamente por S15/S21 após validação de grupos,
inventários, isolamento, direitos e aprovação específica de freeze. Esse marco
encerra a preparação técnica do corpus; não fornece referência gold nem valida o
sistema científica ou epidemiologicamente.

A condição C0 S51-B executou `RULE_BASELINE` nos 23 documentos. Os denominadores
operacionais observados foram:

| Etapa/estado | Contagem |
|---|---:|
| Documentos processados | 23 |
| A05 `SUCCEEDED` | 18 |
| A05 `ABSTAINED` | 5 |
| Classificação relevante | 11 |
| Classificação irrelevante | 7 |
| Abstenções | 5 |
| A06 `SUCCEEDED` / `SKIPPED` | 11 / 12 |
| A08 `SUCCEEDED` / `SKIPPED` | 11 / 12 |
| Menções extraídas | 86 |
| Eventos candidatos | 0 |
| Spans de evidência dos resumos | 33 |
| Erros / retries / fallbacks | 0 / 0 / 0 |

Essas contagens descrevem cobertura, roteamento e validade operacional da
baseline determinística. Sem rótulos independentes compatíveis, accuracy,
precision, recall, F1 e conclusões epidemiológicas permanecem `NOT_EVALUATED`.
`RULE_BASELINE` não deve ser descrita como SIMULATED ou LIVE. Os resultados reais
estão em pacote privado e não foram publicados no repositório.

A condição C1 `gpt-oss-20b` permanece `NOT_EXECUTED`. O preflight exato contou
44.502 tokens de entrada para os 23 requests A05. Os requests A06/A08 dependem
das saídas upstream e precisam ser contados novamente antes de qualquer chamada.
O teto conservador proposto separa 1.504.726 tokens de entrada e 70.656 de reserva
máxima de saída, total 1.575.382; não é autorização de consumo. Runtime,
tokenizador, modelo e template foram verificados, sem listener observado em
`127.0.0.1:8080`. Uma resposta sintética de loopback prova apenas a fronteira de
teste, não inferência. `PROCESS_LOCAL_LLM` não foi autorizado, e não houve RAG,
embeddings, indexação ou GCP. A comparação primária planejada continua C0
determinística versus C1 LLM local sem RAG; eventual condição RAG requer desenho
próprio.

## S51-A — instrumentos locais de preparação

[Protocolo A operacional v1](s51-a-protocol-a-v1.md) conecta contratos existentes
a seleção prospectiva, inventários e freeze específico. Não duplica evaluator,
parser ou anotação; não aprova benchmark incompatível. Corpus real NOT_CONSTITUTED,
protocolo NOT_FROZEN, avaliação NOT_PERFORMED. Protocolo B continua condicional;
engenharia sintética não produz métricas científicas ou autorização S51-B.

## Limite do feedback operacional S50-B

[S50-B](s50-b-human-feedback-v1.md) registra decisões e correções consultivas
autenticadas localmente. Fixtures TEST_ONLY e testes de interface não comprovam
participação humana. Feedback não é anotação independente, adjudicação, agreement,
calibração, confirmação epidemiológica ou avaliação S51. Reuso científico futuro
exige protocolo, direitos, referência e autorização próprios. NOT_PERFORMED.

## Prontidão científica após S49 v18

A [convergência técnica v18](s49-v18-technical-closure.md) comprovou três agentes
LIVE para uma entrada sintética autoral, sem avaliação científica. A
[proposta integrada](scientific-evaluation-post-v18-proposal.md) complementa o
protocolo v1 com amostra exploratória, matching A06, rubrica A08 e denominadores
operacionais. Direitos, guia, revisores, referência e decisão de compatibilidade
S45 permanecem gates humanos; nenhum resultado ou agreement foi calculado.

A revisão pós-v18 separa duas trilhas. O Protocolo A pode executar casos
controlados, contratos, baselines, benchmarks comprovadamente compatíveis e
cobertura operacional de documentos reais sem rótulo; métricas de acerto só usam
referência elegível. O Protocolo B mantém dupla anotação, adjudicação e calibração
históricas e depende de decisão do orientador e condições humanas/institucionais.
A indisponibilidade de B não invalida a conclusão delimitada de A.

## Protocolo científico prospectivo S44

O [protocolo v1](scientific-evaluation-protocol-v1.md) consolida a transição entre
o smoke test LIVE S41 e uma avaliação reprodutível. Reutiliza os contratos de
anotação/corpus/evaluator existentes e acrescenta apenas metadata suplementar para
dimensões One Health, entidades e eventos. Estado atual: **PREPARED / VERIFIED
OFFLINE; DATASET, ANNOTATION AND SCIENTIFIC EVALUATION NOT PERFORMED**.

`evaluate_reference()` impede resultados enganosos: referência não resolvida ou
erro operacional retorna `NOT_EVALUATED`; fixtures permanecem `ENGINEERING_ONLY`;
mesmo uma comparação humana válida conserva `publication_claim_allowed=false` até
os gates metodológicos. As fórmulas v2 abaixo não foram alteradas.

## S39-P — comparação descritiva de engenharia

A [integração prospectiva](experimental-classifier-comparison-v1.md) compara estado
ou label de dois métodos sobre o mesmo snapshot integral. AGREE/DISAGREE não são
agreement humano nem métricas de desempenho; abstenção não é erro e saída inválida
não é negativo. Execução baseline, simulação do adapter e reabertura live histórica
são identificadas separadamente. Nenhuma referência independente, accuracy,
precision, recall, F1, Wilson, evaluator, corpus/gold/splits ou seleção científica
de vencedor foi criada. Avaliação posterior exige protocolo/direitos/corpus e
participação humana aplicáveis; limites S15–S30 permanecem intactos.

## O que já foi definido

S1, p.5, estabelece avaliação da qualidade/precisão da classificação, clareza/qualidade dos resumos e pertinência dos alertas, com feedback qualitativo de especialistas do ARIES **quando possível**. Não estabelece fórmula de métricas, tamanho de corpus, protocolo de anotação, limiares ou participantes confirmados. “Precisão” no texto acadêmico não permite inferir que a métrica estatística precision tenha sido formalmente escolhida.

Nenhum experimento, resultado ou validação empírica foi apresentado. O protocolo de classificação foi decidido em S15; os protocolos das demais etapas continuam **Proposed** para operacionalizar AO-05 e S2. Convenções de engenharia S12/S13 estão no harness, sem validação científica.

## Protocolo proposto

1. Definir recorte, unidade de avaliação (documento, menção, afirmação, evento ou alerta) e classes.
2. Selecionar corpus permitido com positivos, negativos e casos ambíguos, variedade de fontes/idiomas e períodos relevantes.
3. Elaborar guia de anotação com exemplos de negação, data, AMR, dimensões One Health e grau de evidência.
4. Fazer anotação humana; para classificação seguir dupla anotação/consenso de S15. Nas demais tarefas, amostra e especialistas continuam TBD.
5. Separar dados para desenvolvimento e teste; agrupar duplicatas e relatos do mesmo evento para evitar vazamento entre partições. Em cenários temporais, respeitar disponibilidade da informação.
6. Comparar baseline e alternativas com configuração versionada; não ajustar prompts/limiares com o teste final.
7. Reportar denominadores, tamanho de amostra, incerteza, erros por estrato e limitações; preservar exemplos permitidos auditáveis.

Representatividade e viés precisam ser discutidos: notícias cobrem eventos de modo desigual, as fontes mudam, e alguns setores/idiomas podem ter poucos exemplos. Ausência de cobertura não prova ausência de eventos.

## Classificação

Proposta: precision, recall e F1 por classe, além de matriz de confusão e cobertura/abstenção. Definir positivo e unidade antes de calcular.

- Precision = TP / (TP + FP).
- Recall (sensibilidade) = TP / (TP + FN).
- F1 = 2 × precision × recall / (precision + recall).

Denominador zero deve ser explicitado; não escolher uma convenção silenciosa. Em múltiplas classes, declarar macro/micro/média ponderada. A taxa de abstenção e a qualidade no subconjunto respondido devem aparecer juntas, para que recusar casos difíceis não pareça ganho sem custo.

## Extração e normalização

Proposta: precision/recall/F1 por entidade e relação. Reportar correspondência exata de trecho e, separadamente, critério relaxado quando definido. Evento correto exige conjunto de atributos e relações conforme protocolo; não basta acertar um patógeno.

Medir ligação ao conceito canônico em amostra anotada, distinguindo erro de NER de erro de normalização. Avaliar negação, datas/intervalos, local, hospedeiro e contexto das contagens. Sem vocabulário de referência, não apresentar “acurácia de linking” como se estivesse definida.

## Sumarização

Rubrica humana proposta: factualidade, cobertura das informações relevantes, preservação de incertezas, clareza e consistência com fonte/análises. Escala e ponderação TBD. Avaliar afirmações materiais e seus suportes; similaridade de palavras com um resumo de referência não demonstra factualidade.

## Alertas

| Métrica proposta | Unidade/condição necessária | Limitação |
|---|---|---|
| Relevância / precisão dos alertas | Alertas avaliados por critério e população definidos | Aceitação pelo usuário não é confirmação científica. |
| Sensibilidade | Conjunto de eventos relevantes conhecidos no recorte | Sem referência de eventos perdidos, não é estimável honestamente. |
| Especificidade | TN/(TN+FP) com universo negativo definido | Não calcular sobre “todas as notícias da internet” sem amostragem definida. |
| Taxa de falsos positivos | FP/(FP+TN) no universo negativo | Diferente de FP/(TP+FP), proporção de alertas incorretos. |
| Tempo até identificação | Instantes de referência e de detecção comparáveis | Separar evento, primeira publicação disponível, coleta, detecção e validação. |
| Carga e utilidade | Alertas por período, redundância e feedback documentado | Denominador, participantes e recorte precisam ser informados. |

Latência de ingestão (coleta menos publicação conhecida), latência analítica e atraso de revisão são medidas diferentes. Comparação com confirmação oficial só é válida quando houver data de referência confiável. Não prometer detecção antecipada sem demonstração no corpus.

## LLM e RAG

| Métrica proposta | Definição operacional a adotar |
|---|---|
| Factualidade | Proporção de afirmações avaliadas como corretas segundo referência humana explícita. |
| Grounding | Proporção de afirmações materiais sustentadas pelos trechos fornecidos. Correção externa e suporte no contexto são eixos diferentes. |
| Hallucination rate | Proporção de afirmações avaliadas sem suporte/contraditórias conforme rubrica; declarar categorias e denominador. |
| Structured output validity | Saídas que passam no contrato / tentativas; informar antes e depois de reparos. |
| Retrieval relevance / recall@k | Relevância dos trechos e recuperação de evidências rotuladas, quando houver conjunto de referência. |
| Citações válidas | Citações existentes e que sustentam a afirmação / citações avaliadas. |
| Custo e latência | Por tarefa/documento e modelo, com origem de medidas e parâmetros. |

Propor comparação baseline sem LLM, LLM sem RAG e LLM com RAG, respeitando disponibilidade de recursos. Não confundir modelo avaliador com referência humana perfeita. QLoRA só ganha experimento após dataset e baseline satisfatórios.

## Critérios de conclusão e registro

S15/OQ-007/OQ-014 decide tamanho amostral e metas classificatórias prospectivas no [protocolo](classification-annotation-protocol-v1.md#metas-pré-experimento--oq-014-closed-no-alcance-classificatório). S17/ADR-025 decidiu e pré-especificou `relevance-ci-v1`: Wilson bilateral 95%, alpha=0.05, sem continuidade, para recall_relevant; a execução científica ainda não ocorreu. Metas de outras etapas permanecem TBD. Reportar apenas resultados efetivamente obtidos. Artefatos esperados: versão de corpus, guia de anotação, partições, configurações, resultados agregados e análise de erros. S12/S13 possuem guia e fixtures/harness de engenharia; corpus humano, partições científicas e experimento final ainda não existem.

## Verificação de engenharia da fundação (S7)

A suíte offline de P1-01 executou 15 testes com sucesso em Python 3.12.3,
conforme [development.md](development.md) e [tests/README.md](../tests/README.md).
São verificações de contratos, proveniência e erros em fixture sintética, sem
corpus científico, anotadores ou modelos. Não constituem experimento empírico
sobre AMR, métricas de classificação ou homologação do protótipo.

## Verificação de Foundation (S8)

A suíte ampliada cobre persistência local, identidade, fingerprint, versões,
coletas, falhas e limites multi-fonte sem rede. São testes de engenharia em dados
sintéticos; não constituem avaliação empírica da vigilância. Registro de comandos
atuais e resultado completo em [development.md](development.md).


## Verificação de preparação — S11 / P3-01

Testes de engenharia offline, sem corpus científico: normalização conservadora,
markup real de RSS sintético, preservação de negação/números/unidades/genes/espécies,
textos multilíngues, metadados de idioma e ausência de conteúdo. Determinismo de
fingerprints, lineage exato, replay, novas versões, corrupção/lock e falhas parciais
são verificados, incluindo collectors reais PubMed/RSS no mesmo Preprocessor.

[Suíte](../tests/README.md) e [resultados/comandos](development.md#validação-local--s11--p3-01)
registram 293 testes e 82 subtestes. Os casos não medem recall de eventos, qualidade
de classificação, tradução ou confirmação epidemiológica. Markup não suportado
permanece literal com warning; cobertura de novos formatos e corpus real exige
avaliação própria. P3-01 não fecha OQ-007/008/010/011/014 nem define thresholds.

## Harness de relevância — S12 / P4-01

**Implemented para engenharia**, em [evaluation.py](../src/aries/classification/evaluation.py).
**Scientific Evaluation = NOT PERFORMED. Corpus Status = NOT AVAILABLE.**
O [guia](classification-task-v1.md) foi decidido metodologicamente em S15 para
calibração, NOT FROZEN, sem anotação humana/modelo final ou agreement real.

### Auditoria e versão canônica — S13

O código publicado em f471fe1 usava relevance-evaluation-v1. Seu recall incluía
abstenções; false_negative contava apenas classificações erradas, acompanhado por
abstained_gold e missed_relevant_count. F1 usava diretamente contagens, podendo
ser zero com precision indefinida. Macro já exigia ambos os F1 definidos.

O fechamento autorizado adota **relevance-evaluation-v2**: false_negative passa
explicitamente a incluir abstenções; acrescenta decomposição e diagnóstico de erros;
F1 exige precision e recall definidos. Esta mudança é versionada, não correção
retroativa de relatórios v1. V1 continua reproduzível pelo commit f471fe1; não comparar
resultados das versões como se usassem a mesma convenção. Task/guide/classifier,
fixtures e preparação permanecem nas mesmas versões. ADR-021 registra a extensão.

### População, completude e contadores

Entrada: Corpus, snapshots PreparedDocument exatos, lista de ClassificationResult
válidos e, opcionalmente, operational_errors: mapa prepared_id → código de falha.
O avaliador não executa classifier nem converte erro em ClassificationResult.
O mapa é diagnóstico do chamador, associado aos snapshots do corpus; os registros
ExecutionRecord originais devem ser conservados separadamente. Não prova sozinho
modelo/configuração da tentativa que falhou nem substitui registro de execução.

Referências, evidências, versões, split e políticas são validados. Cada snapshot
selecionado precisa aparecer **exatamente uma vez**, em predictions ou em erros,
sem sobreposição, itens extras ou omissões. Políticas de predições não podem misturar
classifiers/configurações. Corpus particionado exige split explícito. Draft humano
é recusado; needs_review não é referência binária e permanece contabilizado à parte.

| Quantidade | Definição / campo JSON |
|---|---|
| N_eligible | Referências com gold binário válido na seleção após validar corpus/split; eligible_count. Nas fixtures, são expectativas sintéticas, não gold científico. |
| N_classified | Elegíveis com label válido; classified_count. |
| N_abstained | Elegíveis com execução correta, decision=abstained e label=None; abstained_count. |
| N_errors | Elegíveis com falha operacional explicitamente informada; error_count. |
| População global | example_count inclui needs_review; overall_classified_count, overall_abstained_count e overall_error_count também os incluem. |

Sempre N_eligible = N_classified + N_abstained + N_errors. Abstention significa
não emitir decisão de classe após executar corretamente, nunca irrelevant ou erro.
O serviço de classificação mantém result=None e ExecutionRecord de falha em erro.

**Política estrita:** qualquer erro informado, inclusive em referência não resolvida,
produz evaluation_status=incomplete, purpose=engineering_diagnostic, contadores e
metrics=null, **sem coverage, matriz, precision, recall ou F1 sobre o subconjunto**.
A CLI retorna exit 1/stderr. Se todos falharem, identidade do classifier é null,
pois não há predição validada da qual recuperá-la. Resultado ausente sem falha
explicitada, null solto, erro de schema ou ID inválido gera ContractError e
INVALID_EVALUATION_INPUT, sem inventar N_errors. Remover linhas para melhorar
cobertura altera o corpus/manifesto e não corrige uma execução incompleta.

Sem erros: evaluation_status=complete, N_errors=0; “complete” significa somente
completude técnica das entradas. Não significa experimento científico aprovado.

### Fórmulas primárias e efeito da abstenção

Matriz 2×3: linhas gold relevant/irrelevant; colunas predicted
relevant/irrelevant/abstained. Nunca mover abstenção para a coluna irrelevant.
Para cada classe c, simetricamente:

- TP_c: gold c, predicted c.
- FP_c: gold outra classe, predicted c.
- FN_classified_c: gold c, predicted outra classe.
- FN_abstained_c: gold c, abstained.
- **FN_c = FN_classified_c + FN_abstained_c**; suporte_c = TP_c + FN_c.

| Métrica / campo | Fórmula e política |
|---|---|
| coverage | N_classified / N_eligible. Com N_errors=0, equivale a 1 − N_abstained/N_eligible. |
| abstention_rate | N_abstained / N_eligible. |
| overall_coverage / overall_abstention_rate | Mesmas razões na população global, incluindo needs_review; não são métricas binárias. |
| precision | TP/(TP+FP); abstenções não são predições da classe. |
| recall_including_abstentions | TP/(TP+FN); todas as abstenções da classe permanecem no denominador. |
| f1_including_abstentions | 2PR/(P+R) quando P/R definidos e P+R>0; equivalente a 2TP/(2TP+FP+FN) nessa condição. |
| macro_f1_including_abstentions | Política B: (F1_relevant + F1_irrelevant)/2 somente se ambos definidos; senão null. |
| false_negative | FN total, com false_negative_classified e false_negative_abstained. abstained_gold mantém o alias da segunda parcela. |
| missed_relevant_count | FN_relevant total. Sem pesos/custos diferentes para suas parcelas. |
| class_distribution | Suporte das referências resolvidas por classe; unresolved_gold_count separado. |

Razões preservam numerador/denominador e value. Denominador zero → **null**, não 0.
F1 → **null se precision ou recall forem indefinidos**, mesmo que sua expressão de
contagens tenha denominador positivo; os contadores permanecem auditáveis. Quando
P e R são definidos e ambos zero, adota-se explicitamente F1=0 pela expressão de
contagens (há erros observados, não ausência de denominadores). Classe ausente tem
recall=null e F1=null, mesmo que haja falsos positivos para ela; macro também null.
Sem gold elegível, coverage/abstention e métricas binárias são null; contadores e
cobertura global permanecem disponíveis. Não há selective metrics nesta entrega.

| Desfecho de um elegível gold c | N_classified | N_abstained | N_errors | TP/FP/FN e matriz |
|---|---|---|---|---|
| Classificação correta | +1 | 0 | 0 | TP_c +1; diagonal. |
| Classificação errada para d | +1 | 0 | 0 | FN_classified_c +1 e FP_d +1; fora da diagonal. |
| Abstention | 0 | +1 | 0 | FN_abstained_c +1; coluna abstained, sem FP. |
| Operational error | 0 | 0 | +1 | Não vira FN, classe ou abstenção; diagnóstico incompleto sem métricas. |

O denominador N_eligible é fixado antes dos desfechos. Falsos negativos temáticos
incluem abstention, mas falhas operacionais impedem concluir a avaliação. OQ-014
foi encerrada em S15 para metas classificatórias; nenhuma ponderação numérica foi criada.

### Evidência, limites e comparação futura

Relatório preserva evaluation_version, corpus/task/guide/classifier/config versions,
hash do manifesto, split e fingerprints. purpose=engineering_fixture_check identifica
synthetic; offline_reference_comparison para referência humana futura não confere
aprovação científica. Nenhum número das nove fixtures é benchmark ou estimativa real.
Testes mínimos calculados manualmente cobrem acertos, FP/FN, classes ausentes,
abstenções positivas/negativas, todos abstidos, denominadores nulos, erros e replay.

Convenções v2 estão estáveis para esta versão; novas mudanças exigem outra versão,
com justificativa e preservação de relatórios anteriores. A estabilidade do evaluator não congela o guia nem comprova validade científica.
Amostragem, revisores e metas de classificação foram decididos separadamente em S15.
Experimento futuro exige corpus humano permitido/adjudicado, grupos/splits, metas
prévias, análise de erros e comparação pelo mesmo protocolo. P4-01B ainda não havia sido iniciado em S13; a infraestrutura S14 está descrita abaixo.

## Preparação científica S14 — P4-01B

[Protocolo de anotação](classification-annotation-protocol-v1.md) centraliza corpus
candidate→annotated→adjudicated→frozen, cegamento, conflitos, governança, freeze do
guia/protocolo, grupos antes de splits e estrutura documental de metas prévias TBD.
Contratos e import/export implementados offline; métricas de agreement e atribuição
de splits são futuras. Corpus científico NOT AVAILABLE; Agreement NOT CALCULATED;
Scientific Evaluation NOT PERFORMED. Fixtures continuam ENGINEERING ONLY.

relevance-evaluation-v2 preservado integralmente nas fórmulas, populações e erros.
Report acrescenta apenas split_version, parâmetro opcional explícito/API/CLI;
null é falta de versão/inexistência de split em verificações de engenharia, não
reprodutibilidade científica. task_version, label_guide_version, evaluation_version,
classifier_version, configuration_version e corpus_version já existiam; sem aliases
duplicados. corpus_sha256 identifica o Corpus com atribuições; plano do estudo deve
ligá-lo ao bundle adjudicado congelado e metas. Não há ponte automática nem gate de
aprovação científica no evaluator; completude técnica mantém o significado anterior.

## Calibração prospectiva — S15

Estado histórico S15: a pré-especificação do método de IC mencionada abaixo foi
posteriormente concluída em S17/ADR-025, conforme a seção de decisão vigente.

Desenho humano DECIDED (ADR-023), parâmetros/targets canônicos no
[protocolo](classification-annotation-protocol-v1.md), não resultados. N=60 independente
serve a entendimento/agreement, não a estimar desempenho final de modelo. Dupla
revisão A/B, fechamento antes do cálculo e consenso posterior; ausência de terceiro
especialista é limitação explícita. Agreement-v1 implementado separadamente em
[review.py](../src/aries/annotation/review.py), com denominadores/incerteza e kappa
indefinido explícitos. O guard semântico exige nova versão após primeiro uso humano;
falha do gate bloqueia início do corpus principal, não permite reescrita de v1 usada.

Corpus principal e split planejados, nenhum criado. Relevance-evaluation-v2,
FN_classified/FN_abstained, null/F1/macro B e erros→incomplete preservados byte a byte.
Método do IC futuro precisa contemplar unidade/grupos e ser registrado antes de
qualquer teste final; não implementado nesta sessão. Calibration Corpus NOT CREATED,
Scientific Annotation/Evaluation NOT PERFORMED, Agreement real NOT CALCULATED.
Histórico S14 acima descreve o alcance então implementado.

## Política de IC95% — proposta S16

Registro histórico: o status abaixo descreve S16; a decisão S17 subsequente o
substitui. A escolha atual é DECIDED / PRE-SPECIFIED, não está aberta.

Identificador documental: **relevance-confidence-intervals-proposal-v1**.
**PROPOSED / CHECKPOINT estatístico; não adotada como estimador final nem implementada.**
Metas OQ-014/S15 permanecem decididas; nenhum IC foi calculado sobre dados reais e
`relevance-evaluation-v2` não recebeu campos/fórmulas novos. Calibração N=60 serve
à revisão do guia, não ao cálculo de desempenho/IC de classifier.

Proposta para proporções marginais, **se justificada a unidade binomial independente**:
Wilson score, bilateral 95%, z=quantil normal 0.975, em vez de Wald simétrico. Wilson
respeita [0,1] e tem comportamento mais adequado próximo de 0/1 e em amostras pequenas;
Clopper–Pearson é alternativa conservadora. Referências metodológicas primárias:
[NIST e-Handbook](https://www.itl.nist.gov/div898/handbook/prc/section2/prc241.htm) e
[NIST Dataplot](https://www.itl.nist.gov/div898/software/dataplot/refman1/auxillar/propconf.htm).

| Métrica proposta | Sucessos x | Denominador n |
|---|---|---|
| recall_relevant | TP | TP + FN_classified + FN_abstained, todos os gold relevant elegíveis |
| precision_relevant | TP | TP + FP, predições relevant válidas |
| coverage | documentos classificados | N_eligible fixado antes dos desfechos |

n=0 → intervalo null com motivo explícito, nunca [0,0] nem denominador artificial.
n pequeno/1 e extremos x=0 ou x=n → fórmula válida, intervalo largo reportado com
x/n; não converter em evidência suficiente de qualidade. Não aplicar intervalo
binomial diretamente a F1/macro-F1. Erros operacionais preservam o gate incomplete
v2; não calcular IC sobre subconjunto que ignorou falhas. IC bilateral de 95% teria
limite inferior comparado ao target ≥0.80 somente após aprovação do método final.

**Checkpoint obrigatório antes de avaliação final:** especificar população/estimando
(amostra construída versus universo de fontes), pesos dos estratos se aplicáveis,
unidade de independência e dependência residual por famílias/eventos. Frames
limitados, quotas e grupos não justificam automaticamente suposição IID; Wilson
marginal ingênuo não sustenta inferência populacional ou o gate científico nessas
condições. Definir prospectivamente com responsável metodológico se IC marginal é
admissível ou se é necessário método por grupos/estratos (por exemplo reamostragem
apropriada, com número de grupos, seed e replicações pré-especificados). Não há
aprovação humana desse detalhe registrada, nem parâmetros de bootstrap inventados.

Depois da decisão: versionar política executável/report separado ou nova versão
compatível de avaliação, adicionar testes matemáticos independentes de valores
conhecidos, simetria/extremos/nulo e executar antes de resultados reais. S16 registra
proposta e checkpoint; não adiciona função estatística sem contrato final nem testes
artificiais para comportamento não implementado. Não reabre targets S15.

## Política de IC95% — decisão S17

**ACCEPTED por instrução humana explícita S17, 2026-10-01; ADR-025.**
`confidence_interval_version = relevance-ci-v1`. Substitui o estado PROPOSED e o
checkpoint de escolha do estimador da seção S16 acima, preservada como histórico.
Escolha encerrada: não requer nova aprovação do método para continuar a engenharia.

- Estimando confirmatório primário: recall_relevant no test adjudicado do estudo.
- IC **Wilson score bilateral 95%**, alpha=0.05, z=Φ⁻¹(0.975), **sem correção de continuidade**.
- x=TP; n=TP+FN_classified+FN_abstained. Abstenção positiva integra FN total;
  não vira label irrelevant. n=0 produz null/motivo e gate não avaliável.
- Gate prospectivo: recall_relevant≥0.90 **e** limite inferior do IC≥0.80;
  demais targets S15 continuam aplicáveis. Operational errors>0 → incomplete,
  sem métricas/IC confirmatórios sobre subconjunto bem-sucedido.
- Para p=x/n, centro=(p+z²/(2n))/(1+z²/n) e semi-amplitude=
  z·sqrt(p(1−p)/n+z²/(4n²))/(1+z²/n). Reportar x, n, versão e limites.
- Não aplicar Wilson diretamente a F1/macro-F1. ICs de outras métricas não são
  implicitamente decisões confirmatórias desta versão.

A dependência residual entre documentos/famílias, frames limitados, quotas por
fonte e viés de direitos limitam a interpretação: o IC marginal não demonstra
representatividade do universo nem corrige desenho por conglomerados. Relatar
essas limitações e o split por grupos nos resultados futuros; não inventar pesos,
bootstrap, parâmetros ou garantia IID. Isso não reabre a decisão humana registrada.

**Implementação desta política: documental.** Nenhuma função estatística nova,
nenhum IC real calculado; `relevance-evaluation-v2` permanece byte a byte.
Scientific Evaluation NOT PERFORMED; calibração N=60 e principal não existem.
O [funil S17](eligibility-reaudit-v1.md) contém apenas contagens operacionais,
sem predições, métricas de classifier ou agreement científico.

## S18 — elegibilidade operacional, sem avaliação

Expansão governada e diagnóstico auditado não calculam desempenho científico.
67 elegíveis não satisfazem as quotas: 19 posições ECDC permanecem deficitárias;
READY TO SELECT N=60 = NO. Não houve amostra, anotação, agreement, gold ou split real.
`relevance-ci-v1` continua DECIDED / PRE-SPECIFIED por S17; evaluator v2, guia e
limiares intactos. Os testes S18 são exclusivamente de engenharia, inclusive
compatibilidade do manifesto v3 com os consumidores de revisão existentes.

## S19 — capacidade não é desempenho científico

[Diagnóstico ECDC](ecdc-historical-capacity-v1.md) aplica os mesmos gates e sampler
S18. Os 103 elegíveis e déficits observados são contagens operacionais, não qualidade
de classificação. Capacity UNRESOLVED não demonstra insuficiência material da fonte.
Guia/evaluator v2/Wilson pré-especificado intactos; nenhuma anotação, agreement,
avaliação, gold, split ou IC científico foi executado.

## S20 — revisão prospectiva do desenho, sem avaliação

[ADR-028 / desenho v2](calibration-design-v2.md) retira somente a exigência das oito
quotas cartesianas para calibração futura, preservando N=60 e margens simultâneas
por fonte/estrato. Revisão humana explícita antes de anotação, gold, agreement,
avaliação científica ou resultados de modelo; não ajusta desempenho observado.
Estratos são aquisição, não classes. A prova exata FEASIBLE é de capacidade operacional;
S19 permanece UNRESOLVED. Metas, guia, evaluator v2 e relevance-ci-v1 estão intactos.
Wilson continua DECIDED/PRE-SPECIFIED, apenas documental; nenhum IC/agreement real.
O principal, grupos/splits futuros e critérios científicos não são alterados.

## S21 — seleção real não é avaliação

[Seleção v2](calibration-selection-v2.md) criou/verificou 60 referências com as margens
S20. A contagem, os oráculos do algoritmo e a reabertura são engenharia, não métricas
de classificação/agreement. Nenhum label, prediction, baseline, modelo ou evaluator
foi executado sobre o pool real. relevance-ci-v1 segue DECIDED/PRE-SPECIFIED/NOT APPLIED;
evaluator v2 e metas intactos. Pacotes/anotação/freeze/gold/splits ainda não existem.
S19 UNRESOLVED preservado; seleção não prova cobertura universal ou independência.

## S22 — preparação não é anotação

[Pacotes internos](annotation-packages-v1.md) CREATED / VERIFIED LOCALLY, com os
mesmos 60 selecionados S21. Reabertura/replay/testes são engenharia. Nenhum revisor
atuou, nenhum label, agreement, evaluator, Wilson, freeze, gold/split ou corpus
humano foi criado. Guia READY FOR CALIBRATION / NOT FROZEN; primeiro uso humano
válido continua gatilho de imutabilidade. Ready for Human Annotation=NO — HUMAN
CHECKPOINT REQUIRED. P4 parcial/P5 não iniciado; metas e semântica intactas.

## S23 — engenharia de integração não é avaliação

[Gate/ponte explícita](preannotation-checkpoint-and-response-integration-v1.md) revalida S22 e testa futuras respostas com fixtures.
O dossiê real é PENDING; nenhuma resposta/draft real ou primeiro uso humano.
Completude de import não fecha rodada; drafts/needs_review preservam sua semântica.
Primeiro uso válido continua exigindo imutabilidade, sem significar freeze para
estudo principal. Agreement/consenso/evaluator não são chamados pelo fluxo S23.
Guia READY FOR CALIBRATION / NOT FROZEN, Wilson NOT APPLIED, ciência NOT PERFORMED.

## S24 — risco de sequência antes do primeiro julgamento

[ADR-032/política](reviewer-presentation-and-human-governance-v1.md) reduz uma pista evitável da ordem estruturada S21
por permutações distintas por slot, sem afirmar eliminação de viés ou cegamento
absoluto. Nenhum label/resultado motivou a mudança. Guia, needs_review, primeiro
uso humano, closure/agreement, consenso e metas preservados. Engenharia e replay
não constituem RR-003, acordo, avaliação científica ou representatividade.

## Limite prospectivo S25 — labels provisórios não são ground truth

[ADR-033/método](provisional-machine-labeling-v1.md): os 60 são CALIBRATION/DEVELOPMENT,
não holdout final. Ajustes com seus labels de modelo impedem uso desses mesmos
exemplos como teste final independente. Dois passes da mesma família não são dois
reviewers humanos: contagens same/different/needs_review são somente diagnóstico
de estabilidade, sem kappa, Wilson ou métricas científicas. Outputs privados não
devem ser vistos por futuros reviewers antes da primeira passagem independente.
Passes reais NOT EXECUTED; ciência NOT PERFORMED, relevance-ci-v1 NOT APPLIED.

## S26 — escolha prospectiva separada da avaliação científica

[Procedimento canônico](machine-executor-and-model-selection-v1.md): hard gates e
zero violações críticas antes de qualidade sintética, estabilidade e custo local,
nessa ordem lexicográfica. Benchmark com 20 fixtures externas ao pool S21/S24;
oráculo finito de evidência/regra, não referência humana nem desempenho AMR estimado.
Nenhum candidato real testado. Os 60 permanecem desenvolvimento/calibração; passes
só após decisão prospectiva. Não calcula kappa/Wilson/consenso; evaluator v2 intacto.

## S27 — aceitação mínima anterior ao ranking

[ADR-035](machine-executor-candidate-provisioning-v1.md) confirma needs_review por
mismatch com o esperado, nunca frequência bruta. Critérios zero nos canários
sintéticos podem resultar em NO_ELIGIBLE_WINNER; não são metas de acurácia
populacional. Preflight usa probe distinto dos 20 e dos 60; sucesso de
JSON/carregamento não demonstra qualidade AMR. Benchmark real e avaliação científica
NOT EXECUTED / NOT PERFORMED. Evaluator v2 e relevance-ci-v1 inalterados/não aplicados.

## S28 — benchmark de engenharia sem avaliação científica

O [benchmark prospectivo S28](machine-model-benchmark-and-selection-v1.md) executa
a coleção sintética S26 com dois candidatos oficiais S27. Aceitação mínima precede
ranking; needs_review é mismatch, nunca taxa bruta de abstenção. Verificador reabre
stdout e recalcula parsing, métricas e elegibilidade. Erros de resposta são separados
da ausência de medição VRAM, que também impede aceitação sob o contrato preservado.
Não há HumanAnnotation, agreement humano, evaluator científico, IC Wilson, holdout,
gold ou ajuste do guia. Resultados limitados à configuração e casos registrados em
[development](development.md#benchmark-local-prospectivo--s28).

## S29 — decisão do modelo e gates de prontidão

A escolha do gpt-oss-20b é prospectiva por decisão do projeto. Não é benchmark winner, comparação numérica nem avaliação científica. Gate de capacidade bloqueado não é preflight de geração; mocks não validam contexto real dos 60. S28 preservado; Wilson/ci-v1 NOT APPLIED, passes/humanos/evaluator ausentes.
[Contrato e limites S29](gpt-oss-20b-execution-and-readiness-v1.md).

## S30 — preflight e contexto não são avaliação científica

Probes artificiais de transporte/recursos e contagem dos 60 pelo tokenizer medem
prontidão operacional. Não produzem labels, accuracy, agreement, Wilson ou avaliação
AMR. Não alteram o NO_ELIGIBLE_WINNER S28 nem seus denominadores/métricas.
Resultados reduzidos não demonstram o perfil operacional; gates independentes no
[contrato S30](gpt-oss-local-provisioning-v1.md). P4 parcial; P5 não iniciado.
