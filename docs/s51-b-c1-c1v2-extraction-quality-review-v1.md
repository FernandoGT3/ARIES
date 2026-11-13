# S51-B C1-v2 — qualidade das extrações A06, contrato e campanha diagnóstica v1

Estado: `ANALYSIS_ONLY / PREREGISTRATION_SUPPLEMENT / NO_INFERENCE`. Complementa a
[análise das falhas](s51-b-c1-c1v2-failure-analysis-v1.md), feita antes dos
resultados dos ranks 5–23. Análise de 12/11/2026, só sobre saídas seladas, textos
congelados e o extrator léxico S32 rodado offline. **O S32 serve de contraste, não
de referência gold.** Nenhum resultado, contrato, código ou fingerprint foi alterado.

## 1. Extrações vazias dos ranks 1 e 3

| | Rank 1 (`s51v2-sci-014`) | Rank 3 (`s51v2e-off-006`) |
| --- | --- | --- |
| A05 | `relevant/TOPIC_AMR` | `relevant/TOPIC_AMR` |
| A06 | `SUCCEEDED`, 0 menções e 0 eventos (115 tokens) | `SUCCEEDED`, 0 menções e 0 eventos (112 tokens) |
| Conteúdo | Revisão sobre clima e parasitas veterinários; resistência anti-helmíntica e One Health | Missão do ECDC sobre AMR na Albânia |
| Menções permitidas e citáveis uma vez | "anthelmintic resistance", "One Health", "livestock", "wildlife" | "antimicrobial resistance", "One Health", "Kosovo", "North Macedonia", "Montenegro", "Serbia" |
| Repetidas no `prepared_text` (não citáveis nesse campo)¹ | "surveillance" 2×, "parasite" 4× | "Albania" 3×, "AMR" 5×, "EU" 3×, "ECDC" 2× |
| Eventos do contrato (surto, detecção de resistência, vigilância) | Nenhum evidente | Nenhum evidente (é uma missão de avaliação) |
| S32 (contraste) | 5 menções One Health genéricas | 1 menção de resistência |

**Avaliação:** os resultados vazios são **estruturalmente válidos e potencialmente
incompletos**. A ausência de eventos é compatível com os textos. A ausência de
menções merece revisão: os dois textos têm candidatas literais, únicas e
nominalmente compatíveis com as categorias. O contrato, porém, só **lista** as
categorias (`microorganism`, `antimicrobial`, `resistance`, `one_health`,
`location`, `date`), sem defini-las nem dizer quais locais ou termos One Health são
pertinentes. Por isso não se afirma que cada candidata seja um erro de extração:
isso depende da revisão Q (seção 3). No rank 3, o local principal do documento não
pode ser citado pelo `prepared_text`, onde se repete; o `normalized_title` oferece uma
ocorrência única admissível.¹ São observações sobre dois documentos, não uma
métrica. Sem resposta bruta, não se sabe se o modelo se absteve por prudência
diante da exigência de unicidade ou se não reconheceu as entidades.

