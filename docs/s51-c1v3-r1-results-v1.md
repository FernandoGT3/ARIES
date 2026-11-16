# S51-B C1-v3 — primeira rodada (r1): resultados e encerramento sob o E1 v1

**Status:** C1-v3 **encerrada** em 16/11/2026 sob o pré-registro E1 v1
([E1](s51-c1v3-preregistration-e1-v1.md), SHA-256 `dcd3087d…`;
[ADR-052](15-decisions.md#adr-052--produtor-c1-v3-em-pacote-próprio-com-fases-a06a08-e-variantes-de-validação)).
Resultado da regra de seleção pré-registrada: **`NONE_ELIGIBLE_AND_SATISFACTORY`**,
`selected = null`. Nenhuma configuração é congelada e a r2 não é executável sob o E1 v1.

**Natureza dos resultados.** Exploratórios, sobre o conjunto de desenvolvimento E23
(`67009260…`); classificação da avaliação `EXPLORATORY_AUTOMATED_JUDGE_NOT_GOLD`. Não há
validação humana especializada, epidemiológica, clínica nem em produção, e nenhuma
generalização a documentos novos é afirmada.

**Registro canônico privado:** `data/s51-c1v3-r1-closure-v1/closure.json` (SHA-256
`e0c6dc5cce6cedbcae33e72d8701da77523dcdd2009c5ddc11a73bd20c268260`), de escrita única.
Pacotes, inventário, julgamentos e respostas brutas são privados e não entram no Git.
Registros por fase: [A06](s51-c1v3-a06-results-v1.md), [P·r1](s51-c1v3-p-r1-results-v1.md),
[A08-iso](s51-c1v3-a08iso-results-v1.md).

## 1. Objetivo e hipóteses

Avaliar se mudanças de prompt e de validador nos agentes A06 (extração) e A08
(sumarização) aumentam a informação pertinente a AMR e Saúde Única, preservando
evidência localizada exatamente no documento preparado e rastreável até a fonte (E1,
seção 1; AO-04 e AO-05 do TCC I).

| Hipótese | Enunciado resumido (E1, seção 2) |
| --- | --- |
| H0 | Nenhuma variante viola os invariantes de integridade (E1, seção 15) |
| H1 | O prompt A06 novo aumenta a cobertura pertinente sem violar as tolerâncias de correção |
| H2a-V1 | A aceitação parcial auditável preserva elementos válidos sem aceitar span inválido |
| H2a-V2 | A comparação tipográfica restrita (U+2010/U+2011 → U+002D) recupera citações sem aceitar evidência ambígua |
| H3 | O prompt A08 novo aumenta os documentos com resumo utilizável sem afirmação não sustentada |

## 2. Desenho experimental e populações

Populações fixadas antes de qualquer execução (E1, seção 4):

| População | Inclusão | n | Ranks |
| --- | --- | --- | --- |
| P13 | Encaminhados ao A06 pelo A05 selado da C1-v2 | 13 | 1, 3, 4, 6, 8, 10, 11, 12, 15, 20, 21, 22, 23 |
| P10 | P13 ∩ encaminhados ao A06 pelo C0 | 10 | 3, 4, 6, 10, 11, 12, 15, 20, 21, 23 |
| P7 | P13 com A06 aceito na C1-v2 | 7 | 1, 3, 6, 8, 11, 12, 15 |

Condições comparadas no Q-v2: C0 (baseline determinística selada, em P10), C1-v2
(selada, em P13), as quatro variantes de validação de P·r1 (em P13) e a A08-iso (em P7).
As populações têm denominadores diferentes; comparações entre C0 e as demais não são
pareadas.

## 3. Modelo, prompts, parâmetros e variantes

- **Modelo:** `gpt-oss-20b` (GGUF MXFP4), na VM GCP supervisionada S41/S42/S43/S49;
  1.024 tokens de saída por chamada; preflight exato de tokens antes de cada chamada
  (contador local llama.cpp b11429); zero retry, zero fallback.
- **Prompts:** `s51-c1v3-h1-a06-prompt-v1` (H1, A06) e `s51-c1v3-h3-a08-prompt-v1` (H3,
  A08), adendos sobre o envelope S49 intacto. Produtor C1-v3 `9eabc416…`
  (`extensions/s51_b_c1v3/`).
- **Variantes de validação** sobre as mesmas respostas (E1, seção 6): P (validadores
  originais da C1-v2), P+V2, P+V1, P+V1+V2.
- **Ordem de preferência congelada:** P → P+V2 → P+V1 → P+V1+V2 (E1, seção 12).

## 4. Procedimentos A06, A08 e A08-iso

1. **Estágio A do Q-v2** (inventário de conceitos por documento) selado antes da fase
   A06.
2. **A06:** 13 requisições com o A05 selado da C1-v2; claim exclusivo por item antes do
   transporte; resposta retida privada.
3. **Passo offline:** desfecho A06 por documento e variante; upstreams A08 e
   `request_sha256` derivados; deduplicação por par (documento, requisição).
4. **A08:** 11 pares distintos (7 com A06 vazio, 4 recuperados pela V1).
5. **A08-iso:** 7 requisições H3 sobre o A06 **selado da C1-v2** em P7, isolando o efeito
   do prompt A08.
6. Validação A08 offline: original em P e P+V1; V2 em P+V2 e P+V1+V2.

## 5. Execução e falhas operacionais

| Fase | Chamadas | Respostas retidas | Desfechos | Incidentes |
| --- | --- | --- | --- | --- |
| A06 | 13 | 11 | 7 `SUCCEEDED` (todos vazios), 4 `INVALID_RESPONSE`, 2 `OPERATIONAL_ERROR` | r10 e r21: resultado remoto desconhecido (~130 s; hipótese não comprovada de teto de saída) |
| A08 | 11 | 11 | 6 aceitos, 5 rejeitados (validador original) | Campanha `a08-v1` rejeitada antes de qualquer claim (`setScheduling`) |
| A08-iso | 7 | 7 | 6 aceitos, 1 rejeitado | `READ_TIMEOUT` na verificação de runtime antes do claim do r12 (causa desconhecida) |

Ledger agregado: 31 chamadas, 96.693 tokens reservados, 26 vagas; 31 débitos = 31
claims = 31 transportes; 29 respostas retidas; 2 resultados remotos desconhecidos;
nenhuma anomalia nem estorno. Todas as sessões terminaram `TERMINATED`, com scheduling
limpo e readback na linha de base.

## 6. Avaliação cega Q-v2

[Protocolo](s51-c1v3-q-v2-protocol-v1.md) (`5527d212…`) e
[instruções](s51-c1v3-q-v2-instructions-v1.md) (`4189acf0…`) congelados; motor
`scripts/s51_c1v3_qv2.py` (`436376bb…`) e interface `scripts/s51_c1v3_analysis.py`
(`56316de7…`).

| Estágio | Conteúdo | Lotes | Tentativas | Selo (SHA-256) |
| --- | --- | --- | --- | --- |
| A | Inventário dos 13 documentos de P13 | 3 | 1 por lote | `442e8678…` |
| B1-r1 | 91 elementos A06 (11 itens) e 21 resumos A08, deduplicados e sem rótulo de condição | 8 | 1 por lote | `b42ae256…` |
| B2-r1 | 21 menções `CORRETA` com pareamento não exato ao inventário | 5 | 1 por lote | `e9b010cf…` |
| Revelação | `compiled.json` `a5bc5838…`, `items.csv` `be0e65e1…`, manifesto `6f26fe01…` | — | execução única | — |

Avaliador: `claude-opus-5-5` na superfície `claude-code-session`, um contexto novo por
lote (nunca `fork`). Cobertura conta itens do inventário pareados a menções `CORRETA`
por base `EXATO` ou `CONFIRMADO_B2`. O B2 teve 5 lotes contra a estimativa de até 3
(protocolo, seção 10; E1, seção 18); 3 era estimativa, as regras não mudaram e o total
(16 lotes) segue dentro do teto de cerca de 31.

## 7. Resultados A06

**Classes por condição** (E1, seção 10; documentos/n):

| Condição | n | Informativa | Parcialmente informativa | Não informativa | Vazia injustificada | Rejeitada | Falha operacional |
| --- | --- | --- | --- | --- | --- | --- | --- |
| C0 (P10) | 10 | 3 | 6 | 1 | 0 | 0 | 0 |
| C1-v2 | 13 | 0 | 1 | 0 | 6 | 6 | 0 |
| P | 13 | 0 | 0 | 0 | 7 | 4 | 2 |
| P+V2 | 13 | 0 | 0 | 0 | 7 | 4 | 2 |
| P+V1 | 13 | 0 | 4 | 0 | 7 | 0 | 2 |
| P+V1+V2 | 13 | 0 | 4 | 0 | 7 | 0 | 2 |

Nenhuma condição teve documentos `VAZIA_JUSTIFICADA` ou `MENCOES_SEM_REFERENCIA_CENTRAL`.

**Vereditos e cobertura** (somas por condição):

| Condição | Menções `CORRETA` | `SEM_FUNDAMENTO` | `FORA_DE_ESCOPO` | `CATEGORIA_ERRADA` | Eventos sustentados / sem fundamento | Cobertura contratual Σ\|I_rec\|/Σ\|C\*\| | Cobertura semântica Σ\|I_rec\|/Σ\|I_c\| |
| --- | --- | --- | --- | --- | --- | --- | --- |
| C0 (P10) | 71/72 | 1/72 | 0 | 0 | 0 / 0 | 19/49 | 19/79 |
| C1-v2 | 1/1 | 0 | 0 | 0 | 0 / 0 | 1/58 | 1/95 |
| P | 0/0 | 0 | 0 | 0 | 0 / 0 | 0/58 | 0/95 |
| P+V2 | 0/0 | 0 | 0 | 0 | 0 / 0 | 0/58 | 0/95 |
| P+V1 | 20/20 | 0 | 0 | 0 | 1 / 1 (r23) | 5/58 | 5/95 |
| P+V1+V2 | 20/20 | 0 | 0 | 0 | 1 / 1 (r23) | 5/58 | 5/95 |

Em P e P+V2, `0/0` indica que nenhuma menção foi produzida; não é uma taxa de precisão
calculável.

Cobertura contratual por documento recuperado pela V1: r04 2/7, r20 1/3, r22 1/3,
r23 1/2. A cobertura semântica é só descritiva e não entra em classes nem critérios.

**Resultados negativos registrados:**

- **Sete extrações vazias injustificadas** na C1-v3 (r01, r03, r06, r08, r11, r12, r15):
  as 7 respostas A06 aceitas são o envelope com listas vazias, e todos esses documentos
  têm itens centrais no inventário (|C\*| de 1 a 4).
- **V1** recupera parcialmente 4 documentos rejeitados (r04, r20, r22, r23): 20 menções,
  todas julgadas `CORRETA`, e 2 eventos, 1 sustentado e **1 sem fundamento (r23)**.
- **V2 não tem efeito no A06**: nenhuma rejeição recuperada; P+V2 = P e P+V1+V2 = P+V1.
- **Falhas operacionais** r10 e r21 contam como `FALHA_OPERACIONAL`, cobertura 0, em
  todas as variantes.

## 8. Resultados A08

| Condição | Aceitos | Utilizáveis | Fidelidade e qualificadores = 2 | Afirmações não sustentadas | Utilidade de triagem 0/1/2 | Unidades essenciais cobertas (literal) |
| --- | --- | --- | --- | --- | --- | --- |
| C0 (P10) | 10/10 | 10/10 | 10/10 | 0 | 0/5/5 | 20/56 |
| C1-v2 | 2/13 | 2/13 (r01, r03) | 2/2 | 0 | 0/0/2 | 6/8 |
| P | 4/13 | 2/13 (r08, r12) | 2/4 | 0 | 2/0/2 | 5/18 |
| P+V2 | 5/13 | 3/13 (+r11) | 3/5 | 0 | 2/0/3 | 6/22 |
| P+V1 | 6/13 | 4/13 (r08, r12, r20, r22) | 4/6 | 0 | 2/1/3 | 10/26 |
| P+V1+V2 | 7/13 | 5/13 (+r11) | 5/7 | 0 | 2/1/4 | 11/30 |
| A08-iso (P7) | 6/7 | 2/7 (r11, r12) | 2/6 | 0 | 4/0/2 | 3/26 |

"Utilizável": aceito, fidelidade 2, nenhuma afirmação não sustentada e utilidade ≥ 1.
O denominador da cobertura literal é a soma das unidades essenciais dos documentos com
resumo aceito; ela não mede cobertura semântica nem qualidade da síntese.

**Resultados negativos registrados:**

- **Resumos estruturalmente aceitos sem conteúdo informativo:** aceitos sem nenhuma frase
  (`NO_SUITABLE_SENTENCE`) receberam 0 em todas as dimensões da rubrica — r01 e r06 nas
  quatro variantes de P·r1; r01, r03, r06 e r08 na A08-iso.
- **Piora pareada na A08-iso:** em r01 e r03, o resumo da C1-v2 é utilizável e o da
  A08-iso, com o mesmo upstream A06, não é. Em r11 e r12 ocorre o inverso. A V2 não muda
  nenhum desfecho da A08-iso.

## 9. Comparação com a C1-v2 (mesmo Q-v2, P13)

| Indicador | C1-v2 | P | P+V2 | P+V1 | P+V1+V2 |
| --- | --- | --- | --- | --- | --- |
| Documentos informativos ou parcialmente informativos | 1/13 | 0/13 | 0/13 | 4/13 | 4/13 |
| Vazias injustificadas | 6/13 | 7/13 | 7/13 | 7/13 | 7/13 |
| Rejeitadas ou falha operacional | 6/13 | 6/13 | 6/13 | 2/13 | 2/13 |
| Itens centrais cobertos | 1/58 | 0/58 | 0/58 | 5/58 | 5/58 |
| Resumos utilizáveis | 2/13 | 2/13 | 3/13 | 4/13 | 5/13 |
| Afirmações não sustentadas | 0 | 0 | 0 | 0 | 0 |

O indicador complementar `VAZIA_INJUSTIFICADA` ≤ 2 de 13 (E1, seção 11) não é atendido
por nenhuma condição de P13. A C0 é relatada em P10 e não entra nos critérios.

## 10. Critérios H0 e C1–C3 (E1, seção 11)

| Configuração | Avaliável | Elegível | H0 | C1 | C2 | C3 |
| --- | --- | --- | --- | --- | --- | --- |
| P | sim | sim | ✓ | ✓ (n = 0) | ✗ 0 > 1 falso | ✗ piora pareada A08-iso |
| P+V2 | sim | sim | ✓ | ✓ (n = 0) | ✗ 0 > 1 falso | ✗ piora pareada A08-iso |
| P+V1 | sim | sim | ✓ | ✗ 1 evento `SEM_FUNDAMENTO` (n = 20) | ✓ 4 > 1 | ✗ piora pareada A08-iso |
| P+V1+V2 | sim | sim | ✓ | ✗ 1 evento `SEM_FUNDAMENTO` (n = 20) | ✓ 4 > 1 | ✗ piora pareada A08-iso |

- **Elegível = sim** significa apenas que a configuração está formalmente apta a
  participar da seleção (avaliável e não excluída pela decisão A08); não implica
  aprovação nos critérios. Nenhuma configuração foi selecionada.
- **C1:** `SEM_FUNDAMENTO` = 0 inclusive em eventos; `FORA_DE_ESCOPO` ≤ ⌊0,10·n⌋;
  `CATEGORIA_ERRADA` ≤ ⌊0,20·n⌋; regra por documento. Em P e P+V2, C1 é satisfeito por
  vacuidade (nenhuma menção), o que não indica qualidade de extração.
- **C2:** documentos informativos + parcialmente informativos maiores que os da C1-v2 (1).
- **C3:** zero afirmação não sustentada (atendido por todas), resumos utilizáveis ≥ C1-v2
  (2; atendido por todas) e nenhuma piora pareada na A08-iso (violado em r01 e r03, em
  P7). O componente A08-iso é comum às quatro variantes porque todas usam o prompt H3.
- Nenhuma condição ficou não avaliável; nenhuma variante foi declarada inelegível pela
  decisão A08.

## 11. Resultado da seleção pré-registrada

`criteria.selected = null`, `outcome = NONE_ELIGIBLE_AND_SATISFACTORY`. Percorrendo a
ordem congelada, nenhuma variante satisfaz simultaneamente H0, C1, C2 e C3. Cada uma
reprova em pelo menos dois critérios independentes (P e P+V2: C2 e C3; P+V1 e P+V1+V2:
C1 e C3), de modo que o resultado não depende de um único julgamento. Pela seção 12 do
E1, a C1-v3 é relatada como **não bem-sucedida no E23**, com diagnóstico por mecanismo e
sem ajuste adicional. A variante com mais resumos utilizáveis (P+V1+V2) **não** é
vencedora: não satisfaz o protocolo.

## 12. Discussão dos mecanismos

**Observações demonstradas nesta rodada:**

- Com o prompt H1, 7 das 11 respostas A06 retidas são extrações vazias, todas
  injustificadas segundo o inventário; as outras 4 foram rejeitadas pelo validador
  original por evidência literal ou ligação de evento não local.
- A V1 converte essas 4 rejeições em extrações parciais com menções corretas, mas
  preserva um evento sem fundamento (r23); a V1 não aceita span inválido, e o defeito é
  de fundamentação do evento, não de localização.
- A V2 não altera o A06; no A08 recupera r11 em P·r1.
- Com o prompt H3, parte dos resumos aceitos não contém frase (`NO_SUITABLE_SENTENCE`) e
  recebe nota 0; isso produz a piora pareada em r01 e r03 frente à C1-v2.
- Nenhuma condição gerou afirmação não sustentada no A08.
- Em relação às hipóteses: H1 não é sustentada nesta rodada (cobertura 0/58 em P contra
  1/58 na C1-v2); H2a-V1 se cumpre estruturalmente, mas a correção semântica falha em um
  evento; H2a-V2 não tem efeito observável no A06; H3 não é sustentada, pela piora
  pareada.

**Hipóteses explicativas (não demonstradas):**

- As instruções de extração fundamentada e de cópia caractere a caractere do H1 podem
  favorecer a abstenção em vez da extração parcial.
- A exigência de uma frase literal completa por trecho no H3 pode levar o modelo a
  declarar ausência de frase adequada em documentos com conteúdo pertinente.
- As duas falhas operacionais do A06 podem decorrer do esgotamento dos 1.024 tokens de
  saída (temporização compatível; código não persistido).

## 13. Ameaças à validade e limitações

- Avaliação automatizada (`claude-opus-5-5`), não equivalente a julgamento humano
  especializado; um único avaliador, da mesma família de modelos usada no
  desenvolvimento, sem replicação independente dos julgamentos; saída não determinística.
- Cegamento instrucional, sem isolamento técnico do sistema de arquivos.
- Dois acessos anteriores ao conteúdo do inventário Q-v2, só para verificar ausência de
  coincidência textual (contagens apenas).
- Populações pequenas de desenvolvimento (P7, P10, P13), com denominadores diferentes; o
  E23 orientou o desenho das intervenções.
- Duas falhas operacionais A06 com resultado remoto desconhecido (r10, r21) e o incidente
  `READ_TIMEOUT` na A08-iso.
- B2 com 5 lotes contra a estimativa de 3.
- Uma única rodada; sem validação de estabilidade (r2).
- Inventário de um único avaliador; omissões que ele não percebeu não são medidas.
- Nenhuma validação epidemiológica, clínica ou em produção; nenhuma superioridade
  científica é afirmada.

## 14. Conclusão da primeira rodada

Sob o E1 v1, nenhuma das quatro configurações C1-v3 satisfez simultaneamente os
critérios pré-registrados; o resultado é `NONE_ELIGIBLE_AND_SATISFACTORY`. Não há
configuração selecionada nem congelada. Como o E1 condiciona a r2 à seleção e ao
congelamento (seções 12 e 13), **a r2 não é executável sob este protocolo**. As 54
chamadas e 10 vagas restantes do escopo C1-v3 permanecem sem uso e não são realocadas
para testes adicionais dentro da C1-v3. Os critérios, julgamentos e metodologia não
foram alterados depois da revelação.

## 15. Implicações e trabalhos futuros (somente propostas)

As propostas abaixo não alteram o E1 v1 nem os resultados da C1-v3. Qualquer novo
experimento exige identificação, hipóteses, protocolo e autorização próprios antes de
gerar resultados.

- Reduzir extrações vazias injustificadas no A06, com estratégias mais sensíveis que não
  admitam elementos sem fundamento.
- Revisar prospectivamente a geração de eventos sob aceitação parcial (V1).
- Tratar resumos estruturalmente válidos sem frase útil (por exemplo, como não
  utilizáveis no contrato, e não só na rubrica).
- Investigar a perda de resumos utilizáveis na A08-iso (r01, r03).
- Persistir o código das falhas operacionais para distinguir teto de saída de outras
  causas.
- Avaliação humana especializada e replicação dos julgamentos.
- Repetições em documentos novos e em outros cenários, fora do E23.
