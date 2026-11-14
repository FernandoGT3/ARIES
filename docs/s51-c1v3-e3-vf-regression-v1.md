# S51-B C1-v3 — E3: regressão V-F offline (v1)

**Status: EXECUTADA OFFLINE em 14/11/2026, sobre as respostas retidas pelo F3.**
Sem inferência, sessão LIVE, operação GCP, Q-v2, P·r1 ou A08-iso. Nenhuma requisição
foi reenviada ou executada.

Vínculos:

- [pré-registro E1](s51-c1v3-preregistration-e1-v1.md), braço V-F (seção 6);
- [ADR-052](15-decisions.md#adr-052--produtor-c1-v3-em-pacote-próprio-com-fases-a06a08-e-variantes-de-validação);
- produtor C1-v3 no commit de referência `00f88f50658b580ca09ecf8b898eab297b3bd246`;
- [resultados F4](s51-b-c1-c1v2-f4-diagnosis-results-v1.md), dos quais vêm as causas M1–M11.

**Interpretação.** A E3 verifica como as mudanças contratuais da C1-v3 se comportam
sobre respostas já conhecidas. Ela **não** demonstra melhoria da C1-v3 em documentos
novos, porque as respostas vêm do prompt da C1-v2. Aceitação estrutural **não** é
correção científica. Nenhuma métrica de acurácia, precisão ou revocação foi calculada.

## 1. Escopo

| Entrada | Uso |
| --- | --- |
| 6 respostas A06 rejeitadas (`r04`, `r10`, `r20`, `r21`, `r22`, `r23`) | P, P+V2, P+V1, P+V1+V2 |
| 5 respostas A08 rejeitadas (`r06`, `r08`, `r11`, `r12`, `r15`) | Validador original e V2 (o A08 não tem V1) |
| `r02-A05` | Só evidência histórica: selado `OPERATIONAL_ERROR`, observação F3 `SUCCEEDED`. Fora da regressão: o A05 é fixo na C1-v3 |

As respostas foram reabertas pelo mecanismo canônico do F4 (`f4_integrity`), que:

- valida a decisão F;
- confere os claims;
- confere os hashes das respostas e os desfechos;
- confere o encerramento `TERMINATED` das quatro sessões;
- confere o executor das cinco vagas da campanha.

## 2. Integridade e proveniência

Tudo foi conferido **antes** da análise. Nada foi escrito fora do diretório novo.

| Item | Valor |
| --- | --- |
| E1 | `dcd3087d…` |
| Produtor C1-v2 | `3e823d85…` |
| Script C1-v2 (proveniência F4/Q) | `5fc2d799…` |
| Arquivos do produtor C1-v3 | Byte a byte iguais ao commit `00f88f5` |
| Assinatura C1-v3 | `40a97806…` |
| E23 | `67009260…` |
| Lote C1-v2 | `COMPLETE`, `5a56e871…` / `4f265ecf…` |
| Decisão F | `c86811fc…` |
| Registry F3 | Árvore `e4468f54…`, idêntica antes e depois |
| Saídas F4 v2 | `compiled.json` `ade83b97…`, `items.csv` `67f504ec…`, `backlog.csv` `2ea46bc5…`; conferidas contra o manifesto |
| Saída E3 | `data/s51-c1v3-e3-v1/` (privada, git-ignorada, 0600, escrita única) |
| Manifesto E3 | `b6f92375…` |

Arquivos da saída: `items.json` `11e9e1b1…`, `items.csv` `18e9acf7…`,
`summary.json` `e8cd51b0…`, `a08-upstreams.json` `4a07660b…`.

Os arquivos do E23, do lote C1-v2, do registry F3 e do F4 não têm modificação posterior
ao congelamento do E1 (verificação por data de modificação, além dos hashes acima).

## 3. Resultado por resposta

Legenda:

- `INT` = integralmente aceita;
- `PARC` = parcialmente aceita;
- `REJ` = integralmente rejeitada;
- m/e = menções/eventos estruturalmente aceitos.

Em todos os 11 itens, o validador P reproduz o desfecho do F3 e o motivo selado da C1-v2.

### A06

| Item | C1-v2 / F3 / P | P+V2 | P+V1 | P+V1+V2 | Elementos | Resposta (SHA-256) |
| --- | --- | --- | --- | --- | --- | --- |
| `r04-A06` | `INVALID_LITERAL_EVIDENCE` | REJ | PARC 10m/1e | PARC 10m/1e (idêntica a V1) | 15m/3e propostos; 5 menções `EVIDENCE_AMBIGUOUS`; 1 evento `LINK_NOT_LOCAL`; 1 evento em cascata | `5a476fca…` |
| `r10-A06` | `INVALID_JSON_RESPONSE` | REJ | REJ | REJ | Envelope com chaves duplicadas (`mentions`, `events`), sem reparo | `1ce9879e…` |
| `r20-A06` | relação sem evidência local | REJ | PARC 1m/0e | PARC 1m/0e | 1m/1e; o evento liga uma menção fora da cláusula | `797f50c1…` |
| `r21-A06` | `INVALID_LITERAL_EVIDENCE` | REJ | PARC 4m/0e | PARC 4m/0e | 6m/1e; 2 menções ambíguas; o evento cai por cascata, ligação não local e atributo `location` | `02578d8c…` |
| `r22-A06` | relação sem evidência local | REJ | PARC 2m/0e | PARC 2m/0e | 2m/1e; o evento liga fora da cláusula | `3fbb5625…` |
| `r23-A06` | `INVALID_LITERAL_EVIDENCE` | REJ | PARC 4m/0e | PARC 4m/0e (idêntica a V1) | 6m/1e; 2 menções ambíguas. A citação do evento é recuperada por V2, mas o evento cai por `date_index` sem suporte | `dad8b429…` |

Transformações tipográficas A06: só em `r23`, evento 0. São dois U+2011 na citação
contra U+002D na fonte, nas posições 136 e 176 da citação; o match é único. A resposta
continua rejeitada em P+V2 por causa das menções ambíguas.

### A08

| Item | C1-v2 / F3 / original | V2 | Elementos | Resposta (SHA-256) |
| --- | --- | --- | --- | --- |
| `r06-A08` | `classification: campos ausentes/desconhecidos` | REJ | Envelope sem `context_references` externo (aninhado em `result`) | `56328975…` |
| `r08-A08` | idem | REJ | idem | `4c082cfe…` |
| `r11-A08` | `INVALID_LITERAL_EVIDENCE` | REJ | 3 trechos: o 0 é recuperado por V2 (frase completa); o 1 continua `EVIDENCE_NOT_FOUND`; o 2 é recuperado por V2, mas tem 2 frases | `32ef9947…` |
| `r12-A08` | `INVALID_LITERAL_EVIDENCE` | **INT** (3 trechos) | 2 trechos literais; o trecho 1 é recuperado **só por V2** (U+2011 → U+002D na posição 41) | `3d866ae0…` |
| `r15-A08` | `SUMMARY_REQUIRES_COMPLETE_LITERAL_UNIT` | REJ | 3 trechos literais, com 2–3 frases cada | `d209dde7…` |

Transformações A08:

- `r11`: trecho 0, U+2011 nas posições 84 e 96; trecho 2, posição 12;
- `r12`: trecho 1, posição 41.

Em todos os casos, o modelo escreveu U+2011 onde a fonte tem U+002D.

O detalhe por elemento (citação do modelo, veredito exato, registro V2, violações V1,
variantes em que é mantido) e os hashes de requisição, upstream e documento preparado
ficam em `items.json`, privados.

## 4. Resultado por variante e por agente

| Agente:variante | INT | PARC | REJ | Menções | Eventos | Trechos A08 | Matches V2 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| A06:P | 0 | 0 | 6 | 0 | 0 | — | 0 |
| A06:P+V2 | 0 | 0 | 6 | 0 | 0 | — | 1 |
| A06:P+V1 | 0 | 5 | 1 | 21 | 1 | — | 0 |
| A06:P+V1+V2 | 0 | 5 | 1 | 21 | 1 | — | 1 |
| A08:original | 0 | — | 5 | — | — | 0 | 0 |
| A08:V2 | 1 | — | 4 | — | — | 3 | 3 |

## 5. Recuperações estruturais

Os 5 A06 decodificáveis propõem 30 menções e 7 eventos.

| Classe | Menções | Eventos | Trechos A08 |
| --- | --- | --- | --- |
| Recuperados só pela aceitação parcial (V1) | 21 | 1 | — |
| Recuperados só por normalização tipográfica (V2) | 0 | 0 | 1 (`r12`) |
| Recuperados por V1 e V2 combinados | 0 | 0 | — |
| Não recuperados | 9 (todos `EVIDENCE_AMBIGUOUS`) | 6 | — |

Isso reproduz o diagnóstico F4 (21/30 menções e 1/7 eventos individualmente válidos),
agora como aceitação auditada.

V2 recuperou 4 citações:

- 1 no A06 (`r23`, evento 0), cujo evento continua descartado por outra regra;
- 3 no A08 (`r11` trechos 0 e 2; `r12` trecho 1). Só a de `r12` torna uma resposta
  aceita.

Em termos de elementos efetivamente aceitos, V2 rende 1 trecho A08 e nenhum elemento
A06.

## 6. Interação V1/V2

Todas as checagens passaram nos 11 itens; não houve `failed_checks`.

| Verificação | Resultado |
| --- | --- |
| V2 recupera sem ambiguidade | Todo match é único no campo normalizado e devolve o texto da fonte. Nenhum elemento ambíguo ou sem match foi aceito |
| V1 preserva a ordem | Os spans aceitos seguem a ordem original das menções e dos eventos |
| Cascata e ligações | O evento mantido em `r04` conserva exatamente as menções, o local e a data originais. Todo descarte de evento dependente de menção descartada traz `EVENT_CASCADE_DISCARDED_MENTION`. Nenhum vínculo foi removido isoladamente |
| V1+V2 diante das variantes individuais | Os elementos de V1 estão contidos nos de V1+V2. Sem efeito de V2 sobre os elementos aceitos, V1+V2 = V1 (mesmo `result_sha256` nos 5 casos) |
| Rejeição por envelope | `r10-A06` (chaves duplicadas), `r06-A08` e `r08-A08` (`context_references` aninhado) continuam rejeitados em todas as variantes, sem descarte nem V2 |
| Parser canônico final | Todo resultado aceito passa pelo parser C1-v2 e pela revalidação do contrato (`ExtractionResult`/`SummaryResult`), com a identidade C1-v3 e sem metadado de variante |

Falhas residuais, registradas sem mudar regras:

- 9 menções ambíguas (M5);
- 6 eventos A06 perdidos:
  - 3 por ligação não local (M6);
  - 2 com atributo `location`/`date` sem suporte (M3/M6);
  - 1 só por cascata (`r04` e2);
- `r21` e0 combina cascata, ligação não local e atributo;
- 3 envelopes inválidos (M8);
- A08 com várias frases (`r15`, `r11` trecho 2) (M7);
- `r11` trecho 1 não encontrado mesmo após V2.

Não houve rejeição residual após V1 (`v1_residual_rejection` = 0).

## 7. Upstreams A08 (não executados)

| Documento | Variantes que compartilham a requisição | Upstream | Caracteres | Tokens exatos | Bloqueio |
| --- | --- | --- | --- | --- | --- |
| r04 | P+V1, P+V1+V2 | PARC, 10m/1e | 10.178 | 3.239 | — |
| r20 | P+V1, P+V1+V2 | PARC, 1m/0e | 6.417 | 1.897 | — |
| r21 | P+V1, P+V1+V2 | PARC, 4m/0e | 8.280 | 2.433 | — |
| r22 | P+V1, P+V1+V2 | PARC, 2m/0e | 7.979 | 2.258 | — |
| r23 | P+V1, P+V1+V2 | PARC, 4m/0e | 8.022 | 2.396 | — |

- **Pares:** 5 pares distintos, 1 por documento. P e P+V2 não geram par (A06 rejeitado).
- **Limites:** nenhum caso passaria de 4.096 tokens ou de 16.000 caracteres.
- **Plano oficial:** `phases.plan_a08` devolve `READY` com os mesmos 5 pares.
- **Contagem:** os tokens vêm do preflight exato local (llama-tokenize), sem geração.
- **Sem alteração:** nenhuma menção foi compactada, truncada ou descartada para caber.

## 8. Teto de chamadas

- **Documentado:** o teto do E1 continua sendo 52 envios (13 A06 + 39 A08).
- **Derivado:** 39 envios (13 A06 + 26 A08) são uma **propriedade derivada** da
  implementação. Vale enquanto valerem três invariantes:
  - P aceito implica resultado idêntico nas quatro variantes;
  - V2 só age sobre `EVIDENCE_NOT_FOUND`;
  - V1 após V2 não descarta nada quando P+V2 aceita.
- **Reverificação na E3:**
  - no máximo 1 par por documento observado (≤ 2);
  - invariante de deduplicação mantido;
  - plano `READY`.

A fase A08 continua bloqueada antes de qualquer chamada se houver divergência (mais de
39 pares, mais de 3 por documento, ou invariante quebrado). O E1 e a ADR-052 não foram
alterados.

## 9. Mecanismos M1–M9

| Mecanismo | Evidência E3 | Tratável por validador? |
| --- | --- | --- |
| M1 abstenção excessiva | Fora do alcance (as respostas F3 não são vazias) | Não; depende de prompt/geração (H1) |
| M2 título como fonte | Não observável aqui | Não; prompt (H1) |
| M3 definições | Atributos `location`/`date` sem suporte (`r21`, `r23`) | Não; prompt/contrato |
| M4 tudo-ou-nada | 21 menções e 1 evento recuperados por V1 em 5 respostas | **Sim (V1)** |
| M5 unicidade de termos repetidos | 9 menções ambíguas continuam descartadas; V2 não as resolve, por desenho | Não; prompt (título, H1) ou H2b adiada |
| M6 ligação local | 3 eventos com ligação não local continuam descartados; V1 preserva as menções | Parcialmente: V1 salva as menções; os eventos dependem de prompt ou de H2b |
| M7 unidade de trecho A08 | `r15` e `r11` trecho 2 continuam rejeitados | Não; prompt H3 |
| M8 envelope JSON | `r10`, `r06`, `r08` continuam rejeitados | Não, por desenho (sem reparo); prompt H1/H3 |
| M9 variante tipográfica | 4 citações recuperadas, 1 resposta A08 aceita | **Sim (V2)**, limitada aos hífens |

## 10. Limitações

- Onze respostas de um único diagnóstico, geradas pelo prompt da C1-v2. Os prompts H1
  e H3 não foram exercitados.
- Os efeitos dos validadores sobre respostas da C1-v3 só aparecem na P·r1.
- A E3 não mede qualidade, cobertura central nem fidelidade. Isso cabe ao Q-v2, que não
  foi iniciado.
- O E23 é conjunto de desenvolvimento; nada aqui se generaliza.

## 11. Reprodução

```
python scripts/s51_c1v3_analysis.py e3 --corpus <E23> \
  --corpus-sha256 67009260c71c8417f5ab971d4efdcc8dc6e5c8dd33df623db46cf57b9f0f7c89 \
  --c1-batch <lote> --c1-ledger <ledger> --diagnostic-authorization <decisão F> \
  --gcp-authorization <autorização GCP> --campaign <campanha F3> --f4 <saída F4 v2> \
  --reference-commit 00f88f50658b580ca09ecf8b898eab297b3bd246 \
  --tokenizer-runtime <runtime> --model <GGUF> --output <diretório novo>
```

A saída é determinística. Uma segunda execução num diretório novo dá os mesmos hashes
(verificado em teste com fixture sintética). O diretório existente nunca é sobrescrito.
