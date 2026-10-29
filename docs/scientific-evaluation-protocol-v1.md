# Protocolo prospectivo de avaliação científica — v1

Complemento prospectivo após o smoke LIVE S49 v18:
[amostra, anotação e avaliação integrada](scientific-evaluation-post-v18-proposal.md).
Não altera os contratos abaixo nem concede autorização de execução ou freeze.
O complemento distingue Protocolo A exploratório independente e Protocolo B
confirmatório condicional; apenas B reutiliza obrigatoriamente toda a governança
de dupla anotação/adjudicação descrita neste documento.

**PREPARED / VERIFIED OFFLINE; DATASET, ANNOTATION AND SCIENTIFIC EVALUATION NOT
PERFORMED.** Este protocolo organiza o próximo estágio do TCC sem transformar o
piloto S41 ou fixtures sintéticas em referência científica.

## Objetivo e perguntas

O estudo deve medir separadamente: triagem de relevância AMR/One Health; extração
de entidades/eventos; fidelidade e cobertura do resumo; utilidade da prioridade;
e comportamento operacional. O primeiro estudo quantitativo executável será a
classificação, porque já possui contrato S12 e evaluator determinístico v2.

Perguntas principais:

1. O classificador identifica documentos relevantes sem omitir sinais importantes?
2. A abstenção encaminha incerteza sem virar classe negativa?
3. Entidades, eventos e evidências correspondem literalmente ao snapshot?
4. Resumos permanecem suportados e cobrem informações essenciais?
5. A prioridade ajuda a triagem humana segundo critérios definidos previamente?

## Artefatos canônicos e metadata suplementar

Não há novo contrato de rótulo. Reutilizar:

- `CandidateManifest`, `HumanAnnotation`, `Adjudication` e
  `ConsensusAdjudication` do protocolo de anotação;
- `PreparedReference`, `EvidenceSpan`, `Corpus` e `LabeledExample`;
- `relevance-evaluation-v2` e o gate
  `scientific-classification-evaluation-gate-v1`;
- RightsRecord, grupos de vazamento, versões e splits já definidos.

O schema
[`scientific-evaluation-metadata-v1`](../config/scientific-evaluation-metadata-v1.schema.json)
é suplementar: referencia IDs de anotações/adjudicação, fonte, direitos, grupo,
split, dimensões One Health e revisão de entidades/eventos. Ele deliberadamente não
duplica o label, rationale ou evidência da classificação canônica. Texto integral
e artefatos privados continuam fora do Git.

Estados permitidos: `unlabeled`, `draft`, `needs_review`, `adjudicated`. Sem
adjudicação válida, a referência permanece não resolvida. As três respostas S41
são predictions experimentais e nunca preenchem esses campos.

## Seleção, direitos e prevenção de vazamento

O estudo científico deve usar documentos reais autorizados das fontes e janela já
definidas em S15, sujeitos a RightsRecord vigente e a um manifesto congelado antes
da avaliação. O conjunto de calibração S21/S22 não vira teste independente por
default. O desenho principal e seu N continuam condicionados aos checkpoints
humanos S24/S25 e ao guia ainda não congelado.

Antes do split, agrupar:

- versões do mesmo documento e identificadores externos equivalentes;
- texto preparado idêntico;
- notícias derivadas/publicações sobre o mesmo relato quando reconhecidas;
- `leakage_group_id` curado.

Um grupo não pode cruzar train/validation/test. Mudança em documento, preparação,
direitos, grupo ou protocolo exige nova versão e hash. Fixtures sintéticas servem
somente a smoke tests.

## Anotação humana

Aplicar o guia `relevance-guide-v1` e o protocolo `relevance-annotation-v1`:

1. **Relevância:** ligação substantiva a AMR dentro do recorte; One Health genérico
   ou doença infecciosa sem resistência não é positivo automático.
2. **Evidência AMR:** trecho literal que sustenta a decisão, preservando negação e
   incerteza.
3. **Saúde Única:** marcar dimensões humana, animal e ambiental somente quando o
   texto as sustentar; ausência de dimensão não altera por si só relevância AMR.
