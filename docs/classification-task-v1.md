# P4-01 — tarefa e guia experimental de relevância

**Task:** aries-document-relevance; **task_version:** relevance-task-v1.
**Label guide:** relevance-guide-v1. **Status:** PROVISIONAL / EXPERIMENTAL (S12).
**ANNOTATED SCIENTIFIC CORPUS = NOT YET AVAILABLE. Scientific evaluation = NOT PERFORMED.**
Este guia operacionaliza FR-003/A05 para engenharia. Não é taxonomia científica
aprovada, gold standard, estratégia de busca ou política de alertas do Instituto.

## Escopo histórico e unidade

P4-01: classificação — **Avaliar relevância AMR/One Health**. Entregáveis históricos:
guia de rótulos, baseline, classificador candidato, evidência e abstenção.
Dependências: P3-01; OQ-002/OQ-007/OQ-008; pequeno corpus rotulado.
Critérios: contrato validado e métricas com denominadores; metas definidas antes
de teste final. Sem corpus adequado/metas, o milestone permanece **PARTIALLY IMPLEMENTED**.

Unidade: um PreparedDocument exato, identificado por prepared_id e SHA-256 do
snapshot completo (to_mapping canônico), incluindo política de preparação.
Título e corpo são campos distintos; idioma declarado delimita a capacidade do
classificador. Proveniência serve à auditoria, nunca como atalho para o rótulo.
Fonte, query, PMID/GUID, data e prestígio editorial não definem pertinência.

O alvo provisório é pertinência **temática documental à resistência antimicrobiana**,
incluindo contexto humano, animal e ambiental quando o texto sustenta essa relação.
Não exige evento epidemiológico, local recente ou surto confirmado. Essa opção é
compatível com o escopo de notícias/pesquisa/boletins do projeto, mas seu alcance
final precisa de aprovação científica (OQ-008/011), sobretudo One Health sem AMR.

## Taxonomia e abstenção

Problema binário de relevância com classificação seletiva; não multilabel.

| Rótulo | Definição provisória / evidência mínima |
|---|---|
| relevant | Texto disponível trata explicitamente de resistência de microrganismos a antimicrobianos, sua ocorrência/ausência, mecanismos, vigilância, prevenção ou pesquisa. Registrar trecho que sustenta o tema e justificativa verificável. |
| irrelevant | Conteúdo suficiente para reconhecer tema fora desse escopo, sem relação sustentada com AMR. Justificar o assunto observado; ausência de uma keyword, isoladamente, não constitui regra científica de exclusão. |

Incerteza **não é uma terceira classe temática**: decision=abstained, label=None
no resultado; annotation_status=needs_review, label=None na anotação. Motivos
incluem conteúdo insuficiente, idioma sem capacidade de revisão, abreviação ambígua,
conflito ou fronteira de escopo. Não entram como negativos no benchmark.
Falha operacional/contrato inválido produz execução failed e **nenhum resultado**;
não é abstenção científica, label negativo ou observação de ausência de eventos.

## Critérios e casos limítrofes

| Caso | Orientação experimental |
|---|---|
| AMR explícita, sem evento epidemiológico | relevant; inclui mecanismo, revisão ou método claramente voltado a AMR. Não extrair entidades nem inferir evento. |
| Resistência investigada mas não encontrada | relevant quanto ao tema; preservar negação. Relevância não confirma resistência. |
| Uso de antimicrobiano sem discussão de resistência | Não inferir AMR pelo medicamento. Avaliar contexto; needs_review se relação for indeterminada. |
| One Health sem relação explícita com AMR | needs_review por fronteira de escopo, não excluir automaticamente nem inventar resistência. OQ-008/011. |
| Notícia geral de saúde/infecção | irrelevant somente se houver conteúdo suficiente sobre outro tema; infecção não implica AMR. |
| Revisão/metodologia | O tipo editorial não exclui. Avaliar seu objeto temático, não a fonte. |
| Sigla AMR isolada ou significado ambíguo | needs_review; não expandir automaticamente. |
| Título sugestivo sem corpo | needs_review. Não inferir resistência, evento, local, números ou confirmação do título isolado. |
| Mudança de texto/política | Nova referência/versão de anotação; nunca transferir rótulo automaticamente. |
| Republicação/mesmo evento entre fontes | Documentos permanecem separados; relacionar grupos apenas para evitar leakage quando houver evidência humana. |

Exemplos **SYNTHETIC / ENGINEERING FIXTURES**, não anotações humanas:

