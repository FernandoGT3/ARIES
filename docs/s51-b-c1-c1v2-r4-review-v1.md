# S51-B C1-v2 — revisão humana do gatilho R4 (A08) v1

Estado: `R4_TRIGGERED / DECISION_A_RECORDED / ANALYSIS_ONLY / NO_INFERENCE`.
Decisão registrada em 12/11/2026: concluir a C1-v2 sem mudança
([seção 8](#8-registro-da-decisão)).
Dossiê da revisão aberta pelo gatilho R4 ao fim do pacote `r8-r15-v1`
([registro](s51-b-c1-pack-pilot-ranks3-5-v1.md#pacote-r8-r15-v1-12112026)). Análise de
12/11/2026, feita só sobre checkpoints selados, documentos congelados do E23 e código
do produtor, sem inferência nem nova sessão. Nenhum resultado, contrato, prompt,
parser ou fingerprint foi alterado. O pacote `r16-r23-v1` só podia ser montado
depois de uma decisão registrada na [seção 8](#8-registro-da-decisão).

## 1. Gatilho

R4 ([definição](s51-b-c1-c1v2-extraction-quality-review-v1.md#5-gatilhos-de-revisão-humana-r1r5)):
A08 `INVALID_RESPONSE` sobre A08 executados com envio, com denominador ≥ 4 e razão
≥ 50%. Nos ranks 5–15: **5/5 (100%)**, nos ranks 6, 8, 11, 12 e 15. Os demais
gatilhos não dispararam (R1 1/6, R2 1/6, R3 0/11, R5 0).

O efeito é só abrir esta revisão. O R4 não altera o produtor, não reprocessa, não
autoriza retry nem mudança de prompt, parser ou validador.

## 2. Evidência por documento

Os ranks 1 e 3 são históricos e ficam fora das contagens. Nas tentativas rejeitadas,
o ledger não registra usage: só o prompt e a duração.

| Rank | Documento | A06 | A08 | Prompt A08 | Duração A08 |
| --- | --- | --- | --- | --- | --- |
| 1 | `s51v2-sci-014` | `SUCCEEDED`, vazio | `SUCCEEDED` (299 tokens de saída) | 1.511 | 93,1 s |
| 3 | `s51v2e-off-006` | `SUCCEEDED`, vazio | `SUCCEEDED` (341 tokens de saída) | 1.374 | 68,4 s |
| 6 | `s51v2-off-011` | `SUCCEEDED`, 1 menção | `INVALID_RESPONSE`: chaves ausentes ou desconhecidas | 1.551 | 69,0 s |
| 8 | `s51v2e-off-013` | `SUCCEEDED`, vazio | `INVALID_RESPONSE`: chaves ausentes ou desconhecidas | 1.525 | 79,4 s |
| 11 | `s51v2e-off-014` | `SUCCEEDED`, vazio | `INVALID_RESPONSE`: `INVALID_LITERAL_EVIDENCE` | 1.500 | 73,2 s |
| 12 | `s51v2-off-005` | `SUCCEEDED`, vazio | `INVALID_RESPONSE`: `INVALID_LITERAL_EVIDENCE` | 1.425 | 69,0 s |
| 15 | `s51v2e-sci-007` | `SUCCEEDED`, vazio | `INVALID_RESPONSE`: `SUMMARY_REQUIRES_COMPLETE_LITERAL_UNIT` | 1.686 | 81,7 s |

Na C1-v2 inteira, o A08 tem 2 válidos em 7 envios. Os dois válidos são anteriores ao
rank 5. As durações dos rejeitados ficam na mesma faixa dos válidos, compatível com
respostas completas e não truncadas, mas isso não é prova sem a usage.

## 3. Mecanismo das três rejeições (código do produtor)

O parser do A08 (`s43_m.agents.parse` mais o complemento S49) rejeita a resposta
inteira na primeira violação:

| Motivo selado | Onde nasce | O que significa |
| --- | --- | --- |
| `classification: campos ausentes/desconhecidos` | `object_fields()`, helper genérico de `aries.classification.contracts` | Algum objeto da resposta não tem exatamente as chaves exigidas: o envelope `{result, context_references}`, o `result` `{prepared_id, snapshot_sha256, status, evidence}` ou um item de evidência `{field, quote}`. **Não indica falha da classificação A05.** O prefixo `classification:` vem do helper. O nível exato não é registrado |
| `INVALID_LITERAL_EVIDENCE` | `span()` → localizador S37-v2 | A citação não foi encontrada, aparece mais de uma vez no campo ou tem campo/citação inválidos. O subcódigo existe na causa da exceção, mas não é persistido |
| `SUMMARY_REQUIRES_COMPLETE_LITERAL_UNIT` | Complemento S49 | A citação foi localizada uma única vez, mas o intervalo não coincide com uma unidade de frase do segmentador `sentences()` nem com o campo inteiro: frase encurtada, duas frases juntas ou recorte que cruza fronteiras |

São três modos distintos, de formato, de literalidade e de unidade, e não um único
defeito repetido.

## 4. Viabilidade textual

Para cada documento relevante dos ranks 1–15, o segmentador `sentences()` (o mesmo
usado pelo validador e pelo A08 do C0) foi aplicado offline ao `prepared_text`
congelado:

| Rank | Unidades | Unidades únicas | Cobertura do texto | Caracteres não ASCII |
| --- | --- | --- | --- | --- |
| 1 | 7 | 7 | 100% | 3 (U+2013) |
| 3 | 5 | 5 | 99% | 1 (U+2019) |
| 6 | 9 | 9 | 99% | 0 |
| 8 | 8 | 8 | 99% | 1 (U+2019) |
| 11 | 9 | 9 | 99% | 1 (U+2019) |
| 12 | 6 | 6 | 100% | 1 (U+2019) |
| 15 | 17 | 17 | 99% | 0 |

Em todos, cada frase completa aparece uma única vez e as frases cobrem praticamente
todo o texto. Havia, portanto, uma seleção válida de 1 a 3 frases. As rejeições do
A08 **não decorrem de texto inviável para o contrato**, ao contrário do que se
observou no A06, em que a exigência de unicidade pesa sobre entidades repetidas.

## 5. Assimetria entre prompt e validador

| Exigência do validador | Está no prompt do A08? |
| --- | --- |
| Chaves exatas `{field, quote}` por item e `{prepared_id, snapshot_sha256, status, evidence}` | Sim, de forma resumida |
| Citação literal **que ocorra uma única vez** no campo | **Não.** Essa instrução só vai para o A06 (`EXTRACTION_INSTRUCTION`) |
| Unidade igual a uma frase do segmentador `sentences()` ou ao campo inteiro | Só "complete literal sentences or the entire field", sem a regra de segmentação |
| Rejeição integral se um item falhar | Não |
| Texto em JSON `ensure_ascii`: U+2019 chega ao modelo como `’` | Não há política declarada de normalização |

O contrato do A08 é auditável e protege contra prosa gerada e contra cortar uma
negação, mas o modelo recebe menos regras do que o validador aplica.

## 6. Hipóteses e limites

Sem resposta bruta, o mecanismo de cada caso não é comprovável. Hipóteses
plausíveis, sem ordem firme:

1. **Formato** (ranks 6 e 8): chaves extras ou ausentes num item de evidência (por
   exemplo, posição, rótulo ou justificativa) ou no envelope.
2. **Normalização** (ranks 11 e 12): cada um desses textos tem um U+2019 numa das
   frases; se a frase escolhida o continha e o modelo o reescreveu como apóstrofo
   ASCII, a citação não é encontrada. Os ranks 3 e 8 também têm um U+2019, e o rank 3
   foi válido, então isso não é conclusivo. Outras causas possíveis: paráfrase ou
   espaçamento.
3. **Recorte** (rank 15): citação de parte de uma frase, ou de duas frases.

Nenhum dado aponta para conteúdo inventado. A causa só se resolve com o conjunto F
do diagnóstico, que capturaria resposta, subcódigo e intervalo por citação.

## 7. Outras observações dos ranks 5–15 (sem disparo)

- **A06 quase sempre vazio:** 1 extração não vazia (rank 6, 1 menção) em 6 envios
  em documentos relevantes; 4 `SUCCEEDED` vazios e 1 rejeitado. Pela definição
  pré-registrada, o R1 só dispara com numerador 0, então **não pode mais disparar**
  na C1-v2. Isso é uma propriedade da definição, mantida sem mudança post hoc. A taxa
  de 1/6 deve constar da revisão Q.
- **Novo modo de falha do A06:** rank 10, `INVALID_JSON_RESPONSE` após 120,2 s, a
  maior duração de A06 observada. Entra no conjunto F. Pela dependência, o A08 desse
  documento ficou `SKIPPED`.
- **A05 estável:** 11/11 válidos nos ranks 5–15 (6 relevantes, 5 irrelevantes,
  nenhuma abstenção).
- **Contagem de tokens:** os 41.714 tokens reais do lote cobrem só as respostas
  aceitas. As 7 respostas rejeitadas da C1-v2 (2 A06 e 5 A08) não têm usage no ledger.

## 8. Registro da decisão

### Opções previstas no pré-registro

| | A — concluir a C1-v2 sem mudança | B — encerrar a C1-v2 no rank 15 e abrir condição versionada |
| --- | --- | --- |
| O que acontece | Pacote `r16-r23-v1` com o mesmo produtor; diagnóstico F/Q após o rank 23 | Lote encerrado com 15/23 documentos; nova condição (contrato A06/A08 revisado) projetada e executada sobre os 23 |
| A05 (comparação principal com o C0) | 23/23 documentos | 15/23: NEWS 1/3, OFFICIAL 8/10 e SCIENTIFIC 6/10 |
| A08 na C1-v2 | Mais observações do mesmo contrato; falha relatada como resultado | Caracterização limitada a 7 envios |
| Custo imediato | ≈96 min de execução, 8 sessões, ≈65 min de VM | Nenhum agora; a nova condição reexecuta os 23 documentos de qualquer modo |
| Comparabilidade | C0 × C1-v2 no E23 inteiro | C0 × C1-v2 restrita a 15 documentos, com estratos desequilibrados |

### Análise para a decisão

O pré-registro recomenda a opção A "se A05 e A08 continuarem informativos". **O A08
não está informativo**, então essa condição não se cumpre e a recomendação padrão não
se aplica automaticamente. A decisão é do responsável.

Do ponto de vista do analista, a opção A continua defensável por outro motivo: o A05
é o agente informativo e a comparação principal com o C0. Encerrar no rank 15 retira
8 observações do A05 e desequilibra os estratos sem baratear a condição futura, que
precisaria rodar os 23 documentos de qualquer forma. O comportamento do A08 é, ele
próprio, resultado da C1-v2. Se a escolha for A, o documento de decisão deve dizer
explicitamente que ela se apoia na completude do A05, e não no desempenho do A08.
Seja qual for a opção, nenhuma condição nova deveria ser projetada antes do
diagnóstico F, que é o que distingue formato, normalização e recorte.

Restrição prática para a opção A: a revisão 724 do `gcloud` está retida até
13/11/2026 às 15:02Z. Depois disso, o hold precisa ser renovado e o hash do túnel
conferido antes da montagem.

### Decisão

| Campo | Valor |
| --- | --- |
| Opção | **A — concluir a C1-v2 sem mudança** |
| Responsável | LUIZ MOLONI |
| Data e hora (UTC) | 2026-11-12T22:52Z |
| Proveniência | Resposta humana expressa "A: concluir a C1-v2" na conversa do Claude Code, depois da leitura deste dossiê |
| Justificativa | Completude do A05 (comparação principal com o C0, 11/11 válidos nos ranks 5–15) e do desenho estratificado do E23. **Não se apoia no desempenho do A08**, cuja rejeição sistemática é registrada como resultado da C1-v2 |
| Efeito sobre o pacote seguinte | `r16-r23-v1` liberado para preparação, com o mesmo produtor `3e823d85…`, sem mudança de prompt, parser, validador ou retry. Montagem e execução continuam exigindo autorizações próprias. R1–R5 seguem valendo para os ranks 16–23 |
| Depois do rank 23 | Diagnóstico F (inclui os A08 rejeitados e o A06 do rank 10) e revisão Q, fora das métricas primárias, antes de projetar qualquer condição versionada para A06/A08 |
