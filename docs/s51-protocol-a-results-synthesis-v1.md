# S51 — Protocolo A no E23: síntese dos resultados C0, C1-v2 e C1-v3 (v1)

**Status:** síntese de 17/11/2026, feita só por leitura dos registros publicados. Não
reexecuta, não reinterpreta e não substitui nenhum deles. Avaliação exploratória sobre
o conjunto de desenvolvimento E23, **sem referência gold**, **sem avaliação humana
especializada** e **sem generalização** a documentos novos. A parte de qualidade é
automatizada (`EXPLORATORY_AUTOMATED_JUDGE_NOT_GOLD`).

Registros de origem: [Protocolo A v2](s51-a-protocol-a-v2.md) (corpus),
[estado C0](../AGENTS.md#s51-a-v2-encerrado--s51-b-c0-executada-localmente),
[encerramento C1-v2](s51-b-c1-c1v2-closure-v1.md),
[comparação C0 × C1-v2](s51-b-c0-c1v2-comparison-v1.md),
[revisão Q automatizada](s51-b-c1-c1v2-q-judge-results-v1.md),
[pré-registro E1](s51-c1v3-preregistration-e1-v1.md) e
[resultados C1-v3 r1](s51-c1v3-r1-results-v1.md).

## 1. Escopo do Protocolo A

O Protocolo A é a avaliação exploratória executável sem dupla anotação nem
especialistas ([proposta](scientific-evaluation-post-v18-proposal.md)). Ele relata
execução, conformidade contratual, falhas, custos e, quando há referência, qualidade.
O Protocolo B (anotação humana independente) continua condicional e não foi executado.

**Decisão de 17/11/2026 (H2):** o TCC II não terá revisão humana especializada. A
ausência é declarada como limitação metodológica (seção 8); o avaliador automatizado
não é tratado como especialista.

## 2. Corpus e populações

E23 (`67009260…`): 23 documentos reais congelados (3 NEWS, 10 SCIENTIFIC_ARTICLE,
10 OFFICIAL_COMMUNICATION), inglês, setembro–outubro/2026, seleção determinística
antes de qualquer predição, com direitos internos por documento. A seleção S51-A é
feita por referência; **não há evidência de que o E23 tenha sido adquirido pelos
coletores PubMed/RSS** do ARIES.

| População | Definição | n |
| --- | --- | --- |
| E23 | Corpus inteiro (A05) | 23 |
| P13 | Encaminhados ao A06 pelo A05 da C1-v2 | 13 |
| P10 | P13 ∩ encaminhados ao A06 pelo C0 | 10 |
| P7 | P13 com A06 aceito na C1-v2 | 7 |

Os denominadores diferem entre análises; comparações entre populações distintas não
são pareadas.

## 3. Condições

| Condição | A05 | A06 | A08 | Execução |
| --- | --- | --- | --- | --- |
| C0 `RULE_BASELINE` | Regras léxicas | Extrator léxico S32 `limited-en-v1` | Extrativo S33 | Local, determinística, 07/11/2026 |
| C1-v2 | `gpt-oss-20b` (S37-v2) | `gpt-oss-20b` (S49) | `gpt-oss-20b` (S49) | VM GCP supervisionada, 11–13/11/2026, 23/23 documentos |
| C1-v3 (P·r1) | A05 selado da C1-v2 | Prompt H1 + variantes P, P+V2, P+V1, P+V1+V2 | Prompt H3 | VM GCP, 15–16/11/2026, P13; A08-iso em P7 |

Nenhuma condição executou RAG, A09, feedback ou alertas. A A09 consultiva foi aplicada
depois, como derivação separada (seção 10).

## 4. Resultados operacionais

| Medida | C0 | C1-v2 | C1-v3 r1 |
| --- | --- | --- | --- |
| Documentos | 23 | 23 | 13 (A06), 11 pares A08, 7 A08-iso |
| Chamadas ao modelo | 0 | 43 tentativas | 31 |
| Respostas retidas / aceitas pelo contrato | — | 31 aceitas, 11 rejeitadas, 1 erro sem envio | 29 retidas, 2 resultados remotos desconhecidos |
| Retry / fallback | 0 / não | 0 / não | 0 / não |
| Tokens | 0 | 69.367 de entrada enviados; 57.880 registrados (só aceitas) | 96.693 reservados no ledger |
| Encerramento da VM | — | 25 sessões, todas `TERMINATED` | todas `TERMINATED` |

A operação com LLM foi governável (débito antes do envio, zero retry, encerramento
confirmado), mas a taxa de respostas fora do contrato foi alta.

## 5. A05 — classificação de relevância (E23, n = 23)

C0: 11 relevantes, 7 irrelevantes, 5 abstenções. C1-v2: 13 relevantes, 9
irrelevantes, 1 erro operacional, nenhuma abstenção. Entre os documentos decididos
pelas duas condições, concordância de **16/17** (κ = 0,88, instável com 17 pares);
concordância exata incluindo abstenção e erro, 16/23. A revisão Q v1 automatizada
concordou com C0 e C1-v2 em 16/23 documentos. Concordância não é acurácia.

## 6. A06 e A08 — aceitação estrutural

| Medida | C0 | C1-v2 |
| --- | --- | --- |
| A06 nos 10 documentos executados pelas duas | 10/10 válidos, todos não vazios | 5/10 válidos (1 não vazio), 5 rejeitados |
| A06 em P13 (C1-v2) | — | 7/13 válidos (6 vazios), 6 rejeitados |
| Eventos candidatos | 0 | 0 |
| A08 executado / válido | 11 / 11 | 7 / 2 |

A interseção entre os conjuntos (categoria, termo) do C0 e da C1-v2 é vazia nos 10
documentos comuns. A aceitação estrutural reflete o contrato e o comportamento do
modelo diante dele, não a qualidade da extração.

## 7. Q-v2 — avaliação cega automatizada (r1)

Julgamentos de um único avaliador automatizado (`claude-opus-5-5`), cego à condição,
selados e revelados uma vez ([detalhes](s51-c1v3-r1-results-v1.md#6-avaliação-cega-q-v2)).

| Condição (população) | Documentos informativos ou parcialmente informativos | Itens centrais cobertos | Menções `CORRETA` | Resumos utilizáveis |
| --- | --- | --- | --- | --- |
| C0 (P10) | 9/10 | 19/49 | 71/72 | 10/10 |
| C1-v2 (P13) | 1/13 | 1/58 | 1/1 | 2/13 |
| C1-v3 P / P+V2 (P13) | 0/13 | 0/58 | 0/0 (nenhuma menção) | 2/13 / 3/13 |
| C1-v3 P+V1 / P+V1+V2 (P13) | 4/13 | 5/58 | 20/20 (+ 1 evento sem fundamento) | 4/13 / 5/13 |
| A08-iso (P7) | — | — | — | 2/7 |

**Seleção pré-registrada da C1-v3:** `NONE_ELIGIBLE_AND_SATISFACTORY`,
`selected = null`. P e P+V2 reprovam em C2 e C3; P+V1 e P+V1+V2, em C1 e C3; a piora
pareada de C3 ocorre em r01 e r03. Sem configuração congelada, a r2 não é executável
sob o E1 v1.

## 8. Conclusões

**Sustentadas pelos registros (descritivas):**

- A esteira A05 → A06 → A08 foi executada sobre documentos reais congelados nas três
  condições, com rastreabilidade por hash e reabertura sem reprocessamento.
- No A05, C0 e C1-v2 concordam fortemente quando ambas decidem; a C1-v2 decide onde o
  C0 se abstém.
- Com o modelo e os contratos avaliados, A06 e A08 por LLM produziram poucas saídas
  aceitas e informativas: muitas extrações vazias ou rejeitadas.
- Sob o E1 v1, nenhuma configuração C1-v3 satisfez os critérios pré-registrados.

**Exploratórias (dependem do avaliador automatizado):**

- Os indicadores Q-v2 do C0 em P10 são mais altos que os das condições LLM em P13.
  As populações diferem e não há pareamento; **não se afirma superioridade do C0**.
- A V1 recupera menções julgadas corretas, mas admitiu um evento sem fundamento.
- Resumos aceitos sem nenhuma frase foram julgados sem utilidade.

**Exigem evidência adicional:** acurácia (sem gold), utilidade para pesquisadores
(sem avaliação humana), generalização a documentos novos, benefício do RAG,
utilidade da priorização A09 e comparação pareada entre C0 e LLM.

## 9. Limitações

- **Sem revisão humana especializada (decisão H2):** o AO-05 ("feedback especializado
  quando possível") não foi atendido com especialistas; toda avaliação de qualidade é
  automatizada, de um único avaliador da mesma família de modelos usada no
  desenvolvimento, não determinística e com cegamento só por instrução.
- E23 é conjunto de desenvolvimento, pequeno, em inglês e de dois meses; as
  intervenções da C1-v3 foram desenhadas a partir das falhas nele observadas.
- Inventário Q-v2 de um único avaliador; dois acessos de verificação ao seu conteúdo
  antes do B1.
- Falhas operacionais com resultado remoto desconhecido; incidentes registrados em
  cada fase.
- Uma única rodada C1-v3, sem estabilidade (r2).
- Nenhuma validação epidemiológica, clínica ou em produção.

## 10. Derivação consultiva A09 (posterior às condições)

A [A09-P1/P2/P3](a09-consolidation-v1.md) aplicou, em 16/11/2026, a priorização
consultiva offline aos resultados C0 e C1-v2 já selados, sem inferência e sem alterar
nenhuma condição. É **evidência funcional**, não validação científica, e não faz parte
das condições do Protocolo A.

| Condição | Avaliações | Encaminhamento | Scores |
| --- | --- | --- | --- |
| C0 | 23 | 11 `S34_COMPATIBLE`, 7 `NOT_RELEVANT`, 5 `ABSTAINED` | 11 iguais a 1 |
| C1-v2 | 23 | 9 `NOT_RELEVANT`, 7 `PROCESSING_ERROR`, 6 `INCOMPLETE`, 1 `NEEDS_HUMAN_REVIEW` | nenhum (saída generativa sem política numérica validada) |

Registro privado `1bdbe092…`, `alert_authorized=false`. Como o C0 não tem eventos
candidatos, os 11 documentos pontuáveis têm o mesmo score 1, e a fila não os
diferencia. A fila está no portal (A09-P3); a reabertura do registro foi restaurada por
uma ponte de compatibilidade estrita depois do PR #12 (ver [roadmap](14-roadmap.md)). A derivação sobre a C1-v3 (A09-P4) é uma
frente distinta, não autorizada. Não há avaliação humana nem agendamento periódico.