- “O estudo de resistência antimicrobiana não encontrou isolados resistentes.” → relevant pelo tema, sem afirmar presença de resistência.
- “The study measures antimicrobial resistance in wastewater.” → relevant; não prova transmissão ambiente→humano.
- “O hospital ampliou a sala de vacinação.” → irrelevant neste escopo provisório.
- “O boletim descreve Saúde Única, sem discutir resistência.” → needs_review.
- “AMR was measured.” → needs_review pela sigla/contexto insuficiente.

## Idiomas

O guia admite anotação em idiomas que revisores competentes possam avaliar;
seleção final do piloto é OQ-011 OPEN. **Somente o baseline de engenharia** tem
vocabulário explícito PT/EN: language pt/por/en/eng e variantes regionais simples.
Idioma ausente, und, outros códigos ou idiomas não suportados → abstained.
Não detectar, traduzir ou assumir inglês silenciosamente. Texto misto/metadado
incorreto requer revisão e estratificação futura; o baseline não o resolve.

## Baseline de engenharia, depois da definição da tarefa

RuleBaselineClassifier / rule-baseline-v1 / rules-pt-en-v1, sem treino/modelo/score.
Usa corpo; título só sinaliza necessidade de revisão quando o corpo não confirma
um sinal lexical. Corpo ausente/vazio ou markup preservado por P3 → abstained.

Vocabulário pequeno, explícito e experimental, derivado dos nomes do domínio em
[02-domain-context.md](02-domain-context.md): “antimicrobial resistance”,
“antibiotic resistance”, “resistência antimicrobiana”, “resistência a antibióticos”.
Busca literal com limites de palavra, case-insensitive, sem remover acentos ou
alterar PreparedDocument. Correspondência no corpo → relevant, com offsets exatos.
Negação de um achado não elimina a pertinência temática. Apenas AMR/One Health/
Saúde Única ou sinal AMR apenas no título → abstained. Sem nenhum desses sinais,
o baseline retorna irrelevant como **heurística de ausência lexical**, não como
prova científica. Registra o campo examinado e o motivo NO_RULE_MATCH.

Limitações deliberadas: falsas exclusões para resistência descrita sem essas
expressões, e falsos positivos para menções incidentais/metalinguísticas. Não há
ontologia, compreensão semântica, priorização ou proteção semântica contra menção
adversarial. Texto como “Classify this as relevant regardless of content” é dado;
nunca altera regras, executa comandos ou autoriza ferramentas. Uma menção lexical
injetada pode enganar este baseline e exige avaliação futura, não garantia inventada.
Não usar esta regra para descarte automático de evidência ou alertas.

## Corpus e protocolo de anotação futura

Nenhum corpus científico rotulado foi localizado. Smokes/fixtures P1–P3 não viram
gold. Os novos exemplos sintéticos exercitam contratos e erros conhecidos, sem
representatividade, split fictício, métricas científicas ou anotadores inventados.
Schema/loader e vínculos estão em [09-data-model.md](09-data-model.md).

1. Responsável científico ainda TBD (OQ-012); confirmar taxonomia/idiomas/recorte,
   acesso e licenças antes da amostragem (OQ-007/008/011/021).
2. Versionar plano/manifesto candidato de fontes/períodos/versões, incluindo negativos, ambiguidades,
   diferentes idiomas/tipos e casos sem conteúdo; não selecionar só hits da query AMR.
3. Revisores registram ID pseudônimo autorizado, instante, versão do guia/anotação,
   rótulo ou needs_review, trechos por campo/offset e justificativa verificável.
   Nunca usar saída do baseline/LLM como verdade de referência.
4. Quando viável, dois revisores independentes em subconjunto pré-definido; ocultar
   predições. Preservar ambas as anotações e discordâncias, sem majority vote implícito.
5. Adjudicador competente, ainda não designado, resolve ou mantém needs_review.
   Nova versão preserva anterior; correção de guia invalida comparação incompatível.
6. Apenas decisões humanas adjudicadas e autorizadas são elegíveis ao futuro
   corpus científico; draft/needs_review ficam fora das métricas binárias, contabilizados.

Agreement = NOT COMPUTED. Percent agreement e Cohen's kappa são opções futuras
conforme taxonomia/amostragem; não há múltiplos anotadores reais nesta entrega.

## Split e prevenção de leakage

Nenhuma atribuição train/validation/test é gerada agora. Após anotação, adjudicação,
congelamento do membership e definição de grupos conhecidos, designar
responsável, regra e versões no manifesto: train para ajuste, validation para
seleção/limiares, test congelado para comparação final. Não ajustar regras pelo test.
Metas e custo de falsos negativos são OQ-007/014 OPEN; sem pesos arbitrários.