4. **Entidades:** patógeno, doença, local, data, antimicrobiano e mecanismo, com
   span literal e valor normalizado opcional.
5. **Eventos:** tipo e trecho verificável; não inferir relação por mera coocorrência.
6. **Incerteza:** usar `needs_review`; não forçar label, entidade ou evento.

As revisões A/B independentes, agreement pré-consenso e adjudicação seguem S15.
O responsável e o orientador podem executar o estágio inicial previsto; eventual
especialista externo requer versão/governança própria. Nenhuma participação é
presumida por este documento.

## Métricas pré-especificadas

### Classificação

Usar `relevance-evaluation-v2`: matriz gold relevant/irrelevant × predicted
relevant/irrelevant/abstained; precision, recall incluindo abstenções, F1 por
classe, macro-F1, coverage, taxa de abstenção, respostas inválidas e erros
operacionais. Denominador zero permanece `null`. Erro operacional torna a
comparação incompleta e suprime métricas parciais.

O gate `evaluate_reference()` retorna:

- `NOT_EVALUATED` sem referência resolvida ou com erros operacionais;
- `ENGINEERING_ONLY` para referência sintética;
- `REFERENCE_EVALUATED` para corpus humano válido, ainda com
  `publication_claim_allowed=false` até os demais gates do estudo.

### Extração

Pré-especificar matching antes do uso: identidade por snapshot/categoria e span
exato como análise principal; sobreposição e normalização podem ser análises
secundárias separadas. Relatar precision/recall/F1 micro e por tipo, além de taxa
de evidência literal válida. Eventos exigem tipo e argumentos definidos pelo
protocolo, sem dar crédito a relações não anotadas.

### Sumarização

Rubrica humana ordinal previamente congelada para: fidelidade factual, suporte por
evidência, cobertura de fatos essenciais, preservação de negação/incerteza e
utilidade de triagem. Reportar distribuição por item/revisor e agreement; não usar
similaridade lexical isolada como factualidade.

### Priorização

Comparar decisão com critérios de risco congelados e julgamento de utilidade para
triagem. Reportar concordância por nível e erros críticos. A política S34 atual é
conservadora e ainda não demonstra validade epidemiológica.

### Operação

Latência por chamada e workflow, tokens de entrada/saída, conclusão, abstenção,
resposta inválida, erro, tempo de readiness observado e custo quando comprovado.
Não atribuir o envelope inteiro a carregamento. Custo estimado e faturado são
campos distintos.

## Comparações de modelos

Comparar modelos somente sobre snapshots, prompt/tarefa, parser, limites e splits
idênticos, com versões e hashes preservados. `gpt-oss-20b` permanece o modelo do
piloto. BioBERT/SciBERT são candidatos futuros para tarefas compatíveis, como
representação ou classificação biomédica; não são substitutos automáticos de um
modelo gerativo nem podem ser declarados equivalentes sem adapter e protocolo
próprios. Baseline, LLM e RAG devem conservar proveniências distintas.

## Gate de execução e aceitação

Antes de calcular métricas científicas:

- corpus real permitido, versionado e congelado;
- guia/protocolo congelados para a rodada;
- revisões concluídas, agreement registrado e referências adjudicadas;
- grupos/splits e versão fixados antes das predictions de teste;
- software/modelo/configuração/prompt/parser identificados;
- predictions completas, erros explícitos e reabertura independente;
- análise definida antes de inspecionar resultados.

Enquanto qualquer item faltar, registrar `NOT_EVALUATED` ou estado específico, sem
zero artificial. O piloto S41 permanece apenas evidência operacional/contratual.

## Próxima execução recomendada

1. Revisar e congelar o guia para calibração sob checkpoint humano.
2. Executar a rodada A/B dos 60 itens já selecionados e autorizados, sem expor
   predictions aos revisores.
3. Calcular agreement pré-consenso e adjudicar, preservando pendências.
4. Decidir prospectivamente a composição e splits do corpus principal.
5. Executar evaluator somente sobre referências resolvidas e registrar limites.

Nenhuma dessas etapas foi executada neste incremento.
