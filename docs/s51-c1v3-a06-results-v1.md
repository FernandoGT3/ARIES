# S51-B C1-v3 — fase A06: resultados operacionais e passo offline (v1)

**Status:** fase A06 de P·r1 executada nos 13 documentos P13 (15–16/11/2026). Registro
operacional e estrutural; **avaliação científica NOT_PERFORMED**. Conjunto de
desenvolvimento E23 (`C1V3_EXPLORATORY_E23_DEVELOPMENT_SET`); nenhuma afirmação de
generalização. Registro canônico privado: `data/s51-c1v3-a06-closure-v1/closure.json`
(SHA-256 `42b3dda95ca4d75b0da39de25331e468f56e66199252315c426f22e3816970a1`). Respostas
brutas continuam privadas (0600) e não entram no Git.

**Atualização (16/11/2026):** a avaliação Q-v2 da r1 foi concluída e revelada; o
resultado e o encerramento da C1-v3 estão em [resultados r1](s51-c1v3-r1-results-v1.md).
Este registro permanece como estava na data da fase.

## 1. Desfechos A06

| Doc. | Campanha | Desfecho | Execução remota | Tokens (in/out) |
| --- | --- | --- | --- | --- |
| r01 | a06-v1 | `SUCCEEDED` | resposta retida | 2.209 / 116 |
| r03 | a06-v1 | `SUCCEEDED` | resposta retida | 2.078 / 113 |
| r04 | a06-v1 | `INVALID_RESPONSE` (`INVALID_LITERAL_EVIDENCE`) | resposta retida | 2.389 / 724 |
| r06 | a06-v1 | `SUCCEEDED` | resposta retida | 2.147 / 116 |
| r08 | a06-v1 | `SUCCEEDED` | resposta retida | 2.213 / 113 |
| r10 | a06-v1 | `OPERATIONAL_ERROR` (`InferenceError`, 132,1 s) | **desconhecida** | — |
| r11 | a06-v2 | `SUCCEEDED` | resposta retida | 2.190 / 113 |
| r12 | a06-v2 | `SUCCEEDED` | resposta retida | 2.125 / 116 |
| r15 | a06-v2 | `SUCCEEDED` | resposta retida | 2.386 / 112 |
| r20 | a06-v2 | `INVALID_RESPONSE` (relação sem evidência local) | resposta retida | 2.202 / 403 |
| r21 | a06-v2 | `OPERATIONAL_ERROR` (`InferenceError`, 129,8 s) | **desconhecida** | — |
| r22 | a06-v4 | `INVALID_RESPONSE` (`INVALID_LITERAL_EVIDENCE`) | resposta retida | 2.478 / 603 |
| r23 | a06-v3 | `INVALID_RESPONSE` (`INVALID_LITERAL_EVIDENCE`) | resposta retida | 2.398 / 610 |

Totais: 7 `SUCCEEDED`, 4 `INVALID_RESPONSE`, 2 `OPERATIONAL_ERROR_REMOTE_UNKNOWN`;
13 débitos, 13 claims, 13 transportes, 11 respostas retidas, zero retry, zero estorno,
nenhuma anomalia. Ledger agregado: 13 chamadas, 42.988 tokens reservados, 11 vagas
reservadas, 6 sessões iniciadas (≈ 54 min de VM; custo histórico estimado ≈ US$ 0,24,
sem medição de cobrança). r1 **não** é `INCOMPLETA` (2 falhas operacionais < 3).

As duas falhas operacionais não têm código persistido (a sessão grava só o nome da
classe). A hipótese mais sustentada, não comprovada, é o esgotamento dos 1.024 tokens de
saída (`finish_reason: length`), pela temporização (~130 s, compatível com ~12 tokens/s).

## 2. Campanhas, produtores e identidade das requisições

| Campanha | Hash | Decisão | Escopo | Produtor | Resultado |
| --- | --- | --- | --- | --- | --- |
| a06-v1 | `37ec94f8…` | v1 `9a7b43de…` | v1 `b6365d7e…` | `b7f6c0c1…` | `SLOT_REQUIRES_REVIEW` (r10) |
| a06-v2 | `125a3ce3…` | v2 `56f9b932…` | v2 `d6606f5a…` | `b7f6c0c1…` | `SLOT_REQUIRES_REVIEW` (r21) |
| a06-v3 | `6366c4c7…` | v3 `67514e77…` | v3 `c5121e95…` | `b7f6c0c1…` | `CAMPAIGN_ITEMS_EXHAUSTED` |
| a06-v4 | `b88a04fe…` | v4 `c007557b…` | v4 `38afd8bd…` | `9eabc416…` | `CAMPAIGN_ITEMS_EXHAUSTED` |