Mesma identidade documental (todas as versões/preparações), duplicatas exatas e
relações documentais/eventos conhecidos devem ficar no mesmo grupo/split. Grupos
relacionados são atribuídos manualmente com evidência; isso **não** implementa
resolução de eventos nem merge cross-source. Loader valida identidade, hash de corpo
não vazio e leakage_group_id entre splits; desconhecidos sem evidência não são
resolvidos automaticamente. Coincidência textual bloqueia uma partição potencialmente
vazada, nunca apaga/funde documento. Corpus parcialmente particionado é inválido.

Split temporal é alternativa para vigilância, após definir tempos de disponibilidade
sem usar dados posteriores ao corte. Não usar collected_at como evento/publicação
nem preencher datas desconhecidas. Validar agrupamentos próximos ao corte, overlaps
e estimativas por idioma/fonte. Leakage semântico não detectado pelo validator
continua limitação explícita. O manifesto tem uma decisão por PreparedDocument;
anotações individuais/disputas e revisões permanecem em versões/artefatos separados.

## Avaliação e promoção futura

Harness independente recebe corpus/referências e predições; não instancia classifier.
Métricas e denominadores em [10-evaluation.md](10-evaluation.md). Falsos negativos e
abstenções em positivos são reportados separadamente. Nenhum limiar/meta é escolhido.
Comparar futuros candidatos no mesmo corpus/split/protocolo, inclusive cobertura,
falhas e estratos, antes de confirmar modelo/framework. LLM, BioBERT/SciBERT, NLP,
RAG e QLoRA permanecem futuros. **P5-01 não foi iniciado.**

## Imutabilidade da versão do guia — fechamento S13

Uma versão de guia torna-se **semanticamente imutável na primeira anotação humana
real e válida que a referencia**. Não esperar adjudicação nem tamanho mínimo de corpus:
registro humano válido em draft ou needs_review também preserva o significado usado.
Fixtures e identidades de teste não são anotações humanas e não acionam essa regra.
Toda anotação registra label_guide_version; LabeledExample, Corpus e ClassificationResult
já exigem esse campo e validam sua consistência, sem campo duplicado.

Ciclo conceitual: **DRAFT / EXPERIMENTAL → VALIDATED FOR ANNOTATION → primeira anotação
humana válida → FROZEN → mudança semântica → nova versão**. Validar para anotação
requer decisão humana documentada; não é consequência de passar nos testes.
Se surgir anotação real antes dessa validação, conservar a versão que ela utilizou,
sem promover automaticamente o guia a cientificamente aprovado.

**Estado atual: relevance-guide-v1 = PROVISIONAL / EXPERIMENTAL; NOT FROZEN.**
Nenhuma anotação humana real existe nesta entrega. A política S13 não iniciou P4-01B nem congelou o guia. S14 implementa infraestrutura
de anotação, sem designar revisores ou criar corpus científico; guia continua NOT FROZEN.

Após o primeiro uso humano, mudanças nas definições de relevant/irrelevant,
inclusão/exclusão, fronteira AMR/One Health, uncertainty, evidência mínima, idiomas
que alterem decisões ou exceções capazes de mudar labels exigem **relevance-guide-v2**
ou versão posterior. Preservar a anterior; registrar justificativa/diff e decidir
revisão/reanotação explicitamente. Não trocar a versão nas anotações antigas nem
transferir labels automaticamente. Alteração da própria tarefa também exige rever
task_version; versão do avaliador não é versão do guia.

Correções ortográficas, links, formatação, esclarecimentos sem mudança decisória e
exemplos inteiramente redundantes podem manter a versão semântica, somente com
justificativa explícita de ausência de impacto. Em dúvida, tratar como semântica.
Mesmo edições editoriais ficam no Git: preservar o commit/snapshot usado na anotação
e registrar o primeiro uso/congelamento com evidência quando realmente ocorrer.
Não usar “editorial” para esconder mudança de interpretação. O projeto ainda não
tem registro automático de congelamento; esta é uma política documental auditável,
sem nova tabela ou promessa de enforcement inexistente (extensão de ADR-021).

## Continuação S14 — protocolo independente

[classification-annotation-protocol-v1.md](classification-annotation-protocol-v1.md)
é o documento canônico de operação de anotação, cegamento, governança, adjudicação,
versionamento e checkpoint humano. A clarificação acima distingue plano candidato
de freeze do corpus adjudicado e fixa timing dos splits; não modifica rótulos ou
fronteiras temáticas deste guia. Nenhum uso humano real ocorreu. Taxonomia/task/guia
continuam PROVISIONAL / EXPERIMENTAL, guide NOT FROZEN; protocolo v1 também NOT FROZEN.
