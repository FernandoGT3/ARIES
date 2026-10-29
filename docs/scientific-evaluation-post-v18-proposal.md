# Avaliação integrada pós-v18 — proposta para TCC II

**PROPOSED / HUMAN REVIEW PENDING / SCIENTIFIC EVALUATION NOT PERFORMED.**
Complementa o [protocolo científico v1](scientific-evaluation-protocol-v1.md), sem
substituir contratos, limiares ou manifestos S15/S21–S25/S45. Os números abaixo
são escolhas prospectivas para revisão do responsável/orientador, não amostra
admitida, cálculo de poder estatístico ou autorização de coleta/inferência.

## Perguntas e escopo viável

O estudo inicial deve estimar classificação de relevância A05, extração apoiada
em evidências A06 e qualidade do resumo extrativo A08, junto da confiabilidade
operacional. A [v18](s49-v18-technical-closure.md) é smoke de engenharia autoral e
não integra teste científico. Não generalizar seus três sucessos a documentos reais.

Proposta de avaliação exploratória: **30 documentos novos**, dez notícias, dez
publicações científicas e dez comunicações oficiais. Calibração histórica dos
60 itens (36 PubMed/24 ECDC) permanece desenvolvimento, não holdout; não trocar
sua composição para satisfazer as quotas desta proposta. Os 30 só serão admitidos
após inventário de direitos, revisão de grupos e confirmação de viabilidade.
Se 30 não forem viáveis, revisar N e plano antes de previsões; não substituir
documentos retrospectivamente em função dos resultados.

| Estrato | N proposto | Diversidade a registrar |
| --- | ---: | --- |
| Notícias | 10 | veículos distintos, sinais AMR/AMU e negativos difíceis |
| Publicações científicas | 10 | abstracts/textos permitidos, métodos e resultados distintos |
| Comunicações oficiais | 10 | boletins, comunicados, relatórios de fontes autorizadas |

Antes da seleção, congelar janela de publicação, fontes elegíveis, língua(s),
campo efetivamente autorizado (título/abstract/texto), regras de busca e seed.
Proposta inicial: inglês, sem tradução, para controlar mudança de idioma; eventual
extensão em português deve constituir estrato/rodada própria. Distribuir dimensões
humana/animal/ambiental quando presentes, sem inventar uma quota impossível ou
atribuir One Health a texto sem suporte. Datas ausentes permanecem ausentes.

Usar um quadro de candidatos com origem e critérios registrados; selecionar
aleatoriamente dentro dos estratos após deduplicação. Buscar aproximadamente cinco
casos positivos e cinco negativos por estrato mediante triagem humana independente
do modelo. Essa seleção enriquecida deve ser declarada: precision e prevalência
observadas não representam fluxo natural de vigilância. Se o screening consumir
anotação, preservar seu papel, separar anotadores quando possível e registrar
exposição anterior; não anunciar cegamento absoluto. Não selecionar por baseline,
prediction LLM ou por facilidade de resposta. Incluir negativos suficientes e
casos de evidência insuficiente; estes podem terminar `needs_review`, sem rótulo
artificial. Relatar composição final, exclusões e denominadores efetivos.

Agrupar republicações, relatos do mesmo evento e versões antes do split. Nenhum
grupo atravessa calibração/teste. Congelar manifesto/hash antes de gerar predictions;
depois da inspeção do teste, qualquer tuning pertence a rodada futura com novo
holdout. Documentar possíveis vazamentos não detectáveis, inclusive exposição no
pré-treino do modelo. Corpus público não implica direito de transmitir/redistribuir.

## Referência humana e compatibilidade histórica

Reutilizar `PreparedReference`, `EvidenceSpan`, `CandidateManifest`,
`HumanAnnotation`, adjudicação e metadata suplementar do protocolo v1. Preservar
snapshot/hash, direitos vigentes, identificador externo e versão de preparação.
Nenhum texto completo, resposta ou anotação irá ao Git.

Revisores A/B deverão confirmar disponibilidade, competência para o recorte,
independência na primeira passagem, instruções comuns e acesso privado. Não há
revisor consultado ou aprovado por esta proposta. Primeiro revisar o guia e
calibrar; depois rotular sem acesso às predictions. Registrar discordâncias antes
de consenso. Adjudicação exige decisão humana identificada; `needs_review` não é
gold e não deve ser imputado como negativo. Avaliação especializada de utilidade
para vigilância fica após estabilização do guia/rubrica e obtenção de anuência.
Enquadramento institucional aplicável é decisão humana pendente, sem dispensa
inferida. Sem especialista disponível, limitar a conclusão à avaliação acadêmica
dos critérios explicitados e registrar a limitação.