As quatro decisões têm os **mesmos 13 itens**, byte a byte (hash `e6e51cff…`): mesmos
`request_sha256`, `upstream_sha256`, prompt H1, limite de 1.024 tokens e parâmetros. A
mudança de produtor (`4dca253`) alterou só a orquestração (continuação de grupo
interrompido); não é nova configuração científica. As seis sessões terminaram
`TERMINATED`, com o scheduling da sessão limpo e readback posterior igual à linha de base
(`b3427bce…`), firewall `bb298e70…` e zero operações pendentes.

## 3. Passo offline (E1, seção 7.3)

Aplicado às 11 respostas retidas por `decision.a08_entries` e `phases.plan_a08`, sem
inferência, sem consulta ao inventário Q-v2 e sem alterar as respostas (hash do registry
idêntico antes e depois). As duas falhas operacionais ficam `FALHA_OPERACIONAL` em todas
as variantes, sem reconstrução.

| Documentos | P | P+V2 | P+V1 | P+V1+V2 |
| --- | --- | --- | --- | --- |
| r01, r03, r06, r08, r11, r12, r15 | aceita (vazia) | aceita (idêntica) | aceita (idêntica) | aceita (idêntica) |
| r04 | rejeitada | rejeitada | `PARTIAL` (7 descartes) | `PARTIAL` (= P+V1) |
| r20 | rejeitada | rejeitada | `PARTIAL` (1 descarte) | `PARTIAL` (= P+V1) |
| r22 | rejeitada | rejeitada | `PARTIAL` (2 descartes) | `PARTIAL` (= P+V1) |
| r23 | rejeitada | rejeitada (1 ajuste tipográfico, insuficiente) | `PARTIAL` (3 descartes) | `PARTIAL` (= P+V1, 1 ajuste) |
| r10, r21 | falha operacional | falha operacional | falha operacional | falha operacional |

Observações estruturais (não científicas): as 7 respostas aceitas trazem extração
**vazia** (`mentions` e `events` vazios, estado `NO_SUPPORTED_EXTRACTION`); V2 sozinha não
recupera nenhuma rejeição; V1 recupera parcialmente as quatro.

### 3.1 Auditoria descritiva dos upstreams A08

Contagens do contrato (`ExtractionResult`); "propostos" são os elementos da resposta bruta,
"preservados" os que passaram no validador da variante.

| Doc. | A06 | Variante usada | Menções (propostas → preservadas) | Eventos (propostos → preservados) | Descartes V1 | Hash do upstream A06 |
| --- | --- | --- | --- | --- | --- | --- |
| r01 | `SUCCEEDED` | P (= todas) | 0 → 0 | 0 → 0 | 0 | `90b0aa4a…` |
| r03 | `SUCCEEDED` | P (= todas) | 0 → 0 | 0 → 0 | 0 | `21eaf257…` |
| r06 | `SUCCEEDED` | P (= todas) | 0 → 0 | 0 → 0 | 0 | `f2db5b4a…` |
| r08 | `SUCCEEDED` | P (= todas) | 0 → 0 | 0 → 0 | 0 | `febe7e8e…` |
| r11 | `SUCCEEDED` | P (= todas) | 0 → 0 | 0 → 0 | 0 | `00a11158…` |
| r12 | `SUCCEEDED` | P (= todas) | 0 → 0 | 0 → 0 | 0 | `42e51feb…` |
| r15 | `SUCCEEDED` | P (= todas) | 0 → 0 | 0 → 0 | 0 | `ee6ec08e…` |
| r04 | `INVALID_RESPONSE` | P+V1 (= P+V1+V2) | 16 → 10 | 2 → 1 | 7: 6 menções (`EVIDENCE_AMBIGUOUS`), 1 evento (cascata de menção descartada e vínculo não local) | `7fc57e9d…` |
| r20 | `INVALID_RESPONSE` | P+V1 (= P+V1+V2) | 1 → 1 | 1 → 0 | 1: evento (`EVENT_LINK_NOT_LOCAL`) | `665f3053…` |
| r22 | `INVALID_RESPONSE` | P+V1 (= P+V1+V2) | 6 → 5 | 1 → 0 | 2: 1 menção (`EVIDENCE_AMBIGUOUS`), 1 evento (`EVENT_LINK_NOT_LOCAL`) | `6f1729fe…` |
| r23 | `INVALID_RESPONSE` | P+V1 (= P+V1+V2) | 7 → 4 | 1 → 1 | 3 menções (2 `EVIDENCE_AMBIGUOUS`, 1 `EVIDENCE_NOT_FOUND`) | `f75690eb…` |

