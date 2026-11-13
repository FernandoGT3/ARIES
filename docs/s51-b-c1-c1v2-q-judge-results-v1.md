# S51-B C1-v2 — resultados da revisão Q automatizada v1

Estado: `REVEALED / EXPLORATORY_AUTOMATED_JUDGE / ANALYSIS_ONLY / NO_INFERENCE`.
Síntese científica da revisão Q do E23, feita pelo próprio Claude Code conforme o
[protocolo `s51-c1v2-q-judge-v1`](s51-b-c1-c1v2-q-judge-protocol-v1.md) e as
[instruções do avaliador](s51-b-c1-c1v2-q-judge-instructions-v1.md). Os números vêm
do `compiled.json` e dos CSVs revelados em 13/11/2026, sem recálculo nem
reinterpretação dos julgamentos. Inclui a [errata sobre a citabilidade do A06](#6-errata-citabilidade-pelo-título-no-a06).
Contexto: [encerramento da C1-v2](s51-b-c1-c1v2-closure-v1.md),
[comparação C0 × C1-v2](s51-b-c0-c1v2-comparison-v1.md) e
[F0](s51-b-c1-c1v2-f0-request-reconstruction-v1.md).

**Níveis de afirmação usados neste documento:**

| Marca | Significado |
| --- | --- |
| **[F]** | Fato verificado nos artefatos selados ou revelados (contagem, hash, estado) |
| **[J]** | Julgamento exploratório automatizado, nunca referência gold |
| **[H]** | Hipótese de causa, não verificada |
| **[M]** | Melhoria candidata, não implementada nem testada |

A concordância com o avaliador não é acurácia. Nenhuma precision, recall ou F1 foi
calculada contra ele.

## 1. Execução, identidade e integridade

| Etapa | Resultado [F] |
| --- | --- |
| Avaliação | 8 lotes em 8 sessões novas do Claude Code, abertas na pasta do lote fora do repositório; `claude-opus-5-5`, esforço `xhigh`, modo de permissão `default`; uma leitura e uma gravação por sessão; pasta de notas compartilhadas sempre vazia |
| Validação | 8 lotes `VALID` na primeira tentativa; nenhuma segunda tentativa nem edição |
| Selo | 32 julgamentos selados uma vez em 13/11/2026; `seal.json` `e20eda28…` |
| Revelação | `judge-reveal` executado uma vez com o script de `9d8b7f7` (SHA-256 `b6e35990…`); selo ainda válido depois |

| Identidade | SHA-256 [F] |
| --- | --- |
| Protocolo `s51-c1v2-q-judge-v1` | `264fb0da5a84e4d650d6eceee0f2d14f099564035e84c74dfdcfeed0d3bbc554` |
| Instruções | `db08a21847c84abb1624924f7eae6f4f661015c970894005675614a622e83254` |
| Manifesto | `c30c35aaa38995054170d20c74691946b46d1003f6568c4e22c4a8f60f4e9747` |
| Selo | `e20eda28d2ec69964cf035f88ce2fe5de205ad94adf93fc73f297794613c522b` |
| `compiled.json` | `8e5dfe3b83ab38903f18b46a6d0200c8b68bb898b44bd20398e8957100c30dec` |
| `a05.csv` / `a06.csv` / `a08.csv` | `58aa6e75…` / `75189aaa…` / `c5fcce94…` |
| `backlog.csv` | `e9328eaf6f263d8863b861da38b010134a157a0942552ea39494f22ded3aeae3` |
| `reveal-manifest.json` | `fa043f413a1b3bad6830eecde8e22c71788260162c9f7e28d37476497f221215` |
| Corpus E23 / produtor C1-v2 | `67009260…` / `3e823d85…`, inalterados |

Os artefatos ficam num diretório privado fora do repositório e contêm texto dos
documentos; não são versionados. Este documento traz só agregados, identificadores e
termos curtos.

## 2. A05 — relevância dos 23 documentos

| Classe no compilado [F] | Total | NEWS | OFFICIAL | SCIENTIFIC |
| --- | --- | --- | --- | --- |
| `ALL_THREE_AGREE` | 16 | 2 | 7 | 7 |
| `JUDGE_AGREES_ONLY_WITH_C1V2` | 5 | 1 | 3 | 1 |
| `JUDGE_AGREES_ONLY_WITH_C0` | 1 | — | — | 1 |
| `JUDGE_UNCERTAIN` | 1 | — | — | 1 |

Rótulos do avaliador [J]: 13 `RELEVANT`, 9 `IRRELEVANT`, 1 `UNCERTAIN`; confiança 21
`high` e 2 `medium`. Cruzamentos [F]: avaliador × C0 = 11 relevante/relevante, 6
irrelevante/irrelevante, 1 relevante/irrelevante, 4 decididos contra abstenção do C0
(3 irrelevantes, 1 relevante) e 1 `UNCERTAIN` contra abstenção; avaliador × C1-v2 =
12 relevante/relevante, 9 irrelevante/irrelevante, 1 relevante/erro operacional e 1
`UNCERTAIN`/relevante.

Os sete casos sem unanimidade:

| Rank | Documento | Estrato | Avaliador [J] | C0 [F] | C1-v2 [F] | Leitura |
| --- | --- | --- | --- | --- | --- | --- |
| 8 | `s51v2e-off-013` | OFFICIAL | `RELEVANT` (R2, R5) | irrelevante, `NO_RULE_MATCH` | relevante | Diretrizes de uso de antibióticos em animais, sem o termo "resistance"; única discordância entre C0 e C1-v2 |
| 7 | `s51v2s-nws-sd-010` | NEWS | `IRRELEVANT` (E1, E2), `medium` | abstenção | irrelevante | Micetoma sob Saúde Única; antifúngicos só como tratamento |
| 13 | `s51v2e-off-015` | OFFICIAL | `IRRELEVANT` (E1, E2) | abstenção | irrelevante | Programa comunitário de zoonoses, sem AMR |
| 16 | `s51v2-off-021` | OFFICIAL | `IRRELEVANT` (E2) | abstenção | irrelevante | Declaração da ONU sobre pandemias, Saúde Única genérica |
| 22 | `s51v2e-sci-011` | SCIENTIFIC | `RELEVANT` (R1, R5) | abstenção, `TITLE_ONLY_SIGNAL` | relevante | Isolado clínico com *blaNDM-1* |
| 2 | `s51v2-sci-006` | SCIENTIFIC | `RELEVANT` (R1, R3, R4, R5) | relevante | erro operacional | **Ausência de observação da C1-v2, não discordância.** O compilado registra `JUDGE_AGREES_ONLY_WITH_C0` porque a classe só compara rótulos |
| 1 | `s51v2-sci-014` | SCIENTIFIC | `UNCERTAIN` (R1 e E3 candidatos), `medium` | abstenção | relevante | Parasitas e clima; o único elo com AMR é uma hipótese sobre resistência a anti-helmínticos |

Evidência [F]: quando avaliador e C1-v2 julgam relevante, compartilham ao menos uma
frase citada em 11 dos 12 documentos; avaliador e C0, em 7 dos 10. No rank 1, o
avaliador e a C1-v2 citam a mesma frase. Critérios usados pelo avaliador [J]: R5 12×,
R1 8×, R3 7×, R2 6×, R4 5×; exclusões E1 8×, E2 5×, E3 1×.

Leitura:

- [J] Nas decisões firmes, o avaliador nunca contradiz a C1-v2 (21 de 21). [H] Isso
  pode refletir uma leitura semântica parecida entre dois LLMs, e não acerto; só uma
  referência humana distinguiria.
- [J] As limitações do C0 concentram-se em textos OFFICIAL sobre uso de
  antimicrobianos ou Saúde Única sem a frase literal sobre AMR. [H] É lacuna de
  cobertura semântica de um baseline léxico.
- [F] No rank 1, a divergência é de escopo, não de evidência. [H] O guia e as
  instruções não definem se resistência antiparasitária (ou antifúngica, como no
  rank 7) conta como AMR.

## 3. A06 — extração nas 7 saídas válidas

| Rank | Documento | Saída selada [F] | Julgamento [J] |
| --- | --- | --- | --- |
| 6 | `s51v2-off-011` | 1 menção (`fluoroquinolones`), julgada `CORRECT` | `PARTIAL`, cobertura 1 |
| 3, 15, 8, 1, 11, 12 | `s51v2e-off-006`, `s51v2e-sci-007`, `s51v2e-off-013`, `s51v2-sci-014`, `s51v2e-off-014`, `s51v2-off-005` | vazias | `INADEQUATE`, `UNJUSTIFIED_EMPTY` |

**Omissões apontadas pelo avaliador (35) [J] e citabilidade calculada pelo script
[F]**, por contagem literal (substring, sensível a maiúsculas), nos dois campos que o
contrato admite. Terminologia: *ocorrência literal única* é um fato de contagem;
*potencialmente citável* é a omissão com ocorrência única em algum campo; *menção
elegível* exigiria ainda categoria correta, pertinência ao escopo e as demais regras
do contrato, o que não foi verificado. Os rótulos de classe são os do compilado:

| Classe | Total | Detalhe |
| --- | --- | --- |
| `POTENTIAL_MODEL_OMISSION` (potencialmente citável) | 32 | 27 com ocorrência literal única no `prepared_text`; 5 únicas só no `normalized_title` |
| `POTENTIAL_CONTRACT_LIMITATION` | 1 | `antimicrobials`, repetido no único campo em que aparece |
| `NEEDS_REVIEW` | 2 | `One Health` (rank 6) e `antibiotics` (rank 8): só um trecho maior seria único |

Por categoria atribuída pelo avaliador [J]: `one_health` 11, `location` 10,
`antimicrobial` 6, `resistance` 6, `date` 1, `microorganism` 1. Por importância: 15
`high` e 20 `medium`. O C0 extraiu 8 dos 35 termos [F]; os outros 27 estão fora do
léxico dele, sobretudo locais e termos de Saúde Única.

**Eventos esperados (2)**: candidatos identificados pelo avaliador automatizado [J],
ambos do tipo `surveillance`: a avaliação de AMR na Albânia (rank 3) e o envio de dados
de vigilância pelo InFARM (rank 11); o próprio avaliador registrou dúvida sobre se
essas atividades contam como evento. Para essas representações candidatas, verificou-se
[F] que nenhuma menção com ocorrência única no campo fica dentro da cláusula, então a
regra de ligação local não permitiria extraí-las (`NO_UNIQUE_MENTION_IN_CLAUSE`). Isso
não comprova, sozinho, a pertinência científica desses eventos. Isso converge com as rejeições "relação
sem evidência local" dos ranks 20 e 22 ([revisão R2](s51-b-c1-c1v2-r2-review-v1.md#3-mecanismo-dos-três-motivos-código-do-produtor)).

Leitura:

- [F] Nas seis saídas vazias havia ao menos um termo com ocorrência literal única em
  algum campo; o termo de resistência antimicrobiana (`antimicrobial resistance` ou
  `Antimicrobial resistance`) era único em quatro delas (ranks 3, 11, 12 e 15). O
  vazio não decorre de impossibilidade literal.
- **As 32 omissões potencialmente citáveis não são 32 erros comprovados do modelo.** A elegibilidade depende também de categoria e pertinência (por exemplo,
  `veterinary medicine sellers`, `Food systems` e `livestock producers` como
  `one_health` são escolhas do avaliador, que ele mesmo marcou como incertas), da
  semântica de substring do localizador e de o modelo usar o campo do título.
- [H] O vazio pode refletir abstenção induzida pela instrução de devolver vazio sem
  extração sustentada, somada às regras de unicidade e ligação, ou um limite do
  modelo. Os vazios gastaram de 111 a 115 tokens de saída [F]; sem resposta bruta, a
  causa não é comprovável.
- [F] O contrato lista as categorias e os tipos de evento sem defini-los. [J]
  Avaliadores de sessões diferentes trataram de forma diferente atividades de
  vigilância planejadas ou só descritas.

## 4. A08 — sumarização nas 2 saídas válidas

| Rank | Documento | Julgamento [J] | Contraste com o C0 [F] |
| --- | --- | --- | --- |
| 1 | `s51v2-sci-014` | `GOOD`; 3 trechos fiéis, com contexto e fundamentados; cobertura 2; utilidade 1; sem redundância; 2 omissões `medium` (frases 2 e 7) | Não há: o C0 se absteve no A05 |
| 3 | `s51v2e-off-006` | `GOOD`; cobertura 2; utilidade 2; sem redundância; 2 omissões `medium` (frases 2 e 5) | C1-v2 nas frases 1, 3 e 4; C0 nas frases 1, 2 e 3; 2 em comum |

Leitura: [F] a fidelidade literal é garantida pelo validador. [J] Quando o A08 passa
no validador, a seleção é boa; no rank 1, a utilidade fica limitada porque AMR é
marginal no documento, o mesmo que levou ao `UNCERTAIN` no A05. Nenhuma condição é
presumida superior no rank 3. [F] Só 2 de 7 envios do A08 foram válidos e houve 6
`SKIPPED` por A06 rejeitado; as causas das 5 rejeições dependem do diagnóstico F.

## 5. Pré-processamento

| Rank | Documento | Observação [F] |
| --- | --- | --- |
| 23 | `s51v2e-sci-003` | 675 caracteres num bloco fora das frases numeradas (resultados e conclusão) |
| 2 | `s51v2-sci-006` | Frases cortadas em abreviação: unidades 1, 3, 7 e 12 |
| 10 | `s51v2e-sci-004` | Frases cortadas em abreviação: unidades 3 e 8 |
| 5 | `s51v2e-sci-017` | Frases cortadas em abreviação: unidades 6 e 8 |

[H] Isso limita citações literais por frase e as unidades de resumo do A08. Mudar a
segmentação muda o PreparedDocument e, portanto, não se aplica ao E23 congelado.

## 6. Errata: citabilidade pelo título no A06

| Item | Conteúdo |
| --- | --- |
| Interpretação anterior | Termos repetidos no `prepared_text` foram tratados como não citáveis como menção. Exemplos: "No rank 3, o local principal do documento não pode ser citado sob o contrato" e "Albania 3×" como não citável ([revisão de qualidade do A06, seções 1 e 2](s51-b-c1-c1v2-extraction-quality-review-v1.md#1-extrações-vazias-dos-ranks-1-e-3)); contagem só no `prepared_text` na [revisão R2, seção 5](s51-b-c1-c1v2-r2-review-v1.md#5-viabilidade-lexical-contraste-s32) |
| Regra não considerada | O contrato `s49-explicit-source-fields-v3` admite como campo de cada menção e evento tanto o `prepared_text` quanto o `normalized_title`, e a unicidade da citação é exigida **dentro do campo** escolhido |
| Evidência da correção | A citabilidade revelada [F] encontrou 5 omissões únicas só no título: `Bangladesh` e `antibiotic` (rank 6), `Albania` (rank 3), `Serbia` (rank 8) e `One Health` (rank 15). No rank 3, o título contém `Albania` uma única vez |
| Documentos e conclusões afetados | A revisão de qualidade do A06 (seções 1 e 2) e a revisão R2 (seção 5). A afirmação de impossibilidade de citar menções repetidas estava superestimada. A [análise de falhas](s51-b-c1-c1v2-failure-analysis-v1.md) e a [revisão R4](s51-b-c1-c1v2-r4-review-v1.md) não afirmam essa impossibilidade e não são afetadas. Na revisão de qualidade, as frases foram reformuladas para qualificar o campo (`prepared_text`), com nota de rodapé que registra a redação original; na revisão R2, a nota foi acrescentada sem mudar a tabela |
| Nova interpretação | Uma menção cujo termo se repete no texto pode ser citável pelo título, se lá ocorrer uma única vez. A restrição continua válida para a **ligação de eventos**: menção e evento precisam estar no mesmo campo, e os eventos ficam no texto. Limites: a citabilidade é contagem literal e mostra possibilidade, não comportamento do modelo; não se sabe se o modelo considerou o título |

Os resultados experimentais selados não mudam. Os documentos afetados recebem só uma
referência a esta errata.

## 7. Backlog técnico-científico priorizado

O `backlog.csv` tem 55 hipóteses atômicas [F]: 32 modelo, 8 prompt e instruções, 5
contrato e validador, 5 cobertura semântica, 4 pré-processamento, 1 falha
operacional; nenhuma de parser, que depende do F. Todas estão como
`HYPOTHESIS_NOT_VERIFIED`. A tabela abaixo as consolida.

| Prioridade | Problema | Documentos e evidência | Componente | Hipótese de causa [H] | Impacto esperado | Modificação candidata [M] | Como verificar |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | Cobertura semântica do A06 | 6 de 7 vazios julgados não justificados [J]; 32 de 35 omissões potencialmente citáveis, por ocorrência literal única [F] (seção 3) | Prompt e modelo do A06 | Abstenção induzida pela instrução e pelas regras, ou limite do modelo | A06 informativo e A08 com insumo | Instruir a extrair os termos centrais de AMR presentes e lembrar que o título é citável | Nova condição nos mesmos documentos, avaliada às cegas pelo mesmo protocolo; omissões potencialmente citáveis recuperadas, conferindo a elegibilidade |
| 2 | Regras de evidência e ligação entre menções e eventos | 2 eventos candidatos [J] sem menção única na cláusula [F]; rejeições dos ranks 20 e 22 | Contrato e validador do A06 | A conjunção de unicidade no campo com contenção na cláusula impede eventos | Eventos extraíveis em textos com termos repetidos | Referenciar a menção pela posição dentro da cláusula, ou exigir unicidade só na cláusula | Reexecução offline sobre o texto selado; respostas brutas do F nos ranks 20 e 22 |
| 3 | Compatibilidade entre prompt e validador do A08 | 2 de 7 válidos, os dois `GOOD`; [revisão R4](s51-b-c1-c1v2-r4-review-v1.md) | Prompt e validador do A08 | Prompt sem a regra de unicidade e de unidade de frase; normalização | Mais resumos aceitos sem perder fidelidade | Alinhar o prompt ao validador e declarar a política de normalização | Respostas brutas do F; taxa de aceitação na nova condição |
| 4 | Definição das categorias e do evento `surveillance` | Categorias marcadas como incertas pelo avaliador; tratamento divergente de vigilância planejada | Contrato e prompt do A06 | Ausência de definições | Extração e avaliação mais consistentes | Definições com exemplos positivos e negativos | Consistência numa avaliação repetida |
| 5 | Escopo da resistência antiparasitária e antifúngica | `UNCERTAIN` do rank 1; micetoma no rank 7 | Guia de relevância e instruções | Escopo não definido | Classificação reprodutível nesses casos | Decisão do projeto registrada no guia e nos prompts | Reavaliação dos dois documentos com a rubrica revista |
| 6 | Segmentação do pré-processamento | 4 documentos (seção 5) | Pré-processamento | Segmentador sem tratamento de abreviações e blocos | Citações e resumos mais completos | Segmentação ciente de abreviações e blocos | Testes unitários; cobertura de 100%; só fora do E23 congelado |
| 7 | Cobertura léxica do C0 | Rank 8, 5 abstenções, 27 termos fora do léxico | Baseline C0 | Léxico fechado | Baseline mais justo | Só como C0-v2 declarado, se houver interesse | Nova execução determinística |
| — | Falha operacional | Rank 2, sem envio | Operação | Falha de transporte | — | — | Primeira observação no diagnóstico F |

## 8. Limitações metodológicas e questões abertas

- Referência exploratória automatizada: avaliador único, da mesma família de modelos
  usada no desenvolvimento, sem temperatura nem semente controláveis.
- Isolamento por instrução, conteúdo neutro e permissões, sem sandbox técnico. Nos
  lotes A06 e A08, o avaliador via a saída avaliada, como era necessário.
- Citabilidade por contagem literal: indica possibilidade, não causa.
- Amostras pequenas: 23 documentos (3, 10 e 10 por estrato), 7 extrações e 2 resumos.
- Questões abertas: escopo antiparasitário e antifúngico; definições do contrato A06;
  uma conferência humana rápida dos 7 casos A05 sem unanimidade e de parte dos vazios
  do A06, para calibrar o avaliador.

## 9. Próximos passos

1. **Diagnóstico F**, como [pré-registrado](s51-b-c1-c1v2-failure-analysis-v1.md#critério-pré-registrado)
   e [desenhado](s51-b-c1-c1v2-f0-request-reconstruction-v1.md#7-desenho-mínimo-do-f1f4-não-implementado),
   agora com hipóteses concretas: estrutura das menções e eventos nas rejeições de
   ligação (ranks 20 e 22), citações repetidas ou normalizadas nas rejeições literais
   e formato e unidade de frase no A08. Os vazios válidos do A06 não entram no
   conjunto F.
2. **Síntese conjunta de Q e F**, com a mesma taxonomia de backlog. A decisão sobre
   uma condição C1-v3 para A06/A08 considera os dois resultados.
3. **Conjunto de desenvolvimento.** Se o E23 orientar melhorias, ele passa a ser
   conjunto de desenvolvimento, e a avaliação de generalização de uma C1-v3 deve usar
   documentos adicionais que não participaram do ajuste.
