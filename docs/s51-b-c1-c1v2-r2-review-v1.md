# S51-B C1-v2 — revisão humana do gatilho R2 (A06) v1

Estado: `R2_TRIGGERED / C1V2_PRIMARY_COMPLETE / DECISION_A_RECORDED / ANALYSIS_ONLY / NO_INFERENCE`.
Decisão registrada em 13/11/2026: encerrar a C1-v2 sem mudança
([seção 9](#9-registro-da-decisão)); encerramento consolidado no
[fechamento da C1-v2](s51-b-c1-c1v2-closure-v1.md).
Dossiê da revisão aberta pelo gatilho R2 ao fim do pacote `r16-r23-v2`
([registro](s51-b-c1-pack-pilot-ranks3-5-v1.md#pacote-r16-r23-v2-1213112026)), o
último da C1-v2. Análise de 13/11/2026, feita só sobre checkpoints selados,
documentos congelados do E23, código do produtor e o extrator léxico S32 rodado
offline. **O S32 serve de contraste, não de referência gold.** Nenhum resultado,
contrato, prompt, parser ou fingerprint foi alterado.

## 1. Gatilho

R2 ([definição](s51-b-c1-c1v2-extraction-quality-review-v1.md#5-gatilhos-de-revisão-humana-r1r5)):
A06 `INVALID_RESPONSE` sobre A06 executados com envio, com denominador ≥ 6 e razão
≥ 50%. Nos ranks 5–23: **5/10 (50%)**, nos ranks 10, 20, 21, 22 e 23. Os ranks
20–23 são quatro rejeições consecutivas.

Contagem final dos demais gatilhos nos ranks 5–23:

| Gatilho | Resultado | Estado |
| --- | --- | --- |
| R1 — A06 não informativo | 1/10 (só o rank 6, com 1 menção) | Não dispara (exige numerador 0) |
| R3 — A05 rejeitado | 0/19 | Não dispara |
| R4 — A08 rejeitado | 5/5, sem novos envios depois do rank 15 | Disparado e revisado ([revisão R4](s51-b-c1-c1v2-r4-review-v1.md), decisão A) |
| R5 — operacional | 0 | Não dispara |

O aborto do slot 8 do pacote `r16-r23-v2` (falha de SSH antes do claim da sessão
S51) não consumiu tentativa e, por isso, não entra no R5.

**Particularidade deste disparo:** ocorreu ao fim do último pacote. Não há pacote
seguinte a liberar ou bloquear. A revisão decide como registrar o encerramento da
C1-v2 e a sequência posterior. O R2 não altera o produtor, não reprocessa e não
autoriza retry nem mudança de prompt, parser ou validador.

## 2. Evidência por documento

Todos os A06 executados com envio, isto é, todos os documentos com A05 `relevant`
cujo A06 não foi `SKIPPED`. Os ranks 1–4 são históricos e ficam fora das contagens.
O ledger não registra usage das tentativas rejeitadas, só o prompt e a duração.

| Rank | Documento | Estrato | A06 | Menções / eventos | Prompt | Saída | Duração |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | `s51v2-sci-014` | SCIENTIFIC | `SUCCEEDED` | 0 / 0 | 1.465 | 115 | 80,5 s |
| 3 | `s51v2e-off-006` | OFFICIAL | `SUCCEEDED` | 0 / 0 | 1.334 | 112 | 50,5 s |
| 4 | `s51v2-off-007` | OFFICIAL | `INVALID_LITERAL_EVIDENCE` | — | 1.645 | — | 98,7 s |
| 6 | `s51v2-off-011` | OFFICIAL | `SUCCEEDED` | 1 / 0 | 1.403 | 205 | 59,3 s |
| 8 | `s51v2e-off-013` | OFFICIAL | `SUCCEEDED` | 0 / 0 | 1.469 | 111 | 59,2 s |
| 10 | `s51v2e-sci-004` | SCIENTIFIC | `INVALID_JSON_RESPONSE` | — | 1.676 | — | 120,2 s |
| 11 | `s51v2e-off-014` | OFFICIAL | `SUCCEEDED` | 0 / 0 | 1.446 | 112 | 55,2 s |
| 12 | `s51v2-off-005` | OFFICIAL | `SUCCEEDED` | 0 / 0 | 1.381 | 115 | 54,5 s |
| 15 | `s51v2e-sci-007` | SCIENTIFIC | `SUCCEEDED` | 0 / 0 | 1.642 | 111 | 61,1 s |
| 20 | `s51v2e-sci-005` | SCIENTIFIC | `extraction: relação sem evidência local` | — | 1.458 | — | 83,0 s |
| 21 | `s51v2e-sci-008` | SCIENTIFIC | `INVALID_LITERAL_EVIDENCE` | — | 1.697 | — | 100,0 s |
| 22 | `s51v2e-sci-011` | SCIENTIFIC | `extraction: relação sem evidência local` | — | 1.734 | — | 94,6 s |
| 23 | `s51v2e-sci-003` | SCIENTIFIC | `INVALID_LITERAL_EVIDENCE` | — | 1.654 | — | 117,2 s |

Na C1-v2 inteira, o A06 tem 7 válidos em 13 envios. Só um deles não é vazio (rank 6,
1 menção) e nenhum traz evento. Pela dependência, todos os A08 dos documentos com A06
rejeitado ficaram `SKIPPED`.

## 3. Mecanismo dos três motivos (código do produtor)

O parser do A06 (`s43_m.agents.parse`, chamado pelo S49) rejeita a resposta inteira
na primeira violação, nesta ordem: JSON, chaves de cada objeto, localização literal
de cada menção, localização literal de cada evento, índices e qualificadores, e por
fim `ExtractionResult.validate()`.

| Motivo selado | Onde nasce | O que significa |
| --- | --- | --- |
| `INVALID_JSON_RESPONSE` | Decodificação da resposta | A resposta não é JSON válido: texto adicional, JSON truncado ou malformado. Sem usage, não se sabe se a saída atingiu o limite de 1.024 tokens |
| `INVALID_LITERAL_EVIDENCE` | `span()` → localizador S37-v2 | Uma citação de menção ou evento não foi encontrada, aparece mais de uma vez no campo ou tem campo/citação inválidos. O subcódigo não é persistido |
| `extraction: relação sem evidência local` | `ExtractionResult.validate()` em `aries.extraction.contracts` | Um evento liga, por `mention_indices`, uma menção cujo intervalo não está dentro do intervalo do próprio evento, no mesmo campo |

O terceiro motivo é novo na C1-v2 e tem uma implicação importante. Como o validador
só chega a ele depois de localizar todas as citações, nos ranks 20 e 22 **todas as
citações de menções e eventos eram literais e únicas**, o JSON e as chaves estavam
corretos, as categorias e os tipos de evento eram válidos e os qualificadores
passaram na checagem. A resposta falhou na ligação entre um evento e pelo menos uma
menção. São as únicas respostas A06 da C1-v2 com evento de que há evidência
indireta, e ambas foram rejeitadas inteiras.

## 4. Padrões observados (sem inferência causal)

- **Duração:** os A06 válidos levaram 50–81 s, e os vazios produziram 111–115 tokens
  de saída. Os rejeitados levaram 83–120 s. Isso é compatível com respostas mais
  longas, isto é, com tentativas reais de extração, mas a usage não está registrada.
- **Padrão vazio ou rejeitado:** nenhuma resposta A06 com mais de uma menção passou
  pelo validador na C1-v2. O modelo ou se abstém e passa, ou tenta extrair e é
  rejeitado.
- **Estrato:** nos ranks 5–23, os documentos SCIENTIFIC tiveram 5 rejeições em 6
  envios e os OFFICIAL tiveram 0 em 4. A associação está confundida com a ordem (os
  ranks 20–23 são quatro SCIENTIFIC consecutivos). O tamanho do texto não separa os
  grupos: os SCIENTIFIC rejeitados têm de 1.150 a 2.487 caracteres, e os OFFICIAL
  válidos, de 1.096 a 1.704. Com 10 observações, não sustenta conclusão.
- **NEWS:** os três documentos NEWS (ranks 7, 17 e 19) foram classificados como
  irrelevantes pelo A05, então o A06 nunca foi executado nesse estrato.

## 5. Viabilidade lexical (contraste S32)

Para cada documento relevante, os termos do vocabulário S32 encontrados no
`prepared_text` congelado foram contados como substring exata, a mesma semântica do
localizador, sem fronteira de palavra. "Único" significa ocorrência única no campo;
só esses termos são citáveis como menção. *Errata de 13/11/2026: a contagem considerou
só o `prepared_text`; um termo repetido no texto pode ser citável pelo
`normalized_title`. A restrição continua válida para a ligação de eventos. Ver a
[errata](s51-b-c1-c1v2-q-judge-results-v1.md#6-errata-citabilidade-pelo-título-no-a06).*

| Rank | Termos únicos | Termos repetidos (ocorrências) | Frases com termo único / total |
| --- | --- | --- | --- |
| 4 | 5 | `K. pneumoniae` 2, `carbapenem-resistant` 5 | 4 / 8 |
| 6 | 2 | `antibiotic` 2 | 2 / 9 |
| 8 | 4 | `animal` 3, `antibiotics` 2, `antibiotic` 3 | 4 / 8 |
| 10 | 5 | `Brazil` 2, `K. pneumoniae` 4, `colistin` 2 | 4 / 15 |
| 11 | 2 | — | 1 / 9 |
| 12 | 3 | — | 3 / 6 |
| 15 | 2 | — | 2 / 17 |
| 20 | 2 | `animals` 5, `human` 5, `humans` 2 | 1 / 6 |
| 21 | 4 | `antibiotic` 4, `human` 3, `antibiotics` 2, `livestock` 2 | 4 / 16 |
| 22 | 2 | `carbapenem` 5, `carbapenem resistance` 2 | 2 / 13 |
| 23 | 3 | `carbapenem` 3, `colistin` 2 | 2 / 6 |

Os documentos rejeitados por literalidade (4, 21 e 23) têm termos centrais
repetidos, compatíveis com a hipótese de unicidade já levantada na
[revisão de qualidade](s51-b-c1-c1v2-extraction-quality-review-v1.md#2-limitações-do-contrato-a06-s49-explicit-source-fields-v3).
O contraste léxico não diz quais termos o modelo citou.

**Tensão entre regras.** Uma menção ligada a um evento precisa satisfazer duas
regras ao mesmo tempo: ser única no campo inteiro e estar dentro da cláusula do
evento. Portanto, um evento só pode ligar menções cuja **única** ocorrência no
documento esteja nessa cláusula. Um termo que aparece também em outra frase não pode
ser citado. Um termo único que está em outra frase não pode ser ligado. No rank 20,
só 1 das 6 frases contém um termo único do vocabulário S32. No rank 22, são 2 de 13.
Essa conjunção restringe muito os eventos possíveis exatamente nos textos que
descrevem achados, nos quais o organismo e a resistência costumam ser repetidos.

## 6. Prompt e validador

Ao contrário do A08 ([revisão R4, seção 5](s51-b-c1-c1v2-r4-review-v1.md#5-assimetria-entre-prompt-e-validador)),
o prompt do A06 declara as regras que o validador aplica:

| Exigência do validador | Está no prompt do A06? |
| --- | --- |
| Campo canônico e citação literal não vazia | Sim |
| Citação com uma única ocorrência no campo | Sim, explicitamente (`EXTRACTION_INSTRUCTION`) |
| Evento como cláusula literal completa | Sim |
| Menções do evento contidas na cláusula do evento | Sim ("every mention_indices entry must refer to a mention contained within that same clause") |
| A menção ligada precisa ser a **única** ocorrência e estar na cláusula (a conjunção) | Não de forma explícita: cada regra é dita separadamente |
| Rejeição integral se um item falhar | Não |
| Texto em JSON `ensure_ascii` | Não há política declarada de normalização |

A rejeição do A06 não se explica, portanto, por instrução ausente. É mais provável
que reflita a dificuldade de cumprir regras conjuntas e restritivas, somada à
rejeição integral, que descarta as partes válidas da resposta.

## 7. Hipóteses e limites

Sem resposta bruta, o mecanismo de cada caso não é comprovável. Hipóteses
plausíveis, sem ordem firme:

1. **Unicidade** (ranks 4, 21 e 23): citação de termo repetido no campo (por exemplo,
   `carbapenem` 3× ou `colistin` 2× no rank 23). Outras causas possíveis: paráfrase,
   normalização de caractere ou campo inválido.
2. **Ligação** (ranks 20 e 22): menção correta, mas cuja ocorrência única está fora da
   cláusula do evento, ou índice que aponta para a menção errada.
3. **JSON** (rank 10): resposta longa truncada pelo limite de saída, ou texto fora do
   JSON. A maior duração de A06 observada (120,2 s) é compatível com a primeira, mas
   não a comprova.

Nenhum dado aponta para conteúdo inventado: nos ranks 20 e 22, todas as citações
eram literais. A causa só se resolve com o conjunto F do diagnóstico, que
capturaria resposta, subcódigo e intervalo por citação.

## 8. Consequências para a C1-v2

| Agente | Ranks 1–23 | Ranks 5–23 (prospectivos) |
| --- | --- | --- |
| A05 | 22 válidos (13 relevantes, 9 irrelevantes, 0 abstenções) e 1 `OPERATIONAL_ERROR` sem envio (rank 2) | 19/19 válidos |
| A06 | 7 válidos em 13 envios; 1 não vazio; 0 eventos | 5 válidos em 10 envios; 1 não vazio |
| A08 | 2 válidos em 7 envios; 6 `SKIPPED` por A06 rejeitado | 0 válidos em 5 envios; 5 `SKIPPED` por A06 rejeitado |

"Válido" aqui é validade estrutural (passou no validador), não correção. Nos ranks
5–23, nenhum dos 10 documentos relevantes produziu resumo A08 estruturalmente
válido. O A05 é o único agente da C1-v2 com saídas estruturalmente válidas em quase
todos os documentos. Para a comparação C0 × C1-v2, isso significa:

- **A05:** comparação principal, com os 23 documentos (22 com resultado, 1 com erro
  operacional sem envio).
- **A06 e A08:** devem ser relatados como taxas de rejeição e de vazios, e não como
  qualidade de extração ou de resumo. O C0 registrou 86 menções e 33 trechos de
  resumo. Comparar esses números com saídas da C1-v2 majoritariamente ausentes
  mediria o contrato, não a extração.
- **Tokens:** os 57.880 tokens reais da C1-v2 cobrem só as 31 respostas aceitas. As
  11 respostas rejeitadas (6 A06 e 5 A08) não têm usage registrada, e o erro
  operacional do rank 2 não teve envio.

## 9. Registro da decisão

### Opções

As duas opções pré-registradas eram concluir a C1-v2 sem mudança ou encerrá-la no
rank corrente e abrir uma condição versionada. No rank 23, ambas encerram a execução
primária com os 23 documentos. A diferença que resta é a sequência posterior:

| | A — encerrar sem mudança; diagnóstico antes de nova condição | B — encerrar e projetar já uma condição versionada A06/A08 |
| --- | --- | --- |
| Execução primária | Encerrada com 23/23, como resultado selado | Igual |
| Rejeição do A06 | Registrada como resultado da C1-v2 | Igual |
| Próximo passo | Diagnóstico F e revisão Q; só depois projetar condição versionada | Projetar a nova condição sem os dados do F |
| Compatibilidade com decisões anteriores | Segue a [revisão R4](s51-b-c1-c1v2-r4-review-v1.md#decisão) e a [revisão de qualidade](s51-b-c1-c1v2-extraction-quality-review-v1.md#6-recomendações) | Exige revogar o registro da revisão R4, que pôs o F antes de qualquer condição versionada |
| Risco | Atraso até o F, que tem autorizações próprias | Projetar contra três mecanismos (unicidade, ligação, JSON) que os dados atuais não distinguem |

### Análise para a decisão

Do ponto de vista do analista, a opção A é a coerente com o pré-registro e com a
decisão da revisão R4. O que distingue os mecanismos de rejeição (citação repetida,
ligação fora da cláusula, JSON truncado) é a resposta bruta, que só o conjunto F
captura. Uma condição versionada projetada antes disso arriscaria corrigir o
mecanismo errado. A falha do A06 é ela própria um resultado da C1-v2.

O que a opção A não autoriza, e que continua dependendo de decisões próprias:

1. **Diagnóstico F:** decisão de retenção local da resposta bruta (`GCP_RETENTION`),
   desenvolvimento do executor diagnóstico fora do produtor, conforme a
   [revisão de qualidade](s51-b-c1-c1v2-extraction-quality-review-v1.md#4-captura-de-evidências-no-diagnóstico),
   e sessões GCP próprias. A revisão 724 do `gcloud` está retida até 13/11/2026 às
   15:02Z; depois disso, o hold precisa ser renovado e o hash do túnel conferido.
2. **Revisão Q:** sem inferência, sobre as saídas seladas (A06 válidos dos ranks 1, 3,
   6, 8, 11, 12 e 15; A08 válidos dos ranks 1 e 3).
3. **Comparação C0 × C1-v2:** offline, com o A05 como comparação principal e A06/A08
   relatados como na seção 8.

### Decisão

| Campo | Valor |
| --- | --- |
| Opção | **A — encerrar a C1-v2 sem mudança; diagnóstico antes de nova condição** |
| Responsável | LUIZ MOLONI |
| Data e hora (UTC) | 2026-11-13T12:02Z |
| Proveniência | Resposta humana expressa "Decisão R2: Opção A — Encerrar a C1-v2 sem mudanças" na conversa do Claude Code, depois da leitura deste dossiê |
| Justificativa | Preservar a integridade científica, concluir a amostra experimental do E23 e compreender os mecanismos de falha do A06 e do A08 antes de desenvolver uma condição versionada |
| Efeito sobre a C1-v2 | Condição formalmente encerrada, com a execução primária concluída nos 23 documentos. Os disparos R2 e R4 ficam registrados como resultado da C1-v2, sem alteração retrospectiva, retry ou substituição de resultados |
| Sequência | (1) registro desta decisão; (2) consolidação do encerramento; (3) planejamento do diagnóstico F, com captura controlada das respostas brutas; (4) revisão Q das saídas estruturalmente válidas; (5) comparação C0 × C1-v2, com o A05 como comparação principal e as limitações de A06 e A08 relatadas; (6) só então decidir se uma condição versionada se justifica e com quais melhorias |
| Condição futura | Não descartada. O responsável a considera relevante para demonstrar a evolução do ARIES, desde que as alterações se fundamentem nos resultados diagnósticos |
| Autorizado nesta decisão | Somente o registro documental e a consolidação do encerramento. Inferência, reprocessamento, sessões LIVE, mutações GCP, alteração de artefatos selados, commit e push continuam exigindo autorização específica |