¹ *Errata de 13/11/2026: a versão original desta seção afirmava, sem qualificar o
campo, que esses termos não eram citáveis e que o local principal do rank 3 não podia
ser citado. A contagem considerou só o `prepared_text`; o contrato também admite o
`normalized_title`, onde `Albania` e `AMR` ocorrem uma única vez. Ver a
[errata](s51-b-c1-c1v2-q-judge-results-v1.md#6-errata-citabilidade-pelo-título-no-a06).*

### Consolidação dos ranks 1–4

| Classe | Rank e agente |
| --- | --- |
| Estruturalmente válido | Ranks 1 e 3: A05, A06, A08; rank 4: A05 |
| Válido e potencialmente incompleto (revisão Q) | Ranks 1 e 3: A06 vazio |
| Rejeitado pelo validador | Rank 4: A06 `INVALID_LITERAL_EVIDENCE`, subcódigo indeterminado; A08 `SKIPPED` por dependência |
| Falha operacional sem envio | Rank 2: A05 `OPERATIONAL_ERROR`, `calls = 0`; A06/A08 `SKIPPED` por dependência |

## 2. Limitações do contrato A06 (`s49-explicit-source-fields-v3`)

| Regra | Efeito observado ou provável |
| --- | --- |
| Citação única por substring | Pode rejeitar menções pertinentes de entidades repetidas no campo citado (Albânia 3× no `prepared_text`, CRECC 4×, K. pneumoniae 2×), e o conceito mais central de um documento costuma ser o mais repetido. A pertinência só se confirma com referência anotada. *Errata de 13/11/2026: a unicidade vale dentro do campo, e o título pode oferecer a ocorrência única (caso de `Albania`); ver a [errata](s51-b-c1-c1v2-q-judge-results-v1.md#6-errata-citabilidade-pelo-título-no-a06)* |
| Comparação por substring, sem fronteira de palavra | Ambiguidade falsa (`CRE` dentro de `CRECC` e `CRE25`; `ECC` dentro de `CRECC`). Também aceitaria uma citação cortada no meio de uma palavra, se única |
| Rejeição integral | Uma citação inválida descarta todas as válidas e deixa o A08 em `SKIPPED` |
| Código agregado | `INVALID_EVIDENCE_SCHEMA`, `EVIDENCE_NOT_FOUND` e `EVIDENCE_AMBIGUOUS` viram um só código; o subcódigo existe na causa da exceção, mas não é registrado |
| Envelope `ensure_ascii` | Caracteres não ASCII chegam escapados (`’`); uma citação com o caractere normalizado não é encontrada |
| Prompt | Pede para não inventar e devolver vazio sem extração suportada, e exige unicidade; pode favorecer a abstenção |

O S32, base do C0, usa intervalos com fronteira de palavra e registra todas as
ocorrências. A comparação C0 × C1 de extração deve, portanto, ser feita sobre
conjuntos de (categoria, termo), nunca sobre contagens de menções.

Melhorias possíveis numa condição futura (não nesta): citação com índice de
ocorrência ou offsets verificados literalmente; comparação por fronteira de palavra;
validação por item com aceitação parcial e rejeições registradas; subcódigos
persistidos; política explícita de normalização (UTF-8 no envelope ou equivalência
declarada de apóstrofos); e instrução para citar cada conceito uma vez, na primeira
ocorrência inequívoca.

## 3. Campanha diagnóstica (após o rank 23)

**Conjunto F, falhas (pré-registrado):** todo documento com algum agente em
`OPERATIONAL_ERROR` sem envio ou em `INVALID_RESPONSE`. Execução nova com as mesmas
identidades e captura completa.

**Conjunto Q, controle de qualidade (acréscimo desta análise):** todo documento com
A05 `relevant` cujo A06 seja `SUCCEEDED`, vazio ou não, e todo A08 `SUCCEEDED`.
**Sem nova inferência:** revisão das saídas seladas contra o texto, com:

- inventário offline de menções candidatas citáveis e não citáveis (contagem de
  ocorrências);
- contraste léxico S32;
- revisão humana estruturada (omissão, menção sem suporte, categoria errada; para o
  A08, cobertura e literalidade).

Q mede qualidade semântica. Não é gold e não entra nas métricas primárias da C1-v2.

## 4. Captura de evidências no diagnóstico

Menor forma, fora do produtor: um executor diagnóstico no pacote operacional que
reutiliza **sem modificar** o fluxo por documento do runner, a requisição e o parser
da C1-v2 e o `LiveExecutor` S49, com ledger e registros próprios, separados do lote
E23. Os pontos de extensão já existem no runner (`executor_factory`,
`response_parser`, `performance_observer`). Por agente, registra:

- documento, hash do PreparedDocument e hash da requisição;
- modelo, runtime, configuração de inferência e identidade do prompt;
- resposta bruta (`Generation.final`), em armazenamento privado local;
- resultado do parser, ou o subcódigo de rejeição via `s49.diagnostics.failure()`;
- cada citação com o número de ocorrências e o intervalo;
- duração e usage.

**Reprodutibilidade:** o hash da requisição diagnóstica é comparado ao selado. No
rank 4, se o A05 diagnóstico repetir o resultado, a requisição do A06 terá o mesmo
hash `f61443a4…` e a execução será uma réplica exata da entrada, não uma
reconstrução da saída original, que não existe e não será recriada.

**Fingerprint:** o executor diagnóstico fica fora de `runner_implementation()`; o
produtor `3e823d85…` não muda.

**Governança:** `GCP_RETENTION` proíbe logs e persistência no lado remoto e exige
resultados privados. Guardar a resposta localmente é compatível, mas contraria o
desenho da C1 primária. Por isso fica restrito à campanha diagnóstica, com decisão
própria.

Opcional na execução primária, com autorização: registrar **só o subcódigo** de
rejeição, envolvendo o parser canônico no driver e propagando a mesma exceção. Isso
não muda saídas, tentativas, prompts nem o produtor.

## 5. Gatilhos de revisão humana R1–R5

Os critérios foram **definidos depois de observar os ranks 1–4** e se aplicam de
forma **prospectiva aos ranks 5–23**. Os ranks 1–4 continuam registrados como
observações históricas e ficam fora das contagens: na abertura do rank 5, todos os
numeradores e denominadores prospectivos são zero, e R1 começa sem nenhum documento
elegível. São avaliados nos resultados primários selados ao fim de cada pacote.

**Elegibilidade.** Uma tentativa conta como *executada com envio* quando o agente
terminou `SUCCEEDED` ou `INVALID_RESPONSE`. Ficam fora dos denominadores: `SKIPPED`
por dependência, `PREFLIGHT_FAILED` e `OPERATIONAL_ERROR`, que pertencem a R5.

| Gatilho | Numerador / denominador | Dispara quando |
| --- | --- | --- |
| R1 — A06 não informativo | A06 `SUCCEEDED` com ≥ 1 menção ou evento / A06 executados com envio em documentos com A05 `relevant` | denominador ≥ 8 e numerador = 0 |
| R2 — A06 rejeitado | A06 `INVALID_RESPONSE` / A06 executados com envio | denominador ≥ 6 e razão ≥ 50% |
| R3 — A05 rejeitado | A05 `INVALID_RESPONSE` / A05 executados com envio | denominador ≥ 8 e razão ≥ 25%, ou 2 documentos consecutivos |
| R4 — A08 rejeitado | A08 `INVALID_RESPONSE` / A08 executados com envio | denominador ≥ 4 e razão ≥ 50% |
| R5 — operacional | Tentativa consumida sem envio (`OPERATIONAL_ERROR` com `calls` não incrementado) | ≥ 1 ocorrência |

**Efeito.** Um gatilho só abre uma revisão humana antes do pacote seguinte. Não
altera o produtor, não reprocessa, não encerra a campanha e não autoriza mudar
prompt, parser, validador ou retry. A revisão decide, por registro próprio, entre:

- concluir a C1-v2 **sem mudança**, recomendado se A05 e A08 continuarem
  informativos, porque a falha é ela própria um resultado;
- encerrar a C1-v2 no rank corrente e abrir uma condição versionada.

Primeiro disparo: R4, ao fim do pacote `r8-r15-v1`
([revisão R4](s51-b-c1-c1v2-r4-review-v1.md)). Segundo disparo: R2, ao fim do pacote
`r16-r23-v2`, o último ([revisão R2](s51-b-c1-c1v2-r2-review-v1.md)).

Para contexto, sem entrar nas contagens: nos ranks 1–4, o A06 foi executado com
envio em 3 documentos relevantes, com 0 válidos não vazios e 1 `INVALID_RESPONSE`.

## 6. Recomendações

1. **Ranks 1 e 3:** sucesso estrutural, potencialmente incompletos; não tratá-los
   como extrações satisfatórias antes da revisão Q.
2. **Validador A06:** fiel ao contrato e seguro contra evidência inventada, mas
   cientificamente restritivo: pode rejeitar ou desencorajar menções pertinentes de entidades
   repetidas e tem ambiguidade falsa por substring. Adequado para auditar
   literalidade, inadequado como único critério de qualidade da extração.
3. **Diagnóstico:** conjunto F (pré-registrado) com execução nova e captura completa;
   conjunto Q sem inferência, por revisão das saídas seladas.
4. **Captura:** viável fora do produtor; a resposta bruta só no diagnóstico, com
   decisão de retenção; subcódigo opcional na primária.
5. **Condição futura:** decidir depois de F e Q. Se a incompletude ou a rejeição forem
   sistemáticas (R1 ou R2), uma condição versionada só para A06/A08 é justificável,
   comparada à C1-v2 e ao C0 sobre o mesmo E23.
6. **Continuidade:** seguir os ranks 5–23 pelo A2, sem mudança científica, aplicando
   R1–R5 ao fim de cada pacote.