Elegibilidade: o A08 executa sempre que o A06 é aceito, inclusive vazio (E1, seção 7).
As respostas brutas dos 7 aceitos são o envelope com `mentions: []` e `events: []`
(228 caracteres cada); não há elemento proposto e descartado.

### 3.2 Formação e deduplicação dos pares

Regra congelada (E1, seção 8): uma chamada A08 por par distinto (documento,
`request_sha256`). Nos 7 aceitos, as quatro variantes produzem o mesmo resultado (invariante
verificada pelo código: V1 não descarta, V2 não atua), logo 1 par cada. Nos 4 recuperados,
P e P+V2 são rejeitadas (sem upstream, sem par) e P+V1 e P+V1+V2 têm o **mesmo**
`result_sha256`; o upstream e a requisição A08 são idênticos, portanto 1 par compartilhado.
No r23 a V2 aplicou 1 ajuste tipográfico, mas só a uma menção que a V1 já descartava; o
resultado final não muda. As 2 falhas operacionais não têm resultado em nenhuma variante e
não geram par. Total: 7 + 4 + 0 = **11 pares**, nenhum excluído.

### 3.3 Contrato H3 com upstream vazio

A requisição A08 (prompt `s51-c1v3-h3-a08-prompt-v1`, adendo H3 sobre o envelope S49
intacto) contém o documento como `untrusted_document`, os identificadores
(`prepared_id`, `snapshot_sha256`), `retrieved_context` vazio, `allowed_context_references`
e o `upstream` com a classificação A05 selada e a extração A06 completa. Upstream vazio é
representado explicitamente (`state` = `NO_SUPPORTED_EXTRACTION`, listas vazias); a falha
operacional não gera requisição A08. A saída do A08 só contém citações (frase literal
completa por item, até 3 itens e 1.200 caracteres), validadas literalmente pelo parser
C1-v2 (V2 opcional); não há campo para entidades ou eventos novos. As 11 requisições foram
reconstruídas, contadas pelo preflight exato e nenhuma ultrapassa os limites.

## 3.4 Aceitação estrutural × utilidade científica

Aceitação estrutural significa só que a resposta obedece ao contrato e às evidências
literais. As 7 extrações aceitas e vazias **não** indicam ausência de conteúdo AMR nos
documentos; podem refletir abstenção do modelo. A recuperação parcial pela V1 preserva
elementos individualmente válidos, mas não mede correção nem completude. Nada disso é
avaliação científica; o julgamento é do Q-v2 (B1), ainda não executado.

**Limitações e ameaças à validade:** E23 é conjunto de desenvolvimento (n = 13 no A06);
duas falhas operacionais sem código persistido (hipótese não comprovada de teto de saída);
geração não reproduzível token a token; extrações vazias predominantes podem reduzir a
informatividade do A08; a configuração foi decidida antes destes resultados e não deve ser
ajustada por eles.

## 4. Capacidade para a A08

| Item | Valor |
| --- | --- |
| Chamadas A08 | 11 (subteto 39) |
| Tokens | 22.769 de entrada + 11 × 1.024 = 34.033 reservados |
| Sessões | 4 (3/3/3/2) + 1 reserva (E1) = 5 vagas |
| Ledger após A08 | 24 chamadas, 77.021 tokens, 16 vagas |
| Restante para A08-iso e r2 | 61 chamadas, 20 vagas (demanda máxima 4 + 12 = 16) |
| Custo histórico esperado | ≈ 4 × 12 min ≈ US$ 0,21 |
| Pior caso contratual | 5 × 0,2234 ≈ US$ 1,12 |

## 5. Incidente de CI (não científico)

Quality `43775397911` (`4dca253`, tentativa 1) falhou em
`tests/test_s48.py::test_incomplete_concurrent_bundle_never_reexecutes`. Causa reproduzida
offline: um leitor concorrente encontra o `receipt.json` recém-criado com `O_EXCL`
(vazio ou parcial) e `s39_p.storage.read` levanta `InferenceError: INVALID_JSON`, que não
é `ContractError` e escapa do `except` do teste. Corrida estreita e real em S48/S39, sem
relação com o código C1-v3. A execução LIVE do r22 foi autorizada explicitamente sem o
CI como bloqueio; a falha foi registrada às 00:06:09Z, durante a sessão.

Tentativa 2 (mesmo commit, sem mudança de código): Quality `success` (00:13:21Z–00:57:42Z); frontend `success` na tentativa 1. O sucesso da reexecução não elimina o defeito: a corrida foi reproduzida de forma determinística e continua existindo. Correção recomendada, independente e restrita: tratar arquivo vazio ou parcial lido durante a criação exclusiva como bundle incompleto (`ContractError`), não como `InferenceError`, no caminho de leitura do S48/S39, com teste determinístico; sem relação com a C1-v3 e não aplicada nesta etapa.