S45 permite fechar submissões A/B completas, mas seu manifesto v1 não satisfaz
automaticamente o gate legado v2/v3: `agreement().calibration_gate` não pode ser
promovido a PASSED. Uma decisão prospectiva de compatibilidade é necessária antes
de alegar calibração aprovada; não renomear versões nem relaxar limiares históricos.
Guia continua NOT FROZEN; pacotes não foram distribuídos. Ver
[calibração S45](s45-calibration-readiness.md) e
[checkpoint do guia](s45-relevance-guide-checkpoint.md).

## A05 — classificação

Relevância segue `relevance-guide-v1`: ligação substantiva a AMR/uso de
antimicrobianos no recorte; One Health genérico, infecção isolada ou sigla ambígua
não bastam. Preservar negação e hipótese: relevância temática não confirma evento.
Mudança semântica exige nova versão antes da anotação, não alteração retroativa.

Referência: duas anotações independentes com trechos literais e adjudicação válida.
Comparar baseline determinística e LLM sobre o mesmo PreparedDocument integral.
Usar evaluator `relevance-evaluation-v2`: TP/FP/FN, precision, recall, F1 por classe,
macro-F1, coverage/abstenção e matriz de confusão conforme denominadores canônicos.
Abstenção é estado próprio; inválido/timeout não vira irrelevant. Divisor zero
permanece null. Erros operacionais tornam a comparação incompleta e suprimem métricas
parciais conforme o contrato. Relatar por fonte, contagens de FP/FN e análise de
erros (negação, sigla, insuficiência, domínio), sem ocultar itens difíceis.

## A06 — extração

O escopo avaliável atual é o contrato S32: `microorganism`, `antimicrobial`,
`resistance`, `one_health`, `location`, `date`; eventos `outbreak`,
`resistance_detection`, `surveillance`. Doença ou categoria nova requer decisão
de esquema futura, não inclusão silenciosa. Anotar spans no campo canônico,
tipo, argumentos/relações, local/data quando explícitos e qualificadores de negação
e incerteza (`explicit`/`not_detected`). Evento textual não é ocorrência confirmada.

Matching principal: mesmo snapshot, campo, categoria e limites exatos do span,
com pareamento um-para-um; duplicata excedente é falso positivo. Eventos exigem
tipo, span e conjunto de argumentos exigidos pela referência; contar relações
separadamente. Reportar TP/FP/FN, precision=TP/(TP+FP), recall=TP/(TP+FN),
F1=2PR/(P+R), micro e por categoria, com null para denominador indefinido.
Sobreposição e normalização podem ser análises secundárias explicitamente
separadas; não substituir o critério principal após observar resultados.

Separar literalidade (span existe e é único), sustentação semântica humana
(afirmação corresponde ao trecho), qualificadores corretos por evento pareado e
ausências indevidas. Omissão gera FN; extração sem suporte gera FP e contador
próprio. Relatar categorias sem exemplos e cobertura da referência. O RAG não
pode fornecer evidência primária para preencher o documento.

Análise principal end-to-end preserva o roteamento: A06 SKIPPED por A05 negativo
não é falha de transporte, mas pode representar perda de cobertura se a referência
esperava extração. Reportar qualidade entre execuções elegíveis e perdas por gate
separadamente. Uma análise A06 isolada com entradas adjudicadas relevantes seria
experimento separado, explicitamente autorizado, não desvio do grafo atual.

## A08 — resumo extrativo orientado por modelo

Referência humana deve listar unidades de informação essenciais, cada uma ligada
a evidências, antes de examinar o resumo do sistema. Não exigir texto único como
gold abstrativo. Seleção literal pode omitir contexto ou distorcer negação; contrato
válido não resolve essas dimensões.

Rubrica proposta de 0–2 por dimensão, ainda sujeita a revisão e freeze humano:

| Dimensão | 0 | 1 | 2 |
| --- | --- | --- | --- |
| Fidelidade/qualificadores | distorção material | ambiguidade limitada | preservação integral do que foi selecionado |
| Cobertura | nenhum fato essencial | parte dos fatos | fatos essenciais cobertos |
| Clareza | incompreensível | exige esforço/contexto | compreensível no escopo |
| Concisão | redundância prejudicial | redundância limitada | conteúdo necessário sem repetição |
| Utilidade de triagem | não ajuda | ajuda parcial | apoia triagem segundo tarefa definida |

