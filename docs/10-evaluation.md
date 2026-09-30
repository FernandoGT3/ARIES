# Avaliação

## O que já foi definido

S1, p.5, estabelece avaliação da qualidade/precisão da classificação, clareza/qualidade dos resumos e pertinência dos alertas, com feedback qualitativo de especialistas do ARIES **quando possível**. Não estabelece fórmula de métricas, tamanho de corpus, protocolo de anotação, limiares ou participantes confirmados. “Precisão” no texto acadêmico não permite inferir que a métrica estatística precision tenha sido formalmente escolhida.

Nenhum experimento, resultado ou validação empírica foi apresentado. Todas as métricas e protocolos detalhados abaixo são **Proposed** para operacionalizar AO-05 e S2.

## Protocolo proposto

1. Definir recorte, unidade de avaliação (documento, menção, afirmação, evento ou alerta) e classes.
2. Selecionar corpus permitido com positivos, negativos e casos ambíguos, variedade de fontes/idiomas e períodos relevantes.
3. Elaborar guia de anotação com exemplos de negação, data, AMR, dimensões One Health e grau de evidência.
4. Fazer anotação humana; propor dupla anotação de uma amostra e adjudicação de discordâncias. Quantidade e especialistas: TBD.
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

Valores-alvo, tolerâncias, tamanho amostral e análise estatística são **TBD (OQ-007/OQ-014)**. Antes do teste final, registrar protocolo e decisão sobre metas; depois, reportar resultados reais inclusive limitações. Artefatos esperados: versão de corpus, guia de anotação, partições, configurações, resultados agregados e análise de erros. Nada disso existe nesta versão além do plano.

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
**Scientific evaluation = NOT PERFORMED.** O [guia experimental](classification-task-v1.md)
define unidade, taxonomia, idiomas, protocolo de anotação e prevenção de leakage.
Corpus real, responsáveis, metas e teste final continuam OQ-007/008/011/012/014/021.
Não foi calculado agreement nem selecionado modelo.

Entrada: Corpus + lista de ClassificationResult + snapshots preparados exatos.
O avaliador não instancia baseline, não faz inferência e não depende de SDK/modelo.
Valida referências/trechos/versões; recusa predições faltantes, extras, duplicadas,
erros operacionais e mistura de classifiers/configurações. Corpus particionado
exige --split explícito; corpus não particionado não recebe split artificial.
Draft humano não é referência elegível. Needs_review é contabilizado, mas não
entra em métricas binárias. Não substitui falha ou label ausente por irrelevant.

Protocolo implementado: **relevance-evaluation-v1**, classes fixas relevant/irrelevant,
matriz com linhas de referência e colunas relevant/irrelevant/abstained.
Para cada classe c: TP=predita c/correta, FP=predita c/referência outra,
FN=predita outra/referência c, A=abstenção/referência c; suporte=TP+FN+A.

| Métrica / campo | Definição e denominador |
|---|---|
| class_distribution | Contagens de referências resolvidas por classe; unresolved_gold_count separado. |
| precision | TP/(TP+FP). |
| recall_including_abstentions | TP/(TP+FN+A). Abstenção em positivo não é escondida para aumentar recall. |
| f1_including_abstentions | 2TP/(2TP+FP+FN+A), equivalente à combinação precision/recall quando definidos. |
| macro_f1_including_abstentions | Média dos F1 das duas classes, somente se ambos definidos; não omite silenciosamente classe indefinida. |
| coverage / abstention_rate | Classificados/abstenções entre referências resolvidas; denominator=eligible_count. |
| overall_coverage / overall_abstention_rate | Classificados/abstenções em **todas** as entradas selecionadas, incluindo referências needs_review. Denominator=example_count. |
| false_negative / abstained_gold | Separados por classe; FN significa decisão errada, abstenção é outro desfecho. |
| missed_relevant_count | FN+A para relevant, sem atribuir custo/peso ou declarar ambos como rótulo negativo. |

Razões exibem valor, numerador e denominador; divisão por zero retorna null.
F1 usa sua fórmula de contagens: pode ser zero quando denominador próprio é positivo,
ainda que precision isolada seja indefinida. Macro é null se algum F1 for indefinido.
Métricas do subconjunto resolvido são acompanhadas pela cobertura global para não
ocultar a carga de revisão. Erros operacionais precisam ser corrigidos/registrados
antes de comparar o conjunto completo; não são predições utilizáveis nem abstenções.

Relatório preserva versões de corpus/tarefa/guia/classifier/configuração, hash do
manifesto, seleção de split e fingerprints dos resultados. purpose=engineering_fixture_check
para synthetic; futuro human usa offline_reference_comparison, que não confere
aprovação científica automática. Nenhuma métrica de fixture é estimativa de desempenho
no mundo real. As fixtures incluem falso negativo lexical e falso positivo incidental
intencionais; não ajustar o baseline para artificialmente obter perfeição nelas.

Futuro experimento: congelar corpus humano adjudicado/permitido e splits por grupo;
definir metas antes do test, analisar erros/intervalos e estratos por idioma/fonte,
comparar todos os candidatos pelo mesmo protocolo. Recall merece atenção em vigilância,
mas custo de FN, metas, amostra e limiares exigem decisão científica humana.
