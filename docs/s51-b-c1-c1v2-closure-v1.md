# S51-B C1-v2 — encerramento da condição v1

Estado: `C1V2_CLOSED / PRIMARY_EXECUTION_COMPLETE_23_23 / SCIENTIFIC_EVALUATION_NOT_PERFORMED`.
A condição C1-v2 foi encerrada sem mudança por decisão humana de 13/11/2026
([revisão R2, decisão A](s51-b-c1-c1v2-r2-review-v1.md#decisão)). Este documento
consolida a execução primária sobre os 23 documentos do E23. Foi escrito só a partir
de leitura dos checkpoints, do ledger e dos recibos privados, sem inferência, sessão
LIVE ou mutação GCP. Os artefatos selados não foram alterados. Os detalhes de cada
etapa ficam nos documentos citados.

## 1. Identidade da condição

| Item | Valor |
| --- | --- |
| Corpus | E23, hash lógico `67009260…`: 3 NEWS, 10 OFFICIAL_COMMUNICATION, 10 SCIENTIFIC_ARTICLE |
| Condição | C1-v2: A05 com o protocolo S37-v2 direto, A06 e A08 pelo S49 ([revisão do protocolo](s51-b-c1-c1v2-protocol-revision-v1.md)) |
| Modelo e execução | `gpt-oss-20b` na VM privada `aries-llm-dev`, temperatura 0, seed 37, saída de até 1.024 tokens |
| Produtor | `3e823d85036a8c199b3afce16710efe7ce8a5f7dc6b452dbbe60a5c4b75cabfb`, inalterado do rank 1 ao rank 23 |
| Topologia | Uma sessão GCP supervisionada por documento (S41 → S42/S43 → S49 → ledger e checkpoints S51), ranks 3+ por [pacote de sessões](s51-b-c1-session-pack-v1.md) (ADR-050) |
| Lote | `COMPLETE`: 23 checkpoints encadeados e 23 sessões `TERMINATED` no ledger |
| Política | Zero retry, zero fallback, sem substituição de resultados |

A C1-v1 continua encerrada no rank 1 e não se soma à C1-v2
([RCA](s51-b-c1-rank1-a05-rca-v1.md)).

## 2. Execução

| Etapa | Ranks | Registro |
| --- | --- | --- |
| Sessão única (11/11) | 1 | [sessão do rank 1](s51-b-c1-c1v2-rank1-session-v1.md) |
| Duas sessões (11–12/11) | 2 | [sessões do rank 2](s51-b-c1-c1v2-rank2-sessions-v1.md) |
| Piloto `r3-r5-v1` (12/11) | 3–4 | [piloto](s51-b-c1-pack-pilot-ranks3-5-v1.md#resultado-do-piloto-12112026); rank 4 reconciliado após finalização parcial (`74158f7`) |
| Pacote `r5-r7-v1` (12/11) | 5–7 | [registro](s51-b-c1-pack-pilot-ranks3-5-v1.md#pacote-r5-r7-v1-12112026) |
| Pacote `r8-r15-v1` (12/11) | 8–15 | [registro](s51-b-c1-pack-pilot-ranks3-5-v1.md#pacote-r8-r15-v1-12112026) |
| Pacote `r16-r23-v2` (12–13/11) | 16–23 | [registro](s51-b-c1-pack-pilot-ranks3-5-v1.md#pacote-r16-r23-v2-1213112026) |

**Operação.** Houve 25 sessões supervisionadas (S41) para 23 documentos. Duas abortaram antes do
claim da sessão S51 por falha de prontidão SSH (`SSH_FAILURE_UNCLASSIFIED`): a de
23:00Z do rank 2 e o slot 8 do `r16-r23-v2`. Nenhuma das duas consumiu tentativa.
Todas terminaram `TERMINATED`. Uma finalização parcial (rank 4) foi reconciliada uma
vez, por autorização própria; depois da prevenção, nenhuma outra sessão precisou de
reconciliação. A leitura final de 13/11 mostrou a VM `TERMINATED`, sem scheduling e
sem operações pendentes.

**Ledger.** 43 tentativas: 31 respostas aceitas, 11 respostas rejeitadas pelo
validador (6 A06 e 5 A08) e 1 `OPERATIONAL_ERROR` sem envio (A05 do rank 2). Os
57.880 tokens reais cobrem só as respostas aceitas; as rejeitadas não têm usage
registrada.

## 3. Resultado por documento

Estados selados. "Válido" significa **estruturalmente válido**: a resposta passou no
validador do contrato. Isso não implica que esteja correta ou completa; a qualidade
semântica é objeto da [revisão Q](s51-b-c1-c1v2-q-review-protocol-v1.md). "Vazio" é
extração estruturalmente válida com 0 menções e 0 eventos. "Rejeitado" é
`INVALID_RESPONSE`, com o motivo selado.

| Rank | Documento | Estrato | A05 | A06 | A08 |
| --- | --- | --- | --- | --- | --- |
| 1 | `s51v2-sci-014` | SCIENTIFIC | relevante | vazio | válido (3 trechos) |
| 2 | `s51v2-sci-006` | SCIENTIFIC | `OPERATIONAL_ERROR` sem envio | `SKIPPED` | `SKIPPED` |
| 3 | `s51v2e-off-006` | OFFICIAL | relevante | vazio | válido (3 trechos) |
| 4 | `s51v2-off-007` | OFFICIAL | relevante | rejeitado (`INVALID_LITERAL_EVIDENCE`) | `SKIPPED` |
| 5 | `s51v2e-sci-017` | SCIENTIFIC | irrelevante | — | — |
| 6 | `s51v2-off-011` | OFFICIAL | relevante | 1 menção | rejeitado (chaves) |
| 7 | `s51v2s-nws-sd-010` | NEWS | irrelevante | — | — |
| 8 | `s51v2e-off-013` | OFFICIAL | relevante | vazio | rejeitado (chaves) |
| 9 | `s51v2e-sci-013` | SCIENTIFIC | irrelevante | — | — |
| 10 | `s51v2e-sci-004` | SCIENTIFIC | relevante | rejeitado (`INVALID_JSON_RESPONSE`) | `SKIPPED` |
| 11 | `s51v2e-off-014` | OFFICIAL | relevante | vazio | rejeitado (`INVALID_LITERAL_EVIDENCE`) |
| 12 | `s51v2-off-005` | OFFICIAL | relevante | vazio | rejeitado (`INVALID_LITERAL_EVIDENCE`) |
| 13 | `s51v2e-off-015` | OFFICIAL | irrelevante | — | — |
| 14 | `s51v2-off-009` | OFFICIAL | irrelevante | — | — |
| 15 | `s51v2e-sci-007` | SCIENTIFIC | relevante | vazio | rejeitado (`SUMMARY_REQUIRES_COMPLETE_LITERAL_UNIT`) |
| 16 | `s51v2-off-021` | OFFICIAL | irrelevante | — | — |
| 17 | `s51v2s-nws-sd-003` | NEWS | irrelevante | — | — |
| 18 | `s51v2e-off-008` | OFFICIAL | irrelevante | — | — |
| 19 | `s51v2s-nws-sd-011` | NEWS | irrelevante | — | — |
| 20 | `s51v2e-sci-005` | SCIENTIFIC | relevante | rejeitado (relação sem evidência local) | `SKIPPED` |
| 21 | `s51v2e-sci-008` | SCIENTIFIC | relevante | rejeitado (`INVALID_LITERAL_EVIDENCE`) | `SKIPPED` |
| 22 | `s51v2e-sci-011` | SCIENTIFIC | relevante | rejeitado (relação sem evidência local) | `SKIPPED` |
| 23 | `s51v2e-sci-003` | SCIENTIFIC | relevante | rejeitado (`INVALID_LITERAL_EVIDENCE`) | `SKIPPED` |

"—" indica `SKIPPED` porque o A05 não encaminhou o documento como relevante.

## 4. Agregados

| Agente | Enviados | Válidos | Rejeitados | Observação |
| --- | --- | --- | --- | --- |
| A05 | 22 | 22 (13 relevantes, 9 irrelevantes, 0 abstenções) | 0 | Mais 1 `OPERATIONAL_ERROR` sem envio (rank 2) |
| A06 | 13 | 7 (6 vazios, 1 com 1 menção, 0 eventos) | 6 | Executado nos 13 relevantes |
| A08 | 7 | 2 | 5 | Executado só onde o A06 foi válido; `SKIPPED` nos 6 com A06 rejeitado |

A05 por estrato:

| Estrato | Relevante | Irrelevante | Erro operacional |
| --- | --- | --- | --- |
| NEWS (3) | 0 | 3 | 0 |
| OFFICIAL (10) | 6 | 4 | 0 |
| SCIENTIFIC (10) | 7 | 2 | 1 |

O A05 é o único agente da C1-v2 com saídas estruturalmente válidas em quase todos os
documentos; se suas decisões estão certas, só uma referência humana diria. A06 e
A08 são, na prática, resultados sobre o contrato: o A06 ou devolve vazio ou é
rejeitado, e só 2 dos 13 documentos relevantes têm resumo A08 válido. A comparação
com o C0 está na [comparação pareada](s51-b-c0-c1v2-comparison-v1.md).

## 5. Gatilhos e revisões

Os gatilhos R1–R5 ([definição](s51-b-c1-c1v2-extraction-quality-review-v1.md#5-gatilhos-de-revisão-humana-r1r5))
valeram de forma prospectiva para os ranks 5–23:

| Gatilho | Final | Revisão |
| --- | --- | --- |
| R1 | 1/10, não disparou (exige numerador 0) | — |
| R2 | **5/10 (50%), disparou** | [Revisão R2](s51-b-c1-c1v2-r2-review-v1.md), decisão A |
| R3 | 0/19, não disparou | — |
| R4 | **5/5, disparou** | [Revisão R4](s51-b-c1-c1v2-r4-review-v1.md), decisão A |
| R5 | 0, não disparou | — |

Por decisão do responsável, os disparos de R2 e R4 ficam registrados como resultado
da C1-v2, sem alteração retrospectiva, retry ou substituição de resultados. Análises
de apoio: [falhas dos ranks 2 e 4](s51-b-c1-c1v2-failure-analysis-v1.md) e
[qualidade do A06](s51-b-c1-c1v2-extraction-quality-review-v1.md).

## 6. Limites

- **Sem avaliação científica.** Não há referência gold nem métrica supervisionada.
  "Relevante" é a saída do A05, não uma verdade. Denominadores e taxas são
  operacionais e de contrato.
- **Sem resposta bruta.** A C1 primária não guarda as respostas do modelo. Os
  mecanismos das 11 rejeições são hipóteses até o diagnóstico F.
- **Usage parcial.** Os tokens reais cobrem só as respostas aceitas.
- **Erro operacional.** O rank 2 não tem observação do modelo para nenhum agente.
- **Estratos pequenos.** Com 3, 10 e 10 documentos, diferenças por estrato são
  descritivas.

## 7. Artefatos e reabertura

Os artefatos ficam em pacotes privados locais, fora do Git: lote
`s51-c1v2-rank1-20261111T2030Z-v1-batch` (checkpoints `0001`–`0023` e recibos por
sessão), ledger `s51-c1v2-rank1-20261111T2030Z-v1-ledger.sqlite` e diretórios de
pacote e de resultado. A reabertura canônica do lote é `reopen_gcp_live_resumable()`
(`extensions/s51_b_c1/gcp_resumability.py`). Os artefatos C1-v1 reabrem somente com
o código de `c7c4530`.

## 8. Sequência posterior

Conforme a [decisão R2](s51-b-c1-c1v2-r2-review-v1.md#decisão): diagnóstico F,
revisão Q e comparação C0 × C1-v2, com o A05 como comparação principal. Só depois
disso se decide se uma condição versionada para A06/A08 se justifica. Cada etapa tem
autorização própria. Os resultados diagnósticos nunca entram nos denominadores da
C1-v2.

**Ajuste de ordem operacional (13/11/2026).** Por instrução do responsável, as
etapas offline correm em paralelo, em vez de em série:

| Etapa | Estado | Registro |
| --- | --- | --- |
| F0: reconstrução offline das requisições com falha | Concluída: 12/12 idênticas; reproduzível por script | [F0](s51-b-c1-c1v2-f0-request-reconstruction-v1.md) |
| Comparação C0 × C1-v2 | Concluída, descritiva; reproduzível por script | [comparação](s51-b-c0-c1v2-comparison-v1.md) |
| Revisão Q (e extensão A05 opcional) | Protocolo pronto para congelamento; gerador das fichas versionado; não iniciada | [protocolo](s51-b-c1-c1v2-q-review-protocol-v1.md) |
| Revisão Q automatizada pelo Claude Code (A05 nos 23, A06 e A08 nos 9 válidos) | 8 lotes avaliados em sessões independentes, todos válidos na 1ª tentativa; 32 julgamentos selados e revelados em 13/11 | [protocolo](s51-b-c1-c1v2-q-judge-protocol-v1.md), [resultados e errata](s51-b-c1-c1v2-q-judge-results-v1.md) |
| F1–F4: executor, dry-run, sessão LIVE e relatório | Desenho mínimo pronto; não implementados; exigem decisões e autorizações próprias | [F0, seção 7](s51-b-c1-c1v2-f0-request-reconstruction-v1.md#7-desenho-mínimo-do-f1f4-não-implementado) |

O ajuste muda só a ordem de trabalho. A decisão R2 e a definição do conjunto F
continuam as mesmas, e a comparação usa apenas os resultados primários selados. As
análises offline são reproduzidas por
[`scripts/s51_c1v2_offline_analysis.py`](../scripts/s51_c1v2_offline_analysis.py).