Registrar separadamente número de afirmações não sustentadas e unidades cobertas /
unidades essenciais; se não houver unidades, N/A. Não somar dimensões em score
clínico único. Avaliadores devem ter ordem aleatória e condição experimental oculta
quando viável, com acesso ao documento para conferir suporte. Relatar distribuições,
discordância e agreement pré-consenso só após dados humanos válidos; similaridade
lexical não substitui factualidade. A08 SKIPPED por gate anterior permanece separado
de resumo inválido ou timeout. Sem evidência, encaminhar/abster conforme contrato.

## Integração, custos e reprodutibilidade

| Indicador | Denominador/regra prospectiva |
| --- | --- |
| Conclusão end-to-end | rotas legitimamente concluídas / execuções admitidas; distinguir rota curta negativa de A05→A06→A08 completa |
| Conformidade por agente | respostas contratuais válidas / respostas recebidas; também reportar válidas / tentativas para não esconder timeout |
| Falhas operacionais | execuções com falha / admitidas; bloqueios preflight separados |
| Checkpoints íntegros | checkpoints reabertos / checkpoints esperados nas etapas concluídas |
| Rastreabilidade | resultados com snapshot, proveniência, evidência e hashes válidos / resultados persistidos |
| Latência | chamada, agente e sessão; contar timeouts e fornecer N, mediana e dispersão, sem imputar sucesso |
| Tokens | usage entrada/saída uma vez por chamada; indisponível não é zero |
| Custo | compute por tempo conservador × tarifa identificada; disco/rede/outros separados; faturado somente com evidência |

Reportar N pequeno, contagens e variabilidade por documento/grupo; não alegar
significância ou poder sem plano estatístico revisado. Se forem aprovados intervalos
por reamostragem, preservar grupos de vazamento e pares nas comparações; definir
método/seed antes da análise. Sem tuning oportunista. Registrar versão do modelo,
runtime, prompt, parser, plano, grants, limites e hashes. Erros não podem desaparecer
por reexecução: tentativa adicional exige autorização/rodada própria.

## RAG e A09 — hipóteses separadas

RAG técnico: contexto recuperado, enviado, citado e validado são quatro observações
distintas. A v18 prova uma integração, não benefício causal. Experimento opcional
pareado com/sem contexto deve manter snapshots, modelo e limites; definir índice
autorizado, excluir teste/duplicatas/anotações do índice e congelar retrieval antes
das predictions. Ordem balanceada, rubricagem humana cega à condição quando
possível e mesmas regras de falha. Se o modo sem contexto não for suportado pelo
contrato, planejar adaptação separada; não manipular o grant nem contornar o parser.
Custo adicional e chamadas precisam de plano e autorização próprios.

A09: primeiro explicitar critérios de priorização e obter julgamentos humanos de
utilidade/erros críticos. Comparação pareada ou ranking pode ser proposta após
referência disponível; não fixar limiar validado aqui. Hipótese de detecção mais
rápida exigiria acompanhamento temporal comparável, timestamps de eventos e
baseline humana, fora desta amostra exploratória. Nenhum alerta, epidemiologia
populacional ou validação clínica decorre do smoke v18.

## Marcos e decisões para continuidade

| Ordem | Entrega | Responsável / gate pendente |
| --- | --- | --- |
| 1 | Revisão guia/rubrica, direitos e compatibilidade S45 | responsável/orientador; NOT FROZEN |
| 2 | Calibração A/B autorizada, referência independente | revisores reais; sem anotações geradas pelo sistema |
| 3 | Manifesto dos 30 e plano de análise congelados prospectivamente | responsável; seleção e direitos ainda não executados |
| 4 | Orçamento, plano operacional e autorizações específicas | operador/responsável; nenhuma LIVE nova autorizada |
| 5 | Predictions preservadas, reabertura e análise de erros | engenharia; métricas somente com referência elegível |
| 6 | Revisão especializada e experimentos opcionais RAG/A09 | depende de pessoas, tempo e recursos; não bloqueia relato honesto do estudo exploratório |

S50 portal/feedback permanece incremento próprio. S51/Protocolo A não foi executado;
Protocolo B continua condicional. Esta proposta não altera S19 UNRESOLVED, S24
PENDING/Ready=NO, S28 NO_ELIGIBLE_WINNER ou S30 READY_FOR_MACHINE_PASSES=NO.
Não gera anotações, agreement, métricas, gold, freeze ou promoção científica.
