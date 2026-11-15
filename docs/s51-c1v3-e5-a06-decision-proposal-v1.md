# S51-B C1-v3 — E5: proposta da decisão A06 da P·r1 (v1)

**Status: PROPOSTA DE PLANEJAMENTO — NÃO AUTORIZADA.** Nenhuma decisão real emitida,
nenhuma sessão, inferência ou operação GCP.

Fontes de verdade:

- o [pré-registro E1](s51-c1v3-preregistration-e1-v1.md), seções 7, 8, 14 e 18;
- a [ADR-052](15-decisions.md#adr-052--produtor-c1-v3-em-pacote-próprio-com-fases-a06a08-e-variantes-de-validação);
- o [executor operacional](s51-c1v3-e2-operational-executor-v1.md).

Pré-condição já cumprida: o [estágio A do Q-v2](s51-c1v3-q-v2-stage-a-results-v1.md)
está selado (selo `442e8678…`).

## 1. Conteúdo da decisão

A decisão é gerada por `python -m s51_b_c1v3.decision --phase A06`. Todos os itens são
**derivados** dos artefatos selados, nunca digitados.

| Campo | Valor proposto |
| --- | --- |
| Fase | `A06` |
| População | P13 = ranks 1, 3, 4, 6, 8, 10, 11, 12, 15, 20, 21, 22, 23 (conferida contra C1-v2 e C0) |
| Upstream | Resultado A05 selado da C1-v2 de cada documento |
| Produtor | H1 `s51-c1v3-h1-a06-prompt-v1` (adendo `224bad04…`), inalterado desde `00f88f5` |
| Assinatura C1-v3 | Recalculada na emissão (muda com `scope.py`; antes do escopo era `f3d79ffa…`) |
| E1 | `dcd3087d…` |
| Produtor C1-v2 | `3e823d85…` |
| E23 | `67009260…` |
| Lote C1-v2 | `COMPLETE` (`5a56e871…` / `4f265ecf…`) |
| Itens | 13 requisições independentes, uma por documento |
| Grupos | `r01,r03,r04` · `r06,r08,r10` · `r11,r12,r15` · `r20,r21,r22` · `r23` (até 3 por sessão) |
| Envios por item | 1; zero retry de item reivindicado; zero fallback |
| Retenção | Resposta bruta, usage, duração e hash: local, privada, 0600, escrita única; nada no lado remoto |
| Registry | Diretório próprio em `data/`, git-ignorado |
| Preflight | Contador exato `llama-tokenize` b11429 com o GGUF verificado (especificação `f22982bc…`) |
| Teto de tokens da fase | 42.988: 29.676 de entrada exata + 13 × 1.024 de reserva de saída |
| Validade | Até o fim da janela aprovada; nunca depois da autorização GCP de escopo (06/01/2027) |
| Escopo dos resultados | `C1V3_EXPLORATORY_E23_DEVELOPMENT_SET` |

## 2. Preflight local (executado sem decisão real)

Verificado em 14/11/2026:

- **Integridade:** E1, produtor C1-v2, assinaturas C1/F, E23, P13 e selo do estágio A
  conferem.
- **C1-v3 sem execução prévia:** nenhuma decisão nem registry C1-v3 existe, portanto
  nenhum claim A06.
- **Prompts:** `prompts.py` e `validation.py` não mudam desde `00f88f5`, anterior ao
  estágio A. O pacote do produtor não lê o inventário.
- **Independência do inventário:** nenhuma citação do inventário com mais de 25
  caracteres aparece nas mensagens de sistema.
- **Determinismo:** duas derivações dão os mesmos 13 itens, as mesmas requisições e os
  mesmos upstreams.
- **Limites:** nenhuma requisição bloqueada.

| Item | Tokens exatos | Caracteres | `request_sha256` | `upstream_sha256` |
| --- | --- | --- | --- | --- |
| r01 | 2.209 | 9.382 | `0012da7c…` | `69c3cf97…` |
| r03 | 2.078 | 8.681 | `6bad983c…` | `c0dea4d8…` |
| r04 | 2.389 | 9.799 | `25b1c380…` | `fe427bb6…` |
| r06 | 2.147 | 9.191 | `35c5373b…` | `ec9d3616…` |
| r08 | 2.213 | 9.402 | `c85a9338…` | `19b4f03c…` |
| r10 | 2.420 | 10.136 | `9fdf65fa…` | `8b8cecbf…` |
| r11 | 2.190 | 9.227 | `14da4f24…` | `42618d14…` |
| r12 | 2.125 | 8.869 | `36c0dd83…` | `6283cc00…` |
| r15 | 2.386 | 10.490 | `cecccdf5…` | `a2a4b0ab…` |
| r20 | 2.202 | 8.990 | `3a2691cb…` | `89a8afc0…` |
| r21 | 2.441 | 10.103 | `691b59ea…` | `b128b230…` |
| r22 | 2.478 | 10.251 | `0d673b49…` | `9ac4b952…` |
| r23 | 2.398 | 9.808 | `b8a8078a…` | `f3065656…` |

Máximos: 2.478 tokens (limite 4.096) e 10.490 caracteres (limite 16.000).

## 3. Campanha

- **Vagas:** 5 sessões (uma por grupo) mais 1 reserva. A reserva só repete um grupo
  abortado **antes do primeiro claim**, uma vez.
- **Janela por vaga:** os mesmos parâmetros validados no F3: espaçamento de 12 min, STOP
  lógico +45, `terminationTime`/STOP do GCE +50, finalização +54, incidente +59.
- **Limites por sessão:** 3 chamadas; 98.304 tokens (autorização GCP); tentativa ≤ 185 s.
- **Orçamento declarado por vaga:** USD 1,00, margem 0,25, limite de custo 0,25. São
  limites declarados e conferidos, não medição de cobrança.
- **Ordem:** prontidão (dry-run) independente → execução das vagas em ordem → passo
  offline (variantes) → decisão A08 própria.

**Interrupção e falhas** (E1, seção 14, e contrato operacional):

- falha antes do claim: o item fica não reivindicado e a sessão para;
- falha de transporte: só aquele item é consumido (`OPERATIONAL_ERROR`) e a campanha
  para para revisão;
- `CLAIMED`, `UNCERTAIN` e `RESPONSE_RETAINED` sem desfecho valem como falha
  operacional;
- **r1 incompleta** com 3 ou mais falhas operacionais no A06: a seleção fica suspensa
  para decisão humana;
- qualquer vaga que não termine `C1V3_SESSION_COMPLETED` com scheduling limpo para a
  campanha.

## 4. Estimativa operacional e financeira (orçamento não aprovado)

| Nível | Chamadas | Sessões | VM | Tokens | USD (tarifa histórica 0,268/h) |
| --- | --- | --- | --- | --- | --- |
| Esperado | 13 | 5 | ≈ 5 × 11 min ≈ 55 min | 29.676 de entrada mais a saída efetiva (teto reservado 42.988) | ≈ 0,25 |
| Pior caso histórico | 13 | 6 (com a reserva) | 6 × 12,5 min ≈ 75 min | 42.988 | ≈ 0,34 |
| Pior caso contratual | 13 | 6 | 6 × 50 min (`terminationTime`) ≈ 5 h | 42.988 | ≈ 1,34 |

- **Tarifa:** a tarifa é histórica e não confirmada como atual. Não há corte automático
  de faturamento.
- **Mecanismos de interrupção:** o custo é limitado pelo tempo (`terminationTime`/STOP
  do GCE por sessão, watchdog local, prazo S41) e pelo número finito de vagas.
- **Tokens:** limitados pelo preflight exato antes de cada chamada e pelo teto conferido
  no claim.
- **Base da estimativa:** sessões do F3 (10,5–12,5 min com 3 chamadas). Uma sessão com 1
  chamada (o grupo `r23`) tende a ser mais curta, mas o boot domina o tempo.

## 5. Pendência encontrada: teto agregado da autorização GCP de escopo

**Atualização:** a decisão do responsável foi um escopo próprio da C1-v3, com
contabilidade agregada entre fases. Ver a [proposta de escopo](s51-c1v3-execution-scope-proposal-v1.md).
A decisão A06 passa a ser vinculada ao hash do escopo, e o texto abaixo fica como
registro do diagnóstico.

A autorização GCP de escopo (`S51-C1-E23-GCP-EXECUTION-SCOPE-…-V1`) está válida até
06/01/2027. Ela fixa:

- `max_attempts_aggregated` = 69 (o máximo do esquema C1);
- `max_total_tokens` = 1.575.382.

Sob essa autorização houve 55 tentativas históricas: 43 da C1-v2 no
`BatchAttemptLedger` e 12 do F3 em registry próprio, fora desse ledger. Os tokens
foram cerca de 82.904.

- A fase A06 (13 tentativas) levaria o total **histórico** sob essa autorização a 68,
  número que não corresponde a nenhum ledger isolado.
- As fases seguintes da P·r1 (A08, até 26), o A08-iso (7) e a r2 **excederiam** o teto.
- O executor C1-v3 não soma as tentativas de condições diferentes. O teto é conferido
  hoje só pelo ledger da C1.

**Proposta:** antes da decisão A06, uma decisão humana define como o teto se aplica à
C1-v3:

- **(a, recomendado)** emitir uma autorização GCP de escopo própria para a C1-v3, com
  teto próprio cobrindo as 85 chamadas do E1;
- **(b)** registrar que o teto de 69 vale só para o ledger da C1, mantendo a A06 dentro
  dele e emitindo um escopo novo antes da fase A08.

Nenhuma das duas altera contratos científicos. As duas pedem uma autorização própria.

## 6. Independência científica

- O inventário Q-v2 não é lido pelo produtor nem pelo executor.
- Os prompts H1/H3 e os validadores V1/V2 não mudaram desde `00f88f5`, anterior ao
  inventário.
- Condições, variantes e regra de seleção ficam exatamente como no E1.
- O inventário só entra em B1, B2 e na revelação.

## 7. Sequência de autorizações

Cada passo exige aprovação explícita, nesta ordem:

1. Decisão sobre o teto agregado do escopo GCP (seção 5).
2. Aprovação da decisão C1-v3 A06 (geração por `s51_b_c1v3.decision`, gravação privada).
3. Aprovação do orçamento e da janela.
4. Leitura administrativa do ambiente (somente leitura, VM `TERMINATED`, scheduling,
   operações, firewall).
5. Montagem da campanha e prontidão (dry-run) pelo `s51_b_c1v3.driver`, sem
   `--execute-live`.
6. Autorização explícita da execução LIVE (`--execute-live`).
